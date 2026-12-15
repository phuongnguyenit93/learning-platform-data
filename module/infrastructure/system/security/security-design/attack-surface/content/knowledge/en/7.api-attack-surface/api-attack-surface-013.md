# API rate limit

APIs can be abused even when every request is syntactically valid and passes authentication. A client can flood login, search, report export, or transaction creation requests; a buggy integration can retry endlessly; a user can exhaust resources with expensive queries. **API rate limiting** bounds the rate or volume of requests over a time window to protect availability, control usage, and curb abuse impact.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, rate limiting is an essential control across the API attack surface. Its design should bind limits to identity, tenant, functionality, processing cost, and resource criticality. A sound policy curbs abnormal traffic while letting legitimate clients operate reliably, responds clearly, and yields data to tune limits as usage patterns evolve.

Rate limiting is neither authentication nor authorization. It does not prove a caller is permitted to access data and cannot stop every form of DoS. Combine it with authentication, authorization, quotas, concurrency limits, timeouts, request size controls, infrastructure defenses, and monitoring.

## 1. What is a rate limit?

A rate limit is a policy bounding the number of requests or amount of work a client or group of clients can perform within a time window. For example, an API may allow at most 60 read requests per minute per user, 10 verification-code requests per hour per account, or 5 concurrent report export jobs per tenant.

A rate limit policy must define:

- **Subject being limited:** user, API key, tenant, application, workload, IP, endpoint, or entire system.
- **Measurement unit:** requests, operations, bytes, records, tokens, jobs, compute cost, or concurrent connections.
- **Time interval:** seconds, minutes, hours, days, or a sliding window.
- **Threshold:** maximum allowed count or usage.
- **Burst:** tolerated short-term traffic spike.
- **Exceed action:** reject, delay, queue, require verification, or apply stricter limits.
- **Response:** status code, headers, and when the client may retry.
- **Sharing scope:** enforced per instance, per region, or across the whole service.
- **Exceptions:** approved special clients or workflows with an owner and expiration date.

For example, a limit of 100 requests per minute is incomplete unless you specify whether it applies per IP, per user, or per tenant; whether it is counted per API node or globally; and whether bursts are permitted.

## 2. Distinguishing rate limits, quotas, and concurrency limits

These concepts work together yet solve distinct problems.

| Control | What Does It Bound? | Example |
|---|---|---|
| Rate limit | Request or operation velocity over a short window | 60 requests per minute per user |
| Quota | Total usage over a longer cycle or service tier | 100,000 API calls per month per tenant |
| Concurrency limit | Number of jobs or requests running simultaneously | Maximum 3 export jobs running per tenant |
| Payload/resource limit | Size or complexity of a single request | Maximum 2 MB body or 100 items per batch |
| Connection limit | Number of open connections | Maximum 20 simultaneous connections from one authenticated client |

Rate limits stop a client from sending requests too rapidly. Quotas govern total consumption for cost control or service allocation. Concurrency limits protect workers, database connection pools, and long-running resources. Payload limits prevent a single request from consuming excessive resources.

A report export API may require all four: 5 requests per hour, up to 20 reports per month, at most 2 concurrent exports, and at most 10,000 rows per report. Limiting requests per minute alone will not adequately protect that workload.

## 3. Why do APIs need rate limits?

Rate limits mitigate multiple risk categories:

- **Brute force and credential stuffing:** bounds login attempts or verification-code guesses.
- **Enumeration:** slows down probing for accounts, order IDs, resource IDs, or states.
- **Scraping:** restricts bulk data harvesting beyond intended use.
- **Business abuse:** curbs excessive order creation, invitations, refunds, emails, or OTP requests.
- **Resource exhaustion:** protects CPU, memory, databases, workers, and downstream services from overload.
- **Runaway costs:** controls APIs invoking models, search, analytics, exports, or metered third-party services.
- **Retry storms:** dampens endless retry loops from failing clients or integrated services.
- **Noisy neighbor:** prevents one tenant from monopolizing shared capacity and degrading other tenants.

Rate limits also provide detection signals. An account, token, or tenant repeatedly hitting limits can indicate an integration bug, abnormal automation, or an abuse campaign worth investigating.

## 4. Selecting rate-limiting units and keys

