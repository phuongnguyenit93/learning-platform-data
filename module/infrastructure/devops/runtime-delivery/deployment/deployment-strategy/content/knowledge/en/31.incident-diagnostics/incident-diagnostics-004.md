# Investigating Actual Canary Traffic Share Deviating from Configured Weights

In module `DEVOPS_RUNTIME_DELIVERY_DEPLOYMENT_DEPLOYMENT_STRATEGY`, Canary limits exposure of a new version by shifting a fraction of traffic to the candidate, then observing error rate, latency, health, and business outcomes before increasing the share. A configuration like 95% stable / 5% candidate describes the **desired routing weight** at one point in the system. It does not guarantee that every measurement window, caller group, region, or request type will see exactly 5% of actual requests reach the candidate.

When dashboards show the candidate receiving 8% or only 1% while configured for 5%, the operations team must determine whether the deviation stems from statistical variance, measurement scope, session/connection affinity, retries, route rules, endpoint health, geography, capacity, or telemetry. Adjusting weights based solely on aggregate numbers without understanding the cause can expose the candidate to more traffic than intended, misjudge quality, or inadvertently overload stable.

This lesson covers weighted routing semantics, calculating expected ratios and statistical variance, common reasons observed share diverges from desired weight, hop-by-hop investigation procedures, verifying executed versions, metric/log queries, and remediation runbooks. Learners will practice on Kubernetes service mesh or gateway/cloud routing and decide when to proceed, hold, reduce exposure, or abort a Canary.

## 1. Desired Weight and Observed Traffic Share Are Two Different Quantities

Suppose a router is configured for 95% stable and 5% candidate. That is the desired weight at the router. Observed share is the proportion of actual requests recorded at a specific measurement point.

| Concept | Meaning | Example |
|---|---|---|
| Desired weight | Proportion/priority configured at the routing layer | Candidate 5, stable 95 |
| Assigned traffic | Requests for which the router selected an upstream/version | Gateway selects candidate for a request |
| Observed request share | Proportion of requests reaching each backend version per telemetry | Candidate receives 8% of requests at backend |
| Completed request share | Proportion of requests completed by each version | Candidate completes 6% due to differing timeouts/retries |
| Business transaction share | Proportion of business transactions processed by a version | Candidate handles 4% of valid payment attempts |

These ratios can differ because they are measured at different stages. For instance, a gateway may assign 5% of initial requests to candidate, while failed requests retry onto stable; in that case, assigned share, backend attempt share, and completed share will not match.

### 1.1. Weighted Routing Is Typically a Relative Ratio

Given weights \(w_i\), the expected selection probability/distribution ratio for destination \(i\) under an independent per-request selection model is:

\[
p_i=\frac{w_i}{\sum_j w_j}
\]

With stable weight 95 and candidate weight 5:

\[
p_{candidate}=\frac{5}{95+5}=0.05=5\%
\]

A 95/5 weight does not mean the router guarantees strictly 95 stable requests and 5 candidate requests in every group of 100 requests. It usually represents an expected selection probability or relative ratio per the routing product's semantics. Read the documentation of your gateway, service mesh, or cloud platform to know whether weights apply per request, connection, session, invocation, or another unit.

### 1.2. Weights Are Not a Distribution Guarantee per Caller

If 5% of system-wide traffic goes to candidate, a small caller group may receive 0%, 10%, or 20% over a short window due to small sample sizes or routing affinity. Do not infer that every caller, tenant, route, or region receives 5% unless the system uses a distribution algorithm scoped to each group.

### 1.3. Role of Weighted Routing Across the Four Strategies

| Strategy | How Versions Shift | Is Traffic Weighting Needed? | What to Observe |
|---|---|---|---|
| Recreate | Stop old workload, then start new workload | Usually no; traffic may be interrupted during switch | Endpoint availability, downtime, and when new version receives requests |
| Rolling Update | Replace Pods in batches within the same workload | Not necessarily; Service can distribute to Ready Pods of both revisions | Request share by version, readiness, and mixed-version compatibility |
| Blue-Green | Maintain two environments, then cut over route from Blue to Green | Typically near 0/100 switch; weights may be used if gateway supports gradual cutover | Active route, propagation, in-flight requests, and observed share post-cutover |
| Canary | Expose candidate to a small share, then ramp gradually | Yes; weight is one mechanism to bound exposure | Desired weight vs. assigned/observed share at the exact routing layer |

