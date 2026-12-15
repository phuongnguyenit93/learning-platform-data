# Rate Limiting: Controlling Request Rates to Protect Services and Resources

**Rate limiting** is a mechanism that caps the number of requests, operations, or resource consumption within a defined timeframe or budget. The goal is to mitigate abuse, credential attacks, scraping, spam, resource exhaustion, and unexpected costs while maintaining fairness across users, tenants, and services.

Rate limiting is part of the attack surface because policies, counters, identity keys, gateways, APIs, queues, and storage can all be abused or misconfigured. Overly broad limits can let a single principal exhaust resources; overly tight limits can cause denial of service for legitimate users. A system limiting solely by IP can be bypassed via proxies or penalize many users behind shared NAT. A system limiting only at the gateway can miss direct backend calls or internal jobs.

This lesson focuses on identifying resources to protect, selecting dimensions and algorithms, implementing multi-layer enforcement, handling distributed environments, preventing bypasses, measuring, and testing rate limiting.

## 1. Rate Limiting in the Attack Surface

Rate limiting controls the rate or volume of operations. It can apply to:

- HTTP requests by IP, user, API key, token, tenant, or route.
- Logins, password resets, MFA challenges, and token issuance.
- Resource-intensive API operations such as search, export, reporting, or upload.
- Database queries, cache misses, external API calls, and background jobs.
- Message publishing/consumption and event processing.
- Email, SMS, notification, and webhook delivery.
- File conversion, image processing, archive extraction, and AI inference.
- Administrative actions, bulk operations, and resource provisioning.
- Cloud, compute, storage, bandwidth, or third-party service costs.

A rate limit policy must define:

- **Subject:** who or which component is limited?
- **Action:** which requests/operations are counted?
- **Resource:** which resource or service needs protection?
- **Budget:** how many requests/cost units are permitted?
- **Window:** over what time interval?
- **Burst:** are short-term spikes permitted?
- **Scope:** limited per user, tenant, route, region, or system-wide?
- **Enforcement:** which component enforces and what happens when counters fail?
- **Feedback:** how do clients receive retry/limit details?

### 1.1. Rate limiting vs. quotas and concurrency limits

| Mechanism | Purpose | Example |
|---|---|---|
| Rate limit | Cap rate over time | 100 requests/minute |
| Quota | Cap total budget in a period | 50,000 API calls/month |
| Concurrency limit | Cap tasks running simultaneously | 10 concurrent exports/jobs |
| Payload limit | Cap size per request | 10 MB/request |
| Timeout | Cap processing time | 5 seconds/request |
| Circuit breaker | Stop calling failing dependencies | Pause external API calls |
| Queue bound | Cap queued work | 1,000 messages |

These mechanisms complement each other. Rate limits do not replace payload size limits, timeouts, concurrency controls, or quotas. A single request can consume massive CPU/memory; many small requests can drive high costs when each triggers an external API or expensive query.

### 1.2. Why is rate limiting a security control?

Rate limiting can mitigate:

- Brute force and credential stuffing.
- Password reset/MFA abuse.
- Enumeration and scraping.
- API flooding and application-layer denial of service.
- Spam, email/SMS abuse, and webhook flooding.
- Resource exhaustion via expensive queries or file processing.
- Anomalous cost spikes from automation or compromised keys.
- One tenant consuming all capacity of a shared system.

Rate limits do not stop all network-layer DDoS. Combine with upstream DDoS protection, WAF, network filtering, caching, autoscaling, queues, admission control, and incident response.

## 2. Identifying Resources and Protection Targets

Do not start with a single blanket requests/minute number for every endpoint. Identify bottlenecks and business impact first.

Resources to protect:

- CPU, memory, and worker threads.
- Connection pools and database query capacity.
- Caches, storage IOPS, and object operations.
- Network bandwidth and outbound connections.
- Third-party API quotas and per-call costs.
- Queue depth and consumer throughput.
- Email/SMS provider quotas.
- Expensive searches, reports, exports, and conversions.
- Authentication backends and identity providers.
- Human operator capacity and support workflows.

Each route/action should have a profile:

| Attribute | Question |
|---|---|
| Cost per request | How many resources does a request consume? |
| Peak capacity | What throughput can the service sustain? |
| Latency budget | What is the target processing time? |
| Concurrency | How many simultaneous operations are safe? |
| Dependencies | Are there database or vendor quotas? |
| Abuse impact | What consequences can abuse cause? |
| User expectation | How much burst do legitimate clients need? |
| Recovery | Can limits tighten or requests queue under overload? |

### 2.1. Cost-based limiting

Not every request carries equal cost. A simple search API may be cheap, whereas report exports or complex queries can consume heavy CPU, memory, and storage.

Cost units can replace simple request counts:

- Simple read: 1 unit.
- Multi-filter search: 5 units.
- Report generation: 20 units.
- Bulk export: 50 units.
- File conversion: scaled by size or processing time.

Costs must be estimated conservatively and never self-declared by clients. The server determines weights based on operation, resource size, query complexity, and policy.

### 2.2. Capacity and safety margin

Limits must sit at or below the safe capacity of dependencies. Leave margin for baseline traffic, retries, background jobs, and legitimate bursts. Never take peak load-test throughput directly as the production rate limit without accounting for variance, autoscaling lag, and failure modes.

## 3. Selecting Limiting Dimensions

Dimensions are the keys used to group requests and count usage. Choosing the wrong dimension enables bypasses or harms unintended users.

Common dimensions:

- Source IP or subnet.
- Authenticated user/principal.
- API key or client application.
- Access token subject and audience.
- Tenant/account/project.
- Resource ID or owner.
- Route, HTTP method, or operation type.
- Region, environment, or service.
- Device/session or credential identifier.
- Cost center or billing plan.

### 3.1. IP-based limits

IP limits help at the edge for unauthenticated requests. However, IPs can change or be shared across NATs, proxies, or mobile carriers. IPv6 privacy addresses can make one user appear under many addresses.

Controls:

- Trust forwarded IP headers only from managed proxies.
- Never let client-sent `X-Forwarded-For` determine identity.
- Define how IPv4/IPv6 and subnets are normalized.
- Avoid overly low limits for shared NATs.
- Combine IP with identity or route risk.
- Monitor traffic distribution by IP/subnet.

### 3.2. User- and principal-based limits

After authentication, limit by stable subject ID or account ID. Do not use raw usernames/emails as keys if they can change or contain personal data.

When accounts are unauthenticated, combine IP, device signals, normalized account identifiers, and challenge policies. Never let attackers vary headers or query parameters to mint fresh keys.

### 3.3. API keys and client applications

API keys can represent an application or integration. Limiting by key controls partners and automation. Handle key rotation, multiple keys per customer, key revocation, and key sharing.

Do not treat an API key as an individual identity when multiple users share it. Add tenant/client dimensions or separate authenticated principals.

### 3.4. Tenant-based limits

Tenant limits protect fairness and costs in multi-tenant systems. No single tenant should consume all shared capacity.

Combine:

- Per-user limits.
- Per-tenant aggregate limits.
- Per-route cost budgets.
- Per-tenant concurrency limits.
- Global service limits.

Do not limit solely per user, as a tenant can create many users or credentials to split usage.

### 3.5. Resource-based limits

Sensitive resources may require dedicated limits: sending OTPs to one phone number, resetting passwords for one account, triggering webhooks to one destination, or exporting a single dataset. Use stable resource references and protect key privacy.

## 4. Rate Limiting Algorithms

No single algorithm fits every workload. Selection depends on burst patterns, fairness, distribution, and accuracy requirements.

### 4.1. Fixed window counter

Fixed windows divide time into fixed buckets, such as each minute. Counters increment as requests arrive and reset at the next window.

Pros:

- Simple, low memory footprint.
- Easy to implement with atomic counters and TTLs.
- Suitable for coarse quotas and steady traffic.

Cons:

- Boundary bursts: clients can send nearly an entire quota at the end of one window and another full quota at the start of the next.
- Does not evenly smooth rates within a window.
- Clock skew or improper key expiry can affect accuracy.

