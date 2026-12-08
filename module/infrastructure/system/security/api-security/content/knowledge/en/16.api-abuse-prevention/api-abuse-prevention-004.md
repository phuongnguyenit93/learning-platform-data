# Quotas by Client Plan and Business Rules

An API can authenticate clients properly, check scopes, and still be abused if it does not cap how many resources a client is allowed to consume. For example, an integration with `reports:export` permission might send thousands of large report export requests; a tenant might create multiple API keys to bypass per-key limits; or a client might hit an expensive search endpoint to exhaust connection pools and database resources.

Quotas (usage limits) define how much resource a client, tenant, or account may consume over a time period or contract cycle. Quotas should combine **client plans** (service tiers and granted entitlements) with **business rules** (rules governing features, data, and risk). A service plan can specify included requests or data volume; business rules can cap export counts, records per export, transactions, or total operation value.

In API Security, a quota is not merely a request counter. Proper design must define who is metered, the unit of consumption, the cycle, scope of enforcement, concurrent request handling, retries, plan upgrades/downgrades, exceptions, and responses upon exhaustion. Nor do quotas replace authorization: a client with remaining quota must still hold permissions for the function and the specific object.

## 1. What Are Quotas by Client Plan?

A client plan is a tier or contract tied to a client, project, workspace, tenant, or organization. Plans describe the entitlements a customer may use, such as:

- Included API requests per cycle.
- Number of records or data volume read/exported.
- Number of background jobs or concurrent tasks.
- Permitted features, such as bulk import, export, or webhooks.
- Business-specific allowances, such as invoices, sync runs, or transactions.

Illustrative example:

| Plan | Requests/Month | Exports/Month | Rows/Export | Concurrent Export Jobs |
|---|---:|---:|---:|---:|
| Starter | 100,000 | 20 | 5,000 | 1 |
| Growth | 1,000,000 | 500 | 50,000 | 3 |
| Enterprise | Per contract | Per contract | Per contract | Per contract |

These figures illustrate how entitlements are modeled, not pricing or commitments of any specific vendor. Real plans must derive from contracts, system capacity, and business models.

Plan-based quotas allow consistent limit enforcement across many clients without hardcoding conditionals in every controller. When a customer upgrades, entitlements update via policy/configuration; upon contract expiration or payment failure per terms, usage rights can be restricted according to subscription status.

## 2. Distinguishing Plan, Entitlement, Quota, and Rate Limit

These concepts are related but not synonymous:

| Concept | Meaning | Example |
|---|---|---|
| Plan | Service tier or contract tied to a client | Growth, Enterprise, or custom contract |
| Entitlement | Feature usage rights and limits granted by a plan | Export enabled, up to 50,000 rows per job |
| Quota | Maximum usage within a scope/cycle | 500 exports per month |
| Rate limit | Request rate over a short interval | 20 requests/second, max burst 40 |
| Concurrency limit | Number of active tasks or requests running simultaneously | Maximum 3 processing exports |
| Resource limit | Cost or size bound on a single operation | Maximum 100 MB input data |

A client can have remaining monthly quota and still exceed a per-second rate limit. Conversely, a client sending slowly can still exhaust its monthly quota. A client entitled to export without the required scope must still be rejected. Each mechanism addresses a distinct risk.

## 3. Identifying the Metered Subject

Before picking numbers, determine who the quota applies to. An API can involve multiple identities:

- API key identifying an integration or credential.
- OAuth client ID identifying the calling application.
- User ID identifying the end user.
- Project/workspace/tenant identifying the data and contract scope.
- Organization/account identifying the billing customer.

Do not default to scoping quotas solely by API key. If each key gets its own quota, one tenant can create multiple keys to multiply its allowance. For commercial quotas, an aggregate bucket per tenant or subscription is usually needed, optionally paired with per-key buckets to detect abused keys.

For example, a single request might need to satisfy simultaneously:

1. API key bucket: max 10 requests/second.
2. Tenant bucket: max 1,000,000 requests/month.
3. User bucket: max 100 report generations/day.
4. Endpoint bucket: max 5 concurrent running exports.
5. Global system bucket: total export capacity stays below operational threshold.

