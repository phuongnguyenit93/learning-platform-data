# Understanding Zero-Downtime as a Verifiable Goal Rather Than a Default Property

In software deployment, the phrase **zero-downtime deployment** is routinely attached to Rolling Update, Blue-Green, or Canary. This phrasing easily creates the impression that merely picking a strategy makes a system interruption-free. In reality, a deployment strategy only governs **how versions are replaced and how traffic is orchestrated**. Uninterrupted user experience also depends on application readiness, request paths, spare capacity, data compatibility, open connections, and how operations verifies outcomes.

This lesson belongs to the **Strategy Overview** chapter of `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`. The objective is to compare Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk, while learning how to verify traffic shifting, health checks, release observability, data compatibility, and rollback on Kubernetes or cloud platforms.

## 1. “Zero Downtime” Must Be Defined from the User's Perspective

A Deployment reporting `Successfully rolled out` means the Kubernetes controller reached its desired state based on the signals it knows. This status **does not prove** every user request succeeded. Pods can report `Ready` while a checkout flow fails; a Service may switch targets while clients hold old connections; an API can return HTTP 200 while data writes are silently dropped.

For example, an ordering system has three flows: browse products, place order, and receive confirmation. During a new release, browsing stays up while 2% of order placements return HTTP 503 for 30 seconds. From an infrastructure view, there was no “full service shutdown”; from a customer's view, the release **caused an outage**.

Define the boundaries of any “zero downtime” claim before deploying:

| Question | Example of Verifiable Criterion |
| --- | --- |
| Who and which flows must stay served? | Users browsing products, placing orders, paying; both APIs and background jobs affecting orders |
| Over what window is it measured? | From pre-swap, throughout traffic shifting, until post-stabilization |
| What counts as a successful request? | Valid business response/status, data persisted once accurately, zero lost orders |
| What impact is tolerated? | Zero 5xx errors **caused by the release** during tests; p95 latency within defined threshold |
| When to stop or revert? | Errors breach threshold, latency degrades, health checks fail, data anomalies appear |

One way to express request-level availability is:

\[
\text{Availability}_{\text{request}} =
\frac{\text{successful valid requests}}{\text{total valid requests received}}
\]

This ratio must accompany a **measurement window, traffic source, sample volume, and business flows**. Zero errors during one low-traffic minute proves nothing for peak load. Zero requests received also cannot be reported as 100% availability.

In practice, “zero downtime” should be treated as a **scoped release acceptance target**, not an absolute guarantee across all conditions. The deployment team must prove no significant or threshold-breaching interruption occurred across defined flows and know the limits of that evidence.

### Three Frequently Confused Layers

1. **Deployment process succeeded:** Deployment/Release reached expected state, new Pods created, old version scaled down.
2. **Infrastructure still has serving endpoints:** Load balancer/Service sees at least one ready backend.
3. **Users and data suffered no interruption:** Critical requests complete accurately, latency stays acceptable, no dropped jobs, no bad writes.

Layer 1 does not imply Layer 2; Layer 2 does not imply Layer 3. Verification must therefore span from technical endpoints to business outcomes.

## 2. A Request Path Has Multiple Points of Interruption

```text
Client / Mobile / Browser
          |
          v
DNS / Load Balancer / API Gateway / Ingress
          |
          v
    Kubernetes Service
          |
          v
  EndpointSlice -> Pod Ready
          |
          v
   API v1 or v2 serving
          |
          +------> Database / Cache / Message broker
          |
          +------> Worker / External service
```

Each layer can introduce its own gap. For instance:

- **Traffic:** routers or endpoints update slowly; proxies forward requests to terminating Pods; DNS caches retain stale addresses.
- **Application:** process binds a port before loading config, warming caches, or becoming ready for business logic.
- **Connections:** in-flight requests, WebSockets, gRPC streams, or keep-alive connections break when a Pod receives termination signals.
- **Resources:** insufficient CPU, RAM, IPs, or quota to schedule new Pods; autoscaler lags node provisioning.
- **Data:** old and new versions share a database with differing schemas or write conventions; rolling back code leaves unreadable data.
- **Dependencies:** database, broker, or external API fails while overly simplistic health checks still pass.

