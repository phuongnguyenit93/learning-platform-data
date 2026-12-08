# Per-Tenant Quotas, Rate Limits, and Logging

In a multi-tenant system, multiple customers or organizations share a single API and may share CPU, memory, databases, connection pools, queues, bandwidth, and downstream dependencies. If one tenant sends too many requests or generates excessively expensive work, that tenant can monopolize shared resources and slow down or disrupt service for other tenants. This phenomenon is commonly known as the noisy neighbor problem.

Per-tenant quotas, rate limits, and monitoring help cap resource consumption, allocate capacity fairly, and detect anomalous behavior. These mechanisms also assist incident investigation: operations teams can identify which tenant generated load, which endpoints were heavily used, and which limits were hit.

A critical prerequisite is that tenant context must be derived from a verified identity and propagated consistently across processing layers. If the server trusts a client-supplied `tenantId`, a caller can switch tenants to evade quotas or corrupt logs.

## 1. Distinguishing Quotas, Rate Limits, and Concurrency Limits

These three concepts are related but solve different problems:

| Mechanism | What Is Limited | Example |
|---|---|---|
| Rate limit | Request or operation rate over a time window | A tenant may call the search endpoint at most 120 times per minute |
| Quota | Total consumption budget within a cycle | A tenant may create at most 50,000 records per month |
| Concurrency limit | Number of operations executing simultaneously | A tenant may have at most 5 export jobs running concurrently |

Rate limits protect the system against traffic spikes or continuous loops. Quotas control total usage over longer periods. Concurrency limits prevent one tenant from tying up too many workers, threads, or connections at once.

Additionally, an API may need to limit request sizes, records per batch, storage capacity, download bandwidth, background task counts, execution duration, or query cost. Do not count HTTP requests alone, because two requests can incur vastly different costs.

For example, reading an order status may require only a small query, whereas an export request may scan millions of rows and generate a large file. If both count as one request, simple rate limiting will not reflect actual resource consumption.

## 2. Identifying a Trusted Tenant

All per-tenant quotas and logs depend on identifying the right tenant. Tenant context must be constructed from a verified identity or relationship, such as:

- A tenant claim in an access token whose signature, issuer, audience, and expiration have been verified.
- A user-to-tenant membership relationship looked up from a trusted data store.
- An API key or service identity mapped to a tenant in a credential store.
- A tenant context established by a trusted gateway after authentication and protected when forwarded.

Never use a `tenantId` from query parameters, request bodies, or arbitrary headers as the source for quota decisions. For example, a client sending `X-Tenant-Id: tenant-b` does not mean the request should be billed against tenant B. The server must verify the caller is authorized to act in that tenant; otherwise, reject the request.

### 2.1. Distinguishing Users, Tenants, and Clients

A user can belong to multiple tenants; a tenant can have multiple users, API keys, and service accounts. Therefore, the system must clearly define what each quota applies to:

- **Tenant:** caps total shared resource usage for an organization.
- **User:** prevents a single member from generating excessive load within a tenant.
- **API client/key:** constrains a specific integration app or credential.
- **Endpoint/action:** specifically protects resource-intensive or sensitive operations.
- **Global:** protects the overall capacity of the entire system.

Limit layers should work together. A tenant may still have remaining quota while one user inside the tenant is rate-limited; conversely, a user may not exceed their personal limit while the tenant's aggregate load has exhausted its budget.

### 2.2. Propagating Tenant Context Across Services

When a request traverses multiple services, tenant context must be propagated via a trusted internal mechanism. Services must authenticate the caller and reject tenant headers from unauthorized sources.

Reference flow:

~~~mermaid
flowchart TD
    A[Client request] --> B[Authenticate credential]
    B --> C[Resolve tenant membership]
    C --> D[Create trusted tenant context]
    D --> E[Apply global, tenant and user limits]
    E --> F[Execute API operation]
    F --> G[Propagate trusted context to services]
    G --> H[Record tenant-scoped logs and metrics]
~~~

