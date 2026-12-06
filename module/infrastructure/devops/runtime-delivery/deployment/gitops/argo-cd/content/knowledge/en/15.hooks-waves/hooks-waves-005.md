# Preparing Namespaces, CRDs, and Custom Resources by Dependency

A custom resource may be just a few lines of YAML, yet it requires many foundational prerequisites before it works: an appropriate namespace, a registered API, the right version/schema, controller permissions, and ready webhooks if applicable. Ordering only makes sense when those dependencies are clearly distinguished.

This lesson belongs to the **Hooks and waves** chapter of the **DEVOPS_ARGO_CD** module. You will prepare a Namespace, CustomResourceDefinition, and custom resource in a GitOps plan, understand dry-run limitations, and build evidence for each milestone before deploying dependent resources.

## 1. Distinguish API Definition from Object and Controller

| Component | Role | Scope to remember |
|---|---|---|
| Namespace | Container for namespaced resources | Namespace itself is a cluster-scoped resource |
| CustomResourceDefinition (CRD) | Registers the API kind along with schema/versions | Cluster-scoped resource |
| Custom resource (CR) | An object of that API kind | Namespaced or cluster-scoped per CRD |
| Controller/operator | Reconciles CRs into actual behavior | Has its own watch scope and permissions |

For example, a CRD defines the kind `DeliveryCheck`. A `DeliveryCheck` object can be stored in the API once the CRD is ready, but it will not run any check if no controller implements that functionality.

Kubernetes distinguishes custom resources from custom controllers: the API extension stores and serves data; the controller adds the control loop to realize desired state. [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/).

### Three Milestones to Read Separately

```text
API can accept the object
Controller can reconcile the object
Business outcome of the object has met its goal
```

Do not use a single successful `kubectl get` to prove all three milestones.

## 2. Sketch Dependencies Based on Real Conditions

A conceptual diagram:

```mermaid
flowchart TD
    A[Required Namespace] --> C[Controller and base config]
    B[CRD and API version] --> D[Custom resource accepted]
    C --> E[Controller reconciles custom resource]
    D --> E
    F[Appropriate webhook and certificate] --> D
    E --> G[Status or Ready criteria]
    G --> H[Dependent workload]
```

Not every system has webhooks. If one does, that branch must be verified according to the actual admission/conversion design.

Sample dependency table:

| Resource or step | What is needed beforehand? | What evidence is needed? |
|---|---|---|
| Namespaced CR | Namespace and corresponding API | Correct namespace, API is served |
| Controller Deployment | Namespace, RBAC, config, required APIs | Rollout and controller status |
| CR with admission webhook | Webhook endpoint/certificate and matching rules | API request accepted per policy |
| Workload using CR outcome | CR reconciled to required state | Meaningful conditions/health |

Start from this table before assigning a wave sequence. If conditions are not defined, waves only express request submission order.

## 3. A CR's Namespace Differs from the Application's Namespace

Example:

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: dependency-lab
  namespace: argocd
