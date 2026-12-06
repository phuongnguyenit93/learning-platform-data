# Controllers and the Reconciliation Loop for Desired State

> **Chapter:** Extending Kubernetes
>
> **Scope:** Understand the mechanism by which controllers observe resources through the Kubernetes API, compare actual state with **desired state**, and enact changes until the system converges. This lesson ties together Pods, Deployments, Services, scheduling, RBAC, autoscaling, storage, networking, and how to write safe custom controllers/operators for cluster workloads.

## 1. From "Running a Command" to "Maintaining a State"

In manual operations, an administrator might execute a sequence of commands: create three containers, verify they are running, restart a failed container, and reroute traffic when a node is lost. That approach depends on someone watching and acting at the right time.

In Kubernetes, we **declare desired state**. For example: "The checkout-api service must have three replicas, use image v1.4, and each Pod must pass readiness before receiving traffic." Relevant controllers continuously observe the cluster and perform the steps needed to bring actual state closer to the desired state.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: checkout-api
          image: registry.example.org/shop/checkout-api:v1.4
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
~~~

In this illustrative manifest, **replicas: 3** is the declared intent. If only two Pods exist, controllers create a third Pod. If one Pod is deleted, another can be created to replace it. If the image changes, the Deployment controller orchestrates the rollout through a ReplicaSet.

However, a controller **cannot guarantee every desire is achievable**: insufficient node CPU, an unreachable image registry, an unmountable PVC, a broken admission webhook, or a container repeatedly OOMKilled can still leave Pods Pending/NotReady. The controller keeps reconciling and reflects the situation via **status, conditions, events, and metrics**.

### Expected Outcomes

After this lesson, learners will be able to:

1. Explain **controller**, **reconciliation loop**, **desired state**, **observed state**, and **eventual consistency**.
2. Describe the relationship between the Deployment controller, ReplicaSet controller, scheduler, kubelet, and Service/EndpointSlice.
3. Understand **LIST/WATCH → cache → workqueue → Reconcile**, why reconcile can run multiple times, and why it must be designed to be **idempotent**.
4. Distinguish **spec, status, metadata.generation, status.observedGeneration, resourceVersion, and conditions**.
5. Design custom resources and controllers at a foundational level; handle ownership, update conflicts, retries, finalizers, RBAC, and external dependencies.
6. Diagnose non-converging controllers and practice observing reconciliation loops on a lab cluster.

## 2. What Is a Controller, and How Does It Differ from the Scheduler and Kubelet?

A **controller** is a continuous control process that monitors resources, compares observed state against target state, and performs appropriate actions. A controller does not have to run in its own Pod; many built-in controllers live inside **kube-controller-manager** or are operated by a specialized component.

| Component | Source of Intent | Primary Action |
| --- | --- | --- |
| **Deployment controller** | Deployment spec: replicas, template, rollout strategy | Orchestrates old/new ReplicaSets toward the desired template and replica count |
| **ReplicaSet controller** | ReplicaSet spec.replicas and Pod selector/template | Creates/deletes Pods to maintain the appropriate replica count |
| **Scheduler** | Unscheduled Pods and scheduling constraints | Selects an eligible node; updates the node assignment for the Pod |
| **Kubelet** | Pods assigned to the node, configuration from API | Coordinates runtime to create/run containers, runs probes, reports Pod/container status |
| **EndpointSlice controller** | Service selector and related Pods | Maintains EndpointSlices so the Service datapath finds backends |
| **HPA controller** | Target metrics, min/max, and scale target | Adjusts the workload's scale field according to HPA policy |
| **Custom controller/operator** | CustomResource spec and related resources | Creates/manages workloads or services per custom business logic |

There is no single "super controller" handling everything itself. Kubernetes combines many independent controllers connected through **API objects**.

### Three-Replica Deployment Example

~~~mermaid
flowchart TD
    A["Operator applies Deployment: replicas=3"] --> API["Kubernetes API Server / etcd"]
    API --> DC["Deployment controller"]
    DC --> RS["ReplicaSet desired replicas=3"]
    RS --> RC["ReplicaSet controller"]
    RC --> P["Creates unscheduled Pods"]
    P --> SCH["Scheduler assigns Pods to nodes"]
    SCH --> K["Kubelet on each node"]
    K --> RT["Container runtime pulls image and runs container"]
    K --> STATUS["Pod Ready / Container status"]
    STATUS --> API
    API --> DC
    API --> RC
    API --> EP["EndpointSlice controller"]
    EP --> S["Service has eligible backends"]
~~~

If a node running a Pod fails, replacement **depends on the system detecting that the Pod/node is no longer serving**, controller loop cycles, scheduling conditions, and API reachability. There is no guarantee a new Pod appears instantaneously.

This also explains why **a Service can still have DNS/ClusterIP yet have no Ready endpoints**: part of the control loop has not converged, even though the Service object exists.

## 3. Reconciliation Is an Iterative Algorithm, Not a One-Shot Script

A typical reconciliation loop:

1. **Observe:** read existing resources and needed state via the Kubernetes API or cache.
2. **Diff:** identify what does not yet satisfy the source resource's **spec**.
3. **Act:** create, patch, update, or delete only the resources under the controller's ownership.
4. **Report:** update **status/conditions** if the observed state changed.
5. **Wait and retry (Requeue):** process the next event or recheck when an asynchronous task completes.