Do not rely on thread-local or request context in asynchronous tasks without passing it explicitly. When enqueuing work, persist the verified tenant identity alongside job metadata; workers must authenticate the message source and verify which tenant owns the job before processing.

## 3. Designing Resource- and Business-Aligned Quotas

Quotas should map to the actual resources consumed by the API. They can be grouped into categories:

| Category | Example Quotas | Risk Mitigated |
|---|---|---|
| Request/API | Number of requests or actions per period | Excessive API call volume |
| Data | Created records, imported/exported records | Heavy database load and batch processing |
| Storage | File storage size, stored object count | Storage exhaustion and storage costs |
| Compute | Weighted tasks or processing units | CPU- or time-intensive workloads |
| Network | Upload/download bytes | Bandwidth saturation |
| Concurrency | Heavy requests or active running jobs | Worker, thread, and connection exhaustion |
| External dependency | Calls to third-party services | Exceeding vendor quotas or overloading upstreams |

### 3.1. Setting Quotas by Endpoint and Cost

Each endpoint should be classified by resource consumption and impact:

- Simple reads: limit by request count and page size.
- Search: limit rate, filter count, query depth, and result count.
- Batch create/update: limit item count and total operations.
- Exports/reports: limit concurrent running jobs, output size, and execution duration.
- Uploads: limit bytes, file count, and tenant storage quota.
- Financial actions: limit rate, enforce idempotency, and apply dedicated business controls.

Some endpoints should charge cost units instead of treating every request equally. For example, a small read query might cost 1, a complex search 5, and a large export 50. This is an illustrative model; weights must be calibrated from real metrics and do not replace dedicated limits on bytes, concurrency, or duration.

### 3.2. Distinguishing Hard Quotas and Soft Quotas

- **Hard quota:** once the budget is exhausted, new operations are rejected until quota is replenished or the cycle resets.
- **Soft quota:** the system alerts or records overages while still allowing usage within a burst allowance or grace period.

For example, a tenant may have a hard quota on storage capacity while receiving warnings at 80% and 95%. For certain services, a soft quota might let in-flight work finish while blocking new job creation. Policy must specify which requests are rejected and how previously allocated resources are handled.

### 3.3. Example Plan-Based Quota Table

The following numbers only illustrate how to model tiers, not default recommendations for every system:

| Tenant Tier | Read Requests/Minute | Concurrent Export Jobs | Storage Capacity |
|---|---:|---:|---:|
| Starter | 60 | 1 | 5 GB |
| Standard | 300 | 3 | 100 GB |
| Enterprise | 1,200 | 10 | By contract |

Do not rely solely on plan names to decide permissions. Effective quotas should come from managed, versioned policy/configuration applied consistently across instances.

## 4. Choosing the Right Rate Limiting Algorithm

Each algorithm handles bursts, precision, and state storage overhead differently.

| Algorithm | How It Works | Advantages | Limitations |
|---|---|---|---|
| Fixed window | Counts requests within fixed time windows | Simple, minimal state | Can allow bursts across window boundaries |
| Sliding log | Stores timestamps of each request in a sliding window | Time-accurate | High memory and operation overhead |
| Sliding window counter | Combines counters from current and previous windows | Balances accuracy and cost | Results can be approximate |
| Token bucket | Tokens refill at a steady rate; each request consumes tokens | Allows bounded bursts while capping long-term rate | Requires consistent token state storage |
| Leaky bucket | Requests are processed or emitted at a steady rate | Smooths out bursts | Can increase latency or require queues |

### 4.1. Token Bucket

Token bucket is often well suited for APIs that allow short bursts while maintaining an average rate. A bucket has maximum capacity B tokens; tokens refill at rate r tokens per second. A request with cost c is accepted only if the bucket contains at least c tokens.

For example, a bucket with capacity 100 tokens refilling at 10 tokens per second lets a tenant send a burst up to accumulated tokens, but sustained traffic is capped near the refill rate. For endpoints with varying costs, heavier requests consume more tokens.

