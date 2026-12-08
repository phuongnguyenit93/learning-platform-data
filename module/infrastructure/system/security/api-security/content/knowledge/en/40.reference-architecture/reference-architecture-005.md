# Rate limiting, quotas, auditing, and monitoring

An API can be well protected in terms of authentication and authorization and still suffer from resource abuse. A legitimate caller can send thousands of requests, request massive page sizes, generate many reports concurrently, upload files continuously, or invoke an expensive operation. If the system limits only total request count or relies solely on IP, one tenant can consume all capacity belonging to other tenants and cause a service disruption.

Rate limiting, quotas, auditing, and monitoring solve different parts of the problem. **Rate limits** bound request rate within a time window; **quotas** bound total usage within a cycle or budget; **concurrency limits** bound the number of simultaneously running operations; **auditing** records security- or business-significant actions and decisions; **monitoring** detects trends, anomalies, and service degradation. They must work together with authentication, authorization, tenant isolation, and per-endpoint resource limits.

In a secure API architecture, the gateway protects traffic at the edge, services enforce limits by verified identity and business cost, a quota ledger records reconcilable usage, and auditing/telemetry provide evidence and operational signals. No single mechanism alone is sufficient against all forms of abuse or DoS.

## 1. Distinguishing rate limits, quotas, concurrency, and budgets

These terms are often used interchangeably, but they control distinct aspects:

| Mechanism | What does it limit? | Example |
|---|---|---|
| Rate limit | Number of requests or cost units within a time window | Maximum 100 requests/minute per API client |
| Quota | Total usage over a longer cycle | Maximum 50,000 report units/month per tenant |
| Concurrency limit | Number of operations running simultaneously | Maximum 5 concurrent report generation jobs per tenant |
| Payload/resource limit | Size or complexity of a single request | Maximum 20 MB upload, maximum page size 100 |
| Budget/cost limit | Normalized cost of an operation | Exporting 1,000 records consumes 10 units; exporting 100,000 records is rejected |
| Circuit breaker | Calls to a degrading dependency | Temporarily halt provider calls when timeouts/errors cross a threshold |

Rate limits protect request velocity; quotas protect total budget; concurrency limits protect workers/threads/connections; payload limits bound the cost of a single request. A PDF generation endpoint may receive a single request yet consume more CPU and memory than hundreds of metadata read requests. Therefore, never apply a single requests-per-minute figure across every endpoint.

## 2. Reference architecture model

A system can divide responsibilities as follows:

```mermaid
flowchart LR
    C[Client / Partner / Service] --> EDGE[Gateway / WAF\nPre-auth limits]
    EDGE --> AUTH[Authentication]
    AUTH --> RL[Authenticated rate limit]
    RL --> PEP[Service PEP\nAuthorization]
    PEP --> API[Domain API]
    API --> CONC[Cost / concurrency / quota]
    CONC --> Q[Quota / usage metering]
    API --> DB[(Domain database)]
    API --> OUT[Outbox / audit event]
    OUT --> AUD[(Durable audit store)]
    OUT --> BUS[Event / telemetry pipeline]
    BUS --> MON[Metrics, traces, alerts]
    RL --> STORE[(Distributed limiter state)]
    Q --> LEDGER[(Quota ledger)]
```

This is a logical responsibility diagram. The rate limiter may reside in the gateway, the service, or both; the quota ledger may be a database, a usage service, or a billing platform. What matters is that each layer has clear keys, semantics, data sources, and failure behavior.

| Component | Primary responsibility |
|---|---|
| Gateway/WAF | Limit pre-auth traffic, protect listeners, and block common bursts/DDoS |
| Authentication | Establish verified principal/client/workload identity |
| Authorization PEP | Block unauthorized actions before consuming business resources |
| Rate limiter | Evaluate velocity by identity, tenant, route, and cost |
| Concurrency controller | Bound running expensive operations and queue capacity |
| Quota/usage service | Track usage by cycle, plan, and tenant budget |
| Audit pipeline | Persist durable, traceable security/business events |
| Monitoring | Aggregate metrics, traces, logs, and anomaly alerts |

## 3. Identifying the threat model and resources to protect

Before selecting an algorithm, identify which endpoints can be abused and which resources can be exhausted:

