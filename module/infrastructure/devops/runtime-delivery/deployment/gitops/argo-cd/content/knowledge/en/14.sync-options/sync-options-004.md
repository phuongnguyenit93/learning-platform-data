# Using `CreateNamespace` and Intentionally Managing Namespace Metadata

An Application requires its destination namespace to exist before namespace-scoped resources can be created successfully. `CreateNamespace` helps Argo CD handle this need during synchronization. When you also want to maintain labels or annotations on that namespace, `managedNamespaceMetadata` provides a dedicated place to declare them.

Both capabilities must be paired with a decision about namespace ownership. Labels on a namespace can affect network policies, admission, or operational tools, while taking ownership of a namespace can affect the lifecycle of resources inside it.

This lesson belongs to the **Sync Options** chapter of the **DEVOPS_ARGO_CD** module, focusing on configuration, scope, and verifying namespace changes in a GitOps workflow.

## 1. Distinguishing Places Where `namespace` Appears

An Application can contain several namespace fields with different roles:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: catalog-staging
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
```

| Location | Meaning |
|---|---|
| `Application.metadata.namespace` | Where the `Application` object itself lives |
| `Application.spec.destination.namespace` | Default destination namespace for eligible resources |
| `metadata.namespace` in workload manifest | Namespace declared on an individual resource |
| `Namespace.metadata.name` | Name of a cluster-scoped `Namespace` object |

In the example, the Application resides in `argocd`, while the workload targets `catalog-staging`. Automatically creating the destination namespace does not create the namespace containing the Application before that Application can exist.

A `Namespace` itself is a cluster-scoped resource. Resources like `Pod`, `Service`, or `ConfigMap` live inside a namespace. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Destination Namespace Does Not Override Every Rendered Namespace

The destination namespace is applied to namespace-scoped resources that have not declared a corresponding namespace. A manifest that already specifies a different namespace must be checked in the rendered output; do not assume Argo CD automatically rewrites it to the destination. [Application Specification](https://argo-cd.readthedocs.io/en/stable/user-guide/application-specification/).

If a source creates resources across multiple namespaces, you must design how each namespace is provisioned. A single `CreateNamespace` line cannot replace a provisioning plan for every namespace appearing in the source.

## 2. Declaring `CreateNamespace` on an Application

Minimal relevant snippet:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
  syncPolicy:
    syncOptions:
      - CreateNamespace=true
```

