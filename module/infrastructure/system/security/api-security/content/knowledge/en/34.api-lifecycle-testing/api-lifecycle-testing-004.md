# Rate limit, quota, and resource exhaustion tests

API security is not only about checking whether a single request is valid. An endpoint may authenticate and authorize properly yet still be abused by sending too many requests, crafting CPU-intensive requests, holding connections open too long, uploading oversized data, requesting continuous exports, or triggering many downstream calls. Consequences can include exhausting threads, connection pools, memory, queues, storage, bandwidth, or third-party service budgets.

Three control groups must be distinguished:

- **Rate limit:** limits request rate or request cost within a time window.
- **Quota:** limits total usage over a period, such as call count, exported record count, or daily/monthly upload volume.
- **Resource limit/admission control:** limits concurrent work in flight, input size, processing time, depth/complexity, and resources allocated to a request.

Testing must prove these limits operate properly per endpoint, principal, client, and tenant; while also verifying the system still serves legitimate users during bursts, sustained load, or when a group of clients exceeds thresholds. Do not merely count 429 statuses: observe latency, CPU, memory, database pool, queue depth, downstream calls, and cross-tenant fairness.

## 1. Distinguish rate limit, quota, and resource exhaustion

These concepts are related but do not replace one another:

| Control | Question answered | Example |
|---|---|---|
| Rate limit | Within one unit of time, how many times may a client call? | 60 requests/minute/client |
| Quota | Over an entire period, how much total may a client consume? | 100,000 API units/month/tenant |
| Concurrency limit | How many jobs can run concurrently? | Max 5 running exports/tenant |
| Request size limit | How much data may a single request carry? | JSON body max 1 MiB |
| Work/time budget | How much time/CPU may a single request consume? | 3-second deadline, max query cost 100 |
| Storage quota | What is the total stored volume allowed? | 10 GiB file storage/tenant |
| Queue/admission limit | How many jobs may be queued? | Max 200 pending jobs |

An endpoint can have a rate limit and still suffer resource exhaustion if each request triggers a very expensive query. Conversely, a single large request may be size-limited while a client sends thousands of small requests. Multiple limit layers suited to each operation's cost and behavior are needed.

### 1.1. Example of how limits work together

An export API may simultaneously enforce:

- Max 5 export creation requests per minute per user.
- Max 20 exports per day per tenant.
- Max 2 concurrent running exports per tenant.
- Max 100,000 rows per export.
- Max processing time of 60 seconds.
- Max total result file size of 500 MiB.
- Max 10 pending jobs in the tenant's queue.

With only a 5 requests/minute rate limit, a client could submit 5 huge exports per minute and still exhaust workers. With only a concurrency limit, a client could create unbounded queued jobs. The design must combine rate, total volume, size, and active work.

## 2. Identify endpoints and units to limit

Do not apply the same threshold to every endpoint. Reading from cache has a different cost than complex searches, file uploads, report generation, or calling payment services.

Classify endpoints by characteristics:

| Endpoint group | Primary risks | Limits to consider |
|---|---|---|
| Authentication/login | Credential stuffing, brute force | Per account, IP/network, device/risk signal, and global |
| OTP/password reset | Spam, SMS/email exhaustion | Per account, destination, IP, and sending budget |
| Read/list/search | CPU/DB-intensive queries, enumeration | Request rate, page size, query cost, timeout |
| Write/mutation | Spam, duplicate side effects | Rate, idempotency, business quota |
| Bulk/export | CPU, memory, DB, storage, queue | Concurrency, row count, output size, job quota |
| File upload | Bandwidth, storage, scan workers | File size, count, tenant storage quota, scan concurrency |
| URL fetch/integration | Outbound connections, SSRF, downstream cost | Host policy, request rate, bytes, timeout, concurrency |
| GraphQL | Query depth/complexity and batching | Depth, cost score, alias/batch count, execution time |
| Webhook | Retry storms, queue exhaustion | Per-source rate, concurrency, payload size, retry budget |
| Admin/maintenance | Broad impact | Role-specific rate, approval, global guardrails |

### 2.1. Choose the right rate-limit key

Limits can be keyed along one or more dimensions:

- Verified principal/user ID.
- OAuth client ID or API key ID.
- Verified tenant ID.
- Endpoint or route group.
- IP address/network for unauthenticated requests.
- Workload identity for service-to-service traffic.
- Resource ID when operations on a single entity must be capped.
- Global service budget to protect overall system capacity.

A real policy may require all buckets simultaneously: per-user, per-tenant, per-endpoint, and global. A request is accepted only if budget remains in every required bucket.

Do not rely solely on IP for authenticated users: many users may share a NAT/proxy, impacting legitimate users. Conversely, do not rely solely on user ID if attackers can create many accounts. Choose keys according to the threat model and reliable identification capabilities.

### 2.2. Only trust forwarded IPs from trusted proxies

Headers such as §X-Forwarded-For§ or §Forwarded§ can be forged by clients. Use only addresses overwritten or verified by proxies/load balancers inside the trust boundary. If the backend is directly reachable, prevent clients from spoofing forwarded headers to bypass rate limits or cause false blocking of others.

Normalize IPv4/IPv6 and address representations consistently. Never treat client-sent headers as identity or proof of location.

### 2.3. Tenant fairness

A purely global limit can let one large or abusive tenant consume the entire service capacity. Verify:

- One tenant cannot exhaust another tenant's quota.
- One rate-limited client does not prevent other tenants from using the service.
- Tenants on different tiers receive their published quotas.
- Creating multiple API keys within the same tenant does not multiply quota if quota is scoped per tenant.
- Switching tokens or client IDs does not bypass tenant-bound quotas when policy requires it.

## 3. Rate limiting algorithms

### 3.1. Fixed window counter

Counts requests in each fixed window, e.g., 60 seconds. Once the counter reaches the threshold, rejects until the next window.

Advantages are simplicity, low cost, and ease of distribution. The drawback is boundary bursting: a client can send nearly its full quota at the end of one window and continue immediately at the start of the next window, creating double the load in a short span.

### 3.2. Sliding window log

Stores timestamps of requests within the recent interval and counts requests still inside the window. This is more accurate than fixed window but consumes more memory and storage operations.

### 3.3. Sliding window counter

Combines counters from the current and previous windows, weighted by elapsed time. This approximation reduces boundary bursts without storing every request's timestamp.

### 3.4. Token bucket

A bucket has a maximum capacity of B tokens and refills at a rate of r tokens/second. Each request consumes one or more tokens.

- Allows bursts up to the bucket capacity.
- Long-term rate is bounded by the refill rate.
- Can assign different costs to different operations.

For example, a bucket with 20 tokens refilling at 2 tokens/second: a client can burst up to 20 cost units when the bucket is full, then receives an average of 2 additional units per second.

### 3.5. Leaky bucket/GCRA

Leaky bucket or Generic Cell Rate Algorithm (GCRA) smooths output rate at a steady pace, suitable when flattening bursts. Understand the exact implementation and burst tolerance before writing tests; do not assume all algorithms behave identically at boundaries.

### 3.6. Weighted rate limit

Not every request carries the same cost. Costs can be assigned:

| Operation | Illustrative cost |
|---|---:|
| GET metadata from cache | 1 |
| Search with simple filter | 2 |
| Search with multiple conditions | 5 |
| Export 10,000 rows | 20 |
| Upload and scan large file | By bytes/processing budget |

Clients are limited by total cost rather than just request count. The cost model must be calibrated from profiling and measurement; do not use illustrative numbers as production thresholds.

## 4. Designing period-based and business quotas

Quotas usually have different reset periods than rate limits:

- Per minute/hour: prevents bursts and short-term abuse.
- Daily/monthly: caps total output or cost.
- Lifetime/contract: caps based on service plan or agreement.
- Resource quota: total storage, webhook count, API key count, or job count.
- Budget: caps currency or billable units for downstream providers.

### 4.1. Quotas must bind to the business entity

If a tenant has multiple users and API keys, tenant quota must typically aggregate across all users/keys. If quota binds per individual API key, a client can create multiple keys to multiply limits. Define clearly whether quota belongs to user, client, subscription, tenant, or organization.

### 4.2. Handling resets and timezones

Use UTC time and explicit period rules. Avoid resetting based on client-supplied timezones. Test end-of-period boundaries, leap days, months of varying lengths, and mid-period subscription/tier changes.

