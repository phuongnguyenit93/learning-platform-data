# Client- and Identity-Based Rate Limiting: Enforcing Fairness, Preventing API Abuse, and Protecting Network Services

## 1. What Is Rate Limiting and What Problem Does It Solve?

**Rate limiting** is a mechanism that caps the **frequency or total cost of requests** an entity may generate within a time window. For APIs and network services, that entity can be a **source IP address**, **client application**, **API key**, **authenticated user account**, **service account**, **device**, or **tenant**. Choosing what is limited matters just as much as choosing the numeric threshold.

An API may sit behind multiple backends, reverse proxies, load balancers, and separate network zones. Without throttling, a buggy client or automated request burst can consume excessive resources, spike latency, and cause errors for other users. Conversely, lumping all devices behind a single NAT IP into an overly tight bucket can cause legitimate users to block one another.

Within the **API and network service security** chapter of the **SECURITY_NETWORK_SECURITY** module, rate limiting complements **firewalls, reverse proxies, WAFs, DNS protection, network segmentation, IDS/IPS, connection authentication, and DDoS mitigation**. It helps protect availability and curb credential stuffing and API abuse, yet **does not replace authentication, authorization, input validation, or upstream defenses**.

**Example:** A login API allows each account a reasonable number of attempts per period while also limiting requests by IP before knowing whether an account exists. Relying on IP alone can block an entire office behind NAT; relying on account alone lets attackers probe thousands of distinct accounts from one source. A strong protection policy typically requires **multiple layers of limit keys**, each serving a distinct objective.

### Learning Objectives

After this lesson, you can:

1. Distinguish **rate limit**, **quota**, **burst**, **concurrency limit**, **request size limit**, and **throttling**.
2. Select limit keys by **IP, client, authenticated account, API key, tenant, and endpoint** without blindly trusting client-sent headers.
3. Explain **fixed window, sliding window, token bucket, and leaky bucket** along with their accuracy and resource trade-offs.
4. Organize multi-layer rate limiting across **CDN/WAF → API gateway → service**, including multi-instance or multi-region deployments.
5. Design HTTP **`429 Too Many Requests`**, **`Retry-After`**, backoff, and API client behavior.
6. Safely test boundary, concurrency, IPv4/IPv6, NAT, retry, and distributed scenarios in authorized environments.
7. Monitor impact on legitimate users, analyze false positives/false negatives, and build runbooks when the limit store fails.

## 2. Easily Confused Concepts

| Concept | Unit / Rule | Goal | Illustrative Example |
|---|---|---|---|
| **Rate limit** | Requests/s, requests/min, or cost units/time | Cap consumption speed | 60 requests/min/user |
| **Burst allowance** | Requests allowed to arrive clustered in a short span | Accommodate legitimate spikes | Allow 20 near-simultaneous requests |
| **Quota** | Total requests/bytes/operations in a cycle | Control usage by plan or budget | 10,000 requests/day/tenant |
| **Concurrency limit** | Active in-flight tasks | Protect workers, DB pools, and queues | 5 concurrent exports/tenant |
| **Body size limit** | Bytes/request | Reject oversized payloads | 1 MiB JSON body |
| **Bandwidth limit** | Bytes or bits/second | Protect network links | 5 Mbit/s/client |
| **Timeout** | Processing/wait duration | Prevent holding resources too long | 15 seconds for typical APIs |
| **Throttling** | Slow down, queue, or reject per policy | Regulate load | Delay requests or return 429 |

These mechanisms **are not equivalent**. A user can send a single very heavy report-export request without exceeding a requests/minute cap; that request can still tie up CPU and database locks for too long. Conversely, thousands of tiny requests can overwhelm authentication or caches without violating body size limits.

### 2.1. What Units Should Limits Measure?

A system must clearly define:

- **Charging point:** before or after authentication, before or after cache lookup, at request start or completion?
- **Key:** account ID, API key ID, tenant ID, IP address, device ID, or a combination.
- **Scope:** single route, route group, entire API, single region, or entire organization.
- **Unit:** one request, one operation, byte count, or **weighted cost**.
- **Cycle:** per second/minute or a calendar quota period.
- **Exceeded action:** reject, delay, queue, degrade quality, or shift to fallback mode.

For example, **60 requests/min/user** remains ambiguous unless you know whether a user holds multiple API keys, whether requests across two clusters share counters, and how much burst a token bucket permits.

### 2.2. Rate Limiting Is Not Authorization

**Authentication** answers who is requesting. **Authorization** decides what they are allowed to do. **Rate limiting** caps how fast and how much they can request. An under-limit request that is **unauthorized** must still be rejected; an authenticated, authorized account can still receive 429 if it exceeds its budget.

**Never skip per-resource permission checks because a quota exists.** An API with a BOLA/IDOR flaw can be exploited in just a few requests, regardless of how tight rate limiting is configured.

## 3. "Client" and "Identity" Can Be Different Entities

### 3.1. Common Rate-Limit Keys

| Limit Key | Appropriate Trusted Source | When Useful | Limitations / Risks |
|---|---|---|---|
| **Source IP** | Remote peer seen by gateway, or source verified via trusted proxies | Pre-auth, curbing single-source bursts | CGNAT, shared proxies, IPv6 privacy, dynamic IPs |
| **IPv6 prefix / address group** | Verified source address and suitable grouping rule | When clients rotate across many IPv6 addresses | Overly broad grouping affects multiple valid users |
| **Account/user ID** | Authentication result from IdP/auth service | Curb activity on one account | Attackers can spread load across many accounts |
| **API key ID** | Gateway-verified key; never use raw secret as metric label | Protect machine-to-machine integrations | One app may own multiple keys |
| **OAuth client ID** | Client authenticated/bound per OAuth policy | Limit an integrated app | Public client IDs in some flows do not prove client authentication |
| **Service identity / workload ID** | Verified mTLS/SPIFFE or identity system | Service-to-service APIs | Rotation/redeploys, overly broad identities |
| **Tenant / organization ID** | Verified claim and policy mapping from trusted system | Fairness across enterprise customers | One tenant may have many users/keys |
| **Device identity** | MDM, client certificate, or verified device binding | Restrict sensitive devices/resources | BYOD, device churn, spoofing if trusting self-asserted strings |
| **Session ID** | Server-created and verified session | Curb per-session bursts | New sessions can be created, expire, or re-authenticate |
| **Route / operation** | Server-determined router/API schema | Classify business cost | One endpoint can accept varied payload costs |

No single key fits **every API**. Large systems typically combine **source infrastructure limits + verified-identity business limits + tenant limits + expensive-operation caps**.

### 3.2. One User, Multiple Devices, and Multiple API Keys

If Account A uses a phone and a laptop, a **per-user limit** is typically shared across devices. If separate per-device limits are desired, you need a **trusted device identity** plus an aggregate user/tenant cap so one user cannot multiply allowances indefinitely by adding devices.

Similarly, if Tenant X creates 100 API keys, a standalone **per-key limit** could let Tenant X consume 100 times as much as a tenant with one key. Enforce a **parent tenant budget** alongside **child key/user budgets** when fairness and budget control are goals.

### 3.3. Identity Must Be Verified, Never Taken from Self-Asserted Input

A header like:

~~~http
GET /api/orders HTTP/1.1
Host: api.lab.example
X-User-ID: premium-customer
~~~

**Does not prove** the sender is a premium customer. If the gateway rate-limits by an Internet client's **`X-User-ID`**, callers can rotate values to evade limits or exhaust someone else's bucket.

The proper design uses identity verified by **auth middleware/IdP/API key verifier**. If the gateway passes identity upstream via internal headers, the ingress must **strip or overwrite** client-supplied copies, secure the gateway–service channel, and ensure the backend **cannot be called directly** to spoof identity.

### 3.4. OAuth and Claims Are Not Automatically Trusted Until Verified

For JWT access tokens, verify **signature, issuer, audience, validity timestamps, and related bindings** before using claims like `sub`, `client_id`, or `tenant_id` as keys. Simply **base64-decoding a JWT payload** to read a user ID is insufficient.

Note that an OAuth **`client_id`** does not automatically prove a confidential client authenticated itself in every flow. Understand token type, issuance flow, audience, and application permissions before treating a claim as a verified identifier.

### 3.5. Keys Must Be Stable Without Exposing Secrets

Use verified **internal subject IDs/tenant IDs/key identifiers** rather than:

- Emails or display names that can change.
- API secrets, access tokens, session cookies, or passwords.
- Client-supplied `User-Agent` or hostnames.
- Raw public IPs alone as long-term user identifiers.

If a sensitive identifier must appear in counter keys, **transform its representation (e.g., HMAC with a protected secret) or normalize internal identifiers** per policy. Never place raw tokens into Redis key names, logs, metric labels, or response headers.

## 4. Client IP Addresses Across Multiple Proxies: Trust Boundaries

### 4.1. Why Can the IP Seen by the Backend Differ from Intent?

In this architecture:

~~~mermaid
flowchart LR
    C["Real client"] --> CDN["CDN / Edge"]
    CDN --> LB["Load balancer"]
    LB --> GW["API Gateway / Auth"]
    GW --> APP["Service"]
    GW --> COUNTER["Rate-limit counter"]
~~~

The backend may see the **API gateway's IP** as the remote peer. If the backend rate-limits by that remote IP, all users collapse into **one bucket**. Conversely, if the gateway blindly trusts **`X-Forwarded-For`** from the Internet, clients can forge the IP used as the key.

