# Relationship Between Git, Manifests, Applications, and Kubernetes Resources

## Lesson Objectives

This lesson helps you trace a change from a Git commit to running resources; distinguish configuration files from objects in the cluster; understand the role of `Application`; and pinpoint which source to fix when configuration, rendered output, or live state does not behave as intended.

This is foundational knowledge for the `DEVOPS_ARGO_CD` module: using Git to manage desired state and Argo CD to reconcile and deliver Kubernetes applications. The model in this lesson also supports learning ApplicationSet, Helm/Kustomize, drift, and configuration recovery in subsequent steps.

## 1. Four Concepts Residing at Different Layers

| Concept | What is it? | Example |
| --- | --- | --- |
| Git | System storing and version-controlling configuration sources | Deployment repository with `main` branch and commit history |
| Manifest | Kubernetes resource declaration, written directly or generated from configuration | YAML Deployment and Service |
| Application | Argo CD object connecting a configuration source to a deployment target and policy | `catalog-dev` reads the dev overlay and manages resources in the corresponding namespace |
| Live resources | Objects already existing in the Kubernetes API | Actual Deployment, Service, ReplicaSet, and Pods |

`Application` is also a Kubernetes resource, belonging to Argo CD's extended API. Its role is to declare how a set of other resources is managed. An `application.yaml` file stored in Git only becomes an active Application object after it is created or updated in a cluster that has Argo CD and the required CRDs. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

For instance, a repository can hold both Application files and Deployment configurations. Argo CD does not automatically know the entire contents of every repository: an Application must be registered with the source, revision, and path to process.

## 2. Data Flow from Git to Workloads

```mermaid
flowchart TD
    G[Git: repository and revision] --> S[Application selects source and path]
    S --> R[Render YAML, Helm, or Kustomize]
    R --> D[Desired manifests]
    D --> C[Argo CD compares and syncs per policy]
    L[Live resources in Kubernetes API] --> C
    C -->|Create, update, or prune when permitted| L
    L --> K[Kubernetes controllers]
    K --> W[ReplicaSet, Pods, and operational state]
    W -->|Observed via Kubernetes API| L
```

The following mental model can be used:

```text
desired = Render(source at revision, path, parameters, dependent inputs)
live    = Actual resources observed in the target cluster
diff    = Differences per Argo CD comparison rules
sync    = Bring resources to desired per granted policy and permissions
```

This is a conceptual description, not an API formula. The render step determines the final YAML reconciled; simply opening one input file is insufficient to conclude exactly what will be deployed.

For example, the base declares one replica while the dev overlay overrides it to two. If the Application points to the overlay, the target state is two replicas. Editing the base and looking only at the base can mislead an operator about the final configuration.