If quota is re-allocated on plan upgrades, define whether prior usage is carried over or reset. Prevent race conditions where concurrent requests drive quota negative or overshoot the allowance.

### 4.3. Quota reservation and commit

For resource-intensive or billable operations, a two-step flow may be required:

1. Reserve budget before starting work.
2. Commit actual usage upon completion.
3. Release the reservation if the request fails before consuming resources.
4. Provide reconciliation for timed-out/crashed jobs so reservations do not hang indefinitely.

Design idempotency for retries. A request retried due to a network timeout should not consume quota or create side effects twice if it shares the same idempotency key and payload.

## 5. Responses when limits are exceeded

When a client exceeds a rate limit, HTTP typically uses §429 Too Many Requests§. §Retry-After§ may be returned as seconds or an HTTP-date when the retry window is known.

Example:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 10
RateLimit-Limit: 60
RateLimit-Remaining: 0
RateLimit-Reset: 10
Cache-Control: no-store
~~~

Fields §RateLimit-Limit§, §RateLimit-Remaining§, and §RateLimit-Reset§ can follow RFC 9333 if implemented with the standard's exact semantics. Align units and bucket scope so clients understand which policy the reset applies to.

### 5.1. Do not disclose internals

Responses should indicate safely how long the client should wait or which quota was exhausted. Do not return system-wide configuration, other tenants' request counts, Redis keys, internal IPs, or algorithm details that could aid evasion.

### 5.2. Distinguish 429 and 503

- §429§: request rejected because the client/user/tenant exceeded rate or quota policy.
- §503§: service currently cannot accept more work due to overload or unavailable dependencies, optionally with Retry-After if appropriate.

Do not use 429 to mask all backend errors. Do not return 200 with a "rate limited" body because clients, proxies, and monitoring will misinterpret the request as successful.

### 5.3. Caching and retries

429 responses should generally avoid being stored by shared caches and served to other users. Use appropriate cache directives, typically §Cache-Control: no-store§ when the response contains principal-scoped limit state.

Clients should back off with jitter and respect Retry-After. Servers should test retry storms: many clients retrying at the exact same instant can trigger a new burst. Immediate or infinite retries should be discouraged.

## 6. Resource limits beyond request counts

Rate limiting alone cannot stop infrequent but overly expensive requests. Design resource budgets per vector:

| Resource | Limits to consider | Signals to monitor |
|---|---|---|
| CPU | Query cost, parser complexity, execution budget | CPU time, utilization |
| Memory | Body size, decompression, result size, buffers | Heap/RSS, GC, OOM |
| Threads | Request concurrency, blocking calls | Active threads, queue wait |
| Database | Query timeout, connection pool, rows scanned | Pool saturation, slow queries |
| Network | Upload/download bytes, outbound calls | Throughput, open connections |
| Storage | Per-file/per-tenant quota, temp disk | Used bytes, inodes/temp space |
| Queue | Pending jobs, per-tenant backlog | Queue depth, age |
| Downstream | Call rate, concurrency, retry budget | Provider latency/errors/cost |
| Parser | Depth, item count, regex/format complexity | Parse time, failures |
| Streaming | Duration, idle timeout, max bytes | Active streams, bytes sent |

### 6.1. Request body and decompression limits

Limit both transmitted body size and post-decompression size. A small compressed payload can expand into huge data. Set limits for:

- Content-Length if present and actual bytes read.
- Multipart total size and per-part size.
- Part count, field name length, and filename length.
- Decompressed size and compression ratio when compression is supported.
- JSON nesting depth, array length, and string length.
- Upload duration and minimum transfer rate if mitigating slow uploads.

Do not trust client-declared Content-Length alone. Read streams with a byte counter and abort when exceeding the limit.

### 6.2. Pagination and bulk operations

Enforce page size caps; never let clients pass §limit=100000000§. For bulk APIs:

- Limit elements per batch.
- Validate each element.
- Limit total cost and execution time.
- Enforce authorization on every object.
- Limit concurrent batches.
- Use asynchronous jobs for large workloads with quotas and expiry.
- Return partial results per an explicit contract rather than holding requests open indefinitely.