The quota subject must come from server-verified identity and subscription data. Never trust self-declared `plan=enterprise`, `tenantId`, or `clientId` in request bodies/queries. If the gateway forwards metadata, the backend must trust it only after authenticating the gateway boundary and stripping client-forged headers.

## 4. Designing Business Rules by Action and Resource

Some business operations cannot be adequately controlled by request counts alone. One request might create a tiny task or export millions of records. Choose consumption units reflecting actual cost and impact.

| Function | Appropriate Quota Unit | Applicable Business Rules |
|---|---|---|
| Standard API reads | Requests or cost points | Limits by client, tenant, and endpoint |
| Search | Weighted requests or result count | Limits on page size, filter depth, and query duration |
| Export | Jobs, row counts, or bytes | Limits on rows/file, exports per period, and concurrency |
| Import | Files, rows, or valid records | Limits on file size, row count, and allowed error count |
| Notifications | Messages per channel | Daily SMS/email limits and duplicate-send prevention |
| Invoicing | Invoices or documents | Limits by plan and accounting period |
| Payments | Transactions or monetary value | Limits on count, per-transaction value, and daily total |
| AI/compute | Tokens, CPU seconds, or billing units | Budget limits and concurrency |
| Webhooks | Deliveries and retries | Endpoint limits, backoff, and dead-letter policies |

Business rules should specify both allowance and rejection conditions. For instance, a plan allows 500 exports/month, yet a single export cannot exceed 50,000 rows; data belonging to other tenants is excluded from export scope; reports containing sensitive fields may require separate entitlements or approval.

Never let clients self-report consumption cost. The server must compute quota cost from verified operations, data, and policies. If a request sends `estimatedRows=100` while the actual query returns 50,000 rows, do not deduct quota solely by the client-supplied number.

## 5. Computing Effective Limits from Multiple Policies

A client can be subject to multiple limit layers simultaneously: plan, custom contract, tenant, endpoint, key, and anti-abuse policies. The system must define how they combine.

Example:

| Policy Source | Monthly Export Limit |
|---|---:|
| Growth Plan | 500 |
| Tenant Contract | 400 |
| Sensitive Data Export Endpoint | 100 |
| Approved Override | +20 |

Do not mechanically add numbers together. A common model enforces all independent buckets: a request must have remaining allowance across plan, tenant, and endpoint. Overrides modify only the specific bucket permitted by policy. When multiple maximum limits apply to the same metric simultaneously, the strictest limit typically governs; distinguish additive contractual allowances from independent per-endpoint caps.

Express policies structurally rather than scattering conditionals through code:

```yaml
planId: growth
features:
  report.export: true
quotas:
  api.requests:
    limit: 1000000
    period: calendar_month
  report.exports:
    limit: 500
    period: calendar_month
  report.export.rows_per_job:
    limit: 50000
concurrency:
  report.export.jobs:
    limit: 3
```

This is an example configuration. Real policies require versions, authoritative sources, effective dates, units, timezones, rollover rules, and exception handling.

## 6. Quota Cycles and Reset Timing

Quotas can use several cycle types:

- **Calendar period:** calendar day, week, or month, e.g., resetting at the start of the UTC month.
- **Rolling window:** counting usage over the past 24 hours or 30 days from the current moment.
- **Billing cycle:** aligned with each customer's contract start and end dates.
- **Lifetime allowance:** total allowance across an entire lifecycle or campaign.
- **Per-operation limit:** bounds per request/task, requiring no reset.

For example, calendar-month quotas and 30-day rolling quotas yield different outcomes. If a customer starts a plan on the 18th, the billing cycle may run from the 18th to the 17th of the following month; resetting on the 1st would not reflect the contract if billing cycles are used.

Every policy must define:

- Timezone for period calculation—store and process timestamps in UTC.
- Start/end timestamps and boundary transition rules.
- Whether unused quota carries over to the next period.
- How mid-cycle plan upgrades/downgrades affect remaining allowance.
- Which period counts a request that starts before reset and finishes after reset.
- Whether async jobs deduct quota on submission, execution start, or completion.

