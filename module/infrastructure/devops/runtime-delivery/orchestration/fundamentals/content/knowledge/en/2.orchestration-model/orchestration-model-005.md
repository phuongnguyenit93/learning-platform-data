# Convergence, Idempotency, and Guarantees of a Single Operation

## 1. Why Does an Orchestration Operation Not End When a Command Is Sent?

In a cluster, operators regularly submit requests to create, update, scale, or delete workloads. However, the API server accepting a request is only one step in the process. Afterward, controllers must observe the resource, compare current state with declared state, and make necessary changes. The scheduler may need to find a suitable node; kubelet must start containers; the application must pass readiness checks before receiving traffic.

Because these activities span multiple components and take time, a command returning success does not mean the application is fully operational. Container orchestration therefore relies on three interrelated ideas:

- **Convergence:** actual state gradually moves toward desired state when required conditions are met.
- **Idempotency:** executing the same operation multiple times yields a final effect equivalent to executing it once.
- **Guarantee boundaries of a single operation:** distinguishing between a request being accepted, a resource being updated, a workload being ready, and the application serving business logic correctly.

These three ideas make it possible to design deployment workflows that can retry safely, interpret asynchronous state accurately, and diagnose situations where an operation succeeds at one layer yet remains incomplete at the next.

## 2. What Is State Convergence?

An orchestration system typically has two views of state:

- **Desired state:** the target declared in a resource, such as a Deployment requiring three replicas of an image version.
- **Observed state:** what the cluster currently records, such as two Pods running, one Pod pending scheduling, and only one Pod ready.

Let desired state be `D` and actual state at time `t` be `A(t)`. When `A(t)` differs from `D`, the controller acts to reduce the difference. If appropriate conditions hold, actual state can gradually progress toward a stable state satisfying `D`.

For example, the `orders-api` Deployment requests three Pods. Initially, the cluster has none. The Deployment controller creates a ReplicaSet; the ReplicaSet creates Pods; the scheduler assigns Pods to nodes; kubelet starts containers. During this process, the Pod count may progress from 0 to 1, 2, and 3. Readiness probes then check the application. Only when conditions are met are Pods counted as ready to serve.

```mermaid
flowchart TD
    A[Read desired state] --> B[Observe current state]
    B --> C{Target satisfied?}
    C -- No --> D[Identify discrepancy]
    D --> E[Perform adjustment action]
    E --> F[Wait for system and workload response]
    F --> B
    C -- Yes --> G[Continue monitoring]
    G --> B
```

This process is called a *reconciliation loop*. A controller does not run just once after a user sends a command. It continues observing and handling changes throughout the resource lifecycle. If a Pod is deleted after the Deployment reaches three replicas, the controller notices the deficit again and creates a replacement Pod.

### 2.1. Convergence Does Not Mean Every Component Changes State Simultaneously

Cluster components update state at different times. The API server may persist new configuration before a controller processes it; the controller may create Pods before the scheduler assigns nodes; kubelet may start containers before the application becomes ready. Intermediate states are therefore normal.

Convergence is typically **eventual convergence**: given enough time, functioning components, no continuous conflicting updates, and satisfiable constraints, observed state progresses toward the target. Eventual convergence must not be misunderstood as a guarantee that every request completes within a fixed time bound.

For example, a manifest requests three replicas, yet the cluster only has enough CPU for two Pods. The controller can still create the third Pod object, while the scheduler leaves that Pod in `Pending` state. Desired configuration is saved, but the workload has not converged due to resource shortage. Once a new node joins or resources free up, the Pod can be scheduled and convergence resumes.

### 2.2. Conditions Required for Convergence

Convergence depends on both the target and the execution environment. Common prerequisites include:

1. Resources are validly declared and acceptable to the API server.
2. Controllers, the scheduler, kubelet, and dependencies operate reliably enough to continue processing.
3. The cluster has sufficient resources or can provision additional capacity to meet requirements.
4. Images, configs, Secrets, volumes, and dependent services are accessible.
5. Scheduling constraints, security policies, and quotas do not conflict with the target.
6. No other actor is continuously overwriting state toward an opposing target.

