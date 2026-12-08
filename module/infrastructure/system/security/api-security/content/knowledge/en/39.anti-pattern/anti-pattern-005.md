# Rate Limiting Only by IP

## 1. What is the anti-pattern?

Rate limiting only by IP restricts request rates using a counter tied to the source IP address—for example, allowing each IP at most 100 requests/minute. When the threshold is exceeded, the system returns 429 Too Many Requests.

IP is a useful signal at the network and edge layers, but it is not a stable identity for a user, partner, application, or tenant. One IP can represent thousands of legitimate users; one user or bot can change IPs continuously. Consequently, using IP as the sole key for all API rate limits creates two bad outcomes:

- **False positives:** multiple legitimate users sharing an IP get throttled as if they were one person.
- **False negatives:** an attacker distributes requests across many IPs to evade the limit.

Simple example:

~~~text
Rate limit key = source IP
Limit          = 100 requests / minute

NAT gateway
  ├── User A
  ├── User B
  ├── User C
  ├── Mobile app D
  └── Partner E

All are counted against a single IP bucket.
~~~

Conversely, a bot can use multiple proxies, cellular networks, or distinct IPv6 addresses to acquire fresh buckets. If each IP allows 100 requests/minute, 1,000 IPs can generate far greater total traffic than intended.

IP-based rate limiting can serve as an edge protection layer, especially pre-authentication or on public endpoints. The anti-pattern arises when treating it as the sole mechanism to protect resources, accounts, tenants, and business operations.

## 2. An IP is not a user identity

An IP address describes a network point observed by the server at a given moment. It does not prove:

- Who is logged in.
- Which account the request belongs to.
- Which client application or partner is calling.
- Which tenant owns the data.
- Whether the user is authorized to perform the operation.
- Whether requests from the same IP are controlled by the same person.

A public IP can be:

- An office or home NAT.
- A mobile carrier's Carrier-Grade NAT.
- An egress gateway for Kubernetes, cloud, or corporate proxy.
- A VPN gateway or secure web gateway.
- A proxy/CDN/WAF sitting in front of the API.
- The address of a server or bot.

Conversely, a single principal can appear from many IPs due to Wi-Fi/4G/5G switching, VPNs, roaming, IPv6 privacy addresses, or changing cloud infrastructure.

Therefore, never use IP as the sole key for user quotas, tenant quotas, sensitive operation limits, or anti-brute-force policies.

## 3. False positives caused by NAT and shared networks

NAT lets many devices share one public IP. If an API enforces a limit of 100 requests/minute/IP, an office with 300 employees can trip the limit even when each person uses the API normally.

Common scenarios:

- Mobile carriers aggregating thousands of subscribers behind a handful of egress addresses.
- Multiple pods or services in the same cluster exiting through one NAT gateway.
- Multiple enterprise users sharing a single corporate proxy.
- A school, library, or Wi-Fi hotspot with many concurrent visitors.
- Multiple SaaS tenants traversing the same corporate egress.

The impact goes beyond poor UX. One user can inadvertently block other users from logging in, looking up records, or completing transactions. This is a noisy-neighbor problem caused by choosing the wrong limiter dimension.

An IP bucket remains useful for capping bursts from a single network source, but thresholds must accommodate shared traffic and pair with other buckets protecting individual accounts/tenants.

## 4. False negatives when attackers rotate IPs

If a limiter maintains only one bucket per IP, an attacker can raise total throughput by distributing requests:

- Using botnets across many devices/addresses.
- Rotating proxies or VPN exits.
- Generating requests from multiple cloud egresses.
- Using multiple cellular networks or connections.
- Rotating IPv6 addresses within an allocated prefix.

For instance, if one IP is allowed 60 requests/minute, 500 IPs can generate 30,000 requests/minute while every individual bucket stays under the cap.

IP rotation does not even require an attacker with massive infrastructure. A script may call APIs from multiple environments, or legitimate users can naturally originate from diverse IPs. The limiter needs to track identity and behavior at the account/client/tenant level while maintaining an overall capacity limit for the service.

## 5. IPv4, IPv6, and address normalization

Do not assume a user always keeps a fixed IP address.

