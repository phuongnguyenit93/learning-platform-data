# Prerequisites and Learning Path for Choosing a Deployment Strategy

## 1. The Problem to Solve

In systems running on Kubernetes or cloud platforms, deploying a new version is more than swapping a container image. Operations must also decide **when the new version starts taking traffic, how many users are affected if a fault occurs, how much extra capacity is needed, and how to revert to the old version**.

This lesson in the **Strategy Overview** chapter provides a learning roadmap for selecting and practicing four strategies: **Recreate, Rolling Update, Blue-Green, and Canary**. The focus is the trade-off among **downtime**, **resources**, and **risk level**, followed by validating the choice via traffic shifting, health checks, release observability, data compatibility, and rollback.

After this lesson, learners should be able to:

1. List technical and operational prerequisites to prepare before deployment.
2. Explain why the same application may suit different strategies depending on SLOs, resources, and traffic orchestration capabilities.
3. Practice all four strategies sequentially in a test environment capable of measuring errors, latency, and downtime duration.
4. Write a release and rollback plan with **proceed, pause, or abort** criteria grounded in measured data.

**Distinction:** *deployment* places a new version into a runtime environment; *release* gives users access to a new feature; *traffic shifting* adjusts traffic across versions. These three activities can happen at different times. For instance, Blue-Green can deploy the green build without shifting traffic yet; Canary can send just 5% traffic to the new version.

## 2. Prerequisites

### 2.1. Foundational Knowledge Required

| Knowledge Area | What to Understand Before Learning Strategies | Self-Check |
|---|---|---|
| Release process | Image/tag or digest, reusable artifacts, per-environment config, CI/CD | Identify the exact running version and redeploy the prior version |
| Kubernetes basics | Pod, Deployment, ReplicaSet, Service, selector, Ingress/Gateway, namespace | Trace the path from client to Pod through Service and routing components |
| Availability & capacity | Replicas, resource requests/limits, quotas, autoscaling, SLOs, tolerated outage | Estimate whether the cluster has room for extra Pods during updates |
| Health checks | Startup, readiness, and liveness probes; termination signal handling and in-flight requests | Prove unready Pods receive no new traffic via Service |
| System observability | Logs, metrics, traces, dashboards, alerts, release version labels | Compare error rate, latency, and saturation between old and new versions |
| Data & dependencies | Database migrations, API/event contracts, sessions, caches, queues | Explain how two versions safely access a shared schema concurrently |
| Incident response | Image/Deployment rollback, route switching, recovery testing | Write rollback commands and steps to confirm service stability |

Beginners can practice on a lab Kubernetes cluster or equivalent cloud setup. **No production system is required**, though you need permissions to create/edit Deployments and Services in a dedicated namespace, a demo app with health endpoints, a request generator, and a way to record error counts or latency.

### 2.2. Six Mandatory Questions Before Every Release

**(1) Downtime limits.** Is scheduled interruption tolerated? If not, client paths to healthy replicas must stay intact throughout the swap. SLOs are measurable targets; a setup called “zero downtime” does not automatically ensure every request succeeds.

**(2) Spare capacity.** When keeping the old version while starting the new one concurrently, are CPU, RAM, nodes, quotas, and connection limits sufficient? Rolling Update usually needs some extra headroom; Blue-Green may need nearly double the app tier during cutover; Canary needs capacity for both stable and canary groups.

**(3) Traffic orchestration capability.** Can the system switch a Service selector or load balancer backend? Does it support splitting weights by percentage, cookie, header, or user? **Default Kubernetes Deployment only manages Pod lifecycles**; precise percentage splitting for Canary typically requires an Ingress/controller, Gateway API, service mesh, or load balancer supporting weighted routing.

**(4) Health signal quality.** Readiness must reflect true request-serving ability, not merely an alive process. Startup probes prevent premature checks during app boot; liveness probes detect wedged processes, not replace readiness. Graceful shutdown and draining of in-flight connections must be supported.

**(5) Observability and stop criteria.** You must identify version, error rate, latency (e.g., p95), traffic volume, resource usage, and affected business metrics. Alert thresholds must be agreed before shifting traffic; do not conclude Canary is safe from a few successful requests.

