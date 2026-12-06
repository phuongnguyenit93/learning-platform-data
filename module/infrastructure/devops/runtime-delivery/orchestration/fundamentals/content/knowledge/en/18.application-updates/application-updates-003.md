# Understanding Rolling Update, Blue-Green, and Canary at the Orchestration Model Level

## 1. Why Are Application Update Strategies Needed?

An application running on Kubernetes typically has multiple Pods serving traffic concurrently. When releasing a new version, operations teams need to change the image or configuration of those Pods while controlling outage duration, failure risk, and the ability to revert to the old version.

Three common strategies are:

- **Rolling update:** gradually replaces old Pods with new Pods in batches. Old and new versions may coexist during the transition window.
- **Blue-green:** prepares a complete new-version environment alongside the currently serving environment, then shifts traffic to the new environment at a controlled point.
- **Canary:** directs a small portion of traffic to the new version, observes the results, and gradually increases the percentage if metrics meet targets.

All three strategies require coordinating workload controllers, readiness, Services or a traffic routing layer, monitoring, and rollback procedures. The differences lie in how the new version is created and how requests shift from the old version to the new version.

## 2. Which Kubernetes Components Participate in an Update?

With a Deployment, operators modify the Pod template—for example, updating the container image from `orders-api:1.3.0` to `orders-api:1.4.0`. The Deployment controller detects that the Pod template changed and creates a new ReplicaSet. The new ReplicaSet creates Pods from the new template; the old ReplicaSet scales down its Pods according to the update strategy.

Different components play distinct roles:

- **Deployment:** describes the desired replica count, Pod template, update strategy, and revision history.
- **ReplicaSet:** maintains the Pod count for each revision.
- **Scheduler:** selects nodes for new Pods.
- **Kubelet and container runtime:** pull images, create containers, run probes, and report status.
- **Readiness probe:** determines whether a Pod is ready to receive traffic.
- **Service/EndpointSlice:** provides a stable access point and the list of endpoints eligible to serve.
- **Ingress, Gateway API, or service mesh:** can control routes or traffic percentages across backends.
- **Monitoring:** measures errors, latency, throughput, and business indicators to decide whether to continue or roll back.

A Kubernetes Deployment natively supports rolling update and recreate. Blue-green and canary are architecture/traffic-level release strategies; they typically require coordinating multiple Deployments, Services, and a routing layer or progressive delivery controller.

```mermaid
flowchart TD
    A[Update Pod template / release version] --> B[Deployment controller]
    B --> C[Create new ReplicaSet]
    C --> D[Scheduler places new Pods]
    D --> E[Kubelet runs containers and probes]
    E --> F{Pod Ready?}
    F -- No --> G[Keep old version / monitor errors]
    F -- Yes --> H[EndpointSlice updates backends]
    H --> I[Service or gateway shifts traffic]
    I --> J[Measure SLIs, errors, and latency]
    J --> K{Meets release criteria?}
    K -- Yes --> L[Continue rollout / increase traffic]
    K -- No --> M[Rollback or route traffic back to old version]
```

## 3. Rolling Update: Replacing Pods in Batches

### 3.1. How It Works

Rolling update is the default Deployment strategy. When the Pod template changes, the Deployment creates a new ReplicaSet. The controller scales up Pods in the new ReplicaSet and scales down Pods in the old ReplicaSet within `maxSurge` and `maxUnavailable` bounds.

- `maxSurge`: the number of Pods allowed above the desired replica count during the rollout.
- `maxUnavailable`: the maximum number of Pods allowed to be unavailable during the rollout.

Both values can be integers or percentages. With percentages, `maxSurge` rounds up and `maxUnavailable` rounds down. For example, a Deployment with three replicas using the default 25% typically corresponds to a maximum surge of one Pod and a maximum unavailable count of zero Pods.

Rolling update retains old versions while new Pods start up. If new Pods are not Ready yet, the Deployment can pause rollout progression to avoid removing too many old Pods. Once new Pods are Ready and satisfy `minReadySeconds`, the controller proceeds to subsequent steps.