In IPv4, NAT and proxies cause multiple users to share addresses. In IPv6, clients may use privacy addresses or rotate interface identifiers within the same network prefix. Creating buckets per full IPv6 address lets a single client obtain many buckets by rotating addresses within its assigned prefix.

Some systems aggregate IPv6 by prefix, such as /64, though this is only a heuristic. Mobile networks, ISPs, and enterprises allocate prefixes differently; choosing too wide a prefix can lump many legitimate users into one bucket. Configure prefixes according to threat models and real traffic data rather than hardcoding one value for all networks.

Normalize IPs before using them as keys:

- Parse addresses with a trusted IP library rather than simple regexes.
- Normalize IPv4-mapped IPv6 consistently per policy.
- Define handling for IPv6 zone identifiers; prevent invalid strings from creating arbitrary keys.
- If using prefixes, compute the prefix from the parsed binary address.
- Cap key length and reject invalid inputs.
- Never use raw header strings as IP keys.

Never use reverse DNS or geolocation as identity. Those values can change, are slow and inaccurate, and are unsuitable as security keys.

## 6. Proxy headers can corrupt IP keys

When an API sits behind a load balancer, CDN, or gateway, the socket peer is typically the proxy. Systems often read Forwarded or X-Forwarded-For to determine the original client IP.

These headers are not automatically trustworthy. A client can send:

~~~http
X-Forwarded-For: 203.0.113.10
Forwarded: for=203.0.113.10
~~~

If the application grabs the first value in X-Forwarded-For without validating trusted proxies, an attacker can pick their own or someone else's IP key. This enables bypasses, bucket splitting, or rate-limiting victims.

Safety rules:

1. Accept forwarding metadata only from proxies listed in trusted proxy configuration.
2. Strip client-supplied headers at the edge or overwrite them with verified values.
3. Allow upstream instances to accept traffic only from designated proxies/gateways.
4. Parse the proxy chain according to actual topology; never assume the first element is the client.
5. Walk backwards from the trusted socket peer following the proxy's append/overwrite conventions.
6. If client IP cannot be verified, use the peer IP or classify the source as unknown per policy.

Never allow clients to connect directly to the application port if the application trusts X-Forwarded-For set by the gateway. Lock down direct access via network policy/firewalls and verify in the application.

## 7. Why adding X-API-Key or User-Agent alone is still not enough

Some systems swap IP for User-Agent, custom headers, or client-supplied device IDs. These values are easily spoofed and do not prove identity.

Insecure examples:

~~~text
rateLimitKey = request.header["X-User-ID"]
rateLimitKey = request.header["X-Device-ID"]
rateLimitKey = request.header["User-Agent"]
~~~

Attackers can change values on every request or supply someone else's ID. An API key is only useful as an identity dimension when the key is authenticated, verified active/not revoked, and mapped to a client principal. Never use raw API keys as Redis keys or in logs; use a stable internal ID.

User-Agent, device fingerprints, and client-supplied versions can assist as risk signals, but they do not replace an authenticated principal.

## 8. Dimensions to consider

Effective rate limiting selects dimensions aligned with the assets being protected:

| Dimension | Suggested key | What does it protect? | Limitations |
|---|---|---|---|
| Source IP | Normalized IP/prefix | Bursts from one network source | NAT, proxies, IP rotation |
| Authenticated subject | Stable principal ID | A single account/user | One user can create multiple accounts |
| API client | Verified client ID/API key ID | Partner or application | Shared/compromised credentials |
| Tenant | Verified tenant ID | Organizational fairness and quotas | Large tenants have high legitimate traffic |
| Route/operation | Route ID + method/action | Protecting sensitive endpoints | Does not distinguish callers alone |
| Global service | Service/route group | Protecting total capacity | Can cause noisy neighbors |
| Resource/object | Resource ID or aggregate ID | Repeated operations on one object | Requires cardinality and privacy control |
| Concurrency | Principal/tenant/route | Simultaneously running work | Requires leases/timeouts and cleanup |
| Cost/weight | Operation cost class | Varying resource consumption | Requires reasonable cost estimation |

Not every endpoint needs every dimension. Select based on the asset to protect, authentication level, resource consumption, and principal visibility.

## 9. Multi-layered design instead of a single IP bucket

