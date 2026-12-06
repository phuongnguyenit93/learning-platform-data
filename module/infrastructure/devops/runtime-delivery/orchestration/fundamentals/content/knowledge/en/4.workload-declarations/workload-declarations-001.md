# Representing Resource Identity, Desired Properties, and Reported Status

## How Are Kubernetes Resources Represented?

In a Kubernetes cluster, workloads and supporting components are managed through **API objects**. An object can describe a Pod, Deployment, Service, ConfigMap, Secret, PersistentVolumeClaim, or another type of resource. Operators submit objects to the Kubernetes API using YAML/JSON manifests or via a client such as `kubectl`; the API server validates, normalizes, and stores the state of the object so that components across the cluster can observe it.

To understand an object, it is necessary to distinguish three groups of information:

- **Identity and metadata:** what type the object is, what its name is, which namespace it resides in, and what labels or additional information it carries.
- **Desired state (`spec`):** how the operator or management system declares the configuration and behavior the resource should have.
- **Reported state (`status`):** what Kubernetes components reflect about the actual situation they observe, such as whether a Pod is ready or whether a Deployment has enough replicas.

Together, these three groups form the contract between the resource declarer and the orchestration system. Identity helps identify the exact object to manage; `spec` expresses the goal; `status` provides evidence of progress and execution results.

## Identity of an Object

A Kubernetes manifest usually starts with the `apiVersion`, `kind`, and `metadata` fields:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
```

`apiVersion` indicates the API version used to represent the object. For resources belonging to the core API group, the value can be `v1`, such as Pod, Service, or ConfigMap. For Deployment, the API group is `apps` and the stable version commonly used today is `apps/v1`. `kind` specifies the object type, for example `Deployment`, `Pod`, or `Service`.

Combining the API group/version and kind forms the type identifier (Group-Version-Kind, GVK), telling Kubernetes which schema to use when interpreting the manifest content. An API resource endpoint has a plural resource name, such as `deployments`; this resource name is not necessarily identical to the `kind` string.

Within `metadata`, the two most important fields for locating a typical object are `name` and `namespace`:

- `metadata.name` is the name of the object within its corresponding resource scope.
- `metadata.namespace` specifies the namespace containing the object if that resource type is namespaced.

For example, two Deployments can share the same name `web` if they reside in two different namespaces, such as `staging` and `production`. Within the same namespace, the name must be unique for the same resource type. Some resources are cluster-scoped, such as Node, Namespace, PersistentVolume, and ClusterRole; they are not placed in a namespace. If the namespace field is omitted when creating a namespaced resource, the client typically uses the current namespace or default namespace based on the access context.

Kubernetes also assigns server-side identification and management information:

| Metadata Field | Meaning |
|---|---|
| `uid` | Unique identifier of an object's lifecycle within the cluster. Deleting and recreating an object with the same name generates a new UID. |
| `creationTimestamp` | Timestamp when the API server recorded the object's creation. |
| `resourceVersion` | Observed version of the object used in synchronization, watch, and concurrency control mechanisms. This is an opaque value; do not use it as an application version number or compare it numerically to infer recency. |
| `generation` | Generation number of the desired configuration for resource types that support this field; usually increments when `spec` changes. |
| `managedFields` | Field ownership information recorded by the API server, showing which field manager manages which fields. |

Server-managed fields typically appear when reading an object from the cluster. Do not copy all of these values verbatim into source manifests. When concurrent updates occur, the API server uses `resourceVersion` to detect conflicts and help clients avoid overwriting recent changes made by others.

## Labels, Annotations, and Relationships Between Objects

Metadata also allows attaching labels and additional information to support resource management.

### Labels: Grouping and Selecting Resources

A label is a key-value pair that can be used to group and select objects. Controllers, Services, operators, or automation tools can use label selectors to find the exact set of resources.

```yaml
metadata:
  labels:
    app.kubernetes.io/name: web
    app.kubernetes.io/instance: storefront
    app.kubernetes.io/component: frontend
    environment: production
```

The following commands query objects by label:

```bash
kubectl get deployments -n production -l app.kubernetes.io/name=web
kubectl get pods -n production -l environment=production
```

Labels follow Kubernetes syntax and length rules. Use keys with stable, consistent meanings across deployment teams. For a Deployment, `spec.selector` identifies which Pods belong to the Deployment via labels on the Pod template. The labels in the selector must match the labels attached to the Pod; otherwise, the controller will not manage the intended set of Pods.

### Annotations: Storing Additional Information

An annotation is also a key-value pair, but it is used to attach information for tools, processes, or humans rather than selecting resources. For example, an annotation can contain a link to operational documentation, a build ID, deployment timestamp, or configuration used by an integrated controller.

```yaml
metadata:
  annotations:
    example.com/change-ticket: "OPS-4821"
    example.com/build-revision: "a1b2c3d"
