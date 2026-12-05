# Deployment, ReplicaSet, and Declaring Desired State

## 1. The Desired State Model

Kubernetes operates workloads by comparing the actual state in the cluster against the state declared by the deployer. A manifest describes the target outcome: which application runs, how many replicas, which image is used, how Pods are identified, and how updates proceed. Controllers continuously observe resources and perform the changes needed to bring the actual state closer to the desired state.

In the `SPRING_CLOUD_KUBERNETES` module, this is the foundation for running Spring applications in Kubernetes. Spring Boot manages the Java process inside the container; Kubernetes orchestrates Pods and provides the runtime environment; Spring Cloud Kubernetes can integrate discovery, `ConfigMap`, `Secret`, Spring Cloud LoadBalancer, or Configuration Watcher when the application truly needs them. `Deployment` and `ReplicaSet` belong to the workload orchestration layer, not to libraries inside the Spring application.

The requirement "run two replicas of `order-service` using image `1.4.0`" is desired state. The operator writes that requirement in a `Deployment`. The `Deployment` creates or manages a `ReplicaSet`; the `ReplicaSet` creates and maintains the matching number of Pods. If a Pod is lost, the controller detects the discrepancy and creates a replacement Pod.

```mermaid
flowchart TD
    M[Manifest] --> D[Deployment]
    D --> R[ReplicaSet]
    R --> P[Pod]
    P --> C[Spring Boot Container]
    O[Actual state] --> X[Controller reconcile]
    X --> D
    X --> R
```

A manifest is not a command script that runs once. Controllers continue working after the apply command finishes, so recording the resource successfully does not mean the Pods are ready to serve.

## 2. Pod, ReplicaSet, and Deployment

A Pod is the smallest unit Kubernetes schedules and deploys. A Pod can contain one or more containers sharing a network namespace and certain storage resources. For typical Spring Boot services, a Pod usually contains one application container.

A Pod has a finite lifecycle. When deleted, replaced, or when a node fails, a Pod's name and IP can change. Other services should not use a Pod IP as a stable address; a `Service` is the layer that provides a stable access point for a group of Pods.

A `ReplicaSet` ensures the number of Pods matches its selector and template. If `spec.replicas` is `2`, the `ReplicaSet` tries to maintain two Pods matched by the selector. If one Pod disappears, the `ReplicaSet` creates a new Pod. A `ReplicaSet` can be used directly, but it does not provide full rollout history and rollback features like a `Deployment`.

A `Deployment` describes how to manage a group of stateless Pods through ReplicaSets. It manages revisions, rollouts, scaling, and rollbacks. When the Pod template changes, a `Deployment` usually creates a new `ReplicaSet` instead of modifying old Pods in place. A `Deployment` does not receive HTTP requests and does not provide DNS on its own; for clients to call the application, a `Service` or another access layer is needed.

Controllers read the current state from the API server, compare it with the desired state, and take actions to close the gap. One reconcile loop may create a `ReplicaSet`; the next loop sees the `ReplicaSet` create Pods; the scheduler picks nodes and the kubelet starts containers. If the image does not exist, the selector is wrong, resources are lacking, or the application crashes, the controller cannot fix the underlying cause by itself.

## 3. Minimal Deployment

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: order-service
  labels:
    app.kubernetes.io/name: order-service
spec:
  replicas: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: order-service
  template:
    metadata:
      labels:
        app.kubernetes.io/name: order-service
    spec:
      containers:
        - name: order-service
          image: registry.example.invalid/team/order-service:1.4.0
          ports:
            - name: http
              containerPort: 8080
