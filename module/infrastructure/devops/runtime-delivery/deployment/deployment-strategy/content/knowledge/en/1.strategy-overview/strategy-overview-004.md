# Distinguishing Deployment Strategy from CI/CD Pipelines and Orchestrators

A release can **build successfully** and **have all Pods created by Kubernetes**, yet still cause user-facing errors because the transition from the old version to the new version was handled poorly. Three concepts frequently appear in the same release—**CI/CD pipeline**, **deployment strategy**, and **orchestrator**—and each solves a different set of problems. Understanding their boundaries helps choose release methods based on downtime, resources, and risk, while clarifying where to validate and where to roll back.

## Learning Objectives

After this lesson, learners can:

1. Explain the roles of the CI/CD pipeline, deployment strategy, and orchestrator in a release.
2. Compare Recreate, Rolling Update, Blue-Green, and Canary by service interruption, additional resources, risk, and rollback method.
3. Identify what Kubernetes or a cloud platform executes versus what requires a pipeline, release controller, or traffic routing configuration.
4. Design health checks, release observability, data compatibility, and rollback steps before ramping live traffic.

## 1. Three Layers of Responsibility in a Release

Suppose `orders-api` is running `v1` and needs `v2` deployed to production. The dev team has run automated tests and built the container image successfully. These questions remain unanswered:

- Who decides **when** to release, which checks must pass, and whether approval is required?
- Will `v1` and `v2` **run together or replace one another**, and how are users transitioned to `v2`?
- What creates Pods, maintains desired replicas, removes unready Pods from endpoints, and recovers failed Pods?

These three questions correspond to three layers:

| Concept | Core Question | Typical Responsibilities | Examples |
| --- | --- | --- | --- |
| **CI/CD pipeline** | *Through what steps and gates does a release pass?* | Build, test, security scan, store artifacts, deploy to environments, require approvals, invoke release commands, collect results | GitHub Actions, GitLab CI/CD, Jenkins |
| **Deployment strategy** | *How does the new version replace the old one and receive traffic?* | Instance replacement order, traffic ramp speed, spare headroom, stop criteria, rollback direction | Recreate, Rolling Update, Blue-Green, Canary |
| **Orchestrator** | *What maintains the requested infrastructure/runtime state?* | Schedule workloads, create/delete Pods, manage ReplicaSets, watch readiness, self-heal, apply desired state | Kubernetes, cloud container orchestration services |

A pipeline can **invoke** deployment commands, but having a pipeline does not by itself define a strategy. Kubernetes can **execute** a Rolling Update, yet using Kubernetes does not automatically turn every release into a Canary. Strategy is the **decision on how versions and traffic change**; tools are the mechanisms carrying out that decision.

```mermaid
flowchart TD
    A[Commit change] --> B[CI/CD Pipeline]
    B --> C[Build and test]
    C --> D{Release gates met?}
    D -- No --> E[Stop pipeline]
    D -- Yes --> F[Select/configure deployment strategy]
    F --> G[Kubernetes or cloud platform executes]
    G --> H[Pods/instances and traffic routing]
    H --> I[Health checks, metrics, logs, traces]
    I --> J{Criteria met?}
    J -- Yes --> K[Continue or complete release]
    J -- No --> L[Halt traffic ramp and roll back]
```

> **Further distinction:** CI (Continuous Integration) mainly verifies integrated changes; CD can be *Continuous Delivery* (ready to deploy, keeping an approval step) or *Continuous Deployment* (automatically pushing passing changes to production). Both forms of CD can use any suitable deployment strategy.

## 2. Four Common Deployment Strategies

### 2.1. Recreate: Stop Old Version Then Start New Version

With Recreate, the old workload is terminated before the new workload starts serving. Between versions, the service may have no ready instances.

```text
Time       ──────────────────────────────────────────────>
v1        [serving] [stop]
v2                        [starting] [serving]
                    ^ potential service gap
```

