# Distinguishing CRD, Custom Controller, and Operator

> **Chapter:** Extending Kubernetes
>
> **Context:** Kubernetes orchestrates workloads based on *desired state*. Beyond built-in resources like Pod, Deployment, Service, and StatefulSet, organizations can extend the API and automate complex application operations using **CustomResourceDefinition (CRD)**, **custom controller**, and **Operator**. These three terms are closely related, yet **not synonymous**.

## 1. The Problem: Making Kubernetes Understand a New Domain Object

Suppose a platform team wants developers to simply declare:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
~~~

The platform team expects Kubernetes to automatically create a Deployment with three Pods, a Service connecting to the Pods, monitor readiness, handle changes to `spec.replicas`, and report status into `WebApp`'s `status`.

However, **Kubernetes does not perform all those actions just because it sees YAML with `kind: WebApp`**. Three parts must be separated:

1. **CRD** tells the Kubernetes API that a new `WebApp` resource type exists, which schema is valid, and whether the resource is namespaced or cluster-wide.
2. **Custom resource (CR)** is a specific `WebApp` object such as `shops/storefront`, containing the user-declared desired state.
3. **Custom controller** reads and watches those objects, compares desired state with actual state, and creates, modifies, or deletes related resources.
4. **Operator** is a pattern for designing and deploying controllers to automate operational knowledge for a system, which can include provisioning, upgrades, backups, recovery, and failure handling.

Therefore, **a CRD is the API definition, a controller is the control-loop implementation, and an Operator is the packaging of operational expertise into that control process**.

### Learning Objectives

After this lesson, you will be able to:

- Distinguish CRD, CR, custom controller, and Operator by role and example.
- Explain the `watch → reconcile → status update` mechanism and convergence toward desired state.
- Read examples of a CRD with an OpenAPI schema, a custom resource, a controller, and `status`.
- Recognize RBAC, finalizers, ownerReferences, API versions, and critical operational requirements.
- Diagnose scenarios such as "CR created but no Pods", "Operator not reconciling", or "CR deletion stuck in Terminating".
- Practice safely observing API extensions before deciding to install an Operator on a cluster.

## 2. The Big Picture

~~~mermaid
flowchart TD
    C["CRD: defines kind WebApp,<br/>schema, versions, scope"] --> A["API server serves<br/>WebApp API"]
    U["User / GitOps"] --> R["Custom resource:<br/>WebApp storefront"]
    A --> R
    R --> W["Custom controller<br/>WATCH / reconcile"]
    W --> D["Deployment"]
    W --> S["Service"]
    D --> P["ReplicaSet / Pod"]
    P --> H["Readiness, endpoints,<br/>actual state"]
    H --> W
    W --> T["WebApp.status<br/>conditions, readyReplicas"]
    T --> R
    O["Operator pattern:<br/>domain knowledge + controller(s)"] -.-> W
~~~

This diagram shows a common architecture, not a requirement for every CRD: some CRDs only store data for external systems to read, and there are custom controllers that **do not need a CRD** because they watch built-in Kubernetes resources.

Summary table:

| Concept | Question Answered | What Is It? | Creates Pods Automatically? |
|---|---|---|---|
| **CRD** | "What kind of resource can be created?" | Definition of a new API resource | No |
| **CR (custom resource)** | "How does the user want a specific object configured?" | Instance of the resource type provided by a CRD | No, without control logic |
| **Custom controller** | "What should be done so actual state matches desired state?" | Program that watches the API and reconciles | Yes, if programmed to do so |
| **Operator** | "How do we automate operating a specialized system?" | Pattern packaging operational expertise, usually controller + CRD + lifecycle workflows | Yes, depending on design |
| **Admission webhook** | "Should this API request be modified or accepted?" | Extension checking/mutating requests at admission time | Does not replace continuous reconciliation |

Remember the difference between **declaring data** and **executing behavior**. A new resource can be stored successfully by the API server while nothing acts upon it.

## 3. CRD: Extending the Set of Kubernetes Resource Types

### 3.1. What Does a CustomResourceDefinition Define?

`CustomResourceDefinition` is a cluster-scoped resource in the `apiextensions.k8s.io` API group. When a valid CRD is created and established by the API server, Kubernetes can serve a new resource type via the REST API, for example:

~~~text
/apis/platform.example.org/v1alpha1/namespaces/shops/webapps/storefront
~~~

Key parts of a CRD include:

| Field | Meaning |
|---|---|
| `metadata.name` | Typically `<plural>.<group>`, e.g. `webapps.platform.example.org` |
| `spec.group` | New API group, e.g. `platform.example.org` |
| `spec.names.plural` | Plural name used in the API path, e.g. `webapps` |
| `spec.names.singular` | Singular name, e.g. `webapp` |
| `spec.names.kind` | Kind used in YAML, e.g. `WebApp` |
| `spec.names.shortNames` | Optional alias for `kubectl` commands |
| `spec.scope` | `Namespaced` or `Cluster` |
| `spec.versions[]` | Served API versions, marked with `served` and `storage` |
| `schema.openAPIV3Schema` | Data structure, validation/defaulting rules of the resource |
| `subresources.status` | Allows updating `status` through a separate endpoint when enabled |
| `subresources.scale` | Supports the `scale` interface when properly defined |

**A CRD is cluster-scoped even when the custom resources it creates are Namespaced.** Creating/editing/deleting a CRD therefore affects the availability of a resource type across the entire cluster.

### 3.2. What API Capabilities Does a CRD Provide?

Once a CRD is properly established, the API server can:

- Accept `CREATE`, `GET`, `LIST`, `WATCH`, `UPDATE`, `PATCH`, and `DELETE` for custom resources.
- Store and retrieve CRs via the API storage backend (typically etcd).
- Apply schema validation, field pruning/defaulting per CRD capabilities.
- Integrate with authentication, authorization/RBAC, and API discovery.
- Support watch, metadata, finalizers, ownerReferences, and certain declared subresources.
- Publish the structure so clients can discover and use the resource.

**A CRD does not inherently know how to create a Deployment, Service, database, cloud account, or backup.** Those behaviors must be implemented by a controller, Operator, or external system.

