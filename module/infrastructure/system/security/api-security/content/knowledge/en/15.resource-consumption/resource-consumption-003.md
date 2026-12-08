# Rate Limiting by IP, Identity, API Key, and Tenant

## 1. How does rate limiting protect an API?

Rate limiting restricts the number of requests or resource consumption within a time period. The goal is to keep the API available for legitimate users, prevent a single caller from monopolizing resources, control costs, and reduce the impact of abusive behavior.

An API can still be overwhelmed even when every request carries a valid token. A client authorized to read reports can still send thousands of CPU-intensive queries; a leaked API key can be used to trigger exports continuously; a single tenant can generate heavy load that degrades other tenants. Authentication establishes who the caller is, whereas rate limiting controls how many resources the caller may consume within a time window.

Within **SECURITY_API_SECURITY**, rate limits should be tied to each endpoint, action type, and processing cost. Avoid applying a single uniform number to every request or limiting solely by IP address. A practical policy usually combines multiple dimensions:

- **IP/network:** Restricts traffic from a source address or network, useful for unauthenticated requests and anti-bot signals.
- **Authenticated identity:** Limits by verified user principal or service principal.
- **API key/client:** Limits by registered credential or integration application.
- **Tenant:** Limits an organization's total usage to protect fairness across tenants.

These dimensions complement one another. A single request may simultaneously draw from IP, identity, API key, and tenant budgets. Relying on only one dimension lets an attacker pivot to another dimension to evade limits, or lets a caller sharing infrastructure impact many users.

After this lesson, learners will be able to:

1. Distinguish rate limiting by IP, identity, API key, and tenant.
2. Select trustworthy data sources to construct rate-limit keys.
3. Design multi-layered policies by endpoint, cost, and risk level.
4. Choose rate-limiting algorithms suited to burstiness, traffic volume, and distributed architectures.
5. Return consistent 429 errors and help clients retry properly.
6. Test bypass resilience, fairness, concurrency, and monitor rate-limit effectiveness.

## 2. Why are multi-dimensional limits necessary?

Each dimension has distinct strengths and weaknesses.

| Limit dimension | Strengths | Weaknesses if used alone |
|---|---|---|
| IP/network | Can be enforced pre-authentication; useful for anonymous traffic and flood mitigation | Multiple users may share NAT/proxies; IPs change or rotate; does not reliably represent identity |
| User/service identity | Bound to a verified principal; aligns closely with actual permissions and behavior | Available only after authentication; one user may have multiple sessions or tokens; workloads may act on behalf of many users |
| API key | Distinguishes individual integration credentials; easy to revoke and track | A client may hold multiple keys; keys can be shared or rotated; unverified key IDs in requests are untrusted |
| Tenant | Protects shared resources and caps organizational usage | Requires trustworthy tenant mapping; large tenants may need higher limits; a tenant may have many clients and users |

For example, an integration partner has three API keys and runs from multiple IPs. If limited solely by IP, the partner can bypass quotas by shifting workload to another IP. If limited solely per key, they can create additional keys to split load. If limited solely by tenant, one misbehaving workload can exhaust the tenant's budget and disrupt other applications in the same organization.

Therefore, an authenticated request may be subject to multiple limits simultaneously:

- IP/network: Prevents a single source from sending excessive requests.
- User or service identity: Limits a specific principal.
- API key/client: Limits a credential or integration.
- Tenant: Limits total organizational consumption.
- Endpoint/operation: Protects resource-intensive features.
- Global/system: Protects overall service capacity.

Rate limiting does not replace authorization. A caller authorized to invoke an endpoint can still be rate-limited; a caller with remaining quota must still pass object-level and tenant authorization checks.

## 3. Distinguishing rate limit, quota, concurrency limit, and cost limit

These concepts are related but address different problems.

| Mechanism | What does it control? | Example |
|---|---|---|
| Rate limit | Number of requests or usage units within a time window | 60 requests/minute |
| Quota | Total usage over a longer cycle | 100,000 requests/month |
| Concurrency limit | Number of tasks running simultaneously | Maximum 5 concurrent exports |
| Cost/complexity limit | Estimated cost of a single request | GraphQL query up to 500 complexity points |
| Payload limit | Input/output data size | Maximum 1 MB body |
| Timeout/deadline | Maximum time an operation may hold resources | Maximum 3 seconds per request |

An export API might have a rate limit of 2 requests/minute, a concurrency limit of 1 task, a cap of 50,000 records per run, and a quota of 20 exports/day. Each limit protects a different resource class.