A request can pass through multiple limits concurrently:

~~~text
Incoming request
      |
      v
Trusted source / edge IP limit
      |
      v
Authentication
      |
      v
Authenticated client / subject limit
      |
      v
Verified tenant limit
      |
      v
Route / operation cost limit
      |
      v
Global service capacity
      |
      v
Business operation
~~~

Example for a report-generation API:

- IP bucket: curbs bursts from a single network source.
- Client bucket: caps a partner integration.
- Tenant bucket: ensures one organization does not starve workers.
- Subject bucket: limits how often a user can trigger reports.
- Route bucket: protects the expensive export endpoint.
- Global concurrency: protects the database and report workers.

A request must pass all applicable policies. Each bucket should have an owner, limit, window, exceed action, and auditable override mechanism.

Never combine everything into one composite key like IP + user + tenant for all checks. If the key concatenates all dimensions, changing one dimension gives the attacker a fresh bucket and evades limits on the other dimensions. Use independent buckets or hierarchical limits so each dimension remains effective.

## 10. Pre-authentication and post-authentication limits

Some endpoints require rate limiting before authentication:

- Login, token issuance, and password reset.
- Public endpoints or registration.
- Webhook handshakes before partner identification.
- Endpoints consuming resources before a principal exists.

Pre-auth, you can use source IP/prefix, network reputation, route, and global capacity. This is an interim shield, not caller identity.

After authentication succeeds, layer additional limits by:

- Verified user/subject ID.
- OAuth client ID or partner ID.
- Mapped API key ID.
- Verified tenant context.
- Route/operation and resource scope.

Do not drop all IP/network controls once a request passes authentication. Conversely, do not make pre-auth IP limits so tight that an entire office or cellular network cannot log in.

## 11. Login and password reset need multiple dimensions

Rate limiting login purely by IP has two flaws:

1. Multiple users behind NAT are impacted when one user sends repeated attempts.
2. An attacker probes the same account from many IPs to evade the IP bucket.

Combine:

- Per-account or per-subject attempt budget.
- Per-source IP/prefix budget.
- Global authentication capacity.
- Risk signals such as device, ASN, or reputation when justified.
- Progressive delays or challenges on anomalous behavior.
- Credential-stuffing detection across multiple accounts and sources.

For nonexistent accounts, maintain a budget that prevents enumeration and abuse without revealing whether the account exists. You can use an HMAC of the normalized login identifier as the key to avoid storing raw emails/usernames in the limiter.

Never lock accounts indefinitely simply for exceeding attempt limits. Attackers can intentionally submit wrong passwords to lock out victims (account lockout DoS). Use delays, challenges, temporary throttling, and controlled recovery flows; keep error messages from leaking account state.

Password reset, OTP, email verification, and token resends should be limited per account/recipient, source, and global provider quota. Limiting by IP alone lets attackers send requests across many IPs to spam an email address or phone number.

## 12. API clients and partner quotas

For machine-to-machine APIs, the verified client ID is usually a stronger dimension than IP. Partners may run across multiple regions, NAT gateways, or worker pools; IP changes do not mean the partner changed.

Each client should have:

- A stable client ID and owner.
- Allowed API/operation scopes.
- Per-client rate limits and quotas.
- Per-route limits for expensive operations.
- Burst allowances and concurrency caps.
- Credential rotation/revocation.
- Auditing and contact info when quotas are exceeded.

Never use IP allowlists as a replacement for client authentication. IP allowlists can serve as a supplemental network defense, but partners must still prove identity via mTLS, OAuth2 client credentials, or managed API keys.

If one client ID is shared by multiple applications or tenants, consider issuing separate client identities or adding tenant buckets. Do not let a shared-credential integration merge all of a partner's customers into one quota unintentionally.

## 13. Tenant fairness and noisy neighbors

In multi-tenant SaaS, IP-based rate limiting cannot guarantee fairness across tenants. Multiple tenants may share a corporate egress; a single tenant may send requests from many IPs.

Tenant buckets must derive from verified context:

- Checked membership/delegated grants.
- Tenant of a resource loaded within proper scope.
- Registered client-to-tenant mapping.
- Workload identity authorized to act for that tenant.