Hence, zero downtime is an **end-to-end system property in a specific scenario**, not a boolean flag on a `Deployment`.

## 3. Four Strategies: Different Mechanisms, Different Evidence Needed

| Strategy | Version Transition | Expected Downtime | Resource Demand | Primary Risk Points | Rollback Direction |
| --- | --- | --- | --- | --- | --- |
| **Recreate** | Stop all old instances before starting new ones | Usually **has a service gap** if only this Pod group serves | Low, little concurrent two-version running | Outage during replacement, new startup failures | Recreate old version; can be slow and still causes downtime |
| **Rolling Update** | Scale up new Pods gradually while scaling down old | **Can be near zero** with enough Pods, capacity, readiness, and draining | Needs extra resources per `maxSurge` | Coexisting versions; requests hitting unready or terminating Pods | `rollout undo` / redeploy prior version; does not revert data |
| **Blue-Green** | Run two environments, verify new, switch traffic target | Can shrink cutover window, though **route switches are not strictly instant** | High, often nearly double app-tier capacity | Misrouted traffic, old open sessions, incompatible shared data | Switch route back to old environment if data remains compatible |
| **Canary** | Route a traffic slice to new version, scale ratio by signals | Limits initial blast radius, **does not eliminate errors for canary cohort** | Depends on canary size and routing; needs capacity for both | Small samples hide bugs, skewed metrics, cohort inconsistencies | Set canary share to 0, keep/restore stable version |

These expectations are **not SLA commitments**. Recreate deliberately accepts downtime in many setups. Rolling, Blue-Green, and Canary only create the conditions for zero downtime when the remaining prerequisites are met.

### Picking a Strategy Based on Real Conditions

- **Recreate:** suits test environments, services with accepted maintenance windows, or apps unable to run two versions together. Requires announcing downtime and a restart plan.
- **Rolling Update:** fits stateless services or mutually compatible versions; preferred when spare capacity is limited and native Kubernetes Deployments suffice.
- **Blue-Green:** helpful when a full environment needs validation prior to cutover and capacity allows two fleets. Evaluate session state, data, and gateway paths.
- **Canary:** helpful when releases carry unknown risk, weighted routing exists, and telemetry suffices to drive ramp/abort decisions. Canary does not replace pre-release testing.

Kubernetes Deployment natively supports `Recreate` and `RollingUpdate`. Blue-Green and Canary typically require organizing extra Deployments, Services, Gateway/Ingress rules, service meshes, or progressive delivery tools. A plain Kubernetes Service **has no parameter to split 95%/5% traffic across two versions**.

## 4. Minimum Conditions for Rolling Update to Approach Zero Downtime

### 4.1. Adequate Replicas and Serving Capacity

With `replicas: 3`, `maxUnavailable: 0`, and `maxSurge: 1`, Deployment can create one extra Pod while keeping desired available Pods at three during replacement. However:

- The scheduler must **place the new Pod**; quotas and nodes must have room.
- Three Pods must handle live traffic; replica count alone does not equal throughput.
- If all Pods sit on one node, a node failure still drops service; consider topology spread, affinity, and multiple failure domains.
- PodDisruptionBudget helps regulate voluntary disruptions, **not replace** Rolling Update settings or guarantee zero failed requests.

### 4.2. Health Checks Measuring Real App Lifecycle

The three Kubernetes probe types answer different questions:

| Probe | Question to Answer | Common Mistake |
| --- | --- | --- |
| `startupProbe` | Has the app finished starting up? | Not granting enough startup time |
| `readinessProbe` | **Can this Pod accept new requests right now?** | Returning 200 as soon as the port opens before business logic is ready |
| `livenessProbe` | Is the app wedged badly enough to restart? | Tightly coupling to external DBs, triggering fleet-wide restarts on DB blips |

Readiness must reflect real ability to serve traffic; yet avoid bundling non-essential dependencies so all endpoints do not vanish together when a minor dependency fails. Independent business verification remains essential.