### 6.3. Search and GraphQL complexity

Search can trigger large table scans or costly filter combinations. Limit filter count, sort fields, wildcards, date ranges, page sizes, and execution timeouts.

For GraphQL, limit query depth, complexity/cost, alias count, batch operations, and resolver fan-out. Request rate limits alone do not stop a single query from invoking thousands of resolvers.

### 6.4. Regex and parsers

Avoid regexes susceptible to catastrophic backtracking on client-controlled input. Limit input length, pick safe engines, set timeouts, or use linear-time algorithms. XML/JSON/document parsers must limit depth, entity expansion, node count, size, and execution time.

### 6.5. Outbound calls and retry amplification

One inbound request can fan out into multiple outbound calls. Limit fan-out, timeouts, concurrency, and retry budgets. Use circuit breakers/bulkheads so one slow dependency does not exhaust threads or connection pools. Avoid nested retries across multiple services where a single request multiplies into dozens of downstream calls.

## 7. Distributed rate limiting and common failure points

In multi-instance systems, counters held only in per-instance memory can let total requests exceed the threshold by the number of replicas. Determine where policies are enforced:

- API gateway/edge for early throttling and ingress protection.
- Application/service for limits by principal, tenant, object, or business cost.
- Shared store or distributed limiter to synchronize counters across replicas.
- Database/transactional quota ledger for quotas requiring accuracy and auditing.
- Queue/admission controller for limiting asynchronous work.

### 7.1. Atomicity and race conditions

Concurrent requests may read the same remaining balance and all get accepted. Counters or token reservations need proper atomic operations. Run parallel tests around thresholds to detect overshoot.

For billable quotas, use appropriate transactions/idempotency/reconciliation; eventually consistent cache counters may be insufficient when strict non-overshoot by even a single unit is required.

### 7.2. Store unavailable: fail-open or fail-closed?

If Redis or the quota service goes down, the system needs an explicit policy:

- Fail-open preserves availability but drops limits and opens cost/DoS exposure.
- Fail-closed protects resources but may reject legitimate users.
- Hybrid can apply low local emergency limits, circuit breakers, and stricter caps on sensitive endpoints.

No single choice fits every API. Decide based on risk, cost, and criticality; test slow stores, timeouts, failovers, and lost counter state.

### 7.3. Ensure every entry point is limited

Check direct service addresses, alternate hostnames, older API versions, internal ingresses, gateway routes, and admin endpoints. If limits exist only at the gateway while upstream remains directly reachable, clients can bypass them. If limited on only one route, aliases or other methods may go unprotected.

## 8. Controlled testing workflow

Rate limit and resource exhaustion tests must have clear boundaries. Use dedicated local or staging environments, synthetic data, test accounts/tenants, and observable thresholds. Do not generate load against production or third-party services without an approved load test plan and execution window.

### 8.1. Pre-run preparation

1. Document expected policy: key, limit, window, burst, quota period, concurrency, and response.
2. Identify target endpoints, versions, tenants, clients, and test credentials.
3. Bound the test tool itself: request rate, duration, VUs, byte volume, and stop conditions.
4. Run a low-load baseline to measure normal latency and resource usage.
5. Enable dashboards/metrics for API, gateway, database, queue, cache, and downstream.
6. Designate someone authorized to abort the test and define how to roll back/reset quota fixtures.
7. Verify tests send no real email/SMS, create no real payments, and call no billable providers.

### 8.2. Ramp load in steps

Do not start with massive load. Step up under control:

- Baseline: below threshold to verify normal flows.
- Boundary: exact threshold and one additional request.
- Burst: rapid requests within designed burst capacity.
- Sustained: hold rates near/above threshold for a short, predefined duration.
- Recovery: stop requests and verify recovery, quota reset, and Retry-After.

Each step needs stop criteria: latency exceeding safe thresholds, sharp spikes in error rates, CPU/memory/DB pool nearing saturation, monotonically growing queues, or dependencies returning errors.

## 9. Rate limit test categories

### 9.1. Boundary tests

For a policy of 10 requests per 60 seconds, verify:

- Initial requests within the limit are accepted.
- The subsequent request is rejected according to the published algorithm and semantics.
- Reset/refill happens at the expected time.
- Retry-After matches the wait duration.
- Rejected requests consume no further business resources or create side effects.