**(6) Compatibility and fallback path.** Can old and new versions safely share data reads/writes, API calls, and event handling? Are old container images still pullable? Reverting code **does not equate** to reversing committed transactions, applied migrations, or emitted messages.

### 2.3. Pre-Lab Checklist

- [ ] Lab namespace available with kubectl or equivalent cloud CLI access.
- [ ] Two images/versions distinguishable in responses and logs, ideally referenced by digest or immutable tag.
- [ ] At least one app access path and a continuous request generator to expose errors during transitions.
- [ ] Readiness probe genuinely checking ability to serve requests; shutdown and connection-draining plan defined.
- [ ] Dashboard or script measuring request success/failure, p95 latency, and Ready Pod count.
- [ ] Command to restore the old version, defined stop thresholds, and designated decision owner.
- [ ] Test data scenario to verify behavior when two versions run side by side.

If **readiness, observability, and rollback** items are not complete, finish them before practicing Blue-Green or Canary; if traffic splitting is unavailable, you can still learn Recreate, Rolling Update, and Blue-Green via Service selectors.

## 3. Trade-Off Map Across the Four Strategies

| Strategy | Expected Downtime | Concurrent Resources | Impact When New Version Fails | Key Conditions and Rollback |
|---|---|---|---|---|
| **Recreate** | Often has downtime: stops old version before starting new | Low, usually no need to maintain both versions | Entire service when cutting to new version | Easy to reason about, suits accepted downtime or non-coexisting versions; rollback must restart old version and may disrupt again |
| **Rolling Update** | Can be near zero with sufficient replicas, capacity, readiness, and drain | Increases by surge setting during update | Grows with new Pod count; two versions coexist temporarily | Built into Deployment; uses rollout history/undo, but requires mixed-version compatibility |
| **Blue-Green** | Can switch very fast, though not guaranteed interruption-free for all connections | Two environments/version fleets coexist, often heavy resource usage | One route switch can affect most or all users | Requires pre-tested green fleet and route-switching mechanism; fast switchback to blue while blue stays healthy and data-compatible |
| **Canary** | Can be near zero while stable route keeps serving | Adds partial capacity for canary, growing with allocated share | Starts on small traffic slice, expands if criteria pass | Needs traffic orchestration and versioned telemetry; rollback prioritizes draining traffic off canary |

Cells in this table describe **typical characteristics, not absolute promises**. Actual downtime still depends on startup time, long-lived connections, DNS/caches, sessions, dependencies, and capacity. Blue-Green shrinks cutover duration yet creates a large “all-at-once” risk jump; Canary reduces initial exposure yet demands stronger measurement and decision tooling.

### 3.1. Step-by-Step Decision Sequence

1. **Establish hard constraints:** max tolerated downtime, expected RTO, available capacity, risk-control needs, and data changes.
2. **Eliminate infeasible strategies:** cannot run two versions concurrently → skip Blue-Green; lack weighted routing and per-version metrics → not ready for controlled Canary.
3. **Choose risk-reduction level:** if downtime is acceptable and simplicity wins, consider Recreate; if service must stay up with modest extra capacity, prioritize Rolling Update; if a pre-tested environment and fast switchover fit, consider Blue-Green; if gradual exposure and solid evaluation data are needed, consider Canary.
4. **Verify compatibility:** every coexisting or fallback version must work with current schemas/APIs/events; otherwise split migrations into compatible phases.
5. **Design stop gates and rollback before releasing:** define minimum sample/observation windows, error thresholds, decision owner, and recovery commands.
6. **Rehearse in production-like environments:** inject intentional faults, measure disruption and recovery time, and only then approve the strategy.

~~~mermaid
flowchart TD
    A["Downtime, capacity, data, and rollback clear?"] -->|No| P["Complete prerequisites"]
    A -->|Yes| B{"Controlled downtime allowed?"}
    B -->|"Yes, prefer simplicity"| R["Consider Recreate"]
    B -->|No| C{"Cross-version routing available?"}
    C -->|"No weighted splitting"| U["Consider Rolling Update"]
    C -->|"Yes"| D{"Need small-group trial and strong signals?"}
    D -->|Yes| K["Consider Canary"]
    D -->|"No, prefer full-group route switch"| G["Consider Blue-Green"]
    R --> V["Validate health, data, load, and rollback"]
    U --> V
    K --> V
    G --> V
