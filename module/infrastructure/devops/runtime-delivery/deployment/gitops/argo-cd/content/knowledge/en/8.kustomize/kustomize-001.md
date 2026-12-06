# Organizing Base and Overlay by Deployment Purpose

Kustomize lets you maintain a shared set of Kubernetes configurations and describe only the differences for each deployment target. With Argo CD, the directory an Application points to becomes the starting point for generating desired manifests. Therefore, how you organize bases and overlays directly affects change scope, reviewability, and determining which environments receive a change.

This lesson walks through building a base for the `orders` application and two overlays: `dev` and `prod`. You will learn which changes belong in the base, which belong in an overlay, how to build each target, and how to connect that structure to an Application.

Registry names, repositories, and image tags are illustrative data. You can build manifests without real images; to run the workload, replace them with images suitable for your practice environment.

## 1. Base and Overlay Are a Reference Relationship

A **base** is a Kustomization referenced by another Kustomization. It typically contains shared resources and settings. A base does not need to know which overlays will use it.

An **overlay** is a Kustomization that uses a base and then adds or adjusts configuration to produce a deployment variant. An overlay can also become the base for another layer. These definitions are presented in the [Kustomize Glossary](https://kubectl.docs.kubernetes.io/references/kustomize/glossary/#base).

~~~mermaid
flowchart LR
    B["Base orders: Deployment + Service"] --> D["Overlay dev"]
    B --> P["Overlay prod"]
    D --> DR["Desired manifests dev"]
    P --> PR["Desired manifests prod"]
    DR --> DA["Application orders-dev"]
    PR --> PA["Application orders-prod"]
~~~

The arrows represent configuration usage relationships. Dev and prod do not share a single Deployment in the cluster just because they share base files. They produce resources with separate identities and deployment targets.

The directory names `base` and `overlays` are readable conventions, not keywords that make Kustomize infer relationships automatically. The actual relationship lives in `kustomization.yaml`, for example the `resources` field referencing `../../base`.

## 2. Choose the Purpose of Each Overlay Before Splitting Directories

An overlay should clearly answer: **which deployment is this set of manifests intended for?**

The purpose might be:

- An environment: dev, staging, prod.
- A cluster or deployment region: prod-hanoi, prod-hcm.
- An installation type: internal, public, or having specific integration capabilities.
- An instance for a specific user group, if each instance has its own lifecycle.

You do not need to create every layer upfront. For an application with only dev and prod, two sibling overlays are usually easier to understand than multiple inheritance tiers.

| Question | Structural Decision |
| --- | --- |
| Do two targets share the same resource types and differ only in some settings? | Share a base, create separate overlays |
| Must a change go to every target at the same time? | Consider placing it in the base |
| Does the change apply only to one environment or instance? | Place it in the corresponding overlay |
| Do two systems have very different lifecycles and management permissions? | Consider separate bases or Applications |
| Is an optional capability selected independently by multiple overlays? | Consider a component once the need is clear |

"Sharing" should be based on configuration semantics. Two YAML files sharing a few similar lines is not enough reason to lump them into one large base for every application. An overly generic base can force overlays to repeatedly delete and override unnecessary parts.

## 3. Repository Structure for the Example

~~~text
runtime-config/
├── apps/
│   └── orders/
│       ├── base/
│       │   ├── kustomization.yaml
│       │   ├── deployment.yaml
│       │   └── service.yaml
│       └── overlays/
│           ├── dev/
│           │   └── kustomization.yaml
│           └── prod/
│               ├── kustomization.yaml
│               └── patch-resources.yaml
└── applications/
    ├── orders-dev.yaml
    └── orders-prod.yaml
~~~

The structure separates two kinds of information:

- `apps/orders` describes the application resources and configuration variants.
- `applications` describes how Argo CD fetches the source and deploys each variant.

This lesson assumes target namespaces are pre-provisioned by the platform. The base does not create a namespace, and the two overlays only assign namespaces to namespaced resources.

For multiple applications, you can use a top-level organization grouped by environment. What matters is being able to trace from an Application to the exact build directory, related bases, and change owners. No single directory tree fits every organization.

## 4. Create the Base with Shared Resources

`apps/orders/base/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
~~~

`apps/orders/base/deployment.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders-api
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.0.0
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              cpu: 500m
              memory: 256Mi
~~~

`apps/orders/base/service.yaml`:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  labels:
    app.kubernetes.io/name: orders-api
spec:
  type: ClusterIP
  selector:
    app.kubernetes.io/name: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

The base defines the common structure: one Deployment, one Service, consistent selectors, and shared ports. Resource values only illustrate organization; actual sizing should be based on the workload.

The base does not set `metadata.namespace` because the deployment target decides the namespace. Omitting the namespace does not cause the base to automatically choose dev or prod.

`kustomization.yaml` is an instruction file for Kustomize, unlike a Deployment sent directly to the Kubernetes API. Kustomize reads the declared resources, applies transformations, and outputs Kubernetes manifests. The build process is described in [Declarative Management Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

## 5. Create the dev Overlay for Testing

`apps/orders/overlays/dev/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: orders-dev

replicas:
  - name: orders-api
    count: 1

images:
  - name: registry.example.com/orders-api
    newTag: 1.1.0-rc1

labels:
  - pairs:
      platform.example.com/environment: dev
    includeSelectors: false
    includeTemplates: true
~~~

The dev overlay changes three groups of settings:

1. Sets the namespace to `orders-dev`.
2. Sets the replica count to `1` and the image tag to `1.1.0-rc1`.
3. Adds the environment label to metadata and the Pod template, keeping the application selector as designed in the base.

`resources: ../../base` is a path relative to the dev overlay directory. It is not relative to the current shell working directory or the Argo CD repository root.

This declares the desired outcome. You do not need to copy the entire Deployment into dev just to change two fields. Capabilities like `images` and `replicas` are appropriate when modifying the exact field types supported by transformers.

In the example, the environment label is not added to the selector because `includeSelectors: false` is set. The `includeTemplates` option enables adding it to the Pod template. Verify capability support against the Kustomize version in use; see the [labels transformer](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

## 6. Create the prod Overlay with Intentional Differences

`apps/orders/overlays/prod/kustomization.yaml`:

~~~yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: orders-prod

replicas:
  - name: orders-api
    count: 3

images:
  - name: registry.example.com/orders-api
    newTag: 1.0.0

labels:
  - pairs:
      platform.example.com/environment: prod
    includeSelectors: false
    includeTemplates: true

patches:
  - path: patch-resources.yaml
    target:
      group: apps
      version: v1
      kind: Deployment
      name: orders-api
~~~

`apps/orders/overlays/prod/patch-resources.yaml`:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  template:
    spec:
      containers:
        - name: api
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

The patch describes only the resource differences for the `api` container. For standard Deployments in this example, the container name lets strategic merge identify the exact element to adjust. Do not mechanically assume this list-merging behavior applies to every custom resource.

`target` scopes the patch to the intended Deployment. Naming the file `patch-resources.yaml` does not automatically make it a patch: it is applied because `kustomization.yaml` references it under `patches`.

Kustomize supports both strategic merge patches and JSON patches; choose the format that expresses the change clearly rather than mixing both for a simple edit. See [patches](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/patches/).

Prod selects a different tag than dev to illustrate two targets with independent release decisions. In operations, you can choose a verified image digest when you need to pin exact content.

## 7. Predict the Output of Each Build Target

| Attribute | Base | Overlay dev | Overlay prod |
| --- | --- | --- | --- |
| Rendered namespace | Unset | `orders-dev` | `orders-prod` |
| Deployment name | `orders-api` | `orders-api` | `orders-api` |
| Replicas | `2` | `1` | `3` |
| Image tag | `1.0.0` | `1.1.0-rc1` | `1.0.0` |
| Container `api` CPU request | `100m` | `100m` | `250m` |
| Container `api` memory limit | `256Mi` | `256Mi` | `512Mi` |
| Environment label | Unset | `dev` | `prod` |
| Service type | `ClusterIP` | `ClusterIP` | `ClusterIP` |

Two Deployments with the same name `orders-api` do not conflict in this example because they reside in different namespaces. If two overlays both output a Deployment with the same name into the same cluster and namespace, the `dev`/`prod` directory names do not provide isolation.

Building the base can be useful to validate shared settings, but that output is not a chosen deployment target in this lesson. Dev and prod use the build results of their respective overlays.

The fact that a base can be built does not mean you need a separate Application to deploy the base first. Each overlay already includes the base's resources in its final output.

## 8. Build Each Overlay Before Connecting to the Cluster

From the repository root:

~~~powershell
kubectl kustomize ./apps/orders/base
kubectl kustomize ./apps/orders/overlays/dev
kubectl kustomize ./apps/orders/overlays/prod
~~~

Or using the standalone Kustomize binary:

~~~powershell
kustomize build ./apps/orders/overlays/dev
kustomize build ./apps/orders/overlays/prod
~~~

These build commands generate manifests without applying resources to the cluster. Check:

- Both the Deployment and Service are present.
- Namespace, image, and replicas match the prediction table.
- The `api` container retains its port and unpatched fields.
- The Service selector still matches Pod labels.
- No prod resources leak into dev output, or vice versa.

When comparing two outputs, do not treat object ordering or YAML key ordering as the sole deployment meaning. Compare resource identities and configuration fields.

The Kustomize version embedded in `kubectl`, the standalone binary, and the tool on `repo-server` may differ. Record the tool used for validation and compare against the Argo CD configuration if local builds differ from desired manifests.

A successful build does not confirm that the image exists, the namespace is provisioned, or the AppProject permits syncing. Those checks belong to later layers of the workflow.

## 9. Applications Must Point to the Right Overlay

Dev Application, stored in `applications/orders-dev.yaml`:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-dev
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/dev
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-dev
~~~

The prod Application is similar, selecting its proper target:

~~~yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: orders-prod
  namespace: argocd
spec:
  project: orders
  source:
    repoURL: https://git.example.com/teams/orders/runtime-config.git
    targetRevision: main
    path: apps/orders/overlays/prod
  destination:
    server: https://kubernetes.default.svc
    namespace: orders-prod
~~~

Replace the repository and destination according to your practice environment. Neither Application has auto-sync enabled in these manifests.

When `kustomization.yaml` exists at the source path, Argo CD can use Kustomize to render it. To deploy an overlay, `spec.source.path` must point to that overlay; see [Argo CD Kustomize](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Do not point the dev Application to `apps/orders/base` and expect Argo CD to automatically select the sibling dev directory. Also do not point to the `overlays` directory just because it contains both targets; the build point must contain a Kustomization describing the output you want.

Argo CD also allows certain Kustomize overrides directly inside the Application. In this example, environment differences are kept in overlays for traceability. If a real system has image, replicas, or patch overrides at the Application level, factor those inputs in when comparing against local builds.

## 10. Keep Namespaces and Resource Identities Consistent

The `namespace` field in a Kustomization transforms the namespace of eligible resources in the build output. It does not automatically create a Namespace object just because you specified a name there. See [Kustomize namespace](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/namespace/).

In the example:

~~~text
Overlay dev namespace: orders-dev
Application destination.namespace: orders-dev
Namespace pre-created by platform: orders-dev
~~~

Keeping these three values consistent prevents an Application targeting dev while its manifests already carry the prod namespace. Do not rely on `destination` to "fix" every namespace declared in manifests.

There are two common ways to organize namespaces:

- The platform team manages namespaces under a separate scope; application overlays simply use those namespaces.
- The overlay includes the Namespace resource itself, and the application team is granted permission to manage the namespace lifecycle.

Choose one approach explicitly. If multiple Applications declare the same Namespace resource, resolve shared ownership before enabling prune or deleting an application.

Cluster-scoped resources such as ClusterRoles or CRDs are not isolated by dev/prod namespaces. Putting them in a shared base causes every overlay to include them. Decide whether they belong in a separate platform Application or have an explicit ownership mechanism.

`namePrefix` and `nameSuffix` can alter resource names, but they do not replace choosing the right namespace or permissions. Renaming after deployment can create new resources and mark old names for pruning. Check all referencing fields before doing so.

## 11. Place Changes Based on Blast Radius

Ask: "Which overlays does this change apply to, and should those targets receive it at the same time?"

| Change | Typically Suitable Location in Example |
| --- | --- |
| Rename a shared port used by both app and Service | Base |
| Change dev image to test a new build | Overlay dev |
| Increase prod replicas | Overlay prod |
| Add a required setting for all orders Pods | Base, after checking all overlays |
| Add an endpoint valid only for prod | Overlay prod or config referenced by overlay prod |
| Create platform resources shared across many apps | Separate platform scope, if lifecycle and permissions differ |

These are design guidelines for the example, not mandatory Kustomize rules. If your organization's release requirements differ, the structure should reflect that.

Be cautious with base changes when all Applications track the `main` branch. Even if a pull request edits only one file, every overlay referencing that base can generate new desired manifests. If prod has auto-sync enabled, a shared base does not act as a gate waiting for dev verification.

Intentional management approaches include pinning revisions per environment, separating reference update steps, or organizing promotion around verified configurations. Choose based on your release workflow; merely splitting `dev`/`prod` directories does not create promotion controls on its own.

In a repository containing both dev and prod, editing the dev overlay does not necessarily change prod. However, to confirm blast radius, inspect the reference graph and build outputs rather than looking only at changed filenames.

## 12. Keep the Configuration Graph Simple and Readable

Base/overlay organization forms a reference graph. Certain choices make that graph hard to follow:

**Having the prod overlay inherit directly from the dev overlay.** This can accidentally pull test images, dev endpoints, or debug settings into prod. When two environments share common parts, it is usually better to place shared parts in a suitable base and keep them as sibling targets.

**Putting every application into one giant base.** Every overlay then has to delete many unneeded resources. This signals that base boundaries are not aligned with a shared purpose.

**Modifying the same field in multiple places.** For example, setting replicas in the manifest, multiple patches, transformers, and Application overrides. Even if it builds, finding the authoritative source becomes difficult. Pick one primary place to express an environment difference.

**Adding layers just to save a few lines of YAML.** Deep inheritance forces reading through many directories for a small change. Only add a layer when it represents a clear shared concept with an owner.

**Circular references or importing the same resource via multiple paths.** This can cause build errors or duplicate resource identities. Do not rename files as a workaround for an identity conflict.

When an optional capability needs reuse, a Kustomize component can package resources and patches for overlays to opt into. That is not a reason to turn every single patch into a component. Support depends on versions; see [Argo CD Kustomize components](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#components).

## 13. Distinguish File Reuse from Resource Ownership

Two overlays reading the same base file is configuration reuse. Two Applications writing the same Deployment is a management ownership conflict.

Conflicting example:

~~~text
Application A:
  path: apps/orders/base
  destination namespace: orders-dev

Application B:
  path: apps/orders/overlays/dev
  destination namespace: orders-dev
~~~

Both can create Deployment `orders-api` and Service `orders-api` in the same destination. Application A expects `2` replicas, while Application B expects `1`. They do not have a "base installed first, overlay installed after" relationship.

In this lesson's structure, only overlay outputs are deployed via their respective Applications. The base is used during the build step.

Argo CD provides `FailOnSharedResource=true` to detect resources already managed by another Application, though you should understand its scope and not treat it as a substitute for ownership design. See [Sync Options — shared resource](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

A Kubernetes controller creating child resources is a different relationship. A Deployment creating a ReplicaSet and Pods does not mean ReplicaSets and Pods should be placed into the base for direct Argo CD management.

For shared resources, document which Application manages their lifecycle and which Applications only reference them. This division is especially critical before removing resources from a base or enabling prune.

## 14. Use Remote Bases and Secrets Deliberately

A base can live in the same repository or at a remote source. A local base keeps all configuration in the example changing with a single Git revision and introduces no extra fetch sources during the build step.

With a remote base, track additional details:

- The exact source and revision of the base.
- Who has permission to modify that base.
- How `repo-server` accesses, authenticates, and verifies trust.
- Which overlays are impacted when the reference changes.

A base tracking a mutable branch is an input that can change independently of overlay commits. When reproducibility is needed, pin the appropriate reference and check source retention policies.

A private remote base is not automatically accessible just because Argo CD has credentials saved for another repository. The integration has credential inheritance constraints; consult [Private Remote Bases](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#private-remote-bases).

For sensitive configuration, overlays can reference Secrets managed by another mechanism. Do not copy real passwords into a shared base simply because environments need the same variable names. Environment-specific Secrets and bootstrap mechanisms must have appropriate permission scopes.

Kustomize organizes and transforms manifests; it does not turn plaintext Secret data in Git into a complete secret-protection workflow.

## 15. Validate Changes per Deployment Target

A base change requires validating every dependent overlay. A prod overlay change requires validating at least prod and related layers.

Recommended pull request workflow:

1. Identify which overlays depend on the modified files.
2. Build those targets using the appropriate tool version.
3. Review resource identity changes: group, kind, namespace, name.
4. Review functional changes: image, replicas, selector, resources, configuration.
5. Check resources removed from output and prune impact.
6. Verify Application path, revision, and destination.

You can validate the example build targets sequentially:

~~~powershell
$buildTargets = @(
  './apps/orders/overlays/dev',
  './apps/orders/overlays/prod'
)

foreach ($buildTarget in $buildTargets) {
  kubectl kustomize $buildTarget
  if ($LASTEXITCODE -ne 0) {
    throw "Kustomize build failed: $buildTarget"
  }
}
~~~

This is a build check pattern, not a replacement for API validation or application testing. Do not generate a rendered YAML file and hand-edit it as a second source: changes belong in the base, overlays, or intentionally managed inputs.

Once Applications are configured, verify with Argo CD:

~~~powershell
argocd app get orders-dev
argocd app manifests orders-dev
argocd app diff orders-dev
argocd app get orders-prod
argocd app manifests orders-prod
argocd app diff orders-prod
~~~

These commands link local outputs to the desired manifests Argo CD actually produces. If they diverge, investigate revision, path, Kustomize version, and Application overrides before editing live resources.

## 16. Lab Exercise and Self-Check Questions

Using the sample repository, complete in order:

1. Create the base and build it successfully.
2. Create the `dev` overlay, verifying namespace, image tag, and one replica.
3. Create the `prod` overlay, verifying three replicas and the resource patch.
4. Create Applications pointing to the right overlays in a test environment.
5. Inspect manifests and diffs first; leave auto-sync disabled.
6. Change the dev image and demonstrate that prod remains unchanged in the current structure.
7. Modify a shared field in the base, build both overlays, and explain the impact scope.
8. Perform a sync once real images, namespaces, and deployment permissions are confirmed.

Controlled failure test: switch the dev Application path to the base, observe how desired manifests differ from expectations, then restore configuration via managed source. Do not sync an incorrect variant to a shared environment.

You should be able to answer:

- Does a base know the list of overlays using it?
- Why must `../../base` be placed under `resources`?
- Why is there no need to deploy the base before an overlay?
- Which base changes affect both dev and prod?
- What separates two resources that share the same name?
- Does `namespace` inside a Kustomization automatically create a Namespace resource?
- Why is an overlay directory not a Kubernetes permission boundary?
- Where are promotion decisions into prod recorded?

Template to describe a deployment target:

~~~text
Application:
Git repository and revision:
Kustomize build path:
Base references:
Purpose of overlay:
Target cluster/namespace:
Namespace lifecycle owner:
Environment differences:
Shared-resource ownership:
Kustomize version used for validation:
Expected resource identities:
Validation result:
~~~

The lab is complete when, starting from an Application, you can trace its build inputs, accurately predict dev/prod differences, and identify every target affected by a base change.