```

| Field | Role |
| --- | --- |
| `apiVersion` and `kind` | Selects the Deployment resource type |
| `metadata.name` | Name of the Deployment within the namespace |
| `spec.replicas` | Desired Pod count managed via ReplicaSet |
| `spec.selector` | Condition by which the Deployment identifies Pods |
| `spec.template` | Template used to create ReplicaSets and Pods |
| `template.metadata.labels` | Labels on Pods, which must satisfy the selector |
| `containers[].image` | Image and tag that the kubelet runs |

`spec.selector.matchLabels` must match the corresponding labels in `spec.template.metadata.labels`. A selector that is too broad can accidentally match Pods from another workload. Real-world Deployments typically add requests/limits, probes, security contexts, update policies, and application configuration.

## 4. Deployment Creating ReplicaSets and Rollouts

The Pod template is part of a revision. When the image changes from `1.4.0` to `1.5.0`, the `Deployment` creates a new `ReplicaSet` for the new template and keeps the old `ReplicaSet` in rollout history:

```text
Deployment order-service
├── Old ReplicaSet revision: Pod image 1.4.0
└── New ReplicaSet revision: Pod image 1.5.0
```

With `RollingUpdate`, the `Deployment` gradually scales up Pods in the new `ReplicaSet` and scales down the old `ReplicaSet` according to `maxSurge` and `maxUnavailable`. A Pod is considered ready only when readiness succeeds, so the Spring Boot application's readiness probe directly affects the rollout.

```yaml
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxUnavailable: 1
      maxSurge: 1
```

`maxUnavailable: 1` allows at most one replica to be unavailable during the update; `maxSurge: 1` allows at most one extra Pod above the desired replica count under rollout rules. `Recreate` is an alternative strategy: stop old Pods first before creating new Pods, suitable when two versions cannot run simultaneously, though it can cause downtime.

Changing `spec.template` usually creates a new revision. Changing `spec.replicas` only changes the desired Pod count and does not create a new image revision. Using immutable tags or digests helps pinpoint the exact binary running; overwriting tags in a registry can cause the same manifest to run different binaries.

## 5. Spec, Status, and Deployment Lifecycle

In Kubernetes, `spec` generally holds the desired state and `status` is updated by controllers to reflect current observations. Users declare `spec`; controllers write `status`. Do not edit `status` to make a resource appear ready.

| Section | Meaning |
| --- | --- |
| `spec.replicas` | Target Pod count |
| Pod template | Image, port, env, probes, and resources |
| `status.replicas` | Number of replicas currently observed |
| `status.readyReplicas` | Number of replicas that are ready |
| `status.availableReplicas` | Number of replicas meeting available criteria |
| `status.conditions` | Rollout progress and conditions |

`replicas: 3` is only a target. If nodes lack resources or the image cannot be pulled, the actual Pod count may be lower. Inspect the `Deployment`, `ReplicaSet`, events, Pod statuses, and application logs to find the cause.

When applying a Deployment, the typical processing sequence is:

1. The client submits the manifest to the API server.
2. The API server validates and stores the `Deployment`.
3. The Deployment controller creates or updates the `ReplicaSet`.
4. The ReplicaSet controller creates Pods up to the desired count.
5. The scheduler selects nodes for unassigned Pods.
6. The kubelet prepares the Pod and runs the container.
7. The Spring Boot application starts up, and probes provide health signals.
8. The Service can add ready Pods to its endpoint pool.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API server
    participant D as Deployment controller
    participant R as ReplicaSet controller
    participant K as Kubelet
    participant App as Spring Boot
    C->>A: Apply Deployment
    D->>A: Create ReplicaSet
    R->>A: Create Pod
    K->>App: Start container
    App-->>K: Probe health
    K->>A: Update Pod status
```

A `configured` message only confirms the resource write operation. `kubectl rollout status` and Deployment conditions indicate whether the rollout has reached its target.

## 6. Labels, Selectors, and Owner References

Labels are key-value pairs attached to resources. Selectors pick resources with matching labels. A `Deployment` uses a selector to link its Pod template; a `ReplicaSet` uses a selector to identify Pods; a `Service` uses a selector to pick endpoints.

An overly broad selector can cause a `Service` to include Pods from another application. Use clear semantic labels:

```yaml
labels:
  app.kubernetes.io/name: order-service
  app.kubernetes.io/instance: production
  app.kubernetes.io/version: 1.4.0
```