```

Labels are suitable when you need to query, filter, or select groups of resources; annotations are suitable when you need to attach descriptive data. Do not put secrets or sensitive data into annotations because metadata can be accessed by many users who have read permissions on the object.

### Owner References and Finalizers

`ownerReferences` describe ownership relationships between Kubernetes objects. For example, a Pod created by a ReplicaSet usually has an owner reference pointing to the ReplicaSet; the ReplicaSet is in turn managed by a Deployment. This relationship helps Kubernetes perform garbage collection when the owner object is deleted under the appropriate policy.

`finalizers` are keys marking that certain cleanup operations must complete before an object is deleted. Upon receiving a deletion request, the API server may set `deletionTimestamp` and retain the object until the controller finishes its work and removes the finalizer. If the controller is inactive or does not complete cleanup, the object can remain in a terminating state. Do not manually remove a finalizer without understanding which dependent resources need to be cleaned up.

## Desired State: The `spec` Field

`spec` is where the configuration that the resource needs to reach is declared. Its exact content depends on each object type. For a Deployment, `spec` describes the number of replicas, selector, and Pod template. For a Service, `spec` describes the access type, ports, and selector. For a PersistentVolumeClaim, `spec` describes the capacity, access mode, and StorageClass to use.

The following example declares a Deployment running three replicas of a web application:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: production
  labels:
    app.kubernetes.io/name: web
  annotations:
    example.com/change-ticket: "OPS-4821"
spec:
  replicas: 3
  selector:
    matchLabels:
      app.kubernetes.io/name: web
  template:
    metadata:
      labels:
        app.kubernetes.io/name: web
    spec:
      containers:
        - name: web
          image: registry.example.com/storefront/web:2.4.1
          ports:
            - name: http
              containerPort: 8080
          resources:
            requests:
              cpu: 200m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

In this example, `spec.replicas: 3` specifies the number of Pods the Deployment must maintain. `spec.template` is the template used to create Pods; the image, ports, resources, and readiness probe are declared inside the Pod spec. The Deployment's selector matches the labels on the Pod template so the controller recognizes the Pods belonging to the workload.

Operators typically store manifests in version control and apply them to the cluster:

```bash
kubectl diff -f web-deployment.yaml
kubectl apply -f web-deployment.yaml
kubectl rollout status deployment/web -n production
```

The `apply` command sends the desired configuration to the API server. Controllers observe changes and take the necessary actions. The manifest is the source describing intent; after being accepted by the API server, the object may have default values added or modifications made by admission controllers, so the content read back from the cluster may differ from the source file.

## Reported State: The `status` Field

`status` reflects the state that Kubernetes observes for the resource. For a Deployment, status can indicate the desired replicas observed, updated replicas, ready replicas, and rollout conditions. For a Pod, status shows the phase, conditions, network addresses, and the state of each container.

A concise example of Deployment status after three Pods are ready:

```yaml
status:
  observedGeneration: 4
  replicas: 3
  updatedReplicas: 3
  readyReplicas: 3
  availableReplicas: 3
  conditions:
    - type: Available
      status: "True"
      reason: MinimumReplicasAvailable
      message: Deployment has minimum availability.
```

This is the status section updated by controllers. Operators typically read status to evaluate results and diagnose issues. Do not include fabricated status values in a manifest to try to force a resource into a ready state; status must reflect what the system actually observes and confirms.

Not all resource types share the same `spec` and `status` structure, and some simple resource types do not have a status field. Check the schema for each kind rather than assuming every object contains all three field groups in the same structure.

### Conditions: Explaining Status

Many resource types use a `conditions` list inside status. Each condition typically has `type`, `status`, `reason`, `message`, and related timestamps. A condition's `status` is usually `True`, `False`, or `Unknown`; this value describes a specific aspect of the resource.

For example, a Deployment may have condition `Available=True` when it reaches minimum availability. During a rollout, the `Progressing` condition provides information about update progress. A `Progressing=False` condition with a reason such as `ProgressDeadlineExceeded` indicates that the rollout did not make progress within the configured deadline. When reading a condition, inspect `reason`, `message`, and the update timestamp together to understand the cause.

### observedGeneration: Which Configuration Has the Controller Observed?

`metadata.generation` represents the current generation of the resource's desired configuration. On resource types that have `status.observedGeneration`, this value indicates up to which generation the controller has observed and processed. If `observedGeneration` is less than `generation`, the controller may not have finished processing the latest change or updated status yet. When both values are equal, the controller has observed the current generation; that alone does not prove the workload is ready. You must still check conditions, replicas, and Pod states.

For example, if an operator changes the image or replica count, the API server stores the new configuration and generation increments. The controller must observe the new generation, adjust the ReplicaSet, and track the Pods. During this interval, `generation` may be greater than `status.observedGeneration`; once the controller processes it, status is updated to reflect progress.

## How `spec` and `status` Work Together in the Reconciliation Loop

The relationship between `spec` and `status` is the foundation of the declarative model. The operator updates the goal in `spec`; the controller observes the object, performs actions, and updates `status`. The process continues until actual state reaches the goal or a blocking condition arises.

```mermaid
flowchart TD
    A[Operator edits manifest] --> B[API server validates and stores object]
    B --> C[Object has new metadata and spec]
    C --> D[Controller observes generation]
    D --> E[Reconcile actual state against spec]
    E --> F[Take action: create or update resources]
    F --> G[Observe Pod / node / dependencies]
    G --> H[Update status and conditions]
    H --> I{Goal reached?}
    I -->|Yes| J[Workload reaches desired state]
    I -->|Not yet| E