- **Pros:** simple, no concurrent two-version execution, avoids conflicts when versions cannot run side-by-side.
- **Trade-offs:** usually causes downtime; outage duration depends on shutdown, startup, and readiness time.
- **Best fit:** dev environments, services accepting maintenance windows, apps unable to run multiple versions concurrently.
- **Rollback:** redeploy old version; restarting can again cause downtime.

### 2.2. Rolling Update: Replace Instances in Batches

Rolling Update gradually scales up new version instances and scales down old ones. When enough replicas stay ready, most traffic continues uninterrupted. Kubernetes `Deployment` supports this strategy directly.

```text
Step 0     [v1] [v1] [v1] [v1]
Step 1     [v1] [v1] [v1] [v1] [v2 ready]
Step 2     [v1] [v1] [v1] [v2] [v2 ready]
...        continues until all are v2
```

- **Pros:** reuses existing infrastructure, additional resources can be bounded; fits stateless multi-replica apps.
- **Trade-offs:** two versions can receive requests simultaneously; bugs appearing only as the new version scales up can still impact users. With few replicas or faulty readiness, interruptions can still occur.
- **Best fit:** most multi-replica HTTP services where the new version is compatible with the old version and shared data schemas.
- **Rollback:** revert to previous Pod template/image, though recreating instances takes time; does not undo written data.

In Kubernetes, `maxSurge` caps Pods above desired replicas during updates; `maxUnavailable` caps Pods allowed unavailable relative to desired count. Setting `maxUnavailable: 0` prioritizes serving capacity, **yet still requires enough resources for new Pods to schedule and readiness probes that reflect real processing ability**.

### 2.3. Blue-Green: Two Environments, Switch Traffic Target

Blue-Green maintains two instance fleets: **Blue** actively serving and **Green** holding the new build. Validate Green first, then update the Service, load balancer, or routing configuration to shift traffic to Green.

```text
Before switch: Users ---> Router ---> Blue (v1)
                                     Green (v2, tested privately)

After switch:  Users ---> Router ---> Green (v2)
                                     Blue (v1, kept for rollback)
```

- **Pros:** test the new version in a production-like environment before switching; quick rollback by flipping traffic target back while Blue stays healthy.
- **Trade-offs:** needs capacity to run nearly two environments concurrently; shifting traffic does not move all open connections instantaneously; incompatible data changes can break switching back to Blue.
- **Best fit:** services needing decisive cutovers, fast recovery requirements, and sufficient resource budgets.
- **Rollback:** point traffic back to Blue and investigate Green; confirm Blue stays compatible with data written by Green.

### 2.4. Canary: Expose a Small Portion of Traffic to the New Version

Canary routes `v2` to a small user group or request ratio, measures live signals, and gradually expands scope. Steps such as **5% → 25% → 50% → 100%** are an illustrative plan; ratios and observation windows must suit request volume and risk.

```text
                   ┌── 95% ──> Stable (v1)
Client -> Router --┤
                   └──  5% ──> Canary (v2)

When metrics pass thresholds: ramp 5% -> 25% -> 50% -> 100%.
If metrics degrade: stop ramping, return traffic to Stable.
```

- **Pros:** limits initial blast radius, observes faults under production load before broad rollout.
- **Trade-offs:** requires reliable routing or user cohorting, versioned metrics, and clear proceed/stop governance. Coexistence typically lasts longer.
- **Best fit:** significant, high-risk changes with enough traffic and monitoring to evaluate early.
- **Rollback:** drop Canary percentage to 0 or shift back to Stable; must also handle data effects and in-flight requests.

**Kubernetes note:** a standard Service selects healthy endpoints via labels and **does not offer a declarative “send 5% of requests to v2” mechanism**. Controlled Canary typically needs weighted Ingress/load balancers, a service mesh, or progressive delivery controllers like Argo Rollouts/Flagger paired with compatible routing. Scaling Pod ratios does not guarantee matching request ratios, especially with keep-alive, session affinity, or uneven Pod loads.

### Quick Selection Table