~~~

This flowchart is a starting point for asking questions, **not a substitute for feasibility testing**. For example, Rolling Update still needs adequate replicas and readiness to limit downtime; Blue-Green still needs health checks, observability, and compatible data.

## 4. Progressive Hands-On Learning Path

Use the **same demo application** across every stage so comparisons stay meaningful. For example, a **catalog** service with two versions: v1 returns version info in its response, while v2 adds a data field or changes processing logic. Clients send steady load; each deployment records failed requests, p95 latency, Ready Pod counts, recovery time, and resource usage.

| Stage | Learning Objective | Deliverable | Advancement Criteria |
|---|---|---|---|
| **0. Baseline** | Identify request path, probes, capacity, SLOs, and rollback conditions | Traffic diagram, baseline table, fault scenarios | Can read v1-specific metrics; can restore v1 |
| **1. Recreate** | Observe the gap between stopping old and Ready new | Downtime timestamp logs, failed-request measurements | Explains why errors occurred and how recovery worked |
| **2. Rolling Update** | Tune replicas, surge, unavailable, readiness, and watch rollout | Manifests, Pod timeline, rollback outcomes | Maintains service per lab criteria; proves both versions ran concurrently |
| **3. Blue-Green** | Prepare new build independently, smoke-test, switch route, and revert | Two Pod groups, pre/post Service selector, runbook | Switches route and reverts to blue with status evidence |
| **4. Canary** | Ramp 5% → 25% → 50% → 100% traffic on passing gates | Routing configs, versioned charts, decision log | Halts ramp and pulls canary back when error thresholds breach |
| **5. Synthesis** | Select strategy for a business case with real data and dependencies | Strategy decision sheet, data diagram, rollback plan | Defends choice with constraints and test outcomes |

### Stage 0: Build Measurements and Basic Rollback Test

Create a Deployment and Service for catalog v1, using multiple replicas when testing non-disruptive swaps. Tag version labels in logs/metrics or responses. Send continuous external requests and record successes, HTTP 5xx, timeouts, and p95 latency. Observe Pod Ready/NotReady transitions and startup time.

Before adding complexity, intentionally deploy a broken image or failing readiness probe. Verify whether alerts fire, whether faulty Pods stay excluded from the Service, and whether recovery restores stability. Stage 0 outputs serve as the **baseline** for comparing the next stages.

### Stage 1: Recreate — Observing Explicit Downtime

Switch the Deployment strategy to Recreate:

~~~yaml
spec:
  strategy:
    type: Recreate
~~~

Release v2 while clients continuously call the API; measure how long zero Ready endpoints exist to accept requests. Compare shutdown duration, Pod startup, readiness, and failed request count. When intentionally deploying a broken v2, test restoring v1 and measure recovery time.

**Questions to answer:** Does this interruption fit inside an approved maintenance window? Does Recreate fit if the app permits only one active version due to exclusive locks or parallel incompatibility? If this is an external customer-facing app needing continuous uptime, what evidence rules this option out?

### Stage 2: Rolling Update — Learning to Preserve Serving Capacity

For a stateless app with sufficient capacity, try a four-replica Deployment. Illustrative config highlighting key fields:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
spec:
  replicas: 4
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: app
          image: registry.example.com/catalog:1.0.0
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            failureThreshold: 2
~~~

This example assumes the demo image actually exposes **/readyz** on port 8080, a Service selects **app: catalog**, and the cluster has room for one extra Pod. **maxSurge: 1** allows at most one Pod above desired replicas during updates; **maxUnavailable: 0** keeps available replicas at desired count per Kubernetes state, without guaranteeing every external request succeeds.

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog
kubectl set image deployment/catalog app=registry.example.com/catalog:2.0.0
kubectl rollout status deployment/catalog
kubectl get pods -l app=catalog -w