Do not reset by deleting all counters without leaving a trace. Tie counters to period keys or maintain a usage ledger for reconciliation, explanation, and incident recovery.

## 7. Request Quotas vs. Cost-Based Quotas

Counting every request equally is easy to implement but may not reflect real cost. For example:

- `GET /health` consumes virtually no resources.
- `GET /orders?page=0&size=20` has moderate cost.
- `POST /reports/export` can query millions of records and generate large files.
- `POST /search` with deeply nested filters can consume heavy CPU and database resources.

Cost units or weighted quotas can be used:

| Action | Illustrative Cost |
|---|---:|
| Read one object | 1 unit |
| Search up to 100 results | 5 units |
| Generate small report | 20 units |
| Export 10,000 rows | 100 units |
| Large data export | Calculated from actual rows/bytes |

Costs must be determined from server-side characteristics and measured performance. Prevent clients from passing `cost=1` to reduce deductions. When true cost is only known after processing, reserve a bounded estimate upfront, measure actual consumption, then settle or adjust per clear rules.

## 8. Reserve, Commit, and Release Quotas

For async tasks or expensive operations, separate holding quota from recording final consumption.

1. **Reserve:** check and hold a maximum estimated quota upfront to prevent concurrent requests from exhausting the same remaining balance.
2. **Execute:** run the task within defined resource limits.
3. **Commit/settle:** record actual consumption once the task completes.
4. **Release/refund:** release unused reserved amounts or refund quota upon failure according to policy.

For example, an export of 20,000 rows estimates 20,000 row units. The system reserves 20,000 units upon accepting the job; after exporting 18,500 actual rows, it settles 18,500 and releases 1,500. If the job fails before reading data, the entire reservation can be released. If the job consumed significant resources before failing, business rules must define what portion remains charged.

Reservations need an ID, status, expiration, and cleanup mechanism if a worker dies. Never leave hanging reservations permanently depriving customers of quota. When retrying the same job, use the same idempotency key so quota is not reserved twice.

## 9. Coordinating Rate Limits, Quotas, and Concurrency

A complete policy typically spans multiple layers:

| Mechanism | Protects Against | Example |
|---|---|---|
| Rate limit | Bursts and instantaneous load | 20 requests/second |
| Daily/monthly quota | Total usage over a period | 1 million requests/month |
| Concurrency | Active running tasks | Max 3 concurrent exports |
| Payload/page limit | Per-request cost | Max 100 MB or 1,000 records |
| Timeout | Resources held too long | Max 10-second query |
| Budget limit | Service cost or spend | Stay within monthly compute budget |

Do not raise monthly quotas to fix burst errors; nor raise rate limits to allow too many concurrent heavy jobs. Select the mechanism matching the cause being controlled.

Concurrency limits should use time-bound leases or distributed semaphores because workers can crash before releasing slots. Leases must renew while jobs remain active and expire safely. With simple increment/decrement counters, worker crashes can permanently leak slots or cause double-releases.

## 10. Quota Enforcement Algorithms

### Fixed Window

Counts usage within a fixed window, such as per minute or per month. Simple and state-efficient. Drawback is boundary bursts: a client can send nearly its full quota right before reset and again right after reset.

### Sliding Window

Calculates requests or usage over a moving window using event logs or sub-window bucket counters. Smoother enforcement, but requires more state or computation.

### Token Bucket

A bucket holds tokens refilled at a steady rate up to a maximum capacity. Each request consumes one or more tokens. Allows bounded bursts while maintaining an average rate. Token bucket fits rate limits; monthly quotas still generally require dedicated counters.

### Leaky Bucket

Requests are processed or drained at a steady rate. Smooths traffic and suits scenarios requiring paced task execution.

No single algorithm fits every metric. You can use fixed/calendar counters for monthly quotas, token buckets for rate limits, and leases/semaphores for concurrency. Algorithm choice must weigh accuracy, traffic volume, state cost, and fault tolerance.

