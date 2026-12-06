# What Is a Deployment Strategy and Why Does It Directly Affect Operational Risk

> **Chapter:** Strategy Overview  
> **Scope:** DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY — comparing Recreate, Rolling Update, Blue-Green, and Canary by downtime, resource cost, and risk; practicing traffic orchestration, health checks, version-level observability, data compatibility, and rollback on Kubernetes or cloud.

## 1. Learning Objectives

After this lesson, learners can:

1. Distinguish **deploy** (putting software into an environment), **rollout** (bringing a new version into service in a specific way), and **release** (exposing a feature to users, possibly via feature flags).
2. Explain why a rollout strategy changes **downtime duration**, **scope of affected users**, **fault detection speed**, **recovery capability**, and **resource demand**.
3. Compare the four strategies—Recreate, Rolling Update, Blue-Green, and Canary—under real-world operational conditions.
4. Identify what must be prepared to shift traffic, configure health checks, monitor, and roll back safely.
5. Recognize risks caused by **different application versions accessing data concurrently** and choose compatible schema change approaches.

## 2. What Does a Deployment Strategy Decide?

Suppose an ordering system has 8 Pods running version `v1`. The development team needs to release `v2` to change how fees are calculated. Building the image, pushing the image to a registry, and starting containers only answer **“how do we run the new software?”**. The more critical operational questions are:

- Should all 8 `v1` Pods be shut down before starting `v2`, or should they be replaced gradually?
- Are users moved to `v2` all at once, or only a small subset?
- When a fee-calculation bug occurs, who is affected and for how long?
- Can traffic be routed back to `v1` immediately? Can `v1` read data written by `v2`?
- How many extra Pods or environments are needed during the transition?

A **deployment strategy** is the set of rules organizing how a serving version is replaced by a new version: the order of creating and stopping resources, the conditions under which a version receives traffic, how exposure is increased, how anomalies are detected, and how to return to a safe state.

This strategy directly impacts **operational risk** because the same application bug can produce different consequences:

- **Recreate:** all users may experience interruption during the version swap; if `v2` fails, the entire service cannot become ready.
- **Rolling Update:** `v1` and `v2` Pods coexist during the transition; bugs in `v2` can appear partially and then spread as the rollout continues.
- **Blue-Green:** a `v2` environment is prepared in advance, then the traffic entry point is switched from the old environment to the new one; recovery at the routing layer can be very fast if the old environment remains compatible.
- **Canary:** a small percentage of requests or a subset of users is sent to `v2`, impact is measured, and traffic is gradually increased; the goal is to **limit blast radius before expanding**.

A useful mental model:

> **Expected impact ≈ failure probability × affected scope × impact duration/severity.**

This is a qualitative decision-making model, not an SLA measurement formula. A good strategy reduces at least one component: narrowing exposure scope, shortening detection and recovery time, or limiting downtime duration. No strategy guarantees safety on its own if the application lacks testing, has misconfigured health checks, or has incompatible data.

## 3. The Four Strategies Seen from Traffic Flow

```text
Recreate
  v1: [A][A][A] -> [stop all] -> [B][B][B] :v2
                      ^ potential interruption

Rolling Update
  [A][A][A] -> [A][A][B] -> [A][B][B] -> [B][B][B]
                ^ multiple versions may receive traffic simultaneously

Blue-Green
  Blue  [A][A][A] <--- traffic
  Green [B][B][B]      (verified, waiting)
                  switch route
  Blue  [A][A][A]      (kept for rollback)
  Green [B][B][B] <--- traffic

Canary
  v1  <--- 95% traffic     v2 <--- 5% traffic
       -> 75% / 25% -> 50% / 50% -> 0% / 100%
           each step must pass observation criteria
```

In the diagram, `A` is the old version and `B` is the new version. “Traffic” can be routed via a Kubernetes Service, Ingress, Gateway, service mesh, or cloud load balancer. Changing Pod counts **is not synonymous** with controlling exact request percentages; that depends on the routing mechanism.