Choosing the key is a pivotal decision. Too broad a key blocks legitimate users unnecessarily; too narrow a key lets a client split traffic across identities and weaken the control.

### 4.1. Common key types

| Key | When Appropriate | Limitations |
|---|---|---|
| IP address | Unauthenticated requests or edge defense | Many users may share NAT; IPs can change |
| User/account ID | Actions tied to an authenticated account | Needs supplementary IP or device checks on risky flows |
| API key/client ID | Machine-to-machine or partner integrations | Leaked or shared keys skew limiting granularity |
| Tenant/organization ID | Multi-tenant SaaS capacity allocation | One tenant holds many users; combine per-user and tenant-wide limits |
| Workload/service identity | Service-to-service communication | Shared identities across workloads reduce precision |
| Endpoint/operation | Protecting functions with differing cost or risk | Avoid proliferating too many hard-to-manage counters |
| Global service key | Protecting total system capacity | Insufficient to ensure fairness across clients |

Do not rely solely on IP addresses across all endpoints. When an office, campus, or mobile carrier places thousands of users behind one public IP, low IP limits block legitimate users. Conversely, limiting only by user ID leaves pre-authentication login endpoints unprotected.

### 4.2. Combining multiple dimensions

Practical designs layer multiple counters:

- Source IP or network for unauthenticated requests.
- Account identifier for login, password resets, and sensitive actions.
- API key or client ID for integrations.
- User ID and tenant ID for business APIs.
- Operation-specific keys for search, exports, uploads, or expensive tasks.
- Global limits to guard total service capacity.

For instance, a report generation request may need to pass global, tenant, and user limits. If any mandatory counter exceeds its threshold, the server applies the corresponding rejection or throttling policy.

### 4.3. Trusting source metadata

Never trust client-set headers such as `X-Forwarded-For` if requests can reach the app directly or via untrusted proxies. Extract client addresses solely from designated proxies/load balancers, and block or restrict direct access paths to prevent source spoofing.

For API keys and tokens, derive limiting keys only after authentication succeeds and credential state is verified. Never let callers declare a `userId` or `tenantId` to choose counters; derive identifiers from authenticated identities and verified rights.

## 5. Choosing a rate-limiting algorithm

Popular algorithms differ in burst handling, memory footprint, and accuracy. No single algorithm fits every API.

### 5.1. Fixed window counter

Fixed window divides time into static intervals, such as whole minutes. Counters increment on each request and reset when the next window starts. Once the count hits the threshold, requests are rejected until the next window.

Example: 60 requests per minute:

~~~~text
09:00:00 - 09:00:59  maximum 60 requests
09:01:00 - 09:01:59  counter resets
~~~~

Advantages: simple, minimal state, easy to implement. Drawback: boundary bursts can occur when a client sends 60 requests right before the minute ends and another 60 right after the new minute begins, delivering nearly double the nominal rate in a brief span.

Fixed window suits simple quotas or low-risk endpoints where boundary bursts are acceptable.

### 5.2. Sliding log

Sliding log stores timestamps of individual requests within the recent window. On arrival, expired timestamps are pruned, remaining entries are counted, and the request proceeds only if below the limit.

Advantage: exact enforcement across a rolling window. Drawback: storing individual timestamps consumes more memory and synchronization overhead at high traffic volumes.

Sliding log suits sensitive, low-threshold flows—such as verification-code sends or risky actions—when deployment scale permits.

### 5.3. Sliding window counter

Sliding window counter blends counters from the current and prior windows weighted by elapsed time to approximate a rolling window. This avoids storing every timestamp while smoothing boundary spikes compared to fixed windows.

Advantage: balances accuracy and state overhead. Drawback: relies on estimation via weighting; understand error bounds before applying to high-consequence flows.

### 5.4. Token bucket

A token bucket holds up to a maximum capacity of tokens, replenished at a fixed refill rate. Each request consumes one or more tokens and proceeds if enough tokens exist.

~~~~text
Capacity: 20 tokens
Refill: 1 token per second
Cost: 1 token for standard requests
~~~~

This allows controlled bursts up to bucket capacity while bounding average throughput at the refill rate. Expensive requests can consume more tokens than simple ones.

Token bucket suits APIs needing reasonable bursts—such as clients syncing after reconnect—while bounding sustained rates.