Hence, weight deviation is primarily prominent in Canary or Blue-Green with gradual cutover. For Rolling Update, still measure request share by version without assuming replica ratio equals request ratio.

## 2. Statistical Variance Under Random Traffic Distribution

If each request is selected independently with probability \(p\), the number of candidate requests in \(N\) requests can be modeled with a binomial distribution:

\[
X\sim Binomial(N,p)
\]

Expected value and standard deviation:

\[
E[X]=Np
\]

\[
SD[X]=\sqrt{Np(1-p)}
\]

At 5% candidate weight:

| Total Requests in Window | Expected Candidate | Approx. Standard Deviation | Interpretation |
|---:|---:|---:|---|
| 100 | 5 | 2.18 | Deviations of a few requests are normal |
| 1,000 | 50 | 6.89 | Ratio stabilizes somewhat but still fluctuates |
| 10,000 | 500 | 21.79 | Persistent large deviations warrant investigation |
| 100,000 | 5,000 | 68.92 | Relative fluctuation is small if requests are independent and same-scope |

For example, 8 candidate requests out of 100 equals 8%, which is not enough to conclude the router is misconfigured. Out of 10,000 requests, 800 candidate requests versus an expected 500 is a large discrepancy; inspect routing and measurement.

### 2.1. Standard Error of the Proportion

For observed candidate proportion \(\hat p=X/N\), the approximate standard error is:

\[
SE(\hat p)=\sqrt{\frac{p(1-p)}{N}}
\]

At 5% weight and \(N=100\), standard error is roughly 2.18 percentage points. At \(N=10,000\), standard error drops to about 0.218 percentage points. When \(N\) is small, avoid reacting to short windows by repeatedly tweaking weights.

Operational dashboards should display candidate count, total count, observed share, expected count, and confidence intervals. Use a Wilson interval for binomial proportions, especially at low rates or small samples; avoid relying solely on normal approximations when candidate counts are very small.

### 2.2. Conditions for Using the Binomial Model

This model only fits when requests are chosen nearly independently, with equal probability, within the same routing scope, and counted accurately at the same measurement point. It breaks down when:

- Routing is hashed by client/session/connection.
- Traffic is split by region or cohort with separate ratios.
- Requests have retries/hedging generating multiple upstream attempts.
- The router ejects unhealthy endpoints or limits concurrency.
- Some routes fall outside the Canary rule.
- Caches return responses without calling backends.
- Metrics drop samples or mislabel versions.

In those cases, stratify the data and check routing semantics rather than relying on a simple statistical calculation.

## 3. Identifying the Exact Traffic Unit Being Measured

A very common cause is desired weight and observed share using two different denominators. Before investigating infrastructure, align on what "one request" means.

| Unit | Where Counted | Can Deviate Due To |
|---|---|---|
| Incoming request | CDN, API gateway, or edge | Cache, WAF, auth rejection, non-Canary routes |
| Matched request | After applying route predicates | Path/method/header/host filters and route priority |
| Assigned upstream request | Router after choosing destination | Retries, failover, or requests canceled after selection |
| Backend attempt | At each Pod/function/version | Retries generating multiple attempts per logical request |
| Completed response | After backend returns result | Timeouts, client disconnects, gateway-replaced responses |
| Unique business transaction | Business service or event store | Idempotency, duplicates, validation, and transaction outcomes |
| Bytes/connections/concurrency | Network/runtime | Request size, keep-alive, stream duration, and varying processing times |

If the gateway counts 100,000 incoming requests yet only 60,000 match the Canary route, candidate share must be computed against 60,000 matched requests, not 100,000 incoming requests. If the backend counts retry attempts while the gateway counts logical requests, the two ratios cannot be compared directly either.

### 3.1. Choosing One Primary Metric for Routing Share

For HTTP request/response workloads, a commonly useful definition is:

\[
ObservedShare_{candidate}=\frac{MatchedRequestsRoutedToCandidate}{AllMatchedRequests}\times100\%
\]