A selector does not need to include every label, but every label required by the selector must exist on the Pod template. A `Deployment` is typically the owner of its `ReplicaSet`, and the `ReplicaSet` is the owner of its Pods. Owner references tell controllers which child resources belong to which parent and support garbage collection and rollbacks.

## 7. Scaling, Rollback, and Direct ReplicaSets

Scaling a Deployment means changing `spec.replicas`. The controller adjusts the `ReplicaSet` so total Pods move toward the new target. Scaling does not change the image if the Pod template is unchanged, though it can increase CPU, memory, connection pools, or load on the database.

```text
Target 2 Pods → change replicas to 4
Deployment → ReplicaSet creates additional Pods
Pods ready → Service can receive additional endpoints
```

A rollback returns the Deployment to a previous revision, but it does not restore database data or undo migrations. An older image might be incompatible with a schema created by the newer revision. History and rollback can be inspected and run with:

```text
kubectl rollout history deployment/order-service
kubectl rollout undo deployment/order-service
kubectl rollout status deployment/order-service
```

You can declare a `ReplicaSet` directly, but doing so does not provide `RollingUpdate`, revision history, or rollback like a `Deployment`. For stateless workloads served through a `Service`, `Deployment` is usually the more suitable abstraction. Direct `ReplicaSet` definitions are mainly suitable for learning, observing the underlying layer, or higher-level controllers with custom workflows.

## 8. Probes and Resources Affecting Convergence

Probes translate internal container state into signals for the kubelet and controllers. A Spring Boot application can expose Actuator endpoints and declare probes:

```yaml
readinessProbe:
  httpGet:
    path: /actuator/health/readiness
    port: http
livenessProbe:
  httpGet:
    path: /actuator/health/liveness
    port: http
startupProbe:
  httpGet:
    path: /actuator/health
    port: http
  failureThreshold: 30
  periodSeconds: 10
```

Readiness indicates whether the Pod should receive traffic yet. Liveness helps the kubelet detect a process that is no longer making useful progress. Startup protects slow-starting applications so liveness does not jump to conclusions too early. Failing readiness does not mean the container is restarted; failing liveness beyond its threshold can trigger a restart.

Making liveness depend on every downstream dependency, such as a database, can create a restart loop during a temporary database outage. Distinguish process health from business serving capability and design probes around that goal.

A Pod can stay `Pending` if the cluster lacks resources, node selectors do not match, taints/tolerations do not align, or quotas block creation. Requests affect scheduling; limits enforce runtime boundaries. A memory limit set too low can cause an OOM kill even when both the Deployment and image are valid.

```yaml
resources:
  requests:
    cpu: 250m
    memory: 512Mi
  limits:
    cpu: 1
    memory: 1Gi
```

## 9. Relationship with Service, Configuration, and Spring Cloud Kubernetes

`Deployment` and `ReplicaSet` only create and maintain groups of Pods. Other components have their own responsibilities:

| Component | Responsibility |
| --- | --- |
| `Service` | Selects Pods via selector and provides a stable access point |
| `ConfigMap` | Distributes non-sensitive configuration via the chosen mechanism |
| `Secret` | Distributes sensitive data and requires access control |
| RBAC | Determines which identities may read or watch API resources |
| Spring Cloud Kubernetes | Integrates discovery, configuration, LoadBalancer, or watcher when needed |

Spring Cloud Kubernetes does not replace the Deployment controller, ReplicaSet, scheduler, kubelet, or Service. If Pods are not being created, enabling `DiscoveryClient` will not fix a scheduling error. If a Service has no endpoints, scaling replicas will not fix a mismatched selector. If beans still hold old configuration, granting watch permissions does not prove refresh has been applied.

Example of providing a `ConfigMap` via an environment variable:

```yaml
env:
  - name: ORDERS_MAXITEMS
    valueFrom:
      configMapKeyRef:
        name: order-settings
        key: max-items
```