```

For example, a Deployment has `spec.replicas: 3` but `status.readyReplicas: 2`. This discrepancy indicates that only two Pods are ready. The ReplicaSet may have created all three Pods, but one Pod is not ready because the image could not be pulled, the readiness probe is failing, the application has not finished starting, or a node encountered an issue. Looking only at the number of existing Pods is not enough to conclude that the Deployment has met its target.

When the image changes, the controller orchestrates a rollout and updates status as new-version Pods are created, become ready, and replace old Pods according to the deployment strategy. If a Pod is accidentally deleted, the controller can create a replacement Pod to bring the count back to the declared level. If the cluster lacks resources or a volume cannot attach, status and events help identify why the state has not converged.

## Server-Managed Fields and Field Ownership

When multiple people or tools update the same object, it is important to understand who manages each field. Server-Side Apply allows clients to send declarative configurations along with a field manager; the API server tracks field ownership in `metadata.managedFields`. If another manager attempts to modify a field owned by a different manager, the API server can report a conflict to prevent unintended changes. Operators can resolve conflicts by coordinating configuration sources or explicitly forcing ownership once the impact is understood.

`resourceVersion` and `managedFields` serve two different purposes: `resourceVersion` helps control synchronization and updates based on object version; `managedFields` records ownership of fields per field manager. Do not manually edit these two fields in regular manifests.

For a specific field, there should be one clear source of management. For example, if a GitOps controller manages `spec.replicas`, running an imperative command to change replicas directly can create temporary drift; the next sync may revert the value to the configuration in Git. If a lasting adjustment is needed, update the managed configuration source and let the pipeline or GitOps apply the change.

## Reading and Inspecting Objects in the Cluster

The following commands help inspect identity, metadata, desired configuration, and reported status:

```bash
# List API resources and namespace scope
kubectl api-resources

# View schema and field descriptions of Deployment
kubectl explain deployment
kubectl explain deployment.spec.template.spec.containers

# View object along with metadata, spec, and status
kubectl get deployment web -n production -o yaml

# View overall status and related events
kubectl describe deployment web -n production

# Filter objects using label selector
kubectl get pods -n production -l app.kubernetes.io/name=web
```

When diagnosing, you can ask the following questions in sequence:

1. Does the object have the right `apiVersion`, `kind`, `name`, and `namespace`?
2. Does the label selector match the labels on the Pod template or target resources?
3. Does `spec` in the cluster match the latest desired configuration?
4. Do `generation` and `status.observedGeneration` show that the controller has observed the new change?
5. What do conditions, replicas, Pod events, and container states explain about progress?
6. Are any finalizers, owner references, field managers, or admission mutations affecting the lifecycle or configuration?

## Common Misconceptions

- **Name is not UID:** name locates an object within a namespace; UID distinguishes the specific lifecycle of an object, even when a new object is recreated with the same name.
- **Label is not annotation:** labels serve grouping and selectors; annotations store supplementary information and cannot be used as label selectors.
- **`spec` is not actual state:** `spec` expresses the goal; `status` reflects observed results. The two can differ during convergence or when an error occurs.
- **A `Running` Pod is not necessarily ready:** the `Running` phase indicates the Pod has been bound to a node and at least one container is running or starting; the readiness condition indicates whether the Pod should receive traffic under the corresponding mechanism.
- **`resourceVersion` is not a deployment version:** do not use this value to order application versions or as a release sequence number.
- **`observedGeneration` equaling `generation` is not enough to conclude success:** the controller has observed the new configuration, but the workload may still lack ready replicas or have an error condition.
- **Not every resource has the same schema:** check the documentation/API schema of the specific kind, especially for Custom Resources defined by CRDs.

## Applying This in Workload Orchestration

When designing a manifest for a workload, clearly define its identity and namespace scope, use consistent labels to link resources, place desired configuration in `spec`, and identify which signals in `status` to monitor to know when the workload is ready. For a Deployment, this typically includes replica counts, Pod template, readiness, rollout conditions, and events on error. For a Service, check selectors and endpoints; for a PVC, check bind status and mountability.

In an environment where multiple teams operate the cluster, version-controlling manifests and aligning field ownership helps reduce conflicts. Operators can review changes before applying, trace who modified configurations, and compare reported status to detect drift. This is the foundation for rollouts, self-healing, discovery, and storage to work together as a reliable orchestration workflow.