Count at the routing layer right after route selection, before retries or response completion alter counts. In parallel, track backend attempts and completed requests to understand the impact of retries/errors.

For queues/streams, the appropriate unit may be messages, batches, partitions, or invocations. For serverless aliases, use the executed version from runtime/platform context. Never substitute request counts for business transaction counts if one request spawns multiple transactions or vice versa.

## 4. Diagram of Points Where Ratios Can Shift

Traffic typically traverses multiple layers before reaching a version:

```mermaid
flowchart LR
    A[Caller] --> B[DNS / CDN / WAF]
    B --> C[API Gateway / Edge Router]
    C --> D[Ingress / Load Balancer]
    D --> E[Service Mesh / Canary Router]
    E --> F[Stable endpoints]
    E --> G[Candidate endpoints]
    F --> H[Application telemetry]
    G --> H
    H --> I[Metrics / Logs / Traces]
```

A system might apply weights at the gateway, while the service mesh applies another routing rule downstream. If both layers split traffic, the final share can be the product of multiple distributions. For example, the gateway sends 10% to a candidate cluster, and the mesh inside that cluster sends only 50% to candidate Pods; the actual candidate share of total incoming traffic depends on how clusters and routes are wired together.

Clearly designate **one authoritative routing layer** for the Canary and document whether remaining layers forward, filter, or split traffic.

## 5. Common Causes of Observed Share Deviating from Desired Weight

### 5.1. Traffic Not Matching the Canary Route

Weights usually apply only to requests matching a specific route. Other requests may pass through stable or a default route.

Check:

- Host, path, HTTP method, header, query, or source matching.
- Route ordering and rule precedence; broad rules placed earlier can capture requests before the Canary rule.
- Whether the route applies to all regions, API versions, and caller groups.
- Whether OPTIONS/preflight, health checks, static content, and internal routes are excluded from scope.
- Whether a default route sends traffic directly to stable/candidate.

Do not divide one route's candidate share by total gateway traffic if many routes do not participate in the Canary.

### 5.2. Session Affinity, Consistent Hashing, and Sticky Routing

Some routers keep clients/sessions on the same backend to preserve session state. A single caller can then send thousands of requests to candidate or stable after one initial assignment.

Common forms of affinity:

- Cookie-based sticky sessions.
- Source IP hashing.
- Consistent hashing by header, tenant, or user key.
- Session affinity at the load balancer/service mesh.
- Connection-level balancing rather than request-level balancing.

If 5% of clients are assigned to candidate yet each client generates vastly different request volumes, candidate request share can be much higher or lower than 5%. This is not necessarily a weight error; it may be a consequence of cohort assignment.

With gRPC, WebSockets, HTTP/2, or long-lived keep-alive connections, one connection can carry many requests/streams. If the router picks upstream at connection open time, weight changes will not redistribute requests on existing connections.

### 5.3. Retries, Hedging, and Failover

One logical request can generate multiple upstream attempts:

- Gateway retries a failed candidate attempt onto stable.
- Retry policy retries the same candidate.
- Hedged requests send concurrently to multiple upstreams.
- Failover shifts requests away from failing zones/regions or endpoints.
- Clients self-retry on timeout, creating new requests.

Thus, gateway logical request share might be exactly 5% while backend attempt share differs. If the candidate is slow and retried heavily, candidate attempt counts can jump abnormally; if the candidate fails and retries shift to stable, candidate completed share drops.

Track logical `request_id` separately from `attempt_id` in logs/traces. Do not infer routing probability from a single backend request count metric without accounting for retries.

### 5.4. Health Checks, Outlier Detection, and Endpoint Eligibility

Routers can stop sending traffic to unhealthy, unready, outlier-ejected, or circuit-broken endpoints. Desired weight remains 5%, yet the candidate may have only one healthy Pod or zero eligible endpoints.

Check:

- Kubernetes Pod Ready conditions and EndpointSlice.
- Service mesh health/outlier ejection events.
- Gateway upstream health, circuit breakers, and panic thresholds.
- Candidate replica count, endpoint count, and zone distribution.
- Connection errors, timeouts, resets, and TLS handshakes.

