# Separating Orchestration Mechanisms from Advanced Release Strategies

When updating an application on Kubernetes, a Deployment can create a new ReplicaSet, replace old Pods, and maintain the declared replica count. That is the workload orchestration mechanism. Yet creating new Pods does not answer the critical questions of a release: which users receive the new version, how much traffic shifts over, what conditions allow proceeding, and when to halt or roll back.

These two sets of responsibilities are related but distinct. **Orchestration mechanisms** maintain and transition workload state inside the cluster. **Release strategies** govern how a new version reaches users, risk exposure levels, how results are evaluated, and the criteria to promote or roll back. Kubernetes provides several foundational update mechanisms; advanced strategies such as blue-green, canary, and progressive delivery typically require additional routing configuration, analysis tooling, or a release controller.

In the **DevOps Orchestration Fundamentals** module, learners explore desired state, scheduling, discovery, workload lifecycles, self-healing, and rollouts. This lesson focuses on separating orchestration mechanisms from advanced release strategies so you assign the right component to each responsibility and avoid expecting a single Deployment to handle every step of a release pipeline.

## Learning Objectives

After completing this lesson, learners can:

- Distinguish workload orchestration from release strategies and traffic management.
- Explain how Deployments, ReplicaSets, Pod readiness, and Services coordinate during application updates.
- Compare `RollingUpdate` and `Recreate` in Deployments.
- Describe how blue-green, canary, and progressive delivery control exposure to a new version.
- Recognize when an ingress, gateway, service mesh, or progressive delivery controller is required.
- Design observation, promote, abort, and rollback criteria matched to release risk.
- Identify rollback limitations when data or dependencies change.

## 1. Two Layers of Responsibility in an Update

A release usually poses two separate questions:

1. **How is the workload changed and maintained?** This is Kubernetes orchestration responsibility: creating Pods, placing Pods on nodes, starting containers, checking readiness, maintaining replicas, and managing lifecycles.
2. **How is the new version delivered to users?** This is release strategy responsibility: replacing all at once or incrementally, at what traffic ratio, which metrics to measure, how long to wait, and under what conditions to proceed or revert.

| Aspect | Workload Orchestration | Release Strategy |
|---|---|---|
| Goal | Drive workload to desired state | Reduce risk when exposing users to a new version |
| Primary objects | Deployment, ReplicaSet, Pod, Service, scheduler, kubelet | Stable/canary versions, traffic routes, release gates, analysis |
| Question | Are enough Pods running and Ready? | How many users get the new version and are outcomes healthy? |
| Actions | Create/delete Pods, scheduling, restarts, endpoint updates | Shift traffic, pause, promote, abort, roll back |
| Signals | Replica counts, conditions, Pod status, readiness | Error rates, latency, business metrics, synthetic checks |
| Common tools | Kubernetes controllers and API resources | CI/CD, gateway/mesh, rollout controllers, analysis tooling |

The two layers work together. A canary strategy may request a set of new-version Pods; Kubernetes remains responsible for running and maintaining those Pods. Conversely, a Deployment can finish a `RollingUpdate` while the release still fails if business errors rise or users cannot complete transactions.

## 2. What Does Kubernetes Orchestration Manage?

Kubernetes operates on a declarative model. Operators describe desired state in resources; controllers observe actual state and reconcile the two toward convergence.

For a Deployment, the core components are:

- **Deployment controller:** manages rollouts and ReplicaSets corresponding to Pod templates.
- **ReplicaSet controller:** maintains the Pod count matching desired replicas.
- **Scheduler:** picks suitable nodes for unscheduled Pods.
- **Kubelet and container runtime:** prepare Pods, mount volumes, and run containers on nodes.
- **Probes:** determine whether the application has started, is ready for traffic, or needs restarting.
- **Service and EndpointSlice:** provide stable addresses and endpoint lists for internal traffic.

When a Deployment's Pod template changes, the Deployment controller creates a new ReplicaSet and adjusts Pod counts between old and new ReplicaSets according to the update strategy. Readiness is a key signal indicating when new Pods can participate in serving.

Orchestration executes state transitions and keeps workloads healthy. It does not inherently know whether a business transaction succeeded, nor decide whether 5% or 50% of users should see a new version.