Example: 100 requests/minute can permit nearly 200 requests within a few seconds across two window boundaries.

### 4.2. Sliding window log

Stores timestamps of individual requests within the recent interval. Before allowing a request, expired timestamps are pruned and remaining requests are counted.

Pros:

- Accurate rolling window enforcement.
- Eliminates fixed-window boundary bursts.

Cons:

- Memory grows with request count.
- Frequent read/delete/write operations.
- Can be costly at high throughput.

Suited for sensitive moderate-volume endpoints such as password resets or high-cost operations.

### 4.3. Sliding window counter

Combines counters from the current and previous windows, weighted by elapsed overlap time. Reduces memory compared to timestamp logs while smoothing edges better than fixed windows.

Results are approximate; verify whether accuracy matches risk. Suitable for general API throughput.

### 4.4. Token bucket

A bucket holds tokens. Requests consume tokens according to cost; tokens refill steadily over time up to a maximum capacity. Capacity permits short bursts, while refill rate governs sustained throughput.

Pros:

- Supports bounded bursts.
- Easily pairs with request costs.
- Fits APIs and uneven traffic.

Cons:

- Requires atomic updates to prevent concurrent quota overruns.
- Distributed state requires synchronization.
- Clocks and refill math must remain consistent.

### 4.5. Leaky bucket

Requests enter a queue or are processed at a fixed rate. Bursts are smoothed out, protecting downstream systems.

Pros:

- Steady throughput.
- Reduces bursts hitting databases or external services.

Cons:

- Adds latency and queueing.
- Requires queue bounds and overflow handling.
- Unsuited for every interactive API.

### 4.6. Concurrency limits

Caps simultaneously executing operations. Crucial for long-running or expensive requests.

Examples:

- Maximum 10 concurrent report generations per tenant.
- Maximum 50 file conversions across a worker pool.
- Maximum 20 database exports system-wide.

Concurrency limits need timeouts, cancellation, and lease expirations so slots do not stay locked indefinitely if a worker crashes.

## 5. Choosing Algorithms by Use Case

| Use Case | Suitable Mechanism | Notes |
|---|---|---|
| Login/password reset | Sliding window or small token bucket | Combine account, IP, and risk signals |
| Public API | Token bucket/sliding counter | Per-key and global limits |
| Expensive report/export | Cost-based token bucket + concurrency | Queueing and job status |
| External API calls | Leaky bucket/queue + quota | Respect vendor quotas |
| Tenant fairness | Per-tenant token bucket + global cap | Aggregate usage |
| Bulk operations | Concurrency + cost budget | Payload and result size limits |
| Message consumers | Queue bounds + consumer concurrency | Backpressure and DLQs |
| Edge DDoS | Upstream protection + coarse IP/subnet | Does not replace network defense |

Multiple algorithms can be layered across tiers. For example, gateways enforce coarse IP limits; applications enforce per-user/tenant token buckets; workers enforce concurrency limits; outbound clients enforce vendor quotas.

## 6. Designing Secure Keys and Counters

Rate-limit keys decide which requests share a budget. Keys must be stable, hard to spoof, and clearly scoped.

A key can include:

~~~text
service | environment | route_class | tenant_id | principal_id
~~~

Never put raw tokens or secrets inside keys. Use verified stable identifiers or keyed hashes when reducing data exposure. Avoid keys built from arbitrary headers, query parameters, or unverified client-supplied tenant IDs.

### 6.1. Key cardinality

Attackers can generate unbounded keys by varying `User-Agent`, headers, queries, or fake client IDs, exhausting counter-store memory and storage.

Controls:

- Use only verified dimensions.
- Cap new keys created per source/tenant.
- Set TTLs on counters.
- Limit key lengths and formats.
- Never spin up a separate bucket for arbitrary request values.
- Monitor cardinality and counter-store memory.

### 6.2. Atomicity

Concurrent requests can read the same counter and all get accepted, exceeding the limit. Use atomic increments/compare-and-set, transactions, or server-side scripts suited to the datastore. Test concurrency and race conditions.

### 6.3. TTL and cleanup

