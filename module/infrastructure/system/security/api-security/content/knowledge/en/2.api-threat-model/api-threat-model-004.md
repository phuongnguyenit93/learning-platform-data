# Resource Abuse, Quotas, and Billable Dependencies

## 1. Why Control Resources at the API Level?

An API can authenticate callers properly, use HTTPS, and still be exploited to cause damage. Attackers do not necessarily need to take over an account or read unauthorized data. They only need to send syntactically valid requests that force the system to do too much work: running heavy queries, generating large reports, decompressing files, calling AI services, sending SMS, looking up addresses, or triggering multiple backend services.

This is the resource abuse risk category. Consequences can include:

- CPU, memory, database connections, or queues becoming exhausted, preventing legitimate users from accessing the service.
- Bills spiking because each request triggers one or more billable services.
- One customer or one API key consuming most of the shared capacity, degrading service quality for other tenants.
- Third-party systems being over-called, suspending the integration account or charging overage fees.
- Business workflows getting backed up: orders, notifications, file processing, payments, or background jobs failing to complete on time.

Resource limiting is therefore part of API security and business protection. It must be designed per endpoint, identity, data object, and actual operation cost. A generic limit like "each IP may call 100 times per minute" is usually insufficient: a search request might be cheap, whereas a report export request might trigger thousands of queries and multiple billable service calls.

## 2. Distinguishing Rate Limits, Quotas, Budgets, and Concurrency Limits

These concepts are related but solve different problems.

| Mechanism | Question Answered | Example |
|---|---|---|
| Rate limit | Within a short window, how many requests can a principal send? | Maximum 20 requests/second, allowing a short burst |
| Quota | Within a billing/time cycle, how many total units can a principal consume? | 500 report exports/month |
| Budget / spending limit | What is the maximum monetary cost that can be incurred? | Maximum 50 USD in vendor costs per day per tenant |
| Concurrency limit | How many operations can run simultaneously? | Maximum 3 data export jobs processing concurrently |
| Capacity limit | How many resources can a single operation consume at most? | Uploaded file max 10 MB, query max 5,000 rows |

Numbers in the examples only illustrate how to express policies; actual limits must be based on system capacity, service contracts, and business models.

Rate limits protect the system against traffic spikes. Quotas control cumulative usage. Budgets protect monetary costs, especially when depending on providers billed per call, volume, processing time, or tokens. Concurrency limits prevent multiple heavy tasks from occupying resources at the same time. Capacity limits block a single request whose size or complexity is excessive.

A high-risk endpoint often needs a combination of mechanisms. For example, an endpoint generating summaries via an AI model can limit requests per minute, documents per day, concurrent jobs, input length, and total tenant budget.

## 3. Identifying the Right Subject and Enforcement Scope

Before setting a numeric limit, identify who is consuming resources and which resources are shared. Common limit keys include:

- **Tenant or organization:** suited for contractual quotas, budgets, and fairness across customers.
- **User account:** controls usage per individual within an organization.
- **API key or client:** controls integrated applications and individual credentials.
- **IP address or network range:** useful for unauthenticated traffic and edge defense layers.
- **Business object:** limits the number of operations on a specific project, order, mailbox, or resource.
- **Endpoint and operation group:** distinguishes lightweight read APIs from search, export, notification, or AI-processing APIs.
- **Provider or dependency account:** protects the quota and budget of external services.

Do not rely solely on IP. Many legitimate users may share NAT, corporate proxies, or mobile carrier networks; conversely, one actor can rotate IPs. IPv6 also requires careful consideration when grouping by address. For authenticated APIs, tenant, user, and client are usually more important keys. IP should be a supplementary signal, especially in anti-bot and pre-authentication protection layers.

Do not rely solely on API keys if multiple users or tenants share a single key. In that case, one customer can exhaust another's quota. Resolve business identity from authenticated credentials and verify object access permissions before allowing operations. Never trust client-sent tenant IDs, user IDs, or owner IDs unless the server cross-checks them against the authenticated principal.