For token buckets, test burst capacity and refill rate; do not apply fixed-window rules to other algorithms.

### 9.2. Burst and sustained load

Burst tests verify the system permits bursts up to capacity and rejects excess. Sustained tests verify long-term throughput does not exceed refill/average rates. Measure accepted requests, rejected requests, latency, and resources.

### 9.3. Parallel/concurrency tests

Send concurrent requests around the threshold to verify atomicity. For concurrency limits, hold several requests/jobs active and submit more; the system must enforce the defined queue/reject policy and release slots when jobs complete or time out.

### 9.4. Key isolation and fairness

Use two users, two API keys, and two tenants:

- User A exceeding limits does not block user B if policy isolates them.
- Two API keys in the same tenant do not double the tenant quota.
- One tenant exceeding quota does not starve other tenants beyond expected global protection.
- Anonymous traffic cannot spoof trusted IPs to bypass or trigger blocks.
- Refreshing tokens or rotating credentials does not reset quota if bound to the same principal/tenant.

### 9.5. Method, route, and version bypasses

Test intended variations within test scope:

- GET/POST/PATCH/DELETE on the same resource.
- Route aliases or trailing slashes if supported by the router.
- Old and new API versions.
- Batch endpoints instead of single requests.
- GraphQL batching/aliases if applicable.
- Managed alternate hostnames/ingresses.

The goal is verifying policies bind to the right operation/cost rather than an easily bypassed single URL string.

### 9.6. Spoofing rate-limit identity

Send forged headers like §X-Forwarded-For§ or custom client IDs from the test client. Verify the gateway trusts forwarded metadata only from trusted proxies, and principal/tenant come from verified credentials. Changing headers must not let a client bypass thresholds or block other users.

## 10. Quota and concurrency test categories

| Test group | Scenario | Expected outcome |
|---|---|---|
| Daily/monthly quota | Consume up to threshold then add one unit | Excess rejected per policy |
| Tenant aggregation | Multiple users/keys in the same tenant consume together | Usage summed per tenant if tenant-scoped |
| Reset boundary | Call immediately before/after UTC reset time | Quota period calculated consistently |
| Tier change | Switch plans after partial quota consumption | Published upgrade/downgrade rules applied |
| Concurrent reservation | Multiple requests grab the final quota unit simultaneously | No overshoot due to races |
| Failed job | Job fails before consuming resources | Reservation released per policy |
| Retry/idempotency | Resend identical request after timeout | No double charge or duplicate side effects |
| Concurrent jobs | Concurrency cap reached, submit another job | Rejected or queued per policy |
| Queue cap | Queue reaches limit | Does not grow unbounded; returns appropriate status |
| Revoked client | Client/API key revoked | Cannot continue consuming quota via old credential |
| Shared IP | Multiple legitimate users behind NAT | Not falsely blocked unless intentionally shared-limited |
| New account/key | Create new identity to evade limits | Tenant/global quotas remain enforced |

## 11. Resource exhaustion tests by vector

Rate limit tests must combine with resource tests. Start with small inputs and ramp gradually while monitoring resources; do not try to crash the service.

### 11.1. Body size and decompression

- Send bodies just below, equal to, and above the limit.
- Test missing or spoofed Content-Length with stream bytes exceeding the cap.
- Test multipart payloads with many parts and a single oversized part.
- Test compressed bodies exceeding the limit after decompression.
- Verify early abort without buffering the full body in memory or creating unbounded temp files.

### 11.2. Pagination, search, and query cost

- Page size just below/above max.
- Complex filter/sort combinations.
- Overly broad date ranges.
- Expensive wildcard or prefix searches.
- GraphQL depth/aliases/batches exceeding budget.
- Do query timeouts and cancellations actually stop database work?

Inspect rows scanned, query duration, DB connections, and cache hit rates. An API response timing out while the query keeps running in the database can continue draining the pool.

### 11.3. Upload, scan, and storage

- Files just below/above size limits.
- Concurrent uploads and multipart chunks.
- Tenant hitting storage quota.
- Slow scanner or full scan queue.
- Aborted mid-stream uploads.
- Temp files and incomplete multipart uploads cleaned up.
- Retried file uploads do not create duplicate objects or double charges.