Counters need TTLs matching windows and retry behavior. Overly short TTLs reset prematurely; overly long TTLs accumulate stale keys. For token buckets, persist enough state to compute refills and clean up idle buckets.

## 7. Distributed Rate Limiting

In multi-instance/multi-region systems, local per-node counters allow total throughput to multiply beyond intended limits.

For example, 10 instances each permitting 100 requests/minute can permit 1,000 requests/minute total if state is unshared.

Patterns:

- Shared central counter store.
- Distributed cache with atomic operations.
- Consistent hashing routing keys to specific shards.
- Local token buckets allocated chunks from a global allocator.
- Hierarchical limits: global, region, tenant, user.
- Approximate limits for high-volume traffic when slight error margins are acceptable.

### 7.1. Centralized counters

Advantages include consistent policies and counters. Drawbacks include latency, network dependencies, and central stores becoming bottlenecks or single points of failure.

Protect counter services with dedicated authentication, network isolation, capacity planning, replication, and monitoring.

### 7.2. Local quota allocation

A global controller leases batches of tokens to each instance. Nodes enforce locally without calling the central store on every request. Handle unused quotas, node restarts, scale-outs, and quota revocation.

### 7.3. Multi-region

Clock skew, replication lag, and network partitions can introduce quota inaccuracy. Choose consistency per risk: login abuse may require strict limits; public read APIs may tolerate approximate budgets. Document error margins and partition behavior.

## 8. Multi-Layer Enforcement

Enforce rate limiting where appropriate context exists:

- CDN/WAF/edge: absorb floods and coarse IP abuse.
- API gateway: route, client ID, API key, and token scopes.
- Application: user, tenant, resource, and business operations.
- Workers/queues: concurrency, job costs, and backlogs.
- Outbound clients: vendor quotas and retry budgets.
- Databases: connection/query limits and resource governors.
- Identity services: login, MFA, resets, and token issuance.

Gateways cannot replace application-level enforcement. Backends need protection when direct routes, internal callers, or queue paths bypass gateways.

### 8.1. Trusted proxy chains

When using forwarded IPs, precisely define trusted proxies. Read headers overwritten only by trusted proxies; strip client-supplied headers. Otherwise, attackers can spoof IP keys and bypass limits.

### 8.2. Internal traffic

Internal services can also have bugs or be compromised. Enforce rate limits or quotas on service-to-service calls by workload identity, tenant, and operation cost. Do not exempt all internal requests.

### 8.3. Global safety limits

Alongside per-user/tenant limits, enforce a global cap protecting overall service capacity. When traffic exceeds capacity, admission control can reject or queue requests by priority.

## 9. Authentication Abuse and Enumeration

Authentication endpoints need dedicated limits because single requests can trigger lookups, password hashing, SMS/email sends, or recovery flows.

Login controls:

- Per-account and per-IP/subnet budgets.
- Progressive delays or risk-based challenges.
- Never permanently lock accounts solely because attackers flood attempts.
- Error messages that do not disclose account existence.
- Limits on password resets and MFA challenges.
- Monitoring for credential stuffing patterns.
- Protecting token issuance and refresh endpoints.
- Auditing factor resets and recovery actions.

### 9.1. Avoiding account lockout denial of service

If limits or lockouts key solely on username, attackers can lock out victims via repeated attempts. Combine account, source risk, device, and progressive challenges; provide safe recovery.

### 9.2. OTP and SMS abuse

Limit by account, destination phone/email, IP, device, and global provider quotas. Add cooldowns and verify intent. Prevent every retry from infinitely triggering a new SMS.

### 9.3. Enumeration

Keep responses and timing uniform enough to avoid revealing whether accounts, tenants, or resources exist. Rate limits reduce enumeration yet do not replace response design and authorization.

## 10. API Abuse, Scraping, and Bulk Operations

APIs can be abused to scrape data, enumerate identifiers, submit bulk mutations, or run costly queries.

Controls:

- Per-principal and per-tenant limits.
- Cost-based limits by query complexity.
- Pagination and maximum page sizes.
- Bulk operation size caps.
- Export quotas and concurrency caps.
- Search depth/filter allowlists.
- Caching and deduplication for repeated requests.
- Sensitive-resource rate limits.
- Auditing bulk actions and exports.