With only a rate limit, a single request can still consume excessive CPU or memory. With only a concurrency limit, a caller can complete and immediately launch thousands of sequential tasks. Good design combines limits on call frequency, concurrent execution, and per-task cost.

## 4. Identifying the right identifier for each dimension

### 4.1. IP and network source

Source IP is useful when requests are unauthenticated or when network-origin limits are needed. However, an IP is not a user identity.

Cases to consider:

- Many legitimate users share corporate, university, or mobile carrier NAT.
- Clients use proxies, VPNs, CDNs, or mobile networks where IPs change.
- IPv6 allows generating many addresses within the same prefix.
- Botnets distribute requests across many IPs.
- A single public IP can represent multiple workloads behind a gateway.

For anonymous endpoints, IP-based limits serve as a baseline defense. For authenticated APIs, IP should be a supplementary signal or broad safeguard, not the sole key governing the entire quota.

### 4.2. Authenticated identity

Identity must come from a verified authentication context, such as:

- A user principal derived from a valid access token/session.
- A service principal verified via OAuth client credentials, mTLS, or workload identity.
- Distinct subject and actor when a service calls on behalf of a user.

Never construct rate-limit keys from arbitrary headers like `X-User-Id`, `X-Service-Name`, or `X-Authenticated-User` unless verified and overwritten by a trusted gateway. Otherwise, callers can modify the header to obtain a fresh budget.

When a service calls on behalf of a user, apply both limits: by service principal to protect backend capacity, and by user subject to stop one user from over-consuming through a broad-privilege service.

### 4.3. API key and client

After verifying an API key, the server can extract `key_id` and `client_id` from the key record. Two limits can be applied:

- By key ID to detect abuse or sharing of a specific credential.
- By client ID to stop an application from bypassing quotas by creating multiple keys.

Never use a raw API key or secret as a Redis key, metric label, or log field. Secrets can leak through observability systems and increase compromise risk. A verified key ID is the appropriate identifier.

An unverified key ID sent in a request is untrusted data. It may be used for format checks or a preliminary flood filter, but never to grant favorable quotas or access based on unverified values.

### 4.4. Tenant

Tenant context must be determined from verified identity and relationships, such as:

- The tenant bound to a service principal.
- A user's verified tenant membership.
- Tenant binding in an API key record.
- A delegated token with valid audience/scope and tenant context.

Do not trust `tenantId` sent in the request body or query parameters. If an API lets users choose an active tenant, the server must verify the user has membership and permissions in that tenant before using it as a quota key.

A user may belong to multiple tenants. Policies should limit by the verified tenant in the request, and may also add a user-level cap so a single individual cannot generate excessive load by rapidly switching tenants.

## 5. Resolving the real IP behind proxies

### 5.1. Do not trust X-Forwarded-For from arbitrary sources

When an API sits behind a CDN, load balancer, or reverse proxy, the socket peer seen by the application may be the proxy's IP. Systems commonly use `Forwarded`, `X-Forwarded-For`, or vendor-specific headers to forward the client's original IP.

Clients can spoof these headers if ingress fails to strip client-supplied values or the application misreads the proxy chain. Never simply grab the first element of `X-Forwarded-For` and trust it as the real IP.

A secure design must:

1. Identify trusted proxies/load balancers.
2. Configure ingress to strip or normalize client-sent forwarding headers.
3. Have trusted proxies record the observed IP and forward it consistently.
4. Configure the application to process forwarding headers only when the connection comes from a trusted proxy.
5. Parse the proxy chain according to the trust configuration, rather than picking an unverified fixed index.
6. If no trusted proxy is present, use the network connection's remote address.

### 5.2. Normalizing addresses

When creating rate-limit keys, normalize IPs so one address cannot take multiple representations:

- Parse into an IP address type rather than handling raw arbitrary strings.
- Normalize IPv4 and IPv6.
- Handle IPv4-mapped IPv6 consistently.
- Decide whether to limit by single address or IPv6 prefix.
- Avoid storing full addresses longer than necessary if privacy policies require data minimization.

Limiting by IPv6 prefix reduces evasion via rotating addresses within the same network, though it may impact multiple legitimate devices. Prefix selection should reflect network characteristics, traffic patterns, and observed telemetry.

### 5.3. Avoiding collateral blocks on shared IPs

An office with hundreds of employees may exit through a single NAT. Allowing only 10 requests/minute/IP will block legitimate users together.

For authenticated APIs, combine a broader IP cap with identity, key, and tenant caps. For anonymous endpoints, use dedicated IP thresholds with exceptions or tuning mechanisms when legitimate traffic concentrates behind NAT.

## 6. Designing policies by endpoint and cost

Never apply a single generic limit across every operation. First, classify endpoints by cost, sensitivity, and abuse impact.

