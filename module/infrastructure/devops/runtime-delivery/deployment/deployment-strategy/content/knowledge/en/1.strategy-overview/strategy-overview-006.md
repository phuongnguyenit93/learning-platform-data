# Overview of Recreate, Rolling Update, Blue-Green, Canary, and Supporting Techniques

> **Lesson Scope:** Strategy Overview in module **DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY**. Focuses on choosing and operating Recreate, Rolling Update, Blue-Green, and Canary by **downtime, resources, and risk**, while practicing traffic steering, health checks, release observability, data compatibility, and rollback on Kubernetes or cloud.

## 1. Why Do We Need Deployment Strategies?

An application version that passes in test environments can still fail when serving real users. During an upgrade, two versions often must run side by side, connect to a shared database, read the same event queue, and receive traffic from the same load balancer. Deployment is therefore more than swapping an application image: you must decide **instance replacement order**, **when traffic starts flowing**, **how many users are exposed**, and **how to return to a stable version**.

For example, a payment service runs three v1 Pods. The team wants to bring v2 to production:

- Stopping all three v1 Pods before starting v2 makes replacement simple, but the service experiences an interruption window.
- Replacing Pods one by one keeps v1 Pods serving, yet v1 and v2 must stay compatible with shared data and related APIs.
- Standing up a parallel v2 fleet and switching the destination allows pre-traffic testing, at the cost of extra resources.
- Sending only 5% of traffic to v2 allows observing live impact on a small slice before expanding.

Three concepts should be separated:

| Concept | Question to Answer |
| --- | --- |
| **Deployment strategy** | How are running versions replaced or added? |
| **Traffic management** | Which version receives new requests, at what ratio, and under what conditions? |
| **Release management** | Based on what signals do we proceed, pause, roll back, or toggle off features? |

Putting a new version into a cluster does not mean releasing it to users. A v2 build can be running while receiving zero traffic, or receiving 1% traffic in a Canary stage.

## 2. Quick Comparison of the Four Strategies

| Strategy | Transition Method | Expected Downtime | Extra Resources During Deploy | Initial Risk Scope | Typical Rollback Path |
| --- | --- | --- | --- | --- | --- |
| **Recreate** | Stop old version, then create new version | **Likely present**, clearest when only one serving group exists | Low; no need to run two Pod generations together | Can affect all users once v2 opens | Redeploy v1; may interrupt service again |
| **Rolling Update** | Replace Pods in batches based on readiness | **Can be near 0** when enough healthy Pods and infra capacity remain | Moderate; depends on **maxSurge**, replicas, and cluster limits | Grows with replaced Pods; requests may hit both v1 and v2 | Undo Deployment to replace v2 Pods with v1 |
| **Blue-Green** | Maintain two environments, switch traffic target from blue to green | **Can be near 0**, depending on route switch, connections, and drain | High; typically runs nearly two capacity sets during switchover | Can impact broadly once full traffic shifts | Shift traffic back to healthy old environment |
| **Canary** | Route a small traffic share to v2, then ramp up | **Can be near 0** with stable routing and capacity | Moderate to high, depending on Canary Pods, routing, and overlap duration | Initially bounded to selected traffic slice | Drop Canary weight to 0, keep stable serving |

**No strategy guarantees zero downtime on its own.** Actual user experience also depends on startup duration, readiness, in-flight connections, Service/Ingress/load balancer behavior, spare capacity, sessions, external dependencies, and data compatibility.

**Resource estimation:**

- Recreate: does not need old and new capacity simultaneously; however, capacity can drop to 0 during the swap.
- Rolling Update: with 3 replicas and **maxSurge: 1**, up to 4 Pods may be needed during replacement; **maxUnavailable: 0** maintains all 3 available replicas per Deployment rules.
- Blue-Green: if each color needs 3 Pods for equivalent capacity, up to 6 Pods run concurrently during cutover, excluding data and supporting services.
- Canary: **5% traffic does not mean only 5% CPU/RAM**. Canary Pods still need baseline resources, may face skewed traffic from sticky sessions, and often require extra routing/observability tooling.