Do not rely on `User-Agent` or client-side delays to prevent abuse; these are trivial to spoof.

### 10.1. GraphQL and query complexity

A single GraphQL request can contain many resolvers or nested queries. Limit depth, complexity, alias counts, batch sizes, and execution times. Score fields/resolvers and reject queries exceeding budgets.

### 10.2. Bulk APIs

Bulk endpoints need limits on record counts, total bytes, cost, and concurrency. Process asynchronously via queues where appropriate; govern job creation and status polling so abuse does not simply shift from APIs to workers.

## 11. Fairness and Multi-Tenant Isolation

Rate limiting balances system protection with user experience. One tenant must not starve others; a shared NAT must not block hundreds of users.

Hierarchical model:

1. Global service budget.
2. Region/cluster budget.
3. Tenant quota.
4. User/client budget.
5. Resource/operation budget.

Baseline and burst capacity can scale by plan or service tier. Prevent any single tenant from purchasing quotas exceeding total capacity or impacting security-critical operations.

### 11.1. Weighted fairness

Requests carry differing costs. Use weighted token costs or fair queueing to allocate capacity. Heavy tasks must not monopolize worker pools and starve small requests.

### 11.2. Priority classes

Classify traffic as critical, interactive, background, and best-effort. Reserve capacity for authentication, health/recovery, or security events when appropriate. Never let attackers spoof priority headers; priority must be server-determined.

## 12. Responses When Limits Are Exceeded

HTTP APIs typically return `429 Too Many Requests` when clients exceed rate limits, optionally including:

- `Retry-After`.
- `RateLimit-Limit`.
- `RateLimit-Remaining`.
- `RateLimit-Reset`.
- Stable error codes and retry guidance.

Do not disclose detailed internal thresholds or anti-abuse signals if doing so helps attackers tune evasion.

### 12.1. Retry-After

Clients should honor `Retry-After` and apply exponential backoff with jitter. Never retry immediately in tight loops, as that worsens overload.

### 12.2. Retry budgets

Cap retry counts and total retry durations. Retry storms multiply traffic across services. Use idempotency keys for side-effecting operations and never blindly retry non-idempotent actions.

### 12.3. Error responses

Responses should guide legitimate clients without leaking account enumeration, other principals' quotas, or internal implementation. For authentication abuse, consider generic responses.

## 13. Queues, Backpressure, and Overload Handling

Edge rate limiting alone falls short if accepted requests enqueue work for background workers. Queues require bounds too.

Controls:

- Max queue depth and max message size.
- Per-tenant enqueue budgets.
- Consumer concurrency and processing rates.
- Backpressure toward producers.
- Retry limits and dead-letter queues.
- Message expirations and deduplication.
- Priority and fairness.
- Alerts on backlog age and processing lag.
- Circuit breakers for slow dependencies.

Do not throttle only enqueue rates if workers cannot keep up. When queues fill, explicitly define reject, load-shedding, persistence, or deferral behaviors.

### 13.1. Backpressure

Backpressure signals upstream callers to slow down when downstream approaches overload. Use bounded queues and controlled responses. Avoid unbounded buffers that exhaust memory or disk.

### 13.2. Load shedding

Near overload, drop low-priority or high-cost requests before the entire service fails. Rules must rely on server-side classification rather than trusting client-claimed priority.

## 14. Retries, Circuit Breakers, and Dependency Protection

Rate limits can trigger retries; failing dependencies can trigger simultaneous client and service retries, causing retry amplification.

Controls:

- Exponential backoff and jitter.
- Retry budgets across request chains.
- Idempotency and deduplication.
- Per-dependency circuit breakers.
- Timeouts and concurrency limits.
- Per-destination quotas for external APIs.
- Never retry permanent errors such as authorization denials.
- Never retry infinitely on `429` or `503`.
- Record retry counts and reasons.

Circuit breakers and rate limiting differ: rate limits protect budgets; circuit breakers stop calling unhealthy dependencies. Combine both when needed.