## 11. Distributed Enforcement and Atomic Updates

Across multiple application instances, in-memory counters on one instance cannot enforce system-wide quotas. If 5 instances each allow 100 requests/minute, a client can reach nearly 500 requests/minute when traffic spreads evenly.

Common options:

- API gateway or rate-limit service backed by a shared state store.
- Redis with atomic operations or Lua scripts combining check and increment in one operation.
- Database transactions with row locks or conditional updates for high-audit quotas.
- Usage ledger/event stream paired with materialized counters for billing and reconciliation.

Checking quota then incrementing in two separate operations introduces a race condition:

```text
Request A: reads remaining = 1
Request B: reads remaining = 1
Request A: sees quota available -> allow
Request B: sees quota available -> allow
Request A: increments counter
Request B: increments counter
```

Both requests consumed the final remaining unit. Perform check-and-consume atomically via transactions, conditional updates, or state-store scripts. With multiple buckets, ensure all buckets reserve consistently or compensate if one succeeds and another fails.

### Atomic Counter Example with Redis Lua

Illustrative script for a fixed-window counter:

```lua
local current = redis.call('GET', KEYS[1])
local used = tonumber(current or '0')
local cost = tonumber(ARGV[1])
local limit = tonumber(ARGV[2])
local ttl = tonumber(ARGV[3])

if used + cost > limit then
  return {0, used, limit - used}
end

local updated = redis.call('INCRBY', KEYS[1], cost)
if updated == cost then
  redis.call('EXPIRE', KEYS[1], ttl)
end

return {1, updated, limit - updated}
```

The script runs atomically on Redis. The application must namespace keys by tenant/client/metric/period, validate that cost is a non-negative integer, set appropriate TTLs, and handle Redis errors. Under Redis Cluster, keys must reside in the same hash slot if a script operates on multiple keys. This is a basic fixed-window example; billing systems requiring reconciliation need an additional ledger and reconciliation workflow.

Never share a single counter key across all tenants. Partition by subject, metric, and period so one customer cannot consume another's quota.

## 12. Multiple Quota Buckets in a Single Request

An export request might need to check:

1. Does the plan include the `report.export` entitlement?
2. Does the tenant have export quota remaining in the billing cycle?
3. Is the API key within its own rate limit?
4. Does the user have personal quota if business rules require it?
5. Does the endpoint have an available concurrency slot?
6. Is the queried data within tenant and object scope?

Define evaluation ordering to minimize cost: verify identity and entitlements first, then check scope/object, payload/page limits, rate limits, quotas, and concurrency before creating side effects. Certain checks must occur inside a transaction or reservation step to prevent state changes between check and consume.

If one bucket is deducted and another rejects, roll back or release the reserved amount. Do not charge clients quota for rejected requests unless policy explicitly charges for failed requests or consumed resources.

## 13. Plan Upgrades, Downgrades, and Contract Changes

Subscriptions can change mid-cycle. Clearly specify how entitlements update:

- **Immediate upgrade:** raise limits or enable features upon effective time; define whether already-used quota carries over or recalculates per contract.
- **End-of-period downgrade:** retain current plan until cycle end; new plan takes effect when the next cycle starts.
- **Immediate downgrade:** if current usage exceeds the new limit, block new requests, allow reading existing data, or switch to read-only mode per policy.
- **Expired subscription or payment issues:** define grace periods, disabled features, and API behavior.
- **Custom contracts:** record approver, modifier, effective date, and override expiration.

Do not cache plans so long that a downgraded client retains old permissions indefinitely. Caches require TTLs and invalidation on subscription changes. For sensitive or expensive operations, fetch fresh entitlements or use policy versions to detect stale caches.

If current usage exceeds the quota after a downgrade, do not delete historical usage. Enforce clear rules: block new operations, allow reserved jobs to finish, or require upgrading. Every exception must be audited and time-bound.

## 14. Quota Exceptions and Controlled Overrides

Customers may need temporary limit increases during campaigns or data migrations. Never manually edit counters directly or hardcode `if (clientId == ...)` in controllers.