These estimates are directional, not performance guarantees; account for autoscalers, quotas, availability zones, and failure headroom.

## 3. Recreate — Stop the Old Version Before Creating the New One

### Mechanism

With a Kubernetes Deployment using **strategy.type: Recreate**, the controller terminates old Pods before creating new Pods. During the gap without healthy backends, the Service may fail to serve requests.

~~~text
Time →
v1: [ Pod A ][ Pod B ][ Pod C ] ---- stop
v2:                                      start → [ Pod A' ][ Pod B' ][ Pod C' ]
                                            ↑ potential backend gap
~~~

Illustrative configuration:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  strategy:
    type: Recreate
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
~~~

This is an illustrative manifest. Before practicing, replace the image with one that actually pulls and implements **/readyz**.

**Appropriate when:** the system accepts maintenance windows, dev/staging environments, internal batch services that can pause, or when two generations strictly cannot coexist. Replacement order is simple, though it does not solve cases where the new version fails to start.

**Action items:** announce maintenance if needed, determine max startup time, verify data backups, and keep the v1 image/manifest ready. Rolling back by redeploying v1 can create another outage window. If data changes are incompatible with v1, swapping images alone will not suffice.

## 4. Rolling Update — Replace Pods in Batches

### Mechanism and Kubernetes Parameters

Rolling Update is the default strategy for a Kubernetes Deployment. The controller creates new Pods within **maxSurge** and terminates old Pods within **maxUnavailable**; Deployment uses readiness and minimum ready duration to pace progress.

~~~text
Time →
Batch 0:  [v1][v1][v1]
Batch 1:  [v1][v1][v1][v2 starting]
Batch 2:  [v1][v1][v2][v2 starting]   (once first v2 is ready)
Batch 3:  [v1][v2][v2][v2 starting]
Batch 4:  [v2][v2][v2]
~~~

Controlled operational config example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
~~~

Meaning:

- **replicas: 3** is the desired replica count post-deployment.
- **maxSurge: 1** allows at most one Pod above desired replicas during rolling.
- **maxUnavailable: 0** forbids reducing available Pods below desired replicas per Deployment accounting; this does not guarantee every request succeeds.
- **minReadySeconds: 10** requires new Pods to stay Ready for that duration before counting as Available.
- **progressDeadlineSeconds: 300** flags deployments failing to progress on time. Kubernetes **does not auto-roll back** just because the deadline expires; an orchestration system or operator must decide.

When percentages are used, Kubernetes rounds **maxSurge up** and **maxUnavailable down**. For instance, with 3 replicas and the 25%/25% defaults, surge allows +1 Pod while unavailable allows 0.

**Strengths:** uses fewer extra resources than full Blue-Green; user experience can remain continuous with multiple replicas, accurate readiness, and spare headroom.

**Distinct risks:** v1 and v2 handle requests concurrently. If v2 alters data formats, message protocols, response contracts, or caches in ways breaking v1, requests can fail even while all Pods look Ready. If the cluster lacks quota for surge Pods, the rollout stalls. Scale-down also demands proper shutdown and connection draining.

Observation and undo commands:

~~~bash
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
kubectl -n demo-release rollout history deployment/checkout
kubectl -n demo-release get pods -l app=checkout -w
kubectl -n demo-release describe deployment checkout

# Revert to prior revision if history exists and data is compatible:
kubectl -n demo-release rollout undo deployment/checkout
~~~

Rolling Update rollback is itself a Pod replacement process; keep watching readiness and error metrics after the command completes.

## 5. Blue-Green — Prepare a New Environment Then Switch Traffic Target

### Mechanism

**Blue** is the serving version. **Green** is the new version stood up in parallel, allowing smoke tests or synthetic tests before live traffic arrives. Once Green passes evaluation, switch the target at the Service, Ingress, load balancer, or routing layer.

~~~text
                  ┌── Blue (v1, Ready)  ← initial traffic
Client → Router ──┤
                  └── Green (v2, Ready) ← pre-validated
                         |
                         └── switch route after criteria pass
Client → Router ─────── Green (v2)
                  Blue (v1) retained for fallback
~~~

Kubernetes Deployment **has no built-in strategy.type: BlueGreen**. A common pattern uses two independent Deployments, two differently labeled Pod sets, and a routing layer.

The example below assumes two Deployments **checkout-blue** and **checkout-green**, sharing Pod label **app: checkout** while differing in **color**. The Service initially points to Blue:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout
spec:
  selector:
    app: checkout
    color: blue
  ports:
    - port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-blue
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: blue
  template:
    metadata:
      labels:
        app: checkout
        color: blue
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-green
spec:
  replicas: 3
  selector:
    matchLabels:
      app: checkout
      color: green
  template:
    metadata:
      labels:
        app: checkout
        color: green
    spec:
      containers:
        - name: checkout
          image: registry.example.com/checkout:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
~~~

Once Green is tested and all three Pods are Ready, switch the Service selector from Blue to Green (patch commands below use Bash shell syntax):

~~~bash
# Check before switching:
kubectl -n demo-release get deployment checkout-blue checkout-green
kubectl -n demo-release get pods -l app=checkout,color=green

# Shift new requests to Green:
kubectl -n demo-release patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"green"}}}'