If candidate endpoints are ejected, the router may fall back to stable or return errors depending on configuration. This is an important health signal—do not simply adjust weights to compensate.

### 5.5. Region, Zone, and Locality Routing

Traffic can split differently across regions/zones due to DNS, geo routing, locality preferences, failover, or node placement. A global dashboard might display 5% while Region A sees 12% and Region B sees 1%.

Break down by:

- Caller and backend region/zone.
- Gateway/ingress instance or cluster.
- Locality load balancing and failover state.
- Candidate endpoint availability per region.
- Whether traffic weights are consistently synced across regions.

Do not aggregate regions before confirming every region runs the same config revision and routing semantics.

### 5.6. Caching and Traffic Bypassing Backends

CDNs, API gateways, or application caches can serve responses without calling backends. If cache hit ratios differ by route/caller, backend observed share will differ from incoming request share.

Check:

- Cache hit/miss by route, key, and version.
- Whether cache keys include headers/cookies affecting version assignment.
- Whether candidate responses are cached and served to callers meant for stable.
- Cache invalidation during version transitions.
- Whether synthetic/health requests hit or bypass the cache.

For APIs whose responses depend on user/tenant or version, incorrect cache keys can leak data or return responses from the wrong version. That is a correctness/security issue, not merely a ratio mismatch.

### 5.7. Differing Capacity, Concurrency, and Latency

Router weights do not guarantee equal completed request ratios or concurrency ratios. A slower candidate holds connections/in-flight requests longer, creating higher concurrency share even when request arrival share is exactly 5%. A candidate capped by concurrency limits or connection pools may complete fewer requests than stable.

Distinguish:

- Arrival/request share.
- In-flight/concurrency share.
- Completed request share.
- CPU/memory/connection share.
- Business transaction share.

If the candidate processes slowly, monitor queues, pending requests, timeouts, saturation, and downstream connection pools. Never increase candidate weight just because completed request share looks low; that can worsen overload.

### 5.8. HPA/Autoscaling and Endpoint Counts

Autoscaling can change stable/candidate Pod counts. If the routing layer balances evenly within each subset after selecting the subset, endpoint count does not necessarily change subset weight; however, if a single load balancer distributes across all endpoints or uses different endpoint weighting, Pod count can affect share.

Verify whether the router selects a subset first and then an endpoint, or picks endpoints directly from a shared pool. Do not assume 2 candidate Pods and 10 stable Pods automatically yield 5%/95% if configuration puts all endpoints into a single Kubernetes Service.

### 5.9. Missing, Delayed, or Mislabeled Telemetry

Observed share can appear wrong due to:

- One version missing metric labels or being labeled by alias rather than executed version.
- Log sampling or metric scrapes missing certain instances.
- Clock skew placing requests in different time windows.
- Ingestion lag causing candidate metrics to arrive later than stable metrics.
- Dashboards merging series from different routes/regions/environments.
- Counter resets on Pod restarts or double-counting from scrape duplication.
- Requests logged at the gateway without backend traces.

Before blaming the router, check telemetry completeness, freshness, and cardinality. `No data` does not mean zero requests.

## 6. Ordered Investigation Workflow

### Step 1 — Record Configuration State

Save desired weights, routing resource/version, commit/config revision, applied timestamp, environment, cluster, region, and rollout ID. Record weights across gateway, ingress, service mesh, or aliases if multiple layers exist.

Do not continuously tweak weights while investigating unless there is an immediate safety risk. Each change erases your baseline and makes it hard to tell which change produced the result.

### Step 2 — Lock Down Scope and Denominator

Define the route, method, caller group, region, trigger, and counted request types. Exclude health checks, synthetic probes, or non-Canary routes by clear, predefined rules. Pick one primary metric at the routing decision point and document numerator/denominator.

### Step 3 — Compare Desired, Assigned, and Observed

Read controller/router configuration; then compare against gateway route decision counters and executed versions at the backend. If gateway assigned is 5% yet backend observed is 8%, look for retries, attribution errors, or extra traffic paths downstream of the gateway.

### Step 4 — Verify Executed Version

Capture version/digest from Pod labels, runtime metadata, or function execution context. Do not infer version solely from a URL alias or current config. Inspect sample requests via logs/traces carrying correlation IDs.