Never trust a tenant ID from headers/body just to pick a limiter key. If an attacker picks another tenant, they can exhaust the victim's quota or mint fresh buckets.

Combine:

- Per-tenant request rate/quota.
- Per-tenant concurrency.
- Per-subject limits to stop one user from consuming a tenant's entire quota.
- Global service limits to protect capacity.
- Route costs so expensive operations face tighter limits.

Tenant quotas must align with service contracts and billing. Short-term rate limits and daily/monthly quotas are distinct concepts; do not collapse them into one ambiguous counter.

## 14. Limiting by operation and cost

A simple metadata GET and an export of one million records do not consume equal resources. Counting every request as one unit lets attackers use expensive endpoints to exhaust CPU, database, memory, or downstream providers.

Assign cost classes or weights per operation:

| Operation | Relative cost | Controls |
|---|---|---|
| Metadata GET | Low | Standard rate limit |
| Search with filters/indexes | Medium | Page size cap, per-subject rate |
| Generate report | High | Quota, concurrency, and async job budget |
| Bulk export | Very high | Dedicated permission, row cap, tenant quota |
| Password reset/email send | Provider cost | Per-recipient, per-account, and global provider cap |
| Payment/refund | High business impact | Function authorization, idempotency, and operation-specific limit |

Cost should not rely solely on request byte size, as tiny payloads can still trigger expensive queries. Use operation metadata, page size, object count, estimated processing time, or measured cost models.

Rate limiting does not replace pagination, query timeouts, max payload sizes, concurrency controls, or authorization. It is one layer in resource-consumption defense.

## 15. Rate, quota, and concurrency are three distinct limits

| Mechanism | What it bounds | Example |
|---|---|---|
| Rate limit | Request velocity over a time window | 30 requests/second |
| Quota | Total usage over a billing/usage cycle | 100,000 API units/month |
| Concurrency limit | Number of simultaneously active tasks | Max 3 report jobs/tenant |

A user can send few requests where each runs for 10 minutes, exhausting workers. Conversely, many lightweight requests can cause CPU/network bursts without long-running jobs.

Async endpoints must limit job submission rate, pending job counts, running job counts, resource hold duration, and retry counts. Release concurrency leases safely when jobs complete or expire.

## 16. Algorithms and bucket application

Common algorithms:

| Algorithm | Characteristics | When appropriate |
|---|---|---|
| Fixed window | Simple, resets per window | Basic policies tolerating boundary bursts |
| Sliding log | Exact per-timestamp tracking | Small limits, higher storage cost |
| Sliding window counter | Smooth approximation across two windows | Balances cost and accuracy |
| Token bucket | Allows controlled bursts | APIs with fluctuating traffic |
| Leaky bucket | Smooths processing rate | Queues or downstreams needing steady throughput |

Different dimensions can use different algorithms. For instance, IP edge uses token bucket, per-account login uses progressive delay, and tenant export uses quotas and concurrency.

Do not rely solely on a fixed window across the entire API. Requests can cluster around window boundaries and produce bursts nearly double the nominal threshold. Choose algorithms based on how the system absorbs bursts and what it protects.

## 17. Distributed rate limiters must stay consistent across replicas

If every application pod tracks counters in local memory, scaling out multiplies the effective limit:

~~~text
Limit configured = 100 requests/minute

Pod A: allows 100
Pod B: allows 100
Pod C: allows 100

Effective limit can approach 300 requests/minute.
~~~

Across multiple replicas, use a limiter with shared state or a gateway/distributed service with clear semantics. Redis, atomic database counters, or managed rate-limiting services are options depending on requirements.

Key checks:

- Increments and limit checks must be atomic.
- Multiple dimensions must be checked consistently.
- Clock skew between nodes must not materially distort windows.
- TTLs automatically evict expired buckets.
- Keys cannot grow unboundedly from attacker input.
- Redis failover/replication and network partitions have defined behavior.
- The limiter itself has dedicated capacity so it does not become a DoS point.

With Redis, Lua scripts or appropriate atomic primitives can read counters, update tokens, and decide allow/deny in one operation. On Redis Cluster, design keys/hash slots for multi-key operations; never assume arbitrary keys across shards can be updated atomically in one script.