spec:
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-crd-lab
```

The Application object resides in `argocd`. The lab's namespaced CR resides in `gitops-crd-lab`. The CRD registering the API is cluster-scoped and has no namespace.

When a CRD has `spec.scope: Namespaced`, each CR needs an appropriate namespace. With `Cluster` scope, do not put a namespace on the CR as a way to restrict it; scope is determined by the API definition.

A namespace does not contain a CRD even if the operator is installed in that namespace. This is an important point when deciding who manages shared APIs. [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/).

### Choose a Clear Namespace Provisioning Source

You can have the platform pre-provision it, declare the Namespace in the Application source, or use `CreateNamespace` for an appropriate destination. Choose one clear metadata/lifecycle ownership model; avoid two sources competing over values on a shared namespace.

If using a Namespace manifest, order it before namespaced resources so reviewers see the dependency. If the namespace is externally provisioned, keep evidence that provisioning completed before dependent rollouts.

## 4. Plan Waves by Milestone

An illustrative layout for an Application with single ownership:

| Wave | Resource group | What must be checked |
|---|---|---|
| -30 | Namespace managed in the plan | Name, metadata, permissions, and status |
| -20 | CRD | API/schema/versions established |
| -10 | Controller, RBAC, and foundational components | Controller/webhook truly ready |
| 0 | Custom resources | API accepts and controller reconciles |
| 10 | Workload depending on CR outcome | Dependency health reflects actual criteria |

This is a reference design diagram, not mandatory wave numbers. Some operators have their own bootstrap flow and require following their installation package and contract rather than applying a rigid template.

Lower waves are evaluated first within the same phase; phase still precedes wave. Do not put a CR in PreSync with a regular CRD in Sync and assume negative numbers resolve every dependency. [Sync Phases and Waves](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-waves/).

### The Engine Handles Dependencies, Yet the Plan Must Still Be Readable

The sync engine has task sorting and adjustment logic for Namespace/resource and CRD/CR relationships. This assists deployment, but does not express webhook dependencies, permissions, watch scopes, or business readiness. [Dependency adjustment in sync tasks](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_tasks.go).

Do not intentionally declare an order contradicting dependencies to rely on an implementation detail. Use a source that is easy to review and verify against the real version.

## 5. Creating a CRD Is Not Enough: Check Established and Discovery

After the CRD is applied, the API server must finish registering the API type. `Established` along with appearing in discovery are the pieces of evidence to check.

Kubernetes notes a delay between creating a CRD and serving its endpoint. Discovery helps verify the API type is usable. [CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/).

Illustrative read commands:

```bash
kubectl get crd deliverychecks.learning.example.com -o yaml
kubectl wait --for=condition=Established crd/deliverychecks.learning.example.com --timeout=60s
kubectl api-resources --api-group=learning.example.com
```

`kubectl wait` waits for a condition with a bounded timeout. If it times out, inspect conditions and actual errors before deploying further. [kubectl wait](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_wait/).

### Match Full API Identity

```text
CRD group:    learning.example.com
Version:      v1alpha1 served
Kind:         DeliveryCheck
Plural:       deliverychecks
Scope:        Namespaced
```

The CR must use the matching `apiVersion` and `kind`. Having the CRD in the cluster without serving the exact version requested by the CR can still cause mapping/API errors.

When investigating, distinguish between the API type not existing yet and an object with a specific name not existing yet.

## 6. Controller Ready Is Another Gate

An `Established` CRD does not prove the operator is running, has permissions, or is watching the namespace holding the CR.

Questions about the controller:

| Question | Observed data |
|---|---|
| Are the Pod/controller running? | Deployment, Pod, events, and logs |
| Does it have read/write permissions for the CR kind? | RBAC and Forbidden errors |
| Is it watching the right namespace? | Operator scope/watch configuration |
| Does it support this API version/spec? | Operator version and API contract |
| Does it write conditions/status properly? | CR status and reconcile logs |
| Are there off-cluster dependencies? | Connectivity, credentials, state of related systems |

An operator Pod being Ready only indicates the Pod condition declared by the operator. If functionality requires a sidecar/auxiliary process or webhook, continue checking the corresponding milestone.

### CR Health Must Be Meaningful

For a later workload wave to wait until a CR is ready, the CR's health assessment must accurately reflect controller state, including condition freshness where appropriate.

Do not write a health check that always returns Healthy just to unblock the operation. Instead, identify which condition expresses the desired state and how failures are recognized. [Resource Health](https://argo-cd.readthedocs.io/en/stable/operator-manual/health/).

If there is no controller/status/health yet, limit your conclusion to the API having accepted the object. Do not call that a completed business dependency.

## 7. Webhooks Can Create a Separate Bootstrap Chain

Some APIs use admission or conversion webhooks. In that case, the CRD may reference a Service/certificate provided by another component.

Issues that can occur:

- The webhook Service does not have ready endpoints yet.
- Certificates or CA bundles are not properly configured yet.
- Conversion needs to call a component not yet deployed.
- Admission rules take effect before the backend is ready.
- The operator becomes Ready only after creating a resource that the webhook itself is blocking.

Waves can help with ordering, but cannot generate valid certificates or resolve wait cycles on their own. Read the operator's bootstrap/upgrade design and split milestones accordingly.

### Do Not Alter Admission Mechanisms Just to Turn Sync Green

If the error lies in a webhook, collect API messages, Service/EndpointSlices, logs, and relevant certificates per your permissions. Pick a fix based on root cause; do not treat disabling validation or relaxing policies as the default solution for deployment ordering.

For a PreSync step that needs to use a CR, the simplest way to reason is usually that the API/controller dependency has already been provisioned and verified at an earlier foundational layer.

## 8. Dry-Run When the CR Type Does Not Exist Yet

Before real apply, Argo CD runs validation checks. If the CR type does not exist in the cluster yet, the tool may not find the corresponding API.

Two situations to distinguish:

| Situation | How to interpret |
|---|---|
| Corresponding CRD is in the same sync | Argo CD supports recognizing the dependency and skipping dry-run appropriately for the missing type |
| CRD is created externally or by another controller | Must clarify the API provisioning source and its readiness condition |

For justified cases, there is an option:

```yaml
metadata:
  annotations:
    argocd.argoproj.io/sync-options: SkipDryRunOnMissingResource=true