| Strategy | Expected Downtime | Temporary Resources | Initial Error Scope | Way Back |
|---|---|---|---|---|
| **Recreate** | Usually has an interruption window while stopping old and waiting for new readiness | Low; no need to maintain two full versions | Typically the entire service | Restart the old version; must wait for it to become ready |
| **Rolling Update** | Can be near zero with sufficient capacity, proper routing, and accurate health checks | Scales with `maxSurge` (or zero increase if reduced capacity is acceptable) | Grows alongside the number of `v2` instances | Rollout undo or revert to old image, wait for old Pods to be ready |
| **Blue-Green** | Usually very brief at the routing layer, though connection transition risks remain | High: typically requires running two application fleets simultaneously | Potentially all traffic immediately after cutover | Switch route back to Blue if Blue and data remain compatible |
| **Canary** | Typically requires no downtime for gradual traffic shifting | Scales with the Canary fleet; additional routing/observability requirements | Small initially, if traffic is split properly | Stop increasing traffic and set Canary weight to 0; handle in-flight requests |

**Note:** These are tendencies, not absolute guarantees. Blue-Green can still suffer widespread failures after shifting 100% of traffic; Rolling Update can lose availability if `readinessProbe` reports ready too early; Canary can fail when metrics have too little data or when shared database workflows are changed in breaking ways.

## 4. Deep Dive into Each Strategy

### 4.1. Recreate — Replace Everything After Stopping the Old Version

**Mechanism:** terminate `v1` instances first, then start `v2`. In a Kubernetes Deployment, `strategy.type: Recreate` expresses this replacement behavior.

**Strengths:** simple, does not require `v1` and `v2` to run concurrently; suited for certain applications that allow only one active version at a time or internal environments that accept maintenance windows. Compute resources do not need to be doubled.

**Trade-offs:** prone to downtime due to old instance shutdown, image pull, startup, cache warm-up, and waiting for dependency connections. Rollback is not instantaneous because `v1` must be redeployed. If an incompatible DB change happened alongside it, reverting to the old image still may not restore the service.

**Example:** an internal admin tool with a scheduled maintenance window and no user traffic during the upgrade slot. Operations announces maintenance, confirms queues are drained or workers have stopped taking new jobs, and then runs Recreate.

### 4.2. Rolling Update — Partial Replacement Based on Capacity and Readiness

**Mechanism:** create new Pods, wait until they meet readiness conditions, then gradually scale down old Pods. Kubernetes `Deployment` supports RollingUpdate by default.

Two parameters govern rollout pace:

- `maxSurge`: the number of Pods allowed **above** the desired replica count during an update.
- `maxUnavailable`: the maximum number of Pods allowed to be **unavailable** relative to the desired replica count during an update.

For example, `replicas: 4`, `maxSurge: 1`, `maxUnavailable: 0`: the controller can run up to 5 Pods while attempting to keep at least 4 Pods available during the update. This is still not a “zero downtime” guarantee if Pods are marked Ready before the app can actually serve requests, if the cluster lacks resources, or if old connections are not drained cleanly.

**Strengths:** no full second environment required, supports gradual updates, and uses built-in Kubernetes mechanics.

**Trade-offs:** during the transition, both versions may read/write to a shared DB, cache, and queue. Bidirectional API and data compatibility is required. Rolling only adjusts Pod counts; it does not automatically monitor business error rates or revert to a safe version just because metrics degrade.

### 4.3. Blue-Green — Prepare a Standby Environment Then Switch Routing

**Mechanism:** Blue is actively serving; Green is deployed in parallel, runs smoke tests, warms up, verifies dependencies, and is confirmed healthy. Then the Service selector, target group, Gateway/Ingress, or load balancer is updated so new traffic goes to Green.

**Strengths:** Green can be tested before exposure to live traffic; routing can be switched back to Blue quickly if Blue is still running. Operators have a clear decision point at cutover.

**Trade-offs:** requires enough resources for two fleets, often nearly double application capacity during overlap. A 100% cutover creates a large blast radius if pre-cutover checks missed a bug that only surfaces under real load. Keeping two environments does not solve data migration or session/shared-state issues. Long-lived connections, DNS caching, and connection draining mean traffic shifting is not always instantaneous.

**Example:** a payment API needing a validation window for the new version before switching a single routing point. Blue is kept running during the initial observation period for a fast fallback path.

### 4.4. Canary — Increase Exposure by Thresholds

**Mechanism:** send a small portion of requests (e.g., 5%) to `v2`, monitor version-labeled metrics and logs, then step up to 25%, 50%, and 100% if criteria are met. Traffic can be split by request, account, region, or test cohort; how it is split determines fault isolation.

**Strengths:** when bugs only appear under live traffic, operations can detect them on a small user group. Combined with automated abort mechanisms, the risk of widespread impact can drop significantly.