- CPU: complex searches, regexes, PDF rendering, image processing, cryptographic operations.
- Memory: large bodies, deep JSON nesting, multipart uploads, archive expansion, export buffering.
- Threads/workers: requests waiting on dependencies, long polling, report generation.
- Connections: database pools, HTTP client pools, sockets, and queue consumers.
- Storage: uploads, object versions, logs, audit events, and temporary files.
- Network/egress: webhooks, external APIs, file downloads, and large responses.
- Third-party costs: SMS, email, payments, geocoding, AI inference, or document conversion.
- Business capacity: order volume, refund attempts, exports, or integration events.

Classify endpoints by cost and impact. For example, `GET /profile` has low cost; `POST /reports/export` has high cost; `POST /payments/{id}/refund` carries financial impact and requires idempotency/approvals beyond rate limiting.

A request can be syntactically valid and authenticated yet still constitute abuse. Rate limiting is a resource-abuse control; it does not replace validation or authorization.

## 4. Choosing a rate-limiting algorithm

No single algorithm is best for every workload. Choose based on burst requirements, accuracy, state storage cost, and distribution capability.

### Fixed window counter

Divides time into fixed windows, such as each minute. A counter increments per request; once the limit is exceeded, requests are rejected until the next window.

Advantages:

- Easy to understand and implement.
- Minimal state, suitable for simple limits.

Drawbacks: callers can send bursts at the end of one window and the start of the next. For example, 100 requests at 12:00:59 and 100 requests at 12:01:00 can produce nearly 200 requests in one second despite a 100/minute limit.

### Sliding log

Stores timestamps of each request within a sliding window and counts active requests.

Advantages: accurate over real rolling intervals.

Drawbacks: requires storing many timestamps, increasing memory/I/O and cleanup overhead; unsuitable for very high traffic without tight bounds.

### Sliding window counter

Combines the current window counter and the previous window counter to estimate requests within the rolling interval. It reduces boundary bursts compared to fixed windows and is lighter than a sliding log, though it is an approximation.

### Token bucket

A bucket has a maximum capacity of `B` tokens. Tokens replenish at rate `r` tokens/second. Each request consumes one or more tokens according to its cost; if insufficient tokens remain, the request is rejected or queued.

\[
\text{tokens}_{new}=\min(B,\text{tokens}_{old}+r\cdot\Delta t)
\]

For example, a bucket capacity of 20 with a refill rate of 2 tokens/second allows bursts up to 20 requests while sustaining an average of about 2 requests/second. Token bucket is well suited for APIs that allow short bursts while capping average throughput.

### Leaky bucket / paced queue

Requests enter a queue and are processed at a steady rate. This smooths bursts, but requires bounded queue depth and wait timeouts. An unbounded queue merely converts rate exhaustion into memory/latency exhaustion.

### Concurrency limiter

Limits the number of actively executing operations, such as at most 10 concurrent report jobs. When slots are exhausted, the system rejects requests or enqueues them within bounded queues. This is a complementary control, especially critical for long-running operations.

| Algorithm | Controls well | Cost / limitations |
|---|---|---|
| Fixed window | Simple request count per interval | Bursts at window boundaries |
| Sliding log | Exact within sliding window | Stores many timestamps |
| Sliding counter | Balance of accuracy and cost | Approximate result |
| Token bucket | Bounded bursts and average rate | Requires atomic token updates |
| Leaky bucket/queue | Smooths processing rate | Requires queue bounds and backpressure |
| Concurrency limiter | In-flight operations | Does not replace request rate limits or long-term quotas |

## 5. Choosing the right rate-limit keys

Limiting by IP is a useful pre-authentication layer, but it is insufficient for authenticated APIs. Multiple users can share NAT/proxies; attackers can distribute requests across many IPs; clients can spoof forwarding headers if proxy trust is misconfigured.

Dimensions that can be used:

| Dimension | When to use? | Notes |
|---|---|---|
| Source IP | Pre-auth abuse and anonymous endpoints | Take IP only from trusted proxy hops; never trust client-sent `X-Forwarded-For` |
| Client/API key ID | Quotas for partners or machine clients | Key ID must be authenticated and have lifecycle/revocation |
| User subject | Fairness among authenticated users | Avoid using username/email as public keys when stable IDs exist |
| Tenant ID | Isolating usage between customers | Tenant must come from verified membership/context |
| Workload identity | Service-to-service traffic | Limit by service and operation |
| Route/operation | Endpoints with differing costs | Use route templates, not raw URLs containing IDs |
| Resource/cost class | Heavy exports, reports, uploads, searches | Compute cost from validated size/complexity |

A single request may be subject to multiple limits simultaneously: pre-auth IP, client, tenant, user, route, and global capacity. Do not rely on a single key, as attackers can bypass limits along another dimension.

