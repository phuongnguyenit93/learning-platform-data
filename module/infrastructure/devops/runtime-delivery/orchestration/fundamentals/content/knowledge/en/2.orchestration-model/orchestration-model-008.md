# Defining Ownership When Multiple Controllers Act on the Same Resource

In Kubernetes, a single application is often managed by multiple components: the Deployment controller creates and adjusts ReplicaSets, the ReplicaSet controller maintains Pods, the Horizontal Pod Autoscaler (HPA) changes replica counts, and a GitOps tool may continuously sync configuration from a Git repository. These components can read or update related API objects concurrently. Without clear boundaries over which part of state each component owns, they can overwrite each other's changes or cause the workload to oscillate continuously.

To keep applications stable, it helps to understand three concepts often grouped under ownership: object lifecycle ownership, field-level management rights, and state reconciliation responsibility. Kubernetes provides mechanisms supporting each aspect, while system design must still define which component is the source of truth for each piece of configuration.

## Why Can Multiple Controllers Act on One Resource?

Kubernetes is built from multiple specialized controllers. Each controller watches a set of API objects and adjusts state within its scope. One controller can create an object; another watches that object and manages its lifecycle. An external tool such as a GitOps system can also submit update requests to the API server.

For example, a Deployment can be influenced by:

- The Deployment controller managing ReplicaSets corresponding to Pod template revisions.
- The ReplicaSet controller creating or deleting Pods to satisfy the ReplicaSet's requested replica count.
- HPA observing metrics and updating the workload's desired replica count via the scale subresource.
- A GitOps tool syncing manifests from a Git repository into the cluster.
- A mutating admission webhook adding labels, annotations, sidecars, or defaults as objects pass through the API server.

Having multiple components participate is normal. Problems arise when two components try to decide the same value—such as HPA wanting to scale `spec.replicas` to five while a GitOps tool repeatedly applies a manifest containing `spec.replicas: 2`. Each time one writes its value, the other can push it back to its old level. As a result, Pod counts bounce back and forth, wasting resources and destabilizing application capacity.

## Distinguishing Three Layers of Ownership

### Object Lifecycle Ownership

The `metadata.ownerReferences` field represents the relationship between a dependent object and its owner object. This relationship lets Kubernetes determine which resources are linked in lifecycle, particularly for garbage collection.

For example, a Deployment typically creates a ReplicaSet; the ReplicaSet creates Pods. A Pod can reference the ReplicaSet as its owner, and the ReplicaSet references the Deployment. When an owner is deleted under cascading deletion policy, matching dependents can also be deleted by the garbage collector.

```yaml
metadata:
  name: web-7d9c8f
  ownerReferences:
    - apiVersion: apps/v1
      kind: ReplicaSet
      name: web-7d9c8f
      uid: "<replicaset-uid>"
      controller: true
```

`ownerReferences` answers "whose lifecycle does this object belong to?" It is not an exclusive lock preventing other controllers from editing fields on the dependent. A Pod owned by a ReplicaSet can still be mutated by admission webhooks or observed and acted upon by other components per their duties.

Setting `controller: true` marks the owner reference representing the managing controller of that dependent. An object can have at most one owner reference marked as controller owner. Additional owner references, if present, can still express lifecycle dependencies.

### Field-Level Ownership in an API Object

A Kubernetes object contains many fields serving different purposes. Multiple components can safely co-manage one object if they operate on disjoint fields. For example, HPA adjusts replica counts while a deployment tool manages the image and Pod template.

With Server-Side Apply (SSA), the API server tracks field ownership in `metadata.managedFields`. Each field manager represents an actor applying configuration. This metadata lets the API server detect conflicts when one manager attempts to modify a field currently owned by another manager.

For example, a deployment tool manages the container image:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
spec:
  template:
    spec:
      containers:
        - name: web
          image: registry.example.com/web:v2