### Step 5 — Stratify by Region, Route, and Caller Group

Compute share separately for each region, route, method, caller group, and client type. Find groups with anomalous ratios; check route predicates, sticky sessions, or traffic mix.

### Step 6 — Check Affinity and Connection Reuse

Verify cookie affinity, source IP hashing, consistent hashing, HTTP/2/gRPC connection reuse, WebSockets, and keep-alive. Compare connection counts against request counts per version.

### Step 7 — Check Retries, Health, and Capacity

Reconcile logical requests against upstream attempts; inspect endpoint ejection, readiness, circuit breakers, concurrency, queues, latency, and autoscaling events.

### Step 8 — Verify Telemetry Quality

Check label completeness, scrape coverage, ingestion lag, counter resets, clock skew, duplicate series, and dashboard filters. Cross-check metrics using log/trace samples.

### Step 9 — Run a Controlled Experiment

If the cause remains unclear, generate test traffic with a sufficiently large request count, a known caller group/route, and no unintended retries/affinity. Use an isolated route or cohort to confirm observed share at each hop.

### Step 10 — Record Decision

Document Promote/Hold/Reduce/Abort along with evidence, scope, owner, timestamp, and continuation criteria. If the candidate receives more traffic than is safe, reduce exposure via a verified mechanism and verify observed traffic afterward.

## 7. Kubernetes Service Mesh Example: Stable/Candidate Weighted Routing

A standard Kubernetes Service selects endpoints within one Service; it does not provide 95/5 version-based traffic splitting merely by creating two Deployments. Controlling version ratios requires a routing layer such as a service mesh, ingress controller, or gateway supporting weighted destinations.

An Istio example illustrating two subsets defined by the `version` label:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: checkout-api
  namespace: production
spec:
  host: checkout-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: candidate
      labels:
        version: candidate
---
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: checkout-api
  namespace: production
spec:
  hosts:
    - checkout-api.production.svc.cluster.local
  http:
    - match:
        - uri:
            prefix: /checkout
      route:
        - destination:
            host: checkout-api.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: checkout-api.production.svc.cluster.local
            subset: candidate
          weight: 5
```

Weights are relative ratios among destinations in this route. Check:

- Whether stable/candidate Pods have the right labels and are Ready.
- Whether `DestinationRule` subset selectors match actual Pods.
- Whether `VirtualService` has the right host, namespace, and route match.
- Whether another `VirtualService`/gateway rule captures requests first or forwards to a different host.
- Whether sidecars/proxies received the new config without config rejections.
- Whether observed traffic is counted by destination/version at the proxy or backend.

For Istio, proxy metrics can expose destination workload/subset depending on telemetry configuration. Verify the exact metric labels for your Istio version and metrics pipeline. Do not copy example metric labels directly into production without checking.

### 7.1. Using Gateway API

Gateway API `HTTPRoute` can also split traffic via `backendRefs[].weight`. Shares are typically calculated relatively among weighted backends; total weight need not equal 100, though explicit 95/5 improves readability.

Conceptual example:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: checkout-canary
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
  hostnames:
    - checkout.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /checkout
      backendRefs:
        - name: checkout-stable
          port: 8080
          weight: 95
        - name: checkout-candidate
          port: 8080
          weight: 5
```

Actual behavior depends on the Gateway implementation, policies, and health handling. Inspect `HTTPRoute` and Gateway status/conditions, controller events, backend health, and data-plane metrics.

## 8. Metrics and Queries to Compute Observed Share

Metric names below are illustrative Prometheus-style examples. Substitute real metrics and verify semantics before use.

### 8.1. Request Count by Version

```promql
sum by (executed_version) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout",
    environment="production"
  }[10m])
)
```

### 8.2. Candidate Share Over Matched Requests

```promql
100 *
sum(increase(http_requests_total{
  service="checkout-api",
  route="checkout",
  executed_version="candidate"
}[10m]))
/
sum(increase(http_requests_total{
  service="checkout-api",
  route="checkout"
}[10m]))
```

The denominator must match the exact route/scope of the numerator. If any requests lack `executed_version`, query missing-label series separately; never silently exclude them from the denominator and claim an accurate ratio.

