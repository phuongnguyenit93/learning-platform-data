# Metadata and Spec Structure of the Application Resource

`Application` is the Kubernetes resource that Argo CD uses to declare a delivery unit: where to pull manifests from, where to apply them, which governance scope it belongs to, and which policy governs synchronization. Being able to read this structure helps you inspect an application before deploying it, move configuration from the UI/CLI into Git, and pinpoint the exact cause when a configuration is rejected.

In this lesson, you will read an Application that uses a single Git source, distinguish Application metadata from workload metadata, and inspect the configuration through the Kubernetes and Argo CD APIs. The examples are intended for a lab cluster; sample repository URLs must be replaced with your actual repository.

## 1. Where Does Application Fit in the Kubernetes Model?

Application is a custom resource. Installing Argo CD provides the corresponding CRD so the Kubernetes API recognizes this resource type; the application controller is what performs the reconciliation and synchronization behavior. Having only the CRD without an active controller means storing the object does not yet create a delivery loop.

Like many other Kubernetes objects, the manifest has the following main sections:

| Section | Question to answer |
| --- | --- |
| `apiVersion` | Which API group and version does the object use? |
| `kind` | What type of resource is this? |
| `metadata` | What is the object's name, which namespace does it live in, and what labels and annotations does it have? |
| `spec` | How does the administrator want Argo CD to configure the application? |
| `status` on a running object | What is the controller currently observing? |

`spec` expresses the intended configuration, while `status` reflects the state observed by the system. Do not edit `status.sync.status` to `Synced` in order to deploy an application; fix the configuration source or resolve the reason why the controller has not reached the desired state. The spec/status convention belongs to the Kubernetes object model. [Objects in Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/)

In particular, an Application's `spec` is **not** a Deployment's `spec`. `replicas`, `containers`, images, or readiness probes belong in the workload manifests or the Helm/Kustomize inputs that generate the workload. Application primarily points to the source and configures the delivery process for those resources.

## 2. A Manifest to Read Top to Bottom

Suppose your repository has an `apps/first-web` directory containing plain Kubernetes manifests, without a Namespace manifest and with namespaced resources that do not declare `metadata.namespace`. The `main` branch has already been pushed to the remote. Argo CD is installed in the `argocd` namespace, manages the local lab cluster, and the `default` project currently permits the required source, destination, and resource types.

Save the following configuration as `application.yaml`, after replacing the repository URL:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: first-web
  namespace: argocd
  labels:
    training.example.com/team: platform
    training.example.com/environment: lab
  annotations:
    training.example.com/purpose: "Practice reading Application structure"
spec:
  project: default
  source:
    repoURL: https://github.com/your-org/gitops-demo.git
    targetRevision: main
    path: apps/first-web
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-demo
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

The domain in the `training.example.com/...` keys is an illustrative prefix for organizing custom labels. A URL containing `your-org` is a placeholder, not a repository guaranteed by the lesson to exist. The example does not declare automated sync: you can inspect the configuration and diff before performing a manual sync.