```

Meanwhile, HPA manages workload scale via the scale subresource. Both actors can collaborate on the same Deployment without fighting over a field, provided manifests and sync policies are designed appropriately.

`managedFields` is metadata tracking field managers and fields managed across API operations. It is not an access-control mechanism. Whether an actor is permitted to call the API is still governed by authentication, authorization such as RBAC, and admission controls.

### State Reconciliation Responsibility

A controller responsible for reconciling part of state must have sufficient information to determine the target, observe actual state, and correct drift. That responsibility may span an entire object or only a subset of fields within it.

The API server does not automatically appoint a single controller as master over every field. If multiple controllers continuously write the same field toward different targets, the system can oscillate even when every controller behaves strictly according to its own logic. Reconciliation boundaries must therefore be designed explicitly in manifests, APIs, and controller configurations.

## Server-Side Apply and Field Manager Conflicts

Server-Side Apply allows an actor to declare the set of fields it intends to manage. When another field manager applies a different value to an already-managed field, the API server can return a conflict error. This signals that ownership of that field needs to be agreed upon.

You can inspect field managers on a Deployment with:

```bash
kubectl get deployment web -o yaml --show-managed-fields
```

When applying manifests with SSA, assign a meaningful field manager name to keep diagnostics readable:

```bash
kubectl apply --server-side \
  --field-manager=platform-gitops \
  -f deployment.yaml
```

If another field manager owns a field and the new value conflicts, the apply operation can be rejected. The operator must determine which actor should manage that field and adjust the manifest or controller configuration accordingly.

The `--force-conflicts` flag lets the applying actor take over ownership of conflicting fields. This transfers field ownership; it is not a default bug fix. Using it without understanding the current owner can cause the next sync to revert changes or strip another controller of management over its data.

Do not confuse `managedFields` with an object-level write lock. Clients using Update or other patch types can still update objects under corresponding API rules. `resourceVersion` and optimistic concurrency checks help catch certain concurrent updates, while SSA adds field-level ownership tracking.

## Example: HPA and GitOps Co-Managing Replica Counts

Suppose a GitOps manifest declares a Deployment with two replicas:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
```

HPA observes load and decides five replicas are needed. It updates the desired count through the Deployment's scale subresource. If GitOps keeps applying `replicas: 2`, the replica count can get pulled back to two; HPA then scales back up to five on its next evaluation. This contention destabilizes state.

When HPA owns scaling decisions, deployment source configuration should leave `spec.replicas` to HPA. A common practice is omitting `replicas` from the GitOps-synced manifest and configuring the GitOps tool to ignore that field during diffing or syncing, depending on tool capabilities. The manifest then focuses on image, Pod template, labels, and deployment settings while HPA manages replica counts.

Example Deployment manifest with `replicas` omitted:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: api
spec:
  selector:
    matchLabels:
      app: api
  template:
    metadata:
      labels:
        app: api
    spec:
      containers:
        - name: api
          image: registry.example.com/api:v4
