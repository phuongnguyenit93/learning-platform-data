# Routing by Environment, Version, and User Cohort

In a frequently releasing system, multiple environments and application versions can coexist. Development, staging, and production must receive isolated traffic; a new version may need to serve only a portion of requests; and a test user group may be routed to a new feature before rolling out to everyone. If routing fails to enforce these boundaries, requests can hit the wrong environment, unstable versions can receive too much load, or users can lose consistency mid-session.

**Traffic routing** is the process of deciding which environment, version, or backend group receives a request or connection. Within DEVOPS_DEPLOYMENT_FUNDAMENTALS, routing bridges the rollout and the user experience: it enables controlled traffic shifting, testing new versions, limiting blast radius, and reverting to a stable version when metrics fail guardrails.

## 1. What Attributes Can Routing Use?

A routing decision can evaluate several request attributes and system states:

- **Environment:** development, test, staging, or production; typically determined by hostname, gateway, network boundary, or target configuration.
- **Version:** application version, release channel, or active serving backend pool.
- **Traffic percentage:** a percentage of requests sent to each backend, such as 95% to stable and 5% to canary.
- **User cohort:** tenant, experiment cohort, internal account, region, or an explicitly defined customer segment.
- **Request properties:** path, method, verified headers, API type, or authorized business attributes permitted for routing.
- **Backend state:** readiness, health, capacity, geographic region, and responsiveness at request time.

These attributes can be combined. For instance, a gateway first selects the production environment, then routes only 2% of requests from a canary tenant cohort to the new version—provided the new backend is ready and has sufficient capacity.

Never let a request choose its target environment via an arbitrary client-supplied header. Attributes affecting security or data boundaries must be verified from trusted identity, gateway, or configuration context.

## 2. Routing Layers in Application Architecture

Traffic can be steered at multiple layers, from DNS down to load balancers and per-service proxies.

**DNS** maps domain names to IP addresses or service targets. DNS can separate hostnames for staging and production or handle regional shifts. However, DNS caches and TTLs prevent instant propagation; DNS is usually not the sole tool for per-request canary control.

**Load balancers** distribute connections or requests across backends according to algorithms and health status. They select instances via round robin, least connections, hashing, or weights. Some load balancers support routing by host, path, header, or cookie.

**Ingress controllers / API gateways / reverse proxies** receive requests at the system edge and apply rules by hostname, path, method, headers, or authentication. This is typically the right place to isolate environments, route by API version, and restrict cohorts.

**Service meshes or internal proxies** govern east-west service-to-service communication. They can enforce weighted routing, retries, timeouts, circuit breakers, and telemetry between backend versions.

**Applications or feature flags** can select behavior per user or tenant after a request reaches the service. This is useful when deploying code ahead of enabling a feature for a small group. Feature flags decide which feature executes; infrastructure routing decides which backend receives the request. Both complement each other without fully replacing one another.

```mermaid
flowchart TD
    C[Client] --> D[DNS / hostname]
    D --> E[Edge load balancer]
    E --> G[Gateway / ingress rules]
    G --> M[Service mesh / internal routing]
    M --> A[Stable backend]
    M --> B[Canary backend]
    A --> F[Application feature flags]
    B --> F
```

Each layer should have clear responsibilities. If DNS, gateway, service mesh, and application all make independent version decisions without a unified configuration source, tracing where requests go and why becomes difficult.

## 3. Isolating Traffic Across Environments

Environments must be separated right at the request entry point. A common pattern uses distinct hostnames:

| Environment | Example hostname | Target backend | Data |
|---|---|---|---|
| Development | `dev.example.internal` | Development cluster | Development or synthetic data |
| Test | `test.example.internal` | Test environment | Test datasets |
| Staging | `staging.example.com` | Staging cluster | Production-like mock data |
| Production | `api.example.com` | Production cluster | Live operational data |

Gateways must map hostnames to the corresponding backend and configuration. TLS certificates, DNS zones, credentials, secrets, and network connections must also match the environment. A staging route must never accidentally point to a production database simply because hostnames were split.

To reduce misrouting risks:

- Validate hosts and environment IDs at the gateway or control plane.
- Enforce dedicated network boundaries and identities per environment.
- Do not let clients pick projects, clusters, or internal endpoints using unauthenticated headers.
- Set a default deny rule when hostnames or routes fail to match, rather than falling back implicitly to production backends.
- Record the selected route and target environment in telemetry without leaking sensitive data.

Hostname separation is only the routing layer. Account, network, identity, and data isolation must still be enforced at the backend so a misconfigured rule cannot easily cross security boundaries.

## 4. Routing by Version

When multiple versions coexist, the router must know which backend represents each version and what conditions permit routing traffic there. Common methods:

**Host- or path-based routing:** e.g., `v1.api.example.com` and `v2.api.example.com`, or `/api/v1` and `/api/v2`. This fits long-lived concurrent API versions, though it increases route count and version lifecycle overhead.

**Header- or cookie-based routing:** the gateway reads a verified attribute to pick a backend. Flexible for testing or internal controls, provided clients cannot forge attributes to access unauthorized backends.

**Weighted backend routing:** requests are distributed by weight across versions—for example, 90% to stable and 10% to canary. This underpins canary and some forms of blue-green deployments.

**Service-discovery-based routing:** backends register with service names, labels, or versions. Orchestrators and proxies update endpoints as instance state changes.

**Feature-flag-based routing:** requests reach the same service while code toggles features per cohort. This reduces the need to duplicate entire infrastructure stacks, though it does not replace version isolation when two codebases are incompatible or need separate testing.

Versions in routes should bind to concrete artifact identities—ideally a verified release ID or digest—rather than mutable tags that can be overwritten.

## 5. Weighted Routing and Proportional Traffic Distribution

Weighted routing assigns weights to each backend to govern its traffic share. Example:

| Backend | Weight | Purpose |
|---|---:|---|
| Stable `3.3.x` | 90% | Continue serving the majority of requests |
| Canary `3.4.0` | 10% | Evaluate the new version on a slice of load |

Weights represent target proportions over a sufficiently large sample of requests, not an exact guarantee over small batches. If routing operates per connection, one connection can carry many requests and skew actual request splits. Understand your proxy/load balancer algorithm before interpreting metrics.

When increasing canary shares, step up gradually and observe long enough to gather representative data. Jumping from 1% to 100% after a few successful requests can miss bugs that surface only under higher load, large tenants, or rare business flows.

Weighted routing must account for capacity. If a canary has only one small instance yet receives 20% of heavy traffic, that backend can overload even while the stable version has ample spare capacity. Match weights to backend capacity and enforce maximum load limits.

## 6. Routing by User Group, Tenant, and Cohort

Sometimes the goal is not splitting requests randomly, but keeping a cohort of users consistently on the same version—for instance, routing internal staff and opt-in customers to a new feature before general availability.

Groups can be identified by:

- Verified tenant or organization ID.
- Experiment cohort assigned by an experimentation system.
- Internal accounts or preview program partners.
- Region or device class when backed by clear product and operational reasons.

A common grouping method hashes a stable identifier and maps the result into buckets. For example, hashing a tenant ID into 100 buckets lets buckets 0–4 route to canary while the rest go to stable, giving the same tenant consistent behavior across requests.

Do not hash an arbitrary user-modifiable value to pick a backend. Identifiers must be authenticated and cohort assignments managed by a trusted system. If using cookies, sign or integrity-protect them; if using headers, have the gateway strip client-supplied headers and inject verified values.

In multi-tenant setups, verify tenant-based routing does not mix data. Cohorts determine only the backend or feature; authorization and data access checks must still enforce tenant isolation at the backend. Routing is not an access-control mechanism.

## 7. Sticky Sessions and Routing Consistency

Sticky sessions (session affinity) attempt to route consecutive requests from the same client or session to the same backend. This can be necessary when apps hold session state in local memory or require consistent behavior within a test session.

Sticky routing can use cookies, source IP, or consistent hashing, each with trade-offs:

- One backend may receive uneven load if certain sessions are heavily active.
- If a backend fails, in-memory sessions are lost unless replicated.
- Cookies or source IPs do not always uniquely identify users, especially behind NAT or shared proxies.
- Changing the backend pool can reshuffle session mappings.