If one condition is not met, the system may keep retrying without reaching desired state. For instance, a nonexistent image causes containers to hit `ImagePullBackOff` repeatedly; misconfigured probes keep Pods from ever becoming ready; exhausted quotas block creating additional Pods.

Thus, when a resource fails to converge, the useful question is "which condition is blocking the next step?" rather than simply repeating the deploy command. Inspect statuses and events at each layer to locate the bottleneck.

## 3. Reconciliation Loops in Kubernetes

In Kubernetes, different controllers are responsible for different resource kinds. A controller typically watches a group of objects, computes the required state, and submits update requests through the API server. These loops run independently while coordinating through resource state.

Example with a Deployment:

1. The user submits a Deployment manifest with `spec.replicas: 3`.
2. The API server validates and persists the resource.
3. The Deployment controller detects that the Deployment needs a ReplicaSet matching the Pod template.
4. The ReplicaSet controller creates Pods to reach the requested replica count.
5. The scheduler selects a node for each unscheduled Pod.
6. Kubelet on each node instructs the container runtime to create and run containers.
7. Probes and status conditions reflect startup, readiness, and workload availability.
8. Controllers continue observing; if a difference appears, they adjust again.

```mermaid
sequenceDiagram
    participant U as Operator
    participant API as API server
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant S as Scheduler
    participant K as Kubelet / Runtime
    U->>API: Apply Deployment (replicas=3)
    API-->>U: Resource accepted
    DC->>API: Observe Deployment, create/adjust ReplicaSet
    RC->>API: Create Pods per replica count
    S->>API: Bind unscheduled Pods to nodes
    K->>API: Update Pod status
    K->>K: Pull image and start container
    K->>API: Report status and readiness condition
    DC->>API: Continue reconciling state
```

The diagram shows a conceptual flow. In practice, controllers use watches and work queues to detect changes; they may reprocess the same object multiple times. Watches can disconnect or require resynchronization, so controllers must rely on current state readable from the API rather than assuming every event is delivered exactly once.

Events are useful to wake up or provide context to a controller, yet a single event should not be treated as a durable source of truth. Current resource state is the basis for deciding what work remains. An event can be duplicated, arrive late, or no longer reflect the latest situation when the controller processes it.

## 4. Idempotency: Retrying Without Multiplying Effects

An operation `f` is called idempotent if applying it once or multiple times to the same state yields the same final result:

\[
f(f(x)) = f(x)
\]

Simple example: setting a Deployment's desired replica count to 3 is idempotent at the state level. If the target is already 3, resending a request to set it to 3 does not increase replicas to 4 or 5. Conversely, an operation to "add one more replica" is additive; repeating it twice could add two replicas.

Idempotency is especially valuable in distributed systems because clients cannot always tell whether a request was processed. A request may reach the API server and be applied, while the response is lost on the network. The client only sees a timeout. If the operation is idempotent, the client can resend the same target without accidentally duplicating the effect.

### 4.1. Declarative State vs. Imperative Incrementing

These two approaches illustrate the difference:

```bash
# Declare desired state: replica count must be 3
kubectl scale deployment/orders-api --replicas=3
```

This command sets a target value. Resending the exact same command keeps requesting a state of 3. By contrast, a program that reads the current replica count and computes `current + 1` is performing an additive operation. If the first attempt incremented from 3 to 4 but the response was lost, a retry might read 4 and increment again to 5. Note that `kubectl scale --replicas=4` still sets the target to 4; the additive risk lies in the caller's read-then-compute logic.

