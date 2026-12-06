# Choosing the Repository, Revision, Path, and Target Namespace

## Lesson Objectives

After this lesson, you will be able to select the right configuration source and destination for a first Application, explain the meaning of repository/revision/path/namespace, and verify that those choices produce the intended set of manifests before deployment.

This lesson belongs to the **First Application** chapter of the `DEVOPS_ARGO_CD` module. The goal is to connect the desired state in Git with the right Kubernetes environment, laying the foundation for creating Applications, inspecting diffs, and syncing in subsequent lessons.

## 1. An Application Must Specify Both Source and Destination

Start with this set of details:

```text
Source:      repository + revision + path + rendering settings if any
Destination: cluster + namespace
Permissions: project and appropriate deployment identity
```

| Question | Field Usually Read in Application |
| --- | --- |
| Where to read configuration from? | `spec.source.repoURL` |
| Which version to read? | `spec.source.targetRevision` |
| Which directory to read? | `spec.source.path` for Git sources |
| Which cluster to send resources to? | `spec.destination.server` or `name` |
| Which target namespace to use? | `spec.destination.namespace` |
| Which permission scope does the Application belong to? | `spec.project` |

These fields are described in the [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

```mermaid
flowchart LR
    R[Repository] --> V[Selected revision]
    V --> P[Path and rendering tool]
    P --> M[Desired manifests]
    M --> C[Target cluster]
    C --> N[Namespace and managed resources]
```

Every step can be syntactically valid yet wrong in intent. For example, a valid repository where you select the prod overlay for a dev Application can still render successfully. Therefore, you must verify the meaning of the entire set of inputs, not merely whether the UI accepts creating the Application.

## 2. Choose the Repository Containing Deployment Configuration

Argo CD needs a source containing manifests or configuration that can render into Kubernetes resources. An application source-code repository may not contain suitable deployment content.

Example structure:

```text
catalog-deploy/
├── apps/
│   └── catalog/
│       ├── base/
│       └── overlays/
│           ├── dev/
│           └── prod/
└── docs/
```

If the dev Application needs the dev overlay, the repository is the one containing the full tree above; the path will specifically select `apps/catalog/overlays/dev`.

### A Repository URL Is Not a File-Viewer URL

A Git clone URL looks like:

```text
https://git.example.com/platform/catalog-deploy.git
```

A browser URL like the following is usually not the `repoURL` value to use:

```text
https://git.example.com/platform/catalog-deploy/blob/main/apps/catalog/deployment.yaml
```

The branch and directory need to go into separate fields. Separating these parts allows Argo CD to resolve the revision and fetch the source properly.

### Public and Private Require Different Access Conditions

A public repository can be convenient for a first lesson because it reduces credential-related variables. A private repository requires configuring authentication, trust, and appropriate read permissions in Argo CD. Git credentials on your laptop are not automatically transferred into the repo-server Pod. [Private Repositories](https://argo-cd.readthedocs.io/en/stable/user-guide/private-repositories/).

Verify:

- The repository belongs to the right organization and lab purpose.
- Argo CD is permitted to read that source.
- The URL, HTTPS/SSH protocol, and trust configuration are appropriate.
- Reviewers know what kinds of resources this directory can generate.

An AppProject can also restrict which repositories may be used. Being able to read Git does not mean the project will allow the Application to use that source. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

## 3. Choose the Revision Based on How You Want Changes Delivered

For a Git source, `targetRevision` selects a Git reference. Basic options:

| Option | Example | Behavior to Understand |
| --- | --- | --- |
| Branch | `main` | The target can change as the branch head moves |
| Symbolic reference | `HEAD` | Resolves to the corresponding reference of the repository |
| Tag | `release-1.4.2` | Uses the commit pointed to by the tag; stability depends on tag policy |
| Commit SHA | A verified full SHA | Selects a specific configuration version |

Argo CD supports tracking branches/tags and pinning commits. When pinning a commit, changes on a branch do not automatically move the Application to the new commit; the selected revision must be updated. Override parameters must still be factored into the configuration inputs. [Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

### Track a Branch

```yaml
targetRevision: main
```

Appropriate when the workflow defines that commits merged into `main` become the desired state for that Application. Verify that the branch actually exists; do not assume every repository uses the name `main`.

### Pin a Commit

```yaml
# Replace with an actual verified SHA; this is an illustrative value
# targetRevision: <FULL_COMMIT_SHA>
```

Pinning helps a practice run reproduce the exact same source version. It does not lock every external input: image tags can change content, remote bases can move, or values can be overridden elsewhere.

Git tags can also be moved if administrators allow it. If you need strict identity, a commit SHA combined with an immutable artifact policy provides a clearer foundation.

### Git Revision Differs from Image Version

```text
targetRevision: main
image: registry.example.com/catalog-api:1.4.2
```

These two values select two different things. Argo CD can track `main`, while the manifest there still requests image `1.4.2`. A new image appearing in the registry does not automatically change Git or the Application.

When a branch and a tag share the same name, use explicit references per repository strategy, or pin a resolved commit, to avoid reading the wrong source.

## 4. Choose the Path Based on Actual Configuration Type

For a Git source, `path` is a directory relative to the repository root at the selected revision.

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

The path is not a disk path on your laptop and not a namespace name. The directory must exist at the exact revision, not merely in an uncommitted local working tree.

| Configuration Type | Where Should Path Point? | What to Check |
| --- | --- | --- |
| Plain YAML | Directory containing the manifests to manage | Files read, inclusions/exclusions, and recursion |
| Kustomize | Environment overlay | `kustomization.yaml`, bases, and related patches |
| Helm chart in Git | Chart directory | `Chart.yaml`, values, and dependencies |

Argo CD can detect Helm from `Chart.yaml`, Kustomize from an appropriate kustomization file, and otherwise process as a directory. Explicit source configuration can affect detection. [Tool Detection](https://argo-cd.readthedocs.io/en/stable/user-guide/tool_detection/).

### For Plain YAML

A directory application reads files directly inside the configured path by default; it does not automatically include all subdirectories. When recursion is needed, explicitly select the option and verify its scope. [Directory Applications](https://argo-cd.readthedocs.io/en/stable/user-guide/directory/).

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: manifests/dev
  directory:
    recurse: true
```

This is an illustrative snippet. Enabling recurse on a large tree may pull unintended manifests into the same Application. If a path contains Helm/Kustomize, do not force directory mode to read unrendered templates.

### For Kustomize

Select `apps/catalog/overlays/dev`, not the shared base just because the Deployment file is there. The overlay reflects the dev environment's transformed namespace, replicas, image, or configuration.

### For a Helm Repository

A chart stored in Git and a chart fetched from a Helm repository are two different source forms. For a chart from a Helm repository, the Application uses `chart` and `targetRevision` to select the chart version; it does not read `path` in the Git-directory sense. [Application Source Reference](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

## 5. Choose the Cluster Before Choosing the Namespace

A namespace only has meaning once you know which cluster it is in. Two clusters can both have a `demo-app` namespace while running completely independent workloads.

Deploying into the same cluster where Argo CD runs can use:

```yaml
destination:
  server: https://kubernetes.default.svc
  namespace: demo-app
```

This address refers to the internal cluster of the Argo CD instance, not whichever cluster is currently selected on your laptop. For an external cluster, there must be a corresponding entry and access credentials in Argo CD. [Choosing the Deployment Cluster](https://argo-cd.readthedocs.io/en/stable/getting_started/).

You can reference a registered cluster by name:

```yaml
destination:
  name: dev-east
  namespace: demo-app
```

Choose one of the two fields, `name` or `server`. The name `dev-east` must match the Argo CD instance's record, not necessarily matching a kubeconfig context by default.

Some inspection commands:

```bash
argocd cluster list
kubectl config get-contexts
```

The first list belongs to Argo CD; the second belongs to the Kubernetes client configuration. Do not match values just because the names look similar.

## 6. Choose the Target Namespace and Determine Who Creates It

The Application's namespace differs from the workload's namespace:

```yaml
metadata:
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
```

- `argocd` is where the Application resides in common installation examples.
- `guestbook-lab` is where the workload is expected to be deployed.

There are three common ways for the target namespace to exist:

| Approach | Responsibility |
| --- | --- |
| Pre-created namespace | Operator or platform layer creates it |
| Managed Namespace manifest | Declarative source manages the namespace lifecycle |
| `CreateNamespace=true` | Application creates the destination namespace during sync if missing, given appropriate permissions |

If preparing beforehand for an in-cluster lab:

```bash
kubectl --context kind-argocd-lab get namespace guestbook-lab
kubectl --context kind-argocd-lab create namespace guestbook-lab
```

Run the create command only when the namespace does not yet exist. If using a different target cluster, use the target cluster's context to inspect and create, not the management cluster's context by default.

Example of the sync option to create the namespace:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

This option applies to the namespace specified in destination and still requires permissions. It does not automatically create arbitrary namespaces appearing inside child manifests. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/).

### Namespaces in Manifests Must Match Intent

If a manifest explicitly specifies `metadata.namespace: prod`, destination `guestbook-lab` is not a mechanism to redirect all of them to lab. Inspect the rendered manifests and ensure namespaces are accurate or omitted so the destination is used as intended.

Cluster-scoped resources such as CRDs or ClusterRoles are not restricted to a namespace just because the Application has a destination namespace. If the first lesson only needs a Deployment and Service, verify the source does not generate additional unexpected resource kinds.

## 7. Example Selection Set for the First Application

Argo CD documentation uses an example repository with a `guestbook` directory for illustration. It can be used in the lab once you have checked the manifests and image compatibility with node architecture. [Sample App in Getting Started](https://argo-cd.readthedocs.io/en/stable/getting_started/).

| Field | Illustrative Choice | Reason |
| --- | --- | --- |
| Application name | `guestbook-lab` | Distinguishes it from other environments |
| Project | `default` in a permission-checked lab | Focuses on the initial source/destination flow |
| Repository | `https://github.com/argoproj/argocd-example-apps.git` | Official example source used in documentation |
| Revision | `HEAD` for the initial walkthrough | Easy to follow; record the resolved commit |
| Path | `guestbook` | Selects only the sample manifest set |
| Cluster | `https://kubernetes.default.svc` | Uses the same lab cluster |
| Namespace | Pre-prepared `guestbook-lab` | Separates workload from management namespace |
| Sync policy | Manual | Inspect manifests/diff before first sync |

An Application expressing that selection set:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: guestbook-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://github.com/argoproj/argocd-example-apps.git
    targetRevision: HEAD
    path: guestbook
  destination:
    server: https://kubernetes.default.svc
    namespace: guestbook-lab
  syncPolicy: {}
```

This sample is for reading the decisions in one place; creating the Application and syncing must follow your lab procedure. If `default` is restricted in your environment, select an authorized lab project instead of altering project permissions just to make the sample run.

`HEAD` is a moving selection. To pin a practice run, resolve an actual verified commit and use that SHA. Do not copy a random SHA string or a nonexistent example value.

## 8. Inspect the Source Before and After Creating the Application

If you have local Git, you can check remote references or clone the repository to read the data:

```bash
git ls-remote https://github.com/argoproj/argocd-example-apps.git HEAD
git clone https://github.com/argoproj/argocd-example-apps.git
git -C argocd-example-apps rev-parse HEAD
git -C argocd-example-apps ls-tree --name-only HEAD guestbook
```

The clone command creates a local copy in the current working directory; choose an appropriate location for the lab. Results only confirm the client environment. Argo CD still needs to access the source from its own environment.

Read the resources under the chosen path. If using Kustomize or Helm, also inspect auxiliary inputs and rendered output with the appropriate tool. Identify names, namespaces, images, Service types, and resources with effects outside the namespace.

After the Application exists, you can inspect:

```bash
argocd app get guestbook-lab
argocd app manifests guestbook-lab
argocd app diff guestbook-lab
```

`argocd app manifests` lets you inspect the Application's manifests. Reviewing rendered manifests checks the inputs Argo CD actually uses, rather than relying only on files on your laptop. [app manifests Command](https://argo-cd.readthedocs.io/en/stable/user-guide/commands/argocd_app_manifests/).

Verify:

- Do the source URL/path match what was selected?
- What are the desired revision and the actual resolved commit?
- Does the rendered output contain the expected objects?
- Is the final namespace appropriate?
- Does the diff include unexpected resources or collide with another application?

If manual sync has not been performed yet and the workload does not exist, the Application may report `OutOfSync`/`Missing`. That is different from an error failing to fetch the source or failing to render manifests.

## 9. When Filling Out the UI, Map Fields Back to YAML

UI names and layouts may vary by version, but the meaning to cross-check remains:

| UI Group | Information to Select |
| --- | --- |
| General | Application name, project, sync policy |
| Source | Repository URL, revision, path, and related tool/settings |
| Destination | Cluster and namespace |

Before creating, review the entered configuration and confirm the values correspond to `spec.source` and `spec.destination`. Do not select the `argocd` management namespace just because it appears in your terminal.

If the UI auto-detects a tool different from expectations, inspect the path contents and explicitly set source fields. For example, a chart directory needs to be rendered with Helm; reading it as plain YAML may produce invalid templates.

Values suggested by the UI do not replace your judgment about source and environment. A path dropdown may list both dev and prod, but permission to select does not mean every path is appropriate for the current lab.

## 10. Seemingly Small Changes Can Alter the Deployment Scope

| Change | Impact to Anticipate |
| --- | --- |
| `main` to a commit SHA | Stops following subsequent commits on the branch until revision changes |
| Path from dev overlay to prod | May change image, replicas, Secret references, and resources |
| Path from a subdirectory up to root | May detect the wrong tool or expand the manifest set |
| Enable directory recurse | May pull additional resources in subdirectories into the Application |
| Change destination cluster | Changes the Kubernetes API where resources will be applied |
| Change namespace | Changes the identity of many namespaced resources, not just display location |

Changing the cluster or namespace of an Application that already manages resources requires separate lifecycle planning. Do not treat it like renaming a local directory; old resources, ownership, and related data must also be handled according to policy.

## 11. Diagnose by Each Choice

| Symptom | Check First |
| --- | --- |
| Repository cannot connect | Clone URL, network, credentials, and Argo CD trust |
| Revision not found | Does the reference exist and is there read access? |
| Path does not exist | Path at the right revision, casing, has data been committed? |
| Rendered wrong environment | Is it pointing to the right overlay/values and overrides? |
| Files in subdirectories not visible | Source type and recursion option |
| Destination not permitted | AppProject, cluster registration, and permission scope |
| Namespace not found during sync | Has the namespace been prepared or is CreateNamespace configured properly? |
| Resources appear outside expected namespace | Explicit namespace in manifests and cluster-scoped resources |
| Registry has a new image, yet Application still matches | Have the manifests/selected revision updated the image reference? |

A `Forbidden` error is not solved by arbitrarily picking a broad-permission project. Identify which policy layer rejected the request and whether the source/destination falls within the granted scope.

## 12. Source and Destination Decision Exercise

Suppose repository `catalog-deploy` has two overlays dev/prod on branch `main`. The dev Application tracks commit A, while new changes exist only locally or on a feature branch. The dev namespace is on cluster `lab`, whereas the user's machine currently has context `prod-admin` selected.

1. Why can local changes not appear yet in manifests read by Argo CD?
2. If commit A is pinned, will merging commit B into `main` automatically update the Application?
3. Does a path name containing `dev` guarantee the destination is the `lab` cluster?
4. Where might running `kubectl create namespace` with the current context create the namespace?
5. What should be checked if the dev overlay still generates `metadata.namespace: prod`?

Hint: the source must exist on the remote/tracked revision; pinned commits must be updated; source and destination are separate choices; context controls the Kubernetes client; rendered output and namespaces must be reviewed before sync.

You complete the lesson when you can accurately describe **which repository to read, at which revision, from which path, what manifests it produces, and to which cluster/namespace it delivers them**. This clear set of choices makes creating the Application and syncing straightforward to verify.