### 5.5. Leaky bucket

Leaky bucket processes requests or jobs at a steady outflow rate. Rapid arrivals are queued; when the queue fills, new arrivals are rejected.

This smooths bursts and shields downstream dependencies. However, queues add latency and require bounds on queue depth, wait time, and cancellation. In synchronous APIs, waiting too long exhausts connections; it often fits asynchronous job offloading better.

### Algorithm comparison

| Algorithm | Burst Handling | Window Accuracy | State Overhead | Typical Use Cases |
|---|---|---|---|---|
| Fixed window | Can spike at boundaries | Lower at boundaries | Low | Simple quotas, baseline limits |
| Sliding log | Tightly bounded at threshold | High | High | Sensitive flows, moderate traffic |
| Sliding window counter | Smoother than fixed window | Estimated | Medium | APIs balancing cost and accuracy |
| Token bucket | Permits bounded bursts | Controls average rate | Low to medium | Interactive APIs needing short bursts |
| Leaky bucket | Smooths or queues bursts | Matches processing rate | Medium | Background jobs and services needing steady load |

## 6. Setting thresholds by behavior and cost

Do not pick a generic number and apply it blindly across every API. Base thresholds on legitimate usage patterns, system capacity, processing cost, and abuse impact.

### Factors to evaluate

- Normal traffic by hour, day, seasonality, and tenant.
- Legitimate bursts during client sync or data reloads.
- Average latency and resource usage per endpoint.
- CPU, memory, database, worker, and external-service consumption.
- Number of users and apps sharing a single identity.
- Business impact of rejecting a request.
- Client retry behavior and retry-storm risk.
- SLO targets, capacity headroom, and cross-tenant fairness.

Simple GET endpoints tolerate higher thresholds than report generation, full-text search, or OTP delivery. APIs calling metered services or AI models should limit by cost or processing tokens rather than request count alone.

### Classifying endpoints by risk

| Endpoint Group | Primary Risks | Limit Dimensions to Consider |
|---|---|---|
| Login and tokens | Brute force, credential stuffing | Account, source IP/network, and risk signals |
| Password reset and OTP | Spam, code guessing, delivery-channel abuse | Account, recipient address, IP, and interval |
| Read/list/search | Scraping, enumeration, database load | User/tenant, page size, query complexity, and velocity |
| Create/update/delete | Business abuse, duplicate requests | Identity, tenant, operation, and idempotency |
| Export/report | CPU, database, and storage load | Quotas, concurrency, sizes, and queues |
| Upload/media | Bandwidth, storage, and file processing | Bytes, file counts, sizes, concurrency, and rate |
| Webhooks | Retry storms or misbehaving senders | Partner identity, queue capacity, and retry policy |
| AI/search/analytics | Compute cost or vendor fees | Tokens, work units, budgets, and tenants |
| Admin/control plane | Privileged, high-impact actions | Low thresholds, MFA/step-up, auditing, and approvals |

### Using weighted costs

Not all requests cost the same. Assign cost units to operations:

~~~~text
Simple resource GET:         1 unit
Multi-filter search:         5 units
Large report export:        20 units
Metered external service:   by tokens or actual cost
~~~~

Limiting total cost units per window reflects real system load far better than counting raw requests. Calibrate weights using telemetry and capacity testing rather than guessing static numbers.

## 7. Responding when limits are exceeded

For HTTP APIs, the standard response when exceeding a rate limit is **429 Too Many Requests**. The response can inform clients when to retry.

Common headers:

- **Retry-After:** duration or timestamp the client should wait before retrying.
- **RateLimit-Limit:** limit applied to the window or policy.
- **RateLimit-Remaining:** remaining units or count.
- **RateLimit-Reset:** timestamp or duration until the limit resets.

Header names and formats depend on the standard or API contract adopted by the service. Apply them consistently and document them clearly. Avoid leaking internal details such as counter keys, cache layout, or other tenants' policies.

Example response:

~~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30

{
  "error": "rate_limit_exceeded",
  "message": "Request limit exceeded. Please try again later.",
  "retryAfterSeconds": 30
}
~~~~

This response is purely a contract example. Services should avoid returning excessive details that let callers infer internal counters.

### Client behavior on receiving 429

