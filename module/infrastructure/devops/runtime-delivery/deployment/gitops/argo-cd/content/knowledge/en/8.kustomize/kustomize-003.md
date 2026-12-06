# Adjusting Images, Replicas, Namespaces, and Metadata

Kustomize lets you take a foundational set of manifests and declare only the differences required for each environment. The four most common groups of changes are the deployment image, replica count, namespace, and metadata. Using the right built-in transformers keeps configuration concise while making clear which fields actually change in the manifests that Argo CD reconciles against the cluster.

This lesson belongs to the **Kustomize** chapter of the **DEVOPS_ARGO_CD** module, focusing on adjusting these fields in Git and verifying outcomes when deploying with Argo CD. You will create a shared base and a `staging` overlay, and distinguish routine metadata changes from changes that can affect selectors or trigger rollouts.

## 1. Choose the Transformer by Purpose

| Need | Field in `kustomization.yaml` | What to Check |
|---|---|---|
| Change registry, repository, or image tag/digest | `images` | `name` matches the original image, not the container name |
| Change desired Pod count | `replicas` | Workload name and who owns scaling |
| Set namespace on resources | `namespace` | Namespaced scope, namespace creation source, and target permissions |
| Add labels | `labels` | Should it be added to the Pod template or selector? |
| Add annotations | `commonAnnotations` | Does the annotation propagate into the Pod template or get read by controllers? |
| Rename resources | `namePrefix`, `nameSuffix` | This can be an identity change, not just descriptive metadata |

Transformers modify manifests, not running workloads directly. Argo CD takes that build output as desired state, then compares and syncs according to application policy. [Managing Kubernetes Objects Using Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/).

## 2. Prepare an Illustrative Base and Overlay

Assume the repository has this structure:

```text
apps/
└── payments/
    ├── base/
    │   ├── kustomization.yaml
    │   ├── deployment.yaml
    │   └── service.yaml
    └── overlays/
        └── staging/
            └── kustomization.yaml
```

Repositories, URLs, and images in this lesson are illustrative data. To run a real workload, replace the image with an accessible release artifact and an application with matching ports.

### Base Deployment Manifest

File `apps/payments/base/deployment.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  replicas: 1
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
    spec:
      containers:
        - name: api
          image: payments-api:dev
          ports:
            - name: http
              containerPort: 8080
```

The selector identifies the application's Pods using the stable label `app.kubernetes.io/name: payments`. The container name is `api`, while the image name is `payments-api`; these two concepts matter when declaring the image transformer.

### Base Service Manifest

File `apps/payments/base/service.yaml`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: payments
  labels:
    app.kubernetes.io/name: payments
spec:
  selector:
    app.kubernetes.io/name: payments
  ports:
    - name: http
      port: 80
      targetPort: http
```

The Service selects Pods with the same stable label and routes to the container port named `http`.

### Base Declaration

File `apps/payments/base/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - deployment.yaml
  - service.yaml
```

The base does not pick a specific environment. The overlay decides the image, scaling, and operational metadata for staging.

## 3. An Overlay Adjusting All Four Field Groups

File `apps/payments/overlays/staging/kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - ../../base

namespace: payments-staging

images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"

replicas:
  - name: payments
    count: 3

labels:
  - pairs:
      environment: staging
      app.kubernetes.io/part-of: payments-platform
    includeSelectors: false
    includeTemplates: true

commonAnnotations:
  ops.example.com/owner: payments-team
  ops.example.com/runbook: https://docs.example.com/runbooks/payments
```

This overlay expresses operational decisions:

- Use an image from the organization's registry instead of the `dev` image in the base.
- Set three replicas for the `payments` workload.
- Deploy namespaced resources into `payments-staging`.
- Apply classification labels to resources and the Pod template while preserving the application selector.
- Add annotations to trace the owning team and runbook.

`includeTemplates` requires a Kustomize version that supports this field. Check both your local tool and the tool Argo CD actually uses before standardizing syntax across the repository.

## 4. Adjusting Images: Match by Image Reference

In the declaration:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"
```

`name` matches the image name portion in the source manifest. It does not match the Deployment's `metadata.name: payments` or `containers[].name: api`. The expected output is:

```yaml
containers:
  - name: api
    image: registry.example.com/team/payments-api:2026.11.0
```