## 15. Bypasses and Common Design Flaws

Common bypass vectors:

- Rotating IPs via proxies, IPv6, or botnets.
- Spoofing forwarded headers.
- Creating multiple API keys/users/tenants.
- Varying casing, encoding, route aliases, or HTTP methods.
- Calling backends directly to bypass gateways.
- Exploiting multiple regions/instances with local counters.
- Varying arbitrary headers/queries to generate fresh keys.
- Shifting operations to queues or alternate endpoints.
- Using alternate credentials for the same account/resource.
- Exploiting retries or race conditions.

Countermeasures:

- Use authenticated principals and canonical resource keys.
- Enforce across multiple layers.
- Use shared/distributed budgets for global limits.
- Cap key cardinality.
- Normalize routes and identities.
- Protect against direct backend exposure.
- Test concurrency and failover.
- Correlate activity across linked identities.
- Maintain global safety caps.

### 15.1. Fail-open vs. fail-closed

When the counter store fails, systems need an explicit policy:

- **Fail-open:** allow requests through to preserve availability; fits certain low-risk reads yet opens abuse vectors.
- **Fail-closed:** reject or defer requests; fits high-risk operations yet affects availability.
- **Degraded mode:** apply conservative local limits or temporary queueing.

Choose per operation, risk, and business criticality. Never apply one uniform fallback across the entire API.

### 15.2. Counter store compromise

The rate-limit store is a security-relevant dependency. Protect networking, identity, ACLs, data integrity, key cardinality, and admin access. If attackers alter counters or policies, they can bypass limits or block legitimate users.

## 16. Adaptive and Risk-Based Rate Limiting

Adaptive limits adjust based on risk signals, capacity, or behavior using:

- Login failure ratios.
- New device/IP/ASN signals.
- Request velocity and burst patterns.
- Account age and session assurance.
- Tenant history and baselines.
- Endpoint cost and current load.
- Bot/automation scores.
- Abuse reports or fraud signals.

Adaptive policies must be internally transparent, define fallbacks when risk engines fail, and avoid excessive false positives. Never let clients supply risk scores. All threshold changes require versioning and auditing.

### 16.1. Progressive friction

Escalate friction gradually: delays, CAPTCHAs/challenges, MFA step-ups, or manual reviews. Match challenges to risk and business impact. Challenges do not replace hard limits for resource exhaustion.

### 16.2. Dynamic capacity

Autoscaling does not eliminate rate limits. Scaling has ceilings and drives costs. Pair with capacity-aware admission control, global budgets, and cost ceilings.

## 17. Observability and Alerting

Metrics should include:

- Allowed/rejected requests by route and reason.
- Usage by principal, tenant, client, and source.
- Remaining budgets and reset times.
- Burst sizes and token refills.
- Concurrency, queue depth, and backlog age.
- `429`/`503` rates and `Retry-After` behavior.
- Counter store latency/errors.
- Key cardinality and memory usage.
- Dependency quotas/costs.
- False positives and support tickets.
- Fail-open/fail-closed events.
- Policy/config changes.

Logs should record identity reference, route, cost, decision, policy version, and correlation ID. Avoid logging tokens, passwords, or raw personal identifiers in counter keys/logs.

### 17.1. Alerts

Alert on:

- Spikes in `429` responses.
- A single tenant or principal consuming most capacity.
- Logins/resets/OTPs exceeding baseline.
- Slow or failing counter stores.
- Global budget nearing exhaustion.
- Continuously growing queue backlogs.
- Modified or disabled rate-limit policies.
- Routes invoked via direct backend paths.
- Anomalous external API cost increases.

### 17.2. Dashboards and reviews

Dashboards should distinguish abuse, marketing campaigns, client bugs, and overly tight policies. Periodically review false positives and false negatives; tune limits against production data and business events.

## 18. Policy and Change Management

Each policy needs:

- Owner and purpose.
- Scope (route, principal, tenant, resource).
- Algorithm and parameters.
- Effective time and expiration.
- Default/fallback behavior.
- Exceptions and approvals.
- Test evidence.
- Monitoring and alerts.
- Versioning and rollback.