Rate-limit keys must be constructed from server-verified data. Never take `tenantId`, `userId`, `plan`, or `isPremium` from body/query parameters to determine limits. To avoid storing raw identities in limiter keys, use a server-managed stable keyed hash/HMAC.

## 6. Multi-layered rate limiting

A layered policy may include:

1. **Global limit:** protects total service or provider capacity.
2. **Pre-auth IP/network limit:** bounds unauthenticated traffic at the edge.
3. **Client limit:** limits an API client or partner integration.
4. **Tenant quota/rate:** ensures fairness across tenants.
5. **User limit:** prevents one user inside a tenant from consuming the entire quota.
6. **Route/action limit:** specifically limits expensive or sensitive operations.
7. **Concurrency limit:** bounds running work and queues.

A request proceeds only when all mandatory policies allow it. If an earlier layer rejects the request, do not consume quota at subsequent layers unless the contract explicitly specifies tracking attempts. For example, a request rejected by authentication should not consume an unverified tenant's business quota.

However, the pre-auth limiter must still count invalid traffic to protect the gateway. Separate edge abuse counters from business quotas to avoid conflating abuse traffic with billable usage.

## 7. Calculating cost instead of just counting requests

Counting every request as one equal unit poorly protects endpoints with vastly different costs. A search query returning 10 records and an export of 100,000 records do not share the same cost.

Cost units can be assigned per operation:

| Operation | Illustrative cost |
|---|---:|
| Small metadata read | 1 |
| Search page up to 50 records | 2 |
| File upload up to 10 MB | 5 |
| Export 1,000 records | 10 |
| Complex report generation | 20 |

These figures are illustrative; measure CPU, memory, DB time, egress, and provider costs to calibrate. Cost must be computed from validated parameters; never let clients send `cost=1` to lower their own consumption.

For GraphQL, compute query complexity/depth against the schema; for bulk APIs, compute cost by object count; for reports, compute by record count, aggregation type, and time range. Set a max cost per request to prevent a single request from consuming excessive resources.

## 8. Quotas are cycle-based budgets

Quotas cap total usage over a period such as an hour, day, month, or billing period. Quotas can apply to:

- Total requests or cost units.
- Stored record count.
- Upload/egress volume.
- Webhook deliveries.
- SMS/email or external API calls.
- Generated reports/exports/jobs.
- Registered users, API keys, or integrations.

Quotas must clearly define:

- Reset cycle and timezone.
- Whether usage is metered when the request is accepted, when the job finishes, or when the provider confirms.
- Whether failed requests consume quota.
- Whether retries count as new usage.
- Whether temporary overage is allowed.
- Whether tenants can purchase extra quota or receive admin exceptions.
- How usage is adjusted/refunded when jobs are canceled.

Do not use a rate limiter as the quota ledger when billing reconciliation is required. Rate limiters usually maintain short-lived, potentially approximate state; billable quotas require durable, idempotent, reconcilable records.

## 9. Usage metering and idempotency

When a request creates a job or invokes a provider, usage events may be emitted multiple times due to retries. Use an event ID/idempotency key to prevent double-counting quota.

Illustrative schema:

```sql
CREATE TABLE usage_ledger (
    tenant_id UUID NOT NULL,
    usage_event_id VARCHAR(200) NOT NULL,
    operation VARCHAR(100) NOT NULL,
    quantity BIGINT NOT NULL,
    cost_units BIGINT NOT NULL,
    occurred_at TIMESTAMP NOT NULL,
    billing_period VARCHAR(20) NOT NULL,
    source_reference VARCHAR(200),
    PRIMARY KEY (tenant_id, usage_event_id)
);
```

A composite unique key on tenant and usage event prevents duplicate recording. Updating billing-period aggregates requires transactions or replayable/reconcilable pipelines. Never merely increment an in-memory instance counter, as restarts or scale-out events will corrupt usage totals.

For asynchronous operations, reserve quota before enqueuing and settle against actual usage upon job completion. Define how reservations are released when jobs fail or are canceled and how worker retries are handled. Never allow reservations to hang indefinitely.

## 10. Concurrency limits and queue bounds

Rate limits do not prevent a burst of long-running concurrent requests. For example, 5 requests/second where each holds a connection for 60 seconds can create hundreds of pending operations.

Apply:

- Semaphores or bulkheads per dependency/operation.
- Limits on running report/export jobs per tenant and globally.
- Bounds on queue depth, queue age, and wait time.
- Backpressure or returning `429`/`503` when capacity is exhausted.
- Timeouts and cancellation for safely interruptible operations.
- Releasing permits along every success/error/cancel path.
- Avoiding holding concurrency permits across retry backoff periods unless intentional.