If the base changes to `image: old-registry.example.com/team/payments-api:dev`, revisit what name the transformer matches. Do not assume the transformer still works simply because the workload name stayed the same. [Kustomize images](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

### Tags and Digests

Using a tag helps readers recognize the release:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    newTag: "2026.11.0"
```

If you need to reference exact image content, you can use a digest:

```yaml
images:
  - name: payments-api
    newName: registry.example.com/team/payments-api
    digest: sha256:0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
```

The digest above only illustrates syntax; replace it with a real digest from your registry. The resulting image reference takes the form `repository@sha256:...`. For clear intent, choose either tag or digest per release change. [Image name, tag, and digest](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/images/).

If a tag's content is overwritten in the registry while the image string in Git does not change, Argo CD sees no manifest diff to explain that the binary changed. Release workflows should use immutable tags or digests when concrete reproducibility is required.

A single `images` entry can affect multiple places using the same image name across fields recognized by the transformer. If you only want to change one container in one workload, or the image sits in an unrecognized Custom Resource, consider a targeted patch instead of broadening a global transformer by guesswork.

## 5. Adjusting Replicas: Who Owns the Pod Count?

The overlay uses:

```yaml
replicas:
  - name: payments
    count: 3
```

The name here is the workload resource name `payments`; the Deployment's `spec.replicas` becomes `3`. `replicas` is a list, so multiple workloads can be declared. This mechanism does not use container names to select targets. [Kustomize replicas](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/replicas/).

A value of `count: 0` expresses the desire to scale down to zero Pods, not delete the Deployment. When applying this, evaluate whether the application is allowed to stop and what the Service can still serve.

### When a HorizontalPodAutoscaler Is Present

An HPA also adjusts a workload's replica count. If Git and an HPA both continuously set `spec.replicas`, discrepancies or mutual overwrites can occur. Before using the transformer, decide explicitly whether the environment uses a fixed replica count or autoscaling.

For a Deployment managed by an HPA, Kubernetes recommends omitting `.spec.replicas` from the application manifest. That requires checking both base and overlay; removing the `replicas` entry only from the overlay while the base still contains `replicas: 1` does not remove the field from the rendered manifest. [Deployment replicas and autoscaling](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#replicas).

When transferring ownership from a fixed value to an HPA, review apply, diff, and scale behaviors in your existing deployment workflow. Do not widen diff exclusions across the entire Deployment just to hide a field without an assigned owner.

## 6. Kustomize Namespace Transformer vs. Argo CD Destination Namespace

Declared in the overlay:

```yaml
namespace: payments-staging
```

Kustomize injects the namespace into namespaced resources processed by the transformer; for resources that already have a namespace, this declaration can replace that namespace in the build output. Therefore, do not combine resources intentionally belonging to multiple namespaces into a single overlay with a global namespace without verifying the output. [Kustomize namespace](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/namespace/).

Distinguish three easily confused locations:

| Location | Meaning |
|---|---|
| `Application.metadata.namespace` | Namespace holding the `Application` object, usually `argocd` |
| `Application.spec.destination.namespace` | Default target namespace when an output resource lacks a namespace |
| `kustomization.yaml.namespace` or `spec.source.kustomize.namespace` | Namespace injected into manifests by Kustomize during rendering |

`spec.destination.namespace` only supplies a namespace when a manifest lacks one. It does not override a namespace already produced by Kustomize in the output. Argo CD also supports setting namespace via `spec.source.kustomize.namespace`; if set alongside destination, the namespace produced by Kustomize takes precedence in the manifests. [Setting the manifests' namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#setting-the-manifests-namespace).

### Namespace Existence and Resource Scope

Declaring `namespace` in Kustomize does not ensure a `Namespace` object is created. You can manage Namespaces via a separate manifest, a platform application, or `CreateNamespace=true` in Argo CD where appropriate. Every approach requires matching permissions and project policies.

Cluster-scoped resources like `ClusterRole` do not become namespaced just because an overlay has a `namespace` field. For namespace references nested deep inside resources or Custom Resources, check which fields the transformer actually understands; do not rely on a global text find-and-replace as proof.

Changing a Deployment's namespace from A to B does not move the same running object. It is a resource identity change: Argo CD may see a new resource in B and an old resource in A to be handled according to prune policy. Your plan must account for data, Services, Secrets, permissions, and cross-namespace references.

## 7. Metadata: Classification Labels, Pod Selector Labels, and Annotations

Three label locations on a Deployment serve different roles:

```yaml
metadata:
  labels:
    environment: staging
spec:
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        environment: staging
```

- `metadata.labels` attaches to the Deployment itself.
- `spec.selector.matchLabels` determines which Pods the Deployment manages.
- `spec.template.metadata.labels` becomes the labels on new Pods.

Adding a label to Deployment metadata does not mean Pods automatically receive that label. If logging, metrics, or policy systems select Pods by label, check the labels in the Pod template.

### Using `labels` to Control Propagation Scope

The illustrative overlay chooses:

```yaml
labels:
  - pairs:
      environment: staging
    includeSelectors: false
    includeTemplates: true
```

The intended output places the environment label on metadata and the Pod template, without adding it to the selector. `includeSelectors` and `includeTemplates` allow expressing these two choices separately. [Kustomize labels](https://kubectl.docs.kubernetes.io/references/kustomize/kustomization/labels/).

The older `commonLabels` field in `kustomization.yaml` could add labels to selectors as well; current Kustomize documentation recommends `labels` for clearer behavioral control. Do not migrate syntax on a running application while ignoring selector diffs.

For `apps/v1` Deployments, selectors are immutable after creation. Adding an environment or version label to an existing Deployment's selector can cause updates to be rejected by the API server. Changing a Service selector can also alter the set of Pods receiving traffic. [Deployment label selector updates](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#label-selector-updates).

### Annotations Can Affect Rollouts

Example:

```yaml
commonAnnotations:
  ops.example.com/owner: payments-team
  ops.example.com/runbook: https://docs.example.com/runbooks/payments
```

Annotations suit descriptive metadata like runbooks or change tickets, yet controllers can also read them to drive behavior. The annotation transformer can also apply to workload templates for fields it supports; inspect the built manifests to know the actual scope.

An annotation changing only in `Deployment.metadata.annotations` does not have the same effect as one changing in `spec.template.metadata.annotations`. When the Pod template changes, the Deployment can trigger a new rollout; scaling replicas alone does not create a new Pod template revision. [Deployment rollout and revisions](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#rolling-back-a-deployment).

If a ticket ID is meant solely to annotate the Deployment, a targeted patch on Deployment metadata may express the goal more accurately than a global annotation. Similarly, avoid injecting the current timestamp into the Pod template on every render unless a corresponding rollout is intended.

## 8. Key Output to Verify After Building

The Deployment snippet below is shortened to focus on the fields to verify, rather than showing the full output manifest:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments
  namespace: payments-staging
  labels:
    app.kubernetes.io/name: payments
    app.kubernetes.io/part-of: payments-platform
    environment: staging
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: payments
  template:
    metadata:
      labels:
        app.kubernetes.io/name: payments
        app.kubernetes.io/part-of: payments-platform
        environment: staging
    spec:
      containers:
        - name: api
          image: registry.example.com/team/payments-api:2026.11.0
```

Key invariants:

1. Deployment and Service share the namespace `payments-staging`.
2. The original image is replaced with the exact registry and tag.
3. The Deployment has three desired replicas.
4. The `environment` label is present in the Pod template.
5. Both the Deployment selector and Service selector still match the stable identity label.

These must be verified directly, even when the build command exits cleanly.

## 9. Declare an Application Pointing to the Right Overlay

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: payments-staging
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/team/delivery-config.git
    targetRevision: main
    path: apps/payments/overlays/staging
  destination:
    server: https://kubernetes.default.svc
    namespace: payments-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

Argo CD needs to read the overlay directory containing `kustomization.yaml`, rather than pointing to the base and expecting staging to be chosen automatically. The example uses `main` for a test environment; controlled releases can select protected tags or specific commits per team policy. [Kustomize in Argo CD](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

The destination namespace and the overlay namespace use the same name so readers do not have to reconcile two conflicting intents. The Project must allow the source and destination; Argo CD needs permission to create namespaces and manage resources if using the namespace creation option.

## 10. When Using Overrides Directly Inside the Application

Argo CD also lets you place Kustomize customizations inside `spec.source.kustomize`. Example of an intentional alternative snippet:

```yaml
spec:
  source:
    kustomize:
      namespace: payments-staging
      images:
        - payments-api=registry.example.com/team/payments-api:2026.11.1
      replicas:
        - name: payments
          count: 4
      commonLabels:
        ops.example.com/owner: payments-team
      labelWithoutSelector: true
      labelIncludeTemplates: true
      commonAnnotations:
        ops.example.com/change: CHG-531
```

In Argo CD's declaration format, `images` is a list of override strings; in `kustomization.yaml` earlier, `images` is a list of objects with `name`, `newName`, `newTag`, or `digest`. Do not copy one format verbatim into the other.

`labelWithoutSelector: true` avoids injecting common labels into selectors; combine with `labelIncludeTemplates: true` if you want labels in Pod templates. These options belong to Argo CD's API, so verify support in your running version. [Application Kustomize options](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/).

Pick one primary owner for each change. If image and replicas live in the overlay while different values sit in the `Application`, someone who only builds the overlay locally may miss the configuration Argo CD actually produces. When Application overrides exist, use the manifests rendered by Argo CD as comparison evidence.

### Do Not Confuse Application Metadata with Workload Metadata

```yaml
metadata:
  labels:
    environment: staging
```

Placing this at the root of the `Application` manifest only attaches labels to the `Application` object. It does not automatically add those labels to Deployments or Pods. To change workloads, use the overlay or corresponding Kustomize configuration.

Argo CD also uses metadata for resource tracking. Avoid overwriting tracking keys used by the system with business labels of the same name; check your environment's tracking method before standardizing common labels.

## 11. Pre-Sync and Post-Sync Verification Workflow

From the repository root, inspect the overlay output:

```bash
kubectl kustomize apps/payments/overlays/staging
```

Or when using standalone Kustomize:

```bash
kustomize build apps/payments/overlays/staging
```

The Kustomize embedded in `kubectl`, the standalone binary, and the one Argo CD uses can differ in version. If local builds succeed while Argo CD fails on a field or yields different results, check the version, build options, and Application overrides. Argo CD supports configuring additional Kustomize versions via system settings. [Custom Kustomize versions](https://argo-cd.readthedocs.io/en/stable/user-guide/kustomize/#custom-kustomize-versions).

After the lab application is created or updated from the system's GitOps source:

```bash
argocd app get payments-staging --refresh
argocd app manifests payments-staging
argocd app diff payments-staging
```

Verify image, replicas, namespace, Pod template labels, and selectors. If the diff shows new resources being created or old ones deleted, check identity changes such as namespace, prefix, suffix, or name before syncing.

After approving changes and syncing per environment policy, inspect the workload:

```bash
kubectl get deployment payments -n payments-staging -o yaml
kubectl get pods -n payments-staging --show-labels
kubectl get service payments -n payments-staging -o yaml
```

Correct rendering does not guarantee the image can be pulled, Pods have sufficient resources, or the application handles requests. Healthy status and application behavior must be verified at the appropriate operational stage.

## 12. Common Pitfalls

| Symptom | Cause to Check First | Remediation |
|---|---|---|
| Image did not change | `images.name` uses container name or mismatches original image name | Check image in base and build output, fix entry to exact name |
| New image lacks expected binary version | Tag content was overwritten or release workflow is inconsistent | Verify digest and artifact immutability policy |
| Rendered replicas remain `1` | Argo CD points to base, wrong workload name, or another override exists | Check `path`, `replicas.name`, and Application config |
| Replicas continuously drift | HPA and Git both set the same field | Decide ownership, review base and sync configuration |
| Resources land in unexpected namespace | Namespace already in output or source override exists | Inspect rendered manifests, not just `destination` |
| Namespace does not exist | Only `namespace` field set with no creation mechanism | Manage Namespace separately or configure creation properly |
| Label appears on Deployment but missing on Pod | Labels not applied to Pod template | Use template option or targeted patch |
| Sync reports immutable selector | Metadata transformer modified selector of existing Deployment | Keep selector stable or plan resource replacement |
| Service selects no Pods | Selector and Pod labels no longer match | Compare exact key-value pairs in the same namespace |
| Descriptive annotation triggers rollout | Annotation injected into Pod template | Limit metadata scope if only annotating the object |
| Local build differs from Argo CD | Different version/build options or Application override | Compare all render inputs; pull Argo CD manifests to verify |

## 13. Lab Exercise

Using the lab repository with base and overlay as shown:

1. Build `staging` and identify where the Deployment's image, replicas, and namespace are determined.
2. Change the image tag in a separate commit; verify the selector stays unchanged.
3. Change `count` from `3` to `2`; explain why this is scaling rather than changing an image.
4. Add a label to metadata only and inspect the Pod template. Then enable the template option and compare the diff.
5. On undeployed manifests, try `includeSelectors: true` to observe the blast radius. Do not use this experiment to update the selector of an existing production Deployment.
6. Add a `replicas` override in the lab Application, compare the local build against Argo CD manifests, and then consolidate configuration ownership in one clear place.

You have mastered this lesson when you can trace every final value back to its exact field in Git and explain the impact of each change: workload update, scaling, rollout, changing the set of Pods receiving traffic, or creating a new resource identity.