### 8.3. Ratio by Region and Caller Group

```promql
100 *
sum by (region, caller_group) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout",
    executed_version="candidate"
  }[10m])
)
/
sum by (region, caller_group) (
  increase(http_requests_total{
    service="checkout-api",
    route="checkout"
  }[10m])
)
```

This shows candidate share per group. Groups with zero requests must display `no data`, not 0% when the denominator is zero.

### 8.4. Comparing Routing Decisions and Backend Attempts

If the gateway emits `route_selected_total` and the backend emits `http_requests_total`, compute shares separately at both points:

- Gateway selected share: which destination did the router pick?
- Backend observed share: which version actually received requests?
- Completed share: which version returned completed results?

If gateway selected share is 5% yet backend share is 8%, inspect retries/forwarding downstream of the measurement point, other gateways, or label attribution. If gateway selected share is already 8%, inspect route config, rule precedence, affinity, and gateway scope calculations.

## 9. Structured Logs to Cross-Check Individual Requests

A useful log event might contain:

```json
{
  "timestamp": "2026-11-30T10:15:22.481Z",
  "request_id": "req-7f2a",
  "attempt_id": "attempt-2",
  "release_id": "rel-checkout-0042",
  "route": "/checkout",
  "caller_group": "partner",
  "region": "region-a",
  "routing_revision": "route-config-18",
  "desired_candidate_weight": 5,
  "selected_destination": "candidate",
  "executed_version": "v2.5.0",
  "retry_attempt": 2,
  "outcome": "success",
  "duration_ms": 240
}
```

`request_id` stays constant across retries of the same logical request; `attempt_id` varies per upstream attempt. Keep request IDs and user IDs out of metric labels due to high cardinality; they belong in access-controlled logs/traces.

If the gateway cannot propagate release ID or desired weight to the backend, maintain the mapping between routing revision and release record in the telemetry pipeline. Do not rely on applications self-reporting versions via aliases when the runtime can supply the exact executed version.

## 10. Practice Scenario: Configured 5% Yet Observed Share Is 8%

Suppose over 10 minutes, route `/checkout` receives 10,000 matched requests. `VirtualService` is configured for stable 95, candidate 5. The backend dashboard shows:

| Version | Backend requests | Observed share |
|---|---:|---:|
| Stable | 9,200 | 92% |
| Candidate | 800 | 8% |
| Total | 10,000 | 100% |

Out of 10,000 requests, expected candidate count is roughly 500 with standard deviation ~21.8 under independent per-request selection. 800 requests is about 13.8 standard deviations above expectation; this should not be dismissed as normal random fluctuation if the denominator and model are right.

Investigation workflow:

1. **Confirm scope:** dashboard counts only `/checkout`, production, same region, and same 10 minutes; excludes health checks and non-Canary routes.
2. **Check gateway counters:** actual gateway selected share is 5.1%, close to desired weight.
3. **Compare backend attempts:** candidate backend records 800 attempts while gateway selected records only ~510 candidate requests.
4. **Inspect retries:** traces reveal candidate timing out on one group of requests; gateway retries candidate once before falling back to stable. Backend metrics count both attempts.
5. **Recompute logical request share:** by unique gateway `request_id`, candidate was initially chosen 510/10,000 = 5.1%; backend attempt share is not routing share.
6. **Assess candidate quality:** candidate has high timeouts for `partner` caller group; even though initial routing share is accurate, retries increase load and latency.
7. **Decision:** hold or reduce candidate weight per hard guardrails, fix timeout/downstream behavior and retry policy, then re-run Canary.

If gateway selected share were also 8%, investigate route predicates, sticky sessions, hash distribution, config revisions, and other routers. Do not generalize the retry conclusion to every case; use per-hop metrics to pinpoint exactly where deviation arises.

## 11. Distinguishing Affinity Skew from Configuration Errors

Simple tests can help distinguish the two:

| Experiment | Indicative Result | Investigation Direction |
|---|---|---|
| Send many requests from one client/session | Ratio skews sharply while many independent clients average ~5% | Sticky sessions or connection affinity |
| Open many new connections with few requests each | Ratio matches configured weight more closely | Connection-level routing/keep-alive |
| Send balanced traffic across caller groups | One group skews heavily | Hash key, route rule, or caller cohort |
| Send same route through each region | Only one region skews | Config drift, locality, or endpoint health |
| Compare gateway selection vs. backend version | Gateway matches, backend skews | Retries, forwarding, labels, or downstream routing |
| Increase sample size yet ratio stays steadily skewed | Not mere random noise | Configuration, affinity, health, or measurement |

If independent per-request distribution is desired, consider reducing sticky behavior for Canary routes if doing so does not break session semantics. If cohort stability is required, accept that caller/session request shares may diverge from configured weight and evaluate per cohort.

## 12. Handling Observed Share Lower Than Desired Weight

A candidate may receive less traffic than configured because:

- Candidate endpoints are not Ready or were outlier-ejected.
- Route predicates match only a subset of traffic.
- Some regions have not received the new config.
- Sticky sessions keep existing clients on stable.
- Connection reuse means new weights apply only to new connections.
- Candidate hits concurrency or upstream connection pool limits.
- Candidate requests time out and retry/fail over to stable.
- Caches or gateway policies bypass the candidate.
- Telemetry fails to record all candidate versions.

Do not automatically raise weights to compensate. If the candidate receives little traffic due to health or capacity, increasing weight can worsen the issue. First determine whether the candidate has sufficient healthy endpoints, capacity, and traffic eligibility.

If the goal is testing the candidate with a minimum sample, extend the observation window or use a controlled test cohort. Only increase exposure when health and hard guardrails pass.

## 13. Operational Decisions: Go, Hold, Reduce, or Abort

| Status | When Used | Action |
|---|---|---|
| GO/PROMOTE | Observed share matches semantics, sufficient sample, health/quality pass | Increase weight per checkpoint and record new config revision |
| HOLD | Small sample, stale telemetry, incomplete config propagation, or unexplained deviation | Hold weight, do not expand, continue collecting evidence |
| REDUCE | Candidate receives unsafe traffic or shows regression without needing full stop | Reduce weight/close cohort per runbook and verify observed share afterward |
| ABORT | Hard guardrail violated, dangerous data/side effects, security issue, or candidate causes outage | Set candidate to 0%/safe route via verified mechanism, open incident, and verify |

Decisions must weigh both traffic share and candidate quality. An exact 5% share does not prove the candidate is healthy; an 8% share does not automatically prove router misconfiguration if metrics count retry attempts.

### 13.1. When Reducing Candidate Weight to 0%

Setting candidate weight to 0 is a desired-state change. It does not necessarily move every active request back to stable immediately:

- Requests/in-flight attempts already sent to candidate may continue.
- Sticky connections or sessions may persist.
- Config takes time to propagate to all routers/regions.
- Retry policies may still pick candidate if another route remains active.
- Caches or DNS may retain old paths depending on architecture.

After setting 0%, verify route config was received, candidate backend request rate drops to expected levels, endpoints/connections drain, and no alternate route sends traffic to candidate. For emergency cutoffs, use a tested kill switch/deny route rather than relying solely on a weight number.

## 14. Runbook: Investigating Deviating Canary Ratios

### Evidence Collection

1. Record release ID, rollout ID, routing revision, desired weights, and applied time.
2. Lock down route, method, region, caller group, and logical request definition.
3. Gather request counts at edge, gateway selection, backend attempts, and completed responses.
4. Verify executed version/digest at the backend.
5. Gather retries, timeouts, failovers, and attempt counts.
6. Gather endpoint health, readiness, ejection, concurrency, and capacity.
7. Check sticky sessions, hash keys, HTTP/2/gRPC/keep-alive, and caches.
8. Check metric freshness, missing labels, scrape coverage, and dashboard filters.

### Isolation

- If gateway selection is wrong: check route rules, weights, precedence, config propagation, and router instances.
- If gateway selection is right yet backend attempts differ: check retries, forwarding, downstream routes, and version attribution.
- If skewed by region: check locality, region config, failover, and endpoint health.
- If skewed by caller/session: check affinity, hash keys, connection reuse, and traffic mix.
- If only metrics are wrong: check telemetry pipeline, labels, counter resets, sampling, and query denominators.

### Recovery