### 3.3. How Does a CRD Differ from a Built-In API Server Binary?

For built-in resources like `Deployment`, Kubernetes provides both the API definition and the built-in controller. With a CRD, you add the API definition, but **a dedicated controller does not appear automatically**.

If you need an API with complex semantics that CRDs cannot satisfy, Kubernetes also offers **API aggregation** to serve an API group from a custom extension API server. That is a different mechanism from CRDs and usually carries higher implementation and operational overhead. Do not assume CRDs and aggregated APIs are the same.

## 4. Example CRD with a Clear Schema

The CRD below is a **design example**, used purely to explain structure. It registers the `WebApp` API kind cluster-wide when installed; do not apply it to shared or production clusters just for testing.

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: webapps.platform.example.org
spec:
  group: platform.example.org
  scope: Namespaced
  names:
    plural: webapps
    singular: webapp
    kind: WebApp
    shortNames:
      - wapp
  versions:
    - name: v1alpha1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          required:
            - spec
          properties:
            spec:
              type: object
              required:
                - image
                - replicas
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 0
                  maximum: 20
            status:
              type: object
              properties:
                observedGeneration:
                  type: integer
                  format: int64
                readyReplicas:
                  type: integer
                  format: int32
      subresources:
        status: {}
~~~

### 4.1. Breaking Down Each Part

- `webapps.platform.example.org` is the CRD name formed from plural and API group.
- `kind: WebApp` is the type user manifests declare.
- `scope: Namespaced` places each custom resource inside a namespace.
- `v1alpha1` indicates the example API version; an alpha name does not prove actual stability, though by convention it signals an API under development.
- `served: true` lets the API server accept requests for this version.
- `storage: true` selects the storage version; a CRD can have multiple served versions, but only one storage version is designated.
- The schema requires `spec.image` to be a non-empty string and `spec.replicas` to be an integer from 0 to 20.
- `subresources.status: {}` creates a dedicated status update path, letting the controller update observed state without overwriting `spec` during normal updates.

**Important caveat:** `maximum: 20` only validates the CR's contract in the example. It does not grant CPU/RAM quota, guarantee scheduler capacity, or guarantee the application can handle 20 replicas.

### 4.2. API Validation vs. Business Validation

Schemas can validate data such as numeric types, min/max, strings, required fields, and object structure. However, a schema-valid `WebApp` CR can still fail operationally:

~~~yaml
spec:
  image: registry.example.invalid/storefront:not-found
  replicas: 3
~~~

The image name is a valid string, yet the registry/tag may not exist. The API server can persist the CR, and the controller creates a Deployment whose Pods then hit `ImagePullBackOff`. Similarly, a CR might reference a missing Secret; that is typically an error the controller must detect and expose via `status.conditions`.

If you need cross-field logic or checks against external systems, you can use validation rules supported by CRDs (such as CEL in suitable versions), admission webhooks, or validation inside the controller. Choose the mechanism based on validation scope and operability.

## 5. Custom Resource: A Concrete Instance of a CRD

Once the `WebApp` CRD is properly installed, users can create a CR:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
~~~

`WebApp/shops/storefront` is **one object** of type `WebApp`, just as `Deployment/shops/storefront` is one object of type `Deployment`. The CRD is the type definition; the CR is the instance.

With this CRD, read commands you can use include:

~~~bash
kubectl -n shops get webapps
kubectl -n shops get webapp storefront -o yaml
kubectl -n shops describe webapp storefront
kubectl api-resources --api-group=platform.example.org
~~~

These commands only work if the cluster actually has the CRD/API group and the account has appropriate permissions. Running `kubectl get webapps` before the CRD is installed may return `the server doesn't have a resource type "webapps"`; that is a missing API type, not a Pod error.

### 5.1. Desired State Lives in Spec; Observed State Lives in Status

An active CR might have status updated by its controller:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shops
  generation: 3
spec:
  image: registry.example.invalid/storefront:1.4.0
  replicas: 3
status:
  observedGeneration: 3
  readyReplicas: 2
~~~

This status example illustrates that the controller has observed desired-state generation 3, yet sees only 2/3 replicas Ready. Kubernetes **does not automatically generate `observedGeneration` or `readyReplicas` for custom CRs** with this domain meaning; those fields are defined by the CRD author and updated by the controller.

When a CR uses the `status` subresource, clients typically edit `spec` via the main endpoint; the controller updates `status` via `/status`, with RBAC allowing `update`/`patch` on that subresource. Separating the two paths prevents the controller from accidentally overwriting user intent.

### 5.2. Which Namespaces Do CRDs and CRs Live In?

- CRD `metadata.name=webapps.platform.example.org` is cluster-scoped.
- CR `metadata.namespace=shops` exists in namespace `shops` because the CRD has `scope: Namespaced`.
- If a CRD has `scope: Cluster`, CR instances have no namespace.
- A controller can watch one namespace or many namespaces; **the controller's watch scope is not automatically decided solely by the CRD scope**.
- The controller's RBAC must match its watch scope. A controller watching all namespaces typically needs cluster-scoped permissions; a controller watching only one namespace can use Role/RoleBinding for the corresponding namespaced permissions.

## 6. Custom Controller: The Reconciliation Loop

### 6.1. What Work Does a Controller Perform?

A **controller** is a program that observes Kubernetes resources, determines the difference between desired state and observed state, and takes the actions necessary to gradually converge the system.

For `WebApp`, a custom-written controller may:

1. Watch `WebApp` CRs and the Deployments/Services it manages.
2. When changes occur, place the `namespace/name` key into a workqueue.
3. Fetch the current CR from the API/cache to read `spec`.
4. Compute the desired Deployment/Service.
5. Create or update dependent objects via the Kubernetes API.
6. Read Deployment/Pod or EndpointSlice status to evaluate readiness.
7. Update `WebApp.status` with observed results.
8. Retry/backoff or schedule another reconcile when not yet converged.

