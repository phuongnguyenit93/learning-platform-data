# Identifying Resource Ownership via Resource Tracking

Resource tracking is the mechanism Argo CD uses to associate live resources with the Application managing them. This association enables the system to compare desired/live state, detect resources that are no longer in the source, and handle their lifecycle according to configuration.

Before modifying, handing over, or pruning an object, an operator must identify which Application is tracking it and what evidence supports that conclusion. A target namespace, filename, or ordinary application label alone is not enough to prove ownership under Argo CD.

This lesson belongs to the **Resource Lifecycle** chapter of the **DEVOPS_ARGO_CD** module, focusing on how to read tracking metadata and connect it to the Git source, Application state, and operational responsibilities.

## 1. Distinguishing Four Types of Management Relationships

| Relationship | Question | Data Typically Inspected |
|---|---|---|
| Argo CD resource tracking | Which Application is the live object linked to? | Configured tracking annotation/label |
| Kubernetes owner/dependent | Which parent resource owns this object via the API? | `metadata.ownerReferences` |
| Field management | Which workflow manages each group of fields? | `metadata.managedFields` |
| Access permissions | Which identity is allowed to read/write/delete? | RBAC and execution credentials |

These relationships can coexist, but they do not replace one another. For example, a Deployment belongs to an Application, a ReplicaSet has an ownerReference to the Deployment, and the replica count may be maintained by an autoscaling workflow.