### 3.2. Rolling Update Deployment Example

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 4
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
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
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
```

In this example, the Deployment desires four replicas. The controller can create at most one extra Pod above the desired count and allows at most one Pod to be unavailable during the rollout. `minReadySeconds: 10` requires a Pod to remain continuously Ready for at least ten seconds before being counted as Available for rollout progress. `progressDeadlineSeconds` sets a progress time limit; when exceeded, the Deployment can report the `ProgressDeadlineExceeded` condition.

`ProgressDeadlineExceeded` is a signal that the rollout did not progress within the deadline—it does not automatically perform a rollback. An operator or progressive delivery controller must decide whether to halt, fix the issue, or revert to an earlier revision.

### 3.3. How Services Distribute Traffic During a Rolling Update

A Service selects endpoints based on its selector and readiness status. During a rolling update, endpoints of both old and new Pods can appear simultaneously if they share the selector and are Ready. Traffic is distributed across the endpoint set according to the cluster's networking mechanism.

Rolling update does not provide precise traffic percentages such as "5% of requests to the new version." The count of new and old Pods affects the endpoint count, but connection distribution does not equate to per-request weighted routing. If explicit canary percentages are needed, you need a gateway, service mesh, or controller supporting progressive delivery.

### 3.4. Advantages and Limitations

**Advantages:** no need to maintain two full environments; allows incremental updates; suitable for stateless applications and versions compatible during coexistence.

**Limitations:** old and new versions share the same selector/Service; difficult to control exact traffic ratios; rollout depends on readiness and capacity; Pod rollback does not automatically undo schema changes or written data.

## 4. Recreate: Stopping the Old Version Before Creating the New One

Deployment also supports `strategy.type: Recreate`. With this strategy, Pods belonging to the old version are terminated before the controller creates new Pods. This approach is appropriate when two versions cannot run simultaneously—for example, when an application uses an exclusive resource or does not support concurrent compatibility.

```yaml
spec:
  replicas: 3
  strategy:
    type: Recreate
```

`Recreate` typically introduces a period with no serving Pods. It is simpler in some cases, but requires accepting downtime or having failover at another layer. Do not choose `Recreate` merely for simplicity if the service has high-availability requirements.

## 5. Blue-Green: Running Two Environments in Parallel

### 5.1. The Blue and Green Model

Blue-green uses two independent workload groups:

- **Blue:** the current version actively receiving traffic.
- **Green:** the new version deployed alongside and verified before receiving primary traffic.

During preparation, Green can be tested via an internal endpoint, test route, or synthetic test traffic. Once criteria are met, operations switches user routing from Blue to Green. If errors occur and the old version remains compatible with current data, routing can be switched back to Blue.

```mermaid
flowchart TD
    C[Client] --> R[Service / Gateway route]
    R -->|Before switch| B[Blue Deployment\nVersion 1.3]
    R -. after switch .-> G[Green Deployment\nVersion 1.4]
    B --> DB[(Database / shared services)]
    G --> DB
    T[Test and validate green] --> G
    G --> V{Validation passed?}
    V -- Yes --> S[Switch route to green]
    V -- No --> X[Keep blue as serving version]
    S --> M[Monitor SLIs and errors]
    M -->|On incident| RB[Switch route back to blue]
```

### 5.2. Organizing with Two Deployments and Two Services

For example, two Deployments with distinct version labels:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-blue
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: blue
  template:
    metadata:
      labels:
        app: orders-api
        version: blue
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.3.0
          ports:
            - containerPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-green
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: green
  template:
    metadata:
      labels:
        app: orders-api
        version: green
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:1.4.0
          ports:
            - containerPort: 8080
```

Two dedicated Services can be created to test each group:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-blue
  namespace: production
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: orders-green
  namespace: production
spec:
  selector:
    app: orders-api
    version: green
  ports:
    - port: 80
      targetPort: 8080
```

A simple way to switch traffic is to use a primary Service whose selector points to the active version. Before switching, the primary Service has selector `version: blue`; after verifying Green, change the selector to `version: green`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
```

```bash
kubectl patch service orders-api -n production --type merge \
  -p '{"spec":{"selector":{"app":"orders-api","version":"green"}}}'
```

When using Gateway API or an ingress controller, you can switch the route's backend reference instead of editing the Service selector. Selector/route changes take time for EndpointSlices and the data plane to update; not all already-open connections automatically move to the new backend immediately.

### 5.3. Advantages and Costs

**Advantages:** the new version is verified before shifting traffic; the switch operation can be fast; rollback can be done by pointing the route back to Blue if data and dependencies remain compatible.

**Costs and limitations:** during transition, you may need to run twice as many Pods and consume nearly double the application resources; spare capacity is required; both environments must be compatible with the same database or have a dedicated data strategy; switching routes does not undo side effects already created.

Blue-green fits when a clean switchover point is required and sufficient capacity exists to run both environments in parallel. It is less suitable if the application is very large, running two full copies is too costly, or data migrations do not support rollback.