### 4.2. Fixed Windows and Boundary Bursts

Suppose the limit is 100 requests per minute. A tenant could send 100 requests at the end of one minute and another 100 at the start of the next. Within a brief span, the server can receive nearly 200 requests even though neither window exceeded the threshold.

If an endpoint is vulnerable to overload, consider sliding windows, token buckets, or combining rate limits with concurrency limits. Simple algorithms may still fit daily or monthly aggregate quotas where boundary bursts have less impact.

### 4.3. Concurrency Limits

Rate limits do not cap active in-flight requests if requests are slow. For example, a tenant sending 10 requests per second where each takes 30 seconds can accumulate hundreds of concurrent requests.

Concurrency limits keep in-flight tasks below a threshold. When slots are full, the system can reject immediately or enqueue requests in a bounded queue with a maximum wait timeout. Unbounded queues merely shift overload from threads into memory.

## 5. Applying Multi-Level Limits

A multi-tenant architecture should enforce multiple limit layers:

1. **Global limit:** protects total system capacity and downstream dependencies.
2. **Tenant limit:** ensures no single tenant monopolizes shared resources.
3. **User/client limit:** prevents a single credential or user from creating anomalous load within a tenant.
4. **Endpoint/action limit:** protects particularly expensive or sensitive operations.
5. **Object/business limit:** e.g., payment retry attempts on one order or exports of a report.

Evaluation order should be designed to fail fast without creating side effects. For example, before creating an export job, the server can check global capacity, tenant concurrency, user rate limit, and export quota. If any layer rejects, do not create the job or deduct non-refundable business quota.

Do not limit solely by IP address. Many legitimate users may share a NAT or proxy, while a single tenant may use multiple IPs or API keys. IP is a supplementary signal, not a replacement for tenant identity.

## 6. Implementing Distributed Rate Limiting

In environments with multiple application instances, in-memory counters on individual instances do not enforce an accurate tenant limit. With four instances each allowing 100 requests/minute, a tenant could reach roughly 400 requests/minute when traffic is distributed.

Redis or a centralized quota service can share state across instances. Checking and updating counters must be atomic so two concurrent requests do not both observe remaining quota and both get accepted.

### 6.1. Fixed-Window Counter Example with Redis Lua

The following script illustrates incrementing a counter and setting a TTL in a single atomic operation:

~~~lua
local current = redis.call('INCR', KEYS[1])

if current == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end

local limit = tonumber(ARGV[2])
if current > limit then
    return {0, current}
end

return {1, current}
~~~

The application passes the bucket key, window TTL, and request limit. The first return value indicates whether the request is allowed or rejected; the second is the count recorded in the window. This is a basic fixed-window example, carrying the boundary-burst behavior noted above.

### 6.2. Designing Keys by Tenant and Action

Keys must distinguish tenant, quota type, and endpoint scope. Example:

~~~text
rate:{tenant-opaque-id}:orders-read:minute
rate:{tenant-opaque-id}:payment-refund:minute
quota:{tenant-opaque-id}:export:month
concurrency:{tenant-opaque-id}:export
~~~

The tenant identifier in the key must come from a trusted tenant context. Use a stable internal ID or obfuscated identifier; never put emails, organization names, or personal data into keys. Normalize keys to prevent special characters, namespace collisions, and errors when tenants are renamed.

With Redis Cluster, keys participating in a Lua operation must follow the cluster's hash-slot rules. If one request checks multiple buckets simultaneously, key design and scripts must guarantee those keys can be processed atomically in your topology. Never assume arbitrary keys can always participate in a single distributed transaction.

### 6.3. Handling Quota Store Failures

If Redis or the quota service becomes unavailable, have an explicit policy:

- **Fail closed:** reject operations when quota cannot be verified. Suitable for high-risk actions or hard-capped resources.
- **Controlled fail open:** temporarily allow traffic within a fallback budget or local cap. May suit low-risk read endpoints while still protecting global capacity.

