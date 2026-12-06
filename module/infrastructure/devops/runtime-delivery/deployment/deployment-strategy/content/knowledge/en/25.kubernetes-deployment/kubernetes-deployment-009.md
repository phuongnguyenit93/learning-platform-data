# Distinguishing Replica-Based Canary from Weighted-Routing Canary

> **Chapter:** Kubernetes Deployment  
> **Module:** `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY` — comparing deployment strategies Recreate, Rolling Update, Blue-Green, and Canary by downtime, resources, and risk level. Learners practice traffic shifting, health checks, release observation, data compatibility, and rollback on Kubernetes or cloud.

## Learning Objectives

After this lesson, learners can:

1. Explain two Canary traffic-splitting approaches: Pod/replica count-based and weighted-routing-based.
2. Calculate the candidate endpoint ratio from replica counts and distinguish that ratio from the actual request ratio.
3. Explain why a Kubernetes Service does not provide per-Pod traffic weights.
4. Design a shared Service for stable/canary and two separate Services for weighted routing.
5. Choose a traffic-splitting method based on control requirements, connection types, gateway infrastructure, and operational maturity.
6. Identify the effects of readiness, HPA, session affinity, HTTP keep-alive, HTTP/2, WebSockets, and gRPC streams.
7. Measure actual traffic share by version, evaluate health, and adjust incremental promotion steps.
8. Roll back a Canary safely by scaling down the candidate or setting routing weight to 0.

## 1. Canary Has Two Common Traffic Distribution Approaches

Canary introduces a new version into production with a small slice of workload, observes results, and gradually expands exposure if safety criteria hold. On Kubernetes, two patterns are commonly used:

- **Replica-based Canary:** stable and candidate Pods sit in the same Service's endpoint pool. The Ready Pod count of each version yields a corresponding endpoint share.
- **Weighted-routing Canary:** stable and candidate have separate Services. An Ingress, Gateway API, service mesh, or cloud load balancer splits traffic according to configured weights.

Both approaches may aim to route 5% or 10% of traffic to the candidate, yet their control mechanisms differ. Replica count governs how many endpoints are eligible for selection; routing weight governs distribution ratios at the routing layer supported by the platform.

**Replica ratio is not a guarantee of request ratio.** If a precise traffic share is required for testing, use weighted routing and measure actual observed traffic. Even routing weights must be verified because sticky sessions, connection reuse, retries, and gateway implementation details can make observed distribution diverge from configured percentages.

## 2. How Does Replica-Based Canary Work?

### 2.1. Principle

A Service selects Pods using a label selector. If both stable and canary carry the label matched by the selector, the Service's EndpointSlice contains endpoints from both versions.

Example:

- Stable has 9 Ready Pods.
- Canary has 1 Ready Pod.
- The Service selects both groups.

In total there are 10 Ready endpoints. The candidate share by endpoint count is:

\[
\text{Candidate endpoint share} =
\frac{\text{Canary ready replicas}}
{\text{Stable ready replicas}+\text{Canary ready replicas}}
\]

In this example:

\[
\frac{1}{9+1}=10\%
\]

The 10% figure describes the candidate's endpoint share in the pool. It approximates traffic share only when endpoints have equivalent capacity and the actual distribution mechanism spreads load evenly. Never report this as an exact 10% of requests.

### 2.2. Deployment and Shared Service Structure

Stable and canary share a common label so the Service selects both, while keeping distinct labels to manage versions separately.

Example stable Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-stable
  namespace: production