| Strategy | Expected Downtime | Release Resources | Initial Risk Scope | Rollback Characteristics |
| --- | --- | --- | --- | --- |
| **Recreate** | Usually present | Low, no need for two versions running at once | Entire service during switch | Redeploy old version, may interrupt service |
| **Rolling Update** | Can be near 0 with sufficient replicas/capacity and accurate health checks | Scales up by `maxSurge`, configurable | Grows with number of replaced instances | Roll back rollout, wait for old Pods to be ready |
| **Blue-Green** | Can be near 0 with clean routing switch and ready systems | High, typically runs two environments | Shifts most/all traffic directly at cutover | Switch route back to Blue if compatible |
| **Canary** | Can be near 0 with good routing and capacity | Must maintain Stable and Canary concurrently | Starts small, expands under control | Set Canary share to 0; limits fault exposure |

No strategy guarantees *zero downtime* on its own. Health check quality, open connections, resource headroom, data state, routing components, and rollback capability determine the real outcome.

## 3. How Do Kubernetes and Pipelines Coordinate?

### 3.1. Pipeline Is a Sequence of Steps; Strategy Is How Workloads Change

A release pipeline can be structured logically as:

```text
1. Commit / merge change
2. Run unit tests, integration tests, and security scans
3. Build image, attach immutable identifier (digest), push to registry
4. Deploy to staging and run smoke tests
5. Production release approval (if workflow requires)
6. Trigger chosen strategy: Rolling / Blue-Green / Canary / Recreate
7. Observe health + SLI/SLO + versioned metrics
8. Thresholds met: promote; missed: stop and roll back
9. Record version, approver, timestamp, and outcome
```

Step 6 may invoke the Kubernetes API, Helm, a GitOps controller, or a progressive delivery tool. Steps 7–8 may be orchestrated by the pipeline or a release controller. **A successful `kubectl apply` only proves the API accepted the config; it does not prove the service is healthy or the release meets business criteria.**

### 3.2. Rolling Update Example on Kubernetes

Suppose `orders-api` has 4 replicas serving HTTP on port 8080. This abbreviated config defines the strategy and Pod readiness check:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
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
          image: registry.example.com/orders-api:2.4.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
```

With this configuration, the Deployment controller can create up to 5 Pods (4 desired + 1 surge Pod) and avoids proactively dropping **ready** Pods below 4 under `maxUnavailable: 0` during rolling. This requires capacity for at least a fifth Pod; if resources are insufficient or `v2` fails readiness, the rollout can stall. A Service selecting `app: orders-api` is needed to route to ready endpoints.

A pipeline can update the image and check status:

```bash
kubectl set image deployment/orders-api api=registry.example.com/orders-api:2.4.0
kubectl rollout status deployment/orders-api --timeout=300s
kubectl get pods -l app=orders-api
```

When reverting to the previous revision in Deployment history:

```bash
kubectl rollout undo deployment/orders-api
kubectl rollout status deployment/orders-api --timeout=300s
```

`rollout undo` reverts the Pod template and **does not roll back databases, emitted messages, or external side effects**. Keep previous images/revisions available and test rollback paths in pre-production before an actual incident.

### 3.3. Blue-Green Example: Changing the Service Target

Suppose two Deployments `orders-blue` (`version: blue`) and `orders-green` (`version: green`) both declare `app: orders-api`. The Service currently selects Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
spec:
  selector:
    app: orders-api
    version: blue
  ports:
    - port: 80
      targetPort: 8080
```

After verifying Green independently, change `version: blue` to `version: green` via GitOps/manifests or a controlled command. Kubernetes updates the associated endpoints, though propagation and open connections may leave some requests hitting the old version briefly. Do not delete Blue immediately: keep it long enough to evaluate `v2` and preserve a fallback path. Ensure the Service does not accidentally match both versions when a full fleet switch is intended.

### 3.4. Canary Example: Separating Routing and Release Decisions

A Canary release typically requires at least three elements:

1. **Stable workload** and **Canary workload** able to run together and access compatible data.
2. **Traffic router** splitting by request ratio or user cohort; exact configuration depends on Ingress, cloud load balancer, or service mesh.
3. **Analysis/approval gate** tracking error rates, latency, and business metrics per version before increasing traffic.