### 4.3. Controlled Pod Termination

When a Pod begins terminating, endpoint updates and process shutdown do not happen atomically. Apps must handle `SIGTERM`, stop accepting new work where appropriate, finish in-flight requests, safely close connections/background jobs, and exit before `terminationGracePeriodSeconds`. A short `preStop` delay can cushion route propagation lag, though **`sleep` alone does not guarantee graceful shutdown**.

For WebSockets, gRPC streams, large uploads, or long jobs, define disconnection behavior: reconnect, resume, checkpoint, or session handoff. Counting only HTTP 5xx misses these interruptions.

### 4.4. Rolling Update Deployment Example

This manifest illustrates basic control points for an API listening on port 8080:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
spec:
  replicas: 3
  minReadySeconds: 10
  progressDeadlineSeconds: 600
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
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: registry.example.com/checkout-api:v1
          ports:
            - containerPort: 8080
          startupProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /readyz
              port: 8080
            periodSeconds: 5
            timeoutSeconds: 2
            successThreshold: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: 8080
            periodSeconds: 10
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 10"]
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              memory: 512Mi
```

This is an **illustrative configuration**, not a zero-downtime guarantee template: the image must exist; the app must expose `/healthz`, `/readyz`, and handle `SIGTERM`; the container needs `/bin/sh` to run the `preStop` example. For distroless images without a shell, implement draining directly in the application. Probe timings, grace periods, resources, and replicas must be tuned under real load.

To expose Pods internally, a Service can use:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
  ports:
    - port: 80
      targetPort: 8080
```

The Service selects Pods by label; readiness determines whether a Pod enters active endpoints to receive traffic. Clients crossing an Ingress, gateway, or external load balancer introduce additional hops to verify.

## 5. Verifying Rolling Update Through a Release

Suppose `checkout-api` runs `v1` and we want to release `v2`. Do not start with the “Deploy” button—start with a **pre-release baseline**: request rate, error rate, p95/p99 latency, connection count, order creation time, queue lag, and valid order count.

### Before Version Swap

1. Confirm enough Pods are `Ready`, properly spread, and capacity exists for `maxSurge`.
2. Send test requests along the exact user path, covering **reads and writes**; verify persisted data.
3. Generate steady synthetic load at an appropriate test rate; record metrics prior to changes.
4. Ensure old and new versions can coexist with current schemas, events, and caches.
5. Prepare rollback steps and automated/manual triggers.

### During Rollout

Commands below assume the Deployment was created from the manifest and `kubectl` access exists in the target namespace:

```bash
# Inspect initial state.
kubectl get deployment checkout-api
kubectl get pods -l app=checkout-api -o wide

# Update container "api" to new version.
kubectl set image deployment/checkout-api api=registry.example.com/checkout-api:v2

# Confirm Deployment reaches desired state.
kubectl rollout status deployment/checkout-api --timeout=10m
kubectl get pods -l app=checkout-api -o wide
kubectl get endpointslices -l kubernetes.io/service-name=checkout-api

# If anomalies appear, inspect history and revert to prior revision.
kubectl rollout history deployment/checkout-api
kubectl rollout undo deployment/checkout-api
kubectl rollout status deployment/checkout-api --timeout=10m
```

In a second terminal, run `kubectl get pods -l app=checkout-api --watch` to observe new Pods starting and old Pods terminating. Proving zero downtime requires **simultaneously** monitoring the load generator, gateway/Ingress, logs, metrics, traces, and business outcomes. `rollout status` is only one signal among many.

### After Rollout Reports Success

Compare pre/during/post-deployment windows. Check incoming request volume too: a sudden drop to zero can indicate blocked or lost traffic rather than “zero errors”. Check for duplicate, missing, or stuck orders. Maintain a long enough observation window for background jobs, timeouts, and delayed retries to surface faults.

Setting `maxUnavailable: 0` does not prevent `v2` logic bugs, gateway timeouts, incompatible DB migrations, or severed connections. Therefore, **a green rollout does not equal a green customer journey**.