~~~mermaid
flowchart TD
    Q["Workqueue holding namespace/name key"] --> G["Get source object"]
    G --> N{"Does object still exist?"}
    N -->|No| X["Finish successfully; clean up via ownership if applicable"]
    N -->|Yes| DEL{"Has deletionTimestamp?"}
    DEL -->|Yes| FIN["Run idempotent finalizer/cleanup"]
    DEL -->|No| O["Read child and dependency state"]
    O --> CMP{"Desired differs from observed?"}
    CMP -->|Yes| ACT["Create / patch owned resources"]
    CMP -->|No| ST["Update status only if actually changed"]
    ACT --> ST
    ST --> RES{"Converged and Ready?"}
    RES -->|Yes| OK["Finish reconcile turn"]
    RES -->|No| RETRY["Wait for event or requeue appropriately"]
    FIN --> OK
    RETRY --> Q
~~~

**Reconcile does not mean an atomic transaction.** For instance, a controller creates a Deployment successfully but fails when creating a Service. The next pass must recognize the Deployment already exists, proceed to create the Service, and advance toward convergence; it must not create duplicate Deployments.

### Why Not Loop Infinitely with a While Loop?

Modern controllers typically use an **event-driven workqueue**:

- When an object is added, modified, or deleted, the change notification is turned into an **object key**, such as **shop/checkout-api**.
- The controller processes a key, reads current state, and computes what to do; it does not rely on the event containing the entire latest state.
- On transient errors, the workqueue can retry with **rate limiting/backoff**.
- If an external operation has not finished, the controller can request a **recheck after an interval**, or wait for an event on a related object.
- An object can be reconciled **multiple times** even when spec has not changed. The controller must be safe under repeated execution.

Do not treat each event as an individual command that must be executed separately. Multiple changes can be coalesced; an event can arrive after the data has already changed again. **The source of truth for deciding actions is current API state combined with dependency state**, not the payload of a stale change notification.

## 4. LIST, WATCH, Informer, Cache, and Workqueue

The Kubernetes API supports **LIST** to retrieve a set of objects and **WATCH** to receive relevant changes. Many controllers use a **shared informer** or cache from controller-runtime/client-go libraries, rather than continuously GETting all objects on a short interval.

### Typical Observation Flow

~~~mermaid
flowchart LR
    API["Kubernetes API"] --> LIST["Initial LIST"]
    API --> WATCH["WATCH changes"]
    LIST --> CACHE["Informer / local cache"]
    WATCH --> CACHE
    CACHE --> HANDLER["Event handler / filter / mapping"]
    HANDLER --> QUEUE["Rate-limited workqueue"]
    QUEUE --> REC["Reconcile(namespace, name)"]
    REC --> API
~~~

**Operational implications:**

- **Caches reduce API server load** and let many events be processed efficiently.
- The cache can **lag slightly behind the API server**, so a cached GET right after a create/update may not immediately reflect the write.
- If a WATCH drops, an old resourceVersion expires, or connectivity fails, the watcher must **reinitialize LIST/WATCH and resync the cache**. Do not assume the controller receives every event continuously in all situations.
- When custom resource and child object counts are very large, overly broad watch/cache scopes can increase **RAM, CPU, API QPS, and event volume**.
- **Predicates/event filters** can cut unnecessary reconciles, but misconfigured filters can drop changes affecting readiness or deletion. Do not watch only the parent's spec if the controller also depends on child Deployment/Service status.

### Which Changes Wake Up Reconcile?

Consider a WebApp controller managing a Deployment and Service:

- **WebApp.spec.image changes:** need to update the Deployment template.
- **Child Deployment's status.availableReplicas changes:** need to update WebApp.status.
- **Child Deployment is deleted:** need to recreate it if WebApp still exists.
- **Child Service's selector is modified away from desired:** need to restore the selector managed by the controller.
- **WebApp deletion is requested:** need to run cleanup or let the garbage collector handle it if ownership is appropriate.
- **Connectivity to an external system changes:** may need bounded polling or another event mechanism since the Kubernetes API does not automatically know every external change.

**An event may result in no reconcile changes.** That is normal behavior; the controller should finish quickly with success when desired and observed match.

## 5. Understanding spec, status, generation, resourceVersion, and conditions

This is the foundation for diagnosing why a controller is not converging.

| Field | Meaning | Usage |
| --- | --- | --- |
| **spec** | User's desired state or input configuration | Controller reads it to decide which resources to create/update |
| **status** | State observed/reported by the controller | UI, alerts, and on-call engineers view progress here |
| **metadata.generation** | Generation number of **spec** changes per resource semantics | Detect that new configuration needs processing |
| **status.observedGeneration** | Generation the controller **has processed or observed** per controller definition | Compare with generation to tell if status reflects the new spec |
| **metadata.resourceVersion** | Object version used by the API server for sync/concurrency | Supports optimistic locking, LIST/WATCH; do not treat as a clock or computable revision number |
| **status.conditions** | Assertions with type/status/reason/message by convention | Explain Ready, Progressing, Degraded, or error causes |

**generation differs from resourceVersion.** Updating status can change resourceVersion without incrementing spec's generation. Do not compare the numeric values of these two fields as a formula for determining readiness.

### Example Custom Resource with New Spec but Lagging Status

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shop
  generation: 7
spec:
  image: registry.example.org/storefront:v7
  replicas: 3
  port: 8080
status:
  observedGeneration: 6
  readyReplicas: 2
  conditions:
    - type: Ready
      status: "False"
      reason: ReconciliationPending
      message: "Updating for new configuration generation"
      observedGeneration: 6
~~~

**The example only illustrates data structure**; actual status fields, condition types, and schemas must be defined by the CRD/controller. With **generation=7** and **observedGeneration=6**, an older Ready condition should not be interpreted as the final conclusion for the new spec.

Even when **observedGeneration=7**, the system is **not necessarily Ready**: the controller may have picked up the new spec and be waiting for Pods to pull images, the scheduler to find nodes, or dependencies to become ready. Therefore check all of:

1. Is the current generation reflected in the controller's observedGeneration?
2. What do **Ready/Available/Progressing/Degraded conditions** mean and which generation do they apply to?
3. Are child resources achieving readiness/replica counts?
4. Are there events, errors, or quotas blocking progress?

### What Should Conditions Reflect?

A high-quality condition has:

- **type**: assertions such as Ready or Progressing per the custom resource contract.
- **status**: True, False, or Unknown.
- **reason**: short, stable, filterable cause code.
- **message**: specific description without secrets or sensitive information.
- **observedGeneration**: the generation the assertion reflects, if supported by schema/semantics.
- **lastTransitionTime**: timestamp when the condition status changed, not updated on every reconcile turn.

Avoid writing status every few seconds just to update a timestamp when nothing actually changed. Doing so can trigger a **status update → new event → reconcile → status update loop** generating high API load and log volume.

## 6. When Should You Build a Custom Controller or Operator?

Not every task needs an operator. Kubernetes already provides Deployment, Job/CronJob, StatefulSet, HPA, Service, and many other controllers. Start with built-in controllers or GitOps pipelines if they meet your goals.

A **Custom Resource Definition (CRD)** lets you declare a new resource type in the Kubernetes API. A **custom controller** reads that resource and executes corresponding logic. An **operator** typically combines CRDs and controllers with operational domain knowledge for complex systems, such as databases or messaging systems, including lifecycle/upgrade/backup/failover.

| Need | Usually Appropriate Tool |
| --- | --- |
| Run three web app replicas with rolling updates | Deployment and built-in controllers |
| Run nightly batch jobs | CronJob |
| Maintain per-replica identity/storage | StatefulSet combined with application data mechanisms |
| Apply versioned manifests per environment | Helm/GitOps/CI-CD |
| Manage lifecycle of a new domain object via Kubernetes API | CRD + custom controller |
| Automate DB provisioning, schema changes, failover, and backups with domain expertise | An Operator designed and tested for that DB |

**Ask before adding a CRD:** "Do users need a new desired-state API, or just a package of existing manifests?" A Helm chart describing Deployment/Service may suffice. A custom controller introduces operational costs: RBAC, version lifecycles, webhooks, reconciliation, observability, and recovery.

### Sample Case: WebApp

The platform team wants developers to declare:

> "WebApp storefront has three replicas, uses image v7, and serves on port 8080."

The platform team's controller creates and maintains the corresponding **Deployment + Service**, while publishing **readyReplicas** and WebApp conditions. Developers only edit **WebApp.spec** per the agreed API contract.

~~~yaml
apiVersion: platform.example.com/v1alpha1
kind: WebApp
metadata:
  name: storefront
  namespace: shop
spec:
  image: registry.example.org/storefront:v7
  replicas: 3
  port: 8080
~~~

**WebApp is not a built-in Kubernetes resource.** It can only be created once the corresponding CRD is registered and its responsible controller is deployed. **Installing only the CRD without a controller** typically results in the API persisting the object while no Deployment/Service is automatically created.

## 7. CRD: Defining an API with a Clear Schema

Minimal CRD example for a **Namespaced** WebApp:

~~~yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: webapps.platform.example.com
spec:
  group: platform.example.com
  scope: Namespaced
  names:
    kind: WebApp
    plural: webapps
    singular: webapp
    shortNames:
      - wapp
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
                - image
                - replicas
                - port
              properties:
                image:
                  type: string
                  minLength: 1
                replicas:
                  type: integer
                  format: int32
                  minimum: 1
                  maximum: 20
                port:
                  type: integer
                  format: int32
                  minimum: 1
                  maximum: 65535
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

This CRD is a **simplified educational sample** and does not include a conditions schema, cross-field validation, defaulting, conversion webhooks, version migration, printer columns, RBAC, or production requirements. Do not install CRDs on shared clusters just to test. A CRD is a **cluster-scoped** resource even when WebApp instances are **Namespaced**.

### Status Subresource

With **subresources.status** enabled:

- Users edit **spec** through the standard API, while the controller updates **status** through the status subresource.
- Regular updates to the main resource are not the path to write status as they are for spec fields.
- RBAC for **webapps/status** is granted separately so the controller can update status without needing full permissions over every other part.

The example schema declares only two status fields; if you want to add **conditions**, you must extend the OpenAPI schema accordingly. **Kubernetes will not automatically generate conditions logic** just because the CRD has status.

### An API Contract Is a Long-Term Responsibility

Once multiple teams use WebApp:

1. Do not silently change spec semantics.
2. Clearly define defaults, replica bounds, timeouts, and versioning.
3. Design upgrades from **v1alpha1** to stable versions, conversion when needed, and storage version strategies.
4. Track field/API version removals so stored resources are not broken.
5. Document behavior when off-cluster dependencies fail or cannot be rolled back.
6. Maintain ownership and an operations plan for the controller as a platform component with its own SLA/SLO.

The CRD is the API contract, and **the controller is the enforcement of that contract**.

## 8. Designing an Idempotent Reconcile

**Idempotent** means executing reconciliation logic multiple times with the same desired/observed state produces no unintended side effects. This is a core requirement because events can repeat, caches can lag, and controllers can restart mid-flight.

For example, the WebApp controller needs to:

- Read the WebApp.
- Create or update a Deployment with a deterministic name.
- Create or update a Service with a deterministic name.
- Attach ownership references on child resources within the proper scope.
- Read child status and update WebApp.status if changed.
- Retry on transient errors or while child resources are not yet Ready.

### Reconciliation Loop Pseudocode