Example release policy (pseudocode, **not a directly applyable Kubernetes manifest**):

```text
route canary=5%
observe 10 minutes
if error_rate_canary > agreed_threshold or p95_latency_regresses:
    route canary=0%
    stop_release
else:
    route canary=25%
    observe_again
    ...
    route canary=100%
```

Thresholds and durations above are illustrative: reliable conclusions require sufficient request volume, isolated Stable/Canary telemetry, and handling of sparse data. Very low traffic can make a 10-minute window insufficient to surface issues.

## 4. Ensuring Safety: Health Checks, Data, and Rollback

### 4.1. Health Checks Are More Than Just Running Pods

- **Startup probe**: gives slow-starting apps time; when configured, prevents liveness/readiness from firing prematurely.
- **Readiness probe**: indicates whether a Pod can receive traffic via a Service; should check the minimal conditions needed to serve requests.
- **Liveness probe**: detects wedged apps needing restart; overly sensitive settings can cause restart loops.
- **Post-release observability**: track HTTP 5xx rate, timeouts, p95/p99 latency, CPU/memory usage, logs/traces, dependency health, and business KPIs like order creation success rate.

A `Ready` Pod is an important precondition, yet it cannot prove every business flow works. For instance, `/ready` may return `200` while the order creation API fails due to an incompatible migration. Smoke-test key paths and separate `v1`/`v2` metrics when evaluating Canary.

### 4.2. Data Compatibility While Two Versions Coexist

Rolling Update, Blue-Green, and Canary can cause `v1` and `v2` to access the same database concurrently. If `v2` immediately renames or drops a column read by `v1`, a rollback can break the old version even after infrastructure reverts.

A safe pattern is **expand → migrate → contract**:

1. **Expand:** add new columns/tables or structures in a way `v1` still runs; keep old fields.
2. **Migrate:** deploy `v2` capable of reading both old and new data; backfill/convert records, verify readers/writers; temporarily support both formats where needed.
3. **Contract:** drop old structures only after all relevant instances and consumers move to the new data contract, the rollback window ends, and data is verified.

Beyond databases, verify compatibility of message queues, event schemas, cache keys, sessions/tokens, and APIs serving legacy clients. Irreversible data updates need a dedicated recovery plan; application rollback alone may not suffice.

### 4.3. Designing Rollback Before Releasing

| Strategy | Signals to Stop | Typical Rollback Action | Conditions to Confirm |
| --- | --- | --- | --- |
| Recreate | New version fails to become Ready or fails smoke tests | Redeploy old version | Old image/config still valid; extra downtime accepted |
| Rolling Update | Readiness fails, 5xx rises, p95 degrades | `kubectl rollout undo` or revert image/manifest | Revision retained; capacity sufficient; schema compatible |
| Blue-Green | Green fails after cutover | Switch router/Service back to Blue | Blue remains healthy; data paths and connections still compatible |
| Canary | Canary metrics breach thresholds or KPIs drop | Set Canary weight to 0, keep Stable | Routing actually reduces traffic; Stable version remains safe |

Rollback needs an **accountable owner or controller**, rehearsed procedures, verified observability data, and clear criteria before retrying a release. Some defects surface late after 100% traffic shifts, so keep monitoring after promotion and plan for what happens after the fast rollback window closes.

## 5. Choosing a Strategy Based on Operational Requirements

Do not pick a strategy based on the name of a tool you happen to use. Before deciding, answer:

1. **Downtime:** does the service tolerate maintenance windows? Are there multiple replicas and open-connection requirements?
2. **Resources:** does the cluster have CPU/memory for an extra Pod, a full Green fleet, or Stable plus Canary?
3. **Risk:** is a failure affecting all users acceptable? Must the new version be limited to 1–5% traffic first?
4. **Observability:** do you have per-version metrics, stop thresholds, enough traffic to evaluate, and an accountable decision maker?
5. **Data:** can both versions read/write concurrently? Do migrations follow a backward-compatible path?
6. **Recovery:** how long does reverting take, must data/queues be rolled back separately, and has the procedure been rehearsed?