With declarative resources, you can store a manifest and reapply it:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
```

```bash
kubectl apply -f orders-api.yaml
```

Reapplying the same configuration does not make Kubernetes create a new Deployment every time. The tool updates the existing resource to reflect the declared configuration. When the Pod template is unchanged, repeatedly applying the same manifest generally does not trigger a new rollout. If the configuration changes, the system updates the resource and may trigger an appropriate rollout.

### 4.2. Not Every Command Is Idempotent

Examples illustrating retry risks:

| Operation Intent | Behavior When Repeated | Notes |
| --- | --- | --- |
| Set `replicas` to 3 | Same target state; safe to resend at target-value level | Avoid having another controller manage the replicas field simultaneously |
| `kubectl apply -f` same manifest | Updates resource to match declared configuration | Changed content can trigger new effects; Server-Side Apply also enforces field ownership rules |
| `kubectl create` an existing resource | Subsequent runs typically return `AlreadyExists` | Not a mechanism for updating existing resources |
| Increment a counter by 1 | Each execution creates an additional increment | Retries can increment more times than intended |
| Send an email or create a new order | Can create a new record or external side effect each time | Requires business-level locks or an idempotency key |
| Delete a resource by name | Subsequent runs may receive `NotFound` once deleted | Responses differ; distinguish "ensure absent" from "command returns identical response" |

Idempotency refers to the final effect, not a guarantee that every call returns the same status code or identical response payload. For example, the first creation may succeed while the second returns `AlreadyExists`; cluster state still has only one object with that name.

Furthermore, a command that looks idempotent at the resource level can still trigger side effects if the system is poorly designed. For instance, updating a Pod template can trigger a rollout; controllers or applications may run hooks or initialization jobs. Consider side effects as well, not only the written configuration fields.

## 5. Retries, Timeouts, and the "Did It Happen?" Problem

Suppose a client sends a request to update a Deployment. The API server persists it successfully, but the response never reaches the client because the connection drops. The client observes a timeout and does not know whether the request was applied.

```mermaid
sequenceDiagram
    participant C as Client
    participant API as API server
    C->>API: Send request to set replicas=3
    API->>API: Validate and persist change
    API--xC: Response lost in transit
    Note over C: Client only sees a timeout
    C->>API: Resend same target replicas=3
    API-->>C: Return current resource
    Note over C,API: Target state remains replicas=3