~~~go
// PSEUDOCODE: illustrates the algorithm, not directly buildable Go code.
func Reconcile(key NamespaceName) (Result, error) {
    app, err := getWebApp(key)
    if isNotFound(err) {
        return Done(), nil
    }
    if err != nil {
        return RetryWithBackoff(), err
    }

    if app.DeletionTimestamp != nil {
        if hasFinalizer(app, "platform.example.com/cleanup") {
            if err := cleanupExternalDependenciesIdempotently(app); err != nil {
                return RetryWithBackoff(), err
            }
            if err := removeFinalizerWithConflictRetry(app); err != nil {
                return RetryWithBackoff(), err
            }
        }
        return Done(), nil
    }

    if needsExternalCleanup(app) {
        if err := ensureFinalizerWithConflictRetry(app); err != nil {
            return RetryWithBackoff(), err
        }
    }

    desiredDeployment := buildDeployment(app.Spec)
    desiredService := buildService(app.Spec)

    // Each ensure modifies only fields actually owned by the controller.
    if err := ensureOwnedDeployment(app, desiredDeployment); err != nil {
        return RetryWithBackoff(), err
    }
    if err := ensureOwnedService(app, desiredService); err != nil {
        return RetryWithBackoff(), err
    }

    // Re-read child status; do not assume create success = Ready.
    state := observeDeploymentAndService(app)
    if err := patchWebAppStatusIfChanged(
        app, app.Generation, state
    ); err != nil {
        return RetryWithBackoff(), err
    }

    if !state.Ready {
        return RequeueAfterReasonableDelay(), nil
    }
    return Done(), nil
}
~~~

This is a **stepwise convergence** design, not a single transaction. Once the Deployment is created, subsequent reconciles must detect that it already exists. **ensureOwnedDeployment/Service** must verify that child resources have the right ownership rather than adopting an unrelated resource solely due to a matching name.

In applications using **controller-runtime**, methods like **CreateOrUpdate**, **Patch**, **SetControllerReference**, cached clients, and **Status().Patch** assist with part of the work, but field semantics and error handling must still be designed carefully.

### Avoiding Three Common Bugs

**Bug 1 — Create Every Time**

~~~text
Wrong:
  on every Reconcile:
    create Deployment with random name
    create Service with random name
~~~

Every event creates extra resources and never converges. Use deterministic names/keys, check existence, and update only when needed.

**Bug 2 — Unconditional Status Writes**

~~~text
Wrong:
  Reconcile:
    status.lastChecked = now()
    API.update(status)
~~~

Status changes → emits new event → reconciles again → status changes again. Use **patch only when status actually changes**; use timestamps/heartbeats only when clearly needed and at a controlled cadence.

**Bug 3 — Treating API Success as System Ready**

~~~text
Wrong:
  create Deployment succeeds
  immediately set WebApp.status.Ready = True
~~~

The API has stored the Deployment, but Pods may not be scheduled, images may not be pulled, and readiness may not be passing. The controller must observe **availableReplicas, observedGeneration, and conditions of child resources** to report trustworthy state.

## 9. Concurrency, Conflicts, and Eventual Consistency

Kubernetes has multiple actors operating on an API object simultaneously: controllers, HPA, GitOps, administrators, and admission webhooks. Therefore, you can encounter **Conflict (HTTP 409)** when attempting an update based on a stale version.

### Optimistic Concurrency

**metadata.resourceVersion** lets the API server detect updates based on stale state. If a controller reads an old resourceVersion, another actor modifies the object, and then the controller updates, the API can return **Conflict**.

Standard approach:

1. Re-read the latest object via the appropriate read path.
2. Recompute the diff from the **new state**.
3. Patch/update **only the fields under your ownership**.
4. Retry a bounded number of times with backoff if conflicts persist.

**Do not "fix" conflicts by overwriting the entire object** or unconditionally forcing ownership. That can wipe out changes made by administrators, HPA, or other controllers.

### A Conflict Example with HPA

If the WebApp controller continuously forces **Deployment.spec.replicas = 3** while HPA scales that Deployment from 3 to 6, the two controllers will fight over the replica count. The result is oscillation or failing to meet autoscaling goals.

Decide on a clear contract:

- If WebApp manages fixed replicas: do not attach an HPA modifying the same field.
- If WebApp has autoscaling configuration: create/manage the HPA and **stop forcing Deployment replicas** once HPA takes over scaling per design.
- If using **Server-Side Apply**, define field ownership and conflict handling; field managers provide transparency, but they do not automatically resolve conflicting business intent.

Similarly, one controller should not continuously rewrite a **Service selector** co-owned by another controller without a coordination contract.

### Eventual Consistency and Reading from Cache

Immediately after a successful **Create**, a GET through an informer cache may temporarily return **NotFound** because the cache has not synced yet. Reconcile must treat this as a retryable intermediate state, avoiding creating a second resource under a different name or failing permanently.

Also, do not rely on the ordering of **Deployment.status**, **Pod.status**, and **EndpointSlice** events as if they were an atomic snapshot; they are updated by different components.

### Workqueue and Retries

| Situation | Reasonable Strategy |
| --- | --- |
| Transient API timeout or 409 Conflict | Return error so controller retries with backoff; re-read and recompute |
| Off-cluster dependency provisioning | Wait for appropriate event or **RequeueAfter** at a reasonable cadence |
| Invalid spec that cannot be satisfied | Write **InvalidSpec/Degraded** condition; do not hot-retry continuously |
| Insufficient node capacity | Write condition with reason; wait for Pod/node changes or check periodically |
| Child resources match desired and are Ready | Finish, wait for next event |
| Source object deleted | Finish normally if no further cleanup remains |

Tight error loops without backoff can spike QPS, flood logs, and pressure the control plane. Distinguish **transient errors** from **states requiring user remediation**.

## 10. OwnerReferences, Garbage Collection, and Finalizers

### OwnerReferences: Managing Child Object Lifecycles

When a custom controller creates a Deployment and Service for WebApp, it should typically attach an **ownerReference** so Kubernetes knows they belong to the WebApp and the garbage collector can handle them when the owner is deleted.