Selection examples:

| Context | Consider First | Why |
| --- | --- | --- |
| Low-traffic internal tool with maintenance hours | Recreate | Simple; downtime is already accepted |
| Multi-replica stateless API needing continuous releases with tight resources | Rolling Update | Replaces in batches, tuning `maxSurge` and `maxUnavailable` |
| Transaction service needing full new environment validation and fast switchback | Blue-Green | Runs two parallel environments for target switching and fallback |
| Pricing algorithm change with high business risk and ample traffic to compare | Canary | Exposes change to a subset of users, ramps as criteria pass |

**One product can use multiple strategies**: Rolling Update for most services, Blue-Green for systems requiring clean cutovers, Canary for sensitive changes. A pipeline can support multiple strategies on the same orchestration platform.

## 6. Practice Separating the Three Layers

### Exercise A — Identify the Accountable Layer

Classify each action as **P** (CI/CD pipeline), **S** (deployment strategy), or **O** (orchestrator). A real action may combine layers; pick the most direct governing layer.

1. Run unit tests, scan dependencies, and publish an image after merge.
2. Decide to send only 5% of requests to `v2` initially.
3. Create a replacement Pod when one crashes to restore desired replicas.
4. Rule not to ramp to 25% if Canary 5xx exceeds the threshold.
5. Update EndpointSlices as new Pods pass readiness and old Pods terminate.
6. Require an owner's approval before invoking production deployment commands.

**Suggested answers:** 1–P; 2–S (executed by traffic router); 3–O; 4–S (pipeline or analysis controller may automate enforcing the threshold); 5–O; 6–P. Item 4 shows the boundary between *release policy* and *the tool enforcing it*.

### Exercise B — Design a Release for `orders-api`

**Requirements:** 4-replica API, no service interruption allowed during deploy; cluster only has spare resources for 1 extra Pod. `v1` and `v2` read/write the same database. The team has 5xx and p95 dashboards but no traffic router supporting exact weights yet.

**Initial proposal:** use Rolling Update with `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`, readiness probes, and monitor metrics after each instance replacement. Confirm the extra Pod can be scheduled and the schema is compatible with both versions before releasing. If the system strictly requires *zero lost requests*, add real tests for connections, load balancer behavior, shutdown/draining, and load; Deployment settings alone cannot guarantee that.

**Follow-up question:** if business risk rises and you truly need to isolate 5% traffic, what must be added? → Add weighted routing or a compatible Canary controller, version-separated metrics, and promote/rollback rules. Simply scaling replica counts does not guarantee exact request percentages.

## 7. Misconceptions to Avoid

| Misconception | Accurate Understanding |
| --- | --- |
| “A green pipeline means a bug-free release.” | Pipelines verify configured checks; production health and behavior must still be monitored. |
| “Using Kubernetes gives you Canary.” | Kubernetes manages workloads; controlled Canary needs extra routing/release orchestration. |
| “Rolling Update always has zero downtime.” | Depends on replicas, capacity, readiness, connections, and app compatibility. |
| “Blue-Green rollback is just switching the Service, done.” | Traffic target switching can be fast, yet schemas/data, open connections, and system state must still be compatible. |
| “Pod Ready means business KPIs pass.” | Readiness only signals ability to take requests, not end-to-end business checks and live metrics. |
| “Image rollback also rolls back the database.” | Workload rollback does not revert migrations or external side effects. |

## Takeaways

- **CI/CD pipeline** defines the steps and gates bringing changes to production.
- **Deployment strategy** defines how old/new versions are replaced, receive traffic, and revert.
- **Orchestrator** keeps workloads running in the desired state and supplies execution primitives.
- Choose Recreate, Rolling Update, Blue-Green, or Canary using real constraints around **downtime, resource capacity, blast radius, observability, and rollback capability**. Evaluate **data compatibility** before selecting any strategy where two versions run together.