## 18. Multi-dimensional checks and avoiding improper quota consumption

When a request passes IP, client, tenant, and route buckets, evaluation order can affect usage accounting:

- If the IP bucket is consumed and then the tenant bucket denies, should the request count against the IP budget?
- If multiple buckets are consumed and one step fails, are reservations rolled back?
- Can two concurrent requests both observe remaining quota and exceed the threshold?
- Are retries double-counted?

For policies requiring precision, use atomic multi-bucket decisions or a reservation/commit model. Cheaper checks can run first, provided you define clearly which buckets count attempted traffic and which count only accepted operations.

A practical pattern:

1. Edge IP buckets count all attempts to absorb floods.
2. Authentication buckets count login attempts per account/source.
3. Authenticated operation buckets consume only when the request qualifies for the operation.
4. Quotas/concurrency are reserved upon job creation and settled/released across lifecycle events.

Do not let requests rejected by one bucket inflate usage on unrelated buckets beyond intended policy.

## 19. Key design, privacy, and cardinality

Limiter keys are typically stored in Redis or metrics/logs. Never place raw sensitive data inside keys:

- Never use access tokens, API keys, or passwords.
- Avoid raw emails/phone numbers where possible.
- Do not log full request URLs containing object IDs.
- Never use user-supplied headers as principals.

Use stable internal IDs or HMACs of normalized identifiers:

~~~text
rl:ip:<normalized-ip-or-prefix>:<route-group>
rl:subject:<opaque-subject-id>:<route-group>
rl:client:<verified-client-id>:<route-group>
rl:tenant:<verified-tenant-id>:<route-group>
rl:global:<service>:<route-group>
~~~

HMAC avoids exposing identifiers in the key store, though it does not replace access control. Manage HMAC secrets with a rotation plan; account for old buckets during overlap when rotating keys.

Set TTLs on buckets, cap key lengths and dimension counts, and validate identifiers before constructing keys. If attackers can generate millions of arbitrary tenant IDs or device IDs, the limiter store can suffer memory exhaustion.

Never put every IP or user ID into unbounded-cardinality metric labels. Metrics should use route groups, status classes, policy IDs, and dimension categories; place identifying details in access-controlled audit/logs.

## 20. Handling exceeded limits

When a policy is actually exceeded, APIs typically return 429 Too Many Requests:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store
~~~

~~~json
{
  "code": "RATE_LIMITED",
  "message": "Too many requests. Please try again later.",
  "retryAfterSeconds": 30
}
~~~

You may use RateLimit fields per RFC 9333 if supported by the API/gateway and specified by contract. Expose only limit/remaining/reset details appropriate for public policy; never disclose internal thresholds or another tenant's quota.

Retry-After should reflect a sensible retry time. Clients should apply exponential backoff with jitter rather than retrying endlessly. For side-effecting POST requests, require idempotency keys so retries do not create duplicate orders, payments, or jobs.

Do not return 429 for authentication failures:

- Missing/invalid credentials are normally 401 per contract.
- Authenticated principals lacking permission are normally 403.
- 429 is reserved for requests rejected by rate/quota policies.
- 503 may apply when a service/limiter dependency is unavailable per contract, but must not mask ordinary denials.

Never expose another user's IP, account, or tenant in error messages.

## 21. Fail-open or fail-closed when the limiter fails?

If Redis or the rate-limit service becomes unavailable, the API needs an explicit policy:

| Endpoint/operation | Potentially suitable handling |
|---|---|
| Lightweight public reads | Local emergency cap or monitored fail-open |
| Login/password reset | Maintain protective limits via fallback; avoid opening to full floods |
| Payment/refund/secret rotation | Fail-closed or require safe alternative check |
| Expensive exports/reports | Reject temporarily or queue with backup quota |
| Health checks | Do not depend on business limiters if probes must succeed |

There is no single choice for every endpoint. Fail-open favors availability at the risk of resource exhaustion; fail-closed protects resources but can cause wide outages if the limiter is a shared dependency.

The design should include:

- Bounded local emergency limits when the shared limiter is down.
- Circuit breakers and short timeouts for limiter calls.
- No infinite retries to the limiter.
- Endpoint classification by criticality.
- Alerts whenever fallback mode activates.
- Audited, time-bound kill switches/overrides.
- Tests covering limiter timeouts, partitions, and corrupted responses.