- Respect `Retry-After` if present.
- Use exponential backoff with jitter when retrying per policy.
- Avoid tight retry loops or synchronized retries as soon as wait time expires.
- Never automatically retry non-idempotent requests without duplicate protection.
- Surface appropriate user feedback when needed.
- Monitor `429` rates to distinguish intended limits from overly tight thresholds or integration bugs.

Do not return `503` for all rate-limit violations. `429` clearly signals rejection due to excessive caller rate; `503` fits temporary service unavailability due to overload or maintenance. Keep HTTP status semantics consistent across the API contract.

## 8. Implementing rate limits across multiple layers

Rate limits can sit at the CDN, WAF, API gateway, application, or backend workers. Each layer has different visibility and capabilities.

| Layer | Role | Limitations |
|---|---|---|
| CDN/WAF | Blocks edge bursts or anomalous patterns | Primarily relies on IP, path, and request signals |
| API gateway | Enforces policies per route, API key, client, or tenant | Must sync configuration and state across gateway nodes |
| Application | Understands users, tenants, roles, and business cost | Consumes resources if requests penetrate deep into app logic |
| Service/worker | Shields databases, queues, and dependencies | Must coordinate with queues, concurrency, and timeouts |
| Global control | Protects overall system or vendor capacity | Requires shared state and distributed failure handling |

A multi-layer design might use a WAF to curb anomalous IP traffic, the gateway to throttle API keys and routes, the app to throttle users/tenants, and workers to cap concurrency. Coordinate layers carefully so independent per-layer budgets do not add up to higher effective throughput than intended.

### Distributed rate limiting

When an API runs across multiple instances or regions, local counters let each instance grant the full threshold. With a limit of 100 requests per minute across 5 independent instances, a client could send nearly 500 requests without shared state.

Implementation options:

- Shared state store with atomic increment-and-check operations.
- Centralized API gateway or rate-limiting service.
- Explicit per-instance budget partitioning if estimation error is acceptable and reconciled.
- Local limits for emergency protection paired with global limits for overall control.

Counters need appropriate TTLs to expire automatically. Updates must be concurrency-safe. When using distributed caches, understand replication lag, race conditions, and behavior during node disconnects.

### Failure behavior for rate-limit systems

When the state store or rate-limit service becomes unavailable, define the policy:

- **Fail-open:** allow requests through to prioritize availability; risks losing traffic control.
- **Fail-closed:** reject or strictly cap requests when budgets cannot be verified; risks disrupting legitimate clients.
- **Degraded mode:** enforce conservative local limits or bounded fallback rules.

No single choice suits every endpoint. Login, payments, admin operations, and public read endpoints carry vastly different impacts. Decisions must reflect the threat model, availability requirements, fault tolerance, and operational playbooks. Alert whenever the rate-limit store disconnects or enters fallback mode.

## 9. Fairness across users and tenants

In multi-tenant systems, a high-volume tenant must not starve shared capacity. Combine tenant-wide limits with per-user or per-client limits within each tenant.

Principles:

- Each tenant holds a baseline budget aligned with its service tier or agreement.
- No single user consumes the entire tenant budget if internal fairness is required.
- Admin or integration endpoints may carry dedicated budgets with clear owners and rationale.
- Heavy tasks use queues and concurrency limits to avoid monopolizing workers.
- Maintain an approved limit-increase process with expiration tracking.
- Prevent one tenant from inferring usage or limits of another tenant.

If offering service tiers, publish quotas and rate limits clearly in the API contract. Never abruptly lower thresholds without notice if legitimate clients will be impacted.

## 10. Rate limits for sensitive flows

### Login and identity verification

Attempt limits must account for both accounts and access sources. Locking purely by IP lets attackers distribute sources; locking purely by account enables intentional victim lockouts (account lockout abuse).

Combine soft throttling, progressive delays, risk detection, MFA or step-up authentication, and alerts. Never disclose in responses whether an email address exists. Balance brute-force defense against locking out legitimate users.

### OTP, email, and SMS

Limit by account, destination phone/email, IP, and time interval. Enforce cooldowns between sends, daily totals, and vendor cost monitoring. Prevent re-sending old codes or abusing multiple flows to bypass aggregate caps.

### Search and exports