### 4.2. `X-Forwarded-For`, `Forwarded`, and Custom Headers

Systems may use:

- **`Forwarded`** following standardized HTTP syntax.
- **`X-Forwarded-For` (XFF)** as a widespread convention.
- Vendor headers such as **`True-Client-IP`** or equivalent edge headers.
- **PROXY protocol** when load balancers and backends agree on a transport-layer source metadata mechanism.

These values are **trustworthy only within a protected trust boundary**. If a backend is reachable directly over the Internet, or the final proxy fails to verify header provenance, clients can inject spoofed headers and corrupt rate limits and audit logs.

### 4.3. Procedure for Determining True Source IP

1. Define **trusted ingresses**: which CDNs/LBs/proxies are actually under your administration with protected entry paths.
2. Block direct access to backends/gateways if policy requires all traffic to traverse controlled ingresses.
3. At the edge, **strip/normalize untrusted client-IP headers**, then emit trusted source metadata per product configuration.
4. At each hop, trust the remote peer only if it belongs to the **trusted proxy list**; never pick the first or last XFF element blindly.
5. Test multiple proxies, IPv4/IPv6, private addresses, malformed formats, and proxy config changes.
6. In logs, separate **`remote_peer_ip`**, **`verified_client_ip`**, and **`trusted_proxy_chain`** so investigations never confuse them.

**Position in XFF does not determine trustworthiness.** Client IP extraction must reflect your trust policy and how each hop actually appends or overwrites values.

### 4.4. NAT, CGNAT, and Collateral Blocking

A school, office, guest Wi-Fi, or mobile carrier may use **NAT/CGNAT** so many devices share one public IP. A **10 requests/min/IP** cap can lock out the entire group even though each person sends only a few requests.

Balanced approach:

- Use pre-auth IP limits as a **coarse primary guard**, never treating IP as strong identity.
- Post-auth, enforce **per-user/per-client/per-tenant limits** with separate quotas.
- Size IP budgets based on expected traffic patterns and user NAT density.
- Monitor false positives by ASN/public egress points rather than blindly exempting NAT ranges.
- On login endpoints, combine IP/source keys with account/account-group keys to curb distributed abuse.

### 4.5. IPv6 and Rotating Addresses

An IPv6 device may use **privacy addresses** or rotate across addresses over time. Rate-limiting strictly per **`/128` IPv6 address** can let a client rotate sources cleanly in some setups and fragment buckets.

Consider grouping by **prefix** (e.g., `/64` in some designs) provided you evaluate:

- Which network entity the prefix actually represents and whether it changes.
- Whether NAT, VPNs, ISP reassignments, or multiple users share one prefix.
- The risk of collateral blocking if grouping is too wide.
- Whether IPv4 and IPv6 policies achieve comparable fairness.

**Do not assume `/64` always equals a single user**; that depends on prefix allocation and topology. Post-login, verified identity is generally a better business key than any IP address.

## 5. Multi-Layer Rate Limiting Around Authentication Timing

Not every request carries a trustworthy identity before processing. Practical architectures split enforcement:

~~~mermaid
flowchart TD
    REQ["HTTP request arrives at API"] --> EDGE["Edge limit by verified source<br/>Global / IP / ASN / connection"]
    EDGE --> AUTH{"AuthN succeeded?"}
    AUTH -->|No| PRE["Login/error limits by source,<br/>target account, and auth policy"]
    AUTH -->|Yes| ID["Extract verified user/client/tenant ID"]
    ID --> BUDGET{"Sufficient budgets across layers?"}
    BUDGET -->|No| REJECT["HTTP 429 or policy action"]
    BUDGET -->|Yes| AUTHZ{"Authorized for operation?"}
    AUTHZ -->|No| DENY["403/404 per authz policy"]
    AUTHZ -->|Yes| SERVICE["Call service with timeouts,<br/>concurrency, and cost limits"]
    PRE --> ERR["Safe authentication error response"]
~~~

**Diagram simplifies execution order.** In practice, systems may check authorization before deducting billable quotas, or enforce some counters prior to parsing/reading bodies. What matters is that **rate-limit keys are trustworthy when evaluated** and leave no bypass paths.

### 5.1. Edge Pre-Auth Limits

Edge/CDN/WAF can apply a relatively generous IP/source-group cap to absorb bursts and junk traffic before it reaches auth systems. This is a **first-line load-shedding measure**, unsuitable as the sole quota control for accounts due to NAT and source IP rotation.

### 5.2. Authentication Endpoints

Login, password recovery, OTP delivery, MFA verification, and token-issuance APIs face unique tension: **overly tight caps deny legitimate users**, while overly loose caps invite password/OTP guessing and SMS/email costs.

Maintain dedicated budgets:

- By **source IP or verified source** to stop bursts.
- By **requested account identifier** (normalized per auth policy), while avoiding lockout rules easily weaponized to DoS others.
- By **verified device/session** if reliably identifiable.
- By **sensitive operation** such as sending OTPs, generating reset links, or dispatching emails.
- **System-wide/per-tenant** to protect downstream resources.

Never emit distinct responses revealing whether an account exists simply because an unfound account's counter behaves differently. Account identifier normalization, error messages, and lockout management must prevent **account enumeration**.

### 5.3. Post-Auth Limits by User, Client, and Tenant

Once the IdP/API key verifier authenticates the request, the gateway can select keys such as:

~~~text
global:api-service
tenant:<verified-tenant-id>
client:<verified-client-or-api-key-id>
user:<verified-user-id>
operation:<route-family>
~~~

This is a **key-naming pattern**, not runnable Redis code. Production deployments must **namespace by environment/policy version**, protect sensitive identifiers, and avoid raw secrets.

A single request may need to satisfy global, tenant, user, and operation budgets **simultaneously**. For example, if a user has 10 requests remaining but the tenant exhausted its aggregate quota, the request can still be denied per tenant contract.

### 5.4. Avoid "VIP Bypass-All" Lists

An exception for a critical service must never mean **disabling all limits**. Authenticated service accounts can receive higher contractual budgets while keeping **global safety guards, concurrency caps, parser/body limits, and auditing**.

Exceptions need an **owner, justification, route scope, ceiling, expiration, and review schedule**. A leaked API key sitting on an unlimited bypass list can drive massive resource consumption.

## 6. Common Rate-Limiting Algorithms

No single algorithm optimizes accuracy, fairness, memory cost, speed, and distribution for every case. Before choosing, decide **whether bursts are allowed, how strict window boundaries must be, how many keys exist, and whether the system runs single- or multi-instance**.

### 6.1. Fixed Window Counter

**Fixed window** divides time into fixed intervals (e.g., clock minutes) and counts requests per interval. Once the budget is spent, remaining requests in that window are rejected.

~~~text
Policy: 100 requests / minute / user

12:00:00–12:00:59  accepts up to 100 requests
12:01:00–12:01:59  starts new window, accepts up to 100 more
~~~

Pros: simple to understand, minimal state (one counter per key/window), convenient with stores supporting atomic increments. Cons: **window boundary bursts**—a client can send 100 requests right before the minute ends and 100 immediately after, yielding nearly **200 requests in a tiny span** despite an advertised 100/min limit.

Pay close attention to **TTL, reset, and atomic counter increments**. Reading and writing back in two separate commands causes race conditions across workers.

### 6.2. Sliding Window Log

**Sliding window log** stores timestamps of counted requests over a rolling W-second window. When a new request arrives, expired timestamps are pruned, remaining entries counted, and allow/reject decided.

~~~text
Policy: max 3 requests in 10 seconds

t =  0s: request A -> allow
t =  2s: request B -> allow
t =  4s: request C -> allow
t =  5s: request D -> reject
t = 11s: request E -> allow (A at 0s aged out of window)
~~~

Boundary accuracy beats fixed windows, yet it requires storing **many timestamps**, pruning old entries, and handling concurrency/clocks consistently. With millions of high-volume users, per-request timestamp logs consume substantial memory and store ops.

### 6.3. Sliding Window Counter (Approximation)

Another option tracks counters for the current and previous windows, calculating an **estimated weighted contribution** from the prior window based on elapsed fraction of the current window. It is cheaper than logging every request, though approximate when traffic inside the window is uneven.

~~~text
Typical approximation:
  weighted_count =
      current_window_count
    + previous_window_count * remaining_fraction_of_previous_window

Example:
  previous = 80 requests
  current  = 10 requests
  25% into current window
  weighted_count = 10 + 80 * 0.75 = 70 requests
~~~

This is an **approximation** assuming uniform distribution in the prior window; do not equate it with an exact sliding log. When guarding costly budgets or hard compliance caps, evaluate the impact of approximation error.

### 6.4. Token Bucket

A **token bucket** holds up to **capacity `C`** tokens. Tokens refill at rate **`r` tokens/second**, capped at `C`. Each request consumes **`cost`** tokens; it passes if enough tokens exist and is rejected or delayed otherwise.

Update model:

~~~text
tokens_before = min(
    capacity,
    previous_tokens + refill_rate * elapsed_seconds
)

if tokens_before >= request_cost:
    tokens_after = tokens_before - request_cost
    ALLOW
else:
    tokens_after = tokens_before
    REJECT or DELAY per policy
~~~

**Example:** capacity = **20 tokens**, refill = **5 tokens/second**, cost = **1 token/request**. Bucket starts full:

| Time | Event | Token Count |
|---|---|---|
| 0s | Starts at capacity | 20 |
| 0s | 18 near-simultaneous requests arrive, all allowed | 2 left |
| 3s | After 3s idle, refills 15 tokens | 17 |
| 3s | 19 new near-simultaneous requests arrive | **17 allowed, 2 rejected** |
| 4s | After 1s idle, refills 5 tokens | 5 |

**Meaning:** clients can burst up to accumulated tokens; over the long run, average rate converges toward the refill rate. **Capacity 20 does not mean 20 requests/second**, and **refill 5/s does not guarantee exactly 5 requests in every clock second**.

With variable **request costs**, token buckets enforce resource fairness instead of counting every operation identically.

### 6.5. Leaky Bucket and Queuing

A **leaky bucket** model is commonly used to smooth outgoing request execution to a steady rate; incoming requests can enter a **bounded queue** and get rejected when full. Some docs or products use "leaky bucket" for metering variants, so always verify your platform's exact semantics.

~~~text
Input:  10 requests arrive together
Output target: 2 requests/second
Queue capacity: 8 requests (illustrative)

Accepted requests may wait.
New requests when queue is full are rejected per policy.
~~~

**Risk:** queues are never free. Long waits inflate latency, consume RAM/connections, and can miss client deadlines. For interactive APIs, **fast rejection with 429 and an appropriate `Retry-After`** is often healthier than unbounded queuing.

### 6.6. GCRA and Variants

Some systems use **Generic Cell Rate Algorithm (GCRA)** or equivalents to track when the next request is allowed via **virtual scheduling time**. This represents limits without storing per-request logs. Burst support and math can match certain token-bucket policies when parameters align, though implementations vary.

**There is no need to implement GCRA from scratch** if your gateway/store provides a battle-tested limiter. What matters architecturally is understanding **burst semantics, atomicity, timing, memory, and store-failure behavior**.

### 6.7. Comparison and Selection

| Algorithm | Allows Bursts? | Stored State | Strengths | Weaknesses |
|---|---|---|---|---|
| **Fixed window** | Can burst at boundaries | Counter/window | Simple, easy to distribute | Boundary spikes |
| **Sliding log** | Bounded across rolling window | Per-event timestamps | Exact rolling-window enforcement | Memory and operation overhead |
| **Sliding counter** | Approximate smoothing | Two or a few counters | Lighter than sliding log | Approximation error |
| **Token bucket** | Yes, up to capacity | Tokens + last update | Flexible bursts and weighted cost | Requires state/clock sync |
| **Leaky bucket / queue** | Output rate smoothed | Queue or virtual state | Protects backend from spikes | Can add latency/queuing if misconfigured |
| **GCRA** | Within tolerance | Virtual time/state | Lightweight state for some quotas | Parameters less intuitive for operators |

**Never assume two configs reading "100/min" behave identically**: fixed window, sliding window, and token bucket yield different experiences and request counts under bursts.

## 7. Hierarchical Rate Limiting and Budget Fairness

### 7.1. Combining Limit Tiers

A multi-tenant API may require requests to clear stacked budgets:

~~~mermaid
flowchart LR
    REQ["Authenticated request"] --> G{"Global service budget"}
    G -->|Sufficient| T{"Tenant budget"}
    G -->|Exhausted| X["Reject / shed load"]
    T -->|Sufficient| U{"User or API-key budget"}
    T -->|Exhausted| X
    U -->|Sufficient| O{"Operation cost / concurrency"}
    U -->|Exhausted| X
    O -->|Sufficient| A["Backend executes"]
    O -->|Exhausted| X
~~~

Example (**not production thresholds**):

| Budget | Illustrative Limit | Goal |
|---|---|---|
| Global service | 20,000 cost units/sec | Avoid exceeding infrastructure capacity |
| Tenant A | 1,000 cost units/min | Balance across tenants |
| User in Tenant A | 120 requests/min | Stop one user from starving the tenant quota |
| Specific API key | 60 requests/min | Curb a buggy app or leaked token |
| `/reports/export` | 2 concurrent tasks/user | Keep workers/DB stable |

A request passes only if **all required budgets** have remaining capacity and deduct per policy. Budgets using different units must be evaluated independently; never add **requests/minute** directly to **cost/second**.

### 7.2. Atomicity Across Multiple Budgets

Suppose 1 token remains in the user budget while the tenant budget is empty. If the system **deducts the user token first**, discovers the tenant is empty, and returns 429, the client loses user quota on an unexecuted request. Depending on policy, that can be considered unfair.

Design options:

1. Check and deduct **atomically in one operation** if hosted in the same store/scope.
2. Use **reserve/commit/cancel** with bounded timeouts/rollback when actual cost is known only post-execution.
3. Explicitly charge per **attempt** under clear contract terms for anti-abuse endpoints.
4. Across multiple regions/clusters, define **intentional approximation tolerances** and safety ceilings instead of claiming strict perfection.

Never implement shared counters with separate **`GET` then `SET`** commands across concurrent instances; race conditions will allow overshoots or double deductions.

### 7.3. Charge on Attempt or Charge on Success?

| Strategy | Benefit | Trade-off to Address |
|---|---|---|
| **Charge immediately on receipt** | Protects before backend spends resources | 401/403/5xx requests may consume quota |
| **Charge after auth** | Attributes to verified identity | Pre-limit auth work can still be costly |
| **Charge after success** | Aligns closely with billable consumption | Failed requests still burn CPU/DB |
| **Reserve upfront, settle after** | Supports variable operation costs | Needs reconciliation, idempotency, timeouts |

In practice, **two budgets** can coexist: an attempt-based guard at edge/auth and a business quota for verified operations. Publish charging rules clearly when quotas are contractual.

## 8. Weighted-Cost Limiting: Not All Requests Are Equal

An API returning 10 items costs far less than one exporting 100,000 rows. Likewise, a GraphQL query can be tiny in bytes yet trigger deep nested operations. Counting every request as **1** can miss real cost.

### 8.1. Example Weights by Operation

| Operation | Illustrative Cost | Additional Conditions |
|---|---|---|
| `GET /health` | 1 | Approved monitors; health checks independent of complex auth |
| `GET /items?pageSize=20` | 1 | Cap max `pageSize` |
| `GET /items?pageSize=200` | 5 | Bound pagination and DB scans |
| `POST /search/complex` | 10 | Complexity budget, timeout |
| `POST /reports/export` | 25 | Queue/concurrency and export quota |
| `POST /upload` | Based on MiB or object size | Per-file, total body, and storage quotas |

These weights are **design-thinking exercises**, not standard formulas. Real costs may derive from query plans, GraphQL depth, rows returned, CPU time, external API calls, or contract tiers.

### 8.2. Budget Calculation Example

A tenant has **100 cost units/minute**; User A executes:

~~~text
20x GET /items?pageSize=20  x  1 =  20 units
 5x GET /items?pageSize=200 x  5 =  25 units
 3x POST /search/complex    x 10 =  30 units
                                   ---------
Total used =                        75 units
Remaining budget =                  25 units
~~~

If an export request costing 25 units arrives next, it can be accepted per policy; a second export immediately after would exceed the quota without refill/reconciliation. **Request count is 28**, yet consumed cost is **75 units**.

### 8.3. Complexity Caps Differ from Weighted Budgets

Even when a tenant has ample remaining quota, an extremely complex GraphQL query or SQL filter still needs **per-request maximum cost/depth/row/time caps** to protect the backend. An average-cost token bucket does not replace **hard per-operation limits**.

### 8.4. Pagination, Batching, and Streaming

- **Pagination:** cap `pageSize` so clients cannot fetch unbounded datasets in one request.
- **Batch APIs:** charge cost per item or task rather than treating a 1,000-item batch as a single request.
- **Long-running exports:** apply queue/concurrency and per-job quotas; returning HTTP 202 does not end backend cost.
- **gRPC streaming/WebSockets:** cap messages/bytes/operations per stream, connection counts, and duration; one connection can carry huge workloads.
- **Retries:** decide whether retries consume quota or are exempted under idempotency/contract rules so 429s do not trigger retry storms.

## 9. HTTP `429 Too Many Requests` and Client Behavior

### 9.1. When to Use `429`

**HTTP `429 Too Many Requests`** signals that the client sent too many requests in a given time or under active policy. It is the standard HTTP status for rate-limit rejections. **Unauthenticated** or **unauthorized** requests should still use **401/403** per their semantics, though systems may apply pre-auth rate limits to shed load.

Illustrative response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 10
Cache-Control: no-store

{"error":"rate_limit_exceeded","retry_after_seconds":10}
~~~

Here **`Retry-After: 10`** advises waiting **10 seconds** before retrying; it is not a guarantee the next attempt will succeed. `Retry-After` can also use an **HTTP-date** per HTTP semantics. With shared budgets, sliding windows, and concurrent callers, a retry at that time can still hit 429.

### 9.2. `RateLimit` Fields and API Contracts

Some products support **`RateLimit`** response fields conveying policy/budget metadata, yet field names and interpretation must follow the standard/profile **actually supported by your platform**; never mix legacy and newer header variants assuming clients interpret them accurately.

API contracts should clarify:

- Limit units (requests or cost units).
- Quota scope (user, key, tenant, route), with enough detail for proper client use without exposing internals.
- Reset or refill calculation, and when clients should retry.
- Priority of `Retry-After` and 429 handling.
- Which anti-abuse limits remain undisclosed, if any.

