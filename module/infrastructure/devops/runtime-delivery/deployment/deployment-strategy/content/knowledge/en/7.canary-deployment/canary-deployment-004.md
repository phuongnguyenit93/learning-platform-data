# Routing by Weight, User, Tenant, or Request Attributes

Canary exposes a new version to a portion of traffic before expanding to all users. To accurately bound the blast radius, the system must decide **which requests go to the Stable version and which requests go to the Canary version**. That decision can be based on traffic weights, user groups, tenants, or request attributes such as headers, cookies, paths, and authenticated identity claims.

These routing methods address different needs. Weighted routing fits testing a share of overall requests; user- or tenant-based routing keeps a group consistent throughout the experiment; request-attribute routing isolates a specific business flow or request class. In practice, they can be combined, provided precedence order, trustworthy data sources, and measurement methods are clearly defined.

## Learning Objectives

After this lesson, learners will be able to:

1. Distinguish weighted routing, user/tenant cohorts, and request-attribute routing.
2. Calculate backend weights and explain why actual ratios only approximate configured ratios.
3. Design stable cohorts for users or tenants, preventing users from constantly flipping versions.
4. Route by header, cookie, path, method, or verified claim using a Gateway/API gateway or service mesh.
5. Configure Canary examples using Kubernetes Gateway API and Istio.
6. Protect routing metadata from spoofing, track version-segmented outcomes, and roll back when criteria fail.

## 1. Three ways to decide which requests enter Canary

### 1.1. Weighted routing

The router splits requests between Stable and Canary according to configured ratios. For example:

```text
                  95% ┌────────────> Stable (v1)
Client ──> Router ────┤
                   5% └────────────> Canary (v2)
```

If total weight is 100, a 95/5 configuration expresses a target ratio of 95% of requests to Stable and 5% to Canary. This ratio is typically enforced via backend selection at the proxy or load balancer layer. It does not mean exactly 5 out of every 100 consecutive requests will hit Canary.

Weighted routing works well when:

- Request volume is large enough for statistical observation.
- You want to step up exposure gradually, such as 1%, 5%, 10%, 25%, 50%, then 100%.
- Requests are relatively independent and a user encountering both versions does not break the experience.
- Metrics can separate versions and compare against baseline.

### 1.2. User- or tenant-based routing

The router identifies the user or tenant and sends all requests from that group to one version for the duration of the experiment. For example, a list of pilot tenants always goes to Canary while remaining tenants go to Stable.

```text
Tenant pilot-01 ───────────────> Canary (v2)
Tenant pilot-02 ───────────────> Canary (v2)
Tenant standard-03 ────────────> Stable (v1)
Tenant standard-04 ────────────> Stable (v1)
```

The advantage is a consistent experience across multiple requests, making feedback collection and end-to-end business checks easier. Conversely, one large tenant can generate most of the Canary traffic despite being a single entry on the list; evaluate each tenant's scale, criticality, and data isolation.

### 1.3. Request-attribute routing

The router inspects request properties to select a backend, for example:

- Headers such as `x-release-cohort`, `x-client-version`, or device type.
- Authenticated cookies or sessions.
- Paths like `/v2/preview/*`, HTTP methods, or API types.
- Claims in a verified token, such as tenant tier or experiment group.
- Geographic region or metadata added by a trusted gateway.

For instance, only report-reading requests from a test group go to Canary, while payment requests stay on Stable. This enables narrow feature testing, but requires understanding inter-API dependencies. A business flow may call multiple endpoints; if each endpoint picks its version independently, steps within the same transaction could hit two incompatible versions.

### 1.4. Quick comparison

| Routing method | Assignment unit | Strengths | Risks / considerations |
| --- | --- | --- | --- |
| By weight | Request or connection depending on router | Percentage-based ramp-up, easy to automate | Observed ratio is approximate; one user may hit both versions |
| By user | Authenticated user | Consistent experience for one user | Needs trusted identity; handle multi-device logins |
| By tenant | Organization/customer | Fits B2B trials and isolates customer groups | Tenants vary widely in size; avoid splitting a single tenant |
| By request attribute | Request class / business flow | Tests a specific feature or endpoint | Can cause mixed versions mid-workflow |