Bound page size, filter counts, query complexity, export counts, and concurrency. For large exports, return a job ID and run asynchronously; the result-retrieval endpoint must enforce authentication and authorization by creator or tenant.

### Webhooks and integrations

Distinguish legitimate network retries from abnormal traffic. Use queues, backoff, idempotency, and partner-identity limits. When a partner sends too fast, return contract-compliant responses so they back off properly rather than triggering continuous retry loops.

### Metered or resource-intensive APIs

Measure by real units such as tokens, CPU seconds, record counts, storage, or external service fees. Set per-tenant budgets and concurrency limits. Alert on unexpected spikes in cost or consumption.

## 11. Observability, alerting, and tuning

Rate limits work effectively only when operations teams see how policies perform. Collect signals:

- Accepted and rejected request counts by endpoint, method, tenant, and client.
- `429` rates and distributions over time.
- Threshold hit counts and retry counts.
- Latency of the rate-limit state store and service.
- Queued request counts, wait times, and active job counts.
- Error rates of downstream dependencies.
- CPU, memory, database connection, worker, and cost utilization.
- Count of exceptions, their owners, and expiration dates.

Logs should include request ID, policy ID, key type, and allow/deny decision as needed. Avoid logging full tokens, API keys, passwords, or personal data. For identity-level analytics, use internal IDs or protected identifiers.

### Operational metrics

| Metric | Interpretation |
|---|---|
| 429 rate | Percentage of requests rejected due to exceeding limits |
| Limit hit count | How often a policy reaches its threshold |
| False positives | Legitimate requests blocked due to poorly tuned thresholds or keys |
| Retry amplification | Extra traffic generated by retries after errors or `429` |
| Queue saturation | Fullness of background task queues |
| Limit store latency/error | Latency and error rates of the state store |
| Resource cost per request | Average or percentile processing cost per operation |
| Tenant fairness | Usage and rejection distribution across tenants |

Do not tune thresholds solely to minimize `429` rates. High `429` rates can indicate an attack, or they may stem from overly tight thresholds or clients ignoring `Retry-After`. Correlate against user behavior, application errors, and system resources.

## 12. Controlled review and testing of rate limits

Testing must target approved endpoints, environments, identities, and load bounds. Never generate high-volume traffic against production or third-party services without explicit scope and operational coordination.

Verification steps:

1. Read current policies and confirm keys, thresholds, windows, bursts, and exceed actions.
2. Identify protected endpoints and appropriate cost units.
3. Use staging or test environments with mock accounts, tenants, and data.
4. Send controlled low-rate requests to verify counters increment accurately.
5. Verify threshold-exceeded responses, including status code and `Retry-After`.
6. Confirm distinct clients or tenants maintain independent counters as designed.
7. Test concurrent requests, multiple instances, and shared counter state.
8. Verify client retries apply backoff without creating loops.
9. Test behavior when the rate-limit store is temporarily unavailable under approved scenarios.
10. Document configurations, timestamps, attempt counts, outcomes, and test bounds.

Huge load is unnecessary to verify policy logic. Use small request counts in staging to test threshold logic, then run separate approved load tests to measure capacity and latency.

### Completion criteria

- Policies apply to the intended endpoints, methods, and identities.
- Keys are derived from trusted sources.
- Counters behave consistently across instances as designed.
- Over-limit requests receive contract-compliant responses.
- Clients can retry properly.
- Tenants and users do not interfere with one another outside policy.
- Sufficient logs, metrics, and alerts exist for operations.
- Exceptions carry owners, rationale, and expiration dates.

## 13. Common design mistakes

| Mistake | Impact | Fix |
|---|---|---|
| Limiting solely by IP | Blocks NAT users or fails to bound specific users | Combine user, tenant, client, and IP by context |
| Trusting client `X-Forwarded-For` | IP keys can be spoofed | Trust only configured proxies and block direct access |
| Instance-local counters | Effective limit scales with instance count | Use shared state or explicit budget allocation |
| Fixed window ignoring bursts | Large bursts slip across window boundaries | Use token bucket or sliding window appropriately |
| Identical threshold for every endpoint | Heavy or sensitive endpoints remain under-protected | Classify by cost and impact |
| Counting requests only | Heavy requests exhaust unexpected resources | Add weighted cost, payload, and concurrency limits |
| Missing `Retry-After` or retry guidance | Clients retry aggressively, causing retry storms | Return clear guidance; enforce backoff and jitter |
| Locking accounts after a few wrong tries | Attackers trigger denial of service against victims | Combine cooldowns, risk signals, MFA, and multi-key limits |
| Unmonitored fail-open | Loss of traffic control during store outages | Use degraded mode and alerts |
| Non-expiring exceptions | Limits remain permanently disabled | Enforce owners, approvals, expirations, and reviews |
| Not measuring false positives | Legitimate users stay blocked long-term | Monitor support feedback and tune with data |