Whenever possible, store sessions in a shared store or use signed, expiring stateless tokens to reduce single-instance coupling. Where sticky routing is required, test behavior when instances leave the pool and define how clients re-establish sessions.

Sticky sessions are also distinct from cohort routing. Session affinity binds a connection or session to a specific backend instance; cohort routing determines which version a user group belongs to. A tenant with multiple sessions should still remain in the same cohort when testing requires it.

## 8. Using Traffic Routing for Canary Deployments

Canary deployments expose a new version to a small slice of traffic before expanding. A typical workflow:

1. Deploy the new version and confirm instances pass readiness.
2. Add the new backend to the pool with a very low initial weight or restricted to internal cohorts.
3. Monitor health, error rates, latency, saturation, and business metrics comparing stable vs. canary.
4. If metrics stay within guardrails across the observation window, gradually raise weights or cohorts.
5. If any threshold breaches, halt expansion and shift traffic back to stable.
6. Once criteria and observation windows pass, shift full traffic per plan while keeping the prior version during a rollback window.

```mermaid
flowchart TD
    A[Deploy canary and pass readiness] --> B[Route internal cohort or 1% traffic]
    B --> C[Compare canary and stable signals]
    C --> D{Metrics within guardrails?}
    D -- Yes --> E[Increase traffic gradually]
    E --> F{Target reached?}
    F -- No --> C
    F -- Yes --> G[Complete rollout]
    D -- No --> H[Stop rollout and route to stable]
```

Guardrails should cover both technical and business signals. HTTP 5xx rates, p95/p99 latency, restarts, and CPU catch infrastructure issues; payment success rates, completed orders, or message delays reflect functional impact. Segment metrics by version so stable data does not mask canary failures.

## 9. Blue-Green Routing and Version Cutover

Blue-green maintains two environments or backend pools: one currently serving and one prepared for the new version. Once green passes checks, the router shifts traffic from blue to green—either all at once or in incremental steps depending on platform support.

The advantage is clean separation of pools and rapid traffic cutover. However, you need sufficient capacity to run both side by side, data and schemas must remain compatible across both versions during transition, and sessions may be disrupted on cutover. If green fails after taking traffic, routing can revert to blue only if data state and APIs remain backward-compatible.

Blue-green routing requires explicit tracking of which pool is active, which is candidate, and the criteria for swapping roles. Do not rely solely on color labels or aliases if backend states are not tracked consistently in the control plane.

## 10. Health-Aware Routing, Failover, and Fallback

Routers must remove ineligible backends from serving pools. Readiness typically signals whether an instance can serve new requests; health checks and outlier detection catch backends repeatedly returning errors or high latency.

Common mechanisms:

- **Readiness-based endpoint selection:** includes only ready instances in the pool.
- **Outlier detection:** temporarily ejects backends exhibiting abnormal error rates or timeouts.
- **Circuit breaker:** stops sending further requests to a failing dependency or backend for a cooldown period.
- **Bounded retries:** retries eligible requests on another backend for safely retryable errors.
- **Fallback:** fails over to another version or region when the primary backend stops responding.

Use caution retrying write requests. If a backend already committed before its response dropped, retrying can duplicate side effects. Retry only idempotent requests, requests with idempotency keys, or flows with status lookup mechanisms.

Fallbacks must also respect environment and data boundaries. Never fail over production requests to staging simply because staging is healthy. When no valid production backend is available, controlled request rejection is safer than routing into an environment with different data or permissions.

## 11. Route Changes and Configuration Consistency

Routing rules typically live in a control plane, gateway config, or service mesh policy. When changing weights, cohorts, or backend pools, know which proxies have received the update and when it takes effect.

Key questions:

- Is configuration validated before publishing?
- Are updates applied atomically or incrementally across multiple proxies?
- Can you roll back to a previous route revision?
- Will DNS TTL, connection reuse, or caching keep requests on old routes?
- If the control plane becomes temporarily unreachable, does the data plane keep its last-known config or fail new routes?
- Who is authorized to change production routes, and are changes audited?