Safety guidelines:

- The owner object must exist and the controller must record the owner's **actual UID**, never guessing UIDs from names.
- For namespaced resources, same-scope owners must follow Kubernetes scope/namespace rules; **never create cross-namespace ownerReferences** to a namespaced owner.
- Only **take ownership** of child resources validly owned by the controller or via an explicitly designed adoption flow.
- When deleting an owner, garbage collection behavior also depends on **deletion propagation**, finalizers, and owner/dependent states.
- OwnerReference does not automatically delete resources **outside the Kubernetes API**, such as DNS records or cloud databases.

### Finalizers: Cleanup Before Complete Deletion

If WebApp creates a resource outside the cluster, such as a DNS record or dedicated service account, the Kubernetes garbage collector is unaware of it. The controller can add a **finalizer** to guarantee an opportunity to clean up before WebApp actually disappears.

~~~mermaid
flowchart TD
    A["Existing WebApp has finalizer"] --> B["User requests Delete"]
    B --> C["API sets deletionTimestamp"]
    C --> D["Reconcile sees object is deleting"]
    D --> E["Idempotent cleanup of off-cluster resources"]
    E --> F{"Cleanup complete?"}
    F -->|No| R["Status/Events + retry with backoff"]
    R --> D
    F -->|Yes| G["Remove finalizer via valid update"]
    G --> H["API completes object deletion"]
~~~

A finalizer **is not a mechanism to block deletion permanently**. If the controller dies, credentials expire, an external API goes down, or cleanup logic has a bug, objects can get stuck in **Terminating**. You need dashboards, events, runbooks, and a **risk-assessed** manual intervention procedure.

**Do not arbitrarily delete finalizers** just to "clear Terminating": if external resources have not been cleaned up, removing the finalizer can leak resources, costs, data, or access permissions.

### Cleanup Must Be Idempotent

If DNS record deletion succeeded but the controller crashed before removing the finalizer, the next reconcile must accept **the DNS record no longer exists** as completed cleanup, rather than failing forever on NotFound.

If an off-cluster resource has a randomly generated name, the controller must store its identifier or safe ownership tags to trace the exact resource; never delete every resource matching a prefix without verifying ownership.

## 11. RBAC and Permission Scopes for Controllers

A controller is an actor that can create, modify, and delete resources. Running an operator typically requires broader permissions than application workloads; design for least privilege and control blast radius.

A namespace-scoped WebApp controller minimally needs permissions to:

- **get/list/watch** the WebApps it manages;
- **update/patch** WebApp.status and finalizers when needed;
- **get/list/watch/create/update/patch/delete** child Deployments and Services within proper scope;
- observe resources related to Ready conditions;
- if using leader election via **Lease**, appropriate permissions on Leases.

Minimal illustrative Role in one namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: webapp-controller
  namespace: shop