## 3. Built-In Deployment Update Mechanisms

Deployments support two primary update strategies:

| Strategy | How It Works | Characteristics |
|---|---|---|
| RollingUpdate | Creates new Pods and gradually scales down old Pods within surge/unavailable limits | Can maintain partial serving capacity during updates |
| Recreate | Deletes old Pods first, then creates new Pods | Introduces an outage window; fits when two versions cannot run simultaneously |

### RollingUpdate

`RollingUpdate` is the default Deployment strategy. Two key parameters:

- **maxSurge:** the number of Pods above desired replicas allowed to exist during an update.
- **maxUnavailable:** the maximum number of Pods allowed to be unavailable during an update.

For example, a Deployment with four replicas, `maxSurge` 1, and `maxUnavailable` 1 can create one extra new Pod, wait for it to become Available, then remove one old Pod. This continues until all replicas run the new Pod template.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  minReadySeconds: 10
  progressDeadlineSeconds: 600
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
        version: v2
    spec:
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
~~~

`minReadySeconds` requires a Pod to stay Ready for the specified duration before counting as Available. It avoids treating a briefly Ready Pod as stable. `progressDeadlineSeconds` sets a deadline for the Deployment to report a stalled rollout; it does not automatically roll back the version.

With percentages, Kubernetes rounds `maxSurge` up and `maxUnavailable` down. For instance, on a single-replica Deployment with the default 25%, `maxSurge` can become one Pod while `maxUnavailable` becomes zero. This allows creating a new Pod before deleting the old one.

`RollingUpdate` controls old/new Pod counts during replacement. It is not a user-percentage traffic canary. Once new Pods become Ready and enter Service endpoints, traffic distributes per Service/dataplane rules; Deployments have no field to route exactly 5% of requests to the new version.

### Recreate

With `Recreate`, the controller deletes old-version Pods before creating new Pods. This creates downtime while avoiding running two versions at once. It fits when versions are incompatible due to resource locks, file formats, or internal protocols.

`Recreate` is not blue-green. Blue-green maintains two separate environments to validate and shift traffic between them; `Recreate` replaces the workload sequentially by deleting then creating.

## 4. Readiness, Services, and EndpointSlices During Updates

A readiness probe indicates whether a container is eligible to receive traffic. When a container is not Ready, the Pod is normally not treated as a ready endpoint for the Service. EndpointSlices reflect the addresses and statuses used by the dataplane.

Basic update flow:

~~~mermaid
flowchart TD
    A[Update Pod template] --> B[Deployment creates new ReplicaSet]
    B --> C[ReplicaSet creates new Pods]
    C --> D[Scheduler selects nodes]
    D --> E[Kubelet starts containers]
    E --> F[Readiness probe]
    F -->|Not Ready| G[Pod ineligible to serve]
    G --> F
    F -->|Ready| H[EndpointSlice updates endpoints]
    H --> I[Service dataplane can send requests to Pod]
    I --> J[Deployment continues replacing old Pods per strategy]
~~~

Readiness only checks conditions defined by the application. An overly shallow readiness endpoint can pass while real transactions fail. Conversely, tying readiness to every external service can drop all Pods from the Service during an upstream dependency blip. Design readiness around serving ability and pair it with application-level metrics/monitoring.

Service selectors must also be designed carefully. If a Service selects all Pods labeled `app: catalog`, Pods across multiple versions sharing that label can become endpoints simultaneously. This is standard for rolling updates shifting endpoints gradually; it does not create precise traffic ratios across versions.

## 5. Release Strategies Govern Exposure Levels

Release strategies define how a new version enters production. Common strategies include:

- **Rolling update:** gradually replaces old Pods with new Pods within Deployment bounds.
- **Blue-green:** runs two environments or workload groups separately, validates the new group, and switches traffic.
- **Canary:** sends a small share of traffic to the new version, observes results, and gradually ramps up if criteria pass.
- **Progressive delivery:** automates staged exposure increases combined with metric analysis, pauses, approvals, promotion, or aborts.

These strategies all use Deployments, Services, and Pods underneath. The difference lies in how traffic is steered and how release decisions are made.