| Endpoint group | Examples | Reference policy |
|---|---|---|
| Simple reads | Viewing an authorized object | Relatively high threshold, with object/identity caps |
| Search | Search, autocomplete, multi-field filters | Limits by identity/tenant, page size, and query cost |
| Writes | Creating or updating objects | Limits by identity/key/tenant and business invariants |
| Notifications | OTP, email, SMS, webhook triggers | Lower thresholds, quotas by recipient and tenant |
| Export/report | Large data exports, report generation | Low rate limit, concurrency cap, async queue, and quota |
| File upload/processing | Uploads, decompression, image processing | Payload limits, task counts, and processing resource limits |
| Financial operations | Refunds, payments, transfers | Rate limits, velocity checks, idempotency, and business policies |
| Auth endpoints | Login, token, API key validation | Brute-force and credential-stuffing protection by IP/identity |

Exact numbers must come from normal traffic baselines, system capacity, SLAs, and per-operation cost. Never copy example thresholds straight into production without measurement.

### 6.1. Setting burst and sustained rates

A client may send a short burst of requests when syncing data and remain quiet afterward. Policies should distinguish:

- **Burst:** Short-term request spike the system can absorb.
- **Sustained rate:** Average rate over a longer interval.
- **Daily/monthly quota:** Total consumption over a cycle.
- **Concurrency:** Number of operations running simultaneously.

For example, a client policy might allow a burst of 20 requests, an average of 5 requests/second, and up to 100,000 requests/day. These figures merely illustrate policy expression; benchmark and confirm them with the API owner.

### 6.2. Cost-based limiting

Two requests counted as one request each can have vastly different costs. For instance, `GET /orders/123` reads one record, whereas `GET /orders?include=items,history,documents` loads multiple relations and executes many queries.

You can assign cost units to operations or request attributes:

- Simple object read: 1 unit.
- Complex search: 5 units.
- Export: 100 units or routed to a separate queue.
- Query with multiple nested relations: cost increases with relation count.
- GraphQL: compute complexity by fields, depth, list multipliers, and resolver cost.

Cost must be calculated server-side from the schema and parsed query. Never trust client-supplied `X-Request-Cost`. Cost-based limits protect resources far better than simple request counting.

## 7. Multi-layered policies: IP, identity, API key, and tenant

A policy can be expressed via multiple independent buckets. For example, for an authenticated invoice-read request:

| Bucket | Logical key | Purpose |
|---|---|---|
| IP | `ip:<normalized-address>` | Block floods from a network source |
| User | `user:<issuer>:<subject>` | Limit user behavior |
| Service | `service:<workload-id>` | Protect backend from a workload |
| API key | `key:<verified-key-id>` | Limit a single credential |
| Client | `client:<client-id>` | Prevent multiple keys of one client from splitting quota |
| Tenant | `tenant:<verified-tenant-id>` | Protect overall tenant resources |
| Operation | `operation:<route-id>` | Protect resource-intensive endpoints |
| Global | `global:<service>:<route-group>` | Protect system-wide capacity |

Not every request needs every bucket. Anonymous requests lack user, key, or tenant identity; service-to-service requests may lack an end-user. The policy engine selects appropriate buckets based on verified identity and operation type.

### 7.1. Decision model

A request is accepted when all mandatory limits have remaining budget:

\[
Allow = IP_{ok} \land Identity_{ok} \land Key_{ok} \land Tenant_{ok} \land Operation_{ok}
\]

If any mandatory bucket is exceeded, the request is rejected. Do not allow a request to proceed simply because other buckets still have quota.

Clearly distinguish mandatory buckets from supplementary signals. For instance, an IP cap may use a broad threshold against floods, while tenant quota serves as the primary cap for authenticated workloads.

### 7.2. Order of enforcement

A reference flow:

1. At the edge/gateway, apply preliminary limits by IP/network and request size.
2. Authenticate credentials.
3. Retrieve the verified user/service principal and API key/client record.
4. Resolve trusted tenant context.
5. Select policy by route, method, and action type.
6. Check buckets in an appropriate order.
7. If allowed, record quota consumption and proceed to business authorization.
8. Execute processing and emit metrics/audit logs.

The actual order must prevent attackers from incurring heavy costs before being rate-limited. Edge layers block floods early; the application layer after authentication has full identity context for precise policies.

### 7.3. Limiting both caller and represented user

When a service calls an API on behalf of a user, limiting only by service allows one user to abuse a broad-privilege service. Limiting only by user allows a buggy service to generate excessive system requests unassociated with any user.

Consider enforcing:

- Service cap for total workload volume.
- Subject/user cap for end-user behavior.
- Tenant cap for total organizational consumption.
- Operation cap for resource-intensive endpoints.

Audit logs and metrics should distinguish the actor service from the subject user to identify which bucket is being consumed.

## 8. Rate-limiting algorithms

### 8.1. Fixed window counter

Divides time into fixed intervals, such as per minute. Each key has a counter; when a request arrives, increment the counter and reject if it exceeds the threshold.

Pros:

- Easy to implement.
- Low memory overhead.
- Easy to explain and monitor.

A drawback is boundary bursts. With a 60 requests/minute limit, a caller can send 60 requests at the end of one minute and 60 right at the start of the next, producing 120 requests in a very short span.

Use fixed windows for simple workloads where boundary bursts are acceptable, or pair them with another limiter at the edge.

### 8.2. Sliding window log

Stores the timestamp of each request over a rolling interval. When a new request arrives, prune expired timestamps, count the remainder, and decide.

The advantage is exact accuracy over the rolling window. The downside is storing many timestamps, which can be memory-intensive at high traffic volumes.

Suited for sensitive endpoints with moderate volume or when strict per-action enforcement is required.

### 8.3. Sliding window counter

Combines counters from the current and previous windows, estimating requests remaining inside the rolling window weighted by elapsed time.

The advantage is mitigating fixed-window bursts without storing individual request timestamps. The downside is that the result is approximate, depending on calculation method and window size.

Suited for high-traffic APIs needing a balance between accuracy and overhead.

### 8.4. Token bucket

A bucket holds up to a maximum number of tokens. Tokens are refilled at a defined rate; each request consumes one or more tokens. When the bucket lacks sufficient tokens, the request is limited.

Two main parameters:

- **Capacity:** Maximum token count, governing allowed bursts.
- **Refill rate:** Token replenishment rate, governing the sustained rate.

For example, a bucket with capacity 30 and refill rate 10 tokens/second permits a burst of up to 30 tokens when full, followed by an average of 10 tokens per second.

Token buckets fit APIs that need short bursts while controlling average rates. Multiple tokens can be deducted for higher-cost operations.

### 8.5. Leaky bucket and GCRA

Leaky bucket models a queue drained at a fixed rate, smoothing traffic. It is useful when controlling the rate at which work enters the system or pacing downstream calls.

GCRA (Generic Cell Rate Algorithm) is a rate-limiting algorithm commonly used to implement leaky-bucket/token-bucket-like behavior with minimal state. It tracks burst tolerance and the earliest time the next request is permitted.

Algorithm choice depends on requirements: token buckets are intuitive for bursts, fixed/sliding windows are straightforward for periodic quotas, and leaky bucket/GCRA excel at traffic shaping and downstream pacing.

### 8.6. Quick comparison

| Algorithm | Window accuracy | Burst handling | State cost | Best suited for |
|---|---|---|---|---|
| Fixed window | Low at boundaries | Large bursts possible at boundaries | Low | Simple limits |
| Sliding log | High | Exact to threshold | High | Sensitive endpoints, moderate volume |
| Sliding counter | Approximate | Better control than fixed | Low-medium | High-volume APIs |
| Token bucket | Governed by refill/capacity | Intentional | Low | Interactive APIs, short bursts |
| Leaky bucket/GCRA | Governed by processing schedule | Configurable tolerance | Low | Traffic shaping and downstream throttling |

## 9. Rate limiting in distributed systems

An API commonly runs multiple instances behind a load balancer. If each instance maintains an in-memory counter, callers can exceed limits by spreading requests across instances.

For example, if the policy allows 100 requests/minute across 5 instances, and each instance counts locally up to 100 requests/minute, a caller can achieve nearly 500 requests/minute if traffic distributes evenly.

### 9.1. Shared counters

Common options:

- Redis or another key-value store supporting atomic operations.
- An API gateway with a shared rate-limit store.
- A dedicated rate-limit service.
- Database counters for long-term quotas or business flows requiring strict auditing.

Counter checks and consumption must be atomic. If the application reads the counter, checks it, and increments it in separate commands, concurrent requests can all observe remaining quota and get accepted.

### 9.2. Atomicity and race conditions

For token buckets, reading state, computing refilled tokens, making the decision, and updating the timestamp/counter must form a single logical atomic operation. With Redis, use Lua scripts or appropriate atomic primitives. Never let multiple application instances update individual fields separately.

Time must be handled consistently. Use the state store's clock or a well-synchronized time source to minimize node skew. If clocks jump backward or forward abruptly, the limiter may grant extra tokens or wrongly block callers.

### 9.3. TTL and state cleanup