## 6. Blue-Green: Testing the New Version Before Switching Routes

Blue-Green maintains two environment fleets (e.g., `blue=v1`, `green=v2`). Primary traffic routes to Blue; Green is provisioned, tested over an internal/dedicated test route, and only then given production traffic.

```text
                       before switch                   after switch
Client -> Router -> BLUE (v1)          Client -> Router -> GREEN (v2)
                  GREEN (v2) pre-tested                  BLUE (v1) kept for rollback
```

One Kubernetes pattern uses two Deployments labeled `app: checkout-api` plus `slot: blue` / `slot: green`. The primary Service initially selects Blue:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: checkout-api
spec:
  selector:
    app: checkout-api
    slot: blue
  ports:
    - port: 80
      targetPort: 8080
```

After Green passes smoke tests, read/write checks, and full validation, update the selector to `slot: green` (illustrative command):

```bash
kubectl set selector service/checkout-api app=checkout-api,slot=green
kubectl get service checkout-api -o yaml
```

On failure, switch the selector back to `slot=blue` **if data and protocols still permit**. This example uses an in-cluster Service selector; if switching at DNS, gateway, or cloud load balancer layers, config propagation times, connection draining, and client caching will differ. Open requests/connections may still hit Blue briefly after switching; do not delete Blue right away.

**Evidence to collect:** Green health before switch; requests and errors per slot before/after; route propagation lag; active work on Blue; actual rollback test outcome. Fast route switching is only one piece of resilience.

## 7. Canary: Limiting Blast Radius Then Expanding Based on Data

Canary sends a small percentage of requests to the new version to evaluate under live traffic. Example: `95% stable (v1) / 5% canary (v2)`; if signals look good, ramp to 25%, 50%, 100%. Exact percentages, wait times, and thresholds must depend on traffic volume and business requirements.

If the cluster has **Gateway API** and a Gateway/controller supporting `HTTPRoute`, weighted routing can split across two separate Services:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-route
spec:
  parentRefs:
    - name: edge-gateway
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /checkout
      backendRefs:
        - name: checkout-stable
          port: 80
          weight: 95
        - name: checkout-canary
          port: 80
          weight: 5
```

This pattern requires the two Services, Gateway, and controller to **already exist**; it cannot be applied as-is on a cluster with only basic Kubernetes Services. Weights generally control request/connection distribution per gateway implementation; they do not guarantee exactly 5% of **unique users**, especially with sessions, long-lived connections, or low traffic.

The decision workflow can be depicted as:

```text
Deploy canary -> route 5% -> sufficient observation data?
                                    |
                              no ---+--> hold weight / observe longer
                                    |
                                   yes
                                    |
                    errors/latency/business within thresholds?
                              /                   \
                            no                    yes
                             |                     |
                   set canary route to 0    ramp 25% -> 50% -> 100%
                   investigate and fix      keep verifying each stage
```

When halting Canary, first drop weight to 0 or disable canary selection, check active connections, and only then terminate Pods. Base decision gates on minimum sample counts and version-sliced data. Watching only system-wide error rates can hide severe failures in the 5% canary slice.

For example, if canary handled 100 requests with zero errors, evidence is far weaker than tens of thousands of requests across critical paths. Also inspect order conversion, payments, background events, and affected customer segments. If a bug only hits accounts with legacy configs, random traffic might miss it; add synthetic tests or cohort routing to verify.

## 8. Data Compatibility: Often Decides Whether Rollback Is Truly Viable

In Rolling, Blue-Green, and Canary, **two versions can coexist**. They may also read/write the same database, cache, or message broker. If `v2` modifies the schema in a way `v1` cannot read, reverting to `v1` can break business flows even when Kubernetes rollback succeeds.

Example: `orders` table uses column `shipping_address`. `v2` wants to replace it with `delivery_address`. Running `DROP shipping_address` immediately while `v1` Pods remain breaks `v1` requests; rolling back to `v1` still leaves it broken.

Apply the **expand → migrate → contract** sequence:

1. **Expand:** add `delivery_address` backward-compatibly (e.g., nullable column); keep `shipping_address`. Transitional app versions can read both and write per compatibility contract.
2. **Migrate:** backfill legacy rows, monitor new version, check consistency. While both run concurrently, establish clear read/write rules to prevent divergence.
3. **Contract:** drop old column only once confirmed no old consumers remain and the rollback window has passed. This phase is usually **a separate release**.

```text
Schema A         -> Schema A + B       -> Schema A + B       -> Schema B
App v1           -> App v1 / v2        -> App v2             -> App v2
                      rollback viable while v1 still reads newly produced data
```

Similarly, evaluate queue message formats, API contracts, cache keys, event schemas, and idempotency. When clients retry after timeouts, order creation must use idempotency keys or equivalent so duplicate orders are not created. Consumers must handle at-least-once delivery without losing or double-processing messages.

**Application rollback does not automatically roll back data.** If `v2` wrote data `v1` cannot parse or ran a destructive migration, the safe option may be roll-forward fixes, controlled data recovery, or disabling the feature via feature flag. Decide this before releasing.

## 9. Release Observability: Measuring Differences by Version and Business Outcome

A minimal dashboard should cover:

| Signal Group | What to Watch | Why It Matters |
| --- | --- | --- |
| Traffic | Requests/sec and route ratios by `release`, `slot`, or `version` | Confirms traffic reaches the new build without silent drops |
| Errors | 5xx, timeouts, connection resets, business errors per version | Catches canary errors hidden inside averages |
| Latency | p50, p95, p99, end-to-end times at gateway and app | Catches “no errors, yet way too slow” regressions |
| Health | Ready/NotReady, restarts, OOMKilled, rollout progress, endpoints | Explains Pod replacement mechanics |
| Resources | CPU, RAM, quotas, pending Pods, autoscaling | Spots insufficient capacity during rollout |
| Data & background | DB write errors, queue lag, failed/duplicate jobs, successful orders | Verifies true business outcomes |

If the app exports Prometheus metrics with stable `app`, `release`, and `status` labels, these **illustrative** expressions can be used. Adapt metric/label names to your real system:

```promql
# 5xx error rate by release over 5 minutes.
sum by (release) (
  rate(http_requests_total{app="checkout-api",status=~"5.."}[5m])
)
/
sum by (release) (
  rate(http_requests_total{app="checkout-api"}[5m])
)
```

```promql
# p95 latency by release.
histogram_quantile(
  0.95,
  sum by (release, le) (
    rate(http_request_duration_seconds_bucket{app="checkout-api"}[5m])
  )
)
```

Missing metric series, zero traffic, or tiny sample counts **are not proof of success**. Cross-check gateway/client metrics against app-internal metrics to spot failures never reaching the process. Version-tagged traces track requests across hops; logs need correlation/request IDs for investigation.

### Set Acceptance Thresholds Before Observing

Example **strictly for practice**: assume `checkout-api` handles 20 requests/sec targeting p95 under 300 ms:

- During the test window, zero 5xx/timeouts **caused by rollout** across measured flows.
- Zero lost or duplicate orders; order write success rate does not drop below baseline.
- p95 stays under 300 ms with no abnormal spike compared to pre-deploy.
- Entry request counts reconcile with recorded outcomes; no telemetry blind spots.
- If any stop criterion is violated, halt traffic expansion and start rollback/investigation.

These numbers are **not universal production standards**. They turn a vague “zero downtime” promise into a pass/fail test. In real systems, derive thresholds, windows, and statistical confidence from SLOs, traffic volume, and business criticality.

## 10. Practice: Proving What Happened, Including Failure Cases

**Context:** `checkout-api:v1` is serving orders. Release `v2` via Rolling Update first; then compare with Blue-Green or Canary setups where an appropriate router exists.

### Part A — Establish Baseline

1. Confirm `/readyz` succeeds only when the instance can genuinely serve traffic.
2. Generate continuous traffic mixing product reads, order writes with idempotency keys, and order status reads. Log timestamp, HTTP status, latency, request ID, release ID, and order ID.
3. Capture a baseline long enough to show natural variance. Never claim “zero downtime” from testing a single request.