## 6. Blue-Green: Maintaining Two Environments and Switching the Entry Point

Blue-green maintains two workload groups:

- **Blue:** the version currently serving users.
- **Green:** the new version deployed in parallel for verification.

Once Green passes validation, traffic entry points switch from Blue to Green. If errors are detected, traffic can switch back to Blue while Blue remains running.

~~~mermaid
flowchart TD
    U[Client traffic] --> R{Service / Gateway route}
    R -->|Before switch| B[Blue: version v1]
    R -.->|Not yet receiving traffic| G[Green: version v2]
    G --> T[Smoke tests and validation]
    T --> P{Meets criteria?}
    P -->|Yes| S[Switch route to Green]
    P -->|No| X[Keep Blue, fix or tear down Green]
    S --> G
~~~

Two Deployments and two Services can be deployed:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
  namespace: shop
spec:
  selector:
    app: catalog
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-preview
  namespace: shop
spec:
  selector:
    app: catalog
    track: preview
  ports:
    - name: http
      port: 80
      targetPort: 8080
~~~

The Blue Deployment carries `track: stable`; the Green Deployment carries `track: preview`. A Gateway or Ingress can point to the `stable` Service first, then switch its backend to `preview` once approved.

When switching by editing a single Service's selector, ensure the selector matches only one Pod group at a time. Selector updates propagate to endpoints asynchronously; do not assume all dataplane nodes switch at the exact same instant.

### Advantages and Limitations

- Allows validating the new version in a production-like environment before shifting traffic.
- Traffic rollback is relatively fast while Blue remains intact and data remains compatible.
- Requires capacity to run two environments concurrently—potentially nearly double application resources.
- Must manage sessions, caches, background workers, and scheduled jobs so both versions do not trigger conflicting side effects.
- Switching traffic does not automatically roll back database schemas or data written by Green.

## 7. Canary: Increasing Traffic Step by Step

Canary starts with a small fraction of traffic hitting the new version. If metrics and tests stay within bounds, traffic share increases; otherwise, traffic halts or returns to the stable version.

Example steps:

| Stage | Traffic to Canary | Condition to Proceed |
|---|---:|---|
| Start | 5% | Pods Ready, smoke tests pass |
| Expansion 1 | 10% | Error rate and latency within bounds |
| Expansion 2 | 25% | No regressions in business metrics |
| Expansion 3 | 50% | Dependencies and capacity stable |
| Complete | 100% | SLOs met throughout observation window |

Percentages are illustrative. Step sizes, observation windows, and error thresholds must reflect traffic volume, metric sensitivity, and change risk.

Canary requires a component capable of controlling traffic by weight or matching rules, such as a weighted-routing ingress controller, gateway, or service mesh. A progressive delivery controller can coordinate workload creation, route updates, analysis execution, and decision gates.

Merely scaling up canary Pods while sharing one Service across all Pods does not guarantee exact request ratios. Services distribute connections across endpoints; actual request percentages can skew due to connection reuse, session affinity, uneven load, and dataplane balancing. Controlling exact traffic percentages requires a traffic manager with weighted routing or a verified splitting mechanism.

### Canary Is More Than Checking Pod Ready

Before each traffic increase, verify:

- Canary error rates and p95/p99 latency vs. stable.
- Request success rates by endpoint and user cohort.
- CPU, memory, throttling, and restarts.
- Database connections, query latency, and transaction errors.
- Queue lag, retries, and side effects.
- Business metrics such as checkout completion or payment success rate.

If canary receives low traffic, metrics may lack statistical significance. Choose appropriate analysis windows and minimum request counts.

## 8. Progressive Delivery: Automating Promote or Abort Decisions

Progressive delivery extends canary/blue-green by coupling release stages with metric analysis and controlled gating. A pipeline or rollout controller can:

1. Create the new-version workload.
2. Wait for Ready Pods and run smoke tests.
3. Shift a small traffic share.
4. Collect metrics over an analysis window.
5. Compare against thresholds or baselines.
6. Automatically advance, pause for approval, or abort.
7. Ramp traffic to 100% if all stages pass.

Tools like Argo Rollouts or Flagger add canary/blue-green workflows and integrate with traffic routers and metric providers. They are add-on components for Kubernetes, not built-in traffic-percentage features of the Deployment controller.