Never silently fall back to unlimited local counters, as this multiplies quotas by the number of instances. Any fallback must have explicit bounds, maximum duration, metrics, and alerts.

In multi-region deployments, decide whether quotas are global or per-region. Eventual-consistency counters can permit temporary overages; if a limit is a hard quota, allocate per-region budgets or use a coordinator with appropriate consistency.

## 7. Handling Requests Exceeding Limits

When a tenant exceeds a rate limit, APIs typically return HTTP 429 Too Many Requests. The response can include Retry-After to tell the client when to retry. For exhausted long-term quotas, the contract should explain the reset schedule or how a tenant can obtain additional budget.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json

{
  "type": "about:blank",
  "title": "Rate limit exceeded",
  "status": 429,
  "detail": "The tenant has exceeded the allowed request rate."
}
~~~

RateLimit-Limit, RateLimit-Remaining, and RateLimit-Reset headers can be included if aligned with your API standards and contract. Values should accurately describe the active bucket; avoid returning sensitive internal details or leaking another tenant's quota.

Clients should use exponential backoff with jitter when retrying, honor Retry-After, and avoid tight retry loops. For data-creation or financial actions, require an idempotency key so retries after a 429 or timeout do not cause duplicate side effects.

If a request is rejected before processing, do not count it as a successful business operation. However, the system can still record rejection counts in a separate protective counter to detect abuse. Distinguish request count, accepted operations, and billable usage.

## 8. Tenant Fairness and Noisy Neighbor Protection

Per-tenant rate limits are foundational but do not guarantee fairness if all tenants share a queue or pool where a large tenant can consume all slots before smaller tenants.

Fairness techniques:

- Separate concurrency limits per tenant.
- Dedicated queues or logical queues per tenant.
- Weighted fair queuing to allocate workers according to approved weights.
- Batch size and execution time caps.
- Per-tenant connection or concurrent query limits where supported by the architecture.
- SLA-based prioritization while still maintaining hard caps per tenant.
- Circuit breakers and bulkheads so errors or high load in one tenant do not spill over to others.

For example, a tenant may be limited to 3 concurrent exports while the system has 20 export workers total. Queues should prevent one tenant from submitting thousands of jobs ahead of everyone else and filling all wait slots. Use per-tenant queues or a fair scheduler distributing turns.

Do not use a single flat quota across all tenants when contracts or resource tiers differ. Equally, do not let high-paying tenants bypass global limits entirely; global protection remains necessary to protect the service and all other tenants.

## 9. Quotas for Asynchronous Tasks

Exports, imports, reports, image processing, and data synchronization typically run in the background. If you rate-limit only the job-creation request, a tenant can enqueue large numbers of pending jobs and saturate the queue.

Controls required:

- Pending and running jobs per tenant.
- Jobs created within a time window.
- Total records or bytes a job may process.
- Maximum execution time and retry count.
- Output storage size and file retention lifetime.
- Permissions to download outputs and view job status.

When enqueuing a job, store the verified tenant context, creating principal, operation type, quota reservation, and correlation ID. Workers must verify the message came from a trusted producer, validate the tenant, and enforce quotas at execution time. Never trust a `tenantId` field in a message if the producer or transport has not been authenticated.

If quota is reserved upon job creation, release it when the job is canceled or fails before consuming resources. For retried jobs, idempotency and reservation state must prevent deducting quota multiple times. If work partially consumed resources, define the usage accounting policy clearly.

## 10. Per-Tenant Logs, Metrics, and Traces

Quotas only reject or throttle load. Logs and telemetry explain what is happening, which tenant is consuming resources, and why a request was rejected.

### 10.1. Recommended Log Fields

Structured logs can record:

- Internal tenant ID or obfuscated identifier.
- Principal/client identity in a policy-compliant form.
- Endpoint template and HTTP method.
- Action or resource type.
- Outcome: allowed, denied, throttled, quota_exceeded, or error.
- Bucket/quota type and policy version.
- Request/response size or cost units if needed.
- Latency, request ID, and trace ID.
- Handling region or service.