~~~mermaid
flowchart TD
    S["WebApp spec changes<br/>or related resource changes"] --> W["WATCH / informer"]
    W --> Q["Workqueue: namespace/name"]
    Q --> R["Reconcile WebApp"]
    R --> G{"CR still exists<br/>and not deleting?"}
    G -- "Yes" --> D["Compute desired<br/>Deployment/Service"]
    D --> A["Create/patch/apply<br/>necessary diffs"]
    A --> H["Read observed state,<br/>Ready replicas, errors"]
    H --> T["Update WebApp.status"]
    T --> Z{"Converged?"}
    Z -- "No" --> B["Requeue / backoff"]
    B --> Q
    Z -- "Yes" --> X["Wait for next change event"]
    G -- "Deleting" --> F["Clean up via finalizer/<br/>ownerReferences"]
    F --> X
~~~

**Key takeaway:** reconciliation is a **continuous** mechanism, not a script that runs once when the CR is created. The controller must also handle someone editing/deleting the Deployment, Pods crashing, failed scheduling, or unmet readiness.

### 6.2. Reconcile Pseudocode

Illustrative logic example (not a directly runnable program):

~~~text
reconcile(namespace, name):
    app = get_WebApp(namespace, name)

    if app_not_found:
        return_success()  # CR was deleted

    if app.deletionTimestamp is not null:
        cleanup_external_resources_if_needed(app)
        remove_finalizer_after_success(app)
        return_success()

    ensure_finalizer_if_external_cleanup_needed(app)

    desired_deployment = render_Deployment(app.spec)
    desired_service = render_Service(app.spec)

    apply_deployment_with_owned_fields(desired_deployment)
    apply_service_with_owned_fields(desired_service)

    actual = read_deployment_status(app.namespace, app.name)

    patch_WebApp_status(
        observedGeneration=app.metadata.generation,
        readyReplicas=actual.readyReplicas,
        conditions=conditions_from_actual(actual)
    )

    if not converged:
        return_requeue_after(backoff)
    return_success()
~~~

Real-world logic must handle `409 Conflict` on updates, eventual consistency of the informer cache, transient API errors, permissions, rate limiting, and connection drops. Never set `Ready=True` just because the Deployment creation call succeeded.

### 6.3. Idempotency Is Essential

An **idempotent** reconcile means it can run repeatedly without producing unintended side effects for the same desired state.

Example bug:

~~~text
On every WebApp reconcile:
    create Deployment with new random name
    create new LoadBalancer Service
~~~

After a few retries, the cluster accumulates redundant Deployments and LoadBalancers. A well-written controller creates objects with deterministic names, diffs changes, updates only when needed, and verifies ownership of objects it manages.

With off-Kubernetes resources such as cloud databases, idempotency matters even more: a database creation request that timed out does not mean the database was not created. The controller must use resource identifiers, external operation tokens, or verifiable reconciliation methods.

### 6.4. Level-Triggered vs. One-Shot Event-Triggered

Watch events primarily **signal that re-evaluation is needed**. A controller should not assume it receives every event in strict order or rely on events as the sole data source.

Resilient practices:

- During reconcile, read current state from the API/cache.
- Base diff decisions strictly on current state and `spec`.
- Recover after restarts via `LIST/WATCH`, resync, or appropriate requeue mechanisms.
- Use a rate-limited queue to avoid tight retry loops overloading the API server.
- When multiple resources are involved, watch child resources as well and map their events back to the owning CR.

A proper controller must be able to restart and **rebuild its control state** from API data and managed external state, without relying on events held solely in RAM.

## 7. Operator: Encoding Operational Knowledge into a Controller

### 7.1. An Operator Is Not a Mandatory Kubernetes Kind

An **Operator** is a *pattern* that automates the operational knowledge of a human system operator. An Operator typically includes:

- One or more **custom controllers**.
- One or more **CRDs** exposing the user-facing API.
- Deployment/ServiceAccount/RBAC and configuration running the controller.
- Logic handling installation, upgrades, configuration, backups, restores, failover, or lifecycle orchestration for a specialized system.
- Status, logging, metrics, Events, and Operator upgrade procedures.

Kubernetes **has no requirement** that a program register `kind: Operator` to be an Operator. The term "Operator" reflects operational responsibility and architecture, not a technical API label that automatically grants extra capabilities.

### 7.2. Example Operator for PostgreSQL

Suppose a user declares a CR:

~~~yaml
apiVersion: database.example.org/v1alpha1
kind: DatabaseCluster
metadata:
  name: orders-db
  namespace: orders
spec:
  instances: 3
  storageSize: 100Gi
  backup:
    enabled: true
~~~

A PostgreSQL-focused Operator may know that:

1. It needs a StatefulSet or database Pods with stable identity and PVCs.
2. When scaling replicas, it must assign leader/replica roles and configure replication properly.
3. When upgrading the database, it must handle version compatibility, rolling update ordering, and rollback constraints.
4. When a Pod/database fails, it must distinguish a routine restart from a failover and avoid split-brain.
5. When backing up, it must coordinate live data, WAL/transaction logs, and storage targets.
6. When deleting the CR, it must not necessarily wipe data; it must enforce retention policies.

The CRD only defines `DatabaseCluster` and its schema. **Decisions about quorum, migration, backup, and failover live in the Operator's logic**, not inside the Kubernetes API server just because the CRD exists.

### 7.3. Ordinary Controller or Operator?

The boundary is not a rigid taxonomy; there are small Operators and very complex controllers. You can compare them by level of domain expertise:

| Criterion | Custom Controller | Operator (Pattern) |
|---|---|---|
| Typical purpose | Automate reconciliation of a specific resource relationship or rule | Automate lifecycle operations of a specialized system |
| Custom API | May use a CRD or only built-in resources | Usually uses CRDs to describe the managed system |
| Behavior | Create/modify resources, sync policies, detect drift | May add upgrades, backups, restores, failover, version compatibility |
| Complexity | Ranges from simple to very complex | Typically carries complex domain logic and operational state |
| Risks | Bad loops, overly broad permissions, duplicate resources | All of the above plus persistent data, upgrades, rollback, split-brain |
| Evaluation criteria | Accurate reconcile, idempotent, no excessive load | Plus safety of domain operations and DR capability |