```

It can be declared per resource or at the Application level. The documentation notes that dry-run still runs once the CRD exists. [Skip Dry Run for new custom resources types](https://argo-cd.readthedocs.io/en/stable/user-guide/sync-options/#skip-dry-run-for-new-custom-resources-types).

### Skipping Dry-Run Does Not Create the API

This option does not install CRDs, does not start operators, and does not guarantee the real apply request will succeed. If the API is still not served when the CR needs to be written, the dependency failure remains.

Do not add this option Application-wide as the first step for every custom resource error. Read the root cause and apply narrow scope only when truly needed.

In the sync implementation, there are dedicated steps for discovery, CRD processing, and waiting for it to be established. That still does not replace the controller's domain readiness gate. [Sync context](https://raw.githubusercontent.com/argoproj/argo-cd/stable/gitops-engine/pkg/sync/sync_context.go).

## 9. Split Applications by Ownership, Not Arbitrary Wave Numbers

A system can separate:

```text
Platform Application: CRDs, operators, and shared components
Business Application: CRs and workloads for an environment
```

This model separates permissions and lifecycles, but two independent Applications do not wait for each other simply because the platform app uses wave -10 and the business app uses wave 0.

You need a defined dependency delivery mechanism: a provisioning workflow, an orchestration layer with appropriate health, or a verification milestone before allowing the dependent deployment.

### Shared CRDs Need a Single Owner

Do not let each business application bring a different CRD version for the same API. Two sides can fight over schema/versions of a cluster-scoped resource even if their CRs live in different namespaces.

Suggested responsibility table:

| Component | Expected owner | Review scope |
|---|---|---|
| CRD | Platform team or operator owner | Whole cluster and all CRs using the API |
| Operator | Control system owner | Permissions, watch scope, runtime, and upgrades |
| Environment CR | Team consuming the API per contract | Namespace, spec, and related data |
| Workload using result | Application team | Serving criteria and dependencies |

If a real application truly needs permission to install CRDs, that permission must be granted purposefully. Permission to create namespaced CRs does not automatically include cluster-scoped API management permission.

## 10. API Upgrades Require Compatibility Checks, Not Just Creation Order

When a CRD already exists, a schema/version change can affect existing CRs. Before upgrading, verify:

- API versions currently used by existing CRs.
- Served versions and the corresponding storage version.
- Conversion capability and webhook dependencies if any.
- Fields with changed types, validation rules, or defaults.
- Whether the new operator can read existing states/CRs.
- Recovery options appropriate for stored data.

Waves help organize already-designed deployment steps. They do not turn two incompatible versions into a safe upgrade.

### Fresh Creation and Upgrades Are Two Different Tests

A set of manifests running on a clean cluster does not prove an upgrade from an existing state succeeds. When reviewing an operator/CRD, reproduce representative CRs and data held by real environments.

Do not change a CRD from `Namespaced` to `Cluster` scope as if merely moving a resource's location. Changing the API model requires a migration plan aligned with what the system supports.

## 11. Lab: Namespace, CRD, and CR Across Three Waves

The lab demonstrates registering an API and storing a namespaced CR. It does not install a controller for the custom CR kind, so it does not prove any business task was executed.

Use a lab cluster where creating Namespaces and CRDs is allowed, with an API name that has no other owner. Do not test on a shared CRD or shared namespace.

### 11.1. Namespace at Wave -30

In path `labs/crd-dependency`, create:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: gitops-crd-lab
  annotations:
    argocd.argoproj.io/sync-wave: "-30"
  labels:
    learning.example.com/purpose: crd-dependency-lab
```