# Inspect Service EndpointSlices and measure live traffic:
kubectl -n demo-release get endpointslices \
  -l kubernetes.io/service-name=checkout

# If reversal is needed while Blue stays healthy:
kubectl -n demo-release patch service checkout --type=merge \
  -p '{"spec":{"selector":{"app":"checkout","color":"blue"}}}'
~~~

Updating a Service selector modifies the Kubernetes API object, yet EndpointSlices, kube-proxy, or routing proxies take time to synchronize. Existing connections may keep flowing through old backends; switching selectors **is not an atomic instantaneous switchover for every connection**. Monitor actual requests, allow draining time, and avoid shutting down Blue immediately after cutover.

**Strengths:** verify the new version before routing most requests, fast route rollback while the old environment remains healthy and data-compatible.

**Costs and weaknesses:** server/Pod capacity nearly doubles during overlap; caches, jobs, cron tasks, queue consumers, or integration configs may need duplication or isolation. Never let two fleets run side-effect-producing background tasks (e.g., sending emails/billing) simultaneously without coordination and idempotency.

Note: Blue-Green does not imply duplicating the database. If Blue/Green share a DB, schema and data compatibility remain mandatory for rollback. If using two separate DBs, data sync, consistency, and write cutover must be explicitly engineered; never assume route switching alone makes it safe.

## 6. Canary — Gradually Expand User Exposure to the New Version

### Mechanism

Canary keeps the stable version serving the majority of users while steering a small traffic fraction to the new version. The team measures production behavior and decides to **proceed**, **hold to investigate**, or **abort Canary**.

~~~text
Stage 1:  Stable v1 95%  |  Canary v2  5%
Stage 2:  Stable v1 80%  |  Canary v2 20%
Stage 3:  Stable v1 50%  |  Canary v2 50%
Stage 4:  Stable v1  0%  |  Canary v2 100%
                             ↑ promote when guardrails pass
~~~

A hypothetical progression is **5% → 20% → 50% → 100%**, each step having suitable observation time and stop gates. This is an example, not a universal optimal schedule.

In Kubernetes, simply creating 1 Canary Pod and 19 Stable Pods behind one Service **does not guarantee exactly 5% of requests**. Traffic can skew due to sticky sessions, keep-alive, connection counts, autoscaling shifts, and load-balancing mechanics. Reliable weight control requires routing supporting weighted backends (an appropriate Ingress controller, service mesh, Gateway API controller, or cloud load balancer).

Gateway API **HTTPRoute** 95/5 split example:

~~~yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
~~~

Prerequisites: the cluster has Gateway API CRDs, a Gateway controller supporting **HTTPRoute**, and a configured **public-gateway**; Services **checkout-stable** and **checkout-canary** exist with Ready endpoints selecting their respective version Pods. Total weight here is 100, corresponding to roughly 95%/5% of matching requests; this is not a guarantee of exact counts per observation window.