## 2. Weighted routing and ratio calculation

### 2.1. Weights are relative proportions

Suppose a router has two backends with weights:

| Backend | Weight | Target ratio |
| --- | ---: | ---: |
| Stable | 95 | 95% |
| Canary | 5 | 5% |

Total weight is 100, so Canary's target share is:

\[
P(\text{Canary}) = \frac{5}{95+5} = 0.05 = 5\%
\]

Weights do not have to sum to 100. Stable 19 and Canary 1 also expresses a 95/5 target ratio because the relative proportion is 19:1. Some tools display percentages while others take integer weights; verify the exact semantics of your router.

### 2.2. Actual ratio is not an absolute guarantee

With 100 independent requests and a router picking backends randomly at 5% probability, the expected Canary count is 5, but the actual count could be 2, 7, or something else. At high request volumes, the ratio tends toward the configured weight; at low traffic, relative fluctuations are larger.

Beyond sample size, results are also affected by:

- **Connection reuse:** a keep-alive connection may send many requests to the same backend if the router selects backends on connection creation.
- **Session affinity:** cookies or source IPs may pin a set of requests to the same backend.
- **Long-lived connections:** WebSockets, gRPC streams, or persistent TCP connections are not redistributed per message.
- **Retries:** proxies may retry failed requests on another backend; metrics must separate initial attempts from retries.
- **Uneven load:** 5% of requests can consume 30% of CPU if they trigger heavy computation.
- **Multiple routers/proxy hops:** each layer may apply a different algorithm.

Therefore, measure request ratios, exposed users/tenants, and backend resources together. Do not assume Canary takes only 5% of load just because its weight is 5.

### 2.3. Traffic ramp-up steps

An illustrative plan might look like:

| Stage | Stable | Canary | Purpose |
| --- | ---: | ---: | --- |
| Baseline | 100% | 0% | Collect baseline and verify routing |
| Initial trial | 99% | 1% | Check critical errors with narrow scope |
| Expansion 1 | 95% | 5% | Gather sufficient initial requests |
| Expansion 2 | 90% | 10% | Validate under higher load |
| Expansion 3 | 75% | 25% | Verify behavior and capacity |
| Expansion 4 | 50% | 50% | Compare both versions under near-balanced load |
| Completion | 0% | 100% | Promote Canary to primary serving version |

This is an example, not a rigid schedule. Each step requires an observation window, minimum requests, and agreed gates. Do not ramp up simply because time elapsed if data is insufficient or alerts remain active.

## 3. Stable cohorts by user and tenant

### 3.1. Why are stable cohorts needed?

If a router chooses a backend randomly on every request, the same user might receive a new page on the first request and an old API on the next. That can cause failures when:

- The new version's response structure differs from the old version.
- Sessions or caches are stored in version-specific formats.
- A multi-step workflow requires consistent business logic.
- A user executes a long transaction or loads multiple linked assets.

With user/tenant routing, the router should keep an identifier in the same cohort throughout the rollout. When the Canary percentage changes, previously assigned cohorts need clear rules: stay fixed until rollout ends, or recompute by release ID. Avoid constantly shifting mappings that bounce users back and forth between versions.

### 3.2. Hashing identifiers for stable assignment

A common approach hashes an authenticated identifier with the release ID, then takes modulo 100:

```text
bucket = hash(release_id + ":" + tenant_id + ":" + user_id) mod 100

if bucket < canary_percent:
    route to Canary
else:
    route to Stable
```

For example, with `canary_percent = 5`, buckets 0 through 4 enter Canary. Given the same `release_id`, `tenant_id`, and `user_id`, the outcome remains stable across requests. Use a deterministic hash with uniform distribution; never use a randomized hash that changes on process restarts.