The Namespace is declared directly in this run. Do not simultaneously use `managedNamespaceMetadata` to set competing values for the same namespace.

### 11.2. CRD at Wave -20

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: deliverychecks.learning.example.com
  annotations:
    argocd.argoproj.io/sync-wave: "-20"
spec:
  group: learning.example.com
  scope: Namespaced
  names:
    plural: deliverychecks
    singular: deliverycheck
    kind: DeliveryCheck
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              required:
                - message
              properties:
                message:
                  type: string
                owner:
                  type: string
```

The CRD specifies a simple schema for the exercise. There is no webhook or status controller here, separating API registration needs from business control needs.

### 11.3. CR at Wave 0

```yaml
apiVersion: learning.example.com/v1alpha1
kind: DeliveryCheck
metadata:
  name: first-check
  namespace: gitops-crd-lab
  annotations:
    argocd.argoproj.io/sync-wave: "0"
spec:
  message: created-after-api-registration
  owner: training
```

Do not add `SkipDryRunOnMissingResource` out of habit: the corresponding CRD is in the same sync plan. If the environment reports an error, check source/rendering and the version-specific message before changing options.

### 11.4. Application

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: crd-dependency-lab
  namespace: argocd
spec:
  project: default
  source:
    repoURL: https://git.example.com/training/argo-labs.git
    targetRevision: main
    path: labs/crd-dependency
  destination:
    server: https://kubernetes.default.svc
    namespace: gitops-crd-lab
```

Replace the repository with your real source. Verify the AppProject and deployment credentials/identity permit the lab Namespace, CRD, and CR. The Application resides in the pre-provisioned Argo CD namespace.

Do not enable automated sync or prune in the example so you can observe an explicit run and separate creation from teardown.

### 11.5. Review and Execute

Commit/push, record the revision to deploy, create the Application per lab procedure, then inspect:

```bash
argocd app manifests crd-dependency-lab
argocd app diff crd-dependency-lab
argocd app sync crd-dependency-lab --async
argocd app get crd-dependency-lab --show-operation
```

While monitoring, collect evidence per layer:

```bash
kubectl get namespace gitops-crd-lab -o yaml
kubectl get crd deliverychecks.learning.example.com -o yaml
kubectl wait --for=condition=Established crd/deliverychecks.learning.example.com --timeout=60s
kubectl api-resources --api-group=learning.example.com
kubectl get deliverychecks.learning.example.com -n gitops-crd-lab -o yaml
```

Cross-check schema, scope, served version, and the `first-check` object. If a read command returns an error, distinguish an absent API type from a missing specific CR name or a permission error.

### 11.6. Conclusions Within Lab Scope

Evidence to collect:

| Milestone | Expected result |
|---|---|
| Namespace | Correct name/cluster and able to hold resources |
| CRD | Appropriate API definition established |
| Discovery | `DeliveryCheck` kind is served |
| CR | Spec stored by the API as declared |
| Operation | Appropriate resource results and messages |
| Business logic | No controller exists, so do not conclude any job ran |

A CR lacking status in this lab is expected by design. Do not manually patch a Healthy label or status data to make the report look like a complete operator.

## 12. Targeted Failure Test to Identify the Right Layer

In a separate lab run after the initial state has been recorded, create a commit changing the CR to:

```yaml
spec:
  message: 123
  owner: training
```

`message` in the schema was declared as `string`, whereas the example above supplies a number. Review/apply per lab procedure and read the error from the check step or the API.

Questions to answer:

1. Do the Namespace and CRD still exist?
2. Does the CR's API version match?
3. Is the error caused by a missing CRD or by schema-invalid data?
4. Does changing the wave fix the data type?
5. After committing a fix back to a string, what are the new revision and operation result?

Do not enable `Validate=false` or `SkipDryRunOnMissingResource` to hide invalid-data causes. A schema-invalid request still needs to be corrected to match the API contract.

If testing version errors, do so in a separate branch/run and record which version is actually served. Introducing multiple failure types at once makes dependency identification harder.

## 13. Decommission by Dependency and Keep Cleanup Controllers Running Until Needed

A creation plan should go hand-in-hand with teardown. For CRs with finalizers or off-cluster assets, keep the necessary controller running until the corresponding cleanup finishes.

A conceptual sequence:

```text
Stop/migrate consumers
Decommission CRs following data procedures
Verify cleanup and that no CRs still use the API
Decommission controller/API per ownership
Decommission namespace once all contents have been evaluated
```

In an operation with pruning, wave order is processed in a direction suited for teardown, yet you still must consider scope, options, and other dependencies. Do not treat a sequence of numbers as proof that all off-cluster cleanup finished.

Kubernetes uses finalizers to retain resources until cleanup conditions are resolved. Removing finalizers arbitrarily can bypass obligations the controller is executing. [Finalizers](https://kubernetes.io/docs/concepts/overview/working-with-objects/finalizers/).

### CRDs Have API-Wide Impact

Deleting a CRD removes the endpoint and deletes all custom objects stored under that API; recreating a CRD of the same name does not restore previous objects. Therefore, inventory CRs across the full appropriate scope before deciding to remove a shared CRD.

For the lab, clean up only resources belonging to the exercise after confirming no other party uses them. In real systems, preserve data/recovery capability according to application design before removing an API.

## 14. Diagnosing by Dependency Layer

| Symptom | Investigation area |
|---|---|
| Namespace not found | Namespace provisioning source, name, and operation scope |
| Forbidden for Namespace/CRD | Cluster-level permissions of the deployment identity |
| No matches for kind or API missing | Group/version/kind, CRD, and discovery |
| CRD exists but CR version unusable | Served versions and source configuration |
| Validation rejects field | Schema and CR field types/values |
| Webhook timeout or certificate error | Backend, endpoints, certificates, and bootstrap |
| CR saved but status does not progress | Controller, watch scope, permissions, and external dependencies |
| Next wave does not get its turn | Health/conditions of earlier dependencies |
| CR stuck in Terminating | Finalizers and cleanup controller |
| Changing wave does not fix the error | Cause may be permissions, schema, or controller behavior |

Collect revision, final manifests, operation messages, and API results from the same point in time. Find the first layer that fails to satisfy its condition; do not treat later-group resources not yet appearing as an independent bug when an earlier dependency is missing.

## 15. Expected Outcomes When Preparing Extension APIs

You should be able to state who provisions the namespace, which CRD serves the required API version, which controller reconciles the CR, and which signal indicates the dependency outcome is ready.

When API registration, object acceptance, and task completion are clearly separated, hooks/waves become an explainable deployment plan. Git holds intent and revision, while operations and cluster state provide evidence that each dependency was met.