Simply having a CRD + controller does not automatically yield a quality Operator. An Operator must safely handle the failure modes and lifecycle operations it promises to manage.

### 7.4. A Custom Controller Does Not Necessarily Need a CRD

For instance, an internal controller only watches Namespaces labeled `environment=development` and creates a ResourceQuota per organizational policy. It can operate entirely on built-in resources:

~~~text
Watch Namespace
   ↓
If namespace has label environment=development
   ↓
Ensure appropriate ResourceQuota
~~~

There is no mandatory reason to create a CRD in this case. Only add a new API type when users genuinely need to declare a new domain object or contract.

## 8. End-to-End Example: Who Does What When Creating a WebApp?

Assume the `WebApp` CRD (section 4), a `WebApp/storefront` CR (section 5), and a platform-built controller exist. The controller might create the following Deployment and Service:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: storefront
  namespace: shops
  labels:
    app.kubernetes.io/name: storefront
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: storefront
  template:
    metadata:
      labels:
        app.kubernetes.io/name: storefront
    spec:
      containers:
        - name: app
          image: registry.example.invalid/storefront:1.4.0
          ports:
            - containerPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: storefront
  namespace: shops
spec:
  selector:
    app.kubernetes.io/name: storefront
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

**This is expected controller output, not an automatic result of the CRD.** If the controller is not installed or not running, nothing will create these resources.

### 8.1. Interaction Sequence

~~~mermaid
sequenceDiagram
    participant U as User/GitOps
    participant API as Kubernetes API
    participant ETCD as etcd
    participant C as WebApp controller
    participant D as Deployment/ReplicaSet
    U->>API: Create WebApp storefront
    API->>API: Validate CRD schema, authn/authz/admission
    API->>ETCD: Store custom resource
    API-->>U: Object accepted
    API-->>C: Watch event WebApp
    C->>API: Get WebApp and related objects
    C->>API: Ensure Deployment/Service
    API-->>D: New / updated resource
    D->>API: Pod/replica status gradually updates
    C->>API: Update WebApp /status
    U->>API: Get WebApp
    API-->>U: Latest spec and status
~~~

A successful `Create WebApp` only indicates the API accepted/persisted the object. It **does not** guarantee the Deployment exists, the image can be pulled, three Pods are Ready, or the Service is serving traffic.

### 8.2. If a User Changes Replicas from 3 to 2

When `spec.replicas` changes:

1. The API server stores the new spec and updates `metadata.generation` per resource semantics.
2. Watch/informer enqueues the CR.
3. The controller computes the desired Deployment with `spec.replicas=2`.
4. The controller patches/applies the Deployment.
5. Deployment/ReplicaSet performs scaling and monitors Pods.
6. The controller updates `WebApp.status.observedGeneration` and `readyReplicas` as it observes the new state.

Do not manually edit `status.readyReplicas` to "force" running Pod counts; `status` reflects observations, whereas `spec` expresses intent. If the controller fails, status may **lag behind reality**, which is why you should compare `observedGeneration` against `metadata.generation`.

### 8.3. Who Is Responsible for Maintaining the Pods?

- **Custom `WebApp` controller**: maintains Deployment/Service configuration matching the CR.
- **Deployment controller**: maintains ReplicaSets and rollout progression per `strategy`.
- **ReplicaSet controller**: maintains the desired Pod count.
- **Scheduler and kubelet**: place Pods and manage containers on nodes.
- **Service/EndpointSlice controllers and dataplane**: connect the Service to eligible backends.

A good controller **leverages built-in controllers**, rather than rewriting a scheduler or low-level Pod orchestration when Deployment already provides the needed mechanisms.

## 9. OwnerReference, Finalizer, and Deletion Lifecycle

### 9.1. OwnerReference for Garbage Collection of Child Resources

A controller can set `metadata.ownerReferences` on the Deployment/Service it creates to link them to the `WebApp` CR. The Kubernetes garbage collector uses owner/dependent relationships to handle dependent resources according to deletion policy.

For a Namespaced CR like `WebApp/shops/storefront`, namespaced dependents like Deployment/Service should be in the **same namespace** if using ownerReferences. Cross-namespace ownerReferences are invalid under Kubernetes semantics; do not design cleanup around cross-namespace owner links.

**OwnerReference does not guarantee deletion of data outside Kubernetes.** For example, a cloud database or bucket created by an Operator is not an API object that the garbage collector alone can clean up properly.

### 9.2. Finalizers for Conditional Cleanup

Suppose an Operator provisions a database outside Kubernetes. When a user deletes the CR:

1. The API server sets `deletionTimestamp` on the CR if the CR has a finalizer.
2. The controller sees the CR is deleting and performs cleanup or applies data retention policy.
3. Once safe cleanup succeeds, the controller removes its finalizer.
4. Only when no blocking finalizers remain does the API server finish deleting the CR.

Illustrative metadata example:

~~~yaml
metadata:
  name: orders-db
  namespace: orders
  finalizers:
    - database.example.org/protect-external-resources
~~~

**A finalizer is not a callback automatically executed by the API server.** The controller itself is responsible for observing and removing the finalizer once conditions are satisfied.

If the controller fails or lacks permission to update the CR, the resource can get stuck in `Terminating`. Manually removing a finalizer can leave cloud resources behind, leaking cost or leaving data unprotected. Only intervene per runbook after understanding the cleanup logic.

### 9.3. Distinguishing Resource Deletion from Data Deletion

A well-designed Operator may define policies such as:

- Deleting the CR deletes Deployment/Service while **retaining PVCs**.
- Deleting a database cluster keeps snapshots and requires operational confirmation.
- Deleting external resources completely only after backups exist or owner approval is granted.
- Stopping the controller from recreating resources while the CR is deleting.

Depending on the domain, deleting data may be irreversible. Do not assume `kubectl delete <custom-kind>` behaves like deleting a normal stateless Deployment.

## 10. RBAC and Safety When Installing Controllers/Operators

### 10.1. What Permissions Does a Controller Need?