Log endpoint templates like /orders/{orderId} rather than paths containing raw IDs. Never log access tokens, API secrets, passwords, full payloads, or unnecessary personal data. When object IDs must be logged for investigation, apply masking policies, access controls, and retention limits.

### 10.2. Distinguishing Operational Logs and Audit Logs

Operational logs assist troubleshooting errors, latency, and usage levels. Audit logs record security- or business-significant actions such as role changes, data exports, refunds, or privilege denials. Both log types serve different purposes and have different retention periods and access controls.

Tenants should never directly read internal operational or audit logs. If providing usage reports to tenants, build a dedicated view containing only that tenant's data without exposing other tenants' IDs, requests, or activity.

### 10.3. Per-Tenant Metrics and Cardinality

Useful metrics:

- Accepted/denied requests by endpoint and outcome.
- Rate limit or quota hit counts.
- Request rate, latency, and error rate.
- Uploaded/downloaded bytes and storage usage.
- Queued/running/failed jobs and concurrency.
- Database query time or external dependency calls per workload group.

Do not put arbitrary tenant IDs into labels on every metric by default. A system with tens of thousands of tenants can produce very high cardinality, increasing costs and degrading monitoring backend performance.

Aggregate metrics by endpoint, plan, region, or quota type; store per-tenant details in access-controlled logs; maintain top-N tenant usage dashboards; or route tenant-specific metrics to a specialized monitoring system. Ensure aggregation still suffices to spot noisy neighbors and investigate individual tenants.

### 10.4. Propagating Context in Distributed Tracing

Trace context links requests across gateways, services, databases, and workers. A tenant attribute can be attached as an obfuscated identifier for investigations, without including sensitive data or creating unnecessary cardinality. Tracing sampling should retain sufficient traces for throttled requests, quota errors, and sensitive actions.

## 11. Policy Management and Quota Changes

Quotas often depend on plans, contracts, risk tiers, or custom agreements. Manage policies as versioned configuration:

- Each tenant has an effective policy and start date.
- Per-tenant overrides are permitted only with justification, approver, and expiration.
- Quota changes must be audited and rolled out consistently.
- Reset cycles must be clearly defined in UTC or a business timezone.
- New policies must define clear behavior for in-flight requests and already-enqueued jobs.
- When a tenant is suspended, quotas and API access must be handled per procedure.

Never edit quotas directly in Redis without updating the primary policy source. If counters and policies are decoupled, implement synchronization, cache invalidation, and configuration-change handling.

### 11.1. Quota Resets and Time Handling

Daily, monthly, or billing-cycle quotas must define:

- Cycle start and end boundaries.
- Applicable timezone.
- Handling of months with varying day counts.
- Behavior when a policy changes mid-cycle.
- Handling of in-flight usage or unfinished jobs at reset time.

Using UTC for stored timestamps and calculations reduces timezone-transition bugs. If contracts require resets in local timezones, convert explicitly at cycle boundaries and test DST transitions.

### 11.2. Alerting Before Hitting Quotas

Notifying at thresholds such as 70%, 85%, or 95% helps tenants and operations act proactively. Practical thresholds should reflect consumption velocity, time until reset, and service criticality.

Do not send a notification on every single request as a tenant approaches its limit. Aggregate alerts, apply cooldowns, and provide usage summaries. Alert payloads must contain only data belonging to the notified tenant.

## 12. Testing Quotas, Rate Limits, and Tenant Isolation

Tests must verify both limits and tenant boundaries. A rate limiter might work functionally while accidentally using one shared key for all tenants, allowing one tenant to consume another tenant's quota.