# On faulty release while prior revision remains:
kubectl rollout undo deployment/catalog
kubectl rollout status deployment/catalog
~~~

Re-run with a slow or broken readiness probe and observe how the rollout advances or stalls. Inspect in-flight connections when Pods receive termination signals: the app should stop taking new work and finish current work within the shutdown grace limit. If capacity is missing, new Pods stay Pending and the rollout stalls. Code rollback must still account for data already written by v2.

### Stage 3: Blue-Green — Separating Preparation from Route Cutover

Create two independent Deployments:

- **Blue:** catalog v1, labels **app: catalog, track: blue**, serving users.
- **Green:** catalog v2, labels **app: catalog, track: green**, tested directly via a separate Service/test route before user exposure.

Primary Service before cutover:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
spec:
  selector:
    app: catalog
    track: blue
  ports:
    - port: 80
      targetPort: 8080
~~~

Once green is Ready, handles expected load, and passes smoke tests, switch **track: blue** to **track: green** in the Service selector and measure backend convergence, connection errors, and latency. Keep blue healthy during the rollback window; if green fails, flip the selector back to blue and confirm requests recover.

Changing the selector only starts route/endpoint updates through the control plane; proxies, open connections, and caches take time to converge. Never assume all clients flip within the same millisecond. Separately verify login sessions, WebSockets, background jobs, and shared stores like databases.

### Stage 4: Canary — Gradually Increasing Exposure

Prepare two backends **catalog-stable** and **catalog-canary**. If the cluster has Gateway API with a controller supporting HTTPRoute and a configured **public-gateway**, you can use this example to keep most traffic on stable:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-route
spec:
  parentRefs:
    - name: public-gateway
  rules:
    - backendRefs:
        - name: catalog-stable
          port: 80
          weight: 95
        - name: catalog-canary
          port: 80
          weight: 5
~~~

This is an illustrative config and **will not work unless the cluster has compatible Gateway API CRDs/controllers and existing backend Services/Gateway**. Configured weights target overall distribution, not meaning exactly 1 out of every 20 requests hits canary.

Execute **5% → observe → 25% → observe → 50% → observe → 100%**. Each weight increase requires meeting pre-defined observation time and minimum request counts compared against stable with adequate fault sensitivity. For high-risk payments or writes, never rely on HTTP 200 alone: check business metrics and transaction consistency.

Example lab *release gate* (illustrative thresholds; calibrate to baseline and sample size):

| Signal | Proceed Condition | On Breach |
|---|---|---|
| Readiness & saturation | Canary Pods Ready, no capacity shortage, no overload trend | Stop ramping traffic, investigate resources/probes |
| Application errors | Canary error rate within SLO and allowed delta vs. stable | Drop canary weight to 0, inspect logs/traces |
| Latency | Canary p95 within agreed bounds compared to stable | Pause, hunt bottleneck; roll back if worsening |
| Business metrics | No rise in failed transactions, write errors, or integration failures | Halt release, remediate incurred side effects |
| Sample confidence | Adequate request count and duration at each weight step | Keep observing, do not declare safe yet |

Inject a fault isolated to v2; verify alerts fire and routing drops canary back to 0. **Draining traffic** is only the first step of Canary rollback; in-flight requests, written data, and root cause still need handling. If percentage routing is unsupported, do not treat replica ratios as proof of exact traffic splitting.

### Stage 5: Data Compatibility, Incidents, and Final Decision

Consider a scenario where v2 adds **preferred_currency** to the customers table. A safer sequence for Rolling, Blue-Green, and Canary is:

1. **Expand:** add a nullable column or new structure so v1 continues working; inspect schema limits, indexes, and migration overhead.
2. **Transition:** release code reading both old and new data; if needed, write compatibly in both formats, make writes idempotent, and backfill under control.
3. **Cutover:** switch or ramp traffic to v2 while validating live data across coexisting versions.
4. **Contract:** remove old columns, formats, or APIs only after the rollback window closes and all consumers have migrated.

If a column still needed by v1 has already been dropped, flipping the Service to blue or undoing Deployment **cannot guarantee recovery**. Code rollback, data restoration, and forward-fix each need separate plans; never run destructive reverse migrations in production that risk losing data.