Read the structure as one continuous sentence: "The `first-web` Application stored in `argocd`, belonging to the `default` project, pulls the `apps/first-web` directory on the `main` branch of the repository, delivers the workload to the `gitops-demo` namespace on the local cluster, and is allowed to create the destination namespace during sync." The field structure is described in the [Application Specification Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 3. `apiVersion`, `kind`, and Identity in Metadata

### 3.1. API Version Differs from Software Version

`argoproj.io/v1alpha1` identifies the API used to represent an Application. It does not mean you are running Argo CD version `1.x`, nor is it the Kubernetes version of the cluster. When upgrading Argo CD, review the corresponding CRD schema and version guide; do not arbitrarily change `apiVersion` to match the software version number.

`kind: Application` must match the resource you want to create. A file that looks like an Application but specifies `kind: Deployment` will be interpreted by Kubernetes as a different resource type and will not have Argo CD fields such as `spec.source`.

### 3.2. `metadata.name` Names the Application

In the example, the identity you use to look up the object is the Application named `first-web` in the `argocd` namespace. This name lets you reference the application accurately in the UI/CLI, but it does not automatically force every Deployment or Service inside to share the same name. A single Application can manage many objects with different names.

Changing the name in the file and applying it is not a rename operation on the existing object; it may create a second Application. If both point to the same manifests and destination, you can create a resource management conflict. Before renaming, plan how management ownership will be transferred and check how resources are tracked.

### 3.3. Two Namespaces Serving Two Roles

| Location | Meaning in the example |
| --- | --- |
| `metadata.namespace: argocd` | Where the Application object is stored on the cluster hosting the Argo CD control plane |
| `spec.destination.namespace: gitops-demo` | Destination namespace for the workload deployed on the selected cluster |

The two namespaces can reside on two different clusters when Argo CD manages remote clusters. You run `kubectl -n argocd get application first-web` on the cluster hosting Argo CD to view the Application; to inspect Pods, use the destination cluster's context and the workload namespace.

Argo CD supports Applications outside the control plane namespace when configured. This feature requires enabling namespaces for the relevant components, appropriate Kubernetes permissions, and the AppProject's `sourceNamespaces` allowing the Application's namespace. Simply changing `metadata.namespace` to a team namespace is not enough. Here, `sourceNamespaces` refers to **where the Application lives**, not the Git source directory or the workload namespace. [Applications in any namespace](https://argo-cd.readthedocs.io/en/stable/operator-manual/app-any-namespace/)

## 4. Labels, Annotations, and Finalizers

### 4.1. Labels Help Select and Group Applications

The labels in the example allow finding Applications belonging to a team or environment:

```bash
kubectl -n argocd get applications.argoproj.io -l training.example.com/environment=lab
```

Labels are key/value data that can be used in selectors. Setting a label on an Application only attaches the label to the Application object; it does not automatically propagate down to the Deployment, Pod, or Service generated by the source. If labels are needed on the workload, declare them in the workload manifests or the corresponding renderer configuration. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/)

For example, a team label can help filter lists, but it does not replace permissions in AppProject or RBAC. A user changing `training.example.com/team` on their own does not thereby gain permission to deploy to another team's namespace.

### 4.2. Annotations Store Information or Directives with Specific Meaning

The `training.example.com/purpose` annotation in the example notes the purpose. Kubernetes allows annotations to attach supplementary metadata; tools can read keys that they define. A custom annotation will not automatically create new behavior in Argo CD. [Annotations](https://kubernetes.io/docs/concepts/overview/working-with-objects/annotations/)

Check whether an annotation sits on the Application or on a child resource. With the same intent of "setting order" or "changing sync," placing it on the wrong object may fail to affect the resource you want. Look up the documentation for each specific key instead of copying all annotations from a running object.

### 4.3. Finalizers Relate to Deleting Managed Resources Together

A configuration you may encounter is:

```yaml
metadata:
  name: first-web
  namespace: argocd
  finalizers:
    - resources-finalizer.argocd.argoproj.io
```

This finalizer allows Argo CD to perform cascading deletion of application resources when the Application is deleted. The variant with the `/background` suffix uses background deletion mode. Having the finalizer does not mean auto-pruning is enabled when a workload file is removed from Git; the two mechanisms apply in different scenarios. The CLI/UI also offer cascade options, so inspect the specific delete operation. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/)

The lab manifest omits the finalizer so that reading the structure does not implicitly choose a deletion policy. When reviewing a real Application, always read this field alongside the application lifecycle process and stateful resources.

## 5. `spec.project`: Binding the Application to a Governance Scope

`project: default` references an existing AppProject. It does not create a new project and does not select a namespace named `default`.

An AppProject restricts allowed source repositories, destination clusters/namespaces, and deployable resource types; a project can also define roles for application permissions. A fresh installation includes a `default` project with broad permissions, but administrators may have modified it. Therefore, do not assume every Application using `default` is permitted to deploy. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/)

In the lab, using the existing project keeps the focus on reading the Application. For real teams, use projects with specific sources and destinations. Syntactically valid Application configuration is not enough: the repository must be allowed, the destination must be allowed, Argo CD's identity on the destination cluster needs Kubernetes permissions, and the operator needs permission to perform the action in Argo CD.

A helpful review habit is to read `project`, `source.repoURL`, and `destination` together. If you switch the source to a new repository or change the destination, check whether the project allows the new combination before attempting to sync.

## 6. `spec.source`: Describing Manifest Inputs

### 6.1. The Trio of Repository, Revision, and Path

In a Git source:

| Field | How to read |
| --- | --- |
| `repoURL` | Repository containing the application configuration |
| `targetRevision` | Git ref or revision to fetch |
| `path` | Directory relative to the repository root at that revision |

`path: apps/first-web` is not a path on your laptop, a directory inside a Pod, or a namespace name. If the directory exists locally on your machine but has not been committed and pushed to the selected revision, repo-server cannot read it from the remote yet.

The source URL is not a place to embed passwords or tokens. For repositories requiring authentication, configure connections and credentials through Argo CD's repository mechanism. Simply pointing an Application to a URL does not grant read access to that URL. [Declarative Setup](https://argo-cd.readthedocs.io/en/stable/operator-manual/declarative-setup/)

### 6.2. Branch Tracking vs. Fixed Revisions