### Separating Decisions from Execution

A well-designed release separates responsibilities clearly:

- Rollout controller manages version state and progression.
- Gateway/service mesh/Ingress handles traffic routing.
- Metrics/analysis provider supplies quality evidence.
- Pipeline or approval workflow authorizes continuing or halting.
- Kubernetes continues managing Pods, scheduling, readiness, and self-healing.

This separation keeps each layer focused and independently observable when a release fails.

## 9. Rollback: Within What Scope Can You Revert?

With a Deployment, you can view rollout history and revert to a prior revision:

~~~bash
kubectl rollout history deployment/catalog -n shop
kubectl rollout history deployment/catalog --revision=3 -n shop
kubectl rollout undo deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop
~~~

Deployment rollback restores the Pod template from an earlier revision. The controller then creates or adjusts ReplicaSets to bring the workload back to that configuration. Revision history depends on `revisionHistoryLimit`; if old revisions were pruned, `undo` cannot revert to them.

Workload rollback does not automatically reverse accompanying changes:

- Database schema migrations may be incompatible with the old binary.
- Data written in a new format does not automatically convert back.
- Queued messages may already be published under a new schema.
- ConfigMaps, Secrets, IAM policies, network rules, or external resources may have changed independently.
- Background jobs or scheduled tasks may have produced side effects.

Design backward/forward compatibility accordingly. A common database pattern is expand-and-contract:

1. Add new schemas or fields that the old version can still read.
2. Release an application able to read/write compatibly.
3. Gradually shift traffic and verify data.
4. Remove old schemas only after no old versions or clients remain using them.

In blue-green/canary, rollback typically begins by routing traffic back to stable. Only afterward decide whether to scale down the faulty version or keep it for investigation. Do not wipe all evidence immediately if root-cause analysis is needed.

## 10. Choosing the Right Mechanism for Release Goals

| Goal | Appropriate Mechanism | Additional Components Potentially Needed |
|---|---|---|
| Replace Pods gradually while keeping capacity | Deployment `RollingUpdate` | Readiness probes, capacity headroom |
| Never run two versions simultaneously | Deployment `Recreate` | Downtime plan |
| Verify new version before shifting all traffic | Blue-green | Two workload groups, route switch, smoke tests |
| Let a small user fraction test the new version | Canary | Weighted routing, metric analysis |
| Ramp traffic in stages and auto-halt on errors | Progressive delivery | Rollout controller, metrics provider, traffic manager |
| Revert Pod template to an earlier revision | Deployment rollback | Data/config compatibility and dependency rollback procedures |

Not every service requires canary or blue-green. `RollingUpdate` often suffices for stateless services with solid readiness probes, backward compatibility, and low change risk. Advanced strategies fit better when failure impact is high, validation on a small user slice is required, or metric-driven gating under live traffic is needed.

## 11. Example Controlled Release Workflow

Suppose the Catalog service runs `v1` and needs to release `v2`. A workflow may include:

1. **Build and test artifact:** produce an immutable image, store its digest, and run security checks.
2. **Verify compatibility:** confirm schemas, APIs, and message formats can coexist during transition.
3. **Deploy new workload:** create `v2` Pods via Deployment or rollout controller.
4. **Verify orchestration:** Pods schedule, containers start, startup/readiness pass, and no volume/network errors occur.
5. **Internal verification:** run smoke tests via preview Service or test endpoint.
6. **Limited traffic exposure:** shift 5% of requests to `v2` if using canary, or keep live traffic on `v1` while testing blue-green.
7. **Analyze:** compare error rates, latency, saturation, and business metrics between `v1` and `v2`.
8. **Decide:** increase traffic share, pause for human approval, or abort.
9. **Finalize:** shift 100% traffic to `v2`, confirm SLOs, and keep rollback readiness for a defined period.
10. **Clean up old version:** scale down `v1` only after confirming sessions, jobs, and side effects have cleared.

This workflow uses orchestration to run versions while the release strategy controls exposure order and evidence-based decisions.

## 12. Diagnosing Stalled Rollouts or Releases