```

This is why retries must be paired with idempotency. A timeout only indicates that the client did not receive a response within the wait window; it does not prove the server did not execute the operation. Retrying a non-idempotent operation can cause the system to apply the same effect twice.

In business systems, a common technique is using an **idempotency key**: the client sends a unique identifier representing one business request. The server persists this key alongside the processing result; if it receives the same key again, it returns the stored result instead of executing a new effect. This store must be durable with an appropriate expiration window, and is often paired with database unique constraints or transactions to handle concurrent requests.

In Kubernetes, many operations are modeled around desired state and continuous controller reconciliation, which supports orchestration-level retries. However, external side effects such as billing, sending emails, provisioning accounts, or updating external systems still require dedicated deduplication at the business layer.

## 6. Multiple Concurrent Actors: Idempotency Alone Is Not Enough

Even when individual operations are idempotent, multiple actors writing to the same resource can still produce unpredictable outcomes.

For instance, an operations team sets a Deployment to 4 replicas while a Horizontal Pod Autoscaler (HPA) adjusts replicas based on load. If a deployment workflow continuously writes `spec.replicas: 4`, it competes with HPA and overwrites scaling decisions. Each write of 4 is idempotent on its own, yet two controllers are pursuing different targets, causing state to oscillate.

Kubernetes uses resource versioning and update controls to reduce the risk of overwriting unseen changes. `metadata.resourceVersion` represents an object's version at the API server. When a client updates based on a stale version, the server can reject it with a conflict error (`409 Conflict`); the client must read the latest state and recompute its change.

Server-Side Apply additionally tracks field-level ownership via `managedFields`. If another manager owns a field and a change conflicts, the request may be rejected unless the caller intentionally resolves ownership. This signals the need to agree on who owns each part of the configuration.

Principles when multiple actors are involved:

- Every critical field should have one clear owner, such as HPA owning replica count when configured.
- Controllers should modify only the state they own and avoid unnecessarily overwriting other fields.
- On `Conflict`, fetch the latest version and recompute; do not blindly retry the same stale payload in an infinite loop.
- For sensitive actions like deleting an object, use preconditions such as UID or resource version to avoid accidentally affecting a newly recreated object with the same name.

## 7. What Does a Single Operation Guarantee?

In Kubernetes, completion layers must be clearly distinguished. A successful `kubectl apply` command typically indicates that the API server accepted and persisted the resource configuration. It does not prove that all downstream steps have completed.

| Observation Level | What Can Be Concluded | What Cannot Be Concluded Yet |
| --- | --- | --- |
| Client receives success from API | The request was handled by the API server per the response | Pods are created or the application is running |
| Resource has updated `spec` | Desired state has been recorded | Controllers have finished processing the change |
| Controller observed new generation | The controller recognized the corresponding configuration version | All Pods are ready |
| Pod is in `Running` phase | Main containers have started as reported | The application is ready or business logic works properly |
| Deployment has enough `Available` replicas | Enough Pods meet the Deployment's availability criteria | External users can definitely access it or business data is accurate |
| Test through Service succeeds | The tested path works at test time | Every network zone, request type, and load condition succeeds |

### 7.1. API Success Does Not Mean Rollout Completion

Example:

```bash
kubectl apply -f orders-api.yaml
```

This command applies the manifest. To wait for the Deployment rollout, you can run:

```bash
kubectl rollout status deployment/orders-api --timeout=120s
```

The second command tracks rollout status up to the specified timeout. If the Deployment has not completed when time expires, the command exits with a timeout error; that does not necessarily mean the rollout stopped. Controllers can continue reconciling after the client command exits.

Even when a rollout finishes, you still need to verify application traffic paths, external dependencies, and business outcomes. Readiness probes are only as meaningful as the logic defined by developers; if a probe is too superficial, a Pod can be marked ready while a critical feature still fails.

### 7.2. A Single Apply Is Not a Cluster-Wide Transaction

An application change may involve Deployments, Services, ConfigMaps, Secrets, PVCs, and other resources. Applying multiple resources does not form a single atomic transaction across the cluster. Some resources may update successfully while others are rejected due to schema errors, permissions, or conflicts.

Release pipelines therefore need dependency ordering, verification after each stage, and a plan for handling partial success. For data, account for backward compatibility between application versions and schemas; rolling back a manifest does not automatically revert data changes.

### 7.3. There Is No Universal "Exactly Once" Guarantee for All Effects

In distributed systems, guaranteeing an effect occurs exactly once across all network failures, retries, and restarts is very difficult. Many systems opt for *at-least-once* delivery and design receivers to be idempotent to handle duplicate messages. Some systems choose *at-most-once*, accepting potential lost effects to avoid duplication.

Kubernetes controllers must also tolerate the same object being re-queued or reprocessed. The goal is reaching desired state, not guaranteeing a handler runs strictly once. Controller logic must therefore be safe under repetition: read current state, identify what is missing, create or update needed resources, and accept that the next reconciliation pass may observe the same state.

## 8. Hands-On Example: Updating and Verifying a Deployment

Suppose the operations team wants to update `orders-api` to version `1.4.0` with three replicas. Follow these steps:

**Step 1 — Check current state**

```bash
kubectl get deployment orders-api
kubectl get pods -l app=orders-api -o wide
```

**Step 2 — Apply desired state**

```bash
kubectl apply -f orders-api.yaml
```

If the client times out, first re-read the resource and rollout status to determine whether the change was applied. You can resend the same manifest if the target remains valid and the manifest contains no unintended side-effect operations.

**Step 3 — Watch the rollout**

```bash
kubectl rollout status deployment/orders-api --timeout=120s
kubectl get deployment orders-api -o wide
```

**Step 4 — Inspect Pods and conditions**

```bash
kubectl get pods -l app=orders-api
kubectl describe deployment orders-api
kubectl describe pod <pod-name>
```

**Step 5 — Check events if convergence stalls**

```bash
kubectl get events --sort-by=.metadata.creationTimestamp
```

Common symptoms to watch for:

| Symptom | Possibilities to Check |
| --- | --- |
| Pod `Pending` | Insufficient CPU/memory, quotas, node selector, affinity, taint/toleration, or unattached volumes |
| `ImagePullBackOff` | Wrong image name/tag, unreachable registry, or missing pull credentials |
| `CrashLoopBackOff` | Application exits repeatedly, bad configuration or dependency, or failing startup command |
| Pod `Running` but `0/1 Ready` | Readiness probe failing, application still initializing, or unable to serve |
| Deployment missing `Available` replicas | Pods not ready, rollout blocked, or insufficient resources |
| `Conflict` on update | Client using stale version or field owned by another manager |

To inspect the Deployment's status fields:

```bash
kubectl get deployment orders-api -o yaml
```

Compare `metadata.generation` with `status.observedGeneration` to see whether the controller has observed the current generation. Then check `status.conditions`, along with `replicas`, `readyReplicas`, and `availableReplicas`. `observedGeneration` tells you whether the controller recognized the new configuration; it does not by itself prove all replicas are ready or business requests succeed.

## 9. Designing Orchestration Operations for Safe Retries

When building pipelines or cluster automation tools, clarify whether each step sets target state or produces an additive effect.

| Design Question | Appropriate Approach |
| --- | --- |
| Can a request be resent after a timeout? | Prefer declaring target state; for business actions, add an idempotency key or deduplication constraint |
| How to tell if a change was processed by the controller? | Inspect generation, status conditions, and corresponding workload state |
| Do multiple tools edit the same resource? | Define field-level ownership; use conflict controls and avoid competing configuration sources |
| Does one release update multiple resources? | Stage updates by dependency, verify each stage, and plan for partial success |
| How to verify the application actually works? | Check readiness, Service, real traffic paths, and relevant business metrics |
| What if a controller or node is temporarily unavailable? | Wait with conditions, retry with backoff, and inspect events; do not treat client timeout as final failure |

A sound retry workflow needs a maximum retry count or total timeout, increasing intervals (*exponential backoff*), and randomness (*jitter*) when multiple clients may retry simultaneously. Tight high-rate retries can overload the API server or an already struggling service. For non-recoverable errors such as invalid manifests or missing permissions, stop and report clear errors instead of retrying indefinitely.

## 10. Limitations to Keep in Mind

Convergence, idempotency, and retries make orchestration resilient to changes and transient errors, but they do not offer absolute guarantees.

- Convergence requires appropriate conditions; missing resources, failing dependencies, or unsatisfiable configurations can keep state off target.
- Idempotency of a single operation does not eliminate conflicts when multiple actors manage one field or when side effects exist.
- A client timeout does not tell you whether the server executed the operation.
- API server acceptance does not mean the workload is running, ready, or serving business logic correctly.
- A single command applying multiple resources is not a cluster-wide atomic transaction.
- Configuration rollback does not automatically undo data mutations, sent messages, or external system side effects.
- Controllers may process the same object multiple times; control logic must be safe to repeat and based on current state.

## 11. Self-Check Questions

1. Why is an API server success response insufficient to conclude that a Deployment has converged?
2. Give an example of an idempotent operation and an example of an additive operation that is risky on retry.
3. If a client times out after sending a request, why can you not conclude the server did not process it?
4. What do `metadata.generation` and `status.observedGeneration` help observe? What do they not prove?
5. Why can two actors writing `spec.replicas` cause state oscillation even if each write sets a fixed value?
6. When a Deployment has enough `Available` replicas, what else should be checked to evaluate the application's serving capability?
7. Why must controllers tolerate reprocessing the same object repeatedly?

A reliable orchestration system turns requests into observable target states, keeps reconciling until conditions are met, and allows retries without creating duplicate effects. Operators need to understand the boundary between a command response, resource status, and actual application outcomes to draw accurate conclusions during deployments or incident response.