## 22. Do not use rate limits instead of authorization or business controls

Rate limiting does not determine what a caller is permitted to do. A user with users:delete permission still requires object authorization; a user without permission must not invoke a function simply because they have remaining quota.

Likewise:

- Remaining quota does not permit accessing another tenant.
- An allowlisted IP does not prove partner identity.
- A valid client ID does not automatically grant permission to export all data.
- Low limits do not fix SSRF, injection, or BOLA.
- 429 does not replace authentication/authorization checks.

Design evaluation order carefully to prevent information leakage. Coarse IP/global limits can run at the edge pre-auth, followed by authentication and authorization, then per-principal/per-tenant/resource limits prior to side effects.

## 23. Multi-dimensional policy example

A policy can define buckets per operation:

~~~yaml
policies:
  - route: auth.login
    dimensions:
      - key: source-ip-prefix
        algorithm: token-bucket
        rate: 20/minute
        burst: 10
      - key: normalized-account-hmac
        algorithm: sliding-window
        rate: 8/15-minutes
      - key: global-auth
        algorithm: token-bucket
        rate: 500/second

  - route: reports.create
    dimensions:
      - key: verified-subject
        rate: 5/minute
      - key: verified-tenant
        rate: 50/hour
      - key: report-concurrency-per-tenant
        limit: 3
      - key: global-report-workers
        limit: 100
~~~

This is an illustrative policy, not standard syntax for any specific gateway or limiter. Determine limit values from capacity, traffic baselines, SLAs, and business contracts. Do not copy these numbers directly into production.

## 24. Java processing flow example

Pseudocode for limiting after caller authentication and context resolution:

~~~java
RateLimitDecision decision = limiter.checkAll(
    RateLimitKey.client(authenticatedClient.id(), routeGroup),
    RateLimitKey.subject(principal.subjectId(), routeGroup),
    RateLimitKey.tenant(verifiedTenant.id(), routeGroup),
    RateLimitKey.global(serviceId, routeGroup),
    operationCost
);

if (!decision.allowed()) {
    throw new RateLimitExceededException(decision.retryAfter());
}

authorization.require(principal, operation.permission());
objectPolicy.requireAccess(principal, resource);
return operation.execute();
~~~

Source IP does not appear here because coarse IP/global attempt limits already ran at the edge before authentication. You cannot reference authenticatedClient, principal, or verifiedTenant until they exist and are verified. Authorization must still be enforced before side effects. For expensive operations, apply route-level limits before heavy queries, verify permissions/objects, and reserve quota/concurrency prior to execution.

A clearer overall flow:

~~~text
1. Resolve trusted source IP and route
2. Apply coarse IP/global attempt limit
3. Authenticate caller
4. Resolve verified client, subject and tenant context
5. Apply principal/client/tenant/operation limits
6. Authorize function and object
7. Reserve quota/concurrency for expensive work
8. Execute or enqueue operation
9. Settle/release reservation and record usage
~~~

Never trust IPs from raw headers and never trust tenants from request bodies. Every dimension must come from verified context or server-side sources.

## 25. Where to deploy limiters

Rate limiting can live across multiple layers:

| Layer | Best suited for | Limitations |
|---|---|---|
| CDN/WAF | Floods/bursts at public edge, network sources | Usually lacks business principal/tenant context |
| API Gateway | Routes, client credentials, coarse quotas | May lack object/business context |
| Application filter/interceptor | Principal, tenant, operation, and cost | Must protect every instance and direct path |
| Service/domain layer | Business actions, resources, and workflows | Does not replace edge flood defense |
| Worker/queue | Job rates, concurrency, retries, and provider quotas | Requires job identity and lifecycle management |

An architecture can use multiple layers. The gateway absorbs bursts before requests enter the cluster; the application enforces per-subject/tenant limits; the domain layer enforces action costs; workers hold concurrency quotas for jobs.

If limiters exist only at the gateway, direct upstream paths bypass them. If they live only in application memory, scaling out multiplies limits. If they live only in domain services, floods consume resources before reaching them.

## 26. Observability, alerting, and investigation