Version routing policies and record changes alongside release IDs. For broad changes, apply first to a single gateway or small cohort, verify results, and then expand. Default rules must be explicit; if no rule matches, handle via fail-closed policy or a well-defined stable route rather than picking a backend randomly.

## 12. Observing Traffic by Environment, Version, and Cohort

To evaluate routing, you must know where requests actually went. Logs, metrics, and traces should record relevant attributes:

- Target environment and region.
- Backend release ID or version.
- Applied route rule or routing policy revision.
- Non-sensitive, authorized cohort or tenant group.
- Selected backend, response status, and latency.
- Reason for fallback, retry, or backend ejection.

Key metrics include per-version request count, error rate, p50/p95/p99 latency, timeouts, retries, saturation, dropped sessions, and business metrics. Compare stable and canary across identical time windows, request types, and comparable user groups.

Do not place user IDs, emails, or tokens into metric labels, which drives up cardinality and risks exposing personal data. Use controlled cohort IDs or tenant groups in metrics, and log granular identifiers only in access-controlled logging systems when strictly necessary.

## 13. Example: Routing 5% of Tenants to a New Orders API Version

Suppose `orders-api:3.4.0` deploys alongside `3.3.x`. The team wants to test the new version on 5% of production tenants before expanding.

The gateway authenticates requests, extracts the tenant ID from a trusted identity context, and maps the tenant to a stable cohort. Tenants in the test bucket route to the `orders-api-3.4.0` pool; others route to `orders-api-3.3.x`. Both pools operate against a compatible database schema during rollout and are tracked via version-segmented metrics.

Initially, the team enables the cohort only for internal accounts. After verifying requests, permissions, and data integrity, they expand to 5% of tenants. Dashboards compare order-creation success rates, 5xx errors, latency, and retries across both versions. If the canary crosses error thresholds or failed orders climb, the gateway returns the test cohort to stable while preserving traces for investigation.

Once metrics remain steady through the observation window, the team expands the cohort step by step. Upon completion, the default route shifts to `3.4.0`, keeping `3.3.x` alive for the rollback window. Old backends are retired only after confirming no dependent sessions or tasks remain and data matches recovery plans.

## 14. Common Routing Mistakes

**Routing on client-supplied headers:** users can select unauthorized cohorts or backends. Validate attributes at the gateway and strip untrusted headers.

**Using DNS alone for canaries:** caching and persistent connections skew traffic splits and slow down changes. Use request-level routing layers when tighter precision is needed.

**Weights ignoring capacity:** a lightly provisioned canary receives more load than it can handle. Size weights to capacity and watch saturation.

**Unstable cohort assignments:** the same user bounces between versions across requests, breaking sessions or skewing test data. Use stable identifiers and reliable assignment logic.

**Version-blind metrics:** canary errors get hidden inside aggregate service numbers. Segment by version, cohort, and request type.

**Cross-environment fallbacks:** production requests get routed to staging or incompatible data regions. Restrict fallbacks strictly to authorized backends in the same environment and data policy.

**Out-of-sync route publishing:** some proxies run new rules while others run old ones. Version policies, monitor propagation, and verify before ramping traffic.

## 15. Pre-Change Traffic Routing Checklist

Before shifting traffic to a new version or cohort, verify:

- Hostnames, environment IDs, regions, and backend pools map to the right environment.
- New backends pass readiness and have sufficient capacity for planned weights.
- Artifacts/versions are explicitly identified and tied to a release record.
- Header, cookie, or tenant rules rely on verified attributes.
- Cohort assignment is stable and does not replace backend authorization.
- Stable and canary remain compatible across data, APIs, and messages during overlap.
- Ramp/step-down thresholds and stop conditions cover both technical and business metrics.
- Retries apply only to safely retryable operations.
- Fallbacks never cross environment or data-permission boundaries.
- Routing policies are versioned, audited, and support reverting to prior revisions.
- Dashboards segment requests by version, environment, and cohort without exposing sensitive data.
- Propagation, DNS/caching, and backend-removal behavior have been tested.

Routing by environment, version, and user cohort lets teams control the blast radius of every release. When routes are authenticated, appropriately weighted, cohort-stable, health-aware, and observed per version, traffic can shift progressively to new builds with clear fault detection and recovery.