**Observe per version** to avoid global metrics masking faults affecting 5% of users:

- Request error rate (especially 5xx, timeouts) and delta versus Stable.
- p50/p95/p99 latency broken down by critical endpoints, regions, and user segments.
- Sufficient request volume for statistical relevance, retry counts, and downstream failures.
- CPU/RAM, restarts, OOMKilled, readiness failures, queue lag, and DB connection counts.
- Business indicators such as successful transactions, checkout rate, and canceled orders.

**Illustrative guardrail example:** pause traffic expansion if Canary p95 significantly exceeds Stable or error rate breaches agreed SLOs; abort Canary on data corruption, security errors, or sharp drops in transaction success. Thresholds must fit the system with minimum sample volume and duration conditions; **5 error-free minutes with a handful of requests proves nothing**.

Canary can target cohorts by account, cookie, tenant, or region instead of per-request randomness. Maintain session consistency and avoid bouncing a user back and forth across incompatible behaviors.

**Canary rollback:** set Canary weight to 0, confirm new requests stop hitting Canary, inspect in-flight work and written data, and only then scale down or remove the Canary environment. Controllers like Argo Rollouts or Flagger can automate promotion/abort steps when installed and configured; they are not built into standard Kubernetes Deployments.

## 7. Supporting Techniques That Determine Safety

### 7.1 Readiness, Liveness, Startup, and Graceful Termination

The three probes serve distinct purposes:

| Probe | What Does It Evaluate? | Consequence on Failure |
| --- | --- | --- |
| **readinessProbe** | Can the Pod usefully receive requests right now? | Pod is removed from Service ready endpoints; rolling progress is paused/affected |
| **livenessProbe** | Is the container wedged and in need of restart? | Kubelet may restart the container |
| **startupProbe** | Has the app finished initial startup? | While failing, liveness/readiness are suppressed; exceeding threshold can trigger container restart |

Example for a slow-starting service:

~~~yaml
startupProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 5
  failureThreshold: 24  # allows up to ~120 seconds for startup
readinessProbe:
  httpGet:
    path: /readyz
    port: 8080
  periodSeconds: 5
  failureThreshold: 3
livenessProbe:
  httpGet:
    path: /healthz
    port: 8080
  periodSeconds: 10
  failureThreshold: 3
~~~

Readiness should check true request-handling capability (e.g., config loaded and essential connections ready), while avoiding expensive probe queries. Liveness should not restart an entire Pod fleet just because an external dependency has a brief hiccup; that turns minor blips into cascading outages.

During Pod termination, the app should handle **SIGTERM**, stop accepting new work, complete or hand off in-flight requests, and exit within **terminationGracePeriodSeconds**. A **preStop** hook can assist when drain padding is genuinely needed, yet does not replace proper shutdown logic. Long-lived connections (WebSocket, gRPC streaming) require explicit drain or session-migration policies.

### 7.2 Routing and Networking

| Routing Mechanism | Best Fit | Limitations to Consider |
| --- | --- | --- |
| Kubernetes Service selector | Simple internal Blue-Green | Swaps label-selected endpoints; no per-request weighted splitting |
| Ingress / Gateway API | HTTP routing, hostnames, paths, and weighted backends | Feature support depends on controller and route type |
| Service mesh | Versioned Canary, header rules, retries, telemetry | Adds operational components and configuration complexity |
| Cloud load balancer / target group | Full cutover or traffic split across backend groups | Update propagation lag, health check states, and provider costs |
| DNS switch | Hostname-level destination switch | Client TTLs and caches make convergence unpredictable; unsuitable for fast per-request rollback |

Before changing routes, check endpoint readiness, SSL/TLS, sticky sessions, rate limits, firewalls, long-lived connections, and caches. Never rely solely on a route update command's exit status as proof traffic actually shifted.

### 7.3 Release Observability and Stop Conditions