A controller cannot create a Deployment just because a CRD exists. The controller Pod runs with a ServiceAccount and must have matching RBAC:

- `get/list/watch` on the custom resources it manages.
- Update permissions on `<resource>/status` if it needs to write status.
- `create/get/list/watch/update/patch/delete` on child resources within proper scope.
- Leader election permissions via Lease if the controller uses leader election.
- Permissions to create Events or read Secrets when genuinely necessary; Secret access is especially sensitive.

Illustrative Role **only demonstrating a controller running in namespace `shops`**:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: webapp-controller
  namespace: shops
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: shops
rules:
  - apiGroups: ["platform.example.org"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch", "patch", "update"]
  - apiGroups: ["platform.example.org"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: webapp-controller
  namespace: shops
subjects:
  - kind: ServiceAccount
    name: webapp-controller
    namespace: shops
roleRef:
  kind: Role
  name: webapp-controller
  apiGroup: rbac.authorization.k8s.io
~~~

This example **does not include the Deployment to run the controller code**, nor does it cover all permissions that might be needed for events, finalizers, or leader election. It demonstrates that a controller is a workload requiring its own ServiceAccount/RBAC rather than inheriting privileges from a CRD.

If a controller watches cluster-wide, a Role/RoleBinding in `shops` is insufficient; a ClusterRole/ClusterRoleBinding may be needed. Scope permissions to actual requirements rather than defaulting to `cluster-admin`.

### 10.2. Inspecting Effective Permissions During Diagnostics

~~~bash
kubectl -n shops get serviceaccount webapp-controller
kubectl -n shops get role,rolebinding
kubectl auth can-i get webapps.platform.example.org \
  -n shops \
  --as=system:serviceaccount:shops:webapp-controller
kubectl auth can-i patch webapps/status \
  --api-group=platform.example.org \
  -n shops \
  --as=system:serviceaccount:shops:webapp-controller
~~~

`--as` commands may require impersonation permissions; results will not be useful if the caller is not allowed to impersonate. Do not assume the controller has enough permissions based solely on the admin account running `kubectl`.

**Note:** RBAC API resources and subresources must be spelled accurately; permission to `patch webapps` does not automatically grant permission to `patch webapps/status`.

### 10.3. Risks When Installing an Operator

An Operator may carry very broad permissions because it manages cross-namespace resources, Secrets, PVCs, and even external cloud credentials. Before installing:

1. Verify release source, image digest, version, and security history.
2. Review RBAC, ServiceAccount, pod security, and network egress.
3. Check whether CRDs and conversion/mutating/validating webhooks are installed.
4. Identify which namespaces the Operator watches and whether it manages off-cluster resources.
5. Verify backup/restore of CRDs/CRs and Operator-owned data.
6. Have an upgrade/rollback plan and an Operator removal plan that avoids orphans/data loss.
7. Test in an isolated cluster before enabling in production.

Do not skip permission and data-lifecycle analysis just because an Operator is "widely used by the community".

## 11. API Versions, Schema Evolution, and Compatibility

### 11.1. Served Version and Storage Version

A CRD can declare multiple versions:

~~~yaml
versions:
  - name: v1alpha1
    served: true
    storage: false
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
  - name: v1
    served: true
    storage: true
    schema:
      openAPIV3Schema:
        type: object
        properties:
          spec:
            type: object
~~~

This snippet **only illustrates version fields and is not a complete CRD**. One `storage: true` version is selected for persisting CRs. Multiple versions may be served, but when data structures differ across versions, appropriate conversion, migration, and compatibility strategies are needed. Do not assume the API server translates complex domain schema changes automatically.

For example, moving from `v1alpha1.spec.size` to `v1.spec.replicas` requires semantic conversion; without conversion logic or a verified migration process, data may not be interpreted as the author expects.

### 11.2. Conversion Webhooks Are Critical Operational Components

When using a conversion webhook:

- The API server calls the webhook to convert objects across versions.
- The webhook must be available, have valid certificates, and be routed properly.
- If the conversion webhook fails, reading/writing/listing CRs of other versions can fail.
- Cluster or Operator upgrades must account for the lifetime of versions stored in storage.
- Restoring etcd/CRs into a new cluster may depend on the old webhook to read stored data.

A CRD can use a webhookless conversion strategy when schemas are compatible within supported bounds; however, genuine structural differences require conversion logic or a designed migration, not merely renaming the version in a manifest.

### 11.3. Keep the API Contract Clear

Design a CRD like an internal public API:

- Document the meaning of each field, defaults, and bounds.
- Distinguish user-editable fields in `spec` from controller-written fields in `status`.
- Avoid arbitrarily renaming or changing field semantics once many CRs exist in production.
- Ensure the schema is structurally valid and define unknown field behavior.
- Have a strategy for deprecation, migrating stored versions, and testing upgrades/rollbacks.
- In multi-tenant clusters, control namespaces, quotas, RBAC, and the ability of a tenant to create resource-heavy objects.

A good CRD does not just "apply cleanly"; it is easy to use, safe to upgrade, and unsurprising during reconciliation.

## 12. Status and Controller Observability

### 12.1. Conditions Are More Informative Than a Single Boolean

An Operator may report status like:

~~~yaml
status:
  observedGeneration: 7
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReplicasNotReady
      message: "2/3 replicas are Ready"
      observedGeneration: 7
      lastTransitionTime: "2026-11-29T10:00:00Z"
~~~

This illustrates **a different CRD whose schema declares `conditions`**; the minimal `WebApp` CRD in section 4 only defined `observedGeneration` and `readyReplicas`, so the schema must be extended before using this condition pattern. Do not assume `status.conditions` exists just because it is familiar on built-in resources if the CRD does not declare it.

Information a complex controller's status should include:

- `observedGeneration` indicating which spec version the controller read.
- `Ready` or domain-meaningful conditions showing readiness level.
- `reason` as a stable code for machines and operators to classify failures.
- `message` explaining the issue (containing no Secrets).
- `lastTransitionTime` marking when the status changed.
- Desired/ready/updated replica counts where appropriate.

A CR showing `Ready=True` while `status.observedGeneration` is older than `metadata.generation` may mean the Ready status does not yet apply to the new configuration.

### 12.2. Logs, Metrics, Events, and Health

When operating a custom controller/Operator, observe:

| Signal | Question to Answer |
|---|---|
| Controller Pod Ready/Restarts | Is the process running stably? |
| Leader election/Lease | Which instance is actively reconciling; is there leader contention? |
| Reconcile success/error rate | Which CRs are failing; are retries too aggressive? |
| Workqueue depth/latency | Are CR backlogs and convergence wait times growing? |
| Kubernetes API 403/409/429 | Missing RBAC, update conflicts, or API server throttling? |
| CR `status.conditions` | Is the resource ready; has the controller observed the new generation? |
| Child Deployment/Pod/PVC | Did the controller create the right resources; are children Ready? |
| External dependencies | Are cloud APIs, databases, DNS, secret managers, or storage failing? |

Exact metric names depend on the framework/operator (e.g., controller-runtime, client-go) and export configuration; never assume two different Operators share identical metric names.

### 12.3. Monitor Reconciliation, Not Just CR Existence

A `WebApp` CR can appear in `kubectl get webapps` even when the controller is not running. Therefore, to conclude the system is healthy, verify all of:

1. Is the CR schema-valid?
2. Has the controller observed the current generation?
3. Are child resources created/updated according to spec?
4. Are Pods/Services/EndpointSlices serving?
5. Are error rates, latency, and business behavior meeting targets?

A successful reconcile at the API object level does not guarantee the application is healthy; the image may fail to pull, a Secret may be missing, or Pods may be blocked by the scheduler.

## 13. Troubleshooting Runbook for CRDs, Controllers, and Operators

### 13.1. Symptom: kubectl Reports "no matches for kind"

Example:

~~~text
error: resource mapping not found ... no matches for kind "WebApp" in version "platform.example.org/v1alpha1"
~~~

Common possibilities:

- CRD is not installed.
- CRD has a different group/version/kind than the manifest.
- The requested version has `served: false`.
- Client API discovery cache is stale or CRD is not yet Established.
- API server is not serving the CRD due to a system error.

Read commands:

~~~bash
kubectl get crds
kubectl get crd webapps.platform.example.org -o yaml
kubectl api-resources --api-group=platform.example.org
kubectl get crd webapps.platform.example.org \
  -o jsonpath='{.status.conditions}{"\n"}'
~~~

If a newly created CRD is not yet `Established=True`, inspect conditions and wait for API registration to converge. **Do not try to fix this by editing etcd directly.**

### 13.2. Symptom: CR Created Successfully but No Deployment Exists

Procedure:

1. Verify the CR exists and `spec` is accurate.
2. Verify the controller/Operator is installed and controller Pods are Running/Ready.
3. Check whether the controller watches the CR's namespace.
4. Inspect RBAC and logs for `Forbidden` / `403` errors.
5. Check reconcile errors, queue backlog, leader election, and API 429s.
6. Check whether the controller resolves child resource names properly and whether admission errors occur.
7. Inspect `status.conditions`/`observedGeneration`, and any Deployment/Service if already created.

Illustrative commands assuming a controller named `webapp-controller` in namespace `platform-system`:

~~~bash
kubectl -n shops get webapp storefront -o yaml
kubectl -n platform-system get deployments,pods
kubectl -n platform-system logs deployment/webapp-controller --tail=100
kubectl -n shops get deployments,services -o wide
kubectl -n shops get events --sort-by=.lastTimestamp
~~~

These are example names; substitute according to actual Operator configuration. Do not conclude the CRD is broken just because the controller didn't create Pods: CRD and controller are two independent layers.

### 13.3. Symptom: Status Does Not Change After Spec Changes

Check:

- Is `metadata.generation` greater than `status.observedGeneration`?
- Did the controller receive the event/watch for the right namespace and kind?
- Are there `409` conflicts when updating status or missing `webapps/status` permissions?
- Is the controller waiting on an unmet condition or backing off on retries?
- Is status-update logic skipped when no child resource changes are detected?

If status is stale while Deployment/Pods have changed, the controller may be failing to write status; if child resources are unchanged too, the issue likely lies in reconciliation itself.

### 13.4. Symptom: CR Stuck in Terminating

Check:

~~~bash
kubectl -n shops get webapp storefront -o yaml
kubectl -n shops describe webapp storefront
~~~

Inspect `deletionTimestamp` and `metadata.finalizers`, cleanup logs, external resources, patch/update permissions, and connectivity to dependent systems. Never delete finalizers without verifying the impact on data and off-cluster resources.

### 13.5. Symptom: Operator Running Yet Application Still Failing

Inspect the components managed by the Operator:

- Deployment/StatefulSet and Pod conditions.
- Scheduling, image, liveness/readiness, ConfigMaps/Secrets.
- PVC/PV binding, CSI, and mount capabilities.
- Service selectors, EndpointSlices, and network policies.
- Backups, replication/failover, and domain data state if the Operator manages a database.

An Operator does not make Pod, DNS, or storage errors impossible; it must surface and handle them within its designed scope.

### 13.6. Symptom: Multiple Controllers Contending Over the Same Resource

If multiple controllers modify the same Deployment or `spec.replicas` field, you may see status "flip-flopping", `409 Conflict`, or continuous updates. Possible causes include:

- Unclear owner or field ownership.
- GitOps applying child manifests while a controller also manages them.
- HPA/VPA or autoscalers and the Operator both modifying the same field.
- Controller not diffing before patching.

Establish a **single source of truth per field** and design coordination: who owns the Deployment, who owns replicas, who writes annotations, who updates status. Server-side apply and field management help surface/coordinate ownership, but do not replace designing the contract.

## 14. Common Implementation Pitfalls

| Misconception | Why Is It Wrong? | Proper Practice |
|---|---|---|
| "Installing a CRD runs the application automatically." | CRDs only register an API type | Requires a controller/Operator with appropriate reconcile logic |
| "CRD and custom resource are the same object." | CRD defines the type; CR is an instance | Distinguish cluster-scoped CRD from namespaced/cluster-scoped CRs |
| "Every controller is an Operator." | Many controllers simply sync straightforward resources | Reserve Operator for solutions encapsulating domain operational knowledge |
| "Operators always include built-in backup and failover." | Capabilities depend on each Operator | Read the API contract, documentation, and test in practice |
| "A controller receives an event and handles it once." | Events can be missed, APIs can fail, or drift can occur | Reconcile from current state with retry/backoff |
| "CR status Ready=True means the new spec is applied." | Status may reflect an older generation | Compare `observedGeneration` with `metadata.generation` |
| "A valid CRD schema means Pods will be Ready." | Schemas do not verify images, Secrets, or capacity | Inspect controller/child resources and app health |
| "Granting cluster-admin to controllers is faster." | Overly broad privileges increase blast radius | Design least-privilege RBAC and appropriate watch scopes |
| "Deleting a CRD only deletes the definition; CRs stay." | Deleting a CRD can delete all CRs of that type | Back up/assess data first; never delete CRDs arbitrarily in production |
| "OwnerReference deletes all external resources." | Kubernetes GC only handles Kubernetes objects per semantics | Use finalizers and controlled off-cluster cleanup |
| "Deleting a finalizer to fix Terminating is risk-free." | May skip cleanup, leaving orphans/data loss | Investigate controller and external state first |
| "Upgrading CRD version just means editing v1alpha1 to v1." | Involves storage version, conversion, migration, and compatibility | Design and test upgrades/rollbacks and migrations |
| "Operator is Healthy so database data is valid." | Controller health differs from application data integrity | Check backups, replication, schemas, and transactions |

## 15. Safe Hands-On Practice

### 15.1. Default Lab: Read-Only Inspection of an Existing CRD

This lab **does not require installing an Operator, creating a CRD, or changing the control plane**. Use it when the cluster already has platform-managed CRDs and your account has read access.

List them:

~~~bash
kubectl get crds
kubectl api-resources --api-group=apiextensions.k8s.io
~~~

Pick a CRD you are permitted to view and replace `<CRD_NAME>`:

~~~bash
kubectl get crd <CRD_NAME> -o yaml
kubectl describe crd <CRD_NAME>
~~~

Record:

- `spec.group`, `spec.names.kind`, `spec.names.plural`.
- `spec.scope`: Namespaced or Cluster.
- `spec.versions[]`: which versions are `served` and `storage`.
- `spec.versions[].schema.openAPIV3Schema`: key `spec` fields.
- `spec.versions[].subresources`: whether `status` and `scale` exist.
- `status.conditions` of the **CRD**: whether `Established=True`.

Use `kubectl api-resources` to find the corresponding resource, then read an actual CR if permitted. **Do not assume a CRD has a controller**: ask the CRD's owning team who consumes or reconciles those CRs.

### 15.2. Reasoning Lab Using the WebApp Manifest

No YAML apply needed. Based on the CRD in section 4 and the CR below:

~~~yaml
apiVersion: platform.example.org/v1alpha1
kind: WebApp
metadata:
  name: demo
  namespace: lab-extensions
spec:
  image: nginx:stable-alpine
  replicas: 2
~~~

Answer:

1. Which CRD allows the API server to accept `kind: WebApp`?
2. Is the `demo` resource cluster-scoped or namespace-scoped?
3. Who is responsible for creating the Deployment and Service?
4. If no controller is running yet, can `kubectl get webapp demo` return the resource while `kubectl get deployment demo` returns NotFound?
5. If replicas changes from 2 to 3, which field represents intent and which represents observed outcome?
6. If the image is broken, will the API server necessarily reject the CR?
7. If a CR with a finalizer is deleted, which component performs cleanup?

Short answers: CRD `webapps.platform.example.org`; the CR belongs to `lab-extensions`; the custom controller; yes; `spec` and `status`; no; the controller owning the finalizer.

### 15.3. Creating a CRD Only on an Isolated Practice Cluster (Optional)

If you have a **dedicated lab-only cluster** with full admin rights and no other resources depending on `webapps.platform.example.org`, you can save the CRD from section 4 to `webapp-crd.yaml` and the CR from section 15.2 to `webapp-demo.yaml`, then run:

~~~bash
kubectl create namespace lab-extensions
kubectl apply -f webapp-crd.yaml
kubectl get crd webapps.platform.example.org
kubectl api-resources --api-group=platform.example.org
kubectl apply -f webapp-demo.yaml
kubectl -n lab-extensions get webapps -o yaml
kubectl -n lab-extensions get deployments,services
~~~

If CRD permissions are missing or the cluster rejects the schema, **stop** and inspect the message/conditions; do not attempt to bypass permissions. Expected result when **no custom controller exists**: CR `WebApp/demo` is persisted and readable via the API, yet **no Deployment/Service is automatically created by the CRD**. The cluster may happen to have unrelated resources with the same name; do not rely solely on the name `demo` to determine whether a resource was created by a controller.

**Important:** installing a CRD is a cluster-wide action. Do this only on a private cluster, never on production, shared staging, or provider-managed clusters without permission.

Clean up after the lab only if certain the CRD and all its CRs were created solely for this exercise:

~~~bash
kubectl -n lab-extensions delete webapp demo
kubectl delete namespace lab-extensions
kubectl delete crd webapps.platform.example.org
~~~

Deleting a CRD **can delete every custom resource of that kind across the cluster**. Never run this cleanup command unless you own the entire CRD and all its instances; stop and ask an administrator to check. In disposable single-use test clusters, tearing down the entire lab cluster per platform workflow is safer than running unverified delete scripts.

### 15.4. Completion Criteria

- You can inspect a CRD and state its group/kind/versions/scope/schema.
- You distinguish a CRD definition from a custom resource instance.
- You can explain why a CR can exist without creating workloads.
- You can describe the reconciliation loop and how controllers represent status.
- You understand how Operators add domain operational logic and which risks to check before installation.
- You never alter CRDs/Operators on shared clusters solely for experimentation.

## 16. When to Choose a CRD, Controller, or Operator?

| Requirement | Option to Consider | Why |
|---|---|---|
| Declare a new domain object and store/query it via Kubernetes API | CRD + CR | Provides API type, schema, validation, RBAC, and watch |
| Only need control logic over existing Namespaces, Pods, or Deployments | Custom controller on built-in resources | No need to introduce a new resource type |
| A new CR must automatically produce Deployments/Services | CRD + custom controller | API definitions do not create child resources themselves |
| Automate operations of databases, message brokers, or complex stateful systems | Operator with appropriate domain logic/CRDs | Needed for backups, upgrades, failover, and recovery |
| Only validate/mutate requests at creation or update time | Validating/Mutating admission webhook or suitable CEL policy | Admission differs from continuous reconciliation |
| Only standardize manifests and deploy configurable releases | Helm/Kustomize/GitOps may suffice | No need to write a controller if continuous domain reconciliation isn't required |
| Need API behavior beyond CRD capabilities | Consider API aggregation | Requires a custom extension API server and separate operations |

**"Operatorizing" everything is not always the best choice.** A Helm chart, Deployment, and CI/CD pipeline may suffice for simple stateless applications. CRDs/controllers/Operators introduce ongoing costs for API lifecycle, RBAC, controller reliability, version conversion, and backups.

## 17. Design and Operations Checklist

### A. API Design

- [ ] Clear, non-conflicting group/plural/kind names.
- [ ] Choose `Namespaced` or `Cluster` based on ownership boundaries and multi-tenancy.
- [ ] OpenAPI schema specifies types, required fields, bounds, and behavioral docs.
- [ ] Separate `spec` from `status`, with `observedGeneration` where helpful.
- [ ] Versioning, migration, and conversion strategies designed.
- [ ] Backup policy exists for CRDs/CRs and external dependencies.

### B. Reconcile Design

- [ ] Reconcile is idempotent, level-triggered, and handles retry/backoff.
- [ ] Watches both parent and relevant child resources.
- [ ] Does not create duplicate objects on API timeouts or controller restarts.
- [ ] Clear ownership and field management with GitOps/HPA/other controllers.
- [ ] Finalizers and ownerReferences respect namespace scope and data policies.
- [ ] Status reflects domain errors, readiness, and observed generation.
- [ ] API load limits, queue metrics, logs, and health checks are in place.

### C. Operating an Operator

- [ ] ServiceAccount/RBAC properly scoped, no unnecessary cluster-admin.
- [ ] Clear inventory of which Secrets/PVCs/databases or cloud resources the Operator manages.
- [ ] Upgrade/rollback procedures and compatibility matrix for CRD, Operator, and Kubernetes.
- [ ] DR plan for CRDs/CRs and **application data** managed by the Operator.
- [ ] Failover, finalizer cleanup, and controller-down scenarios tested.
- [ ] Validated in an isolated environment prior to production.

## 18. Self-Check Questions

**Scenario A:** The `WebApp` CRD is `Established=True`. A user successfully creates `WebApp/demo`, yet no Deployment appears.

**Answer:** A CRD only tells the API server how to store/validate the resource. A controller must actually watch `WebApp` and create the Deployment.

**Scenario B:** A controller only watches Namespaces labeled `department=analytics` to ensure a ResourceQuota exists.

**Answer:** You can write a custom controller without a CRD because both inputs and outputs are built-in resources.

**Scenario C:** A system installs a `DatabaseCluster` CRD and a controller that automates PostgreSQL backups, upgrades, and failover.

**Answer:** This is a classic case of the Operator pattern, though its quality must be verified across failure scenarios, data consistency, backup/restore, and RBAC.

**Scenario D:** `metadata.generation=12`, while `status.observedGeneration=10` and `Ready=True`.

**Answer:** The Ready state may reflect an older configuration; do not use it as proof that generation 12 has converged.

**Scenario E:** A CR is deleted and stuck in `Terminating` with an Operator finalizer.

**Answer:** Inspect the cleanup controller, permissions, and external dependencies. Do not blindly strip the finalizer, as that can orphan resources or cause data loss.

**Scenario F:** An Operator is granted `cluster-admin` even though it only needs to manage Deployments in namespace `shops`.

**Answer:** That permission is overly broad. Design specific Role/RoleBinding and watch scopes where the workload/domain permits.

**Scenario G:** A CRD is at `v1alpha1` and needs to move to `v1` with restructured fields.

**Answer:** You must evaluate conversion, storage version, migration of stored CRs, and controller/client compatibility; do not just change `apiVersion` in YAML.

**Scenario H:** Two controllers continuously modify `Deployment.spec.replicas` while HPA is also active.

**Answer:** There is an ownership conflict. Establish a single source of truth for replicas and field/scale coordination; do not speed up reconciliation to "out-race" the other controller.

## 19. Takeaways

1. **A CRD defines an API type; a CR is a concrete instance.** Creating a CRD does not provide application control logic.
2. **A custom controller executes reconciliation**: observes, computes desired state, updates resources, tracks observed state, and retries safely.
3. **An Operator is an operational pattern** using one or more controllers to automate domain expertise; it typically uses CRDs, though it is not a special Kubernetes kind.
4. **Spec and status have distinct responsibilities.** Spec is declared by users; status is updated by the controller per observed state; always check `observedGeneration`.
5. **Idempotency, RBAC, ownerReferences, and finalizers** determine how safely an extension handles retries, deletions, and recovery.
6. **Versioning and conversion must be designed early.** CRDs/CRs are API contracts that may outlive multiple cluster and Operator upgrades.
7. **Do not equate object creation with application availability.** CRDs and CRs can be healthy while Pods, storage, networking, or application data are failing.
8. **Only install or remove CRDs/Operators on appropriate clusters with authorization.** CRD changes affect every instance of that resource type.

Final mental model: **CRD defines "what resource type the system understands" → CR states "what the user wants" → custom controller orchestrates "what must change" → Operator applies "what operational expertise keeps the system safe throughout its lifecycle"**. Separating these four layers cleanly helps you select the right Kubernetes extension mechanism, diagnose accurately, and run workloads according to desired state.
