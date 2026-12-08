# Unrestricted Resource Consumption

An API may authenticate callers properly and enforce authorization checks on every object, yet still be exploited if it allows requests to consume unbounded resources. A search endpoint can force the database to run heavy queries; an export endpoint can generate huge files; an upload API can fill object storage; an OTP-sending endpoint can incur SMS costs; a single request calling multiple external services can hold threads and connections for a long time. When an attacker automates these requests, the system can slow down, exhaust connections, run out of memory, increase infrastructure bills, or stop serving legitimate users.

This is the **Unrestricted Resource Consumption** problem: the API fails to set or enforce appropriate limits on the quantity, size, duration, complexity, and concurrency of work that a caller can request. The risk is not limited to sending too many requests per second. A single request can also be very expensive if it asks for millions of records, a complex join query, a huge file, or a chain of calls to external services.

Within the scope of `SECURITY_API_SECURITY`, resource protection must be designed by endpoint, actor, tenant, and business flow. Authentication establishes who is calling; authorization determines what they are allowed to do; validation determines whether the data is valid; quotas, size limits, concurrency limits, and timeouts ensure legitimate work stays within the resource budget the system can serve.

## 1. What resources can be consumed?

When reviewing an endpoint, do not just count requests. Identify all resources that a request can use directly or indirectly.

| Resource type | Consumption example | Consequence when unbounded |
|---|---|---|
| CPU | Encryption, decompression, computation, image processing, complex queries | CPU saturation, increased latency |
| Memory | Large JSON, file uploads, query results, buffers | Out of memory, prolonged garbage collection |
| Network | Upload/download, external API calls, large responses | Bandwidth exhaustion, data transfer costs |
| Database | Heavy queries, full scans, long-held connections, long transactions | Connection pool exhaustion, lock contention, database overload |
| Thread/worker | Requests waiting on I/O, synchronous tasks, unbounded jobs | Thread starvation, queue backlog |
| Storage | Files, exports, logs, temporary copies | Disk exhaustion, increased storage costs |
| Paid services | SMS, email, OCR, AI inference, geocoding | Direct cost increases, budget abuse |
| Business resources | OTPs, password reset attempts, coupons, reservations | Spam, fraud, account lockouts, or unauthorized holds |

A single endpoint often consumes multiple resource types at once. For example, `POST /reports/export` may read the database, hold a worker, generate a file, write to object storage, and send notifications. A standalone requests-per-second limit does not adequately control this chain.

## 2. Threat model and real-world examples

Common scenarios include:

- **Unbounded pagination:** A caller sets `pageSize=1000000`, forcing the server to load many records and build a huge response.
- **Oversized batches:** A single request updates hundreds of thousands of objects, holding transactions and locking the database.
- **Expensive search:** Leading wildcards, complex regexes, sorting on unindexed columns, or high-cardinality filters.
- **Unbounded uploads:** Sending huge files, many small files, or archives that decompress into massive amounts of data.
- **Repeated exports:** Generating multiple CPU/DB-intensive reports and occupying workers even when the caller never downloads the result.
- **OTP/SMS abuse:** Repeatedly calling a verification code endpoint for one phone number or many numbers.
- **Password reset abuse:** Sending many emails, generating many tokens, or triggering expensive work.
- **Fan-out:** A single request calls dozens of downstream services; each request multiplies the cost.
- **Slow requests:** Sending the body slowly or holding connections open for a long time, tying up sockets, threads, and connections.
- **Retry storms:** Clients and services automatically retry simultaneously when downstream is slow, worsening overload.
- **Costly SSRF:** A URL-fetching endpoint allows repeated calls to internal targets or external services, creating both SSRF risk and network/connection consumption.

An attacker does not necessarily need to bypass authorization. They can use a legitimate account, a leaked API key, or multiple accounts to exploit a properly authorized feature that lacks quotas. Therefore, preventing resource abuse is an independent control layer separate from authentication and authorization.