spec:
  replicas: 9
  selector:
    matchLabels:
      app: catalog-api
      track: stable
  template:
    metadata:
      labels:
        app: catalog-api
        track: stable
        version: v1
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v1
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Candidate Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-canary
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: catalog-api
      track: canary
  template:
    metadata:
      labels:
        app: catalog-api
        track: canary
        version: v2
    spec:
      containers:
        - name: api
          image: registry.example.com/catalog-api:v2
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
```

Shared Service selecting label `app`, omitting `track`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: production
spec:
  selector:
    app: catalog-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Both stable and canary Pods carry `app: catalog-api`, so both can become Service endpoints. The `track` label lets each Deployment manage its own Pods without restricting the shared Service.

If the Service selector accidentally includes `track: stable`, canary Pods will never join the endpoint pool and will receive zero traffic. If the selector matches no labels, the Service has zero Ready endpoints to serve.

### 2.3. Increasing Exposure by Scaling Replicas

Replica counts can be adjusted across stages:

| Stage | Stable Ready | Canary Ready | Candidate endpoint share |
|---|---:|---:|---:|
| Start | 19 | 1 | 5% |
| Expand | 9 | 1 | 10% |
| Continue | 7 | 3 | 30% |
| Nearly complete | 1 | 9 | 90% |
| Promotion done | 0 | 10 | 100% |

Percentages in this table represent endpoint shares by Ready Pod count. They do not guarantee identical shares of requests, sessions, or users.

When replica counts change, EndpointSlice updates and kube-proxy/gateways must converge. Observed ratios may shift gradually rather than instantaneously.

### 2.4. Strengths

- Uses basic Kubernetes Services and Deployments.
- Does not require a gateway supporting weighted routing.
- Can be deployed in simple environments with few moving parts.
- Scales candidate up/down simply by changing replicas.
- Pod readiness automatically removes unready endpoints from the serving pool.
- Easy to reason about for short, stateless HTTP requests across homogeneous Pods.

### 2.5. Limitations

- Controls only endpoint ratio, not exact request ratio.
- Each Pod typically counts as an equal endpoint regardless of CPU, memory, or processing speed differences.
- HPA scaling stable/canary can shift endpoint ratios unexpectedly.
- Clients/connections may pin traffic to one Pod for long periods.
- Impractical when tiny percentages like 1% are needed with small replica counts.
- Difficult to target by user, tenant, header, or cookie.
- Hard to isolate candidate traffic from stable when both sit in a single Service with no higher routing layer.

## 3. Why Does Replica Ratio Not Equal Request Ratio?

### 3.1. Services Select Endpoints Without Per-Pod Weights

A Kubernetes Service provides a stable address and distributes connections across matching endpoints. Service selectors have no field to declare Pod A gets 90% of requests and Pod B gets 10%.

At the data plane, distribution depends on implementation and network path. kube-proxy may use iptables or IPVS; CNIs, proxy sidecars, gateways, and cloud load balancers may also participate. Inspect the exact cluster setup in use.

Along many common network paths, a backend is chosen when a connection is established. Consequently, the number of requests flowing over different connections can vary wildly.

### 3.2. Keep-Alive and HTTP/2

For example, a client opens a single HTTP/2 connection to one Pod and multiplexes thousands of requests over that connection. When backend selection occurs at connection setup, subsequent requests on that connection continue hitting the same backend.

Therefore:

- 10% candidate endpoints does not guarantee 10% candidate HTTP requests.
- Some connections carry far more requests than others.
- HTTP/2 multiplexing can skew request counts dramatically relative to connection counts.
- gRPC streaming and WebSockets hold connections open for extended durations.

For workloads dominated by long-lived connections, replica counts are an even poorer proxy for message share or traffic duration.

### 3.3. Heterogeneous Pod Capacity

Suppose stable Pods have 2 CPUs and canary Pods have 1 CPU. Although each Pod represents one endpoint, their processing capacities differ.

Conversely, a canary running a new image might consume more CPU per request. When traffic splits by endpoint count, candidate Pods can overload before reaching the intended request share.

Monitor:

- Requests/second per Pod.
- CPU and throttling.
- Memory/GC.
- Active connections.
- Queue depth.
- Latency and error rate by version.
- Dependency calls per operation.

### 3.4. Session Affinity

If a Service enables `ClientIP` session affinity, connections from the same client IP keep routing to the same endpoint while affinity lasts. A NAT gateway or corporate proxy can cause many users to share a single IP.

This skews replica-based distribution even further. Cookie affinity at an ingress/gateway can likewise pin users to one version longer than endpoint ratios suggest.

### 3.5. Readiness and Endpoint Counts

Unready Pods are normally excluded from regular serving endpoints. Calculations must therefore use actual Ready Pod counts, not merely desired replicas in the Deployment spec.

Example:

- Stable desired replicas: 9, yet only 8 Ready.
- Canary desired replicas: 1, yet not Ready.
- Actual endpoint pool: 8 stable and 0 canary.

Actual candidate share is 0%, even though the Deployment spec shows 1 canary replica.

Always distinguish desired replicas, available replicas, ready endpoints, and actually observed traffic.

## 4. How Does Weighted-Routing Canary Work?

### 4.1. Principle

In weighted routing, stable and candidate sit behind two separate backends:

- The stable Service selects only stable Pods.
- The canary Service selects only candidate Pods.
- A Gateway/Ingress/service mesh distributes traffic across backends according to weights.

Example 90/10 configuration:

- Stable weight = 90.
- Canary weight = 10.
- Total weight = 100.

The Gateway can split requests according to configured L7 ratios. Real observed ratios depend on implementation, session affinity, retries, connection reuse, and route scope.

### 4.2. Two Separate Services

Stable Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-stable
  namespace: production
spec:
  selector:
    app: catalog-api
    track: stable
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Canary Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-canary
  namespace: production
spec:
  selector:
    app: catalog-api
    track: canary
  ports:
    - name: http
      port: 80
      targetPort: 8080
```