## 6. Canary: Gradually Increasing Traffic Percentage to the New Version

### 6.1. The Canary Model

Canary starts by routing a small percentage of traffic to the new version while the majority of traffic continues to the stable version. Operations compares metrics between the two versions and increases the share if the canary meets criteria.

An illustrative release sequence:

1. Deploy canary with one or a few replicas.
2. Shift 1% or 5% of traffic to canary.
3. Observe error rate, latency, saturation, and business metrics over an adequate window.
4. Increase to 10%, 25%, 50% if indicators meet criteria.
5. Shift 100% of traffic to the new version and terminate the old version after a confirmation period.

Percentages and step durations must be based on traffic volume, risk level, and error detectability. A canary receiving too few requests may not generate enough samples to catch rare defects.

### 6.2. Separating Stable and Canary into Two Backends

To route by ratio, create separate Deployments and Services for stable and canary. For example, Service `orders-stable` targets label `version: stable`, while `orders-canary` targets `version: canary`. A gateway or service mesh distributes requests between the two backends by weight.

```mermaid
flowchart LR
    C[Client requests] --> G[Gateway / Mesh]
    G -->|95%| S[orders-stable\nVersion 1.3]
    G -->|5%| K[orders-canary\nVersion 1.4]
    S --> D[(Shared dependencies)]
    K --> D
    S --> M[Metrics]
    K --> M
    M --> Q{Canary meets SLO?}
    Q -- Yes --> I[Increase canary weight]
    Q -- No --> R[Set canary weight to 0 / rollback]
```

### 6.3. Weighted Routing Example with Gateway API

The following `HTTPRoute` example distributes traffic by weight between two Services. It assumes the cluster has installed a Gateway API implementation supporting `HTTPRoute` and the corresponding Gateway:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-canary
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - api.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /orders
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 95
        - name: orders-canary
          port: 80
          weight: 5
```

The weights total 100, so the configuration expresses a 95/5 target distribution ratio. Actual distribution over a short window may fluctuate due to request count, distribution algorithm, keep-alive connections, session affinity, and gateway implementation. Weights are not a guarantee that every 100 requests will split into exactly 95 and 5.

A standard Kubernetes Service does not provide percentage-based weighted routing between Pod groups. Simply placing stable and canary under the same Service selector distributes traffic by endpoints and Pod count rather than an accurate weighted canary mechanism. An L7 layer supporting weighted backends or a progressive delivery controller is required.

### 6.4. Canary Evaluation Criteria

Decisions should not rely solely on canary Pods being `Running` or `Ready`. Compare canary against stable under matching conditions:

- HTTP 5xx rates, timeouts, and business errors.
- p50, p95, and p99 latency.
- Throughput, concurrency, and queue lag.
- CPU, memory, throttling, OOMs, and restart counts.
- Transaction success rates, completed orders, or key business metrics.
- Whether logs and traces exhibit new error patterns.

Define stop thresholds in advance—for example, canary error rate exceeding stable by a specific margin or p99 latency breaching the SLO across consecutive windows. Thresholds must be sensitive enough to catch regressions without overreacting to random noise.

### 6.5. Progressive Delivery Controllers

A standard Deployment has no canary percentage field or traffic-stepping logic. Progressive delivery tools such as Argo Rollouts or Flagger can orchestrate canary/blue-green steps, evaluate metrics, and automatically promote or abort per policy. These tools are add-on controllers, not built-in Deployment capabilities.

When using an add-on controller, clearly establish which component owns replica and route changes. Avoid having multiple controllers concurrently modify the same scale target or manage routes in conflicting ways.

## 7. Comparing Rolling Update, Blue-Green, and Canary

| Criterion | Rolling Update | Blue-Green | Canary |
| --- | --- | --- | --- |
| Deployment approach | Gradually replaces old Pods with new Pods | Runs two environment groups in parallel | Runs stable and canary in parallel |
| Traffic shifting | Service accepts Ready endpoints from both revisions during rollout | Switches route/selector to the new environment | Weighted routing gradually increases toward new backend |
| Traffic ratio control | No per-request weighting by default | Usually switches nearly all traffic at switchover point | Allows step-by-step percentage control |
| Temporary resources | Surge per configuration | May require nearly double application capacity | Needs capacity for both stable and canary |
| Error detection | Via readiness, rollout conditions, and monitoring | Tests Green before switching, then monitors after switch | Observes canary under a portion of live traffic |
| Rollback | Reverts to previous Deployment revision | Switches route back to Blue | Sets canary weight to 0 or aborts rollout |
| Strengths | Simple, built into Deployment | Clear cutover point, fast route rollback | Limits blast radius and validates against live traffic |
| Key risks | No exact traffic ratio control; coexisting versions must be compatible | Capacity overhead and data compatibility issues | Requires good metrics, sufficient sample size, and accurate weighted routing |

## 8. Rollback: Reverting to a Previous Version

### 8.1. Deployment Rollback

A Deployment stores ReplicaSet revision history within `revisionHistoryLimit`. You can view history and revert to a previous revision:

```bash
# View rollout status
kubectl rollout status deployment/orders-api -n production