**Never leak raw API keys, tenant secrets, sensitive IDs, or internal defensive rule specifics** in responses. Never assume `Remaining: 0` guarantees all client requests are blocked, since multiple buckets/operations with different costs may apply.

### 9.3. Distinguishing `429`, `503`, and Other Errors

| Code or Status | Typical Semantics | Client Handling |
|---|---|---|
| **`429 Too Many Requests`** | Exceeded rate/quota policy | Honor `Retry-After`/backoff; slow down |
| **`503 Service Unavailable`** | Server temporarily unavailable/overloaded | Backoff and check safe retry eligibility |
| **`401 Unauthorized`** | Missing/invalid auth credentials per HTTP semantics | Fix/re-run auth flow; avoid infinite retries |
| **`403 Forbidden`** | Unauthorized operation | Do not alter request speed to bypass AuthZ |
| **`413 Content Too Large`** | Request body exceeds size limit | Shrink payload or use supported upload flow |
| **`408` / timeout** | Request did not complete in time | Check retry policy, idempotency, network, server |
| **gRPC `RESOURCE_EXHAUSTED`** | Quota/resource exhausted per gRPC semantics | Apply backoff/trailer handling per client library |

Never use 429 to mask arbitrary backend errors: when a quota store fails, **fail-open, fail-closed, or local fallback** must be explicitly designed and logged; the returned status depends on error type and service contract.

### 9.4. Backoff with Jitter

When many clients get rate-limited simultaneously, retrying after the exact same delay creates a **thundering herd**. Clients should:

1. Honor **`Retry-After`** when present and within deadline.
2. Use **exponential backoff with jitter** when no explicit guidance is given.
3. Enforce **max attempts**, overall timeout/deadline, and cancellation.
4. For side-effecting operations, use server-supported **idempotency keys** or deduplication.
5. Never retry 401/403 or clearly invalid payloads endlessly.

~~~text
Basic backoff example (illustrative):
  base = 1 second, cap = 30 seconds
  delay_cap_n = min(30, 2^n)
  actual_delay = random(0, delay_cap_n)  # full jitter

Clients must still obey Retry-After and their own deadlines.
~~~

This illustration is not production library code. Never try to reduce latency by **creating multiple client identities/API keys** to bypass contractual quotas.

### 9.5. When to Queue vs. Reject Immediately?

A gateway can **briefly queue** prioritized requests, provided queue size is bounded and **connections are not held open excessively**. For interactive APIs, failing fast with 429 is usually easier to control near saturation. For batch jobs, bounded queues with quotas and status tracking may fit better.

**Failing fast does not replace DDoS protection:** upstream bandwidth floods can still saturate links before HTTP gateways ever emit 429.

## 10. Local and Distributed Rate Limiting

### 10.1. When an API Runs Multiple Instances

Suppose an API gateway runs **4 instances**, each independently allowing **100 requests/min/user**. If a client distributes requests across all four instances and counters stay local, roughly **400 requests/min** could pass instead of 100/min service-wide.

~~~mermaid
flowchart TD
    C["Client / verified identity"] --> LB["Load balancer"]
    LB --> G1["Gateway A / local counter"]
    LB --> G2["Gateway B / local counter"]
    LB --> G3["Gateway C / local counter"]
    LB --> G4["Gateway D / local counter"]
    G1 -. "Do not share state automatically" .- G2
    G2 -. "Do not share state automatically" .- G3
    G3 -. "Do not share state automatically" .- G4
~~~

**Local rate limiters** are useful for close-to-source guards, high-speed protection, or fallback safety when shared stores fail. However, if the contract promises **100 requests per user cluster-wide**, you need **shared state, consistent sharding, or global budget allocation**.

### 10.2. Shared Counter Store

A common approach uses a **shared store** or **global rate-limit service**. Logical state for a token bucket might look like:

~~~text
Key:
  env=prod, service=orders,
  policy=v3, tenant=tenant-42,
  scope=GET:/api/orders

State:
  tokens=23.5
  last_refill_time=...
  capacity=100
  refill_rate=2/s
  ttl=...
~~~

This is an illustrative data model, not a canonical Redis schema. **Versioning/namespacing** avoids counter collisions during policy updates, while requiring careful TTL, migration, and memory-growth management.

### 10.3. Atomicity and Race Conditions

Two gateways can handle the same user **concurrently**. If both read the final remaining token and write back separately, both requests pass and exceed the limit.

Proper implementations update state **atomically** per key or key group, such as atomic scripts/transactions supported by the datastore.

**Pseudocode for an atomic token bucket operation:**

~~~text
function check_and_consume(key, now, cost, capacity, refill_rate):
    state = atomic_store.read(key)
    if state does not exist:
        tokens = capacity
        last_time = now
    else:
        elapsed = max(0, now - state.last_time)
        tokens = min(capacity, state.tokens + elapsed * refill_rate)
        last_time = now

    if cost > capacity:
        atomic_store.set(key, tokens, last_time, ttl)
        return REJECT_HARD_COST_LIMIT

    if tokens < cost:
        # refill_rate must be > 0 or handled separately.
        wait_seconds = (cost - tokens) / refill_rate
        atomic_store.set(key, tokens, last_time, ttl)
        return REJECT(wait_seconds)

    tokens = tokens - cost
    atomic_store.set(key, tokens, last_time, ttl)
    return ALLOW
~~~

This is **pseudocode**, not production software. Real implementations must handle **`refill_rate=0`, invalid timestamps, overflow, TTLs, policy versioning, multi-key atomicity, and connection errors**. Time must come from a source consistent with state updates; never trust client-submitted timestamps.

### 10.4. Redis and TTLs

When using Redis or a shared key/value store:

- Use **atomic** operations to check and update budgets.
- Set **sensible TTLs** to evict idle buckets.
- Watch **hot keys** (global/tenant), latency, memory, evictions, and command errors.
- With sharding/clusters, respect limits of **atomic multi-key operations**; keys on different shards do not automatically share transactions.
- Never use raw API tokens or sensitive emails as key names or metric labels.
- Have a failover plan and verify behavior when the store is unavailable.

**A single central Redis instance does not guarantee high availability.** If invoked on every request, an outage there becomes a full API outage.

### 10.5. Multi-Region Quotas

Multi-region systems may choose:

1. **Regional budgets:** each region allocates a slice of quota; avoids cross-region latency, though one region may reject while another still has headroom.
2. **Global shared budget:** regions coordinate a unified pool; closer to strict global contracts, at the cost of cross-region latency and infrastructure coupling.
3. **Budget leasing:** pre-allocates batches of tokens/quota to regions and reconciles periodically; boosts availability with possible temporary overshoots/underutilization.

For instance, a **1,000 units/min** global quota split **600 for Region A, 400 for Region B** could reject in A after 600 even though B only used 50 (650 total). Shifting unused quota requires safe reallocation mechanisms.

### 10.6. Fail-Open, Fail-Closed, and Local Fallback

When the shared limiter is unavailable:

| Approach | Behavior | Trade-off |
|---|---|---|
| **Fail-open** | Temporarily allow without quota check | Preserves availability; increases abuse and cost risk |
| **Fail-closed** | Temporarily reject when budget cannot be verified | Protects sensitive operations; outage risk |
| **Local fallback** | Enforce per-gateway local limits | Preserves a guard layer, though strict global quota may be exceeded |
| **Degraded mode** | Allow priority ops only, cut quotas, or defer jobs | Balances availability/resources; requires clear policy |

Never apply one failure policy to every route: **public GETs**, **paid OTP sends**, **payments**, and **admin actions** carry different risks. If a store error causes rejection, **it is not because the client exceeded its quota**; reflect that accurately in telemetry and API contracts.

### 10.7. Clock Skew and Counter Consistency

Limiters can miscalculate when:

- Gateway/region clocks drift or client timestamps are trusted.
- Counter replication lags, race conditions hit, or store failovers lose state.
- Cache evictions recreate buckets at full capacity.
- Capacity/refill policies change before old bucket TTLs expire.
- Timed-out retries double-charge already-deducted quota.

Pick a controlled time source, bound drift, version policy changes, and track **`counter reset`, `partial reservation`, and `duplicate charge`** events for transparent operations.

## 11. Nginx Example: IP-Based Rate Limiting at Reverse Proxy

The Nginx HTTP module provides **`limit_req_zone`** to declare a shared memory zone, key, and rate, plus **`limit_req`** to apply the policy in supported contexts. The example below illustrates **IP-based limiting on one Nginx deployment**—not verified-identity per-user/tenant limiting.

### 11.1. Lab Configuration

~~~nginx
# Example for nginx.conf inside http context.
# Lab backend runs on loopback 127.0.0.1:8080.
http {
    upstream lab_api {
        server 127.0.0.1:8080;
    }

    # One bucket per source address identified by Nginx.
    limit_req_zone $binary_remote_addr zone=api_per_ip:10m rate=10r/s;

    server {
        listen 127.0.0.1:8088;
        server_name api.lab.example;

        # By default limit_req uses 503; illustrating override to 429.
        limit_req_status 429;

        location /api/ {
            limit_req zone=api_per_ip burst=20 nodelay;
            proxy_pass http://lab_api;
        }
    }
}
~~~

**Explanation:**