Buckets keyed by IP, user, key, or tenant need appropriate lifetimes. Without TTLs, an attacker can generate endless keys and exhaust memory. If TTLs are too short, state expires prematurely and callers can reset their quotas.

Do not create keys for arbitrary strings prior to authentication and length checks. For unverified identifiers, cap cardinality and apply edge protection.

### 9.4. Redis failures or unavailable rate-limit stores

Define behavior when the state store fails:

- **Fail closed:** Reject requests if quota cannot be verified. Protects resources better but may cause service disruption.
- **Fail open:** Allow requests through when the limiter fails. Maximizes availability but may open a window for abuse.
- **Degraded mode:** Fall back to lower local limits or a minimal protective policy while raising alerts.

No single option fits every endpoint. Financial, OTP-sending, or expensive export endpoints may require fail-closed or strict degraded mode. Public read endpoints may tolerate brief fail-open behavior if other edge protections exist.

### 9.5. Hot keys and partitioning

Large tenants or API keys can create hot counters, causing contention on a single partition. Partitioning state, local token allocation, or hierarchical quotas may be necessary. However, sharding a counter allows global quotas to be briefly exceeded; quantify this trade-off and bound the error margin.

## 10. Fairness across tenants and workloads

In multi-tenant systems, a single tenant can consume shared resources and degrade service quality for others. Rate limits must support fairness, not merely block attackers.

### 10.1. Hierarchical quotas

You can combine:

- Global capacity for the entire service.
- Per-tenant quota for each organization.
- Per-client quota for each integration within a tenant.
- Per-key limit for specific credentials.
- Per-user limit for end users.
- Per-operation limit for endpoints or task groups.

Tenant caps protect other organizations from noisy neighbors. Client caps stop one faulty integration from exhausting the entire tenant budget. Global caps protect infrastructure during unexpected aggregate load spikes.

### 10.2. Tiers and contractual quotas

Some products offer different service tiers. Quotas can be configured per tier, provided that:

- Tier is resolved from trusted server-side data.
- Clients cannot pass `plan=premium` themselves.
- Tier upgrades/downgrades are audited with clear effective timestamps.
- Quotas do not exceed system capacity or SLA commitments.
- Expensive endpoints retain dedicated limits even for high-tier tenants.

Never allow paid plans to bypass all system safeguards. Tiers can adjust quotas, but should never disable global safety ceilings.

### 10.3. Preventing one tenant from exhausting another's quota

Do not use a single shared counter for all tenants when business rules require fairness. If one tenant exceeds its threshold, return 429 to that tenant while continuing to serve other tenants as long as global capacity remains.

However, if infrastructure is genuinely saturated, global protection may need to throttle all tenants. In that case, prioritize by SLA or fair queueing rather than letting the fastest-sending tenant capture all capacity.

## 11. Defending against rate-limit bypasses

### 11.1. Rotating IPs or distributing requests

Attackers can use proxies, botnets, VPNs, or multiple networks to evade IP limits. Therefore, combine IP limits with identity, API key, client, and tenant limits after authentication.

For anonymous traffic, supplement with bot detection, challenges, or network-prefix limits, carefully weighing false positives and legitimate users behind shared networks.

### 11.2. Creating multiple API keys

If limited solely by key ID, a client can create multiple keys to split quotas. Add limits by client ID and tenant. Key creation itself also requires authorization, key-count quotas, ownership binding, and auditing.

### 11.3. Spoofing user or tenant headers

Never use caller-supplied `X-User-Id`, `X-Tenant-Id`, or `X-Client-Id` as primary buckets. Use verified principal and tenant context. Trusted gateways must strip spoofed headers before injecting internal metadata.

### 11.4. Varying routes or HTTP methods

If a limiter keys off raw URL strings, attackers can test variations like trailing slashes, encoded paths, alternate methods, or route aliases. Bind policies to the canonical route/operation ID resolved by the router, and normalize paths and methods.

### 11.5. Batches, GraphQL, and nested requests

A single request may contain many operations or complex queries. Counting one HTTP request as one unit underestimates true cost.

Limit all of the following:

- Number of items in a batch.
- GraphQL query depth and complexity.
- Number of resolvers or nested relations.
- List sizes and page sizes.
- Total server-calculated cost units.
- Concurrency of tasks spawned by the request.

### 11.6. Retries and request amplification

Immediate client retries upon errors add load. Backends can also retry dependent services multiple times. Limit retries, use exponential backoff with jitter, enforce deadlines, and avoid retrying unrecoverable errors.

Rate limits should count retry requests if they consume resources. For write operations, use idempotency keys to avoid executing a single logical action multiple times.