Separate authoring, approval, and publishing rights for policies affecting multiple tenants or authentication. Never let application code raise limits or disable policies at runtime without auditing.

## 19. Scoped Testing of Rate Limiting

Testing must specify route, identity, tenant, environment, thresholds, algorithm, expected responses, and dependency-failure behavior.

Steps:

1. Verify rate-limit keys use authenticated identities.
2. Check thresholds and windows per route/action.
3. Test legitimate bursts and limit-exceeding bursts.
4. Test fixed-window boundaries or token refills.
5. Send concurrent requests to uncover race conditions.
6. Verify shared budgets across multiple instances.
7. Check per-user, per-tenant, and global limits.
8. Test spoofed forwarded headers and direct backend paths within scope.
9. Check key cardinality when varying headers/queries.
10. Verify `429` and `Retry-After`.
11. Test retry budgets and idempotency.
12. Simulate counter store timeouts/partitions.
13. Verify queue bounds and backpressure.
14. Confirm authentication endpoints do not cause account lockout DoS.
15. Test fairness across tenants and shared NATs.
16. Inspect metrics, alerts, and policy change audits.

Use test identities, synthetic traffic, and staging. Never flood production or impact users outside approved change windows.

### 19.1. Load and soak tests

Load tests identify capacity under rising traffic; soak tests detect memory leaks, counter accumulation, and drift over time. Test normal traffic, bursts, retries, dependency slowdowns, and autoscaling events.

### 19.2. Negative tests

Prove over-budget requests are denied; one tenant cannot swap keys for fresh quotas; clients cannot spoof forwarded IPs; direct backends cannot bypass enforcement; and counter store failures follow fallback policies.

## 20. Common Attack Paths

| Starting Point | Weak Condition | Impact Path |
|---|---|---|
| Login endpoint | No per-account/source limits | Credential stuffing or brute force |
| OTP send | Limited solely by IP | SMS/email abuse and costs |
| Leaked API key | No per-key quota | Scraping or bulk data extraction |
| Shared tenant service | Only per-user limits | Spin up multiple users to hog capacity |
| Gateway bypass | Backend lacks enforcement | Bypass edge rate limits |
| Forwarded IP spoof | Trusting client headers | Swap IP keys to bypass |
| Distributed deployment | Local counters per node | Total throughput exceeds global budget |
| Expensive report API | Generic request counts only | Resource exhaustion via heavy ops |
| Queue producer | No enqueue limits | Queue growth and worker starvation |
| Retry storm | No retry budgets | Traffic amplification and dependency outages |
| Counter key injection | Arbitrary key dimensions | Memory/cardinality exhaustion |
| Fail-open policy | Counter store failure | Unbounded abuse |

## 21. Remediation Prioritization

| Finding | Potential Impact | Remediation |
|---|---|---|
| Unthrottled login/reset | Credential attacks | Per-account/IP risk limits and progressive challenges |
| IP-only limiting | NAT false positives or proxy bypasses | Combine principal, tenant, and source |
| Missing global cap | Service-wide exhaustion | Global budgets and admission control |
| Expensive ops sharing read API limits | Resource abuse | Cost-based policies and concurrency |
| Non-atomic counters | Concurrent limit overruns | Atomic updates and race tests |
| Local counters across nodes | Inaccurate total limits | Shared/distributed budgets |
| Unbounded retries | Retry amplification | Retry budgets, backoff, and idempotency |
| Unbounded queues | Memory/disk exhaustion | Backpressure and queue caps |
| Default fail-open | Bypass on store outage | Risk-based degraded/fail-closed policies |
| Untrusted-header keys | Bypasses/cardinality attacks | Authenticated stable keys and normalization |

Prioritize by business impact, resource cost, exposure, identity assurance, and bypass ease. Authentication, OTPs, exports, expensive queries, and external APIs require dedicated policies.

## 22. Example Rate-Limit Policy

The YAML below illustrates a policy for a multi-tenant API.