A quota override should include:

- Target subject and metric.
- Additive delta or replacement limit.
- Reason and referenced ticket/contract.
- Requester and approver.
- Start time, expiration time, and timezone.
- Endpoint, tenant, and environment scope.
- Audit events upon creation, modification, usage, or revocation.

Overrides must expire; never leave permanent exceptions simply because support once raised a customer's quota. Specify whether the override adds onto the plan, replaces the plan, or applies to a single endpoint. Combination rules must be clear so entitlements are never inadvertently exceeded beyond contract.

## 15. API Responses When Quota or Rate Limit Is Exhausted

When exceeding rate limits or quotas, APIs typically return `429 Too Many Requests`. Responses should help clients understand the limit and when to retry without exposing internal details.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 3600
RateLimit-Limit: 1000000
RateLimit-Remaining: 0
RateLimit-Reset: 3600

{
  "type": "https://api.example.com/problems/quota-exceeded",
  "title": "Quota exceeded",
  "status": 429,
  "code": "MONTHLY_EXPORT_QUOTA_EXCEEDED",
  "detail": "The export quota for the current billing period has been reached.",
  "resetAt": "2026-11-19T00:00:00Z"
}
```

Header names and formats in examples should match the standard/API contract chosen by the system; `RateLimit-*` are standard RateLimit fields defined for HTTP. In this example, `RateLimit-Reset` expresses remaining seconds until reset; `resetAt` in the body expresses the absolute UTC timestamp. `Retry-After` may be seconds or an HTTP date. For cyclical quotas, both wait duration and reset time must accurately reflect the actual exhausted bucket.

Distinguishing errors:

| Situation | Typical Response |
|---|---|
| Missing or invalid key/token | `401 Unauthorized` |
| Client lacks entitlement or scope | `403 Forbidden` |
| Rate limit or usage quota exceeded | `429 Too Many Requests` |
| Payload exceeds maximum size | `413 Content Too Large` |
| Subscription status disallows operation | `403` or contract-defined business error code |
| Quota system temporarily unavailable | `503 Service Unavailable` if unsafe to evaluate |

Do not return `429` for authorization errors because clients will retry improperly. Nor return `403` for exhausted quota if the contract expects clients to wait for reset or upgrade plans. Error codes should be stable so SDKs can handle them programmatically.

## 16. Retries, Idempotency, and Quota Accounting

Clients can retry upon timeouts or transient errors. If every retry is billed as a new operation, quota can be deducted multiple times even though the server created only one job. For endpoints with side effects or expensive tasks, pair with idempotency keys.

Rules must clarify:

- Whether an identical idempotency key and request fingerprint return the cached response.
- Whether requests rejected before task creation consume quota.
- Whether accepted requests whose workers fail refund quota.
- Whether a retry of an already-created job creates a new reservation.
- Which client/tenant scope stores the key and for how long.
- Same key with a different payload must be rejected.

Idempotency keys do not replace quotas. A client can generate many distinct keys to bypass limits. Quotas must be accounted against business identity and usage ledgers, while idempotency prevents duplicate processing of the same operation.

## 17. Fail-Open or Fail-Closed When the Quota Service Fails?

If the quota store or policy service becomes unavailable, the system must choose behavior aligned with risk. No single choice suits every endpoint.

| Operation Type | Typical Appropriate Behavior | Reason |
|---|---|---|
| Low-cost public reads | Can fail-open with local cap | Prioritizes availability; low cost risk |
| Large exports, expensive compute | Fail-closed or reject new jobs | Unchecked quotas can exhaust resources |
| Payments, money transfers | Fail-closed with mandatory quota/risk policies | Avoids exceeding business or financial limits |
| Health checks | Typically bypass customer quotas | Supports operational probes; needs separate abuse protection |

When using local fallbacks, enforce hard caps, short validity, and telemetry. Never let each instance grant the entire quota independently during a Redis outage; total overage can multiply with instance count. For billable quotas, durably log usage events and run post-incident reconciliation.

## 18. Preventing Quota Bypass and Multi-Identity Abuse

Attackers may deliberately split traffic or alter identifiers:

- Creating multiple API keys for the same tenant.
- Using multiple user accounts within the same project.
- Rotating IPs, proxies, or network addresses.
- Calling endpoint aliases or older API versions to dodge counters.
- Splitting one large task into many small requests.
- Sending parallel requests right before reset boundaries.
- Creating many jobs then canceling them after resources were consumed.

Countermeasures:

- Enforce aggregate buckets at the tenant/account level alongside per-key/user buckets.
- Account quotas by business action or resource cost, not solely route URLs.
- Normalize endpoint aliases onto the same metric/policy.
- Bound batch size, page size, job count, and concurrency.
- Use risk signals like usage velocity, new key creation spikes, query patterns, and anomalous errors.
- Enforce system-wide global quotas and circuit breakers to protect infrastructure.
- Do not rely solely on IP; IPs can be shared or legitimately change.

For monetary operations, enforce cumulative value caps over a time window as well as related transactions. For example, a 100 million VND/day limit must not be bypassable by sending 100 one-million transactions if the policy intends to cap total value.

## 19. Example Policy and Service Design in Spring Boot

Controllers should identify the action while policy/quota services calculate limits and record usage. Illustrative example:

```java
@PostMapping("/api/v1/reports/exports")
public ExportJobResponse createExport(
        @Valid @RequestBody ExportRequest request,
        @AuthenticationPrincipal Jwt jwt,
        @RequestHeader("Idempotency-Key") String idempotencyKey) {

    UUID tenantId = tenantResolver.requireTenant(jwt);
    UUID userId = UUID.fromString(jwt.getSubject());

    return exportService.create(
        tenantId, userId, request, idempotencyKey);
}
```

Service checks entitlements, scope/object, and reserves quota:

```java
@Transactional
public ExportJobResponse create(
        UUID tenantId,
        UUID userId,
        ExportRequest request,
        String idempotencyKey) {

    var existing = idempotencyStore.find(tenantId, idempotencyKey);
    if (existing.isPresent()) {
        existing.get().requireSameFingerprint(request);
        return existing.get().response();
    }

    PlanEntitlement plan = entitlementService.requireFeature(
        tenantId, "report.export");

    reportPolicy.requireReadableScope(tenantId, userId, request);
    int rowsToReserve = reportPolicy.maxRowsAllowed(plan, request);

    QuotaReservation reservation = quotaService.reserve(
        tenantId, "report.export.rows", rowsToReserve);

    ExportJob job = exportJobRepository.save(
        ExportJob.create(tenantId, userId, request, reservation.id()));

    idempotencyStore.save(tenantId, idempotencyKey, request, job);
    return ExportJobResponse.from(job);
}
```

This is skeleton code illustrating the flow, not a complete directly compilable implementation. Ensure idempotency records, reservations, and jobs are created atomically or via outbox/compensation. `maxRowsAllowed` must not rely on client-declared row counts; the service must cap queries and measure actual usage. `quotaService.reserve` must update buckets atomically in shared state rather than checking and incrementing in two steps.

Worker completes the job and settles quota:

```java
public void completeExport(UUID jobId, long actualRows) {
    ExportJob job = exportJobRepository.claimForCompletion(jobId);

    quotaService.settle(
        job.quotaReservationId(),
        actualRows,
        "report.export.rows");

    exportJobRepository.markCompleted(jobId, actualRows);
}
```

In practice, updating job state and settling reservations must be idempotent, using transactions/outbox or atomic state transitions. If a worker retries, never settle twice. If a worker dies, reservations need TTLs and a reconciliation job must clean up orphaned reservations.

## 20. Testing Quotas by Plan and Business Rules

Testing must verify not only counters but also entitlements, subjects, cycles, and side effects:

| Test Group | Scenario |
|---|---|
| Plan entitlement | Plan lacking feature attempts endpoint; valid plan uses allowed features |
| Identity | Tenant creates multiple keys; total quota is not multiplied; Tenant A cannot affect Tenant B |
| Boundary | Last request hits quota; next is rejected; accurate reset timing verified |
| Window | Fixed-window boundary bursts; rolling window vs. billing cycle behavior |
| Cost | Small requests vs. large exports billed accurately by cost/rows per policy |
| Concurrency | Concurrent requests consuming final unit; no overage from race conditions |
| Multi-bucket | One bucket exhausted; other buckets roll back/release properly |
| Reservation | Job completes, fails, times out, worker crashes, and reservation TTL expires |
| Retry | Same idempotency key is not deducted twice; same key with different payload is rejected |
| Upgrade/downgrade | Mid-cycle plan change; stale cache; usage already exceeding new quota |
| Override | Exception matches scope and expiry; original policy resumes upon expiration |
| Failure mode | Redis/policy service unavailable; fallback does not scale quota with instance count |
| Response | `429`, `Retry-After`, reset time, and error codes are accurate |
| Bypass | Multiple keys, endpoint aliases, split batches, rotated IPs or users |

Distributed tests should run across multiple application instances with concurrent requests. Single-threaded tests in a single JVM cannot uncover local-counter bugs or cross-instance race conditions.

## 21. Usage Monitoring and Reconciliation

Metrics and audits should show which client uses which quota, at what rate, and why requests are rejected. Fields to capture:

- Non-secret identifiers for tenant/client/project ID and key ID.
- Plan ID, policy version, and applied entitlement.
- Metric, cost unit, period key, and before/after usage.
- Reservation ID, job ID, idempotency key fingerprint, and settlement status.
- Route template, method, status code, request ID, and processing duration.
- Rejection reason: feature disabled, quota exhausted, rate limit, concurrency, or payload limit.

Never write raw API keys, access tokens, secrets, or sensitive payloads into logs. Use protected identifiers or fingerprints to correlate events.

Maintain dashboards for usage by plan, tenant, endpoint, and cycle; alert on usage spikes, clients nearing exhaustion, hanging reservations, counters drifting from usage ledgers, or expiring overrides. For billable quotas, reconcile usage ledgers, operational counters, and billing records; Redis counters handle enforcement but need not be the sole source of truth for invoicing.

## 22. Quota Design Checklist

- [ ] Quota subject derives from server-side identity/subscription, not client-supplied plan or tenant.
- [ ] Plan, entitlement, quota, rate limit, concurrency, and resource limits are clearly separated.
- [ ] Consumption units reflect actual cost or business impact rather than raw request counts where costs vary.
- [ ] Appropriate buckets exist by key, user, tenant/project, endpoint, and system-wide.
- [ ] Cycles, timezones, resets, rollovers, and billing cycles are explicitly defined.
- [ ] Concurrent requests perform atomic check-and-consume or reservation.
- [ ] Long-running tasks implement reservation, commit/settle, release, and TTL/reconciliation.
- [ ] Retries and idempotency neither double-charge quota nor create duplicate jobs.
- [ ] Plan upgrades/downgrades, expired subscriptions, and grace periods have explicit rules.
- [ ] Overrides require approvers, scopes, reasons, expiration, and audits.
- [ ] Fail-open/fail-closed behavior is selected by risk and enforces hard caps during fallback.
- [ ] Quota exhaustion responses include clear status/error codes and reset/retry timing.
- [ ] Tests cover boundaries, concurrency, multi-instance, bypasses, failures, and side effects.
- [ ] Usage is monitored and reconciled; logs exclude credentials or sensitive data.

## Conclusion

Plan-based quotas define the entitlements a customer purchases or is granted; business rules define limits on real-world actions and resources. A secure design must accurately determine the metered subject, consumption unit, cycle, simultaneously applied buckets, and handling of concurrent requests, retries, plan changes, and exceptions. Rate limits protect throughput, quotas cap total period usage, and concurrency/resource limits protect per-operation capacity. When enforcement is atomic, responses are transparent, usage is monitored, and authorization remains independently verified, the system protects infrastructure while accurately enforcing each customer's rights and limits.