**Trade-offs:** requires weighted or cohort-based routing tools, solid telemetry, stop thresholds, and representative sample traffic. A 5% Canary can still affect 100% of the system if the new version writes bad data to a shared DB, emits incompatible messages, or exhausts shared resources.

**Example:** a product recommendation service testing a new algorithm on 5% of requests. HTTP errors, p95 latency, timeout rate, CPU usage, and business conversion rate of Canary vs. Stable are measured separately before expanding.

## 5. Trying Rolling Update on Kubernetes

The following illustrative example uses a hypothetical HTTP app `checkout-api` listening on port 8080 with `/startup`, `/ready`, and `/live` endpoints. These endpoints must actually be implemented by the app; image names below are illustrative only.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 4
  minReadySeconds: 15
  progressDeadlineSeconds: 300
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
            limits:
              memory: 512Mi
          startupProbe:
            httpGet:
              path: /startup
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /ready
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: 8080
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
```

Once a Service selecting label `app: checkout-api` is configured and real images exist in the registry, the basic operations are:

```bash
kubectl apply -f deployment.yaml
kubectl get pods -l app=checkout-api -w

# Use the new version to trigger a rollout.
kubectl set image deployment/checkout-api api=registry.example.com/checkout-api:v2
kubectl rollout status deployment/checkout-api --timeout=5m
kubectl rollout history deployment/checkout-api

# When errors are detected and the previous version is still suitable:
kubectl rollout undo deployment/checkout-api
kubectl rollout status deployment/checkout-api --timeout=5m
```

In production, use immutable image digests, store manifests in Git, and deploy via controlled pipelines; `v1`/`v2` tags here keep the example readable. `rollout status` only reflects deployment status according to Kubernetes and **does not replace** transaction error checks or business SLOs.

### Three Health Probes to Distinguish

| Probe | Question Kubernetes Needs Answered | On Failure |
|---|---|---|
| `startupProbe` | Has the application finished starting up? | Gives startup sufficient time; once threshold is exceeded, the container is restarted |
| `readinessProbe` | Can the Pod accept new requests right now? | Pod is removed from the Service's ready endpoints list |
| `livenessProbe` | Does the process need to be restarted? | Kubelet restarts the container per its restart policy |

`readinessProbe` should reflect true serving capability, while avoiding over-reliance on a flaky dependency so all Pods are not removed at once. `livenessProbe` should check for a wedged process; if every DB hiccup fails liveness, the entire Pod fleet can restart simultaneously.

Combine this with **graceful shutdown**: when a Pod receives a termination signal, the application stops accepting new work, finishes in-flight requests within a time limit, and closes connections cleanly. Configure `terminationGracePeriodSeconds`, consider `preStop` as appropriate for the app, and verify endpoint/routing propagation times to avoid errors during scale-down.

## 6. Shifting Traffic: Blue-Green and Canary

### Blue-Green with a Kubernetes Service

Assume there are two Deployments with Pod labels as follows:

- Blue: `app: checkout-api` and `track: blue`.
- Green: `app: checkout-api` and `track: green`.

The user-facing Service initially selects Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
    track: blue
  ports:
    - port: 80
      targetPort: 8080
```

Once Green is Ready and passes smoke tests, the selector can be switched in a controlled operation:

```bash
kubectl patch service checkout-api \
  -p '{"spec":{"selector":{"app":"checkout-api","track":"green"}}}'
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api

# If route rollback is needed while Blue is still safe:
kubectl patch service checkout-api \
  -p '{"spec":{"selector":{"app":"checkout-api","track":"blue"}}}'
```

The commands above illustrate **Bash** syntax; on PowerShell, pay attention to JSON quoting. If the system uses a cloud load balancer or Gateway, cutover may involve changing target groups/backends instead of editing a Service selector. Before deleting Blue, verify Green is stable long enough and a data recovery plan is in place; seeing Pods “Running” is not sufficient.

### Canary via Weighted Router

To route roughly 5% of HTTP traffic to Canary, you can use **ingress-nginx** Canary features. The snippet below assumes an existing Stable Ingress with the same `host`/`path` and a `checkout-canary` Service pointing only to `v2` Pods:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: checkout-canary
  annotations:
    nginx.ingress.kubernetes.io/canary: "true"
    nginx.ingress.kubernetes.io/canary-weight: "5"
spec:
  ingressClassName: nginx
  rules:
    - host: checkout.example.com
      http:
        paths:
          - path: /
            pathType: Prefix
            backend:
              service:
                name: checkout-canary
                port:
                  number: 80