Including `release_id` in the hash gives each release a fresh cohort. If you want to preserve cohorts across releases, omit or manage this component per policy. Decisions must stay consistent so results are not skewed.

### 3.3. Choosing user level or tenant level?

- **User-level:** appropriate when individuals can independently try a feature; each user stays on the same version. Within a multi-user org, some users may see Canary while others see Stable.
- **Tenant-level:** appropriate when data, configuration, workflows, or API contracts are managed at the customer level. All users in the same tenant stay on one version.
- **Account/group-level:** usable when products have account groups, branches, or sub-environments that must share a cohort.

In B2B SaaS, tenant-level reduces the risk of colleagues in the same organization seeing inconsistent behavior. However, account for very large tenants: a single tenant might exceed expected Canary load. Pick medium-sized pilot tenants or add request/feature caps.

### 3.4. Sticky sessions are not fully equivalent to stable cohorts

Cookie affinity or sticky sessions usually hold one client/connection to a chosen backend. That does not necessarily equal user/tenant cohorting:

- A user logged in on multiple devices may land on different backends.
- Expired or cleared cookies can switch a user's version.
- Source IP may represent many users behind NAT.
- Sticky sessions can unbalance load when one backend holds large session clusters.

If the goal is keeping an entire tenant on the same version, use authenticated tenant identity or a reliable cohort mapping; do not rely solely on cookies or IP affinity.

## 4. Routing by request attributes

### 4.1. Commonly used attributes

| Attribute | Example | Use case |
| --- | --- | --- |
| HTTP header | `x-release-cohort: canary` | Experiment group stamped by gateway |
| Cookie | `release_cohort=canary` | Preserve browser cohort after authentication |
| JWT claim | `tenant_tier=pilot` | Select customer group via verified claim |
| Path | `/preview/*`, `/v2/*` | Route only a specific API or feature |
| HTTP method | `GET`, `POST` | Test read flows before write flows |
| Query parameter | `?preview=true` | Internal testing tool; never use as access control |
| Region/zone | `region=ap-southeast-1` | Test within a chosen region |
| Client version | `x-client-version` | Restrict new server version to compatible clients |

Not every router supports every match type. Verify the capabilities of your specific Ingress/Gateway, service mesh, or cloud load balancer before designing policies.

### 4.2. Policy precedence order

When combining multiple rules, establish an explicit precedence order. A reference order:

1. **Safety/holdback rules:** special requests or excluded tenants always go to Stable.
2. **Controlled allowlist:** approved Canary tenants/users route to Canary.
3. **Stable cohort:** users/tenants assigned via hash or stored mapping.
4. **Weighted default:** remaining requests split by global ratio.
5. **Fallback:** if metadata is invalid or missing, route safely to Stable per policy.

Specific rules depend on the product. Crucially, never let a broad match override an allowlist/holdback or accidentally send unauthenticated requests to Canary.

### 4.3. Avoiding mixed versions within a business flow

Suppose a checkout page calls three APIs: `cart`, `price`, and `payment`. If `cart` is routed by user while `payment` is routed randomly by weight, a single transaction can traverse two versions. If contracts between them changed, errors can arise even when each individual endpoint looks healthy.

Choose one of these approaches:

- Maintain stable user/tenant cohorts across all APIs in the flow.
- Propagate release context on internal requests and validate it across services.
- Canary only an independent flow with compatible contracts.
- Use feature flags to toggle new logic inside the same version when backend routing changes are unnecessary.

Do not assume path-based routing guarantees cross-service consistency. Examine the entire dependency graph and how cohort context propagates.

## 5. Securing routing metadata

### 5.1. Do not trust client-supplied headers

Headers like `x-tenant-id`, `x-user-id`, or `x-release-cohort` can be spoofed by clients if the gateway forwards them unmodified from the Internet. If routers use these headers to direct requests to Canary or unlock preview features, users can self-assign cohorts or access unauthorized flows.

Safe practices:

- Edge gateways strip incoming internal headers sent by clients prior to authentication.
- After verifying tokens/sessions, the gateway regenerates metadata from authenticated identity.
- Backends accept routing metadata only from trusted gateways or proxies.
- Use mTLS, network policies, or appropriate service-to-service authentication.
- Never replace authorization with cohort assignment. Canary users must still pass standard business permission checks.
- If metadata is missing, malformed, or unverified, apply a safe fallback—typically Stable or rejecting the request per policy.

### 5.2. JWT claims and tenant identity

When using JWT claims, verify signature, issuer, audience, expiration, and relevant claims before routing. Never read an arbitrary `tenant_id` header string as true identity. In multi-tenant systems, backends must still verify the user is authorized for the requested tenant; routing to Canary does not authorize data access.

### 5.3. Privacy and observability data

Do not put emails, phone numbers, names, or raw personal IDs into metric labels. User IDs and tenant IDs can create extreme cardinality, raising telemetry costs and exposing data. Use bounded grouping dimensions like `version`, `cohort`, `region`, `tenant_tier`, or `route_policy`. To investigate a specific request, use traces/request IDs with appropriate access control and retention policies.

## 6. Deployment examples on Kubernetes

A standard Kubernetes Service selects endpoints by label selector. It does not natively split request percentages between two versions or match headers, cookies, or JWT claims. To route Canary traffic, you need an L7-capable component such as a Gateway API implementation, Ingress controller, service mesh, or cloud load balancer.

### 6.1. Preparing Stable and Canary Services

Two Deployments can carry distinct version labels:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-stable
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: orders-api
      version: stable
  template:
    metadata:
      labels:
        app: orders-api
        version: stable
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.3.0
          ports:
            - name: http
              containerPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-canary
  namespace: production
spec:
  replicas: 1
  selector:
    matchLabels:
      app: orders-api
      version: canary
  template:
    metadata:
      labels:
        app: orders-api
        version: canary
    spec:
      containers:
        - name: api
          image: registry.example.com/orders-api:2.4.0
          ports:
            - name: http
              containerPort: 8080
```

Create a separate Service for each version:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-stable
  namespace: production
spec:
  selector:
    app: orders-api
    version: stable
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-canary
  namespace: production
spec:
  selector:
    app: orders-api
    version: canary
  ports:
    - name: http
      port: 80
      targetPort: http
```

The two selectors must remain distinct so each Service targets only its version. Do not configure a shared Service selecting both labels if the router needs L7 weighted distribution.

### 6.2. Weighted routing with Kubernetes Gateway API

If your Gateway API implementation supports weighted backend references, declare Stable/Canary ratios in an `HTTPRoute`:

```yaml
apiVersion: gateway.networking.k8s.io/v1
kind: HTTPRoute
metadata:
  name: orders-canary-route
  namespace: production
spec:
  parentRefs:
    - name: public-gateway
      namespace: gateway-system
  hostnames:
    - orders.example.com
  rules:
    - matches:
        - path:
            type: PathPrefix
            value: /
      backendRefs:
        - name: orders-stable
          port: 80
          weight: 95
        - name: orders-canary
          port: 80
          weight: 5
```

Weights represent relative ratios across backends. The Gateway implementation must support `HTTPRoute` and weighted backend routing; exact capabilities, backend failure behavior, and extra features depend on the controller. Before production use, check CRDs/versions, route status, policies, and how the controller handles real requests.

### 6.3. Header and weight routing with Istio

Istio can route by header and split weights across subsets of the same host. Unlike the Gateway API example using two separate Services, this Istio example uses **one shared Service** selecting both versions; `DestinationRule` separates subsets by Pod label. Create the shared Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: production
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: http
```

Next, `DestinationRule` declares Stable/Canary subsets by Pod label:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: DestinationRule
metadata:
  name: orders-api
  namespace: production
spec:
  host: orders-api.production.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: stable
    - name: canary
      labels:
        version: canary
```