- **`$binary_remote_addr`** is the peer address per Nginx semantics. Behind a CDN/LB, this may be the upstream proxy's IP rather than the end client's.
- **`zone=api_per_ip:10m`** names and sizes the shared memory state—**not a 10 MiB request body limit**.
- **`rate=10r/s`** is the processing/admission rate under the module's leaky-bucket algorithm—not a fixed window allowing "10 requests at the start of every second."
- **`burst=20 nodelay`** allows bursts above the base rate to be served without artificial delay within the configured burst slot; exceeding it can trigger rejection.
- **`limit_req_status 429`** changes the module's rejection HTTP status in the active context.

Do not treat this as production configuration. It lacks **TLS, verified identity, login endpoint protections, distributed observability, AuthZ, WAF, header handling, and high availability**.

### 11.2. Nginx Behind a CDN and XFF Risks

If a CDN routes all traffic through a handful of edge IPs, limiting on `remote_addr` lumps customers into shared buckets. You can configure the **real IP module** to extract client IPs from trusted ingress metadata, but only when:

1. An exact list of **trusted proxy addresses/networks** is configured.
2. The edge strips/overwrites client-sent source headers and manages the chain properly.
3. Backends cannot be reached directly via paths bypassing the CDN.
4. Every proxy hop handles IPv4/IPv6 consistently.

**Unsafe example — do not deploy:**

~~~nginx
# X-Forwarded-For can be chosen arbitrarily by clients if unnormalized.
# Never use raw headers as security identity.
limit_req_zone $http_x_forwarded_for zone=unsafe:10m rate=10r/s;
~~~

If a client varies the header on each request, the system can create thousands of buckets or evade source limits. The issue is not XFF itself, but **trusting data from outside the protection boundary**.

### 11.3. Local Nginx Limits Differ from Global Limits

Shared memory zones generally share state across **workers on a single Nginx instance**, without syncing across multiple gateway hosts. With three ingress replicas, identical rules on three machines **do not equal** a strict global quota.

To enforce limits by **authenticated user/client/tenant** with shared state, use an appropriate **API gateway/auth middleware/global limiter**. Never take a raw user ID sent by an Internet client as the key in `limit_req_zone`.

### 11.4. Validation Before Rollout

In a lab with Nginx and read permissions:

~~~bash
# Validates syntax and config references only.
nginx -t
~~~

**`nginx -t` succeeding does not prove rate limits work as intended.** Send controlled test requests, check statuses/logs, verify location matching, local load, real proxy paths, reload state, and multi-replica behavior.

## 12. Sample Policy for a Multi-Tenant API

Values below are **practice figures**, not fixed production recommendations.

| Route / Operation | Primary Key | Illustrative Budget | Additional Controls |
|---|---|---|---|
| **`GET /public/catalog`** | Verified client IP pre-auth | 120 requests/min/IP | Global edge, caching, response-size limit |
| **`POST /auth/login`** | IP/source + requested account | 10 attempts/min/source plus account guard | Anti-enumeration, MFA, spraying detection |
| **`POST /auth/send-otp`** | Account/session per policy | 3 sends/10 min/account | SMS cost guard, anti-abuse, safe recovery |
| **`GET /api/products`** | Verified user + tenant | 100 requests/min/user | Tenant aggregate and pagination |
| **`POST /api/orders`** | User + tenant + operation | 30 operations/min/user | AuthZ, idempotency, transaction safety |
| **`POST /api/search`** | Tenant + weighted cost | 500 units/min/tenant | Query depth/rows/timeout caps |
| **`POST /api/reports/export`** | Tenant + user | 2 concurrent jobs/user | Queue, job timeout, quota |
| **Service-to-service inventory API** | Verified workload identity | Per service contract | mTLS, retry budget, safety cap |

### 12.1. Login and Account Lockout Abuse Risk

If a policy **hard-locks an account after 5 failures** while anyone can submit any username, malicious actors can intentionally lock out legitimate users. Rate limiting protects auth, yet crude designs create **per-account denial of service**.

Consider:

1. Limiting by source and detecting **multi-account** password spraying patterns.
2. Progressive delays or **risk-based challenges** via the IdP instead of unconditional hard lockouts.
3. Avoiding leaking account existence via error codes or response timings.
4. Checking MFA status, client/device, and login context.
5. Providing safe account-recovery paths if legitimate users get blocked.

Unauthenticated per-account limits must apply **canonical input normalization and case folding per identity policy** to avoid creating duplicate buckets for one account or letting clients pick arbitrary keys.

### 12.2. API Key Rotation Must Not Multiply Quotas

When a client rotates an API key, the per-key bucket may start fresh. To enforce total integration budgets, the **client/tenant budget** must span both old and new keys during rotation overlap. Key rotation is good hygiene, not a loophole for extra contractual quota.

### 12.3. Route Canonicalization

An API may be reachable via variants:

~~~text
/api/v1/orders
/api/v2/orders
/API/v1/orders
/api/v1/orders/
/api/v1/orders?limit=1000
~~~

Never assume these URLs always match or differ. Proxies, frameworks, and backends can handle **case, trailing slashes, percent-encoding, query strings, and rewrites** differently. Key limits by **server-determined `route_id` / `operation_id` after trusted canonicalization**, rather than raw client-supplied URLs that can explode bucket cardinality or bypass rules.

### 12.4. Global Safety Guards and Premium Tiers

Enterprise tenants may purchase higher rates/quotas, yet still require **global safety guards, concurrency caps, request cost caps, and backend overload protection**. Paying more should never let a leaked token consume unbounded CPU/DB or disrupt other tenants.

## 13. Threat Modeling: API Abuse and Rate-Limit Evasion

### 13.1. Scenarios to Defend Against

| Scenario | Why Simple Limiters Fall Short | Additional Controls |
|---|---|---|
| **Brute force** against one account | Attacker rotates source IPs | Per-account counters/risk policies alongside source guards |
| **Password spraying** across many accounts | Per-account thresholds rarely trigger | Source analytics, timing patterns, cross-account, global auth budget |
| **Distributed credential stuffing** | Many IPs/ASNs/devices participate | Bot/risk signals, MFA, identity-aware detection, upstream defenses |
| **Token/API key rotation to evade caps** | Each new key starts a fresh bucket | Verified client/tenant parent budgets |
| **XFF spoofing** | Client supplies fake source headers | Trusted proxy chains and ingress normalization |
| **IPv6 source rotation** | Each `/128` gets its own bucket | Architecture-fit prefix grouping and identity budgets |
| **Path encoding/case bypass** | Raw URL differs while backend hits same operation | Canonical route IDs and policies across all variants |
| **Bypassing CDN via origin IP** | Limiters exist only at the edge | Origin ACLs/private links, gateway enforcement, IPv6 |
| **API batch amplification** | One request performs hundreds of actions | Weighted operation cost, batch/field count caps |
| **GraphQL deep queries** | Small body yet massive CPU/DB cost | Complexity/depth/timeout caps |
| **Retry storms** | Clients retry simultaneously on 429/503 | `Retry-After`, jitter, retry budgets, circuit breakers |
| **Shared NAT false positives** | Many users share one IP | Post-auth identity limits, sensible edge budgets |
| **WebSocket/gRPC streaming abuse** | One connection carries many messages | Per-message/cost limits, concurrent stream and duration caps |
| **High-cardinality bucket exhaustion** | Clients send endless self-asserted keys | Verified/normalized keys, key TTLs, bucket and memory caps |

**No single algorithm stops every bot.** Token buckets, source limits, and WAFs curb common abuse, yet distributed actors can still use multiple valid identities or stay under individual bucket thresholds. Combine **behavioral analytics, identity, authorization, upstream mitigation, and observability**.

### 13.2. Evasion via Fake API Keys/Identities

An API accepting header keys should distinguish:

- **Raw API key:** secret proving authorization—never use as a metric label or error response.
- **API key ID:** identifier looked up from the key record post-verification; safe as a limiter key.
- **Client application ID:** application identity mapped from key/token and auth policy.
- **Tenant ID:** owning organization confirmed by a trusted system.

If a frontend sends a tenant ID without the gateway checking ownership against the verified principal, attackers can **shift requests into another tenant's bucket** or spawn infinite buckets. **Limiter subjects must come from authorization/identity mapping**, never arbitrary parameters.

### 13.3. Denial of Wallet and Weaponized Quotas

APIs billed per request or operation can be abused to inflate costs (e.g., sending OTP/SMS, paid data lookups, AI model calls, report generation). Rate limits and quotas must track **true cost**, separate unauthenticated attempts from billable operations, and enforce immutable account/tenant budgets.

Conversely, attackers can **intentionally drain someone else's quota** if tenant tokens are deducted solely from self-asserted tenant IDs pre-auth. Enforce identity binding so unauthorized failures never burn a victim's quota.

### 13.4. Security Limits vs. DDoS Defense Scope

- **Volumetric DDoS:** can saturate links to the origin before proxies ever emit 429; requires upstream/CDN/ISP mitigation.
- **L7 high-rate abuse:** controllable via edge/WAF/API rate limits and authentication.
- **Low-and-slow:** may stay below RPS caps; requires timeouts, connection/stream caps, and resource monitoring.
- **Expensive requests:** low RPS yet high cost; requires backend cost/concurrency budgets.

Strong strategies combine **network protection with application-aware limits**, tracking impact on legitimate clients.

## 14. Observability: Knowing Whether Limiters Protect or Misblock

### 14.1. Recommended Log Fields

A normalized rate-limit event can include:

| Field | Purpose | Security Note |
|---|---|---|
| `event_time_utc`, `service`, `environment`, `region` | Identify timing and scope | Synchronize clocks |
| `request_id` / `trace_id` | Correlate proxy, gateway, backend | Never treat request IDs as proof of identity |
| `route_id` / `operation_id` | Identify restricted function group | Avoid logging raw paths with unnecessary PII |
| `authenticated_principal_type` | `user`, `service`, `api_key`, `tenant` | Never expose raw tokens |
| `limiter_key_type` | `IP` / `user` / `client` / `tenant` / `operation` | Hash/pseudonymize key values if needed |
| `policy_id`, `policy_version` | Identify active threshold | Protect policy modification rights |
| `algorithm`, `cost`, `capacity`, `available_budget` | Explain decision | Avoid exposing full internals to clients |
| `decision`, `reject_reason`, `status` | `ALLOW`/`REJECT`/`DELAY`/fallback | Distinguish store errors from real exhaustion |
| `upstream_request_status` | Whether request reached backend | Avoid misattributing HTTP 429 origin |
| `verified_client_ip` / proxy context | Troubleshoot source IP trust | IPs may be personal data |
| `store_latency` / `fallback_mode` | Diagnose limiter outages | Monitor hot keys and regions |

**Never log `Authorization` headers, cookies, raw API keys, OTPs, passwords, or full request bodies** in rate-limiting logs. IP, session, and user fields may constitute personal data requiring retention, auditing, and access controls.

### 14.2. Illustrative Log Example

~~~json
{
  "event_time_utc": "2026-11-28T10:00:00Z",
  "service": "orders-api-lab",
  "region": "lab-a",
  "request_id": "req-lab-0042",
  "route_id": "POST:orders",
  "limiter_key_type": "verified_user",
  "subject_ref": "anon-user-07",
  "policy_id": "order-write-v3",
  "algorithm": "token_bucket",
  "request_cost": 1,
  "decision": "REJECT",
  "reject_reason": "budget_exhausted",
  "http_status": 429,
  "retry_after_seconds": 4,
  "limiter_store": "shared",
  "upstream_forwarded": false
}
~~~

This is a **synthetic log**, not a specific vendor schema. User identity is anonymized, with no API secrets or tokens.

### 14.3. Metrics to Monitor

| Metric | Purpose | Pitfalls to Avoid |
|---|---|---|
| **Allow/deny counts by policy/route** | Track limit impact | Do not treat every deny as an attack |
| **429 rate and top affected routes** | Spot misconfigured policies or client abuse | Distinguish which layer emitted 429 |
| **Budget utilization / reject reason** | Identify exhausted buckets | Never mix budgets with different units |
| **p50/p95/p99 limiter lookup latency** | Monitor middleware overhead | Slow limiters slow the whole API |
| **Limiter store errors/fallbacks** | Detect fail-open/closed transitions | Never equate store errors with quota exhaustion |
| **Counter keys and memory usage** | Spot high cardinality/evictions | Never emit per-user-ID metric labels |
| **Retry traffic/attempt amplification** | Measure retry storms | Separate retries from fresh operations |
| **Authenticated active identities / NAT context** | Analyze fairness | IP does not equal user |
| **Backend saturation: CPU/DB pool/queue/5xx** | Verify limiter actually relieves load | Fewer 429s does not mean healthy backend |
| **Appeals/tickets/FP vs. verified abuse** | Assess policy quality | Require ground truth, not dashboard guesses |

**High-cardinality metrics:** never add a separate metric label per **user/IP/token** long term. That explodes time-series storage costs and memory; use aggregates, controlled searchable logs, or sampling where appropriate.

### 14.4. False Positives and False Negatives

An operational **false positive (FP)** here means a request was throttled even though the behavior is verified legitimate and within intended demand/policy. A **false negative (FN)** means behavior intended to be curbed under the threat model bypassed controls due to missing routes, keys, counters, or coverage.

| Situation | Error Type | Remediation |
|---|---|---|
| 50 employees behind NAT blocked despite light individual use | FP | Post-auth user limits and NAT-aware edge budgets |
| Each API key gets a fresh quota; client spawns many keys | FN | Parent budget by verified client/tenant |
| Rotating IPv6 `/128` addresses bypass source cap | FN | Appropriate IPv6 prefix policy and identity controls |
| Auth service outage triggers mass login failures | FP if misalerted as bots | Correlate IdP outage/reason codes |
| New `/api/v2` route missing limiter attachment | FN | Policy-as-code and route coverage tests |
| Client sends huge batch costing only 1 token | FN | Weighted costs and batch caps |
| Legitimate large upload fails low body cap | Not a rate-limit FP directly | Tune size limits per separate contract |

**A `429` is not automatically a false positive** if contractual limits are published and the client genuinely exceeded them—even if the user dislikes being blocked. Evaluating FPs requires **defined criteria and ground truth**.

## 15. Phased Rollout and Change Governance

### Step 1 — Identify Resources and Use Cases

Catalog public APIs, login/MFA, expensive endpoints, internal services, service accounts, and tenants with SLAs. Identify route/operation owners, backend capacity, and client behavior assumptions.

### Step 2 — Establish Trustworthy Identities

Verify TLS termination, trusted proxy chains, JWT/API key/mTLS authentication, tenant mappings, and permissions. Never key counters off unverified headers or account strings.

### Step 3 — Choose Keys, Scope, and Algorithms

Define **key hierarchies**, algorithms, refill/windows, bursts, costs, concurrency, regional/global scopes, and handling of unauthenticated/unknown identities.

### Step 4 — Size Quotas/Budgets from Data

Measure legitimate load, traffic patterns, peaks, NAT distribution, and rare-but-critical operations. Cross-check backend concurrency, DB pools, downstream limits, and contract terms. Never pick numbers blindly just because an example used them.

### Step 5 — Run Observation Mode

Where supported, enable **shadow mode / log-only**, recording requests that **would have been limited** without rejecting them, to measure false positives. Cap logging overhead so observation does not unduly raise latency.

### Step 6 — Test and Roll Out

Run boundary tests per algorithm, login/tenant/API key, NAT/IPv6, concurrency, global store outage, multi-gateway, and route bypass scenarios. Enforce via planned canary or traffic slices while monitoring **429s, 5xx, latency, retry storms, and support tickets**.

### Step 7 — Conditional Rollback

Keep prior policy versions, approved thresholds, ways to disable an individual rule while preserving **global safety guards**, and alerts on store failures. **Never disable all limiters** to restore one route when you can narrow scope and maintain baseline protection.

### Step 8 — Periodic Reviews

Whenever adding routes, changing tiers, scaling replicas, swapping CDNs, or changing IPv6/regions, re-run route coverage tests. Expire stale exceptions, watch for identity spoofing, and fix client retry loops when spotted.

## 16. Lab Practice: Checking IP- and Identity-Based Limits

**Scope:** use only an API gateway/service in a lab or authorized environment. Never send large bursts, test password guessing on real accounts, or probe public service limits you are not authorized to assess.

### 16.1. Exercise A — Paper Simulation of a Token Bucket

Assume a bucket with:

~~~text
Capacity:          5 tokens
Refill rate:       1 token / second
Request cost:      1 token
Initial tokens:    5
Time origin:       t = 0 seconds
~~~

| Time | Requests | Tokens Before | Outcome | Tokens After |
|---|---|---|---|---|
| `t = 0` | 3 near-simultaneous requests | 5 | 3 allowed | 2 |
| `t = 0` | 3 more requests | 2 | 2 allowed, 1 rejected | 0 |
| `t = 2` | 1 request | 2 (refilled 2) | 1 allowed | 1 |
| `t = 2` | 2 more requests | 1 | 1 allowed, 1 rejected | 0 |
| `t = 6` | 5 near-simultaneous requests | 4 (refilled 4) | 4 allowed, 1 rejected | 0 |

**Explanation:** at `t=6`, with no traffic since `t=2`, the bucket refills 4 tokens; since `capacity=5` and prior balance was `0`, available tokens equal `4`. There is no "reset every second." If request cost exceeds `1`, recalculate according to token cost.

### 16.2. Exercise B — Fixed Window and Burst Boundary

Limit **5 requests/10 seconds** on fixed windows `[0,10)`, `[10,20)`:

~~~text
t =  9.90s: 5 requests -> allow (5 used in first window)
t = 10.01s: 5 requests -> allow (new window)

Total 10 requests in ~0.11 seconds,
even though config reads 5 requests per 10 seconds.
~~~

**Takeaway:** if an endpoint is sensitive to short bursts, pure fixed windows may fall short. Consider token buckets, sliding windows, or concurrency/in-flight guards.

### 16.3. Exercise C — Identity-Based Limit Model

Suppose two users **A** and **B** share a single office public IP:

~~~text
Shared IP: 198.51.100.50 (documentation example)
Per-IP edge budget:      50 requests/minute
Per-user budget A:       20 requests/minute
Per-user budget B:       20 requests/minute
Tenant shared budget:   100 requests/minute
~~~

Within one minute, A sends **18 requests** and B sends **17 requests**: total **35**, hitting neither the `per-IP=50` cap nor individual user budgets. If A sends **5 more**, User A's limit can reject **3 requests** even though edge IP room remains. Conversely, if 100 people share that IP, the **per-IP budget of 50** can block valid users even before individual budgets expire. This demonstrates how **independent limits interact**.

Address **`198.51.100.50`** is reserved for documentation (RFC 5737), not a live external endpoint.