Argo CD provides rendering, comparison, and synchronization mechanisms, while Kubernetes controllers execute the behavior of each resource kind. [Argo CD Architecture](https://argo-cd.readthedocs.io/en/stable/operator-manual/architecture/).

## 3. How Does Git Determine Which Configuration Version?

For a Git source, three key pieces of information are:

```yaml
source:
  repoURL: https://git.example.com/platform/catalog-deploy.git
  targetRevision: main
  path: apps/catalog/overlays/dev
```

- `repoURL` selects the repository.
- `targetRevision` selects the Git reference, such as a branch, tag, or commit.
- `path` selects the source directory inside the repository at the chosen revision.

The `main` branch can continue receiving commits. When an Application tracks this branch, the target configuration version can change along with the branch. If pinned to a commit SHA, new changes on `main` will not automatically move the Application to the new commit; the tracked revision must be updated. Application override parameters remain inputs to check as well. [Revision Tracking Strategies](https://argo-cd.readthedocs.io/en/stable/user-guide/tracking_strategies/).

`targetRevision: main` does not mean using the `main` image tag. The Git revision selects the configuration version; the `image` field in the manifest selects the container image. The two versions may be linked through CI processes, but they are not automatically identical.

Example:

```text
Source commit A → CI builds image catalog-api:1.4.2
Config commit B → updates manifest to use image catalog-api:1.4.2
Application     → tracks config repository at commit B
```

If CI builds a new image without updating the configuration source, the target state can still retain the old image. Similarly, pushing a file to a feature branch does not cause an Application tracking `main` to deploy that change.

To trace a release, record both the configuration revision and the image identity. Digests or immutable tags help avoid having the same image reference point to different contents over time.

## 4. Input Manifests vs. Rendered Manifests

Kubernetes manifests are usually YAML or JSON, describing resource kind, metadata, and configuration. When submitted to the Kubernetes API, this declaration is used to create or update objects. Live objects also contain system-generated fields and controller-updated status. [Objects In Kubernetes](https://kubernetes.io/docs/concepts/overview/working-with-objects/).

In a repository, configuration can take one of the following forms:

| Source format | Common inputs | Output that matters |
| --- | --- | --- |
| Raw YAML | `deployment.yaml`, `service.yaml` | Objects read from the source directory |
| Kustomize | Base, overlay, patches, `kustomization.yaml` | Objects after merging and transformation |
| Helm | Chart, values, and parameters | Objects after templates are rendered |

With Kustomize, the Application typically points to the desired overlay. When `kustomization.yaml` exists in the appropriate source, Argo CD detects and renders it using Kustomize. [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

With Helm, Argo CD uses Helm to generate manifests; sync lifecycle belongs to Argo CD. Therefore, deployment activity cannot be inferred solely by looking for a manually installed Helm release. [Helm in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/helm/).

Inspect rendered output when using patches, values, or overrides. If values specify `replicaCount: 2` while a higher-precedence parameter sets another value, the standalone values file does not fully represent the target state.

## 5. End-to-End Example: One Repository, One Overlay, One Application

The following example illustrates the data structure. Git and image addresses are samples and must be replaced with real sources if practiced. It assumes Argo CD is installed in namespace `argocd`, has repository access, and namespace `catalog-dev` already exists on the target cluster.

```text
catalog-deploy/
├── argocd/
│   └── catalog-dev.yaml
└── apps/
    └── catalog/
        ├── base/
        │   ├── deployment.yaml
        │   ├── service.yaml
        │   └── kustomization.yaml
        └── overlays/
            └── dev/
                └── kustomization.yaml
```

### 5.1. Base Defines Shared Resources

File `apps/catalog/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-api
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-api
  template:
    metadata:
      labels:
        app: catalog-api
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:1.4.1
          ports:
            - name: http
              containerPort: 8080
```

File `apps/catalog/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

File `apps/catalog/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

These manifests are abbreviated to highlight data relationships. In production operations, add appropriate application configurations such as resources and probes.

### 5.2. Overlay Defines Dev Configuration

File `apps/catalog/overlays/dev/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: catalog-dev
resources:
  - ../../base
replicas:
  - name: catalog-api
    count: 2
images:
  - name: registry.example.com/catalog-api
    newTag: 1.4.2
```

The rendered output includes a Deployment and a Service in namespace `catalog-dev`. The final Deployment uses two replicas and image `1.4.2`, even though the base still specifies one replica and image `1.4.1`.

There is no need to store an extra copy of post-render manifests in the same management flow just so Argo CD can read the overlay. If an organization chooses a workflow storing rendered manifests in a separate repository, clearly identify which repository the Application actually tracks.

### 5.3. Application Connects Overlay to Target Cluster

File `argocd/catalog-dev.yaml`:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-dev
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/platform/catalog-deploy.git
    targetRevision: main
    path: apps/catalog/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-dev
  syncPolicy: {}
```

`server: https://kubernetes.default.svc` in this example selects the cluster where Argo CD runs. `metadata.namespace: argocd` is where the Application resides; `destination.namespace: catalog-dev` is the target for workloads. The overlay also sets namespace `catalog-dev`, so both align.

For namespaced resources, destination supplies the namespace when the manifest does not specify its own; it does not automatically overwrite every namespace explicitly written in manifests. Cluster-scoped resources, such as ClusterRoles, do not become namespaced just because the Application declares a destination namespace. [Source and Destination Fields](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

The example does not enable automated sync yet. You can create the Application via `kubectl apply` in the management cluster context, then inspect and sync through the UI/CLI per workflow. The Application file in `argocd/` is not inside the workload `path`, so it is not automatically read by this overlay merely because it shares the same repository.

## 6. Which Objects Appear in the Cluster?

After creating the Application and syncing successfully, two groups of objects should be distinguished:

```text
Namespace argocd
└── Application/catalog-dev

Namespace catalog-dev
├── Deployment/catalog-api       ← declared from source
│   └── ReplicaSet/...           ← managed by Deployment controller
│       ├── Pod/...              ← managed by ReplicaSet controller
│       └── Pod/...
└── Service/catalog-api          ← declared from source
```

Deployment describes the desired Pod template and replica count. Kubernetes uses controllers to create and maintain dependent resources. In this example, Git does not need to contain individual Pods with auto-generated names. Ownership relationships between Kubernetes objects can be expressed via `ownerReferences`; this mechanism also relates to garbage collection. [Owners and Dependents in Kubernetes](https://kubernetes.io/docs/concepts/architecture/garbage-collection/).

Argo CD can display a resource tree containing the Deployment, ReplicaSet, and Pods for visibility. A Pod appearing in the tree does not mean the user declared that Pod directly in Git.

Nor should you assume the Application is the Kubernetes owner of all workloads via `ownerReferences`. Argo CD's tracking relationship and Kubernetes's owner/dependent relationship are separate mechanisms.

## 7. How Does Argo CD Know Which Resources Belong to an Application?

Argo CD has resource tracking mechanisms using annotations or labels depending on configuration. Example of annotation tracking:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: catalog-dev:apps/Deployment:catalog-dev/catalog-api
```

This structure associates the Application with the resource's group, kind, namespace, and name. When diagnosing, check which tracking method is active in the system; an Application name matching a namespace name is not an ownership mechanism. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

In the target cluster, a resource is matched by an identity such as:

```text
group=apps
kind=Deployment
namespace=catalog-dev
name=catalog-api
```

The filename `deployment.yaml` is not the identity of the Deployment in Kubernetes. This yields two practical consequences:

- Renaming the file while keeping the rendered output and object identity intact may leave the workload unchanged.
- Changing `metadata.name` creates a different identity; the resource with the old name may need to be pruned per policy.

Each live object also has a Kubernetes-assigned UID. Deleting and recreating an object with the same name does not preserve the old UID. Therefore, tracing a recreation event should not rely solely on names.

A namespace can contain resources from multiple Applications or resources created by other means. Do not assume every object in `catalog-dev` belongs to `Application/catalog-dev`.

## 8. Why Does Live YAML Differ from Git Without Necessarily Being an Error?

After the API server accepts a manifest, the live object may contain:

- System-generated metadata, such as UID, resource version, and creation timestamp.
- Default values or fields added by admission webhooks/controllers.
- `status` reflecting current conditions.
- Changes belonging to fields managed by other controllers.

Argo CD compares state using its own rules; it is not a verbatim diff of two YAML files. Distinguish meaningful differences in desired state from cluster-generated operational data. The concepts of target state and live state are covered in [Core Concepts](https://argo-cd.readthedocs.io/en/stable/core_concepts/).

For example, `status.availableReplicas: 2` updated by Kubernetes does not need to be copied back to Git. Conversely, an image modified directly from `1.4.2` to `1.4.0` is a configuration change requiring investigation if Git still requests `1.4.2`.

If an HPA is present, decide whether to manage `replicas` from Git or delegate that field to the autoscaler and configure comparison appropriately. Ignoring a difference must be based on clear field ownership; overly broad ignores can suppress essential drift signals.

Do not export an entire live object and commit it verbatim as the standard manifest. First strip system-managed metadata and identify the declarations you genuinely intend to own.

## 9. One Change Can Affect Multiple Applications

One repository can hold multiple applications or environments. One directory can also be used by multiple Applications with different targets or parameters. There is no mandatory rule that "one repository equals one Application."

For instance, if a prod overlay is later added referencing `../../base`, editing the base can affect both dev and prod rendered outputs. Impact also depends on which revision each Application tracks and each overlay's patches. Reviews should inspect consumers of shared configurations, not just the name of the modified directory.

An Application can also combine multiple sources via `spec.sources`, such as an external chart combined with values stored in Git. When `sources` is used, the singular `source` field is ignored. Multiple sources help join related inputs; do not use it to arbitrarily lump independent applications together. [Multiple Sources for an Application](https://argo-cd.readthedocs.io/en/stable/user-guide/multiple_sources/).

ApplicationSet adds a layer generating Applications from generators and templates. If an Application is managed by an ApplicationSet, locate the template source when making persistent changes to the generated configuration. [ApplicationSet Introduction](https://argo-cd.readthedocs.io/en/stable/operator-manual/applicationset/).

## 10. What Effect Do Additions, Edits, and Deletions in Git Have?

| Action | How might desired state change? | What to verify |
| --- | --- | --- |
| Add manifest and include in render inputs | New object appears | Is the manifest actually read by the current source? |
| Change image in tracked overlay | Deployment's Pod template changes | Has Argo CD picked up the revision and shown a diff? |
| Edit file without changing rendered output | Target object set may remain unchanged | Compare final manifests |
| Remove manifest from render set | Old object is no longer in desired | Is pruning requested or permitted? |
| Move overlay to another path | Old source path may become invalid | Was the Application updated alongside the change? |
| Edit live Deployment directly | Git and live may diverge | Who owns the change and what is the self-heal policy? |

Auto-sync, self-heal, and prune are separate options. Deleting a file from Git does not automatically delete the resource; consider policy and sync operations. [Automated Sync Policy](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/).

Deleting the Application itself is a different scenario from deleting a workload manifest. Depending on deletion method and associated finalizers, managed resources may be retained or deleted via cascading deletion. You cannot infer the outcome merely from an Application file disappearing from a repository; you must also know which component manages that Application object. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

## 11. Tracing Back to the Source When Results Do Not Match Expectations

A useful inspection order goes from Application to rendered output to live resources:

1. Identify the exact Application and cluster; read source, revision, path, and destination.
2. Identify the actual revision currently compared or synced.
3. Inspect post-render manifests, including effects of values, patches, and overrides.
4. Inspect the diff against live resources.
5. Check the sync operation and Kubernetes resources if the operation failed or the workload is not ready.

Example inspection commands, assuming the CLI is connected to the right Argo CD instance and `kubectl` uses the right context:

```bash
argocd app get catalog-dev
argocd app manifests catalog-dev
argocd app diff catalog-dev
kubectl get application catalog-dev -n argocd -o yaml
kubectl get deployment catalog-api -n catalog-dev -o yaml
kubectl get pods,services -n catalog-dev
```

These commands inspect different layers. `argocd app manifests` views the Application's manifest side; `kubectl get deployment` shows the object currently present in the selected Kubernetes context. If the two tools point to different systems, the operator's comparison is wrong from the start.

For example, you see Git lists image `1.4.2` while the cluster still runs `1.4.1`. Causes could include editing the wrong branch, Application pinning an old commit, path pointing to the wrong overlay, an override selecting a different image, not syncing yet, or a failed sync. Before hotfixing, pinpoint which layer prevented the change from progressing.

## 12. Self-Check Your Mental Model

Using the lesson's example, answer:

1. Why does the base specify one replica while desired has two?
2. Does committing `notes/deployment.yaml` to the repository automatically create a Deployment?
3. Does an Application in namespace `argocd` require its workloads to also be in `argocd`?
4. Do you need to commit YAML for the two Pods spawned by the Deployment?
5. Does renaming `deployment.yaml` to `api.yaml` necessarily create a new Deployment?
6. Why might editing the dev overlay leave prod unchanged?

Answer hints:

1. The dev overlay participates in rendering and changes the replica count to two.
2. It only has an effect if the file belongs to inputs the Application actually processes.
3. No; where the Application resides and where workloads reside are two separate settings.
4. Not in this model; Kubernetes controllers create and maintain Pods from the Deployment declaration.
5. No; consider object identity and manifest output, not just filenames.
6. Prod may read a different overlay or revision; check the corresponding Application.

When reading a deployment configuration, identify all four elements: **which source version, what the final manifests are, which Application connects it to which target, and which live resources are being managed**. Mastering this chain lets you edit in the right place and explain every step of how a change enters the cluster.