| Symptom | Layer to Inspect | Possible Cause |
|---|---|---|
| Deployment rollout stalled | Orchestration | New Pods `Pending`, `ImagePullBackOff`, probe failures, insufficient capacity |
| New Pods Ready yet receiving no traffic | Routing/discovery | Service selector, EndpointSlice, ingress/gateway route |
| Canary traffic ratio inaccurate | Traffic management | Weighted route not applied, session affinity, or connection reuse |
| Blue-green switched yet users see v1 | Routing/cache | Gateway not updated, DNS/caching, multiple route entries |
| Canary metrics lack samples | Analysis | Traffic too low, window too short, or metric pipeline lag |
| Canary has errors yet still promotes | Release gate | Wrong thresholds, unrepresentative metrics, or missing automation guardrails |
| Rollback succeeded yet app still fails | Data/dependency | Incompatible schema migration, config, messages, or side effects |
| Old Pods remain running post-rollout | Orchestration/rollout | Rollout incomplete, old replicas still needed, or blocked controller |

Orchestration inspection commands:

~~~bash
kubectl get deployment catalog -n shop
kubectl rollout status deployment/catalog -n shop
kubectl rollout history deployment/catalog -n shop
kubectl get replicasets -n shop -l app=catalog
kubectl get pods -n shop -l app=catalog -o wide
kubectl describe pod <pod-name> -n shop
kubectl get endpointslice -n shop -l kubernetes.io/service-name=catalog
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

These commands do not replace inspecting weighted routes, gateways, service meshes, or metric analyses. Inspect the exact layer responsible rather than looking solely at Deployment status.

## 13. Common Design Mistakes

**Treating RollingUpdate as Canary.** `RollingUpdate` replaces Pods within surge/unavailable bounds; it does not control request percentages to the new version. Canary requires routing or traffic-splitting mechanisms.

**Sharing one Service selector across two versions and expecting exact ratios.** A Service can include both Pod groups in its endpoints without guaranteeing target request percentages. Use weighted routing when controlled ratios are needed.

**Equating Recreate with Blue-Green.** `Recreate` deletes old Pods before creating new ones; blue-green keeps two environment groups to test and shift traffic.

**Checking only Pod Ready before promoting.** Readiness does not prove business metrics, dependencies, and user experience meet standards. Analysis and synthetic checks are required.

**Relying solely on `undo` for rollback.** Deployment rollback does not revert schemas, data, queues, credentials, or external system state. Compatibility and data recovery plans are mandatory.

**Cleaning up old versions too early.** Deleting stable right after switchover destroys the rollback path or interrupts remaining sessions and jobs.

**Letting two versions run uncontrolled background workers.** This can cause duplicate processing or double side effects. Use leader election, queue ownership, or explicit work partitioning.

**Omitting surge/blue-green capacity planning.** New Pods can stay `Pending` if the cluster lacks resources to run alongside the old version. Plan capacity headroom ahead of time.

## 14. Operational Principles

- **Separate responsibilities:** Kubernetes orchestration manages workloads; release strategies govern how versions reach users.
- **Choose suitable update strategies:** `RollingUpdate` for gradual replacement; `Recreate` when coexistence is impossible.
- **Use readiness meaningfully:** admit Pods to endpoints only when they can serve per the application contract.
- **Use a traffic manager for canary:** do not infer request ratios from replica counts without verifying the dataplane.
- **Preserve rollback paths:** keep stable versions available and control when old resources are cleaned up.
- **Gate releases with metrics:** compare error rates, latency, saturation, and business outcomes before promoting.
- **Design data compatibility:** schemas, messages, and APIs must support coexisting versions.
- **Size capacity for releases:** reserve headroom for `maxSurge`, blue-green, and new node provisioning.
- **Inspect layer by layer:** Pod/ReplicaSet, Service/EndpointSlice, gateway/mesh, dependencies, and metrics.

Orchestration ensures workloads are created, updated, and maintained in desired state. Release strategies dictate how new versions are exposed, when traffic shifts, and what evidence authorizes progression. Clearly separating these two layers helps pick the right tools: Deployments for Pod lifecycles, Services for discovery, traffic managers for weighted routing, and release controllers for controlled canary or blue-green workflows.