`targetRevision: main` tracks a branch that can advance to new commits. A tag references a version name, though whether a tag can move depends on repository policy. A commit SHA directly identifies the exact commit to use. These choices affect how you review changes and trace deployments. [Tracking and Deployment Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/)

For example, a lab team picks `main` to see new commits after pushing. An environment requiring controlled releases might update the Application via pull request to a specific SHA. Whichever type is chosen, always record the actual resolved revision when verifying a deployment; a branch name alone does not uniquely describe the content at all points in time.

### 6.3. Git Sources May Need Different Renderers

Argo CD can detect tools based on directory contents, such as a Helm chart having `Chart.yaml`, Kustomize having a kustomization file, or a plain manifest directory. Explicit tool configuration must match the source type. Do not add `helm`, `kustomize`, and `directory` together like switches that must all be turned on at once. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/)

For a plain directory, additional configuration can look like:

```yaml
source:
  repoURL: https://github.com/your-org/gitops-demo.git
  targetRevision: main
  path: apps/first-web
  directory:
    recurse: true
```

This is a `source` block to replace the corresponding section in the example, not a complete Application. `recurse` instructs Argo CD to read subdirectories; do not enable it at the root of a repository containing multiple applications or YAML files meant for other purposes. Directory sources also support include/exclude filtering. [Directory](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/)

### 6.4. Recognizing Helm and Kustomize Structure

For a chart stored in Git, `path` points to the chart directory and `source.helm` holds the rendering configuration. For a chart fetched directly from a Helm repository, use `chart` to select the chart; `targetRevision` means the chart version, and no Git path is used to select the chart. Argo CD uses Helm to render manifests, while Argo CD manages the deployment lifecycle. [Helm](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/)

For Kustomize, `path` typically points to an environment overlay. `source.kustomize` contains customizations supported by Argo CD; the kustomization file inside the source itself remains a key input. For example, `source.kustomize.namespace` is an input to namespace transformation and must be read alongside the destination namespace. [Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/)

Key takeaway when reading an Application: child fields under source change **how manifests are generated**. The rendered output is the resource configuration that Argo CD compares against the cluster.

### 6.5. Singular `source` vs. Plural `sources`

Multi-source Applications use `spec.sources`, which is a list of sources to combine. When `sources` is declared, the singular `source` field is ignored; do not specify both assuming they will be merged. This is a way to combine inputs for a single application, not a way to bundle unrelated applications into one Application. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/)

The current example only uses `source`. If you later use a chart from one place and values from another Git repository, review every source, revision, and values reference mechanism rather than looking only at the first URL.

## 7. `spec.destination`: Selecting the Target Cluster and Namespace

`destination.server` is the Kubernetes API address used to identify a cluster registered in Argo CD. The value `https://kubernetes.default.svc` selects the local cluster under standard setups. It is not the Argo CD UI address, not the application's Service URL, and not a Git address.

You can select a cluster by its registered name via `destination.name` instead of `server`. The two are mutually exclusive alternatives; do not declare both expecting Argo CD to cross-check the name and URL. The official API types describe destination along with all Application configuration fields. [Application API types](https://raw.githubusercontent.com/argoproj/argo-cd/v3.6.3/pkg/apis/application/v1alpha1/types.go)

`destination.namespace` supplies the namespace for namespaced resources that lack `metadata.namespace` in their manifests. It does not automatically overwrite an already-present namespace, and it does not turn cluster-scoped resources like ClusterRole into namespaced resources. With Helm/Kustomize, inspect the rendered output because the renderer may already set namespaces.

In the example, `CreateNamespace=true` requests creating the destination namespace during sync if it does not yet exist. The namespace must be specified in `destination.namespace`; Argo CD still needs permission to perform that action. Another option is pre-provisioning namespaces via a platform process or managing a separate Namespace manifest. Do not assume that "specifying destination namespace" means the namespace already exists as soon as the Application is saved. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace)

Changing `destination` is not a data migration procedure. For example, changing `gitops-demo` to `gitops-prod` does not move PVCs, database data, DNS records, or traffic routing; that is a destination change that must be designed as a separate deployment.

## 8. `spec.syncPolicy`: Policies Alongside Source and Destination

In the lab manifest, `syncPolicy` only has `syncOptions`; omitting `automated` means automated sync is not enabled. The controller can still read the source, compare states, and report differences. Observation does not require enabling automatic change application.

A common automated configuration looks like:

```yaml
syncPolicy:
  automated:
    enabled: true
    prune: false
    selfHeal: false
  syncOptions:
    - CreateNamespace=true
```

This snippet illustrates the structure, not an instruction to change the lab configuration immediately. `enabled` turns automated sync on/off; `prune` controls deleting resources no longer declared in the source; `selfHeal` allows automatically remediating cluster-side drift under the automated sync mechanism. These options are not synonymous. Notably, `automated: {}` can enable auto-sync, so do not add an empty object as a harmless placeholder. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)