1. Hold or reduce exposure based on risk; do not promote while deviations are unexplained.
2. On hard failure, abort candidate per emergency routing procedure.
3. Fix the exact root cause: route rules, retries, health, affinity, capacity, or telemetry.
4. Run a controlled test with sufficient sample and defined scope.
5. Confirm desired weight, gateway selection, and backend observed share match semantics.
6. Re-open Canary in small checkpoints; record decisions and evidence.

### Closing the Incident

- Record root cause and the first point where deviation appeared.
- Save desired/observed counts, denominator, time window, and confidence.
- Record all routing/retry/health/affinity changes made.
- Verify actual stable/candidate versions and traffic post-recovery.
- Create action items for dashboards, alerts, config validation, or test automation.

## 15. Anti-Patterns to Avoid

- **Comparing mismatched denominators:** dividing incoming traffic by backend attempts.
- **Concluding from small samples:** treating 8% out of 100 requests as a definite bug.
- **Looking only at global dashboards:** ignoring regions/callers/routes with abnormal shares.
- **Using aliases instead of executed versions:** attributing requests to current config even when executed by another version.
- **Ignoring retries:** counting multiple attempts as multiple logical requests.
- **Ignoring sticky connections:** changing weights while keeping long-lived connections open.
- **Putting both versions behind one Kubernetes Service without a routing layer:** expecting the Service to split 95/5 on its own.
- **Increasing weight to offset low candidate share:** when the candidate suffers health ejection or capacity limits.
- **Lowering weight without verifying propagation:** some routers keep sending traffic under old config.
- **Setting candidate to 0 while forgetting other routes:** preview/header/region rules still send requests to candidate.
- **Looking solely at request count:** ignoring concurrency, bytes, latency, and business transactions.
- **Tweaking weights repeatedly before recording evidence:** erasing baselines and obscuring root cause.

## 16. Canary Traffic Share Investigation Checklist

### Desired Routing and Scope

- [ ] Record desired weight, routing revision, release ID, and applied timestamp.
- [ ] Identify the router/layer actually performing traffic splitting.
- [ ] Define routes, methods, hosts, regions, caller groups, and request types in Canary scope.
- [ ] Align denominator: incoming, matched, assigned, attempts, or completed requests.
- [ ] Check route precedence, fallback, and other routing rules.

### Observed Traffic and Statistics

- [ ] Count candidate/stable at the same measurement point and same time window.
- [ ] Display numerator, denominator, expected count, and observed share.
- [ ] Assess statistical variance relative to sample size.
- [ ] Display confidence intervals or insufficient-sample status.
- [ ] Stratify by region, route, caller group, and client type.
- [ ] Verify executed version via runtime/backend metadata.

### Infrastructure and Application Causes

- [ ] Check sticky sessions, hashing, keep-alive, HTTP/2, gRPC, and WebSockets.
- [ ] Reconcile logical requests against retry/hedged/failover attempts.
- [ ] Check Pod readiness, EndpointSlice, outlier ejection, and circuit breakers.
- [ ] Check region/locality routing, cache hits, and endpoint counts.
- [ ] Monitor concurrency, latency, queues, throttling, and downstream saturation.
- [ ] Check HPA/autoscaling and how the router picks subsets/endpoints.

### Telemetry and Decisions

- [ ] Check missing version labels, ingestion lag, scrape coverage, and counter resets.
- [ ] Cross-check metrics against gateway logs, backend logs, and traces.
- [ ] Record Promote/Hold/Reduce/Abort with reason, owner, and evidence.
- [ ] If weight is set to 0%, verify propagation, in-flight requests, and all alternate routes.
- [ ] Resume expansion only after controlled tests and confirming observed share matches semantics.
- [ ] Save incident timeline and action items to prevent recurrence.

Actual Canary share deviating from configured weight does not automatically mean the router is broken. Determine where weights apply, which requests fall in scope, where observed share is counted, and whether denominators are consistent. Then check statistics, affinity, retries, health, regions, caches, capacity, and telemetry hop by hop. Only adjust routing after identifying the cause and always verify actual traffic afterward; if the candidate exceeds safe exposure or breaches hard guardrails, reduce or stop traffic per verified runbooks.