```

HPA can be declared separately with replica targets and bounds:

```yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: api
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: api
  minReplicas: 2
  maxReplicas: 8
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 70
```

In this design, GitOps still manages both the Deployment and HPA definitions from Git, while the scale field is reserved for HPA to adjust at runtime. Source configuration must express that boundary so routine syncs do not accidentally undo autoscaling decisions.

## Example: Controller and Mutating Admission Webhook

A mutating admission webhook may inject a sidecar into a Pod at creation time. Meanwhile, another controller creates Pods from a workload template. If the webhook and controller modify the same section of configuration without an agreed convention, results across updates can become unpredictable.

Admission webhooks run in the API request path and typically apply mutations at create or update time. A webhook does not automatically become a continuous reconciliation loop merely because it modified an object. To maintain sidecar configuration cleanly over time, establish clearly whether the sidecar is injected by the webhook or declared in the workload template, and ensure subsequent updates neither strip nor duplicate the sidecar.

A practical convention is having the workload template own application containers while the webhook adds only well-defined extensions. Webhook mutations should be idempotent so re-evaluating a request does not append duplicate sidecars or duplicate labels and annotations.

## Designing Ownership Boundaries

When multiple components act on a cluster, apply these principles:

1. **Pick a single source of truth for each critical field.** Define who manages image, replica count, Pod template, labels, and scaling settings.
2. **Partition fields by responsibility.** Allow multiple actors to share an object only when they operate on distinct fields without overwriting each other.
3. **Use APIs suited to each role.** Controllers managing dependent lifecycles can use owner references; controllers reporting state should use the status subresource; actors applying declarative config can use Server-Side Apply.
4. **Avoid rewriting entire objects for partial changes.** Prefer patches or SSA with explicit field managers to reduce the risk of wiping changes owned by other actors.
5. **Align GitOps and autoscaling behavior.** If HPA manages replica counts, sync configuration must avoid continually enforcing a fixed `replicas` value.
6. **Define conflict-resolution policies.** When SSA reports a conflict, verify the current field owner and intended change before forcing ownership transfer.
7. **Monitor state after every change.** Watch `managedFields`, events, rollout status, and replica counts to spot overwrites or oscillation.

For custom controllers, tightly scope which fields the controller may modify. Controllers should read the latest state before deciding, update only the fields they own, and handle conflict errors by re-reading and reconciling. When storing computed results, consider using a `status` subresource to separate observed data from input configuration in `spec`.

## Distinguishing Mechanisms and Purposes

| Mechanism | Scope of Question | What It Supports |
|---|---|---|
| `ownerReferences` | Lifecycle relationship between objects | Identifies dependents and enables garbage collection when the owner is deleted. |
| `metadata.managedFields` and SSA | Field-level management rights | Tracks field managers and detects conflicts when multiple managers alter the same field. |
| RBAC | API invocation permissions | Determines which users, service accounts, or groups may call specific API operations. |
| `resourceVersion` | Object update concurrency | Helps detect certain concurrent updates using object versioning. |
| `spec` and `status` | Input vs. observed output | Separates desired state from system-reported state. |

These mechanisms complement each other. `ownerReferences` does not grant field write permissions; `managedFields` does not grant API access; RBAC does not decide which controller is authoritative for a field; and `resourceVersion` does not replace designing reconciliation boundaries.

## Diagnosing Resources That Keep Changing

When a field oscillates or configuration gets overwritten, identify which actor is updating the object before editing manifests. Start with these commands:

```bash
# View field managers stored on the Deployment
kubectl get deployment api -o yaml --show-managed-fields

# Inspect Deployment status, conditions, and events
kubectl describe deployment api

# Check which workload HPA targets and current replica counts
kubectl get hpa
kubectl describe hpa api

# Watch replica counts and Pods over time
kubectl get deployment api -w
kubectl get pods -l app=api -w

# View recent events in the namespace
kubectl get events --sort-by=.metadata.creationTimestamp
```

When interpreting the output, check:

- If `spec.replicas` keeps changing, inspect HPA, GitOps manifests, and manual scale commands.
- If SSA returns a conflict, check which field manager currently owns the field and decide which actor should manage it.
- If Pods or ReplicaSets are deleted via owner references, inspect `ownerReferences` and garbage collection policies.
- If sidecars or annotations repeatedly appear and vanish, inspect mutating webhooks and configuration sync tools.
- If updates fail with an object version error, re-read the latest state and reconcile again rather than resending an outdated object.

Do not strip `managedFields` or use force flags to mask ownership errors. Doing so destroys diagnostic trails or shifts ownership unintentionally. First fix field boundaries in manifests and controller settings, then observe a reconciliation cycle to confirm state stabilizes.

## Key Takeaways

Multiple controllers acting on the same API object is normal behavior in Kubernetes. The system stays stable when each component has clear boundaries: owner references describe lifecycle relationships, Server-Side Apply and `managedFields` assist with field ownership, and controllers reconcile toward assigned targets. RBAC controls who may call the API and `resourceVersion` helps detect concurrent writes; each mechanism addresses a distinct layer.

When designing workloads, define the authoritative actor for every critical field. In particular, avoid letting GitOps, HPA, and manual edits write `spec.replicas` simultaneously. When you spot configuration oscillation, inspect field managers, owner references, events, and involved controllers to locate the exact setting to adjust.