In the capstone lab, the instructor or learner injects an intentional fault into v2: elevated 5xx, failing readiness, slow DB access, or a breaking API change. The learner must detect it via signals, halt the release, restore service, and write a postmortem covering detection time, resolution time, blast radius, rollback limits, and preventive actions.

## 5. Scenario-Based Selection Exercise

Reason through each scenario before looking at the suggestions. Multiple answers can be valid if assumptions are stated clearly.

| Scenario | Deciding Constraints | Starting Option to Evaluate | Must Verify |
|---|---|---|---|
| Internal admin tool with clear maintenance schedule | Accepts downtime, minimal spare capacity | **Recreate** | Startup and fallback fit inside the maintenance window |
| Stateless API always running multiple replicas | Must limit downtime, cluster only has partial headroom | **Rolling Update** | Enough Ready replicas, surge capacity, graceful shutdown, two-version compatibility |
| External service able to stand up two parallel fleets | Wants thorough validation of new build before single-step cutover | **Blue-Green** | Capacity for two fleets, route updates, shared data, fallback to blue |
| High-risk API change with versioned telemetry | Wants early fault detection with minimal affected users | **Canary** | Weighted routing works, sample size sufficient, business metrics & stop gates enforced |

For example, for a high-risk payment API, **Canary** can fit when data is compatible, traffic suffices to spot errors, and fast traffic withdrawal exists. Without reliable telemetry or when irreversible transactions are involved, calling a deployment Canary does not make it safe. You can combine Blue-Green to stage two fleets with Canary to ramp traffic gradually, at the cost of higher orchestration and resource overhead.

### Strategy Decision Sheet Template

Complete this sheet for **one** specific service:

| Field to Complete | Question Requiring Evidence-Based Answer |
|---|---|
| Application & criticality | Who does the service serve? Which functions/transactions break on failure? |
| Availability target | What are allowed downtime, SLO, detection time, and recovery time? |
| Operational capacity | Current replicas? Spare CPU/RAM? Quotas, autoscaling, or cost constraints? |
| Traffic shifting capability | Which Service/Ingress/Gateway/load balancer exists? Can it split weights or cohorts? |
| Data & dependencies | Can v1 and v2 read/write concurrently? Do schemas, events, caches, sessions, or background jobs need changes? |
| Observability evidence | Where are error rate, p95, saturation, and business metrics viewed? How are versions separated? |
| Chosen strategy & rejected options | Why chosen? Which constraints did the two closest alternatives fail? |
| Release runbook | Pre-checks, transition steps, accountable owner, observation checkpoints, ramp/hold/reduce criteria |
| Recovery runbook | Triggers, traffic/image revert steps, recovery checks, handling of mutated data |
| Drill results | Release timeline, failed requests, downtime duration, performance, and lessons from injected fault |

## 6. Post-Path Self-Assessment

A lab passes only when **proven through observation**, not merely applying manifests.

- **Knowledge:** clearly explain trade-offs in downtime, resources, fault blast radius, and rollback speed across all four strategies.
- **Technical:** perform at least one version upgrade and one rollback on Kubernetes or cloud; distinguish readiness from liveness and understand traffic controller roles.
- **Observability:** present charts or logs for failed requests, p95 latency, Ready Pod counts, and traffic paths before/during/after deployment.
- **Data safety:** identify when two versions coexist, breaking migration risks, and how to apply expand–migrate–contract.
- **Decision making:** defend the chosen strategy using concrete constraints; state stop thresholds, evaluation windows, accountable owners, and conditions requiring a different approach.

**Pitfalls to avoid:** assuming Rolling Update guarantees zero downtime; assuming Blue-Green switches all clients instantaneously; calling extra canary Pod replicas exact traffic splitting; ramping Canary on insufficient data; or thinking image rollback undoes database changes.

The final learning deliverable is a **strategy decision sheet backed by measurements, fault injection, and a recovery plan**. When infrastructure or business requirements evolve, learners can reuse the sheet to evaluate Recreate, Rolling Update, Blue-Green, and Canary based on facts rather than strategy labels.