For asynchronous queues, `202 Accepted` should be returned only after the job is durably persisted and quota/capacity is reserved per contract. Responses should include a job ID and status lookup endpoint; the status endpoint must also enforce owner/tenant authorization.

## 11. Distributed rate limiting across multiple instances

An in-memory limiter inside each instance does not enforce a system-wide limit. With 5 replicas each allowing 100 requests/minute, distributed traffic can reach nearly 500 requests/minute.

Options:

| Model | Advantages | Limitations |
|---|---|---|
| Local in-memory | Very fast, no network dependency | Limit multiplies by replica count; state lost on restart |
| Gateway shared state | Blocks early and shared across edge traffic | May lack domain cost/tenant/object context |
| Redis/distributed cache atomic operations | Shares counters/buckets across replicas | Requires atomic updates, HA, key expiry, and network failure handling |
| Database transactions | Suitable for durable quotas/usage | Unsuitable as a hot counter for every request under high load |
| Dedicated rate-limit service | Centralized policies and observability | Adds dependency, latency, and failure modes |

With Redis, reading tokens, computing refills, deciding allowance, and writing state must execute atomically (e.g., via Lua scripts or appropriate transaction primitives). Separate GET then SET calls allow multiple replicas to read remaining tokens simultaneously and exceed the limit.

Use server-side time or a consistent clock strategy; prevent clock skew across replicas from distorting refills. Set TTLs on limiter state so stale keys expire, while keeping TTLs long enough not to reset buckets prematurely.

## 12. Choosing fail-open vs. fail-closed when the limiter fails

If Redis or the rate-limit service becomes unavailable, the system must have an explicit policy:

- For public/low-risk endpoints, a bounded local emergency limit can preserve short-term availability.
- For high-cost or financially impactful operations, temporarily reject (`503`) if quota/capacity cannot be verified.
- For pre-auth edge protection, keep WAF/network-level limits independent of the distributed limiter.
- Never fall back to unlimited traffic when the limiter fails.
- Emit dedicated metrics for limiter unavailability and emergency mode.
- Reconcile potentially lost state/usage upon recovery.

Fail-closed does not mean returning `429` for every dependency error. `429` signals the caller exceeded their limit; if the system cannot verify the limiter, `503 Service Unavailable` is usually more accurate. Status codes and retry guidance must match the API contract.

## 13. HTTP responses when rate limits or quotas are exceeded

When a rate limit is exceeded, return `429 Too Many Requests`. Responses may include:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 30
```

`RateLimit-*` headers illustrate examples aligned with RateLimit Fields for HTTP (RFC 9333); verify gateway/framework support and align with published policy. `Retry-After` can be expressed in seconds or as an HTTP date. Never return fabricated reset timestamps if the limiter lacks exact knowledge.

The body can use Problem Details:

```json
{
  "type": "https://api.example.test/problems/rate-limit-exceeded",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "requestId": "req-8f31"
}
```

For exhausted quotas, the API may return `429` if the contract treats it as a usage limit, or a business error response with a stable code. Distinguish `RATE_LIMIT_EXCEEDED`, `QUOTA_EXCEEDED`, `CONCURRENCY_LIMIT_EXCEEDED`, and `LIMITER_UNAVAILABLE` so clients know how to react.

Never disclose details about other tenants or limiter internals. Do not instruct clients to retry immediately while `Retry-After` is active.

## 14. Authentication and authorization must precede business usage

Common execution order:

1. Edge pre-auth limits by IP/network plus TLS/connection protection.
2. Verify credentials and construct a trusted principal/tenant context.
3. Apply authenticated request-rate limits early, before expensive PDP/PIP calls or heavy queries.
4. Validate inputs and check required function permissions and object/tenant scope.
5. Compute cost from validated data; reserve concurrency/quota before expensive operations.
6. Execute the operation and record usage/audits per semantics.

Order may vary on endpoints that must bound body size before authentication or rate-limit before reading payloads. Apply body-size/connection limits early at the edge, then enforce business quotas by verified identity.

Never charge quota to a tenant using a client-sent `tenantId`. Do not allow callers lacking permission to invoke expensive operations merely to burn quota or probe data. Also rate-limit failed authentication attempts at the edge to counter credential stuffing and brute force.

## 15. Rate limiting does not replace idempotency and business rules

Rate limiting only bounds frequency. It does not guarantee an operation happens only once. For example, a client sends `POST /payments/{id}/refund`, times out, and retries; both requests may stay under the rate limit yet produce duplicate side effects.

For write or costly operations:

- Use stable idempotency keys scoped by actor/tenant/operation.
- Persist idempotency results durably and handle concurrent duplicates atomically.
- Verify business state and approvals before side effects.
- Record usage events with unique IDs so retries do not double-count.
- Rate-limit retries separately if needed, without using rate limits in place of idempotency.

Rate limiting also does not replace authorization. A user can send slow requests well within quota yet still lack permission on the target object. Services must enforce authorization before processing.

## 16. Spring example: placing rate limits after authentication

One approach is applying a limiter in a filter/interceptor running after Spring Security establishes the principal, or inside the application service for operations with business cost. The example below shows the contract; the `RateLimitService` implementation must use shared atomic state if cluster-wide limiting is needed.

```java
public interface RateLimitService {
    LimitResult tryConsume(
            String key,
            int cost,
            LimitPolicy policy);
}