A useful release dashboard separates **stable/canary** or **blue/green**, and slices by critical endpoints and user segments. Always compare *before/after* against a close-in-time baseline under comparable load, tracking:

1. **Platform signals:** Desired/Ready/Available replicas, scheduling, image pulls, restarts, CPU/memory, and readiness.
2. **Experience signals:** request rate, error rate, p95/p99 latency, timeouts, retries, saturation.
3. **Business signals:** payments, order creation, logins, message processing, anomalous records.
4. **Rollback signals:** is the old environment still healthy, can the old version read/write new data, is the reverse route available?

Classify observations into **PROMOTE** (eligible to expand traffic), **HOLD** (keep current level to investigate), and **ABORT** (stop routing to new version/roll back). Operations must agree upfront on decision owners, thresholds, observation windows, and manual intervention paths if monitoring fails.

## 8. Data Compatibility: A Mandatory Condition for Feasible Rollback

Deployment rollback typically reverts only **application code**, not data written by v2. If v2 drops columns, redefines fields, or writes values v1 cannot understand, rolling back the app can worsen failures.

A widely used safe pattern is **Expand → Migrate → Contract**:

~~~text
Time A               Time B                      Time C
DB + new column  →   Backfill / dual-read    →   Drop old field
v1 still works       v1 + v2 run together        after old versions are gone
~~~

Example renaming column **full_name** to **display_name**:

1. **Expand:** add **display_name** compatibly without deleting **full_name**; confirm v1 keeps running.
2. **Transition:** the new version reads both fields, writes according to a verified compatibility strategy (consistency-checked dual-write or sync flow), and runs safe idempotent backfills.
3. **Observe:** verify v1 and v2 coexist cleanly, queues/events/backups remain intact, and v1 rollback remains viable.
4. **Contract:** remove the old field in a later release once all related consumers and rollback paths have moved on.

**Minimum compatibility matrix:**

| Component | While Two Versions Coexist | During Rollback |
| --- | --- | --- |
| DB schema | Both v1 and v2 can read/write active schema | v1 understands newly written data or a data recovery plan exists |
| API / events | Contract compatible with producers/consumers of both | No lingering messages or values that crash v1 |
| Cache / session | Compatible keys, serialization, and TTLs | v1 reads existing state or safely refreshes it |
| Jobs / queues | No duplicate side effects; idempotency enforced | In-flight jobs can continue or hand off cleanly |
| Feature flags | New behavior toggleable independently of image swap | Turning off flag leaves no data unreadable by old version |

For destructive migrations or irreversible changes, evaluate **forward fix**, controlled backup restoration, and data-loss impact. Never promise a “one-command rollback” without proving compatibility.

## 9. Choosing a Strategy by Operational Requirements

| Scenario | Evaluate First | Rationale |
| --- | --- | --- |
| Internal admin app, maintenance window accepted, low resources | **Recreate** | Simple, no parallel environment needed |
| Multi-replica stateless API, cross-version compatibility | **Rolling Update** | Moderate overhead, maintains capacity while swapping Pods |
| Major release, needs smoke testing on new fleet and fast switchback | **Blue-Green** | Validate Green separately before switching routes; requires capacity |
| High-risk service with telemetry and weighted routing | **Canary** | Bounds initial blast radius and drives decisions with data |
| Service needing breaking schema changes | **Cannot choose from Deployment alone** | Solve compatibility or migration plan first; establish rollback options |

Strategies can be combined: use Rolling Update to create Canary Pods inside a separate Deployment while a Gateway sends 5% of requests; or deploy Green via Rolling Update while Blue serves, then cut over 100% of routing. Names reflect separate decisions about **Pod creation** and **traffic allocation**.

If a system has only one replica, Rolling Update with **maxSurge: 0, maxUnavailable: 1** will briefly have zero ready Pods. Conversely, **maxSurge: 1, maxUnavailable: 0** can keep the old Pod while starting the new one, provided capacity exists and the app allows brief overlap.

## 10. Kubernetes Lab: Deploy, Observe, Switch Route, Roll Back

**Goal:** directly verify the distinction between replacing Pods and shifting traffic; determine safety conditions for rollback.