### 16.4. Exercise D — Testing Nginx on Loopback

In a lab Nginx configured for the **proper route**, you can set a very low test rate:

~~~nginx
# Low-threshold test variant of Section 11 example.
# Place in http block; do not copy blindly to production.
limit_req_zone $binary_remote_addr zone=lab_very_small:1m rate=1r/s;

# Place in authorized server/location.
limit_req_status 429;
limit_req zone=lab_very_small burst=1 nodelay;
~~~

After the **lab operator** configures and reloads safely, run a tiny loopback check:

~~~bash
# Maximum 5 sequential requests in lab; never run against the Internet.
for i in 1 2 3 4 5; do
  curl --silent --output /dev/null \
       --write-out "request=$i http=%{http_code}\n" \
       --max-time 3 \
       http://127.0.0.1:8088/api/ping
done
~~~

Observed statuses depend on real timing between commands, upstream routing, and other policies; **never expect a rigid 200/429 sequence**. Cross-check access/error logs and avoid misreading a backend 404/401 as a limiter fault. Sending just **5 requests** to loopback suits a quick sanity check—not stress testing or throughput measurement.

### 16.5. A Test Matrix Matters More Than One Script

| Test Case | Lab Simulation | Expected |
|---|---|---|
| Below limit | Valid requests within budget | Not rejected by limiter |
| At threshold | Consume full budget without exceeding | Matches chosen algorithm semantics |
| Over threshold | Add 1 valid-cost request | 429/reject per policy |
| Refill/window reset | Wait exact interval and retry | Budget replenishes as designed |
| Two users behind NAT | A and B with distinct user identities, same outer IP | Independent per-user budgets; edge budget still shared |
| One user, multiple API keys | Two keys under same client/tenant | Parent budget cannot be bypassed |
| Spoofed IP/User header | Send untrusted metadata via lab ingress | Does not alter verified limiter key |
| Rotating IPv6 addresses | Two authorized lab IPv6 sources | Grouping/identity policy applied accurately |
| Two gateway replicas | Same user sends requests across both | Global limit matches declared mode |
| IdP or limiter store failure | Simulate dependency failure in lab | Fail policy/fallback and telemetry accurate |
| New route or rewrite | Same operation via alternate path | No URL-variant bypass |
| GraphQL/batch | One request containing many operations | Cost charged per content/operation |
| Concurrent jobs | Multiple authorized light export jobs | Active job concurrency capped |
| Retry after 429 | Client honors `Retry-After` and jitter | No retry storm or infinite loop |
| gRPC/WebSocket | Multiple messages on one lab connection | Rate/cost per message or operation enforced |

### 16.6. Testing IP vs. Identity Separation

Simple synthetic scenario tests:

1. Two authenticated sessions with different user IDs behind the same NAT IP. Confirm the limiter separates **user identities** while still sharing the edge IP budget if reached.
2. One user with two API keys under the same **verified tenant**. Verify the shared tenant budget caps combined usage.
3. Unauthenticated request carrying **`X-User-ID: admin`**. Verify it **neither receives admin quota** nor exhausts the admin's quota.
4. Switch source IP in a network simulator or two valid lab clients. Verify the identity limit does not reset while the user stays the same.
5. Present an invalidated token: the gateway must **never extract claims from invalid tokens** as verified identities.

You do not need Internet attacks or massive traffic floods to prove keying logic. **Identity fixtures and logs** expose policy drift safely without harming real users.

## 17. Troubleshooting Rate-Limiting Incidents

~~~mermaid
flowchart TD
    A["Client reports 429 or slow API"] --> B{"Identify status-emitting layer"}
    B --> C["CDN/WAF, proxy, gateway, or backend?"]
    C --> D{"Which policy/bucket decided?"}
    D --> E["Inspect verified key: IP, user, client, tenant"]
    E --> F{"Did client genuinely exceed budget?"}
    F -->|Yes| G["Inspect traffic/retries/bursts, contract quota"]
    F -->|No or unsure| H["Check NAT, headers, routes, store, resets, replicas"]
    G --> I["Tune client behavior or policy with owner"]
    H --> I
    I --> J["Retest allow/deny + latency + backend health"]
~~~

### 17.1. One IP Gets 429 Despite Light Individual Usage

**Possibilities:** many users share NAT, or the API gateway keys off the CDN IP. Inspect **remote peer, verified client IP, trusted proxies**, users per source, and routes. The fix is not removing rate limits, but **sizing edge budgets appropriately and using post-auth verified identities**.

### 17.2. One User Exceeds Quota Across Multiple Nodes

**Possibilities:** local counters without shared state, sticky-session gaps skewing counts, or retries double-deducting quota. Inspect **gateway instance, request IDs, store keys, policy version, and atomicity**.

### 17.3. Account Receives 429 Despite Sending Few Requests

**Possibilities:** shared API key/tenant, a background app retrying, shared user sessions, **weighted cost** accounting rather than raw request counts, or a malicious actor holding a valid token.

**Checks:** cost breakdown, source/device, linked keys, app logs, active permissions, and timing. Never accuse a user solely from rising counters.

### 17.4. Client Keeps Getting 429 Even After Waiting

**Possibilities:** multiple buckets (IP, user, tenant, global) where the client sees only one; `Retry-After` reflects only one bucket; other callers consume the shared budget; or store failures prevent refills.

**Checks:** policy ID, all applicable budgets, `Retry-After` math, remaining/reset semantics, clock drift, and request cost. **`Retry-After` is advisory guidance**, never a guarantee the exact next second will succeed.

### 17.5. Scaling Replicas Unexpectedly Raises Allowed Quota

**Possibilities:** per-instance local limiters. Scaling from 2 to 5 gateways multiplies total allowance if clients load-balance across nodes. Decide **strict global vs. local safety** and configure shared-state or allocated budgets accordingly.

### 17.6. 429s Spike Immediately After a Deploy

**Possibilities:** tighter new policy threshold, changed route mappings, store key namespace change resetting state, recalculated batch costs, config skew on one node, or a newly deployed client retry loop.

**Actions:** correlate **policy version, deploy timestamp, per-route metrics, and backend health**. Consider rolling back the specific affected rule rather than disabling all protection.

### 17.7. Backend Overloaded Despite Limiters Reporting Healthy Allows

**Possibilities:** CPU/DB-heavy requests, high connection concurrency, long queues, cache misses, downstream quotas, large payloads, or DDoS bypassing limiters.

**Actions:** review **per-operation cost caps, concurrency, body size, timeouts, caching, WAF/edge, and backend capacity**. An RPS cap never replaces capacity planning.

### 17.8. 429s Vanish After Store Failure

**Possibilities:** the limiter failed open. That may be intentional for availability, yet requires **fallbacks, metrics, and alerts**. Never assume traffic "returned to normal" while the counter store is down.

### 17.9. API Returns 503 When Limited by Nginx

**Possibilities:** Nginx's `limit_req` module defaults to **503** unless overridden. When the API requires 429, configure **`limit_req_status 429`** in supported contexts and retest.

**Never assume every 503 is rate limiting:** 503 can also signal upstream outages, maintenance, or backend saturation.

## 18. Synthesis Scenario: Multi-Tenant API and Collateral Blocking

**Context:** an enterprise serves three groups:

- **Anonymous guests** browsing a public catalog.
- **Authenticated employees** using an order-management portal.
- **Partner apps** calling APIs with verified tenant API keys.

Infrastructure: **CDN/WAF → Nginx reverse proxy → API gateway/IdP → two backend instances → Redis/DB**.

Initial policy:

~~~text
CDN:
  50 requests/minute per observed IP

Nginx:
  100 requests/minute per remote_addr

API gateway:
  60 requests/minute per API key

No tenant-level aggregate budget
No explicit concurrency cap for report exports
~~~

### 18.1. Observed Events

1. A partner office with **80 users behind one public IP** starts receiving 429s even though each person sends only a few queries.
2. An integration continuously rotates API keys and appears to evade per-key caps.
3. Endpoint **`/reports/export`** receives only 20 requests/minute yet repeatedly overloads the backend with concurrent heavy jobs.
4. Scaling Nginx from 2 to 4 nodes unexpectedly increases accepted traffic.
5. Some requests sent directly to the origin hostname bypassing the CDN still hit the backend.

### 18.2. Root-Cause Analysis

| Observation | Analysis | Resolution |
|---|---|---|
| Multiple users sharing IP blocked | Edge per-IP cap too tight for NAT | Tune source guard; add verified identity budgets |
| API key rotation raises allowance | Per-key limits lack parent tenant/client cap | Add tenant aggregate and verified app identity |
| Report export overloads backend | RPS fails to measure active job cost | Concurrency, queue, and per-job cost quotas |
| Scaling nodes increases allowance | Independent local counters | Shared/global limiter or consistent budget allocation |
| Origin bypasses CDN | Edge-only enforcement leaves alternate paths open | Origin ACLs/private links and gateway enforcement |

### 18.3. Improved Architecture Policy

1. **CDN/WAF** enforces coarse burst guards by trusted source and infrastructure signals—never treating IP as the sole business identity.
2. **Nginx** keeps local safety guards using client IPs properly resolved via the trusted proxy chain.
3. **Gateway** verifies tokens/keys, extracts trusted user/client/tenant IDs, and uses shared counters.
4. **Service** caps cost, concurrent export jobs, batch sizes, and DB query complexity.
5. **Redis/store** uses atomic ops, clear HA/fallbacks, avoids raw secrets, and bounds key growth.
6. **Observability** records request IDs, policy IDs, reject reasons, 429-emitting layers, and customer impact.
7. **Network firewall** blocks direct origin access across IPv4/IPv6 and secondary routes.