public record LimitResult(
        boolean allowed,
        long remaining,
        Duration retryAfter) {
}
```

A simple interceptor:

```java
@Component
@RequiredArgsConstructor
class ApiRateLimitInterceptor implements HandlerInterceptor {
    private final RateLimitService rateLimitService;
    private final RouteCostPolicy routeCostPolicy;

    @Override
    public boolean preHandle(
            HttpServletRequest request,
            HttpServletResponse response,
            Object handler) throws IOException {

        Authentication authentication =
                SecurityContextHolder.getContext().getAuthentication();
        if (authentication == null
                || authentication instanceof AnonymousAuthenticationToken
                || !authentication.isAuthenticated()) {
            // Anonymous traffic is limited at the edge. Authentication and
            // route access decisions belong to Spring Security's filter chain.
            return true;
        }

        String subject = authentication.getName();
        String route = routeCostPolicy.routeTemplate(handler);
        LimitPolicy policy = routeCostPolicy.policyFor(handler);
        int cost = routeCostPolicy.baseCostFor(handler);
        String key = "subject:" + subject + ":route:" + route;

        LimitResult result = rateLimitService.tryConsume(key, cost, policy);
        if (!result.allowed()) {
            response.setStatus(429);
            response.setHeader("Retry-After",
                    Long.toString(Math.max(1, result.retryAfter().toSeconds())));
            response.setContentType("application/problem+json");
            response.getWriter().write(
                    "{\"status\":429,\"code\":\"RATE_LIMIT_EXCEEDED\"}");
            return false;
        }

        response.setHeader("RateLimit-Remaining",
                Long.toString(result.remaining()));
        return true;
    }
}
```

This is a skeleton illustrating the integration point, not a complete limiter. You must additionally:

- Register the interceptor after the Spring Security filter chain; verify actual ordering in your application.
- Use a stable verified principal type/subject, never raw `getRemoteAddr()` as user identity.
- When limiting by tenant, obtain the tenant from verified context/membership.
- `routeTemplate` must be a template like `/orders/{orderId}`, never a raw URI containing IDs.
- `baseCostFor` handles only fixed route costs. Dynamic costs based on record count, size, or complexity must be computed inside the application service after input validation, then reserved against quota/concurrency before executing expensive work.
- `retryAfter` must be calculated and bounded reasonably; handle null/negative durations.
- Exceptions/responses should flow through the application's standard error handler instead of writing raw JSON in multiple places.
- With multiple replicas, `RateLimitService` must execute atomic operations against a distributed store.
- Anonymous/pre-auth endpoints need separate limiters at the gateway or a pre-authentication filter.

Never rely on `authentication.isAuthenticated()` alone to grant permissions. The authorization PEP must still run per policy; this interceptor only illustrates identity-based rate limiting.

## 17. Redis token bucket example: atomicity requirements

A distributed token bucket must store at least:

```text
key -> {tokens, last_refill_time}
```

Each consumption must execute as a single atomic operation:

1. Obtain the server timestamp used for the bucket.
2. Read the current token count and previous refill timestamp.
3. Compute replenished tokens based on elapsed time.
4. Cap at bucket capacity.
5. If tokens cover the cost, subtract cost and allow; otherwise keep tokens unchanged and compute wait duration.
6. Write new state along with TTL.

Use a Redis Lua script or a rate-limiter library supporting distributed backends. Never write separate GET/compute/SET steps, as instances will race. Also verify failover/replication semantics: if acknowledged writes are lost during failover, the limiter may briefly allow excess traffic. For abuse protection, minor drift may be tolerable; for billable quotas, use a separate durable ledger.

Avoid placing raw tenant IDs or user IDs into keys if keys could be exposed via Redis monitoring or exports. An HMAC of the identity reference creates non-reversible keys, though the HMAC secret must be managed stably so rotating it does not unexpectedly reset all active buckets.

## 18. Auditing differs from access logs and metrics

Three telemetry types serve distinct purposes:

| Type | Goal | Example |
|---|---|---|
| Access/application logs | Diagnose requests and errors | Method, route template, status, latency, request ID |
| Security/business audit | Evidence of who did what, on which object, and with what outcome | User exported report, admin changed permissions, key revoked |
| Metrics/traces | Measure trends, performance, and cross-service relationships | 429 rate, quota usage, PDP latency, trace spans |

Do not treat debug logs as an audit trail. Audits require a stable schema, timestamp, actor, action, target, outcome, and provenance. For sensitive actions, record both the decision and the side-effect outcome.

### Sample audit event

```json
{
  "eventId": "aud-7f91",
  "occurredAt": "2026-11-18T14:00:00Z",
  "actor": {"type": "user", "idRef": "usr-hash-123"},
  "tenantRef": "tenant-ref-A",
  "action": "reports.export",
  "target": {"type": "report", "idRef": "rpt-ref-91"},
  "decision": "PERMIT",
  "outcome": "ACCEPTED",
  "policyVersion": "authz-v3",
  "requestId": "req-8f31"
}
```

This is an illustrative structure. Use appropriate IDs/references, avoiding tokens, cookies, secrets, raw payloads, or unnecessary personal data. Audit records should carry unique event IDs and provenance to prevent duplicates and enable reconciliation.

## 19. Persisting audits durably with the outbox pattern

If an API updates the database and then publishes an audit event to a message broker, the following can happen:

- Database commit succeeds, but publishing the event fails.
- Event publish succeeds, but the database transaction rolls back.
- Publish retries generate duplicate events.

The outbox pattern records domain changes and audit/outbox events in the same database transaction:

```text
BEGIN
  update order/payment/permission
  insert audit_outbox(event_id, event_type, payload_ref, created_at)