Track metrics by policy dimension and operation:

- Requests allowed/denied by route group and limit policy.
- 429 rates by client, tenant, and endpoint category.
- Sudden spikes in IP bucket hits.
- One subject/account probed from many IPs.
- One IP creating many accounts or client identities.
- Tenants exceeding quotas/concurrency.
- Limiter latency, timeouts, Redis errors, and fallback activations.
- Key/bucket counts, memory usage, and evictions.
- Pending/running jobs, retries, and provider usage.

Never log tokens, passwords, raw account identifiers, or payloads to investigate rate limits. Use opaque IDs/HMACs, request IDs, route IDs, and reason codes. Keep metric label cardinality bounded; do not make arbitrary IPs/users/tenants metric labels at scale.

Alerts should distinguish between:

- Traffic bursts not yet impacting service health.
- Multiple accounts probed from distributed sources.
- One tenant consuming abnormal capacity.
- Limiter dependency failing open.
- 429 spikes caused by misconfigured thresholds after deployment.
- Unusual spikes in bucket/key cardinality.

Do not assume every 429 spike is an attack. It may be a client retry loop, buggy SDK, or limit set lower than legitimate traffic. Correlate deployments, client versions, request patterns, and owners during analysis.

## 27. Testing multi-dimensional rate limits

Tests must prove the limiter works beyond a single IP:

| Test | How to run | Expected result |
|---|---|---|
| Shared NAT | Multiple valid principals on same IP | Per-subject limits stay independent; IP cap does not prematurely block valid traffic |
| IP rotation | One principal calling from multiple IPs | Subject/client limit still applies |
| Distributed source | Same account targeted from many IPs | Account/risk policy catches cumulative attempts |
| IPv6 rotation | Rotating addresses within the same prefix | Prefix policy works per configuration |
| Proxy spoofing | Send forged X-Forwarded-For | Header stripped/ignored unless from trusted proxy |
| Direct upstream | Bypass gateway | Network or application limiter still protects |
| Multi-pod | Route traffic across multiple replicas | Total limit is not multiplied by pod count |
| Concurrency | Submit many concurrent jobs | Concurrency cap is not exceeded |
| Multi-tenant | Multiple tenants sharing egress | Tenant quotas stay isolated while global cap holds |
| Account enumeration | Login/reset with existing vs nonexistent accounts | Responses do not reveal account state |
| Lockout DoS | Attacker intentionally submits wrong passwords for victim | Account is not locked indefinitely |
| Weighted cost | Call expensive operation with small payload | Cost/concurrency limit still blocks |
| Race condition | Concurrent requests right at threshold | Atomic decisions do not exceed limit beyond tolerance |
| Retry | Retry POST after 429/timeout | Idempotency prevents duplicate side effects |
| Limiter outage | Redis timeout/partition | Policy fallback activates with alert |
| Recovery | Limiter recovers after outage | No uncontrolled burst or stuck deny state |
| Key cardinality | Submit arbitrary identifiers | Store enforces TTL/limits without unbounded growth |
| Credential revocation | Revoke API key/client | Identity bucket stops trusting old credential |

### 27.1 Testing dimension effectiveness

For each endpoint, test at least two distinct principals from the same IP and one principal across multiple IPs. Compare outcomes to prove each dimension enforces independently:

- Same IP, different subjects: subject buckets stay independent.
- Different IPs, same subject: subject limit is shared.
- Same tenant, multiple subjects: tenant quota aggregates across them.
- Different tenants, same IP: tenant quotas stay isolated while IP cap still protects the edge.

### 27.2 Testing under load and across multiple replicas

Run concurrency tests across multiple pods/instances, including simultaneous requests right at the threshold. Check limiter atomicity, clock skew, failover, and key expiration. Never run sequential tests against a single JVM and conclude distributed limiting works.

## 28. Common design mistakes