### 18.4. Expected Acceptance Outcomes

- Two users behind the same NAT receive **independent post-auth per-user budgets**, while the edge guard caps overall load sensibly.
- Multiple API keys within one tenant **do not expand the aggregate tenant budget**.
- Adding replicas **does not inflate strict global quotas**.
- Heavy report jobs are bounded by **concurrency/cost**, even at low RPS.
- Clients handle 429 via **`Retry-After`/backoff** without retry storms.
- Store outages trigger planned fallback behavior with clear telemetry.
- Every ingress path is tested with zero policy bypasses.

## 19. Self-Check Questions and Suggested Answers

**1. Why shouldn't an API limit strictly by source IP once users are authenticated?**

Because one IP can represent many users behind NAT/CGNAT, and one user can change IPs. IP works as a coarse pre-auth signal, whereas **verified user/client/tenant** provides fairer business quotas.

**2. Can client-sent `X-User-ID` be used as a limiter key?**

No, unless verified and bound by a trusted gateway. Unverified client headers can be spoofed to evade caps or starve other users.

**3. Does an OAuth `client_id` always prove an app authenticated itself?**

No. That depends on the flow and client authentication method. Use identity **verified by the authorization server/gateway per appropriate profile**, never trusting self-asserted `client_id` strings.

**4. When one user holds two API keys, why add a parent tenant budget?**

So rotating or adding keys cannot multiply total consumption; per-key limits govern specific apps/tokens, while **tenant limits** enforce total budgets.

**5. Can a fixed window of 100 requests/min allow 200 requests in a very short span?**

Yes. If requests cluster right on either side of a window boundary, two adjacent windows can allow nearly 200 requests in seconds.

**6. Does a token bucket with capacity=20 and refill=5/s allow at most exactly 5 requests per second?**

No. Clients can burst up to accumulated tokens; over time, refill rate governs the sustained average rate.

**7. Why does Redis `GET` then `SET` break quotas under concurrent gateways?**

Because of race conditions: multiple workers read the same value and overwrite each other. Use **atomic** operations tailored to the algorithm.

**8. Why can adding API gateway replicas unexpectedly raise allowed quotas?**

Each replica holds an **independent local counter**, making the cluster limit the sum of local limits when clients spread across nodes.

**9. Can a tiny GraphQL query in bytes overload a system despite staying below requests/minute?**

Yes. Queries can have excessive **depth/complexity** or trigger many database calls. Enforce complexity and per-operation cost caps.

**10. Why shouldn't 403 be returned for every rate-limit rejection?**

403 indicates access permission failure; **`429`** accurately signals excess requests under policy. Distinguishing them tells clients to back off rather than seek new permissions.

**11. Does `Retry-After: 5` guarantee a retry in 5 seconds will succeed?**

No. It is a wait hint; other requests or overlapping budgets may still exhaust capacity.

**12. Why should API key rotation preserve the existing tenant quota?**

Because rotation replaces secrets to improve security, not to grant a fresh consumption budget.

**13. Can rate limiting stop volumetric DDoS saturating an ISP link?**

Not on its own. Once traffic chokes the uplink before reaching the API gateway, **upstream/CDN/ISP** mitigation is required.

**14. When a Redis limiter fails, must systems always fail-open?**

No. Policy depends on route sensitivity, backend capacity, business impact, and fallbacks. Test **fail-open/fail-closed/local fallback** and log accurately.

**15. Why don't CDN 429s appear in backend logs?**

Because requests were stopped at the edge and never forwarded to the backend. Correlate logs across **every hop** via correlation IDs.

**16. Is counting one export request taking 30s of CPU as 1 token sufficient to protect the backend?**

No. Add **weighted costs**, concurrency/queue limits, timeouts, and resource budgets.

**17. Is an IPv6 `/128` a stable single-user identifier?**

No. Privacy addressing and prefix shifts map many addresses to one device/user, while shared prefixes can host many users. Use appropriate grouping and verified identities.

**18. If a legitimate user gets 429 under published quotas, is it always a false positive?**

No. Define FP criteria against contracts and business expectations. Truly exceeding a quota is correct enforcement; raising quotas is a capacity/product policy decision.

## 20. Misconceptions to Avoid

| Misconception | Correct Understanding |
|---|---|
| "Rate limits and bandwidth limits are the same." | One meters requests/cost over time; the other caps data transfer rate. |
| "Limiting by IP equals limiting by user." | NAT/CGNAT, proxies, and IP rotation decouple them. |
| "`X-Forwarded-For` is always the real IP." | Trust source metadata only through configured, protected proxy chains. |
| "User ID in a header is verified identity." | Requires authentication and binding at gateway/auth service. |
| "Decoding `sub` from a JWT is enough." | Must verify signature, issuer, audience, lifetime, and policy. |
| "OAuth `client_id` is always a secret." | Some OAuth flows use public client IDs that do not prove self-authentication. |
| "One quota per API key is fair to tenants." | Spawning keys multiplies allowances without a parent budget. |
| "Fixed window 100/min guarantees ≤100 in any 60s span." | Boundary bursts can allow nearly 200 in a short interval. |
| "Token bucket capacity=20 means 20 req/s." | Capacity caps accumulated burst; refill governs sustained rate. |
| "Nginx `limit_req_zone` syncs across servers automatically." | Standard shared memory zones do not sync across instances. |
| "Redis `GET` then `SET` works fine for limiters." | Race conditions allow quota overshoots; use atomic updates. |
| "Adding replicas keeps total service quota constant." | Local limits multiply as instances scale. |
| "HTTP 429 always means an attack." | Could be a buggy client, retry storm, or legitimate user hitting caps. |
| "HTTP 429 and 403 mean the same thing." | 429 is request throttling; 403 is authorization denial. |
| "`Retry-After` guarantees the next try succeeds." | Other buckets or callers can still consume capacity. |
| "A 100 RPS cap stops all DoS." | Does not cover heavy payloads, slow uploads, concurrency, or volumetric DDoS. |
| "Every GraphQL request equals one simple request." | Cost varies widely by depth and operation count. |
| "Fail-open means the limiter is healthy." | The store may be down leaving traffic unchecked; monitor and configure fallbacks. |
| "Every request log needs real user IDs." | Prefer pseudonymized/minimized PII and never log tokens. |
| "Blocking at CDN eliminates origin protection needs." | Direct origin, IPv6, or secondary ingresses can bypass if unprotected. |
| "Zero 429s means the API is well protected." | Rules might be detached, stores failing open, or costly requests slipping under RPS caps. |

## 21. Summary

**Client- and identity-based rate limiting** is far more than a **`N requests/minute`** formula. It starts with defining **what entity is bounded** and **which identity sources are trustworthy** at each step along the request path. Pre-auth, IP/network source serves as a coarse first guard despite NAT, proxies, IPv6, and distributed sources. Post-auth, **verified user, API client, workload, and tenant identities** enable far fairer and more accurate budgets.

Algorithmically, **fixed windows** are simple with boundary bursts; **sliding windows** smooth edges; **token buckets** balance sustained rates with controlled bursts; **leaky buckets/queues** smooth output at the cost of bounded wait times. Across distributed instances, **atomic shared state, clock consistency, quota scope, and failure policies** determine whether cluster-wide promises actually hold.

In **SECURITY_NETWORK_SECURITY**, rate limiting operates alongside **API gateways, WAFs, L7 proxies/load balancers, authentication systems, network services, and backends**. To succeed, combine **identity-aware budgets, per-operation costs, concurrency, size/time limits, network segmentation, upstream DDoS mitigation, and observability**. Success must be verified by **boundary allow/deny behavior, fairness for legitimate users, fault resilience, and measurable protection of backend resources**.

### References and Further Reading

- **RFC 6585 — Additional HTTP Status Codes:** defines HTTP **`429 Too Many Requests`**.
- **RFC 9110 — HTTP Semantics:** status semantics, `Retry-After`, and HTTP processing rules.
- **RFC 7239 — Forwarded HTTP Extension:** proxy metadata and `Forwarded` fields; use strictly within trusted boundaries.
- **RFC 7519 — JSON Web Token (JWT):** token structure and claims like subject/audience/issuer.
- **RFC 8725 — JSON Web Token Best Current Practices:** security requirements when verifying and using JWTs.
- **RFC 6749 — The OAuth 2.0 Authorization Framework:** client, authorization, and access token roles.
- **NGINX Documentation — `ngx_http_limit_req_module`:** `limit_req_zone`, `limit_req`, `burst`, `nodelay`, and `limit_req_status`.
- **NGINX Documentation — `ngx_http_realip_module`:** defining trusted client IP extraction across reverse proxies.
- **OWASP API Security Top 10 (2023), API4: Unrestricted Resource Consumption:** API resource exhaustion risks.
- **OWASP Authentication Cheat Sheet:** defending authentication, login errors, and anti-automation measures.
- **OWASP Denial of Service Cheat Sheet:** resource controls, concurrency, and defense in depth.
- **Official documentation of your deployed API gateway, CDN/WAF, and shared counter store:** exact algorithms, limits, fallback behavior, and distribution guarantees per product version.