## 3. Setting a resource budget per endpoint

Each endpoint should have a budget based on actual impact. First, determine:

1. How many objects can a request read or modify at most?
2. What are the maximum body, file, and response sizes and element counts?
3. Does the request call the database, external services, or create background jobs?
4. What processing time and number of concurrent tasks are allowed?
5. How much is a user, API key, tenant, or IP allowed to use within a time period?
6. When the system nears capacity, how does the endpoint shed load or reject requests?

Example initial budget table:

| Endpoint group | Limits to define |
|---|---|
| Read/list/search | Max page size, filter/sort allowlist, query timeout, response size |
| Create/update | Body size, objects per batch, per-actor/tenant quota |
| Upload | File size, total request size, file count, file types, upload duration, storage quota |
| Export/report | Concurrent jobs, daily quota, execution time, output size, file retention period |
| OTP/email/SMS | Cooldown per destination, user, IP, and total tenant quota |
| Advanced search | Filter complexity, condition count, timeout, and concurrency |
| URL fetch/webhook test | Fetch count, timeout, response limit, destination allowlist, and concurrency |
| Admin/bulk action | Max objects, step-up/approval when needed, quota, and audit |

There is no single limit value suitable for every system. Values must be based on load testing, SLOs, database/worker capacity, downstream costs, customer tier, and risk level. Make limits configurable, monitor them, and adjust based on data.

## 4. Multi-dimensional rate limiting

Rate limiting controls the rate of requests or actions within a time window. You should not limit solely by IP because one IP can represent many legitimate users behind NAT, while an attacker can distribute requests across many IPs.

Common dimensions:

- **IP/network:** Protects the pre-authentication layer and restricts abnormal traffic sources.
- **User/principal:** Limits the activity of an authenticated user.
- **API key/client ID:** Limits an integration or workload.
- **Tenant/account:** Protects fairness across customers and enforces contractual quotas.
- **Endpoint/action:** Applies dedicated thresholds for search, export, login, OTP, upload, or refund.
- **Destination/resource:** Limits sending OTPs to a single phone number/email, or acting on the same object.
- **Global/system:** Protects overall capacity when the entire system nears overload.

Combining multiple layers is usually necessary. For instance, an OTP-sending endpoint may have limits by IP, user/session, recipient phone number, and overall tenant quota. Each dimension addresses a different abuse pattern.

### 4.1. Do not trust arbitrary IP headers

If the application runs behind a reverse proxy or load balancer, only trust `Forwarded`/`X-Forwarded-For` from proxies configured in the trust configuration. Do not take the first IP in a client-supplied header as the source of truth. Otherwise, an attacker can spoof headers to create fake rate-limit buckets.

The proxy must strip or overwrite incoming forwarding headers from clients and insert the determined value. The application should only parse the proxy chain according to the trusted hop list, rather than picking an arbitrary IP from the header.

### 4.2. Rate limiting before and after authentication

Coarse limits should be applied before authentication to protect the gateway, TLS termination, and login endpoints. After authentication, apply precise quotas by user, API key, tenant, and action. If you only rate limit after authentication, token-issuance or login endpoints can be used to exhaust resources before a principal exists.

Do not use a single shared bucket for the entire API. A low-cost cache-read endpoint and an expensive database-export endpoint should not share the same quota simply because they share the same caller.

## 5. Choosing a rate-limiting algorithm

### 5.1. Fixed window counter

Counts requests in each fixed window, such as one minute. This approach is easy to implement but can allow bursts at window boundaries: a caller can exhaust almost their entire quota at the end of one minute and immediately consume the full quota at the start of the next minute.

### 5.2. Sliding window

A sliding window log stores request timestamps over a rolling interval; a sliding window counter estimates traffic between two windows. This reduces boundary bursts but may require more state or introduce approximation error depending on implementation.

### 5.3. Token bucket