| Test Group | How to Test | Expected Result |
|---|---|---|
| Tenant identity | Change tenant ID in header, query, or body | Cannot switch tenant context without authorization |
| Isolation | Generate heavy load from tenant A, then call API as tenant B | B's quota remains independent per policy |
| Boundary | Send requests just below, at, and above threshold | Behavior matches quota definition |
| Burst | Send bursts at start/end of window | Algorithm handles bursts as documented |
| Concurrency | Launch multiple concurrent requests/jobs | Does not exceed tenant's concurrency limit |
| Distributed | Distribute requests across multiple app instances | Aggregate quota is enforced consistently |
| Atomicity | Send concurrent requests when bucket is nearly empty | No oversubscription beyond designed tolerance |
| Redis failure | Disconnect quota store in test environment | System honors fail-open/fail-closed policy |
| Retry | Client retries after 429 or timeout | Honors Retry-After and creates no duplicate side effects |
| Background job | Create, retry, cancel, and run jobs | Tenant context and reservations preserved accurately |
| Logging | Send requests from multiple tenants | Logs tag right tenant with no cross-tenant data leaks |
| Cardinality | Inspect metric labels with many tenants | Monitoring avoids unbounded cardinality |

Include integration tests spanning gateways and multiple application instances. Unit tests for a local counter do not prove distributed quotas work properly. For Redis Lua scripts or quota services, test concurrent operations and reset boundaries.

## 13. Common Mistakes

- **Trusting client-supplied tenantId:** callers switch tenants to evade quotas or skew logs.
- **Rate-limiting only by IP:** multiple tenants can share a NAT, and one tenant can use many IPs.
- **Capping only request count:** heavy and light requests are treated equally despite vastly different costs.
- **Using only local counters:** multiple instances multiply limits by replica count.
- **Using fixed windows for every endpoint:** boundary bursts can overload backends.
- **Missing concurrency limits:** slow requests or background jobs accumulate even at low request rates.
- **Unbounded queues:** overload shifts into queues and eventually exhausts memory.
- **Redis keys without tenant scope:** tenants share buckets or overwrite each other's state.
- **Ignoring quota store failures:** unlimited fallbacks disable protection.
- **Deducting quota multiple times on retries:** jobs or actions double-charge due to missing idempotency.
- **Arbitrarily logging tenant IDs and sensitive data:** logs become a data leak vector.
- **Putting all tenant IDs into metric labels:** monitoring backends overload due to high cardinality.
- **Failing to isolate usage reports:** tenants can observe other tenants' activity.
- **Unversioned policies:** instances enforce mismatched thresholds after config updates.

## 14. Pre-Release Checklist

- [ ] Tenant context is built from verified credentials or memberships.
- [ ] Tenant IDs from headers, queries, or bodies cannot alter caller scope.
- [ ] Dedicated quotas exist for key resources such as requests, data, storage, compute, and jobs.
- [ ] Rate limits exist at tenant and appropriate user/client/endpoint levels.
- [ ] Concurrency limits protect slow requests or long-running jobs.
- [ ] Endpoints are classified by cost; expensive requests have weights or dedicated limits.
- [ ] Rate limit algorithms match burst tolerance and accuracy needs.
- [ ] Distributed quotas update atomically and behave consistently across instances.
- [ ] Redis/quota stores have explicit timeouts, fallbacks, and fail-open/fail-closed policies.
- [ ] Asynchronous jobs carry verified tenant context and manage quota reservations.
- [ ] 429 responses include retry guidance matching the contract.
- [ ] Client retries use backoff, jitter, and idempotency for operations with side effects.
- [ ] Logs and traces attach accurate tenant context without tokens or sensitive payloads.
- [ ] Metrics avoid high cardinality while still detecting noisy neighbors.
- [ ] Tenants can view only usage reports and logs belonging to their own tenant.
- [ ] Quota policies have versions, reset rules, overrides, and auditing.
- [ ] Tests cover boundaries, cross-tenant isolation, concurrency, multi-instance, store failures, and background jobs.

Per-tenant quotas, rate limits, and logging must be designed as an integral part of tenant isolation. When tenant identity is verified, limits are enforced across multiple tiers, and telemetry reflects true scope, the system can mitigate noisy neighbors, allocate resources fairly, and investigate incidents without leaking data across tenants.