OwnerReferences serve Kubernetes owner/dependent relationships; resource tracking does not mean Argo CD creates an ownerReference from every workload to the Application. [Owners and Dependents](https://kubernetes.io/docs/concepts/overview/working-with-objects/owners-dependents/).

### Tracking an Object Does Not Mean Controlling Every Field

ManagedFields records field management per workflow, especially in server-side apply. It serves a different role from the object/Application association. [Server-Side Apply](https://kubernetes.io/docs/reference/using-api/server-side-apply/).

Similarly, tracking does not grant RBAC permissions and does not prevent another identity with API permissions from writing to the same resource. Management scope must be designed beyond reading metadata.

## 2. Starting with the Full Resource Identity

Before searching for an Application, pin down the object under investigation:

```text
Cluster
API group + kind
Namespace if the resource is namespaced
Name
UID if needed to distinguish recreations
```

Two ConfigMaps with the same name in two namespaces are not the same object. Two resources with the same name on two clusters are not the same object either. The UID helps detect when an old object was deleted and that name was recreated.

Example record:

```text
Cluster: staging-cluster
Group/kind: apps/Deployment
Namespace/name: catalog-staging/catalog-api
UID: value read from the live object
```

If you only share a resource tree screenshot without the cluster or namespace, the recipient may associate ownership with the wrong environment.

### Desired State Is Different Evidence from Live Tracking

A resource appearing in an Application's source indicates the current declarative intent. Tracking metadata on the live object indicates the association currently recognized by the system.

New resources not yet live, recently migrated resources, or objects whose metadata was modified by another tool must be checked on both sides. Do not conclude "there is no tracking so Argo CD will never touch it" if an Application is still declaring that same identity.

## 3. Three Primary Tracking Methods

Argo CD supports the following methods:

| Method | Data Used to Identify the Association |
|---|---|
| `annotation` | Tracking annotation containing resource information |
| `annotation+label` | Annotation used for tracking; additional label for informational/integration purposes |
| `label` | Label under the configured key |

Current documentation describes annotation as the default method. However, an installed instance may use an explicit configuration or the default behavior from an earlier version. [Resource Tracking](https://argo-cd.readthedocs.io/en/stable/user-guide/resource_tracking/).

Read the effective configuration before inferring from a familiar key. In `annotation+label`, the presence of a label does not mean it is the authoritative source for tracking.

### Configuration Belongs to the Instance, Not Just One Application

Relevant keys in the Argo CD ConfigMap include:

```yaml
data:
  application.resourceTrackingMethod: annotation
  application.instanceLabelKey: app.kubernetes.io/instance
```

This snippet illustrates where the configuration lives, not a request to replace the entire ConfigMap of a running instance. Cross-check the configuration documentation for the matching version. [argocd-cm reference](https://raw.githubusercontent.com/argoproj/argo-cd/stable/docs/operator-manual/argocd-cm.yaml).

## 4. Reading the Tracking Annotation by the Identity It References

A common annotation:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/tracking-id: catalog-staging:apps/Deployment:catalog-staging/catalog-api
```

This example can be read as:

```text
Referenced Application: catalog-staging
Group/kind:             apps/Deployment
Namespace/name:         catalog-staging/catalog-api
```

For the core API group, the group portion may be empty:

```yaml
argocd.argoproj.io/tracking-id: tracking-lab:/ConfigMap:gitops-tracking-lab/tracking-owned
```

This is an example for reading, not an instruction to manually stamp ownership onto a shared object. The tracking ID should be cross-checked against metadata produced by a real sync path and the instance configuration.

The tracking ID build/parse mechanism records the Application, group, kind, namespace, and name. [Resource tracking implementation](https://raw.githubusercontent.com/argoproj/argo-cd/stable/util/argo/resource_tracking.go).

### Do Not Infer API Version from the Annotation

A tracking ID is not a record of the entire deployment source or API configuration. To know the source/manifest version, read the corresponding Application and operation.

For cluster-scoped resources or Applications configured in a non-default namespace, do not construct the string from memory. Read the value the system actually generates and the rules of the running version.

## 5. Tracking Labels and Business Labels Can Differ

In label mode, the familiar default key is:

```text
app.kubernetes.io/instance
```

An instance can choose a different key, such as:

```yaml
data:
  application.instanceLabelKey: argocd.argoproj.io/instance
```

A chart or operator may also use the instance label for its own purposes. If it collides with the key that has tracking meaning, changing the label can affect the association recognized by Argo CD.

### Labels Have Kubernetes Constraints

Label values have specific limits and syntax rules, including a 63-character length limit. Therefore, do not assume a long Application name will always be represented intact in a label. [Labels and Selectors](https://kubernetes.io/docs/concepts/overview/working-with-objects/labels/).

Validation or truncation behavior must be checked against the specific mode and version; do not use a truncated prefix as a unique identifier. `annotation+label` can provide an informational label while still using the annotation as the tracking source.

### Separate Keys by Operational Purpose

A key like `learning.example.com/application` may serve for classification in a lab. It does not become a tracking key just because its value matches an Application name.

When changing the instance label key in a real system, review selectors on Services, workloads, NetworkPolicies, or integrations that reference the old key. Do not modify an instance-wide tracking key as an uninventoried local fix.

## 6. Multiple Argo CD Instances Require Installation Context

Two instances can connect to the same cluster. An identical Application name in two places is not enough to determine who manages an object.

Relevant configuration:

```yaml
data:
  installationID: staging-delivery
```

Resources managed under the corresponding mechanism may carry the annotation:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/installation-id: staging-delivery
```

Installation ID helps distinguish recognition scope across installations. It is still not a lock preventing API writes from another instance or external tool.

When investigating, record:

```text
Argo CD instance → installation ID → Application → resource identity
```

If you lack permission to view the instance configuration, coordinate with the Argo CD operators to confirm. Do not infer an instance is the owner just because it can connect to the cluster or displays the object on a screen.

### Do Not Change the Installation ID for a Silent Handover

Changing the ID is a system-wide recognition change. You need an inventory of existing resources, a plan for new metadata, and post-transition reconciliation.

When multiple instances still declare the same object, changing how they identify it does not fix competing desired states.

## 7. A Copied Annotation May Not Reference the Object Itself

Suppose a tool copies a ConfigMap from a source namespace to another namespace and preserves the annotation:

```text
Original object: namespace-a/settings
Tracking:        app-a:/ConfigMap:namespace-a/settings

Copied object: namespace-b/settings
Preserved tracking: app-a:/ConfigMap:namespace-a/settings
```

With annotation-based tracking, the tracking on the copy does not match the copy's identity. Documentation notes that this case does not affect sync status and is not marked for pruning as a valid self-referencing resource of the original Application.

This supports tools that replicate resources across namespaces. However, observing the annotation alone is not enough to call the copy a resource managed by the original Application in the same way as the original.

### Cross-Check Full group/kind/namespace/name

If you only extract the Application name from the start of the string and ignore the resource portion after it, you can miss the most important point in a replication scenario.

The controller contains logic to verify self-referencing resources before feeding them into related reconciliation decisions. [Resource state processing](https://raw.githubusercontent.com/argoproj/argo-cd/stable/controller/state.go).

Do not craft an annotation with a mismatched identity to try to avoid pruning. It undermines the reliability of evidence and fails to establish who is responsible for updating the object.

## 8. The Resource Tree Contains More Than Directly Declared Resources

An Application may declare a Deployment, yet the UI also displays ReplicaSets and Pods through Kubernetes relationships:

```mermaid
flowchart TD
    A[Application] -->|tracking and desired| B[Deployment]
    B -->|ownerReferences| C[ReplicaSet]
    C -->|ownerReferences| D[Pod]
```

The edges do not have the same meaning. Argo CD can observe child resources without having a separate Git manifest for each Pod.

Before editing or adding a child resource to the repository, ask:

- Which controller created it?
- Should the desired state live on the parent resource or on the child object?
- If the child is modified, will the parent controller recreate or overwrite it?
- Does it have its own tracking, or does it only appear via a parent/child relationship?

### Operators and Generated Assets

For custom resources, an operator may create Deployments, Secrets, or off-cluster resources. Tracking the CR is not automatically a complete inventory of every asset or effect performed by the operator.

To handle the lifecycle, connect the Application to the CR, the CR to the controller/generated resources, and the operator's cleanup contract. Do not use the tree view as proof that every object follows the same pruning behavior.

## 9. From Tracking to a Prune Decision Involves Additional Conditions

Conceptual model:

```text
Live object identified as belonging to the Application
                 +
No matching identity remaining in current desired state
                 ↓
Candidate for pruning evaluation
```

You must still evaluate permissions, prune options, operation scope, resource retention options, confirmation requirements, and the Kubernetes lifecycle. Tracking is not an immediate delete command.

Conversely, an object not tracked by this Application and not in its desired state does not automatically become a prune target simply by residing in the same target namespace.

### Incorrect Tracking Has Two Types of Consequences

| Consequence | Investigation Example |
|---|---|
| Misidentified scope | A label copied by another tool is misinterpreted as ownership |
| Missing required association | Deleted/altered metadata makes old resources hard to identify |

Both require fixing the root cause of metadata and management scope. Do not simply turn the sync status green and leave objects without an accountable owner.

### Ownership Used for Lifecycle Decisions Still Requires Humans

Reporting "tracked by Application A" is a technical conclusion. Before deleting a resource with data or shared usage, you still need to know who is using it and who is responsible for handover or recovery.

## 10. One Resource Declared by Two Applications

If two sources render the same cluster/group/kind/namespace/name, contention over the same object can occur even if the Application names differ.

Symptoms may include:

- Tracking metadata toggling back and forth.
- Live configuration changing after different operations.
- Two Applications showing hard-to-explain diffs.
- One Application seeing the resource linked to another Application.

An appropriate safeguard can be used:

```yaml
spec:
  syncPolicy:
    syncOptions:
      - FailOnSharedResource=true
```

This option causes sync to fail when Argo CD detects the resource has already been applied by another Application. It does not replace ownership design or protect against tools outside Argo CD. [Fail the sync if a shared resource is found](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#fail-the-sync-if-a-shared-resource-is-found).

### Handover Requires Updating Both Ends

Do not simply change the annotation from name A to name B. A handover plan should specify which source stops declaring the resource, which operations might prune, which source takes over, and how data/live identity preservation is verified against the goal.

Two sides continuing to reconcile conflicting desired states will still compete even if a metadata value was briefly patched correctly.

## 11. Orphaned Resources Are an Investigation Signal, Not a Delete Command

Argo CD's orphaned resources monitoring helps detect namespaced top-level resources not belonging to an Application within the feature's scope. Configuration lives on the AppProject and has its own exceptions and filters. [Orphaned Resources Monitoring](https://argo-cd.readthedocs.io/en/stable/user-guide/orphaned-resources/).

Distinguish between:

```text
Resource not yet managed by Argo CD
Resource intentionally managed by another tool
Leftover resource after a flawed migration
```

All three may require different handling. Having no Argo CD tracking does not mean having no operational owner.

### Questions to Ask Before Adopting Management

- Does the resource belong in the desired Git source?
- Do current values differ from the content intended to be applied?
- Is another controller/tool still writing to it?
- Is there data, an address, or an identity that must be preserved?
- Once tracking is adopted, how will prune/delete lifecycles change?

Adoption should go through declarative configuration and verified operations. Do not turn attaching a metadata key into the entire ownership adoption process.

## 12. Changing the Tracking Method Is an Instance-Wide Change

For example, switching from label to annotation requires a plan to update metadata on existing resources, rather than changing one config line and assuming every object has migrated.

The Argo CD 3.0 upgrade guide describes the default switch to annotation and scenarios where resources can be left behind if the transition does not update them completely, especially when optimizations only apply out-of-sync resources. [v2.14 to 3.0: annotation tracking](https://argo-cd.readthedocs.io/en/stable/operator-manual/upgrading/2.14-3.0/#use-annotation-based-tracking-by-default).

A plan should include:

1. Record the current method, label key, and installation ID.
2. Inventory affected Applications and resources.
3. Cross-check the upgrade guide for the exact target version.
4. Execute required sync/migration steps with a clear scope.
5. Verify new tracking on a representative sample and check for leftovers.
6. Retain evidence before allowing subsequent deletion decisions.

Do not treat an app showing `Synced` as proof that every object has received metadata under the new mechanism. Content comparison status and the tracking migration process must be verified separately.

## 13. Lab: Same Namespace and Business Label Does Not Mean Same Ownership

The lab uses an existing `gitops-tracking-lab` namespace, a dedicated Application, and a new ConfigMap with no other manager. Keep the current instance's tracking mode; do not change system-wide settings for this exercise.

### 13.1. Record the Effective Tracking Configuration

If permitted, read only the relevant fields. PowerShell example:

```powershell
$settings = kubectl get configmap argocd-cm -n argocd -o json | ConvertFrom-Json
if ($LASTEXITCODE -ne 0) { throw 'Failed to read Argo CD configuration' }
$settings.data.'application.resourceTrackingMethod'
$settings.data.'application.instanceLabelKey'
$settings.data.installationID
```

Empty fields must be interpreted using the defaults of the installed version; do not assume they are always label or always annotation. If you lack read permissions, get confirmation from the instance administrators before interpreting the lab.

### 13.2. Source of the ConfigMap Managed by the Application

In path `labs/resource-tracking`, create `kustomization.yaml`:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources:
  - owned.yaml
```

`owned.yaml`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: tracking-owned
  namespace: gitops-tracking-lab
  labels:
    learning.example.com/application: tracking-lab
data:
  origin: git
```

Do not manually populate Argo CD-specific tracking annotations or labels. Let the system's sync path generate the corresponding metadata.

Application:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: tracking-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/resource-tracking
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-tracking-lab
```

Substitute the repository, verify project/permissions, and create the Application following lab procedures. The example leaves automated sync disabled so each action's milestone can be recorded.

Commit/push, then review/sync:

```bash
argocd app diff tracking-lab
argocd app sync tracking-lab
kubectl get configmap tracking-owned -n gitops-tracking-lab -o yaml --show-managed-fields
argocd app get tracking-lab -o tree
```

Read the metadata based on the actual mode; record the Application ID, resource identity, installation if present, and UID.

### 13.3. Create an Out-of-Desired ConfigMap with the Same Business Label

Verify the name `tracking-outside` does not exist yet, then create the lab resource:

```bash
kubectl create configmap tracking-outside -n gitops-tracking-lab --from-literal=origin=manual-lab
kubectl label configmap tracking-outside -n gitops-tracking-lab learning.example.com/application=tracking-lab
kubectl get configmap tracking-outside -n gitops-tracking-lab -o yaml
```

The key `learning.example.com/application` here is only a business label for the exercise. Before practicing, ensure the instance is not configured to use this exact key for tracking.

Compare the two objects:

| Attribute | tracking-owned | tracking-outside |
|---|---|---|
| Namespace | Same | Same |
| Sample business label | tracking-lab | tracking-lab |
| In Application's desired state | Yes | No |
| Tracking created by Application sync | Read according to mode | Must not be assumed from business label alone |

If orphan monitoring is enabled, the outside resource may be displayed under that feature. If not enabled, do not use the absence of a UI row to conclude the object does not exist.

### 13.4. Observe Prune Candidate from a Previously Managed Resource

Edit `kustomization.yaml` in Git to:

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
resources: []
```

Commit/push the new revision and confirm the empty render succeeds. The `owned.yaml` file may remain in the repository but is no longer built into desired state.

```bash
argocd app get tracking-lab --refresh --show-operation
argocd app manifests tracking-lab
argocd app diff tracking-lab
argocd app sync tracking-lab --prune --dry-run
```

Only within this dedicated lab, after verifying the deletion candidate is indeed `tracking-owned` and no shared resources are involved, execute:

```bash
argocd app sync tracking-lab --prune
kubectl get configmap tracking-owned -n gitops-tracking-lab
kubectl get configmap tracking-outside -n gitops-tracking-lab -o yaml
```

A resource previously tracked by the Application and no longer in desired state is an object to be evaluated for pruning; the outside ConfigMap does not automatically fall into that set due to sharing a namespace or business label.

Distinguish `NotFound` for the deleted object from permission or connection errors. Record the operation result and the state of both objects at the same timestamp.

### 13.5. Finish the Lab Responsibly

Return the source to the state you want to keep after the exercise. If cleaning up the ConfigMap created outside the Application, do so within the verified lab scope; do not expect the Application to automatically adopt or delete it just because the label value matches.

The point to demonstrate is determining ownership using multiple pieces of evidence, not the ability to delete every object in a namespace.

## 14. An Ownership Reading Workflow on Real Systems

```text
Pin down resource identity
        ↓
Read the instance's tracking method/key/installation
        ↓
Read live metadata and verify self-reference to the object
        ↓
Locate the related Application/source/manifest
        ↓
Read ownerReferences and managedFields per investigation goal
        ↓
Confirm operational owner before lifecycle decisions
```

Diagnoses to avoid:

| Hasty Conclusion | Missing Check |
|---|---|
| Has instance label so must belong to app | Effective tracking mode and key |
| In target namespace so app manages it | Desired state and object tracking |
| Tracking says app A so A controls every field | Field management and other controllers |
| Pod in app tree has its own Git manifest | Owner/dependent relationship |
| Copy has annotation so it will prune with original | Does the annotation match the copy's identity? |
| No tracking so nobody uses it | Owner outside Argo CD |
| Changing metadata completes handover | Two sources still reconciling and deletion lifecycle |
| Changing tracking mode updated all objects | Migration/sync evidence on live objects |

## 15. Desired Outcomes When Determining Ownership

You should be able to answer which instance recognizes the resource, which Application is involved, which metadata carries tracking meaning, and where the resource resides in the desired source.

When you separate tracking from ownerReferences, field management, and API permissions, decisions to modify, hand over, or delete have a clearer basis. Git holds the management intent, while live metadata and Application state verify that scope within the Kubernetes resource lifecycle.