A token bucket allows bounded bursts. The bucket has capacity (B) and is refilled at a rate of (r) tokens/second. Each request consumes a number of tokens based on its cost; if insufficient tokens are available, the request is rejected or delayed.

```text
tokens = min(B, tokens + elapsed_seconds * r)

if tokens >= request_cost:
    tokens = tokens - request_cost
    allow
else:
    reject_or_delay
```

A small bucket capacity limits bursts; the refill rate determines the long-term average rate. For endpoints with varying request costs—such as lightweight search versus heavy export—you can deduct tokens according to cost instead of charging one unit per request.

### 5.4. Leaky bucket and queueing

A leaky bucket processes work at a steady rate, helping smooth out bursts. If a queue is used, it must have bounded size and wait time; an unbounded queue merely turns overload into a massive backlog and increases latency. When the queue is full, reject requests in a controlled manner instead of continuing to accept work.

### 5.5. Distributed rate limiting

If the API runs multiple instances, local counters on each instance can cause the total quota to multiply by the number of instances. Use a shared state store or a gateway with an appropriate quota distribution mechanism. Token/counter updates must be atomic so concurrent requests do not consume the same quota slot simultaneously.

The design must define behavior when the rate-limit store loses connectivity. For cost-sensitive endpoints such as SMS, export, or AI inference, failing open can lead to uncontrolled costs; failing closed can disrupt functionality. Choose based on risk, with fallback limits and monitoring for limiter errors.

## 6. Quotas, concurrency limits, and cost-based limits

Rate limits restrict request rate, not necessarily the number of operations running concurrently. If each request takes 30 seconds, even a few requests per second can create hundreds of concurrent tasks.

### 6.1. Concurrency limits

Limit the number of concurrent requests/jobs per endpoint, tenant, or dependency. For example, allow only a fixed number of running export jobs; subsequent requests can be placed in a bounded queue or rejected with retry guidance.

A semaphore or admission controller can hold a slot for the duration of processing. The slot must be released on timeout, exception, or client disconnect; otherwise, the limiter can leak slots and effectively stop accepting requests.

### 6.2. Periodic quotas

Quotas control total usage over an hour/day/month, such as number of reports, storage volume, SMS count, or inference count. Quotas must be tied to a clear subject and have consistent semantics:

- Is quota counted when the request is received, when processing starts, or when it completes?
- Are failed requests refunded quota?
- Are retries with the same idempotency key counted multiple times?
- Is quota shared across multiple API keys of the same tenant?
- When a plan is upgraded, when does the new quota take effect?

For costs incurred in external systems, record usage by operation ID for reconciliation and to avoid double counting on retries.

### 6.3. Cost-based limiting

Some endpoints have costs that vary by parameters. You can estimate cost prior to execution based on:

- Maximum number of records to read or update.
- Number of conditions/filters/sorts and query type.
- Expected number of downstream calls.
- Expected file or response size.
- Page count, GraphQL depth, or number of invoked resolvers.
- Requested model type or paid resource tier.

The cost estimate does not need to be exact, but it must be bounded and checked before starting expensive work. If it exceeds the budget, require reducing the scope, splitting into batches, or using an asynchronous job within quota.

## 7. Request size and structure limits

### 7.1. Body size and element counts

Set limits for:

- Total HTTP request body size.
- Size of individual fields and strings.
- Number of elements in arrays/lists/batches.
- JSON depth and number of nested nodes.
- Number of files and total multipart size.
- Header and query string sizes.

Limits should be enforced as early as possible at the CDN, gateway, reverse proxy, web server, and application. If the application checks only after the framework has read the entire body into memory, the control may come too late.

### 7.2. Mandatory and capped pagination

List/search endpoints must limit page size and avoid returning all data by default.

Example with Spring:

```java
public record OrderSearchRequest(
    @Min(0) int page,
    @Min(1) @Max(100) int size,
    @Size(max = 80) String keyword
) {}
```