The `VirtualService` below sends requests carrying a trusted-gateway cohort header set to `canary` to Canary; remaining requests split 95/5:

```yaml
apiVersion: networking.istio.io/v1beta1
kind: VirtualService
metadata:
  name: orders-api
  namespace: production
spec:
  hosts:
    - orders.example.com
  gateways:
    - gateway-system/public-gateway
  http:
    - match:
        - headers:
            x-release-cohort:
              exact: canary
      route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 100
    - route:
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: stable
          weight: 95
        - destination:
            host: orders-api.production.svc.cluster.local
            subset: canary
          weight: 5
```

This is an Istio configuration example; ensure Gateway, host, namespace, labels, TLS, and policies match your cluster. The `x-release-cohort` header must have client-supplied values stripped by a trusted gateway and set only after identity verification. If clients can send this header directly into the mesh, they can force themselves into Canary.

### 6.4. Routing by tenant or user

A gateway can validate tokens, read tenant/user claims, and attach an internal header like `x-release-cohort` or `x-tenant-tier`. Downstream routers match the gateway-generated header. You can use a pilot tenant allowlist:

```text
if verified_tenant_id in approved_canary_tenants:
    x-release-cohort = "canary"
else:
    x-release-cohort = "default"
```

Or use consistent hashing to select a percentage of tenants/users:

```text
bucket = stable_hash(release_id + tenant_id) % 100
if bucket < 5:
    cohort = "canary"
else:
    cohort = "stable"
```

This illustrates gateway/application logic, not a self-executing Kubernetes manifest. Implement it via an appropriate plugin, policy engine, gateway filter, service mesh extension, or routing component. Never use raw client headers as an identity source.

## 7. Orchestrating traffic ramp-up and observing Canary

### 7.1. Gates for each step

Before ramping from 5% to 10%, the release team must answer:

- Has Canary received enough requests and business flow variety to evaluate?
- Do error rate, timeouts, and latency differ significantly from Stable?
- Are there regressions isolated to a tenant tier, region, client version, or route?
- Does the Canary backend have sufficient CPU, memory, connection pools, and capacity?
- Can shared dependencies like databases/queues handle increased load?
- Are there any data, security, or authorization bugs?

If traffic or telemetry is lacking, hold the current ratio or revert to Stable per policy. Never promote simply because a time window has elapsed.

### 7.2. Metrics to segment

Monitor at minimum:

| Group | Metrics | Recommended dimensions |
| --- | --- | --- |
| Reliability | 5xx, timeouts, retries, success rate | `version`, `cohort`, `route_policy` |
| Latency | p50, p95, p99 | `version`, route, or request class |
| Capacity | CPU, memory, throttling, connection pool | workload/version |
| Dependency | DB errors, connections, replication lag, queue backlog | service/version, dependency |
| Business | Payment success, order creation, workflow completion | cohort, tenant tier, business flow |
| Routing | Request counts and actual share per backend | backend/version, policy |

Do not put raw `user_id` or `tenant_id` in metric labels due to cardinality and privacy issues. For tenant-specific analysis, use traces/logs with appropriate access controls, sampling, and retention.

### 7.3. Comparing with Stable

Canary and Stable must be compared over the same time window, request types, and load conditions as closely as possible. If Canary only handles light read requests while Stable processes heavy writes, comparing overall latency is misleading. Segment by route, method, client version, or business flow.

A lower error rate does not always prove Canary is better if sample counts are too small. Define minimum request counts, observation windows, confidence levels, and handling for low traffic. For rare but critical events, combine active testing and log/trace inspection rather than relying solely on percentages.

### 7.4. Automated promotion and rollback

Pipelines or progressive delivery controllers can adjust weights step-by-step and evaluate metrics. Generalized logic example:

```text
set canary_weight = 5
wait for minimum_requests and observation_window
analyze error_rate, latency, saturation and business_metrics

if critical_error or policy_threshold_breached:
    set canary_weight = 0
    stop rollout
elif evidence_is_insufficient:
    hold current weight
else:
    set canary_weight = 10
    repeat analysis
```