# View revisions
kubectl rollout history deployment/orders-api -n production

# View details of a revision
kubectl rollout history deployment/orders-api --revision=3 -n production

# Revert to the previous revision
kubectl rollout undo deployment/orders-api -n production

# Or revert to a specific revision
kubectl rollout undo deployment/orders-api --to-revision=3 -n production
```

Deployment rollback restores the Pod template of the prior revision and triggers a new rollout. It does not automatically undo database migrations, sent messages, written files, modified data, or external side effects.

### 8.2. Blue-Green and Canary Rollback

- **Blue-green:** switch the route or selector from Green back to Blue if Blue is still running and compatible with current data state.
- **Canary:** set the canary weight to 0, route all traffic back to stable, and optionally scale canary to 0 to free resources.
- **Rolling update:** use `kubectl rollout undo` or update the image/config back to the stable version.

Rollback is only safe when the old version can read data produced by the new version. If the schema has been altered incompatibly, a forward-fix or dedicated recovery migration plan is required.

## 9. Database Migrations and Cross-Version Compatibility

During a rollout, old and new versions can run simultaneously. Therefore, APIs, events, schemas, and data must remain compatible across the transition window.

A useful pattern is **expand-and-contract**:

1. **Expand:** add new columns, tables, or fields in a way the old version still works with.
2. **Deploy compatible code:** the new version can read/write with the new schema while the old version is not broken.
3. **Migrate data:** transform data in batches or via a controlled process.
4. **Switch traffic:** complete the rollout/blue-green/canary after verification.
5. **Contract:** drop old fields or structures only when no old version uses them and proper backups/recovery exist.

Do not combine dropping an actively used column and releasing a new version in a single irreversible step. When code rollback is needed, the schema must remain compatible with the old code.

Beyond databases, examine message queues and event schemas. A new producer can emit messages that old consumers do not understand; old workers can mishandle new messages. Use schema versioning, tolerant consumers, and appropriately ordered rollouts.

## 10. Readiness, Graceful Shutdown, and Connection Draining

A rollout strategy is safe only if new Pods are truly ready and old Pods leave the system gracefully.

- Readiness probes must verify actual traffic-serving readiness, not just that the process opened a port.
- `minReadySeconds` helps ensure a Pod sustains Ready state before the Deployment continues.
- `preStop` hooks and `terminationGracePeriodSeconds` give the application time to stop accepting new requests, finish in-flight requests, and close connections.
- Services/EndpointSlices and gateways need time to propagate backend updates; clients need bounded retries and connection error handling.
- `PodDisruptionBudget` helps regulate certain voluntary evictions, but does not directly control rolling updates performed by the Deployment controller; `maxUnavailable` governs rollout unavailability. PDBs also do not prevent unexpected failures.

If readiness is too loose, new Pods may receive traffic before warming caches or connecting to dependencies. If readiness is too strict, rollouts may stall even when the application can serve. Design probes based on the application's serving contract.

## 11. Selecting a Strategy by Scenario

| Scenario | Potentially Suitable Strategy | Reason |
| --- | --- | --- |
| Stateless API, frequent releases, no traffic weighting needed | Rolling update | Built-in, simple, and replaces Pods gradually |
| Application needing a clear version switch point and having spare capacity | Blue-green | Verifies the new environment before shifting all traffic |
| High-risk change needing observation under partial live traffic | Canary | Limits initial blast radius |
| Two versions cannot run concurrently | Recreate or planned downtime window | Prevents resource/schema conflicts during coexistence |
| Stateful database with its own replication and quorum | Application-specific rolling/partition procedure | Must maintain quorum, identity, and data compatibility |
| Change affecting only a subset of users | Header-, tenant-, or cohort-based canary | Can scope testing to a chosen segment |

No strategy guarantees safe releases by itself. Outcomes also depend on testing, readiness, capacity, metrics, data compatibility, dependencies, and rollback capability.

## 12. Controlled Release Workflow

A practical workflow may include:

1. **Prepare artifacts:** build immutable images, scan and verify provenance, attach version or digest.
2. **Verify compatibility:** APIs, database schemas, events/messages, and configurations must be compatible during the transition.
3. **Select strategy:** rolling update, blue-green, canary, or recreate based on risk and infrastructure capabilities.
4. **Define criteria:** SLOs, error rates, latency, business metrics, observation windows, and rollback thresholds.
5. **Check capacity:** account for surge Pods, parallel environments, or concurrent stable/canary execution.
6. **Deploy new version:** step by step, waiting for readiness/health conditions.
7. **Measure results:** compare stable vs. new version under equivalent traffic types and time windows.
8. **Promote or rollback:** increase traffic when criteria pass; halt and revert when thresholds breach.
9. **Finalize release:** remove old versions once rollback is no longer needed; record revision, metrics, and release decisions.
10. **Post-review:** document errors, detection time, recovery time, and update runbooks.

## 13. Observing Rollouts and Traffic in Practice

```bash
# Track Deployment rollout progress
kubectl rollout status deployment/orders-api -n production