**Prerequisites:** a test cluster with permissions to create Deployments/Services and **kubectl**; v1/v2 demo images exposing **/readyz** and **/healthz** HTTP endpoints. Image names in examples are placeholders and must be replaced with real images. Blue-Green uses two color-labeled Deployments as in Section 5. Canary requires a Gateway API controller and resources described in Section 6. Do not run ad-hoc route experiments in production outside agreed release processes.

### Lab A — Rolling Update

1. Create a lab namespace, apply the Section 4 Rolling Update manifest with image v1 and a Service selecting **app: checkout**, then confirm 3 Ready Pods.
2. Update the Deployment image from v1 to v2. Open two terminals: one watching Pods, the other watching rollout status. Simultaneously send continuous requests to the test endpoint to record any errors during Pod replacement.
3. Record peak Pod count, time for v2 Pods to become Ready, when v1 Pods terminate, and shifts in p95/error rate.
4. Simulate a v2 image whose readiness always fails in the test environment; observe the rollout stalling under **maxUnavailable: 0**. Inspect events and Deployment status, then roll back to the healthy revision.

~~~bash
kubectl create namespace demo-release
kubectl -n demo-release get deployments,pods,services
kubectl -n demo-release get pods -l app=checkout -w
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
kubectl -n demo-release describe deployment checkout
kubectl -n demo-release rollout undo deployment/checkout
kubectl -n demo-release rollout status deployment/checkout --timeout=300s
~~~

Expected verification: rollout replaces Pods per configuration, failed readiness blocks progression, and rollback also requires observation. **Run namespace creation only once**; apply Deployment/Service manifests in the namespace before watching.

### Lab B — Blue-Green

1. Create Blue v1 and Green v2 using Section 5 manifests; verify **checkout-blue** and **checkout-green** are both Ready.
2. While the Service points to Blue, send requests inside the cluster or via a test ingress to confirm v1 is the active backend.
3. Run smoke tests directly against Green via a separate test Service or port-forward to the Green Deployment. Do not use live user routes for unvetted smoke tests.
4. Patch the **checkout** Service selector to **color: green**; observe EndpointSlices, request logs, and returned version tags. Switch back to Blue to verify route rollback.
5. Measure time from patch execution until observed traffic converges on Green/Blue; note open connections.

**Check questions:** why keep Blue running for a period after switching to Green? What happens if v2 wrote a value v1 cannot read?

### Lab C — Canary

1. Prepare Stable/Canary Services with Ready endpoints and a 95/5 weighted HTTPRoute under an installed Gateway API controller.
2. Send a substantial request stream to the route hostname; analyze access logs or versioned metrics to observe actual split.
3. Shift weights from 95/5 to 80/20; record per-version error rate and p95. Proceed only if observation criteria pass.
4. In the lab, have Canary deliberately return some HTTP 500s; verify dashboards catch Canary-specific errors even if overall totals look nearly normal.
5. Switch route to Stable 100/Canary 0; verify new requests return to Stable and inspect any jobs or data touched by Canary.

**Check questions:** does a 5% request split guarantee 5% of users? Why can you not declare Canary safe after only a few dozen requests?

### Suggested Experiment Log

| Step | Version & % Traffic | Ready/Available Pods | Error Rate / p95 | Decision | Observed Rollback Time |
| --- | --- | --- | --- | --- | --- |
| Baseline | v1 100% | Record data | Record data | Proceed | — |
| Test new build | Rolling or v2 5% | Record data | Record data | Promote/Hold/Abort | Record data |
| Shift traffic | Green 100% or v2 20% | Record data | Record data | Promote/Hold/Abort | Record data |
| Revert | v1 100% | Record data | Record data | Confirm stability | Record data |

Do not infer success from Pod Ready status alone: prove live requests and business metrics returned to normal.

## 11. Sample Production Release Runbook

**Pre-deployment**