This is a validation example; the maximum value must be based on system capacity. Do not let clients pass an arbitrary `size` directly into queries. The server must clamp or reject values exceeding the cap according to the API contract.

Beyond page size, limit the number of exported pages, query execution time, sort fields, and filters. Prefer cursor/keyset pagination for large or rapidly changing datasets; very large offset pagination can force the database to skip many rows before returning results.

### 7.3. Filter and sort allowlisting

Do not pass client-supplied field names, sort expressions, or operators directly into SQL/ORM. Map allowed options to designed columns/indexes. Limit the number of conditions, wildcards, date ranges, and `IN` list sizes.

Avoid arbitrary regexes on untrusted input if patterns can cause catastrophic backtracking. Use a safe parser/regex engine, limit input length, set timeouts, or replace with structured search syntax.

### 7.4. GraphQL and flexible query APIs

For GraphQL or endpoints allowing client-defined nested queries, limit:

- Query depth and number of fields/resolvers.
- Schema-based complexity/cost.
- Aliases and number of operations in a single request.
- Batch size and number of returned objects.
- Resolver fan-out and downstream concurrency.

A depth limit alone is insufficient because a shallow query with many relational fields can still trigger thousands of resolvers. Combine complexity scoring, mandatory pagination, and concurrency limits.

## 8. Upload, download, and decompression limits

### 8.1. Uploads

Uploads need limits on file size, total request size, file count, transfer duration, per-tenant quota, and storage capacity. The server should stream data instead of buffering the entire file in memory, inspect the actual file content type when needed, and store files in a quarantine area before processing.

Do not trust client-sent filenames or `Content-Type` headers. Verify extensions, magic bytes, allowed content types, normalized filenames, and object access permissions. Malware scanning or image/PDF processing must have dedicated CPU, memory, and time limits.

### 8.2. Archives and decompression bombs

A small compressed file can decompress into massive data or contain millions of entries. Limit all of the following:

- Input archive size.
- Total decompressed size.
- Number of entries.
- Directory depth and entry name length.
- Maximum compression ratio or CPU/time budget.

Do not extract into arbitrary filesystem paths; prevent path traversal such as `../` and symlink escapes. Perform extraction inside a sandbox or a resource-limited worker.

### 8.3. Downloads and exports

Limit response size, row count, file generation time, concurrent export jobs, and file retention periods. For large exports, create an asynchronous job, return an operation ID, and let the client poll for status. Output files require separate authorization, time-limited download URLs, and the operation ID must never be treated as a secret granting access.

## 9. Timeouts and dependency protection

Every hop requires explicit timeouts: accepting requests, reading the body, acquiring connections, executing queries, making downstream HTTP calls, and waiting in queues. The overall request timeout must be greater than or equal to the sum of step budgets while remaining within SLO limits.

Key controls:

- **Connection pool limit:** Caps concurrent database/HTTP connections.
- **Query timeout:** Stops long-running queries; prevents holding transactions/locks indefinitely.
- **Circuit breaker:** Temporarily halts calls to a failing dependency to avoid tying up resources and amplifying incidents.
- **Bulkhead:** Isolates pools/workers by dependency or task type so one failing group does not exhaust shared resources.
- **Backpressure:** Throttles or rejects requests when downstream or queues cannot accept more work.
- **Cancellation:** When a client cancels or the deadline expires, stop cancellable work and release resources.

A timeout does not guarantee that downstream has stopped processing. For operations with side effects, a request may have already executed even if the caller receives a timeout. Use idempotency keys, operation status, or result-query mechanisms so clients do not resubmit and cause duplicate effects.

## 10. Retries, backoff, and idempotency

Retries can help recover from transient failures, but unbounded retries cause retry storms. If each layer retries multiple times, one initial request can multiply into dozens or hundreds of downstream requests.

Rules:

- Limit retry attempts and total retry duration according to the operation deadline.
- Use exponential backoff with jitter to avoid all clients retrying simultaneously.
- Only retry errors confirmed to be transient; never retry validation or authorization errors.
- Respect `Retry-After` if provided by the server.
- Do not retry operations with side effects without idempotency or a result-verification mechanism.
- Avoid retrying across multiple layers simultaneously; designate one owning layer for retries per dependency.
- Abort retries when a circuit breaker opens or the deadline expires.

For APIs that create payments, send SMS, or start export jobs, support idempotency keys scoped by principal/tenant and action. Reusing the same key with the same payload returns the existing operation result; reusing the same key with a different payload must be rejected per contract. Store idempotency state long enough to cover a reasonable retry window.

## 11. Protecting business-costly endpoints

### 11.1. OTP, SMS, and email

Verification code endpoints require quotas by IP, user/session, destination, and tenant. Enforce cooldowns between sends, limits per time window, and total cost caps. Responses must not disclose whether an account or phone number exists.

Prevent callers from rotating destinations continuously to bypass quotas. Risk signals, device/session reputation, and step-up challenges can be used for anomalous behavior, while avoiding blocking legitimate users solely because they share NAT.

### 11.2. Search and reporting

Limit date ranges, number of dimensions, filter complexity, record counts, and concurrent jobs. Report queries should run on read replicas/warehouses or dedicated workers where appropriate, rather than holding transactional database connections for long periods.

### 11.3. AI, OCR, and paid services

Limit tokens/images/pages, input size, concurrent jobs, per-user/tenant quotas, and total budget. Check costs before calling providers; record usage by operation ID for reconciliation. Do not allow a single client using valid credentials to generate unbounded costs for the organization's account.

### 11.4. URL fetch and SSRF

Endpoints that fetch URLs or test webhooks require both SSRF and resource consumption controls: limit fetch count, concurrency, timeouts, redirects, response bytes, and total duration. Block loopback, link-local, and private/internal network addresses per policy; validate DNS and target addresses after redirects, not just the raw URL string. Do not allow a URL fetch request to hold connections indefinitely or download unbounded responses.

## 12. Responses when limits are exceeded

Choose the HTTP status code based on the root cause:

| Status | When to use |
|---|---|
| `400 Bad Request` | Malformed or unparseable parameters |
| `413 Content Too Large` | Request body or file exceeds size limit |
| `422 Unprocessable Content` | Syntactically valid content that violates business/validation rules |
| `429 Too Many Requests` | Caller exceeded policy rate limit or quota |
| `503 Service Unavailable` | System or dependency temporarily lacks capacity to accept more work |
| `504 Gateway Timeout` | Gateway did not receive a timely response from upstream |

Example rate-limit response:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
Content-Type: application/problem+json
Cache-Control: no-store
```

```json
{
  "type": "https://api.example.com/problems/rate-limit",
  "title": "Too many requests",
  "status": 429,
  "detail": "Please retry after the indicated delay.",
  "code": "RATE_LIMITED",
  "traceId": "01J..."
}
```

Provide only the information the client needs to handle the error. Do not expose detailed internal thresholds, limiter structure, or data about other callers. `429` is for caller/quota limits; `503` is more appropriate when the overall system or a dependency is temporarily unable to serve. Never return `200` with an error body indicating a limit was exceeded.

## 13. Multi-layered control architecture

No single rate-limit middleware is sufficient to protect all resources. Layers should work together:

```mermaid
flowchart TD
    A[Client request] --> B[CDN / Edge limits]
    B --> C[Gateway: IP, body size, coarse rate]
    C --> D[Authentication]
    D --> E[Principal / tenant quota]
    E --> F[Endpoint validation and cost estimate]
    F --> G[Concurrency admission]
    G --> H[Application service]
    H --> I[DB / downstream budgets]
    H --> J[Bounded job queue]
    J --> K[Worker with quota and timeout]