## 12. Responses when limits are exceeded

When a caller exceeds a rate limit, HTTP `429 Too Many Requests` is the standard status code. Responses should be consistent and avoid revealing excessive internal detail.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 12
RateLimit-Limit: 60
RateLimit-Remaining: 0
RateLimit-Reset: 12

{
  "code": "RATE_LIMITED",
  "message": "Request rate exceeded. Retry later.",
  "traceId": "trc-8f31"
}
```

The `RateLimit-*` fields follow the RateLimit Fields for HTTP (RFC 9333) style as examples. Verify the standard and implementation in use before release; never arbitrarily alter header semantics. `Retry-After` can express a delay duration or an HTTP-date per specification.

It is not always necessary to reveal the exact bucket exceeded if doing so helps attackers probe policies. Return a generic message and trace ID, while internal logs capture `limit_dimension`, policy ID, and appropriately masked identifiers.

### 12.1. How should clients retry?

Clients must:

- Respect the returned `Retry-After` or reset time.
- Use exponential backoff and jitter when no explicit retry time is given.
- Never retry immediately after receiving a 429.
- Reduce concurrency or batch size if an endpoint is overloaded.
- Preserve the idempotency key for write operations across retries.
- Distinguish 429 from 5xx and authorization errors.

If clients ignore retry policies, a minor incident can escalate into a retry storm.

### 12.2. Distinguishing 429 and 503

- `429` generally indicates the caller or caller's bucket exceeded its limit.
- `503 Service Unavailable` generally indicates the service is temporarily unable to process requests due to system health or maintenance.

Do not use 429 for every global overload condition when the client is not the cause or no specific bucket applies. Use 503 with `Retry-After` when the service is temporarily unavailable per operational policy.

## 13. Example multi-dimensional rate-limit policy

Suppose an API exposes these endpoints:

- `GET /v1/invoices/{id}`: read a single invoice.
- `GET /v1/invoices`: search invoices.
- `POST /v1/invoices/export`: generate an export.
- `POST /v1/otp/send`: send an OTP.

An illustrative policy:

| Operation | IP/network | User/service | API key/client | Tenant | Additional limits |
|---|---|---|---|---|---|
| Read invoice | Broad cap | Per user | Per key if integration | Per tenant | Cost 1 |
| Search invoices | Broad cap | Per user | Per key and client | Per tenant | Page size, query cost |
| Export | Broad cap | Lower cap | Per client | Export quota | Concurrency 1, async queue |
| Send OTP | Strict per IP | Per user/destination | Per client | Per tenant | Cooldown per phone/email |

Thresholds must be tuned to real-world data. For OTP, IP-only limits are insufficient because attackers can rotate IPs while targeting one phone number. Limit by destination, user/account, IP, and client, alongside cooldowns and enumeration protection.

For exports, per-tenant limits prevent one organization from consuming all capacity. Per-client limits stop one integration within a tenant from spawning too many tasks. Concurrency caps and queues regulate heavy workloads.

## 14. Application-layer implementation example

A middleware or filter can perform these conceptual steps:

1. Obtain the canonical route/operation resolved by the router.
2. Extract the IP from the connection or trusted proxy chain.
3. Authenticate the request and obtain the principal.
4. Retrieve the verified API key ID/client ID from the key record if applicable.
5. Resolve the verified tenant context.
6. Load the policy for the operation.
7. Build the list of buckets to evaluate.
8. Invoke the shared limiter to check and consume budget atomically.
9. If exceeded, return 429 and record appropriate metrics/audits.
10. If allowed, proceed to object authorization and business logic.

Java pseudocode:

```java
RateLimitDecision checkRequest(
        HttpRequest request,
        Route route,
        Authentication authentication
) {
    ClientAddress ip = trustedClientAddressResolver.resolve(request);

    List<RateLimitBucket> buckets = new ArrayList<>();
    buckets.add(policy.ipBucket(ip, route));

    if (authentication.isAuthenticated()) {
        Principal principal = verifiedPrincipal(authentication);
        buckets.add(policy.identityBucket(principal, route));

        if (principal instanceof ApiClientPrincipal client) {
            buckets.add(policy.apiKeyBucket(client.keyId(), route));
            buckets.add(policy.clientBucket(client.clientId(), route));
        }

        TenantId tenant = verifiedTenantContext(authentication, request);
        if (tenant != null) {
            buckets.add(policy.tenantBucket(tenant, route));
        }
    }

    buckets.add(policy.operationBucket(route));
    return distributedLimiter.consumeAtomically(buckets);
}
```

This pseudocode illustrates structure, not complete production code. In a real implementation:

- `trustedClientAddressResolver` trusts only configured proxies.
- `verifiedPrincipal` must come from verified authentication.
- `verifiedTenantContext` must check membership or tenant binding.
- `route` must be the canonical operation resolved by the router, never an arbitrary path as policy key.
- `consumeAtomically` must ensure mandatory buckets are updated consistently; if one bucket rejects, decide whether to roll back tokens consumed in other buckets.
- API key secrets must never enter buckets or logs.
- Policies must clearly define behavior when the limiter store fails.

### 14.1. Atomicity across multiple buckets

When a request must consume tokens from multiple buckets, decide between all-or-nothing or accepting partial consumption. If the IP bucket deducts a token but the tenant bucket rejects, the system can:

- Keep the deducted token as the cost of evaluation; simple, though it may throttle callers slightly sooner.
- Use a transaction/script to check all buckets first and deduct only if every bucket permits.
- Use controlled reservation/refund, which adds complexity when mid-step errors occur.

For distributed rate limiters, all-or-nothing usually produces cleaner semantics, provided an appropriate atomic implementation is used. Do not assume separate Redis commands form a logical transaction on their own.

## 15. Testing rate limits

Testing must verify the correct buckets, thresholds, and behavior under concurrent callers.

### 15.1. Testing each dimension

| Dimension | Test case |
|---|---|
| IP | Repeated requests from one IP exceed threshold; other IPs still succeed |
| Proxy/IP | Spoofed headers do not alter trusted IP |
| Identity | User A exceeds threshold; user B is unaffected |
| Service identity | Workload A exceeds cap; workload B retains its own budget |
| API key | Key A exceeds limit; key B operates per policy |
| Client | Multiple keys of the same client do not split client quota |
| Tenant | Tenant A exceeds quota; tenant B continues operating while global capacity remains |
| Operation | Export endpoint has a lower limit than simple read endpoints |
| Anonymous | Unauthenticated requests are still subject to edge/IP limits |
| Spoofing | Fake user/tenant/client headers do not grant fresh favorable buckets |

### 15.2. Testing interactions across dimensions

- A user changes IP but remains subject to the user-level cap.
- A client creates a new key but remains subject to the client-level cap.
- Multiple users in the same tenant share consumption of the tenant quota.
- A service acting on behalf of multiple users enforces both the service cap and subject cap.
- A NAT IP shared by many legitimate users does not cause excessive blocking due to misconfigured thresholds.
- One tenant exceeding its quota does not reduce another tenant's independent quota.

### 15.3. Concurrency and distributed testing

- Send concurrent requests right near the threshold.
- Distribute requests across multiple application instances.
- Verify counters are atomic and do not exceed thresholds beyond accepted tolerances.
- Verify TTLs and window resets.
- Simulate Redis timeouts, failovers, and network partitions.
- Test clock skew across nodes.
- Test hot keys when a single tenant or client generates high volume.
- Verify limiter state is not inadvertently wiped during deployments.

### 15.4. Testing client behavior

- 429 includes valid `Retry-After` when specified by policy.
- Clients honor backoff and jitter.
- Retries do not trigger request storms.
- Idempotency protects write operations from duplicate execution.
- Clients distinguish caller rate limits from service unavailability.

## 16. Monitoring and operations

Rate limits require metrics to determine whether policies are protecting the system or blocking legitimate users.

Monitor:

- Allowed and rejected requests by route/operation.
- 429 counts by IP, identity, key, client, and tenant dimensions.
- Bucket exhaustion rates and wait durations.
- Request rate, concurrency, p95/p99 latency, and error rates.
- Cost units, payload sizes, query complexity, and active task counts.
- Quota usage by tenant/tier.
- Limiter store error counts, timeouts, and degraded-mode transitions.
- Distribution of IPs, keys/clients, and tenants with anomalous traffic.

### 16.1. Beware of metric cardinality

Never put raw API keys, unbounded user IDs, or unbounded tenant IDs into metric labels. A system with millions of users can generate massive cardinality, driving up memory usage and observability costs.

Instead:

- Use route, policy ID, tier, and dimension as bounded-cardinality labels.
- Use access-controlled logs/audits to look up specific identifiers.
- Hash or pseudonymize identifiers if trend analysis is needed.
- Emit detailed per-tenant/client metrics only for selected cohorts or via sampling.
- Never log secret credentials.

### 16.2. Detecting false positives

A spike in 429s does not always mean an attacker. Causes can include:

- Newly deployed clients with misconfigured retry loops.
- NAT concentrating many users.
- Batch jobs running off-schedule.
- A tenant experiencing a peak season.
- A recently lowered policy threshold.
- A new endpoint having higher cost than anticipated.

Correlate 429 rates with business success, latency, tenant impact, and configuration changes. Maintain a policy-tuning process with clear ownership and auditing to avoid arbitrarily loosening quotas.

### 16.3. Alerting and response

Alert when:

- 429s spike across multiple tenants.
- A single key/client generates anomalous load.
- A tenant repeatedly hits its quota.
- The limiter store becomes unavailable.
- Global capacity or queue saturation approaches thresholds.
- A retry storm rapidly drives up requests.
- Multiple IPs/identities rotate abnormally in a short window.

Responses may include verifying traffic, lowering concurrency, temporarily tightening expensive endpoints, revoking leaked keys, or making controlled policy adjustments. Never blindly raise quotas just to silence an alert.

## 17. Common design mistakes

1. **Limiting by IP only.** Users behind shared NAT are impacted and attackers can rotate IPs.
2. **Limiting by API key only.** A client can generate multiple keys to split quotas.
3. **Limiting by user only.** Service-to-service and anonymous traffic are left insufficiently protected.
4. **Trusting caller-supplied identity headers.** Attackers can change user, client, or tenant to get fresh buckets.
5. **Using raw API keys as Redis keys or metric labels.** Secrets can leak through observability.
6. **Using one threshold for all endpoints.** Export endpoints and simple reads have vastly different costs.
7. **Counting requests while ignoring cost.** A single GraphQL or batch request can trigger thousands of queries.
8. **In-memory counters per instance.** Callers distribute requests across nodes to bypass limits.
9. **Non-atomic counter updates.** Concurrent requests slip past thresholds together.
10. **Ignoring Redis/KV outages.** Limiter failures can cause unintended fail-open exposure or widespread outages.
11. **Missing TTLs or cardinality controls.** Attackers create many buckets and exhaust memory.
12. **Conflating quotas with concurrency.** Long-running tasks still occupy resources even at low request rates.
13. **Immediate retries after 429.** Clients trigger self-inflicted retry storms.
14. **Ignoring proxy trust.** Spoofed forwarding headers corrupt IP buckets.
15. **Lacking tenant fairness.** One noisy-neighbor tenant degrades others.
16. **Not measuring false positives.** Legitimate users get blocked without operations noticing.

## 18. Design and implementation checklist

Before releasing rate limits to production, confirm:

- [ ] Endpoints are classified by cost, sensitivity, and SLA.
- [ ] Required buckets are defined: IP, user/service identity, API key/client, tenant, operation, and global.
- [ ] IPs come from connections or trusted proxy chains; caller-sent headers are never trusted by default.
- [ ] Identities come from verified authentication contexts.
- [ ] API key buckets use verified key IDs, never raw secrets.
- [ ] Client caps prevent multiple keys of the same client from splitting quotas.
- [ ] Tenant context is verified from membership or trusted bindings.
- [ ] User subjects and service actors are limited separately when services act on behalf of users.
- [ ] Policies define appropriate burst, sustained rates, and quotas.
- [ ] Expensive endpoints enforce additional cost limits, payload limits, or concurrency caps.
- [ ] Chosen algorithms match accuracy, burst, and traffic requirements.
- [ ] Distributed counters enforce atomicity and TTLs.
- [ ] Fail-open/fail-closed/degraded behaviors are defined for limiter store failures.
- [ ] Tenant fairness and noisy-neighbor protections are in place.
- [ ] 429 and Retry-After are returned following consistent conventions.
- [ ] Clients implement proper retry/backoff/jitter and idempotency.
- [ ] Tests cover spoofing, bypasses, NAT, IPv6, multi-key, and multi-tenant scenarios.
- [ ] Metrics, alerts, audits, and policy-tuning workflows exist.
- [ ] Secrets are never logged and metric cardinality is bounded.

## 19. Conclusion

Effective rate limiting restricts traffic by real identity and consumption scope. IP/network limits help block network-source floods; user/service identity limits verified principals; API keys and clients govern credentials and integrations; tenants protect fairness across organizations. No single dimension is reliable enough to stand alone in every situation.

A sound design selects buckets by endpoint and cost, combines bursts with sustained rates, quotas, and concurrency, and executes distributed counters atomically. Systems must resolve IPs from trusted proxies, identities from verified authentication, key IDs from key records, and tenants from checked memberships or bindings.

Rate limits must be tested for both valid traffic and bypass attempts, monitored for false positives, and return 429 with clear retry guidance. Combining multi-layered limits with authorization, validation, idempotency, timeouts, and monitoring enables APIs to protect resources better while maintaining a stable experience for legitimate clients and tenants.