Each Service places only Pods of its matching track into its EndpointSlice. The Gateway chooses between the two Services.

### 4.3. Gateway API `HTTPRoute` Example

Illustrative example using Gateway API:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: catalog-api
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: networking
  hostnames:
    - catalog.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: catalog-stable
          port: 80
          weight: 90
        - name: catalog-canary
          port: 80
          weight: 10
```

In Gateway API, `backendRef` weights express relative proportions between backends within the same rule; e.g., 90 and 10 yield a 90/10 target split. Verify that your Gateway controller supports this feature and check how it handles backend failures, retries, session affinity, connection reuse, and cross-namespace references.

If the controller does not support or only partially implements the feature, the configuration may be rejected or behave unexpectedly. Verify `Accepted`/`Programmed` route conditions before assuming traffic shifting succeeded.

### 4.4. Service Mesh Example

A service mesh can provide similar weighted routing. For instance, a VirtualService might configure stable 90 and canary 10 and increment gradually across steps.

Whether using Gateway API, a service mesh, or a cloud load balancer, verify:

- Whether weight applies per request or per connection.
- Whether cookies/headers/consistent hashing are supported.
- Whether retries can resend a failed request to the other version.
- How backend health affects effective weights.
- How fast route updates propagate to proxies.
- Whether route config versions can be inspected per proxy.

Never assume all ingress controllers or load balancers share identical semantics.

## 5. Comparing the Two Canary Approaches

| Criterion | Replica-based | Weighted routing |
|---|---|---|
| Splitting mechanism | Stable/canary endpoint counts | Weights at gateway/proxy |
| Request ratio control | Indirect, approximate | More direct at routing layer |
| Required infrastructure | Kubernetes Service/Endpoints | Gateway, service mesh, or LB supporting weights |
| Accuracy | Depends on connections and Pod capacity | Depends on routing implementation and session behavior |
| Small increments | Constrained by replica count | Can configure 1%, 5%, 10% if platform supports |
| HPA | Changing replicas shifts ratio | Can scale capacity independently while holding weights |
| Long-lived connections | Easily skews request/message share | Weight may apply only when opening connections/sessions |
| User/tenant targeting | Inconvenient | Can support headers, cookies, identity, or hashes |
| Complexity | Lower | Higher; adds routes/control plane |
| Rollback | Scale candidate to 0 or drop endpoints | Set candidate weight to 0 or remove backend |
| Best suited for | Simple workloads needing rough splits | Releases needing controlled exposure and clear analysis |

### 5.1. Do Not Confuse `maxSurge` with Traffic Weight

Kubernetes Deployment RollingUpdate has fields like `maxSurge` and `maxUnavailable`. These govern how many new/old Pods can coexist during a rollout.

- `maxSurge` is not a candidate traffic percentage.
- `maxUnavailable` is not a stable request percentage.
- The controller adjusts ReplicaSets toward desired state.
- Services select Ready endpoints matching their selectors.

During a Deployment RollingUpdate, Pods from old and new ReplicaSets can sit behind one Service briefly. The old/new Pod ratio may influence connection distribution, yet it is not a weighted routing policy guaranteeing request proportions.

If you need to pause at 5% Canary, observe metrics, and then decide whether to advance to 20%, use orchestration built to hold the candidate at explicit steps rather than treating `maxSurge` as a traffic percentage.

## 6. Choosing the Right Approach

### 6.1. Choose Replica-Based When

- Workloads consist mostly of short HTTP requests.
- Pods share roughly equivalent resources and throughput.
- Exact request percentages are unnecessary.
- Approximate distribution is acceptable.
- No user/tenant targeting is required.
- You want to keep Kubernetes architecture minimal.
- Replica counts are large enough for acceptable step sizes.

This suits internal smoke/canary tests or stateless services with relatively uniform traffic distribution.

### 6.2. Choose Weighted Routing When

- Precise traffic slices like 1%, 5%, 10%, 25% are needed.
- You want replica capacity decoupled from exposure percentage.
- Grouping by header, cookie, tenant, or identity is required.
- Stable and candidate have differing capacities.
- You need to pause between promotion steps.
- Gateway/service mesh/LB support and route observability exist.
- Traffic must split cleanly between two backends independent of endpoint counts.

Weighted routing usually works better for controlled Canary evaluations, provided gateway operations and routing behaviors are tested.

### 6.3. Combining Both Approaches

A system can use weighted routing for traffic control alongside HPA/replicas to provision capacity per backend.

Example:

- Stable Service has 10 Pods.
- Canary Service has 3 Pods.
- Gateway splits 95/5.
- HPA scales canary when CPU/requests or concurrency rise.
- Weights increase only when metrics and capacity gates pass.

In this model, replica count governs backend capacity; routing weight governs exposure. Both variables are controlled independently.

## 7. Impact of HPA and Autoscaling

### 7.1. With Replica-Based Canary

Suppose stable has 9 Pods and canary has 1 Pod. Initial candidate endpoint share is 10%.

If HPA scales stable up to 18 Pods while canary stays at 1 Pod:

\[
\frac{1}{18+1}\approx 5.26\%
\]

Candidate endpoint share drops to about 5.26%.

If HPA scales canary from 1 to 3 while stable stays at 9:

\[
\frac{3}{9+3}=25\%
\]

Candidate endpoint share jumps to 25% without any promotion decision.

Thus, independent autoscaling can shift exposure unintentionally. You must:

- Track desired/ready replicas for each track.
- Enforce policies preventing HPA from skewing candidate ratios out of bounds.
- Use a controller coordinating replica ratios if relying on this method.
- Measure actual request share by version.
- Set a capacity floor so the candidate isn't overloaded.

### 7.2. With Weighted Routing

If the Gateway holds weight at 95/5 while HPA scales canary from 2 to 4 Pods, the routing target at the gateway remains 5%. Meanwhile, extra canary Pods add backend capacity.

This holds only when weights live at the routing layer and routes do not automatically adjust by endpoint count. The candidate can still overload if 5% of traffic exceeds its Pods' capacity or if a heavy tenant/cohort generates skewed load.

### 7.3. Capacity Planning

Do not choose weights based solely on percentages. Estimate:

- Peak request rate for the candidate cohort.
- CPU/memory per request.
- Dependency call rate.
- Concurrent connections/streams.
- Queue depth and background work.
- Headroom for retries or failovers.
- Remaining stable capacity while the candidate serves traffic.

A 5% Canary on a 100,000 RPS service still sends 5,000 RPS. A small percentage does not imply small load.

## 8. Readiness, EndpointSlice, and Service Selectors

### 8.1. Readiness Determines Endpoint Eligibility

A Pod can be `Running` while not yet `Ready`. Services normally place only eligible endpoints into the Ready endpoint set. Therefore, Deployment replica counts differ from live endpoints.

In Canary, readiness must verify minimum requirements to serve traffic:

- Required config loaded.
- Mandatory dependencies reachable.
- Schema/protocol compatible.
- Cache warmed up if required.
- Listeners and handlers ready.
- Not draining.

Do not substitute readiness for business health analysis. A Pod can be Ready while the candidate returns wrong business results or elevated latency.

### 8.2. Check Selectors Carefully

The two approaches require different selectors:

- Replica-based: one Service selecting a shared label across both stable and canary.
- Weighted routing: two separate Services, each selecting its exact track.

Misconfigured selectors can cause:

- Candidate receiving zero traffic.
- Stable and canary mixing behind one Service unintentionally.
- Canary Service accidentally matching stable Pods.
- Endpoint counts diverging from replica counts.
- Traffic landing on Pods running the wrong version.

Inspect actual EndpointSlices and Pod labels before starting promotion.

### 8.3. Pod Termination and Connection Draining

When scaling candidate down or replacing Pods, endpoints leave the Service while existing connections may stay alive depending on proxy/network paths. WebSockets, gRPC streams, and HTTP keep-alive require graceful draining.

Before scaling to 0:

- Stop accepting new connections.
- Put Pods into draining/NotReady state.
- Let in-flight requests complete within limits.
- Send close/`GOAWAY` frames where protocols support them.
- Monitor active connections and forced closures.
- Confirm clients reconnect or retry safely.

## 9. Sticky Sessions, User Targeting, and Long-Lived Traffic

### 9.1. Connection-Based Distribution

A gateway may pick a backend when opening a connection. With HTTP/2, one connection carries many requests; with WebSocket/gRPC streaming, connections persist long-term.

Know at what granularity weights apply:

- Per request.
- Per connection.
- Per session.
- Per user or tenant.
- Per TCP flow.

If a gateway selects backends only at connection creation, a 10% weight can send 10% of new connections to canary while actual message/request shares differ substantially.

### 9.2. Sticky Sessions

Sticky sessions pin a user/session to the same backend or version for a period. This keeps user experience consistent, though traffic is no longer an independent per-request coin flip.

Determine:

- Which cookie/header drives affinity.
- Affinity TTL.
- Whether reconnects preserve assignment.
- Failover behavior when a backend turns unhealthy.
- Whether session state is compatible between stable and candidate.
- How a user with multiple devices/sessions is bucketed.

### 9.3. Targeting by Tenant or Cohort

If Canary requires targeting specific tenants, random 5% weighted routing will not reliably select the intended tenants. Use consistent hashing or header/identity policies so a given tenant stays in the same cohort.

Ensure:

- Stable assignment.
- No sensitive data placed in unprotected headers.
- Authorization is verified before trusting identity headers for routing.
- Large tenants do not unexpectedly overwhelm candidate capacity.
- Ability to exclude a cohort or disable exposure upon errors.

## 10. Configuring Routing and Stepping Traffic Incrementally

### 10.1. Promotion Schedule

An illustrative promotion schedule:

| Step | Canary weight | Example observation window | Decision |
|---|---:|---:|---|
| Smoke | 0% user traffic | Internal checks | Proceed only if health passes |
| Small Canary | 1% | 10–15 min and sufficient samples | Check errors/latency |
| Canary | 5% | 15–30 min and sufficient samples | Check business guardrails |
| Expand | 10% | 30 min or load-dependent | Check dependencies/capacity |
| Expand | 25% | Per SLO and sample size | Promotion gate |
| Expand | 50% | Covers required peak window | Promotion gate |
| Complete | 100% | Once sufficient evidence holds | End Canary |

Durations and weights are examples. Low-traffic services need longer windows for adequate sample sizes. High-risk data or payment releases need tighter guardrails and formal approvals.

### 10.2. Controlled Weight Updates

When changing weights:

1. Check current route and release ID.
2. Verify stable/canary Services have Ready endpoints.
3. Verify candidate capacity covers the new step.
4. Update weights.
5. Wait for controller/proxy convergence.
6. Measure actual traffic share by version.
7. Watch health and business guardrails.
8. Increase further only when data is sufficient and criteria pass.

Do not send back-to-back patches without waiting for route convergence. If reconciliation lags, later updates can overwrite state or obscure which weight is active.

### 10.3. Pause

Pausing holds the current weight—say 5%—during investigation. If hard guardrails break, drop candidate to 0 or roll back per runbook.

Pausing does not automatically mean stable is healthy. Check both stable and shared dependencies, since the candidate can cause spillover effects.

## 11. Measuring Actual Traffic Share

Never deduce actual traffic solely from replica counts or configured weights. Measure by version.

### 11.1. Metrics to Collect

- Request count by application version.
- Request count by route/backend.
- Connection count by version.
- Active WebSocket/gRPC streams by version.
- Request rate and error rate.
- Latency histograms (p50/p95/p99).
- Retries and timeouts.
- Business successes/failures.
- CPU, memory, and saturation per backend.
- Dependency latency/load.

### 11.2. Observation Formula

\[
\text{Observed candidate request share} =
\frac{\text{Requests served by candidate}}
{\text{Requests served by stable}+\text{Requests served by candidate}}
\]

Compute separately for the same population, route, and time window. Exclude health checks, internal tests, or synthetic traffic from the denominator unless part of the experiment population.

If a request retries from canary over to stable, track the logical operation and individual attempts separately to avoid misinterpreting exposure.

### 11.3. Comparing Expected vs. Observed

Example:

| Metric | Expected | Observed |
|---|---:|---:|
| Candidate routing weight | 10% | 10% |
| Candidate request share | ~10% | 7.8% |
| Candidate connection share | ~10% | 12.4% |
| Candidate error rate | Within guardrail | 0.9% |
| Stable error rate | Baseline | 0.3% |

Illustrative numbers. Differences between request share and connection share can stem from connection reuse, session affinity, or uneven traffic mix. Investigate root causes before assuming the gateway is misconfigured.

### 11.4. Safe Version Labeling

Metrics need release/version, route/backend, environment, and endpoint class. Never put raw user IDs, tokens, or session secrets into metric labels due to cardinality and privacy.

For cohort analysis, use bounded-cardinality cohort IDs alongside properly access-controlled logs/traces.

## 12. Guardrails and Promotion Criteria

### 12.1. Technical Guardrails

- HTTP 5xx and timeouts.
- p95/p99 latency.
- CPU throttling and memory pressure.
- Pod restarts/OOMs.
- Connection saturation.
- Database CPU/connection pools.
- Cache misses/evictions.
- Queue lag.
- Retry rate.
- Dependency errors.

### 12.2. Business Guardrails

- Checkout/payment success.
- Valid order creation rate.
- Inventory mismatches.
- Duplicate/lost events.
- Operation success ratio.
- Data reconciliation.
- Authorization failures or data isolation violations.

### 12.3. Decisions

- **Promote:** adequate sample size, health and business guardrails met, observed traffic reasonable, capacity headroom intact.
- **Pause:** routing still converging, missing telemetry, insufficient samples, or inconclusive signals requiring investigation.
- **Rollback:** hard guardrail breached, data/security defect, or candidate degradation exceeding thresholds.

Never promote just because the candidate received less traffic than expected and thus had fewer absolute errors. Compare error rates against matching denominators.

## 13. Rolling Back Canary by Method

### 13.1. Replica-Based Rollback

When stable and canary share a Service endpoint pool:

1. Stop increasing candidate replicas.
2. Confirm stable has capacity to retake full traffic.
3. Scale canary to 0 or remove candidate from the selector per procedure.
4. Wait for EndpointSlice updates so routes stop picking candidate for new connections.
5. Drain active connections.
6. Monitor stable health and reconnects/retries.
7. Retain candidate artifacts/logs for investigation if needed.

Simply scaling canary to 0 does not close existing connections until Pods finish terminating. Do not wipe resources before draining completes.

### 13.2. Weighted-Routing Rollback

1. Set candidate weight to 0 or remove the canary backend from the route per policy.
2. Confirm the Gateway/controller marked the updated route `Accepted` and `Programmed`.
3. Verify observed candidate request share drops near 0.
4. Check retries, sticky sessions, and existing connections.
5. Drain candidate connections.
6. Retain candidate Service/Pods briefly if needed for debugging.
7. Scale candidate to 0 once safe.

Setting weight to 0 stops new traffic through that route, yet does not migrate established connections or close live streams.

### 13.3. Data Compatibility

Traffic rollback does not reverse data written by the candidate. Before rolling back, determine:

- Did the candidate create new schemas/data?
- Can stable read that data?
- Are emitted events/messages compatible?
- Were irreversible payment or workflow side effects triggered?
- Is a forward fix or compensation required?

## 14. Common Mistakes

1. **Treating 1 out of 10 Pods as exactly 10% of requests.** That is only ideal endpoint share; measure requests by version.
2. **Using one Service whose selector only matches stable.** Candidate gets zero endpoints; check selectors and EndpointSlices.
3. **Using the same Service selector for weighted routing.** Gateway cannot separate the two backends; create dedicated stable/canary Services.
4. **Confusing `maxSurge` with traffic weight.** `maxSurge` controls Pod count during rollout; use routing policy for request splits.
5. **Ignoring readiness.** Desired replicas do not equal ready endpoints; count actual endpoints.
6. **Letting HPA shift replica ratios unintentionally.** Candidate exposure changes under autoscaling; decouple capacity from routing or coordinate HPA.
7. **Assuming HTTP/2 spreads requests evenly across Pods.** Connection reuse pins many requests to one backend; measure both requests and connections.
8. **Overlooking WebSocket/gRPC streams.** Traffic can persist on the candidate after weights change; plan controlled drain and reconnect.
9. **Ignoring session affinity.** User groups stay pinned to one version; understand TTLs and assignments.
10. **Increasing weights when candidate lacks capacity.** Backend overloads; check RPS, concurrency, and dependency headroom.
11. **Reading configured weight as observed share.** Routes may still be converging or traffic mix skewed; verify with metrics/logs.
12. **Looking only at absolute error counts.** Candidate receives less traffic and fewer raw errors; compare error rates and business outcomes.
13. **Not waiting for Gateway `Programmed`.** Traffic may still follow old config; inspect status and proxy propagation.
14. **Setting canary weight to 0 and deleting Pods immediately.** Existing connections may break; execute graceful drain.
15. **Failing to keep stable capacity.** On rollback, stable lacks headroom for 100% traffic; preserve capacity.
16. **Splitting weight per request while evaluating per user without sticky assignment.** Users hit both versions; align bucketing unit with evaluation.
17. **Canary and stable using incompatible schemas.** Rollback breaks even after routes revert; use expand-contract and compatibility tests.
18. **Checking only health endpoints.** Ready Pods do not guarantee valid business logic; monitor business guardrails.

## 15. Practical Example: Canarying Catalog API from v1 to v2

### 15.1. Context

Catalog API runs on Kubernetes. Stable v1 has 10 Pods. Candidate v2 modifies search queries and result caching. The goal is exposing the candidate to partial traffic, observing latency and search correctness, and ramping up gradually.

### 15.2. Approach A — Replica-Based

- Stable Deployment: 9 Pods.
- Canary Deployment: 1 Pod.
- Shared Service selecting `app: catalog-api`.
- Theoretical endpoint share: 10% candidate.

Steps:

1. Create candidate Deployment and wait for readiness.
2. Verify Service selector matches both stable and canary.
3. Inspect EndpointSlice and verify each endpoint's version.
4. Monitor request share, connection share, and RPS by version.
5. Check CPU, memory, latency, and cache hit/miss ratios.
6. If healthy, scale canary to 2 Pods and recalculate endpoint share.
7. Adjust stable replicas deliberately to hold total capacity steady.
8. Once candidate satisfies guardrails, continue promotion or transition to serving full traffic.

Caveat: 1/10 endpoints does not guarantee 10% of requests. If HPA scales stable or canary, endpoint ratios shift.

### 15.3. Approach B — Weighted Routing

- Stable Deployment behind Service `catalog-stable`.
- Canary Deployment behind Service `catalog-canary`.
- Gateway API `HTTPRoute` splitting 95/5.
- HPA scales each Deployment independently by load.

Steps:

1. Create two Deployments and two Services with isolated selectors.
2. Wait for stable/canary endpoints to become Ready.
3. Configure route: stable 95, canary 5.
4. Confirm Gateway route `Accepted`/`Programmed`.
5. Measure observed request share and connection share.
6. Check search latency, result correctness, cache behavior, and dependency load.
7. Increment weights through 10%, 25%, 50% as guardrails pass.
8. Bring candidate to 100% once release criteria pass and promotion is approved.

Advantage: HPA does not alter gateway-configured weights. Still ensure candidate has enough Pods to handle corresponding request volume.

### 15.4. Comparing Observed Results

| Question | Replica-based | Weighted routing |
|---|---|---|
| How many endpoints does candidate get? | Calculated from Ready Pods | From candidate Service |
| How many requests does candidate get? | Must measure; cannot infer accurately | Measure to verify actual effective weight |
| What does HPA change? | Can alter endpoint ratio | Adjusts capacity without altering route weight |
| Can you select 5% of requests? | Hard to achieve accurately with few replicas | Configurable if gateway supports it |
| Can you target tenants? | Inconvenient | Possible via policy/hash/identity |
| Rollback | Scale candidate to 0 | Set weight to 0 / drop backend |

### 15.5. Stop Criteria

Pause or roll back if:

- Search result correctness drops.
- p95/p99 breaches SLO.
- Candidate CPU throttling or memory pressure rises.
- Cache hit rate drops sharply and database overloads.
- Observed share diverges from expectations persistently.
- Candidate breaks older client versions.
- Stable lacks capacity when reclaiming traffic.

## 16. Pre-Canary Checklist

| Item | Verification question | Evidence |
|---|---|---|
| Canary model | Replica ratio or weighted route? | Rollout design |
| Scope | Stable/candidate in same environment/region? | Deployment manifests |
| Labels | Are stable/canary selectors exact? | Pod labels |
| Services | Shared Service or two separate Services? | Service manifests |
| Endpoints | Does EndpointSlice contain expected Ready Pods? | Endpoint inventory |
| Routing | Does Gateway/controller support weights? | Route status |
| Semantics | Does weight apply per request, connection, or session? | Controller behavior test |
| Capacity | Can candidate sustain expected traffic? | Load test |
| HPA | Could autoscaling alter exposure? | HPA policy |
| Affinity | Do sticky sessions/hashes affect cohorts? | Routing policy |
| Long-lived | Do WebSockets/gRPC/HTTP2 have drain/reconnect plans? | Integration test |
| Observability | Are request/connection counts split by version? | Dashboard |
| Guardrails | Are technical and business thresholds set? | SLO/experiment plan |
| Promotion | Are weight/replica steps and observation windows defined? | Rollout schedule |
| Rollback | Can candidate drop to 0 safely? | Rollback runbook |
| Data compatibility | Can stable read data created by candidate? | Compatibility test |

## 17. Self-Check Questions

**Question 1.** Do 9 stable Pods and 1 canary Pod mean the candidate receives exactly 10% of requests?

*Answer hint:* No. That is a 10% endpoint share based on Ready Pods. Connection distribution, HTTP/2 reuse, session affinity, and Pod capacity can make request share differ.

**Question 2.** Why does weighted routing require two separate Services?

*Answer hint:* The Gateway needs two independent backends to assign weights. The stable Service selects stable Pods; the canary Service selects candidate Pods.

**Question 3.** Is `maxSurge` a traffic percentage?

*Answer hint:* No. `maxSurge` controls extra Pods during RollingUpdate; traffic distribution still depends on endpoints and the routing layer.

**Question 4.** HPA scales stable from 9 to 18 Pods while canary remains at 1 Pod. How does replica-based candidate share change?

*Answer hint:* From 1/10 = 10% down to 1/19, roughly 5.26% endpoint share. Actual request share still requires measurement.

**Question 5.** With 95/5 weighted routing, HPA scales canary from 2 to 4 Pods. What changes?

*Answer hint:* Candidate capacity increases; gateway weight remains 5% as long as the route is unchanged. Verify gateway semantics and actual observed share.

**Question 6.** Why do gRPC streams or WebSockets cause request ratios to diverge from connection ratios?

*Answer hint:* One long-lived connection can carry many messages/requests. Backends are usually picked at connection establishment, so connection counts do not reflect request or byte volume.

**Question 7.** After setting canary weight to 0, can Pods be deleted immediately?

*Answer hint:* Not by default. Existing connections may persist; confirm route convergence, drain streams, and verify client reconnect behavior.

**Question 8.** When should weighted routing be preferred over replica-based Canary?

*Answer hint:* When precise exposure ratios, small steps, cohort targeting, or capacity decoupled from traffic share are needed, and a supporting gateway/service mesh plus proper observability exist.

## Conclusion

Replica-based Canary uses Ready Pod ratios in an endpoint pool to approximate exposure. It is simple yet cannot precisely govern request share; HTTP keep-alive, HTTP/2, long-lived connections, session affinity, Pod capacity, and HPA can all pull real ratios away from replica ratios.

Weighted-routing Canary isolates stable and candidate into two backends and uses a Gateway, service mesh, or load balancer to control traffic weights. It fits scenarios needing structured step promotions or cohort targeting, provided controller weight support is verified and actual traffic is measured after route convergence.

Choose based on required precision, topology, and operational maturity. Use replica counts to manage capacity; use routing weights to manage exposure when supported by the platform. In both cases, track traffic by version, readiness, SLOs, business correctness, and compatibility. When rolling back, shift new traffic back to stable, drain active connections, and check data side effects before ending Canary.