```

Role of each layer:

- Edge/CDN absorbs or blocks coarse traffic before reaching the application.
- Gateway enforces body, header, IP, and route limits.
- Authentication produces a trusted principal for per-user/client quota accounting.
- Application validates permissions, tenant scope, cost, and business limits.
- Admission control accepts work only when capacity remains.
- Database/downstream has dedicated pools, timeouts, and quotas.
- Queue/worker has maximum length, concurrency, and retry policies.

Every layer must emit consistent metrics and responses. If the gateway allows a request but the application rejects it due to quota, the client must still receive a clear error code. When multiple limiters apply, API documentation should describe the limits clients need to know without revealing internal anti-abuse configurations.

## 14. Designing for fairness and preventing quota bypass

Rate limiting can cause unfair impacts if based solely on IP or a single shared bucket. Consider:

- Separating quotas by tenant so one customer cannot exhaust capacity for others.
- Having a global safety limit to protect the system when multiple tenants spike simultaneously.
- Reserving capacity for essential operations such as login, status checks, or credential revocation.
- Prioritizing or tiering tasks according to published SLAs/plans.
- Avoiding sharing one API key across unrelated workloads; issue separate credentials for independent attribution and limits.
- Never trusting client-supplied `tenantId`, `userId`, `X-Forwarded-For`, or quota classes.
- Preventing bypass via creating multiple API keys/users within the same tenant when the quota is meant to apply at the tenant level.
- Checking endpoint aliases, API versions, and alternate HTTP methods so no path bypasses the limiter.

For sensitive actions, combine rate limits with object authorization and business invariants. For example, limiting the number of refunds per actor/tenant does not replace checking whether a specific payment is eligible for a refund.

## 15. Testing Unrestricted Resource Consumption

Testing should simulate both high request volume and low-volume expensive requests. Set safe thresholds in test environments so shared systems are not impacted.

| Scenario | Expected result |
|---|---|
| Page size exceeds maximum | Rejected or clamped per contract; does not query all data |
| Batch has too many objects | Rejected before creating side effects |
| Oversized body/file | `413`; body is not fully read into memory before rejection |
| Deeply nested JSON or too many nodes | Rejected within parser limits |
| Non-allowlisted filter/sort | Rejected; does not generate arbitrary queries |
| Computationally heavy regex/search | Restricted by input/time/cost limits |
| Deep or high-complexity GraphQL query | Rejected before expensive resolvers run |
| Many concurrent export requests | Concurrency/queue limits are enforced |
| User/API key/tenant quota exceeded | `429` and accurate quota state |
| Spoofed IPs via forwarding headers | Does not bypass IP trust policy |
| Rapid OTP sends to same destination | Cooldown and destination quota take effect |
| Slow downstream | Timeouts, circuit breakers, and bulkheads protect resources |
| Full queue | Backpressure or controlled rejection; queue does not grow unbounded |
| Simultaneous client retries | Backoff/jitter and retry budgets limit amplification |
| Request timeout after side effect | Idempotency/operation status prevents duplicate execution |
| Oversized URL fetch response or excessive redirects | Byte limits, redirect caps, timeouts, and SSRF policy enforced |
| Limiter store failure | Fail-open/fail-closed behavior matches policy and triggers alerts |
| One tenant generates heavy load | Tenant quota prevents excessive impact on other tenants |

### 15.1. Load testing and capacity testing

Measure p50/p95/p99 latency, throughput, CPU, memory, database connections, worker utilization, queue depth, downstream latency, and error rates. Ramp up load by endpoint group and across multiple tenants; verify the point at which admission control starts rejecting requests.

Load tests must verify graceful degradation: expensive requests are rejected before exhausting resources; essential endpoints retain capacity; queues do not grow unbounded; the limiter itself does not become a bottleneck; and the system recovers after bursts without manual restarts.

## 16. Monitoring and alerting

Monitor at a minimum:

- Request rate by route, method, principal type, and tenant.
- Rates of `429`, `413`, `503`, and timeouts.
- Request body/response sizes and batch element counts.
- p50/p95/p99 latency by endpoint.
- CPU, memory, GC pauses, thread pool, and connection pool utilization.
- Active concurrency, queued requests, and admission rejections.
- Queue depth, oldest message age, retries, and dead-letter counts.
- Database query duration, lock waits, and connection saturation.
- Downstream call counts, latency, timeouts, and circuit breaker states.
- Usage/quota by API key, user, tenant, and paid service.
- Storage growth, export file sizes, and backlogged jobs.

Set alerts when a tenant shows anomalous usage growth, `429` rates spike, queue backlogs persist, pools near exhaustion, external service costs exceed budgets, or the limiter store fails. Logs should include operation/correlation IDs for investigation without recording secrets or full sensitive payloads.

## 17. Common implementation mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Rate limiting by IP only | NAT causes false positives; attackers distribute IPs to bypass | Combine principal, API key, tenant, route, and IP |
| One quota for all endpoints | Expensive endpoints are exploited within the shared quota | Budget by endpoint/action/cost |
| Limiting requests/second only | A single very expensive request still exhausts resources | Limit cost, concurrency, size, and timeouts |
| Uncapped default pagination | Oversized responses and queries | Enforce max page size and cursor pagination |
| Unbounded queues | Backlog and memory grow without bound | Bounded queues, admission control, and backpressure |
| Unlimited retries | Retry storms amplify incidents | Retry budgets, backoff, jitter, and idempotency |
| Validating files after reading fully into memory | Memory exhaustion before rejection | Edge limits and streaming parsers |
| Gateway-only timeouts | Downstream keeps running and holding resources | Per-hop timeouts, cancellation, and pool limits |
| Trusting client-supplied `X-Forwarded-For` | Bypassing IP-based rate limits | Trusted proxy list and header overwriting |
| Quotas by API key only | Creating multiple keys to exceed tenant quota | Consolidate quotas at account/tenant level when needed |
| Measuring request count only | No visibility into which endpoints drive high cost | Cost/usage metrics and capacity tests |

## 18. Resource consumption review checklist

- [ ] Every endpoint has appropriate budgets for CPU, memory, network, DB, storage, and downstream.
- [ ] Rate limiting is applied coarsely before authentication and by principal/tenant after authentication.
- [ ] Separate quotas exist for high-cost endpoints/actions.
- [ ] Concurrency limits, bounded queues, and admission control are in place.
- [ ] Request body, header, query, JSON depth, array, and batch sizes are capped.
- [ ] Pagination, filters, sorting, search, and GraphQL complexity are capped.
- [ ] Uploads/archives/downloads/exports have size, time, count, and storage quota limits.
- [ ] Database, HTTP clients, and workers have appropriate pools, timeouts, bulkheads, and cancellation.
- [ ] Retries have budgets, backoff, jitter, and idempotency for side effects.
- [ ] OTP, SMS, email, AI/OCR, and paid services enforce destination/user/tenant quotas.
- [ ] URL fetching enforces fetch/redirect/byte/timeout limits and SSRF controls.
- [ ] IP forwarding trusts only configured proxies; tenant/principal are never taken from self-declared headers.
- [ ] Clear policies exist for when the limiter store or dependencies fail.
- [ ] Responses use `413`, `429`, `503`, or appropriate status codes, with `Retry-After` when needed.
- [ ] Load tests cover tenant fairness, retry storms, queue saturation, and recovery.
- [ ] Dashboards/alerts monitor usage, latency, pools, queues, quotas, and costs.

A secure API must limit both permissions and the amount of work each permission can trigger. When budgets are defined per endpoint, principal, tenant, and cost; requests are bounded in size, complexity, concurrency, and duration; and queues, retries, and dependencies are controlled, it becomes much harder for a valid caller to exhaust system-wide resources. Limits must be continuously tested and observed to protect availability while maintaining a stable experience for legitimate users.