This is workflow pseudocode, not commands for a specific tool. Thresholds, durations, and promotion permissions must be approved prior to release. Ensure timeouts, alert recipients, and safe fallback behavior if the controller or telemetry disconnects.

## 8. Rollback and limits to anticipate

### 8.1. Setting Canary traffic to 0

If Canary fails, the usual routing action is setting Canary weight to 0 or removing the Canary match rule so all requests return to Stable. With user/tenant routing, delete or disable cohort mappings in a controlled manner. After updating routes, verify new requests actually reach Stable and continue watching errors.

Do not delete Canary workloads immediately if logs, traces, core dumps, or investigation are needed. Keep the environment idle without traffic as long as necessary while protecting sensitive data.

### 8.2. Open connections and retries

Changing weights does not migrate in-flight requests. Keep-alive connections, WebSockets, gRPC streams, and session affinity may remain pinned to Canary. Drain or close connections as supported by the application; clients should reconnect/retry safely.

Automatic retries can replay requests that failed on Canary onto Stable. While this improves user experience in some cases, it can mask errors and duplicate transactions if operations are not idempotent. Track attempts, initial backend, and final outcome; use idempotency keys for operations requiring single execution.

### 8.3. Data and side effects

Setting Canary to 0 does not undo what Canary already did:

- The database may have recorded data under a new schema or logic.
- Messages published to queues can still be processed by consumers.
- Sent emails, webhooks, or payments do not vanish automatically.
- Caches or files may contain new formats.

Maintain schema compatibility via expand → migrate → contract. Before release, verify whether Stable can read data created by Canary; if not, prepare forward-fix, data conversion, or separate recovery. Never assume a routing change rolls back the entire system.

## 9. Routing selection scenarios

### Scenario A — High-volume public API

A stateless API with steady traffic, relatively independent requests, and version-tagged metrics.

**Recommendation:** start weighted routing at 1–5%, observe sufficient requests, then ramp up in steps. Measure Canary's actual request share and load; check retries and keep-alive to explain variance between configured weights and real traffic.

### Scenario B — B2B SaaS testing with selected customers

A product has 500 tenants, 10 of which agreed to participate in a trial. Users within the same tenant must see consistent behavior.

**Recommendation:** use a tenant allowlist from a trusted identity source, route all requests from pilot tenants to Canary, and keep remaining tenants on Stable. Assess the traffic volume of those 10 tenants rather than merely counting tenants; provide a mechanism to remove a tenant from the trial if incidents occur.

### Scenario C — User-based UI experiment

A UI change with no API contract or data impact. The product team wants 5% of logged-in users to see the new interface throughout their session.

**Recommendation:** assign a stable cohort by authenticated user ID using a stored mapping or consistent hash. Ensure multiple devices for the same user receive the same cohort if required. Never place raw user IDs into metrics.

### Scenario D — Testing read APIs only

The new version changes report generation; write and payment APIs are not ready.

**Recommendation:** match by route/method or feature flag so only report-reading requests go to Canary. Check downstream services and linked flows to prevent a request starting on Stable from internally calling an incompatible Canary.

### Scenario E — Cohort header can be spoofed

The gateway routes `x-release-cohort: canary` to Canary, but Internet clients can send this header.

**Recommendation:** strip client-sent headers at the gateway, authenticate user/tenant, then generate an internal header from verified claims. Allow backends to accept headers only from trusted proxies; retain full authorization checks at the backend.

## 10. Canary routing design checklist

### Before releasing

- [ ] Defined experiment goal and selected assignment unit: request, user, tenant, or attribute.
- [ ] Established precedence across allowlist, holdback, cohort, and weighted default.
- [ ] Selected a router/controller supporting the required match types and weighted backends.
- [ ] Authenticated identity; stripped spoofable client headers and generated metadata at the trust boundary.
- [ ] Ensured users/tenants or workflows maintain consistent cohorts as required.
- [ ] Verified Stable and Canary compatibility across schemas, sessions, caches, queues, and API contracts.
- [ ] Separated metrics by version/cohort with baselines, minimum request counts, and stop thresholds.
- [ ] Assigned owners for promotion, pause, rollback, and observation windows.