1. **One IP = one user:** causes false positives behind NAT/proxies.
2. **IP bucket only:** attackers distribute requests across IPs to evade limits.
3. **Trusting the first X-Forwarded-For entry:** clients can spoof IP keys.
4. **Using User-Agent/device ID as identity:** attackers change values effortlessly.
5. **Using tenant ID from request body:** attackers pick victims' buckets or create infinite buckets.
6. **Account bucket only:** attackers use multiple accounts or sources to abuse endpoints.
7. **Client ID only:** one partner can create noisy-neighbor starvation across tenants.
8. **Local counters per pod:** scaling out multiplies the limit.
9. **Fixed windows ignoring bursts:** requests spike at window boundaries.
10. **Every request equals one cost unit:** expensive endpoints remain unprotected.
11. **Missing concurrency limits:** a few long-running requests exhaust workers.
12. **Indefinite account lockouts:** enables account lockout DoS.
13. **Returning 429 for all auth failures:** breaks HTTP semantics and obscures credential errors.
14. **No fallback policy:** limiter outages either open floods or cause outages.
15. **No TTL/cardinality caps on key store:** attackers cause memory exhaustion.
16. **Logging raw tokens/IPs/accounts:** limiter telemetry leaks sensitive data.
17. **Not testing direct upstream paths:** gateway limits get bypassed.
18. **Non-idempotent retries:** retried requests cause duplicate side effects.

## 29. Process for replacing an IP-only limiter

When discovering an API rate limits strictly by IP:

1. Identify endpoints, operations, resources, and abuse scenarios to prevent.
2. Verify how source IP is derived across the proxy chain; discard client-asserted headers.
3. Measure traffic baselines, NAT sharing, IPv4/IPv6 behavior, and replica counts.
4. Determine authentication state and trusted principal/client/tenant context.
5. Select appropriate dimensions: IP, subject, client, tenant, route, resource, global, and cost.
6. Separate pre-auth attempt limits from post-auth business limits.
7. Set dedicated quotas and concurrency caps for expensive operations or async jobs.
8. Pick algorithms and shared state with appropriate atomicity.
9. Define 429, Retry-After, idempotency, and client backoff contracts.
10. Select fail-open/fail-closed behavior by criticality and add emergency fallbacks.
11. Bound key cardinality, TTLs, and identifying data stored in the limiter.
12. Roll out in observe/shadow mode prior to enforcement when possible.
13. Test NAT, IP rotation, spoofed proxy headers, multi-pod, tenant fairness, and outages.
14. Monitor 429s, false positives, abuse, and capacity post-deploy.
15. Review thresholds with API/client owners and tune with real data.

## 30. Review checklist

- [ ] IP is treated as a network signal, not user/client/tenant identity.
- [ ] Trusted proxy configuration and Forwarded/X-Forwarded-For parsing rules are explicit.
- [ ] Edge strips or overwrites client-supplied forwarding headers.
- [ ] NAT/shared egress is accounted for to avoid throttling legitimate users.
- [ ] IPv4/IPv6 normalization and prefix policies are handled.
- [ ] Per-subject or per-account limits run post-authentication.
- [ ] Per-client/partner limits use verified client identities.
- [ ] Per-tenant limits derive from verified server-side tenant context.
- [ ] Route/operation-specific limits and global service caps exist.
- [ ] Expensive endpoints enforce cost/weighted limits, page caps, or concurrency controls.
- [ ] Login/reset enforces multi-dimensional throttling and prevents account lockout DoS.
- [ ] Distributed limiter operations are atomic across replicas.
- [ ] Buckets have TTLs, key length/cardinality caps, and privacy protections.
- [ ] 429/Retry-After and client backoff are documented.
- [ ] Rate limits are distinguished from 401/403, quotas, and concurrency.
- [ ] Fail-open/closed policies and emergency fallbacks are defined per endpoint.
- [ ] Metrics/alerts avoid exposing identifiers or causing cardinality explosions.
- [ ] Tests cover shared NAT, IP rotation, single account across multiple IPs, and spoofed proxy headers.
- [ ] Tests cover direct upstream, multi-pod, races, outages, retries, and recovery.
- [ ] Owners, runbooks, and periodic threshold reviews are established.

IP-only rate limiting is a useful network defense layer, but it is insufficient to govern API usage. Secure designs combine verified network sources with principal, client, tenant, operation, cost, and concurrency dimensions; every dimension must derive from trusted context and be tested independently. This layered approach reduces false throttling of users behind NAT, curbs distributed request abuse, and protects the actual resources the API consumes.