A sound policy can apply multiple dimensions simultaneously: an overall tenant cap, a per-user cap, a per-client burst limit, and a system-wide capacity limit. This ensures fairness between customers while preventing a single user within an organization from consuming the organization's entire quota.

## 4. Mapping Resources and Costs per Endpoint

List endpoints and describe the actual work each endpoint triggers. Do not judge expense solely by request byte size or HTTP call count.

| Endpoint Group | Resources to Measure | Measures Typically Needed |
|---|---|---|
| List reads, search | Rows scanned, filter depth, query duration, response size | Bounded pagination, timeouts, complexity limits |
| Report export, data download | CPU, memory, row count, storage size, and bandwidth | Queues, size limits, concurrency, and quotas |
| File upload, decompression | Bytes transferred, decompressed size, entry count, scan duration | Size limits, format validation, decompression limits |
| Email, SMS, notification sending | Send count, provider price, account limits | Per-tenant/per-recipient quotas, deduplication, budgets |
| AI or billable service calls | Tokens, image/file count, processing time, call count | Input/output limits, weighted quotas, budgets |
| Background job creation | Queue depth, execution time, worker count, and retry count | Admission control, concurrency, timeouts, retry budgets |
| Payments or financial operations | Transaction count, attempt count, processing cost | Idempotency, business limits, anomaly detection |

For each endpoint, document:

1. Who is allowed to call it and which objects may they operate on?
2. How many queries, background jobs, or dependency calls can one request trigger?
3. Are size, count, depth, duration, and concurrency limits in place?
4. Does cost grow linearly or can it grow exponentially with large inputs?
5. Can operations be cached, batched, deferred, or rejected early?
6. When a dependency is slow or out of quota, will the system fail fast, queue, or retry?

Pay special attention to amplification patterns: one request generating hundreds of queries; one record triggering multiple notifications; a user-supplied URL causing the server to fetch large resources; or retries across multiple layers multiplying call counts. Measure costs at the server and dependency adapters, not just by counting requests at the API gateway.

## 5. Choosing the Right Limiting Algorithm

### 5.1 Fixed Window

Fixed window counts requests within fixed intervals, such as 10:00 to 10:01. It is simple to implement and memory-efficient. However, callers can send nearly the entire limit at the end of one window and immediately send more at the start of the next. If the limit is 60 requests/minute, one subject could send nearly 120 requests in a very short span across the two-minute boundary.

### 5.2 Sliding Log and Sliding Window Counter

Sliding log records timestamps of each request and counts requests within a rolling time span. It is accurate but requires storing and pruning many timestamps. Sliding window counter combines the current window counter with the previous window's counter to estimate requests in the rolling span; it is more efficient with a small approximation error.

### 5.3 Token Bucket

Token bucket is suitable when you want to cap average rate while still allowing short bursts. The bucket is refilled with tokens at a fixed rate up to a maximum capacity. Each request consumes one or more tokens. If there are not enough tokens, the request is rejected or delayed.

For example: a bucket has a capacity of 30 tokens and refills at 10 tokens per second. A client can quickly send up to 30 requests when the bucket is full; over the long run, the average rate does not exceed the refill rate. For expensive endpoints, each request can consume a weighted number of tokens rather than always one token.

### 5.4 Leaky Bucket and Concurrency Limits

Leaky bucket queues work and processes it at a steady rate. It helps smooth traffic, but the queue must be bounded. An unbounded queue merely shifts overload from the API into memory exhaustion and timeouts.

Semaphores or concurrency counters limit how many jobs run simultaneously. This is an important safeguard for large queries, file exports, image processing, and slow dependency calls. Maintain both per-tenant limits and global system limits so one tenant cannot occupy all workers.

### 5.5 Cumulative Quotas and Budgets

Daily, monthly, or contract-cycle quotas require cumulative counters. For operations with variable costs, do not deduct just one unit per request. Estimate consumption from inputs, complexity, or token counts; after processing, reconcile with actual usage.

For billable operations, the safe workflow is typically **estimate → reserve → execute → settle**:

1. Identify principal, tenant, object, and applicable policy.
2. Estimate maximum or reasonable consumption from validated and checked inputs.
3. Atomically reserve quota/budget before calling the dependency.
4. Execute the operation with appropriate timeouts, output limits, and idempotency.
5. Record actual usage; release excess reservation if policy allows.
6. On failure, explicitly decide which cases refund quota. Do not automatically refund all errors if the provider still bills for received requests.

Reserving prevents multiple concurrent requests from reading the same balance and overspending past the limit. Settlement must use a transaction ID or idempotency key so costs are not recorded twice when callbacks or retries arrive repeatedly.

## 6. Designing Safe Enforcement in Distributed Systems

### 6.1 Placing Controls at Multiple Layers

- **API gateway:** block abnormal traffic early, apply IP/client limits and basic size limits.
- **Application service:** enforce policies by tenant, user, role, object, and business context. This is where enough context exists for meaningful quota decisions.
- **Dependency adapter:** limit call counts, timeouts, input/output sizes, and budgets per provider.
- **Workers and queues:** control queue length, concurrency, run duration, retries, and cross-tenant fairness.
- **Infrastructure:** limit connections, CPU, memory, storage capacity, egress, and cloud resource budgets.

Layers must enforce consistent policies and leave no bypass paths. If the gateway enforces limits but internal endpoints can be called directly from another network, limits can be bypassed. If the application service checks quotas but workers lack concurrency limits, queues can still exhaust resources.

### 6.2 Atomic Counter Updates

In multi-instance environments, reading a balance and then writing the new balance is unsafe. Two instances can both see one remaining unit of quota and both accept a request. Use atomic operations in an appropriate data store: transactions with conditional updates, atomic increments with threshold checks, or atomic scripts on the counter store.

Example quota reservation logic:

~~~text
BEGIN TRANSACTION
  read tenant quota and current cycle
  if used + reserved + requested > limit:
      ROLLBACK and reject
  else:
      reserved = reserved + requested
      record unique reservation_id
COMMIT
~~~

This is a logical description, not direct SQL syntax. Ensure the check and counter increment occur within the same transaction or an equivalent atomic operation. When using distributed caches, define behavior for key expiration, node failures, clock skew, and data recovery.

Do not use delayed analytics metrics as the source for real-time quota decisions. Analytics data may be aggregated asynchronously; enforcement requires a data source with strong enough consistency for the policy being applied.

### 6.3 Defining Behavior When the Limiter Fails

Fail-open lets requests pass when the quota system fails; fail-closed rejects requests. There is no single choice right for every endpoint:

- For cheap, low-risk operations requiring high availability, short-term local fallback limits can be used.
- For operations incurring high costs, sending bulk notifications, or modifying critical state, reject cleanly or route to a bounded queue when limits cannot be verified.
- For limits protecting overall system capacity, maintain fallback mechanisms so a quota service outage does not eliminate all protection.

Decisions must be documented as policies per endpoint group, with explicit timeouts and wait bounds. Never let requests hang indefinitely just because the quota service is unresponsive.

## 7. Controlling Billable Dependencies

Billable dependencies include AI services, SMS/email, maps, search, identity verification, file processing, storage, payments, and external data APIs. Risk arises when an endpoint lets callers control call counts, input sizes, or result counts that the server sends to the provider.

### 7.1 Calculating Cost Amplification

Suppose an API receives 1,000 requests. Each request calls an external service three times; each call costs 0.002 USD. Estimated variable cost is:

\[
1,000 \times 3 \times 0.002 = 6\ \text{USD}
\]

If a design flaw causes each request to call 30 times, cost rises to 60 USD for the same incoming request volume. Actual figures may also depend on data size, tokens, processing duration, retries, and tiered pricing. Therefore, monitor both incoming requests and dependency call counts and consumption.

A simple budgeting model:

\[
\text{Expected cost}
= \text{request count}
\times \text{average calls per request}
\times \text{average cost per call}
\]

For services billed by tokens or volume, replace "average cost per call" with the corresponding billing model and measure inputs/outputs separately.

### 7.2 Reducing Call Counts and Bounding Inputs