### While ramping traffic

- [ ] Verified actual ratios and which backends receive requests.
- [ ] Monitored 5xx, timeouts, latency, retries, resources, and business KPIs.
- [ ] Analyzed by route, region, client version, or tenant tier as appropriate.
- [ ] Refrained from increasing weight when data is insufficient or thresholds are breached.
- [ ] Dropped Canary to 0 when needed and confirmed new requests returned to Stable.

### After completion or rollback

- [ ] Confirmed routes, cohort mappings, and versions receiving traffic.
- [ ] Reconciled data, queues, and side effects generated during Canary.
- [ ] Recorded weights per stage, match rules, digests, metrics, and decisions.
- [ ] Retired Canary or retained it for investigation per policy.
- [ ] Verified no stale rules/headers/cookies leave users in the wrong cohort.

## 11. Practice exercises

### Exercise 1 — Weighted routing math

A router is configured with Stable weight 18 and Canary weight 2. What is Canary's target ratio? Given 250,000 independent requests, what is the expected number of Canary requests? Why doesn't the actual number necessarily match the expected value?

**Hint:** total weight is 20, so Canary gets 2/20 = 10%; expected requests = 25,000. Actual ratio fluctuates due to backend selection, connection reuse, session affinity, retries, and uneven load.

### Exercise 2 — Choosing user or tenant cohort

An enterprise customer has 200 users sharing data and approval workflows. If only 5 users are assigned to Canary, what risks arise? When should you choose a tenant-level cohort?

**Hint:** users within the same tenant may see differing behaviors—transactions created in one version might be processed by someone else in the other version. When organization-wide consistency is required, assign the entire tenant to one cohort and evaluate that tenant's traffic volume.

### Exercise 3 — Designing attribute-based routing

Only `GET /reports/*` is tested on Canary; all `POST /payments/*` must stay on Stable. Describe rule precedence and fallback if requests match multiple attributes.

**Hint:** a specific rule for GET reports routes to Canary; a holdback rule for payments must always prioritize Stable; remaining requests follow weighted default or Stable. Verify precedence order per your router implementation.

### Exercise 4 — Detecting header spoofing

A client sends `x-release-cohort: canary` and gets routed to the new version despite not being on the pilot list. Describe the gateway fix and verification steps.

**Hint:** strip client-sent headers, validate tokens, derive cohort from verified claims or trusted allowlists, inject a fresh internal header, and block direct backend access. Test both spoofed-header requests and valid requests.

### Exercise 5 — Promotion decision

A 5% Canary has a 5xx rate matching Stable, but only 120 requests in 15 minutes; p99 latency is 60% higher and the KPI dashboard has no data yet. Should we ramp to 25%?

**Hint:** insufficient evidence. Hold the ratio or drop to 0 per policy, investigate telemetry and latency causes. Define sample sizes and observation windows tailored to actual load before promoting.

## Key Takeaways

- Weighted routing splits traffic by relative ratios; actual shares can diverge due to connections, sessions, retries, and load characteristics.
- User/tenant cohorts preserve consistent experiences; choose grouping granularity along business and data boundaries.
- Routing by header, cookie, claim, path, or method requires router support and explicit precedence rules.
- Trust only routing metadata generated from verified identity at a trusted gateway; client headers can be spoofed.
- Standard Kubernetes Services do not natively split traffic by weight or match request attributes; use an appropriate Gateway API implementation, Ingress, service mesh, or cloud router.
- Metrics must separate Stable/Canary and have enough samples; never use raw user IDs as metric labels.
- Rollback shifts traffic back to Stable but does not undo data, messages, or side effects already created.