### 11.4. Export and background jobs

- Row counts, file counts, and output byte caps.
- Per-user/per-tenant/global concurrency.
- Job timeouts and cancellation.
- Queue caps, worker saturation, and retry budgets.
- Requester's permissions revoked before job completes.
- Output expiry and cleanup.
- Retries with the same idempotency key do not spawn duplicate jobs.

### 11.5. Slow requests and connection exhaustion

Test slow uploads, slow response-reading clients, keep-alive, and long-lived streams. Configure read/write/idle timeouts and cap concurrent connections/streams. Ensure one client cannot hold threads or connections indefinitely.

### 11.6. Downstream dependencies

Use mocks/stubs in staging to simulate slow, failing, or retryable-status dependencies. Verify timeouts, circuit breakers, bulkheads, retry budgets, and queues do not amplify load. Do not stress-test real billable providers.

## 12. k6 example for a bounded rate-limit test

The snippet below illustrates a short test with fixed rate and duration. The example runs 20 iterations/second for 30 seconds, totaling roughly 600 requests. Lower the rate for smaller staging environments; only run when test policy is clearly configured and the endpoint is a safe fixture.

~~~javascript
import http from 'k6/http';
import { Counter } from 'k6/metrics';

const limited = new Counter('rate_limited');
const accepted = new Counter('accepted');
const unexpected = new Counter('unexpected_status');

export const options = {
  scenarios: {
    controlled_rate_test: {
      executor: 'constant-arrival-rate',
      rate: 20,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 10,
      maxVUs: 20
    }
  },
  thresholds: {
    rate_limited: ['count>0'],
    unexpected_status: ['count==0']
  }
};

const baseUrl = __ENV.BASE_URL;
const token = __ENV.TEST_TOKEN;

if (!baseUrl || !token) {
  throw new Error('BASE_URL and TEST_TOKEN must be provided by the test environment');
}

export default function () {
  const response = http.get(baseUrl + '/api/test/rate-limited-resource', {
    headers: {
      Authorization: 'Bearer ' + token
    },
    tags: {
      test: 'controlled-rate-limit'
    }
  });

  if (response.status === 429) {
    limited.add(1);
  } else if (response.status >= 200 && response.status < 300) {
    accepted.add(1);
  } else {
    unexpected.add(1);
  }
}
~~~

The script must be tuned to the real policy. If the server allows 20 requests/second, seeing zero 429s is not a bug; set the test rate above the threshold under control. Do not embed real tokens in source or logs; CI should inject secrets via secret environment variables. Do not run infinite loops or omit duration/VU caps.

Example execution, with BASE_URL and TEST_TOKEN safely supplied in the test environment:

~~~bash
k6 run rate-limit-test.js
~~~

Also inspect Retry-After/RateLimit response headers, status distribution over time, actual request count, dropped iterations, and resource dashboards. A test that hits 429 yet exhausts the database pool or leaves queues unrecovered is still a failure.

## 13. Metrics and evaluation criteria

Collect at minimum:

| Group | Metrics |
|---|---|
| Traffic | Requests/sec, accepted/rejected, route/client/tenant |
| Limiter | Remaining tokens, quota usage, reset time, limiter errors |
| Latency | p50/p95/p99, time-to-first-byte, queue wait |
| Application | CPU, heap/RSS, GC pause, active threads |
| Database | Active/idle pool, wait time, query duration, timeouts |
| Queue | Depth, oldest age, enqueue/dequeue rate, retries/dead-letter |
| Storage | Bytes, temp usage, incomplete upload count |
| Network | Active connections, bandwidth, outbound call count |
| Downstream | Latency, errors, retries, circuit state, and cost |
| Fairness | Accepted/rejected rates by tenant/client/tier |

### 13.1. Pass/fail criteria

A policy test should have explicit criteria:

- Requests within limits are served within SLO.
- Requests exceeding rate/quota are rejected with the right status and Retry-After.
- No overshoot beyond defined tolerance.
- One tenant does not consume another tenant's quota.
- Concurrency and queues do not exceed caps.
- Memory, CPU, DB pool, and connections do not grow unboundedly.
- When load stops, the system recovers within target time.
- No duplicate side effects or double charges.
- Limiter store failures follow fail-open/fail-closed policy.
- Metrics/logs contain no credentials or sensitive data.