This option instructs Argo CD to create the namespace named in `spec.destination.namespace` when needed. Child manifest namespaces should match the destination or be omitted to receive the appropriate target. [Create Namespace](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#create-namespace).

Items to confirm before sync:

- The destination namespace matches the right environment and cluster.
- Whether the namespace does not yet exist or already has a managing owner.
- Whether the workload source actually targets that namespace.
- Whether the deployment identity has the required permissions.
- Whether environment policy permits this method of provisioning namespaces.

### Source Configuration Differs from Executed Action

Having the option line in Git does not prove the namespace has been created. The Application must pick up the new configuration and undergo a corresponding sync; only then should you check the real `Namespace` object on the cluster.

If operating multiple Argo CD instances, namespaces with the same name on two clusters are still two distinct objects. Always keep the cluster in identifying details when investigating.

## 3. Declaring Labels and Annotations via `managedNamespaceMetadata`

Example with explicit intent:

```yaml
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: catalog-staging
  syncPolicy:
    managedNamespaceMetadata:
      labels:
        learning.example.com/team: catalog
        learning.example.com/environment: staging
      annotations:
        learning.example.com/change: CHG-142
    syncOptions:
      - CreateNamespace=true
```

The keys in the example are illustrative. Replace them with your organization's conventions and document which party is responsible for each key.

`managedNamespaceMetadata` sits as a sibling to `syncOptions` under `syncPolicy`. It is not inside `automated`, not in the Application's `metadata`, and not a string added to the `syncOptions` list.

Configuration reading table:

| Component | Role |
|---|---|
| `managedNamespaceMetadata.labels` | Labels requested on the destination namespace |
| `managedNamespaceMetadata.annotations` | Annotations requested on the destination namespace |
| `CreateNamespace=true` | Condition for this metadata management mechanism to take effect |

In the current implementation, the namespace handling path distinguishes fresh creation from metadata management and uses SSA for the portion of the namespace managed under this mechanism. [Namespace sync implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/sync_namespace.go).

### Use Strings for Metadata Values

Declare values as strings:

```yaml
annotations:
  learning.example.com/ticket: "142"
  learning.example.com/temporary: "true"
```

Labels/annotations are not places to store tokens, passwords, or sensitive data. These values appear widely in manifests, APIs, and operational UIs.

## 4. Choosing a Single Source of Decision for a Namespace

There are three common models:

| Model | Where Declared | When Appropriate |
|---|---|---|
| Pre-provisioned namespace | Platform system or cluster process | Shared namespaces with independent lifecycles |
| Destination namespace created on demand during sync | `CreateNamespace` and managed metadata | Applications given dedicated namespaces by design |
| Namespace as a directly declared resource | `kind: Namespace` manifest in authoritative source | When full resource and lifecycle management is needed |

The goal is a clear explanation path for the final value. If multiple Applications set the same namespace label to different values, their reconciles can create write contention.

### When a `Namespace` Manifest Has the Same Name

Suppose the source already contains:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: catalog-staging
  labels:
    learning.example.com/team: platform
```

This is a directly declared `Namespace`. Argo CD documentation states that a `Namespace` manifest with the same name takes precedence over `managedNamespaceMetadata` configuration. Therefore, do not scatter intent for the same key across both places and expect them to merge automatically as desired.

In the sync engine code, automatic namespace creation also checks whether a `Namespace` resource is already present in the source set. [Namespace task in sync engine](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

### Shared Namespaces Need a Clear Owner

If the platform manages a namespace and multiple Applications deploy workloads into it, the Applications can simply use the provisioned namespace. Keys that need changing must go through the appropriate owning source or a verified field management agreement.

Do not let every application assume `destination.namespace` makes it the owner of the entire namespace.

## 5. Creating a Namespace, Managing Metadata, and Resource Tracking Are Three Separate Things

An automatically created namespace can exist without becoming a resource tracked by the Application in the same way as workload manifests.

Current stable documentation notes that a namespace created via this mechanism is generally not attached with tracking by default. Actively attaching tracking to claim ownership can bring the namespace into management/deletion scope; you must evaluate this against your exact version and configuration. [Namespace Metadata](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#namespace-metadata).

Therefore, distinguish:

```text
CreateNamespace          → capability to create the destination namespace when needed
managedNamespaceMetadata → metadata keys declared
Resource tracking        → ownership association with the Application
```

Do not treat declaring empty metadata maps as proof the namespace automatically receives tracking ownership. Nor should you manually add tracking annotations/labels to imitate an example from another version.

### Verify Tracking Per Environment

Argo CD supports different tracking methods, along with installation info when multiple instances participate. Read the instance configuration and live metadata to know what those keys mean. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

For namespaces, taking ownership has broad consequences because other applications may share resources inside it. That decision must be explicitly reflected in the lifecycle design.

## 6. Adopting an Existing Namespace Requires Reading Metadata First

An existing namespace may carry data from multiple sources:

| Metadata Group | Example Purpose |
|---|---|
| Environment classification | Team, cost center, environment |
| Security policy | Labels used by admission |
| Connectivity | Labels used by `namespaceSelector` |
| Operational systems | Backup, observability, platform, or integrations |
| System metadata | Keys created by Kubernetes/controllers |

Before enabling metadata management, snapshot the current data:

```bash
kubectl get namespace catalog-staging -o yaml --show-managed-fields
```

Record existing keys, values to preserve, corresponding managers, and responsible sources. Do not export the entire live YAML and put `status`, `UID`, or `managedFields` straight into Git.

### Inspect CSA/SSA History

An older namespace may have been created with client-side apply. Introducing an SSA workflow requires inspecting `last-applied` and field management to avoid unintended metadata deletion.

Namespace metadata documentation recommends appropriately transitioning existing namespaces to SSA before adoption when they already have metadata managed by the legacy method. The specific plan must match the version, managers, and field scope.

Kubernetes provides field management and conversion mechanisms between apply modes; previously managed fields and other managers affect outcomes. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

### A Verifiable Adoption Plan

1. Confirm who owns the namespace and whether it is shared.
2. List keys to transfer, keys to preserve, and keys that must not be touched.
3. Inspect the existing apply/ownership mechanism.
4. Prepare the transition in an equivalent environment running the same version.
5. Apply a small, targeted metadata scope.
6. Compare before/after and check systems consuming those keys.

Do not assume "just adding two labels" is always a non-disruptive operation for the rest of the object. You must verify the actual merge outcome and field management ownership.

## 7. Namespace Metadata Can Alter System Behavior

Labels are not just for UI sorting. For instance, Pod Security Admission uses namespace labels to select how policies are enforced. Changing them must be treated as changing admission behavior. [Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/).

`NetworkPolicy` can use `namespaceSelector`; changing a label referenced by a selector can alter which namespaces match the policy. [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

Questions to ask during review:

- Who reads the new key?
- Does it affect new resources, running resources, or both under that system's mechanism?
- Is any selector/admission policy currently relying on the old value?
- Does another controller rewrite that key?
- What rollout or follow-up verification steps does changing the key require?

### Use Keys with Purpose and an Owner

Example metadata table:

| Key | Decision Source | Consumer | Verification Method |
|---|---|---|---|
| `learning.example.com/team` | Namespace source | Internal reporting | Read label from API |
| `learning.example.com/environment` | Environment config | Operational workflows | Cross-check target namespace |
| A real policy key | Corresponding policy source | Admission/controller | Functional policy check |

Lab sample keys must not be used to implicitly activate real policies. When replacing with real system keys, add the corresponding functional checks.

## 8. Namespace Creation Permissions and Project Policies

A `Namespace` is a cluster-scoped resource, so permissions must be checked for the identity Argo CD actually uses on the target cluster. Permissions of a user running `kubectl` on a personal workstation do not prove the controller has permission.

When sync fails, distinguish:

| Symptom | Area to Check |
|---|---|
| Forbidden when creating/patching Namespace | Deployment identity permissions on the cluster |
| Destination not permitted | `AppProject` configuration and destination |
| Admission rejects namespace/metadata | Admission policy, required labels |
| Resources still use a different namespace | Final rendered manifest |
| Namespace stuck `Terminating` | Deletion lifecycle and involved controllers |
| Cannot reach cluster | Connectivity and credentials for the right cluster |

`AppProject` restricts allowed sources, destinations, and resource kinds by design. Inspect it alongside Kubernetes permissions and actual error messages. [Projects](https://argo-cd.readthedocs.io/en/stable/user-guide/projects/).

### Having the Namespace Present Does Not Mean the Environment Is Complete

An environment may also require `ResourceQuota`, `LimitRange`, `NetworkPolicy`, RBAC, or other platform configurations. Declare and distribute those resources from their owning source.

If workloads are only allowed to deploy after platform prerequisites are complete, model that ordering/condition in the process. A newly created `Namespace` does not by itself prove those prerequisites are met.

## 9. Namespace Lifecycle Must Be Evaluated from the Start

Before letting an Application manage a namespace as a resource, answer:

- Who else uses the namespace?
- Does the namespace contain data or workloads outside the Application?
- When the Application is deleted, is the namespace retained or reclaimed, and by what mechanism?
- When changing destination, how are the old namespace and old resources handled?
- When `CreateNamespace` is no longer used, who continues managing metadata?

Application deletion has its own cascade options and finalizers. Do not use the presence of `CreateNamespace` to infer that in all cases the namespace will be kept or always deleted. [App Deletion](https://argo-cd.readthedocs.io/en/stable/user-guide/app_deletion/).

### Changing Destination Is Not a Namespace Migration

```diff
 destination:
-  namespace: catalog-staging
+  namespace: catalog-next
```

This is a deployment target change. It does not describe migrating data, service clients, permissions, or remaining resources from the previous namespace.

If you need to change environments, list the resources and specific migration steps. A namespace is not a folder renamed by editing one string in an Application.

## 10. Observing the Right Layer When Metadata Is Not as Expected

Example inspection command set:

```bash
argocd app get catalog-staging --refresh --show-operation
kubectl get application catalog-staging -n argocd -o yaml
kubectl get namespace catalog-staging -o yaml --show-managed-fields
```

Cross-check three parts:

```text
Application source → live spec → live Namespace after operation
```

If the source is right but the live spec differs, check the layer managing the Application. If the live spec is right but the namespace has not changed, verify whether a sync occurred, whether `CreateNamespace` is effective, whether a `Namespace` manifest is present, or whether an API error occurred.

### A Namespace Created by Sync May Not Be in Source Manifests

Workload manifest output and the namespace creation task inside an operation are not necessarily the same list. Also read the operation and the real `Namespace` object instead of concluding solely from the absence of `Namespace` in a rendered file.

### Changing Metadata Does Not Guarantee an Operation Triggers Automatically

When only changing managed namespace configuration, confirm whether the environment mechanism triggers an appropriate sync. In the lab, performing a manual sync gives a clear single run to observe.

An Application showing `Synced` does not replace checking critical metadata keys on the live `Namespace`.

## 11. Lab: Creating a New Destination Namespace and Updating Metadata

The lab uses a dedicated Application, dedicated repository, and new namespace `gitops-namespace-lab`. Before starting, verify the name does not already exist; if it does, inspect ownership or pick another lab name. Do not delete an existing namespace to prepare the exercise.

### 11.1. Workload Source Without Declaring a Namespace

In path `labs/namespace-metadata`, create a ConfigMap:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: namespace-demo
data:
  release: lab-v1
```

The manifest omits `namespace` so the resource receives the corresponding destination. Do not add a `Namespace` manifest in this run, so you can observe the `CreateNamespace` mechanism in isolation.

### 11.2. Complete Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: namespace-metadata-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/namespace-metadata
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-namespace-lab
  syncPolicy:
    managedNamespaceMetadata:
      labels:
        learning.example.com/team: demo
        learning.example.com/environment: lab
      annotations:
        learning.example.com/change: LAB-NS-01
    syncOptions:
      - CreateNamespace=true
```

Replace the repository with your real source, check permissions/project/schema, and create the Application per lab procedures. The example leaves automated sync disabled so observation checkpoints can be clearly recorded.

### 11.3. Review and Sync

```bash
argocd app get namespace-metadata-lab --refresh --show-operation
argocd app diff namespace-metadata-lab
argocd app sync namespace-metadata-lab
argocd app get namespace-metadata-lab --show-operation
kubectl get namespace gitops-namespace-lab -o yaml --show-managed-fields
kubectl get configmap namespace-demo -n gitops-namespace-lab -o yaml
```

Verify:

1. The namespace was created in the right cluster with the right name.
2. Sample metadata keys have the expected values.
3. The ConfigMap resides in the destination namespace.
4. The operation has no permission/admission errors.
5. Tracking and `managedFields` are read accurately per version/configuration, not guessed from the Application name.

### 11.4. Intentionally Changing a Metadata Key

Edit the Application's authoritative source:

```diff
       annotations:
-        learning.example.com/change: LAB-NS-01
+        learning.example.com/change: LAB-NS-02
```

Apply the Application per your lab model, sync again, and inspect the live Namespace. Compare the changed key alongside other keys that must be preserved.

Reading the full metadata before/after helps detect unintended side effects. Do not only run a JSONPath query for the new key and miss anything that might have been dropped.

### 11.5. Observing Declaration Source Conflict in a Separate Run

In a separate lab run, add a `Namespace` manifest with the same name and a `learning.example.com/team` key holding a different value from `managedNamespaceMetadata`. Before syncing, predict which source takes precedence, then verify against the live result.

After the exercise, return the configuration to a single clear source of truth. Do not leave two conflicting values in place as normal operational state.

## 12. Lab: Adopting an Existing Namespace Using SSA

Use another lab namespace, e.g. `gitops-adopt-lab`, containing no shared resources. A lab platform workflow prepares the namespace with a file:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-adopt-lab
  labels:
    learning.example.com/platform: retained
```

```bash
kubectl apply --server-side --field-manager=lab-platform -f namespace-baseline.yaml
kubectl get namespace gitops-adopt-lab -o yaml --show-managed-fields
```

Record the platform key and manager before adoption. Create an independent lab Application targeting this namespace, with `managedNamespaceMetadata` declaring only the application's own keys:

```yaml
managedNamespaceMetadata:
  labels:
    learning.example.com/application: demo
  annotations:
    learning.example.com/change: LAB-ADOPT-01
```

Keep `CreateNamespace=true` and do not include a `Namespace` manifest in this run's workload source. Sync and then read all metadata/`managedFields` to confirm the platform key is preserved and the new keys are present.

The lab prepares the namespace with SSA to make field scopes easier to observe. It does not replace a migration plan for a production namespace with CSA history, other managers, or complex policy metadata.

## 13. Diagnoses That Easily Lead to Wrong Changes

| Hasty Conclusion | What to Check |
|---|---|
| Enabling `CreateNamespace` creates every namespace in YAML | Destination and each rendered namespace |
| Application metadata is the Namespace metadata | Location of `managedNamespaceMetadata` and live object |
| Having metadata means owning the entire Namespace | Tracking, field management, and lifecycle |
| Empty maps mean tracking is claimed automatically | Exact version behavior, live metadata |
| New label succeeded so adoption lost nothing | Full before/after metadata and dependent systems |
| All SSA fields are preserved automatically | Ownership, migration, conflict policy, and manifest intent |
| Namespace exists so rollout will succeed | Permissions, quota, network, admission, and workload |
| Changing destination moves old resources | Migration plan and inventory of the old namespace |
| Namespace manifest and metadata merge as desired | Which source takes precedence and final rendered values |
| Deleting Application definitely keeps namespace | Tracking mechanism, cascade, and true ownership |

If a label is flipped back by another controller, find the owner of that key before increasing sync frequency. Two parties continually overwriting each other is a management boundary issue, not just reconciliation latency.

## 14. Outcomes to Achieve When Intentionally Managing Namespaces

You should be able to point out which namespaces are created, which Application requests them, which keys that source maintains, and who is responsible for the namespace lifecycle.

When destination, `CreateNamespace`, `managedNamespaceMetadata`, and actual ownership are properly combined, GitOps configuration can provision environments with clear intent. Final evidence must reside on the live `Namespace` along with the resources and policies consuming that metadata, not just in a saved Application file.