`syncOptions` is a list of `OptionName=value` strings, distinct in type from the booleans inside `automated`. Fields such as `retry` or `ignoreDifferences` also have their own placement and meaning; add them when you have a clear requirement rather than copying every option from a reference manifest.

## 9. Declarative Manifests Differ from Running Object Exports

When fetching an Application with `kubectl ... -o yaml`, you normally see extra fields such as `uid`, `resourceVersion`, `creationTimestamp`, `managedFields`, and `status`. This is not a set of fields to copy verbatim into your declarative file in Git.

A declarative manifest should focus on identity, metadata you manage, and the desired spec. If exporting from a cluster to begin managing in Git, strip the appropriate runtime fields and determine who manages each part. For an Application generated by an ApplicationSet, direct spec edits can also be reverted to the template by the ApplicationSet controller; the proper place to edit is usually the configuration generating the Application.

`status` can show sync status, health, conditions, resource lists, and operation results. This information helps explain what is happening, not serve as input to force an application healthy. A newly saved Application may still report a source error or have no workloads yet because it has not been synced.

Therefore, read in two passes: first check whether metadata/spec match the intent, then check whether status confirms the controller processed that intent or points to an error that needs fixing.

## 10. Hands-On Practice: Inspecting the Structure

### 10.1. Prepare the Right Context and Schema

The Kubernetes commands below run against the **cluster where Argo CD is installed**. You need permission to view CRDs, view/create Applications in the lab namespace, and an Argo CD account with permission to read applications.

```bash
kubectl config current-context
kubectl get crd applications.argoproj.io
kubectl explain application.spec --api-version=argoproj.io/v1alpha1
kubectl explain application.spec.source --api-version=argoproj.io/v1alpha1
```

`explain` reads the schema advertised by the API server, which is useful when the documentation you are reading is newer than the installed CRD. If the API does not recognize Application or lacks expected fields, check the installation and CRD of the running version first.

### 10.2. Validate and Save the Application

After replacing the URL and confirming the project and repository are ready, run:

```bash
kubectl apply --dry-run=server -f application.yaml
kubectl apply -f application.yaml
kubectl -n argocd get application first-web -o yaml
```

Server dry-run validates the request against the API server and corresponding admission/validation checks, but does not run Argo CD's full reconciliation loop. It does not prove the repository is readable, the path renders cleanly, destination permissions are sufficient, or the workload works. The real apply step in the example only saves a manual Application configuration; it is not yet a workload sync command.

### 10.3. Read Back Through Argo CD

With the CLI logged in to the right server:

```bash
argocd app get first-web --app-namespace argocd --refresh
argocd app get first-web --app-namespace argocd -o yaml
```

`--refresh` requests refreshing the observation; YAML format displays all fields of the Application. Cross-check project, repo, revision, path, destination, and policy against the reviewed file. Then read conditions along with sync/health to understand the processing result. [argocd app get](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_get/)

If the workload does not exist yet, `OutOfSync` before the first sync can match the manual intent. If there is a repository, project, or render error, resolve the error first. Only after reviewing the generated manifests and diff should you proceed to the sync step according to the lab deployment procedure.

## 11. Common Misconceptions to Spot During Review

| Claim in a review session | How to verify |
| --- | --- |
| "The namespace is `argocd`, so the Pods are there too" | Read metadata namespace and destination namespace separately |
| "Naming the Application `first-web` creates a Deployment with the same name" | Check the names in the workload manifests or rendered output |
| "The repository is on my machine, so Argo CD can read it" | Check the remote URL, pushed revision, path, and access credentials |
| "Having the right project name means all permissions are granted" | Check AppProject restrictions, user permissions, and destination cluster permissions |
| "Adding labels to the Application gives the Pods those labels" | Inspect the metadata of the rendered workload |
| "Just declaring `destination.namespace` creates the namespace" | Check whether the namespace exists, has a Namespace manifest, or uses an appropriate sync option |
| "Applying the Application succeeded, so the app is running" | Read conditions, operation, sync, health, then inspect the workload |
| "Adding `source` alongside `sources` adds one more source" | Choose the proper source model; do not expect the two fields to be combined |
| "Changing destination automatically moves the app and data" | Plan deployment at the new destination along with handling data and old resources |

To self-check, answer four questions using your lab file: where is the Application object stored; from which location and revision are manifests pulled; to which cluster/namespace is the workload sent; and who or what mechanism is allowed to initiate sync? Then point out which part must change to update an image and which part must change to switch repositories. When you can answer using the exact fields, you have the foundation to read and review more complex Applications using Helm, Kustomize, or multiple sources.