rules:
  - apiGroups: ["platform.example.com"]
    resources: ["webapps"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["platform.example.com"]
    resources: ["webapps/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: ["platform.example.com"]
    resources: ["webapps/finalizers"]
    verbs: ["update"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch", "create", "patch", "update", "delete"]
~~~

**This example is for reading comprehension**; it does not yet create a ServiceAccount, RoleBinding, Lease permissions, or address Events API needs. Exact permissions depend on the library/controller and access patterns. A **Role** limits permissions to its namespace; a controller managing multiple namespaces may need multiple RoleBindings or another reviewed permission model.

Do not grant **cluster-admin** just because a controller needs to modify a few resources. If Secrets, cloud IAM, cluster-scoped CRDs, or node-level operations are needed, review permissions, credential storage, and auditing separately. A controller should not read/write all Secrets if its logic only needs to reference Secrets managed by another team.

### Reducing Risk When Running Multiple Controller Replicas

You can run multiple controller manager replicas for higher availability. Without **leader election** or proper concurrent reconcile design, multiple instances may act on the same resource simultaneously. Leader election often uses Leases, but it does not replace **idempotence and conflict handling**; leadership can change abruptly mid-operation.

If a controller invokes external APIs with side effects like creating accounts or billing charges, design **idempotency keys**, ownership markers, and retry handling when connections drop before receiving a response. A connection timeout does not prove the external action was not executed.

## 12. Monitoring the Reconciliation Loop and Detecting Non-Convergence

A controller whose Pod is Running does not mean all custom resources have reached their targets. For observability, monitor at least:

| Layer | Signals to Monitor | Operational Question |
| --- | --- | --- |
| **Controller process** | Ready replicas, restarts, memory, CPU, leader election | Is the controller running and holding authority to act? |
| **Workqueue** | Queue depth, enqueue rate, wait latency, retry count | Is there a backlog or hot loop? |
| **Reconcile** | Count, duration, errors by controller/result | Is reconciliation keeping up and where is it failing? |
| **API server** | 429/throttling, timeouts, 409 conflicts, admission errors | Is the controller overloading or being blocked by the API? |
| **Custom resource** | generation/observedGeneration, Ready/Degraded, age | Has the new spec been observed and converged? |
| **Child resources** | Deployment Available/Progressing, Service/EndpointSlice, PVC, Pod events | Are created resources actually serving? |
| **User-facing** | HTTP error rate, p95/p99, synthetic transactions, business SLIs | Does controller convergence meet service goals? |

Some libraries expose metrics such as **controller_runtime_reconcile_total**, **controller_runtime_reconcile_errors_total**, or variants depending on version/configuration. Do not copy PromQL queries without confirming actual metric names and labels in your system.

### Questions Dashboards Should Answer

- How many WebApps have **metadata.generation greater than status.observedGeneration** for a significant duration?
- How many WebApps are **Ready=False** or **Degraded=True**, and what are the most common reasons?
- Did errors/retries spike after a new controller rollout or due to the API server?
- Are any resources stuck **Terminating too long because of finalizers**?
- Are child resources being continuously created/deleted even when spec has not changed?
- Is Deployment or HPA contending over fields with another controller?
- When a controller goes down, **do running workloads keep serving**, and to what extent can new Pods self-heal?

Do not assume low reconcile duration equals a healthy system: a controller that exits quickly by skipping resources can still fail to reach desired state. Conversely, controlled retries while an external volume is provisioning may be valid behavior.

### Minimum Diagnostic Details in Alerts

A quality alert should include **kind/name/namespace, generation, observedGeneration, condition reason, time out of convergence, controller version, affected child resources, SLI impact, and runbook**. Limit high-cardinality labels in aggregated metrics; specific object identifiers can live in correlated logs or events.

## 13. Diagnosing with kubectl: Desired vs. Observed

### Starting from an Existing Deployment

The commands below are read-only. Substitute actual namespaces/names.

~~~bash
kubectl -n shop get deployment checkout-api -o yaml
kubectl -n shop describe deployment checkout-api
kubectl -n shop get replicaset -l app=checkout-api
kubectl -n shop get pods -l app=checkout-api -o wide
kubectl -n shop get events --sort-by=.lastTimestamp
~~~

To read generation and observedGeneration of a Deployment:

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
~~~

To read desired vs. current replica counts:

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'
~~~

**Note:** Some status fields may have no value before observation or before Pods exist; empty output differs from guaranteed 0. **readyReplicas** and **availableReplicas** also have different semantics: available requires being Ready long enough per **minReadySeconds** if configured.

### Classifying Failures from Status and Events

| Symptom | Possible Explanation | Investigation Step |
| --- | --- | --- |
| Generation increases but observedGeneration stays stale | Controller hasn't processed new spec or has backlog | Controller health, watch/cache, workqueue, API errors |
| observedGeneration is current but available is low | Intent processed, child resources not healthy enough | Pod Pending, image pull, probes, capacity, PVC |
| ReplicaSets/Pods appear and vanish repeatedly | Multiple actors contending or spec/template oscillating | Audit changes, managedFields, controller logs |
| CustomResource status lacks conditions | Controller not updating status or schema/status code missing | CRD status subresource, RBAC, reconcile logs |
| Object stuck Terminating forever | Finalizer or dependent cleanup incomplete | finalizers, external resources, controller health |
| Reconcile logs report 409 | Updating based on stale resourceVersion or field contention | Identify co-editing actor; re-read and retry |
| Controller reports Forbidden | Missing RBAC for resource/subresource | Inspect actual Role/RoleBinding and ServiceAccount |
| Controller Pod Running but WebApp unchanged | Missing watch/reconcile for resource, logic bug, or stale cache | Controller logs, watch namespace, CRD group/version, predicates |

If a managed cluster does not expose built-in controller logs, rely on permitted status/events APIs and the provider's observability tools. Do not assume direct access to kube-controller-manager or etcd.

### Viewing Owner and Finalizers

~~~bash
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.ownerReferences}{"\n"}'
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl -n shop get deployment checkout-api \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
~~~

To inspect exact owner relationships, use JSON/YAML containing **UID**, **kind**, **apiVersion**, and **controller**; display names alone are insufficient to distinguish resources recreated with the same name over time.

## 14. Runbook When a Custom Controller Fails to Converge

### Step 1 — Assess Impact

- Are users seeing **5xx errors, latency, or failed transactions**, or is just one resource not yet at desired status?
- Is the issue isolated to one WebApp, a whole namespace, or all objects of that type?
- Was a new controller deployed, CRD/webhook upgraded, RBAC changed, or is the API server overloaded?
- Is there data loss or infrastructure change risk? If so, follow the incident workflow before attempting retries.

### Step 2 — Compare Desired with Observed

- Record **spec**, **generation**, **observedGeneration**, and conditions.
- Compare child configurations owned by the controller against the desired spec.
- Inspect Pods/Services/EndpointSlices/PVCs/Events to determine whether child resources actually work.
- Classify whether the failure is **unable to create child**, **child exists but not Ready**, or **status not updated**.

### Step 3 — Inspect Controller, Queue, and Permissions

- Are the controller Deployment/Pods Ready, are logs clean, is the workqueue backed up?
- Are there **Forbidden** errors from missing status/finalizer/Deployment permissions?
- Are there **Conflict** errors from GitOps, HPA, or administrators editing the same field?
- Is it watching the wrong namespace, missing owner mappings, filtering events via predicates, or dealing with an unsynced cache?
- Is it retrying too aggressively or creating a new resource every turn, causing API throttling?

### Step 4 — Controlled Recovery

- When spec is invalid, fix the **input spec** instead of letting the controller endlessly try creating unacceptable resources.
- When nodes/capacity are insufficient, adjust resource requests, topology, quotas, or add capacity with the owner, rather than faking a Ready status.
- When RBAC permissions are missing, grant the exact required resource/subresource and namespace via review.
- When a controller version introduces bugs, consider rolling back the controller alongside schema/CRD compatibility; do not assume a simple CRD downgrade works.
- When a finalizer is stuck, verify external cleanup and ownership before intervening.
- When two actors manage the same field, change the ownership design; avoid repeatedly restarting the controller since the contention will recur.

### Step 5 — Verify

- **generation and observedGeneration** match, or updated status clearly explains why they do not yet match;
- **Ready condition** corresponds to child resource health, not just API write success;
- Deployment has sufficient available replicas, Service has valid endpoints, HPA is not fighting;
- controller has no abnormal retry storms, 409s, or 403s;
- user SLIs recover and remain stable through a verification window;
- runbooks, controller metrics, and regression tests are updated if needed.

## 15. Lab: Observing Reconciliation with Built-in Controllers

This lab **does not require installing new CRDs/operators**, making it suitable for learning the reconciliation loop before deploying custom controllers. Perform it in a lab/staging cluster with a dedicated namespace and appropriate permissions; never operate on production workloads.

### Part A — Create a Desired Deployment

~~~bash
kubectl create namespace reconcile-lab
~~~

Save the manifest as **reconcile-web.yml** on the lab machine:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: reconcile-web
  namespace: reconcile-lab
spec:
  replicas: 2
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 0
      maxSurge: 1
  selector:
    matchLabels:
      app: reconcile-web
  template:
    metadata:
      labels:
        app: reconcile-web
    spec:
      containers:
        - name: web
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
          resources:
            requests:
              cpu: "50m"
              memory: "64Mi"
            limits:
              memory: "256Mi"
          readinessProbe:
            httpGet:
              path: /
              port: 80
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: reconcile-web
  namespace: reconcile-lab
spec:
  selector:
    app: reconcile-web
  ports:
    - name: http
      port: 80
      targetPort: 80
~~~

**This image is for lab use only.** In environments with private registries, replace it with a compatible, approved image. Ensure no namespace collisions with other teams.

~~~bash
kubectl apply -f reconcile-web.yml
kubectl -n reconcile-lab rollout status deployment/reconcile-web
kubectl -n reconcile-lab get deployment,replicaset,pods,svc -o wide
kubectl -n reconcile-lab get endpointslice \
  -l kubernetes.io/service-name=reconcile-web
~~~

Record **spec.replicas=2**, Ready Pod count, ReplicaSet, and created endpoints.

### Part B — Observe When a Pod Is Deleted

~~~bash
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
kubectl -n reconcile-lab delete pod RECONCILE_WEB_POD
kubectl -n reconcile-lab get pods -l app=reconcile-web -w
~~~

Replace **RECONCILE_WEB_POD** with an actual Pod name from the prior command. This operation is strictly for the **lab namespace** you own.

**Expected:** The ReplicaSet controller observes the reduced Pod count and creates a replacement Pod to converge back to two replicas. The new Pod has a new UID and possibly a different IP/node; kubelet initializes the container, and readiness turns True once the service is ready.

Note explicitly that **direct Pod deletion is not a full simulation of node failure**. Recreating resources depends on scheduling, images, quotas, and cluster connectivity. Do not infer that successfully deleting a Pod proves resilience to losing an entire zone.

### Part C — Change Spec and Observe Generation

~~~bash
kubectl -n reconcile-lab scale deployment/reconcile-web --replicas=3
kubectl -n reconcile-lab get deployment reconcile-web \
  -o jsonpath='{.metadata.generation}{"\n"}{.status.observedGeneration}{"\n"}'
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
kubectl -n reconcile-lab describe deployment reconcile-web
~~~

Compare **metadata.generation** and **status.observedGeneration** right after scaling and once the Deployment stabilizes. On small clusters, controllers may act fast enough that you miss the gap; that does not invalidate eventual consistency.

With **replicas=3**, expect three Ready Pods and the EndpointSlice reflecting the new backend once Pods pass checks. If the third Pod is Pending, inspect Events and scheduler conditions rather than blaming the controller.

### Part D — Observe Controller Handling a Failing Rollout

To demonstrate **spec accepted while actual state has not converged**, in the lab you can set an **intentionally nonexistent** image so the new Pod hits a pull error. Assess registry pull limits and impact on lab Pods before executing.

~~~bash
kubectl -n reconcile-lab set image deployment/reconcile-web \
  web=registry.invalid.example/reconcile-web:no-such-tag
kubectl -n reconcile-lab get pods -l app=reconcile-web
kubectl -n reconcile-lab describe deployment reconcile-web
kubectl -n reconcile-lab get events --sort-by=.lastTimestamp
~~~

**registry.invalid.example** is an unconfigured example hostname; failure may be DNS, pull timeout, or registry not found. There is no requirement to wait for Pods to settle into a fixed state in a short window. Observe the new Deployment generation, incomplete rollout, and reasons in Events.

Explicitly restore the image and replica count in the lab namespace, then re-apply the manifest to verify:

~~~bash
kubectl -n reconcile-lab set image deployment/reconcile-web \
  web=nginx:stable-alpine
kubectl -n reconcile-lab scale deployment/reconcile-web --replicas=2
kubectl apply -f reconcile-web.yml
kubectl -n reconcile-lab rollout status deployment/reconcile-web
kubectl -n reconcile-lab get pods -l app=reconcile-web -o wide
~~~

**Note:** With client-side **kubectl apply**, re-applying the exact file does not always revert fields changed via **kubectl scale/set image**, because patch computation also relies on last-applied configuration. Hence the lab explicitly restores both image and replica count to **2**, then checks rollout status. In GitOps environments, direct imperative changes belong only in labs; in real systems, GitOps may overwrite out-of-repo changes.

### Part E — Custom Controller Design Exercise (Not Installed on Cluster)

Using the WebApp example, write pseudocode answering:

1. How do you avoid creating a new Service on every reconcile?
2. When the child Deployment is deleted while WebApp still exists, what should the controller do?
3. When the image cannot be pulled, how should WebApp.status reflect Ready, reason, and observedGeneration?
4. When HPA manages Deployment replicas, what must be done so the WebApp controller does not contend?
5. If WebApp manages an external DNS record, what finalizer and idempotency key are needed?
6. What RBAC does the controller need to patch WebApp/status without gaining permission to read all Secrets?
7. If updating the Service succeeds and then the API errors, why must the next reconcile still converge?
8. If the API server returns 409 or 429, what is an appropriate retry strategy?

### Part F — Lab Cleanup

~~~bash
kubectl -n reconcile-lab delete deployment reconcile-web
kubectl -n reconcile-lab delete service reconcile-web
kubectl delete namespace reconcile-lab
~~~

Delete only when **reconcile-lab** was created for this lab and confirmed to hold no resources worth keeping. Delete commands are intentional changes in the test environment.

## 16. Case Study: Two Controllers Causing Replica Oscillation

**Hypothetical scenario:** the platform team writes a custom WebApp controller. WebApp has **spec.replicas=3** and the controller updates the Deployment to three replicas on every reconcile. Meanwhile, the application has an HPA with **minReplicas=3**, **maxReplicas=10**, and 60% target CPU.

When traffic rises, HPA scales the Deployment from 3 to 7; the WebApp controller receives the event, considers actual state different from spec, and immediately forces the Deployment back to 3. HPA scales it up again. Consequences:

- Pod count fluctuates erratically; many Pods are initializing/terminating.
- Workqueue and API update counts spike; logs fill with reconciles.
- p95/p99 latency climbs and CPU overloads while Pod counts remain unstable.
- Deployment metadata.resourceVersion churns continuously; Conflicts occasionally appear.
- The system never truly "converges" because **two actors hold conflicting desires for the same field**.

**Architectural solution:**

1. Align the WebApp API: either **fixed replicas** or **autoscaling config**, never letting two sources unconditionally drive replicas.
2. If autoscaling is enabled, have the WebApp controller manage the HPA per desired config and stop continuously enforcing replicas on the Deployment once HPA owns scaling.
3. Review owner/managedFields, status conditions, and event mappings; ensure the controller does not create a status hot loop.
4. Test under changing load, rollouts, and missing HPA metrics; measure latency, Ready Pods, queue depth, and API errors.
5. Alert when desired/observed fails to converge within a reasonable window or update rates spike abnormally.

The lesson of this case study is **ownership of desired state**: a good controller is not the one that writes the most data, but the one that manages what it owns and respects other controllers.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating reconcile as a one-shot script | Repeated events create duplicate resources | Idempotent design, stable names, and proper ownership ensures |
| Relying on individual WATCH event payloads | Missed coalesced events/stale cache | Read current state each pass and compute diff |
| Writing status even when unchanged | Hot loops, log floods, increased API QPS | Patch status only when actually changed |
| Treating API Create success as Pod Ready | False conditions, untrustworthy alerts | Observe actual child resource state |
| Comparing resourceVersion like a timestamp or generation | Wrong conclusions about progress | Use generation/observedGeneration and conditions per semantics |
| Ignoring 409 Conflict | Continuous update errors under concurrent edits | Re-read latest, patch owned fields, retry with backoff |
| Auto-adopting a Service with the same name | Overwriting another app's resource | Verify owner UID and adoption policy |
| HPA and custom controller both enforcing replicas | Replica oscillation, reduced availability | Separate field ownership and autoscaling contracts |
| Using finalizers without cleanup retries | Objects stuck Terminating for long periods | Idempotent cleanup, alerts, runbooks, and recovery |
| Deleting finalizers without verifying | Leaked cloud resources, permissions, or data | Inspect external state, intervene with approval |
| Granting cluster-admin to every operator | Larger blast radius and security risk | Least-privilege RBAC by resource and namespace |
| Not watching child resources | WebApp status stays stale even when Pods are Ready | Map child events to owner and enqueue accordingly |
| Retrying every error immediately | Hot loop during prolonged registry/API outages | Rate limiting, backoff, clear conditions |
| Ignoring capacity and readiness | Controller creates Pods yet workload cannot serve | Monitor scheduler, kubelet, Service/EndpointSlice, and SLOs |
| Testing controllers only on newly created resources | Misses upgrades, deletes, stale caches, and retries | Test lifecycle and failure scenarios in staging |
| Assuming CRDs execute logic themselves | Resource exists without creating workloads | Deploy controller and monitor its availability |

## 18. Checklist Before Operating a Controller in Production

**API and desired state**

- CustomResource has a clear schema, versioning, validation, defaulting, and behavior contract.
- `spec` and `status` are separated; conditions publish trustworthy **reason/message** and **observedGeneration**.
- No two controllers manage the same field without a designed coordination mechanism.

**Reconcile and lifecycle**

- Every reconcile turn is safe to repeat and only creates/modifies owned resources.
- Handles NotFound, stale caches, retryable errors, 409 Conflict, and API throttling cleanly.
- Watches child resources, status, and deletion events; avoids hot loops via status updates.
- OwnerReferences, finalizers, external cleanup, and ownership match API scope rules.
- Leader election/concurrency strategy exists when running multiple controller replicas.

**Security and availability**

- ServiceAccount/RBAC has only required permissions; secrets/keys and audits are controlled.
- Appropriate requests/limits, readiness/liveness, PodDisruptionBudget, topology, and capacity for the controller manager.
- Controller downtime does not unintentionally mutate existing workloads, and upon recovery the controller catches up to current state.
- Backup/restore or recreation strategy exists for CRDs/CRs/controllers to prevent losing desired state.

**Observability and verification**

- Dashboards track reconciliation errors, duration, queue/backoff, unconverged objects, stuck finalizers, and API errors.
- Runbooks link **CustomResource → child resources → Pods/Services → user SLIs**.
- Create, update, delete, rollback, HPA interaction, API outage, dependency failure, and controller restart tested in staging.
- Verify the system converges to the **desired state** and service quality before closing incidents.

**Core principle:** Kubernetes controllers turn **a declaration of intent** into **a continuous process of observation and adjustment**. A controller's value lies not in how many commands it runs, but in its ability to converge reliably, handle repetitions and failures safely, respect ownership across components, and truthfully report service readiness.