## 14. Applied example: multi-tenant ordering API

An e-commerce platform provides APIs for multiple stores. Endpoints vary in cost: reading orders is lightweight, multi-filter searching is database-intensive, creating orders carries business impact, and exporting reports occupies long-running workers.

Illustrative policy design:

| Endpoint / Operation | Primary Keys | Supplementary Controls |
|---|---|---|
| GET order list | User ID and tenant ID | Max page size and filter limits |
| POST create order | User ID, tenant ID | Idempotency key and inventory checks |
| Advanced search | Tenant ID and user ID | Cost units based on query complexity |
| Report export | Tenant ID | Daily quota, concurrency limit, and queue |
| Login | Account and source IP/network | Cooldown, risk detection, and MFA |
| Send OTP | Account and destination address | Cooldown, daily cap, and cost monitoring |

The team uses token bucket for read APIs to permit brief bursts as apps load data, alongside quotas and concurrency limits for exports. Order creation uses idempotency keys so retries do not create duplicate orders. Login and OTP use multi-dimensional limits to curb brute force and spam without locking out all users sharing an IP.

The gateway enforces client and route limits; the application enforces user/tenant limits; workers cap active exports. Counters are shared across instances so total capacity does not multiply with node count. When exceeding limits, the API returns `429` with `Retry-After` per contract, and clients use backoff with jitter.

Post-deployment, the team monitors `429` rates, database latency, export queue depth, retry amplification, and customer feedback. They tune thresholds based on legitimate load and real capacity while tracking owners and rationale for any exceptions.

## 15. Policy lifecycle management

Rate limits evolve with traffic, features, tenant counts, infrastructure capacity, and cost models. Every policy needs an explicit lifecycle:

| Phase | Actions Required |
|---|---|
| Design | Define goals, endpoints, keys, algorithms, thresholds, and error behavior |
| Review | Assess impact on clients, tenants, SLOs, and dependencies |
| Deployment | Attach policy ID, owner, config version, and metrics |
| Operations | Monitor `429`s, retries, load, and false positives |
| Tuning | Adjust thresholds based on telemetry and approvals |
| Exceptions | Record client, scope, rationale, approver, and expiration date |
| Retirement | Remove legacy policies or exceptions after confirming zero dependencies |

Manage limit changes as security configuration changes. When lowering thresholds, assess risk of blocking legitimate clients; when raising thresholds, re-evaluate capacity and abuse exposure. For changes affecting the API contract, notify consumers with appropriate transition windows.

## 16. Self-check list

Before considering API rate limiting properly governed, check:

1. Are endpoints and actions classified by cost, sensitivity, and impact?
2. Are rate limits, quotas, concurrency, payload, and connection limits clearly distinguished?
3. Are limiting keys derived from trusted identities and aligned with the tenant model?
4. Are multiple dimensions combined for unauthenticated and sensitive flows?
5. Does the chosen algorithm handle bursts as required with acceptable error bounds?
6. Are counters consistent across instances and regions as designed?
7. Are fail-open, fail-closed, or degraded-mode policies explicitly defined?
8. Do `429` responses and `Retry-After` match the contract, and do clients back off?
9. Are dedicated protections applied to login, OTP, search, exports, webhooks, and metered APIs?
10. Are metrics tracked for `429`, retries, false positives, resource cost, and tenant fairness?
11. Is testing bounded to approved environments, identities, and load levels?
12. Do policies and exceptions have owners, rationale, evidence, review dates, and expirations?

If any item cannot be answered, record the endpoint, limit type, data source, and responsible owner. An effective rate-limiting policy protects system capacity, allocates resources fairly, guides clients when limits are hit, and supplies evidence to adapt as real workloads change.