- Cache reusable results; define TTL, tenant scope, and refresh rules to avoid serving one customer's data to another.
- Batch multiple operations when the provider supports it and when batching does not leak data across tenants.
- Deduplicate identical in-flight requests; multiple concurrent requests can await a single result instead of calling the provider repeatedly.
- Limit prompt size, document count, image count, page count, recipient count, address count, and result count.
- Cap output size; one request must not ask a provider to generate unbounded output.
- Use the model or service tier suited to the required quality; do not route every request to the most expensive option by default.
- Decouple synchronous operations from long-running jobs. Return a job ID for the client to poll status rather than holding connections open for long periods.

Caches must be keyed appropriately for access permissions and data context. Do not use a shared cache keyed only by URL or prompt if results could contain tenant-specific or user-specific data.

### 7.3 Timeouts, Retries, and Circuit Breakers

Retries help recover from transient errors but can also multiply costs and trigger retry storms. You should:

- Retry only recoverable transient errors; do not retry authentication failures, invalid inputs, or exhausted quotas.
- Cap retry attempts, total retry duration, and overall retry budget per request or job.
- Use exponential backoff with jitter so multiple instances do not retry simultaneously.
- Honor the provider's `Retry-After` if present, while still enforcing internal retry limits.
- Set connection timeouts and overall operation timeouts; a client timeout does not mean the provider canceled the work.
- Use circuit breakers to temporarily halt calls to a consistently failing dependency, avoiding connection pool exhaustion and wasted cost.
- Use bulkheads or separate pools so an outage in one dependency does not consume all resources serving other flows.

Retry only operations with safe semantics. For operations that create transactions, send messages, or create resources, use idempotency keys and reconciliation mechanisms to prevent duplicate effects. If the provider does not support idempotency, persist request state and resolve ambiguous timeout outcomes before resending.

### 7.4 Protecting User-Supplied URL Outbound Calls

An endpoint that fetches images, previews links, or imports data from a URL can turn the server into a network-calling tool consuming bandwidth, CPU, or billable services. Allow only required schemes and destinations; prefer an allowlist of permitted hosts. Block loopback, private, link-local, and cloud metadata addresses; re-validate addresses after DNS resolution and at connection time to mitigate DNS rebinding. Limit redirects, timeouts, downloaded bytes, and content types; enforce egress controls at the network layer.

Do not merely check the initial URL string and then trust every redirect. Do not allow arbitrary URLs to dictate where the server connects. This serves both as SSRF control and as resource/dependency-cost control.

## 8. Limiting Request Size and Complexity

Rate limits cannot substitute for per-request limits. A single request can still exhaust resources if the input is too large or the query expression is too complex.

For list and search APIs:

- Enforce a maximum page size; do not let clients request all data via a huge `limit` parameter.
- Prefer cursor pagination for large or rapidly changing datasets.
- Limit filter count, relationship depth, sort field count, and query execution time.
- Control GraphQL query depth, complexity, aliases, and node counts; limit batch requests as well.
- Set timeouts at both the application and database layers; cancel work when clients disconnect if safe.

For file uploads and processing:

- Limit received bytes and decompressed size; small compressed files can expand massively.
- Limit archive entry counts, directory depth, image pixel dimensions, and decoding duration.
- Verify actual content type rather than trusting client-sent extensions or `Content-Type` headers.
- Stream processing when possible; avoid loading entire large files into memory.
- Offload virus scanning or file conversion to workers with dedicated concurrency and timeouts.
- Enforce storage quotas, retention TTLs, and download/egress limits.

For user-supplied search expressions, filters, and content, avoid operations with unbounded complexity, such as regular expressions prone to catastrophic backtracking. Bound input length, use safe engines, or enforce execution timeouts.

## 9. API Responses When Limits Are Exceeded

When a client exceeds a rate limit or quota, return HTTP **429 Too Many Requests**. When possible, include `Retry-After` so the client knows when to retry. For example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/json
Retry-After: 30
~~~

~~~json
{
  "code": "RATE_LIMIT_EXCEEDED",
  "message": "You have sent too many requests. Please try again later.",
  "retryAfterSeconds": 30
}
~~~