COMMIT

Dispatcher:
  read unpublished outbox rows
  publish event with stable event_id
  mark published
```

The dispatcher may publish duplicates if it crashes after publishing but before marking published. Consumers must enforce idempotency by event ID. If auditing is mandatory prior to executing side effects, define the transaction boundary and behavior when the audit store is unavailable; never silently drop audits and proceed with sensitive operations.

## 20. Which actions should be audited?

Not every health check needs to be audited as a security event. Focus on events significant to identity, permissions, data, and configuration:

- Logins, token issuance/revocation, and anomalous failed authentications.
- Sensitive authorization DENYs, especially cross-tenant/object access attempts.
- Sensitive data exports/downloads and bulk operations.
- Create/update/delete operations on critical objects.
- Refunds, transfers, payment state changes, and approvals.
- Changes to roles, permissions, memberships, ACLs, and tenant settings.
- Creation, rotation, revocation, and failed uses of API keys/client secrets.
- Webhook registrations, endpoint changes, and significant signature failures.
- Quota overrides, rate-limit exemptions, and administrative actions.
- Policy publish/rollback, gateway route exposure, and security configuration changes.

DENY auditing needs reasonable sampling/aggregation so an attacker cannot flood log storage. However, never discard attack signals entirely; aggregate by source/key/window while retaining detailed events for especially sensitive actions.

## 21. Protecting audit data and log access

Audit trails hold investigative value and are therefore also targets for attackers. You should:

- Write to append-only storage or storage restricting modification/deletion.
- Separate application operational privileges from audit modification/deletion privileges.
- Encrypt in transit and at rest.
- Maintain appropriate retention, legal hold, and purge policies.
- Synchronize clocks and preserve clear timestamps/sources.
- Detect gaps, anomalous duplicates, or late-arriving events.
- Use integrity protection/chaining/signing when required by assurance levels.
- Control audit querying and exports; audit viewers also require authorization.

Never log bearer tokens, refresh tokens, passwords, private keys, cookies, or secrets. Mask/redact sensitive payloads and query strings at the gateway, application, APM, and tracing layers. Access to the audit store itself may also require separate auditing.

## 22. Monitoring: metrics, traces, and logs complement each other

API security monitoring should combine:

- **Metrics:** aggregate counts and rates over time, suited for alerting.
- **Traces:** show how a request flows across gateway, services, PDP, and dependencies.
- **Logs:** provide structured event details for investigation.
- **Audits:** preserve business/security evidence with appropriate retention and integrity.

Traces do not replace audits because sampling can drop requests. Metrics do not replace logs because they lack actor/action detail. Access logs do not replace audits because they may omit decisions or side effects.

## 23. Metrics to monitor

| Category | Suggested metrics | Meaning |
|---|---|---|
| Traffic | Request rate by route/status/client class | Detect bursts and anomalous traffic |
| Rate limit | Allowed, rejected, limiter errors, remaining tokens | Verify policies are functioning |
| Quota | Usage, reserved, remaining, overage, resets | Track tenant budgets and billing |
| Concurrency | Active jobs, semaphore saturation, queue depth/age | Detect resource exhaustion |
| Cost | Cost units by operation/tenant tier | Spot expensive endpoints and noisy neighbors |
| Authentication | Success/failure by issuer/client type | Detect credential abuse |
| Authorization | Allow/deny by action/policy version | Detect policy drift and probing |
| Dependency | Timeouts, retries, circuit states, pool saturation | Detect cascading failures |
| Audit | Outbox lag, publish failures, audit gaps | Ensure evidence pipeline health |
| Data protection | Export/download volume, unusual object access | Detect bulk exfiltration |

Never put raw user IDs, object IDs, tokens, emails, or raw URLs into metric labels. High cardinality overloads monitoring backends and risks data leakage. Use route templates, status classes, operations, policy versions, and tenant tiers; use access-controlled audits/logs for detailed analysis.

## 24. Detecting abuse and noisy neighbors

A tenant may stay below global rate limits yet still consume most of the system's capacity. Monitor usage broken down by tenant/tier and compare against baselines.

Indicators:

- Sudden spikes in requests or cost units from one tenant.
- One user requesting many object IDs consecutively or scanning sequential IDs.
- Rising 401/403/404 rates on a sensitive route.
- Unusual increases in export/download volumes.
- One client/API key generating excessive webhook deliveries or retries.
- Many small requests causing total concurrency or queue age to climb.
- Valid requests exhibiting scraping or enumeration patterns.
- Quota overrides or rate-limit exemptions created outside standard process.

Detection should combine thresholds, rolling baselines, and context. Never automatically lock out a tenant solely because a metric spikes briefly; distinguish legitimate campaigns and batch jobs from abuse. For severe signals, throttle rates or pause expensive operations while investigating.

## 25. Alerts and runbooks

Alerts require thresholds, durations, owners, and next actions. Examples:

| Alert | Illustrative condition | First response |
|---|---|---|
| Edge traffic spike | Request rate exceeds baseline and 429/5xx rises | Check source patterns, WAF, and gateway capacity |
| Tenant noisy neighbor | One tenant exceeds target cost share | Inspect jobs/batches; apply tenant cap if needed |
| Limiter unavailable | Distributed limiter errors exceed threshold | Check Redis/network; verify emergency policy is active |
| Quota ledger lag | Usage event/outbox age exceeds SLA | Check dispatcher/consumer and reconcile before billing |
| Queue saturation | Queue depth/oldest age exceeds capacity | Pause intake or lower concurrency |
| Audit delivery gap | Outbox publish failures or lost audit events | Preserve outbox; never drop audits on sensitive operations |
| Unusual export | Anomalous export volume or record counts | Verify actor, permissions, tenant, and approvals |
| Credential abuse | Rising failed auth by client/IP | Rate-limit, revoke credentials if compromise confirmed |

Alerts must not contain tokens, raw payloads, or PII. Runbooks should specify dashboards, log/audit queries, escalation contacts, traffic shedding steps, and how to restore quotas/limiters without corrupting usage totals.

## 26. Response examples and client behavior

Clients should respect `Retry-After` and apply exponential backoff with jitter. Never retry immediately or in synchronized waves upon receiving 429.

Pseudo-flow:

```text
if response.status == 429:
    wait = parse Retry-After
    wait = min(wait, client_max_wait)
    sleep(random(0, wait))
    retry only if operation is safe/idempotent and deadline remains