- Confirm SLOs, error thresholds, observation duration, on-call staff, and rollback decision maker.
- Verify image digest, config, secrets, quota, headroom, scaling capability, baseline metrics, and traffic routing plan.
- Verify migrations are safe for both active and incoming versions; confirm toggleable feature flags.
- Confirm rollback commands were tested in staging and data backups can restore if needed.

**During deployment**

1. Deploy new version, wait for readiness, run smoke tests.
2. Initiate traffic per strategy: Rolling by Pod, Blue-Green cutover, or Canary weight ramp.
3. Compare metrics by version and critical endpoints; verify request volume, data errors, and business metrics.
4. **PROMOTE** when guardrails pass; **HOLD** if sample data is insufficient; **ABORT** on severe errors or threshold breaches.
5. After shifting full traffic, retain the rollback path during the agreed observation window; release old resources only once rollback feasibility is reviewed.

**On rollback**

- **Recreate:** redeploy v1 and accept potential downtime; check data before reverting.
- **Rolling Update:** revert to prior revision or tested manifest; watch Pod swap and post-revert metrics.
- **Blue-Green:** switch routing back to healthy Blue; check cache/sessions, connections, and data written while Green served.
- **Canary:** set new version weight to 0, confirm new requests stop reaching it, inspect side effects and data flows before terminating Pods.

**Post-deployment:** confirm SLO stability, record release timing, decisions, alerts, and variance between expected and actual outcomes; update the runbook and improvements for next time.

## 12. Common Pitfalls

| Pitfall | Why It Is Dangerous | How to Prevent |
| --- | --- | --- |
| Relying solely on Pod Running/Ready | App can still return business errors or high latency | Add synthetic tests, versioned SLIs, and guardrails |
| Treating Rolling Update as strict zero downtime | Capacity gaps, termination bugs, sessions, or dependency issues | Tune readiness and drain, load-test, keep spare Pod headroom |
| Deleting Blue immediately after Blue-Green switch | Loses fast rollback, drops undrained connections | Keep Blue during observation window and verify data compatibility |
| Assuming 1/20 Pods equals exact 5% of requests | Connection/session balancing can skew | Use weighted routing and verify split via telemetry |
| Watching only aggregate error rate in Canary | Errors on 5% traffic get diluted in averages | Split metrics by stable/canary, endpoint, and cohort |
| Migration breaks old version mid-rollout | Image rollback cannot rescue incompatible data | Expand–Migrate–Contract, test backward-read compatibility |
| Assuming rollout timeout triggers auto-rollback | Kubernetes only marks progress failed unless automated | Establish operator process or controller rollback policy |
| Running duplicate background workers | Can double-charge/email/process jobs | Leader election, idempotency, consumer partitioning |

## 13. Self-Check Knowledge Questions

1. An app has 3 Pods, **maxSurge: 1**, **maxUnavailable: 0**. What is the maximum Pod count during rollout and why?
2. Why does switching a Service selector from Blue to Green not move every connection at the exact same instant?
3. If Canary gets 5% of requests and suffers 10 errors out of 20 requests, why might the aggregate error rate mislead an operator?
4. When altering a DB schema, what conditions must be proven so reverting to v1 remains safe?
5. When should Recreate be preferred even though the business generally wants minimal downtime?
6. Under what condition can a liveness probe trigger a cascading outage?
7. If a cluster lacks room for `maxSurge`, what happens when `maxUnavailable` is set to 0?

**Reference answers:** (1) max 4 Pods per configuration; (2) endpoints/routes need sync time and open connections must drain; (3) aggregate metrics dilute Canary signals and small samples carry high uncertainty; (4) schema, written data, events, cache/sessions, and consumers remain compatible; (5) maintenance downtime is accepted or two generations cannot coexist; (6) probes overly sensitive to external dependencies restart all Pods together; (7) rollout stalls because new Pods cannot schedule and available Pods cannot be reduced.

---

**Operational takeaway:** pick a deployment strategy by balancing availability goals, resource cost, and blast radius. Regardless of whether you choose Recreate, Rolling Update, Blue-Green, or Canary, **version-level observability**, **traffic control**, and **data-safe rollback** are what govern the actual safety of a release.