Do not use 429 counts alone as pass criteria. A limiter might return 429 properly while still executing the request behind the scenes, or falsely reject all clients due to a wrong key.

## 14. Common mistakes during testing

| Observation | Possible cause | How to verify |
|---|---|---|
| Each replica allows the full quota | Local in-memory counters, not shared | Test across multiple instances |
| Occasional limit overshoot under concurrency | Non-atomic counters/reservations | Parallel boundary tests |
| Rotating API key grants fresh quota | Quota bound to wrong identity | Test multiple keys in the same tenant |
| Spoofed IP header bypasses limit | Trusting client-supplied forwarded headers | Send spoofed headers via public edge |
| 429 returned yet DB still runs query | Limiter placed too late or async work already started | Trace request to DB/workers |
| Rate limit works yet exports fill queue | Missing concurrency/queue caps | Job exhaustion test |
| Retries create multiple transactions | Missing idempotency | Replay with the same idempotency key |
| Small gzip request spikes memory | Only compressed bytes limited | Test decompressed size |
| API times out yet DB query continues | Downstream work not cancelled | Monitor queries after timeout |
| Tenant A impacted by tenant B | Only global quota or key collision | Tenant fairness test |
| Limiter store outage allows all requests | Fail-open without emergency cap | Chaos test limiter dependency |
| Limiter store outage halts entire API | Overly broad fail-closed | Test policy per endpoint/risk tier |

## 15. Testing after changes and across the API lifecycle

Rate limits and quotas are part of the API contract. Changes to endpoints, versions, auth models, pricing, tiers, or backends can invalidate old policies.

Before each release, check:

- Do new routes have default policies or were they missed?
- Do old versions and aliases share necessary limits?
- Did auth principal changes alter limiter keys?
- Do query/export cost changes require weight adjustments?
- Do gateway and application share the same client/tenant definitions?
- Do quota migrations preserve current usage?
- Does the new policy break client retry/backoff or SDKs?
- Are 429 responses and reset headers compatible with clients?
- Do feature flags or rollbacks restore limiter state properly?
- Are metrics/dashboards and alerts updated?

Do not silently change limits or reset quotas mid-period if consumer contracts require notice. Use versioning or policy IDs to trace decisions and explain why a request was limited.

## 16. Pre-release checklist

- [ ] Every endpoint is classified by cost and sensitivity.
- [ ] Rate limits exist per principal/client/tenant/route with appropriate global guardrails.
- [ ] Quotas bind to the right business entity; multiple keys do not unintentionally multiply quotas.
- [ ] Burst, sustained rate, concurrency, and queues have separate limits.
- [ ] Distributed counters/reservations have appropriate atomicity.
- [ ] Forwarded IPs are trusted only from verified proxies.
- [ ] 429 responses, Retry-After, and RateLimit metadata have consistent semantics.
- [ ] Request size, decompression, page size, batch count, and query complexity are capped.
- [ ] CPU/time, DB pool, threads, streams, storage, and downstream calls are budgeted.
- [ ] Uploads, scans, exports, and background jobs have concurrency/queue/expiry limits.
- [ ] Retries have backoff budgets and idempotency for side effects.
- [ ] Limiter store unavailability has tested fail-open/closed or emergency policies.
- [ ] Boundary, burst, sustained, parallel, fairness, spoofing, and bypass tests exist.
- [ ] Metrics cover latency, rejections, CPU, memory, DB, queues, and downstream.
- [ ] Stop conditions, recovery tests, and zero real side effects/billing occur during tests.
- [ ] API contracts, SDKs, and consumers are evaluated when limits/quotas change.

Rate limits cap request rate, quotas cap total usage, and resource budgets cap cost and active work. An API must combine these layers by principal, tenant, endpoint, and cost; testing boundaries, bursts, concurrency, distribution, fairness, and every resource vector. Good outcomes prove over-limit requests are blocked before causing side effects, other users remain fairly served, and the service recovers after load—not merely proving that 429 statuses appeared.