```

For POST requests creating side effects, require an idempotency key before retrying. If quota is exhausted until the end of the billing period, `Retry-After` may be inappropriate; the API should return an error code and reset information per contract. Never disclose another tenant's reset date or plan.

## 27. Testing rate limits, quotas, auditing, and monitoring

Tests must prove limits work across multiple instances, not only within a single process:

| Scenario | Expected result |
|---|---|
| Request under rate limit | Processed if authz is valid |
| Token bucket exceeded | Rejected with reasonable `Retry-After` |
| Burst at fixed window boundary | Behavior matches chosen and documented algorithm |
| Multiple replicas receiving traffic | Total usage stays within defined tolerance/limit |
| Tenant A traffic spike | Does not starve tenant B beyond policy |
| Client spoofs `X-Forwarded-For` | Does not alter IP identity if header comes from untrusted hop |
| Client sends another tenant ID | Spoofed tenant cannot claim higher quota |
| High-cost request | Deducts cost per server-side calculation |
| Report jobs reach concurrency cap | Request rejected/queued per contract |
| Limiter store unavailable | Emergency behavior matches policy; no unlimited fallback |
| Quota event retried twice | Ledger records once by event ID |
| Job fails after reservation | Reservation released/settled per rules |
| Client retries POST with same idempotency key | No duplicate side effects or duplicate usage |
| Audit outbox publish fails | Event persists durably and retries/reconciles |
| Unauthorized user accesses audit viewer | Denied by authorization |
| Sudden metric traffic spike | Alerts fire without causing cardinality explosion |
| Logs/traces contain tokens or secrets | Redaction tests detect and block release |

Use fake clocks or clock abstractions to test refills/resets without real-time waiting. For distributed limiters, run multi-threaded/multi-process concurrency tests against the shared backend. For quota ledgers, test transaction rollbacks, duplicate events, out-of-order events, and reconciliation. For auditing, test crashes between domain commit and event publish.

## 28. Rolling out policies and changing limits

New rate limits/quotas can block legitimate clients if thresholds are too low or key dimensions change. Roll out in phases:

1. Measure baseline traffic, costs, bursts, and tenant distributions.
2. Run shadow mode to calculate which requests would be limited without rejecting them.
3. Analyze affected tenants/clients and verify plans/contracts.
4. Canary on low-risk tenants or routes.
5. Enable enforcement with thresholds and alerts.
6. Expand once 429s, latency, queues, and support signals stabilize.
7. Maintain rollbacks/config versions and audit every override.

Never allow a rollback to delete the usage ledger or reset consumed quota. Limit configurations can be rolled back; usage events and billing evidence must retain durable semantics. Admin overrides require actor, reason, expiry, and auditing.

## 29. Architecture checklist

- [ ] Distinguish rate limits, quotas, concurrency, payload limits, and cost budgets.
- [ ] Quantify resource/cost profiles for each endpoint and operation.
- [ ] Select algorithms based on burst, accuracy, latency, and storage trade-offs.
- [ ] Enforce both pre-auth edge limits and authenticated user/client/tenant limits.
- [ ] Rate-limit keys use verified identity/tenant; never trust client body/headers.
- [ ] Implement global, tenant, client, user, and route/action limits as needed.
- [ ] Costs are computed server-side with a maximum cost per request.
- [ ] Quota ledgers are durable, idempotent, and reconcilable.
- [ ] Concurrency, queue depth, queue age, and timeouts are all bounded.
- [ ] Distributed limiters update state atomically; local fallbacks have clear caps.
- [ ] Limiter unavailability never defaults to unlimited traffic.
- [ ] 429/`Retry-After`/error codes have clear semantics; clients use backoff/jitter.
- [ ] Write/costly operations enforce idempotency and business authorization.
- [ ] Auditing is distinct from access logs/metrics; events capture actor/action/target/outcome.
- [ ] Audit pipelines have outbox/retry, access control, integrity, and retention.
- [ ] Logs/metrics/traces redact tokens, secrets, cookies, and personal data.
- [ ] Dashboards/alerts monitor traffic, 429s, quotas, concurrency, costs, authz, and audit lag.
- [ ] Tests cover multi-replica behavior, spoofed forwarding headers, duplicate usage, failure modes, and redaction.
- [ ] Limit changes use shadow/canary rollouts, owners, approvals, and override audits.

## Conclusion

Rate limits constrain velocity, quotas constrain total usage, concurrency and resource limits protect operation capacity, and auditing and monitoring provide traceability and abuse detection. Effective designs combine multiple dimensions grounded in verified identities, compute operation costs, share limiter state safely across replicas, and persist usage/audits durably and idempotently. When limiters or audit pipelines fail, systems must follow predefined degraded modes instead of silently allowing unlimited traffic or losing evidence. Combining these controls with authorization, tenant isolation, idempotency, and per-operation observability keeps APIs both fair across tenants and resilient against resource abuse.