```

These annotations **depend on ingress-nginx**; they are not universal across all Ingress controllers. The value `5` is only an intended routing weight: observed request proportions can skew with small sample sizes, sticky sessions, or long-lived connections. Gateway API, service meshes, and cloud load balancers use different syntax; pick one routing mechanism and measure actual results.

**Illustrative traffic ramp rule:** 5% → verify → 25% → verify → 50% → verify → 100%. Each step requires an adequate observation window and sufficient requests. If an error threshold is breached, set Canary weight to 0, preserve telemetry evidence, analyze root cause, and only then retry. Do not keep ramping just because the Deployment reports success.

## 7. Observing Releases and Making Stop Decisions

A safe rollout is a feedback loop, not a “fire-and-forget apply”:

```mermaid
flowchart LR
    A[Prepare new version] --> B[Health checks]
    B --> C[Controlled traffic exposure]
    C --> D[Observe metrics, logs, traces]
    D --> E{Criteria met?}
    E -->|Yes| F[Expand rollout]
    F --> C
    E -->|No| G[Halt ramp / rollback]
    G --> H[Investigate and verify recovery]
```

Measurements must be **version-scoped**, compared against the stable version's baseline, and broken down by user segment where appropriate. At a minimum, observe:

| Signal Group | Examples | Meaning During Rollout |
|---|---|---|
| Availability | HTTP 5xx, timeouts, successful requests | Detects errors introduced by the new version |
| Latency | p95/p99 latency, queue processing time | Detects performance regressions even when 200 OK rate stays high |
| Capacity | CPU, memory, Ready Pod count, restarts, saturation | Detects insufficient capacity or memory leaks |
| Business | Orders created successfully, failed payments, duplicate event processing | Detects failures that do not surface as HTTP 5xx |
| Data | Query errors, schema mismatches, migration backlog, anomalous data | Verifies safety while multiple versions run in parallel |

Example criteria **for practice only**: pause if Canary's 5xx rate exceeds 1% and is significantly higher than Stable over a 10-minute window with sufficient requests; halt immediately on confirmed payment errors or miscalculations. In production, base thresholds on SLOs, baseline, actual load, seasonality, and severity; avoid drawing conclusions from a handful of requests.

Tools may include `kubectl describe/get events`, metrics server, Prometheus/Grafana, centralized logging, distributed tracing, and business dashboards. Add version labels to metrics or logs with appropriate cardinality to compare `v1` and `v2`. Automation tools like Argo Rollouts/Flagger can execute progressive delivery, but metrics and stop thresholds still need proper design.

## 8. Why Data Compatibility Decides Rollback Feasibility

An application can revert to image `v1` very quickly yet **fail to read data** if `v2` altered the schema or event format in a way `v1` cannot understand.

Dangerous example:

1. `v1` reads column `customer_name`.
2. `v2` renames the column to `full_name` and immediately drops `customer_name`.
3. Canary is at 5%, yet both `v1` and `v2` access the same DB. `v1` starts failing data reads even though only 5% of traffic reaches `v2`.
4. Routing back to `v1` does not help because the old schema is gone.

A safer evolution pattern is **Expand → Migrate → Contract**:

1. **Expand:** add the new structure without breaking the old one—e.g., add a nullable `full_name` column; `v1` keeps working.
2. **Migrate:** release `v2` capable of reading both old/new data and writing per a compatible plan; backfill existing rows and measure completeness.
3. **Verify:** ensure data, message schemas, API contracts, and old/new workers all operate properly during both rollout and rollback.
4. **Contract:** drop the old column/format only after confirming no legacy consumers remain and the rollback window relying on the old structure has closed.

Additional considerations: event queues with multi-version consumers; idempotency keys to prevent duplicate processing on retries; cache keys/serialization; sessions/tokens; maintaining transactions across route switches. One-way data changes such as dropping fields, losing information, or triggering external side effects generally require a **dedicated data remediation plan**, which cannot be undone by rollout undo.

## 9. Rollback Is a Process, Not Just a Command

Prepare before rollout:

- **Triggers:** who or what mechanism has authority to stop; which metrics/alerts trigger an immediate halt.
- **Restore points:** known-good image/config, previous manifests and routing, dependency restoration capability.
- **Compatibility:** whether the old version can still read/write current data; whether related clients and workers can still communicate.
- **Capacity:** whether the old version/Blue fleet still has resources and can take traffic back.
- **Post-rollback verification:** errors/latency return to baseline, business flows normalize, no new requests hit the faulty version; inspect in-flight requests or jobs.

Rollback depends on strategy: Recreate requires restarting the old version; Rolling swaps the image back and waits for rollout; Blue-Green switches routing back to Blue; Canary drops the new weight to 0. Regardless of method, you must observe **after** rollback, because fixing routing does not automatically repair failed requests, corrupted data, or emitted events.

## 10. Choosing a Strategy Based on Real Constraints

| Situation | Consider First | Rationale and Conditions |
|---|---|---|
| Internal app with maintenance windows, low resources | **Recreate** | Simple to operate; downtime is accepted and communicated |
| Stateless API needing continuous service, moderate spare capacity | **Rolling Update** | Replaces Pods via health checks; requires compatibility between two versions |
| Need to test new environment before cutover with sufficient parallel resources | **Blue-Green** | Clear cutover, fast fallback path if DB is compatible |
| Change risks bugs under live traffic, need to limit affected users | **Canary** | Start small, ramp by signals; requires weighted routing and reliable telemetry |
| Breaking DB/API change | **Do not roll out yet** | Fix migration/contract plan first, regardless of chosen strategy |

A product can combine techniques: **Rolling Update** to swap Pods inside Stable/Canary fleets; **Canary** to steer traffic to the new fleet; **feature flags** to enable features per account without redeploying. Choosing deployment mechanics and release mechanics can be independent.

## 11. Guided Practice on Kubernetes or Cloud

**Scenario:** deploy `checkout-api:v2` adding a promotion processing path. `v1` is serving. The goal is to prove version replacement stays within acceptable request loss thresholds, errors are caught quickly, and fallback to `v1` works.

**Preparation:** a Kubernetes cluster or cloud platform supporting revisions/traffic splitting; `v1` and `v2` images with `/live` and `/ready` endpoints; Service/Ingress; traffic generator; version-aware dashboard. For testing, you can intentionally have `v2` error on a specific endpoint and use a test database.

1. **Measure baseline:** generate steady traffic to `v1`; record success rate, p95 latency, Ready Pod count, and version returned in responses or logs.
2. **Test Recreate in a test environment:** use `strategy.type: Recreate`, update to `v2`; observe the window with no Ready endpoints and failed request count. Only do this in an environment where interruption is acceptable.
3. **Test Rolling:** configure `maxSurge: 1`, `maxUnavailable: 0`, and probes; update to `v2`; watch old/new Pods coexist, EndpointSlices change, check in-flight requests, and run `kubectl rollout undo`.
4. **Test Blue-Green:** run two Deployments with distinct `track` labels; test Green directly; switch the Service selector from Blue to Green; measure how long traffic takes to shift; switch back to Blue when injecting a test fault.
5. **Test Canary:** use an appropriate gateway/ingress/cloud router; shift 5% then 25% traffic to `v2`; compare versioned metrics and logs; inject a controlled error, drop weight to 0, and verify `v1` serves normally.
6. **Test data compatibility:** add a new column using Expand–Migrate–Contract; confirm `v1` and `v2` work against the transitional schema; do **not** drop the old column before the rollback window closes.
7. **Write report:** table of downtime duration, failed request rate, extra resources, detection time, recovery time, and dashboard/command evidence per strategy.

On cloud platforms, Deployments can be replaced by revisions and corresponding routing services; the core of the exercise remains **controlling traffic weights, observing health/performance, and proving data-compatible rollback**.

### Self-Check Questions

1. Why is `maxUnavailable: 0` not enough to guarantee zero downtime?  
   *Because the app might report Ready falsely, lack capacity, receive requests before warm-up, or terminate Pods without draining connections.*
2. Does a 5% Canary guarantee at most 5% of users are affected?  
   *No. Request percentage differs from user percentage; side effects on shared DBs, queues, or infrastructure can impact the whole system.*
3. With Blue-Green keeping Blue running, why can rollback still fail sometimes?  
   *Due to incompatible data/protocol changes, unrecoverable shared state, or unstable routing/existing connections.*
4. When should a rollout be paused even though all Pods are Ready?  
   *When business metrics degrade, data compatibility lacks evidence, request loss appears, or no verified recovery path exists.*

**Takeaway:** deployment strategy controls *who encounters the new version, when, with how many resources, and how quickly you can revert*. To genuinely reduce risk, combine rollouts with proper health checks, version-level observability, compatible data, and a pre-tested rollback procedure.