The container receives the value when created. Changing the `ConfigMap` does not automatically update environment variables of an existing container; it usually requires creating new Pods or using an explicitly designed reload mechanism. If the application reads the Kubernetes API to watch for changes, identify the reading component, RBAC permissions, and which beans can apply the new values.

## 10. Verification and Diagnostics Workflow

For `order-service`, a workflow can include:

1. Build the image with a traceable version or digest.
2. Verify selectors match labels in the Pod template.
3. Declare requests/limits based on observation.
4. Design startup, readiness, and liveness around real behavior.
5. Apply the Deployment in the proper namespace.
6. Monitor the ReplicaSet, Pods, events, and rollout status.
7. Route traffic to Pods only once readiness passes.
8. Verify `Service`, `ConfigMap`, `Secret`, and DNS when dependencies exist.
9. If a rollout fails, identify the failing layer before fixing.
10. If rolling back, verify schema and configuration compatibility.

```text
kubectl get deployment order-service
kubectl describe deployment order-service
kubectl get replicaset -l app.kubernetes.io/name=order-service
kubectl get pods -l app.kubernetes.io/name=order-service -o wide
kubectl rollout status deployment/order-service
```

| Symptom | Check first |
| --- | --- |
| Pod `Pending` | Node resources, quota, taints, selectors, and events |
| `ImagePullBackOff` | Image name, tag, registry, and image pull permissions |
| `CrashLoopBackOff` | Spring Boot logs, configuration, Secrets, and startup exceptions |
| Pod `Running` but not `Ready` | Endpoint, port, readiness, and dependencies |
| Service has no endpoints | Service selector, Pod labels, and readiness |
| Rollout stalled | New ReplicaSet, conditions, probes, and resources |
| `ConfigMap` changed but app keeps old value | Delivery path, source precedence, and refresh mechanism |

Do not increase replicas to mask readiness failures, and do not grant admin permissions to mask RBAC errors. Layer-by-layer diagnostics fixes the component actually responsible.

## 11. Self-Check

### How does a Deployment differ from a ReplicaSet?

A `ReplicaSet` maintains the number of Pods matching a selector and template. A `Deployment` manages the lifecycle of `ReplicaSet`s, including revisions, rollouts, scaling, and rollbacks.

### Does changing `spec.replicas` create a new revision?

Typically no. That is a change in Pod count; revisions are tied to changes in the Pod template such as the image or container configuration.

### Why might apply succeed yet the application cannot be called?

Apply only writes the resource to the API server. Pods still must be created, scheduled, start containers, and pass readiness. Then the `Service`, network path, DNS, configuration, and dependencies must also work.

### When a Pod is deleted, who creates the new Pod?

The ReplicaSet controller observes the actual Pod count and creates a replacement Pod to converge toward `spec.replicas`. If the `ReplicaSet` belongs to a `Deployment`, the `Deployment` manages the `ReplicaSet` and corresponding template.

### Does Spring Cloud Kubernetes replace Deployment?

No. Spring Cloud Kubernetes is an integration layer inside a Spring application for Kubernetes capabilities; `Deployment`, `ReplicaSet`, scheduler, and kubelet still orchestrate the workload.

### Is the desired state achieved immediately?

Not necessarily. Convergence depends on nodes, registries, permissions, probes, configuration, dependencies, and application health. Inspect `spec`, `status`, events, logs, and related resources.

## Conclusion

A `Deployment` describes how a stateless workload is deployed and updated. A `ReplicaSet` maintains the Pod count from the template; Pods run containers; controllers continuously reconcile actual state toward desired state. `Service`, `ConfigMap`, `Secret`, RBAC, and Spring Cloud Kubernetes add dedicated capabilities for access, configuration, permissions, and integration.

When designing a Spring application on Kubernetes, start from the target state and identify the responsible controllers and resources. A sound manifest makes replica counts, Pod identity, rollout strategy, readiness signals, resource bounds, and diagnostic visibility clear when actual state fails to converge.