~~~yaml
rate_limit_policy:
  service: customer-api
  owner_team: platform-security
  version: 4

  global:
    algorithm: token_bucket
    refill_per_second: 500
    burst_capacity: 1000
    action_on_exhaustion: reject

  dimensions:
    - authenticated_principal
    - tenant_id
    - route_class

  routes:
    - name: read-profile
      method: GET
      cost: 1
      per_user_per_minute: 120
      per_tenant_per_minute: 3000

    - name: password-reset
      method: POST
      cost: 5
      per_account_per_hour: 3
      per_source_per_minute: 20
      challenge_after_threshold: true

    - name: report-export
      method: POST
      cost: 25
      per_tenant_per_hour: 10
      concurrency_per_tenant: 2
      queue_limit: 50

  distributed:
    shared_counter: required
    atomic_update: required
    counter_ttl: policy-defined

  response:
    status_code: 429
    retry_after: required

  failure:
    counter_store_unavailable: degraded
    high_risk_action: fail_closed
    low_risk_read: conservative_local_limit

  audit:
    record_policy_version: true
    record_limit_decision: true
    raw_token_logging: prohibited
~~~

Declared policies do not prove enforcement on their own. Verify gateways, applications, counter stores, workers, and backends enforce matching scopes.

## 23. Example Over-Limit Response

HTTP response example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 30

{
  "error": "rate_limit_exceeded",
  "message": "Request limit reached. Retry later."
}
~~~

Exact headers and schemas must match the API contract. Never disclose internal counter key details or other principals' thresholds.

## 24. Rate Limit Management Lifecycle

1. **Inventory:** identify routes, actions, resources, and dependencies.
2. **Classify:** evaluate costs, abuse cases, and business criticality.
3. **Design:** select dimensions, algorithms, windows, and bursts.
4. **Implement:** enforce across edge/application/worker layers appropriately.
5. **Test:** verify concurrency, distributed state, and failure modes.
6. **Deploy:** roll out in stages and monitor false positives.
7. **Monitor:** measure usage, rejects, costs, queues, and counter health.
8. **Tune:** adjust with workload shifts and abuse signals.
9. **Review:** periodically audit policies, exceptions, and owners.
10. **Retire:** remove obsolete policies and unused counters.

## 25. Rate Limiting Checklist

- [ ] Resources and dependencies requiring protection are identified.
- [ ] Rate limits, quotas, concurrency, payloads, and timeouts are distinguished.
- [ ] Dimensions use verified identities/tenants.
- [ ] Forwarded headers or arbitrary client keys are not trusted.
- [ ] Appropriate per-user, per-tenant, and global limits exist.
- [ ] Operations with different costs are weighted.
- [ ] Algorithms suit burst patterns and workloads.
- [ ] Counter updates are atomic with accurate TTLs.
- [ ] Distributed deployments use shared or allocated budgets.
- [ ] Key cardinality and memory protections are active.
- [ ] Authentication/resets/OTPs have dedicated policies.
- [ ] Bulk/export/search operations have cost and concurrency limits.
- [ ] Queues enforce bounds, backpressure, and retry limits.
- [ ] `429` and `Retry-After` are defined.
- [ ] Client retries apply backoff, jitter, and budgets.
- [ ] Fail-open/fail-closed choices match risk.
- [ ] Backends cannot be bypassed via direct routes.
- [ ] Policy changes have owners, approvals, versions, and audits.
- [ ] Metrics/alerts monitor rejects, costs, abuse, and counter health.
- [ ] Load, soak, concurrency, and negative tests exist.
- [ ] Runbooks exist for counter store or dependency failures.
- [ ] False positives and fairness are reviewed periodically.

## Conclusion

Rate limiting protects services by capping the rate, cost, or concurrency of requests and operations. Effective designs identify reliable resources, identities, and tenants; choose suitable algorithms; combine per-user, per-tenant, and global budgets; enforce across edge, application, worker, and dependency layers; handle distributed state, retries, and failure modes; and monitor fairness alongside abuse signals. A limit relying solely on IP or placed only at the gateway can be bypassed or harm unintended users. When policies have owners, scopes, and evidence and are tested under both normal and failure scenarios, rate limiting preserves availability, controls costs, and mitigates API abuse.