When a periodic quota is exhausted, the message can explain the cycle or point to usage checking if product policy allows. Do not return internal details such as other tenants' balances, anti-fraud thresholds, dependency keys, or protection configuration details.

Choose status codes according to the cause:

- **429:** the principal exceeded a rate limit or usage quota.
- **413 Payload Too Large:** request payload exceeds allowed size.
- **503 Service Unavailable:** the system temporarily lacks capacity or a dependency is unavailable and the request cannot be processed.
- **408 Request Timeout:** receiving the request exceeded the allowed threshold.

Do not return `200` with a fake success result when an operation was rejected. For asynchronous tasks, return `202 Accepted` only after the system has accepted and durably enqueued the task; if the queue is full, reject gracefully.

Clients should respect `Retry-After`, use backoff with jitter, and avoid tight retry loops. APIs should document limits, quota units, and how to inspect usage so integrations can handle them properly.

## 10. Design Example: Report Export API

Suppose `POST /reports/exports` lets users generate a CSV file from a project's data. One request may scan multiple tables, create a large file, store it, and send a notification upon completion. The policy may include:

| Scope | Control |
|---|---|
| User | Authentication and project access permission check |
| Tenant | Daily export count quota and total export volume quota |
| Single request | Limits on filters, date range, and row count |
| Single tenant | Limit on concurrent export jobs |
| System-wide | Global worker cap and queue length cap |
| Storage | File TTL, storage quota, and download limits |
| Notification | Deduplication, quotas, and retry limits |

Processing flow:

1. Authenticate caller; extract tenant and user from a trusted principal.
2. Check project permissions and validate query parameters.
3. Calculate estimated consumption from date range, filters, and maximum row count.
4. Atomically reserve quota and one tenant concurrency slot.
5. Enqueue the job with an idempotency key into a bounded queue. If enqueuing fails, release the reservation according to defined rules.
6. Worker verifies the reservation, runs the query with timeout and row limit, then writes the file to tenant-isolated storage.
7. Record file size and actual usage; release the concurrency slot.
8. Send notification via an adapter with quotas, timeouts, idempotency, and a retry budget.
9. When TTL expires, delete the file and update freed storage capacity.

This flow addresses business permissions, cumulative quotas, concurrency, system capacity, storage, and notification costs. If you only limit `POST` requests by IP, one user can still generate many large reports across multiple IPs, or multiple users in the same tenant can exhaust all workers.

## 11. Testing Resource Controls

Testing must verify normal cases, boundary cases, and failure scenarios:

| Test Type | What to Verify |
|---|---|
| Boundary test | Requests just below, at, and above thresholds are handled properly |
| Burst test | Bursts are permitted within bucket capacity; sustained traffic does not exceed average rate |
| Concurrency test | Simultaneous requests do not exceed quota due to race conditions |
| Tenant isolation | Tenant A cannot exhaust Tenant B's quota or read Tenant B's reservations |
| Identity test | Rotating IPs, sharing NAT, or swapping API keys does not break quota scoping |
| Input abuse | Page size, batch, query depth, upload, and archive limits are all enforced |
| Dependency failure | Timeouts, 429s, 5xx responses, and dropped connections do not cause infinite retries |
| Idempotency test | Resending does not create duplicate jobs, transactions, or charges |
| Queue saturation | Full queues reject gracefully; memory does not grow unbounded |
| Budget test | Reservation, settlement, and refunds never go negative or exceed budget |
| Failover test | Behavior when the quota store or limiter service is unavailable matches policy |

During load testing, track incoming requests alongside query counts, dependency call counts, CPU, memory, queue depth, and estimated cost. A test that only checks the API returns 429 does not prove the system prevented backend amplification.

## 12. Monitoring and Abuse Detection

Monitor by endpoint, tenant, client, dependency, and time window:

- Accepted vs. rejected request rates; counts of 429, 413, and 503 responses.
- Quota usage, percentage of budget consumed, and budget burn rate.
- Dependency calls per business request; tokens, bytes, or billable units.
- Average and high-percentile cost by endpoint/tenant; detect tenants with sudden spikes.
- Queue depth, oldest job age, concurrency, and job failure rate.
- Retry counts, open circuit breakers, timeouts, and error rates per provider.
- CPU, memory, connection pools, storage usage, and bandwidth.

Set threshold and trend alerts, such as budget nearing ceiling, unusual spikes in dependency calls per request, continuously growing queues, or a single tenant occupying a large share of shared capacity. Thresholds should match normal usage patterns to avoid alert fatigue.

Logs should include correlation ID, endpoint, internal tenant ID, policy ID, reservation ID, units consumed, and decision outcome. Do not log API keys, access tokens, prompts containing sensitive data, or file contents just for quota accounting. Use metrics with controlled labels; do not put user IDs, arbitrary URLs, or unbounded input values into metric labels, as high cardinality can overload the monitoring system too.

When abuse is detected, operations teams can temporarily lower limits, disable specific expensive features, block compromised clients, reduce concurrency, halt retries, or switch to degraded mode. Each measure should have a clear scope, duration, owner, and recovery procedure.

## 13. Common Design Mistakes

1. **Limiting only by IP:** misses authenticated abuse and penalizes users sharing networks.
2. **One limit for all endpoints:** fails to reflect cost differences between data reads and heavy processing.
3. **Counting only requests:** ignores fan-out, rows scanned, tokens, bytes, and backend retries.
4. **Non-atomic quota checks:** multiple concurrent requests breach the threshold together.
5. **Unbounded queues:** shifts overload onto memory and workers.
6. **Infinite retries or multi-layer retries:** amplifies traffic and bills when dependencies degrade.
7. **No per-tenant budget:** one customer can consume the shared budget.
8. **Trusting client-sent limit data:** clients can alter tenant IDs, user IDs, or usage figures to evade policy.
9. **Ignoring ambiguous timeouts:** the server may have already performed the work even though the client received no response.
10. **No real-time cost monitoring:** incidents are discovered only after bills or vendor quotas surge.

## 14. Process for Building a Policy for an Endpoint

When adding or reviewing an endpoint, follow this sequence:

1. Describe the business action and data the endpoint accesses; identify principals and per-object permissions.
2. Map downstream processing steps, including queries, queues, storage, and external dependencies.
3. Estimate small, average, and peak request costs; identify potential amplification points.
4. Choose appropriate limiting units: requests, tokens, bytes, data rows, jobs, recipients, currency, or processing time.
5. Set rate limits, quotas, budgets, concurrency, and capacity limits on the right subjects.
6. Define reservation, settlement, quota refunds, idempotency handling, and limiter store failure behavior.
7. Specify HTTP status codes, `Retry-After`, and safe error payloads for clients.
8. Test bursts, concurrency, tenant isolation, dependency failures, and budget-exceeded scenarios.
9. Configure metrics, alerts, logs, and abuse response procedures.
10. Review periodically based on actual usage, vendor contract changes, and system capacity.

## 15. Review Checklist

- [ ] Principals, tenants, clients, and business objects requiring limits are identified.
- [ ] Endpoints are classified by cost and abuse impact.
- [ ] Rate, cumulative quota, cost, concurrency, and size/complexity limits are in place as needed.
- [ ] Counters and reservations update atomically in multi-instance environments.
- [ ] Queues, workers, timeouts, retries, and dependency calls are bounded.
- [ ] Idempotency or duplicate-prevention mechanisms exist for operations with side effects.
- [ ] Clear policies exist for when quota services or dependencies are unavailable.
- [ ] 429/413/503 responses are appropriate and clients have safe retry guidance.
- [ ] Metrics track real consumption and cost; logs contain no secrets.
- [ ] Bursts, race conditions, tenant isolation, extreme inputs, and dependency outages have been tested.

Effective resource control starts with understanding what an endpoint actually consumes. When limits are tied to the right identity, object, and cost unit—and enforced end-to-end across gateways, services, workers, and dependency adapters—an API can maintain availability and fairness even under abnormal traffic or deliberate abuse.