# View revision history
kubectl rollout history deployment/orders-api -n production

# View Deployment and ReplicaSets
kubectl get deployment,replicaset -n production -l app=orders-api

# View Pods by version
kubectl get pods -n production -l app=orders-api --show-labels

# Check Service endpoints
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api

# Check Gateway API route status (if CRDs/controllers are installed)
kubectl get gateway,httproute -n production
kubectl describe httproute orders-canary -n production

# Rollback Deployment to the previous revision
kubectl rollout undo deployment/orders-api -n production
```

When using a service mesh or progressive delivery controller, also inspect routes, policies, analysis runs, and metric providers of that tool. Gateway API commands work only if the cluster has the corresponding CRDs and controller installed.

## 14. Common Mistakes During Updates

| Mistake | Consequence | Mitigation |
| --- | --- | --- |
| Readiness probe too loose | New Pods receive traffic before being ready | Check health contract and required dependencies |
| Readiness probe too strict | Rollout stalls even though app can serve | Tune probe, timeouts, and startup behavior |
| `maxUnavailable` too high | Serving Pod count drops sharply during rollout | Set limits per replica count and SLO |
| Insufficient capacity for `maxSurge` | New Pods stay Pending, rollout slows | Plan CPU/memory and node quota headroom |
| Assuming rolling update is a percentage canary | Cannot control exact request share to new version | Use gateway/mesh weighted routing or progressive delivery |
| Blue-green lacks capacity | Running both environments overloads the cluster | Calculate peak resources and node capacity ahead of time |
| Switching routes before endpoints are Ready | Requests hit unready backends | Switch only after validation and readiness pass |
| Canary traffic too small or too short | Insufficient samples to catch rare bugs | Choose appropriate sample size and observation window |
| Watching only Pod Ready state | Misses business errors, latency, or dependency issues | Compare SLIs, business metrics, logs, and traces |
| Code rollback with incompatible schema | Old version cannot read new data | Use expand-and-contract and test rollbacks |
| Two controllers editing replicas/routes | State oscillates or gets overwritten | Assign a single owning controller per scale target/route |

## 15. Self-Check Questions

1. How does a Deployment rolling update use old and new ReplicaSets to replace Pods?
2. What do `maxSurge` and `maxUnavailable` control? How are percentages rounded?
3. Why does `ProgressDeadlineExceeded` not automatically roll back a Deployment?
4. How does rolling update differ from canary weighted routing in traffic distribution?
5. How does blue-green use two workload groups and route switching?
6. Why does blue-green typically require higher capacity during transition?
7. Which metrics and observation windows does a canary need to decide whether to promote or abort?
8. Why does a standard Kubernetes Service not provide a 95/5 traffic ratio between two Pod groups?
9. Does Deployment rollback automatically undo database migrations and side effects?
10. How does expand-and-contract preserve compatibility between old and new versions?

Rolling updates replace Pods in batches, blue-green switches traffic between two parallel environments, and canary gradually increases traffic to a new version based on observed results. Kubernetes supplies the primitives to create and maintain workloads; the Service/gateway/mesh layer governs how traffic reaches backends; monitoring and release workflows determine when to proceed or roll back. Combining these three parts properly enables controlled application updates and limits blast radius when a new version fails.