### Part B — Observed Rollout

1. Start swapping `v1 → v2` via Rolling Update while watching Pods, EndpointSlices, ingress metrics, and order writes.
2. Record when new Pods become Ready, when old Pods receive termination, when the last request hits the old version, and when 100% traffic reaches the new version.
3. Compare successful/failed requests, p95, order counts, and backlog before/during/after.
4. Do not mark PASS simply because `kubectl rollout status` exited 0.

### Part C — Controlled Failure Injection

In a test environment, inject each failure below one at a time and check whether the system detects it and reverts cleanly:

| Scenario | Expected Observation | Action to Evaluate |
| --- | --- | --- |
| `v2` returns 200 on readiness before config finishes loading | Pods get traffic early; business errors climb despite Ready | Tighten readiness, add real-path smoke tests |
| Pod serving long request is terminated | Connection reset/timeout, work left incomplete | Graceful drain, timeouts, idempotent resume/retry |
| Cluster lacks capacity for `maxSurge` | New Pods stay Pending, rollout stalls | Increase quota/capacity or adjust rollout plan |
| `v2` uses schema incompatible with `v1` | Old version fails during overlap or post-rollback | Expand–migrate–contract, keep compatibility window |
| Canary has 10% errors while taking 5% traffic | Aggregate error rate looks tiny, easy to miss | Split metrics by version and set isolated gates |

### Part D — Real Rollback Verification

- **Rolling:** run `kubectl rollout undo`, measure recovery time, and re-test order creation/reads.
- **Blue-Green:** switch Service/gateway back to Blue, confirm new requests reach Blue and open ones drain; verify Blue still understands persisted data.
- **Canary:** drop canary route weight to 0, confirm traffic metrics to canary drop; handle any incomplete connections/jobs.

Save evidence for every test: start/end timestamps, active traffic-receiving versions, error/latency charts, DB/queue state, and business operation outcomes. If a system can only “press rollback” without end-to-end verification, resilience is unproven.

### Lab Verification Sheet

| Check | Pre-rollout | During Rollout | Post/Rollback | Verdict |
| --- | --- | --- | --- | --- |
| Request success rate & sample count | Record baseline | Any errors? | Back to normal? | PASS/FAIL |
| p95 latency & timeouts | Record baseline | Compare threshold | Recovered? | PASS/FAIL |
| Ready Pods, endpoints & traffic by release | `v1` | `v1` + `v2` | Expected version? | PASS/FAIL |
| Orders persisted once & readable | Verify | Verify with coexisting versions | Verify post-rollback | PASS/FAIL |
| Long connections & background jobs | Verify | Dropped/lost work? | Resume working? | PASS/FAIL |

**Lab completion criteria:** learners explain why deployment config reduces downtime without guaranteeing zero downtime; collect verification metrics; identify at least one failure mode beyond Pod status; and prove rollback preserves data consistency in the chosen scenario.

## 11. Release Decision Workflow

Before every deployment, answer in order:

1. **Define success:** Which flows cannot drop, which SLOs/SLIs hold, what are error and latency limits?
2. **Verify prerequisites:** Is there enough capacity, accurate readiness/draining, version overlap safety, data compatibility, and release-scoped telemetry?
3. **Pick transition method:** Recreate if downtime is allowed; Rolling when versions overlap safely; Blue-Green when pre-switch full-environment testing is needed; Canary when blast radius must be bounded and data-driven.
4. **Produce evidence:** synthetic load, read/write checks, client/gateway/app measurements, post-switch monitoring.
5. **Prepare fallback:** define stop signals, accountable owner, rollback route, open-connection handling, and old-version data readability.
6. **Scoped conclusion:** state which flows, windows, and traffic volumes were covered, plus any unverified risks.

Do not equate “did not notice downtime” with “proved zero downtime”. A sound deployment strategy creates **safe operational conditions**; a sound release process measures user experience, governs data evolution, and recovers decisively when reality diverges from expectations.
