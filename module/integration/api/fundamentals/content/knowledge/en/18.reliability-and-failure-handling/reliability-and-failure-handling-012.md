# Publishing Service Limits and Expected Caller Behaviors

An API can have accurate request/response docs yet remain hard to integrate if it fails to state **how often each client may call**, **when throttling kicks in**, **how long to wait**, **when retries are allowed**, **whether a timed-out request might still be processing**, and **how the service behaves under overload or dependency failure**. Callers cannot build reliable systems assuming only "HTTP 200 equals success."

Suppose a merchant syncs orders from an API every minute. During peak hours, the app fires hundreds of concurrent requests, hits **429 Too Many Requests** responses, and retries all of them immediately. That behavior drives system pressure even higher. When an API fails to publish limits, wait signals, and handling rules, both provider and caller easily create an **overload loop**.

This lesson belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module, where APIs are treated as **communication contracts between systems**. The goal is learning how to publish realistic limits, distinguish types of commitments, express failure conditions using appropriate HTTP and metadata, and build callers capable of self-throttling and recovering under non-ideal operating conditions.

## 1. Service Limits Are Part of the API Contract

A **service limit** is a constraint enforced by the provider to protect resources, ensure fairness across clients, preserve performance, and control costs. Limits can govern **request rates**, **concurrent tasks**, **payload sizes**, **processing durations**, **query ranges**, or **retained storage volume**.

A strong contract does not just throw out a maximum number; it answers **who the limit applies to, at what scope, how it is measured, and what happens when exceeded**.

### 1.1. Distinguishing Limit Types

| Limit type | Illustrative example | What callers need to know |
|---|---|---|
| **Rate limit** | 120 requests/minute | Applies per client, tenant, user, API, or combination? What window and burst rules? |
| **Periodic quota** | 100,000 requests/day | When does the period start/reset? Does waiting resolve quota exhaustion? |
| **Concurrency limit** | Max 8 in-flight tasks | Which requests occupy slots, and when are slots released? |
| **Request body limit** | Max 2 MiB JSON | Measured on which bytes? Do file uploads use a separate flow? |
| **Header/URI limit** | Cap on total headers or URI length | Risk of rejection before reaching app logic? |
| **Pagination limit** | Max 100 items/page | Reject or clamp limit? Are cursors supported? |
| **Expensive queries** | Date filter capped at 90 days | Which queries require asynchronous reporting jobs? |
| **Deadline/timeout** | Sync max 15 seconds | Is this an app, gateway, or client limit? Can work continue post-timeout? |
| **Output size or volume** | Max N records/files or N concurrent export jobs | Handled via pagination, chunking, or exports? |
| **Retention and lifecycle** | Job results kept 7 days | After expiry, can status still be checked or files downloaded? |
| **Connections and webhooks** | Max subscriptions or callback retry window | How fast must receivers ack, and how to deduplicate? |

**Numbers in this table are illustrative only**, not defaults or universal HTTP rules. An API may not enforce every type, yet any limit affecting integration must be published.

### 1.2. Technical Limits, System Capacity, and Service Commitments Differ

| Term | Core meaning | Example |
|---|---|---|
| **Limit/quota** | Constraint imposed on callers or operations | Max 120 requests/minute/client |
| **Capacity** | System throughput under defined operating conditions | Tested load level handled sustainably |
| **SLO (Service Level Objective)** | Measurable service quality target | 99.9% of valid requests below latency threshold per defined measurement |
| **SLA (Service Level Agreement)** | Service agreement specifying scope, conditions, and remedies if breached | Availability commitment under agreed terms |
| **Error budget** | Acceptable deviation from SLO during measurement window | Allowed fraction of requests missing target |
| **Operational behavior** | How API responds when throttled or failing | Returns 429 with wait hint, 503 under temporary overload |

Never call an internal SLO target a **binding SLA** without an underlying agreement. Nor should you present "system handles 1,000 RPS in benchmarks" as a quota or commitment for every client. Capacity depends on endpoint, payload size, filter complexity, region, cache hit rate, and dependencies.

## 2. Every Limit Needs Clear Scope and Measurement Rules

A statement like "API supports 100 requests/minute" is incomplete:

- Is it **100 requests per access token**, per client app, or per tenant?
- If a tenant uses multiple tokens, do their requests share one bucket?
- Do GET and POST endpoints share a budget or have separate limits?
- Does each request cost one unit, or does a 1,000-item batch cost more?
- Is it a **fixed window**, **sliding window**, **token bucket**, or another algorithm?
- Are brief **bursts** above average rate permitted?
- Do failed 4xx/5xx requests count against quota?
- Are limits fixed by service tier, or adjusted dynamically per published policy?

### 2.1. Example Published Policy Table for an API

Suppose an order management API offers an **illustrative integration tier**:

| Attribute | Illustrative rule |
|---|---|
| Rate-limited identity | Authenticated **client_id** within **tenant** |
| List rate limit | Average **120 GETs/minute**, bursts allowed per provider counter |
| Export concurrency | Max **3 concurrent export jobs** per tenant |
| List pagination | **limit** from 1 to 100; default 25 |
| JSON body | Max **2 MiB** at HTTP ingress after published decoding |
| Time-range query | Max 90 days for sync lookup; wider ranges use exports |
| Sync endpoint deadline | Target completion or error/intake reply within 15 seconds at API gateway |
| Export result age | Results retained 7 days after completion |
| Quota exhaustion | Responds with published error; creates no over-limit work |

A **120/minute** rate is a policy implemented via various algorithms. If using a token bucket, describe starting tokens, refill rate, and burst capacity appropriately; **never assume counters always reset cleanly at the top of each minute**. For daily quotas, state UTC vs. local timezone boundaries.

### 2.2. Hard Limits vs. Soft Limits

- **Hard limit:** rejected or truncated per contract when exceeded. E.g., oversized bodies may receive **413 Content Too Large**.
- **Soft or advisory limit:** provider guidance on recommended pacing or early warnings before hard enforcement; not a guarantee capacity will always reach that mark.
- **Dynamic/adaptive limit:** thresholds that shift when protecting system health or by tier. Document the principles, signals sent to clients, and stability expectations.

Upgrading service plans may raise budgets. Still, **clients should never have to read source code or probe limits by overloading the API**. Docs, config portals, or protocol metadata should provide a clear source of truth.

### 2.3. Never Confuse Limits with Authorization Boundaries

Per-tenant rate limits are **usage policies**, not authentication. Clients still need authentication and authorization for every call. Self-declared headers like **X-Tenant-Id** are insufficient to assign quota ownership unless verified via trusted auth context.

In multi-tenant environments, limits must also prevent one tenant from starving others; combine per-tenant/client quotas, concurrency caps, and resource partitioning (*bulkheads*).

## 3. Exceeded-Limit Behavior Must Be Expressed in Responses

Callers must tell apart **rate throttling**, **exhausted usage budgets**, **temporary overload**, and **structural request limit violations**. One generic "limit exceeded" message is insufficient to decide retry behavior.

### 3.1. HTTP 429 and Retry-After

**429 Too Many Requests** normally signals the caller sent too many requests within a window or limit scope. Illustrative response:

~~~http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 12

{
  "type": "https://api.example.test/problems/rate-limit",
  "title": "Rate limit exceeded",
  "status": 429,
  "code": "RATE_LIMIT_EXCEEDED",
  "detail": "Reduce request rate per applicable limit.",
  "limit_scope": "tenant_client"
}
~~~

**Retry-After** is an HTTP header holding **seconds to wait** or an **HTTP-date**; here, **12** means wait roughly 12 seconds before retrying per server guidance. HTTP does not require every 429 to carry Retry-After. When absent, clients apply their own backoff, attempt limits, and deadlines.

`code` and `limit_scope` in the body are illustrative API extensions, not standard Problem Details (RFC 9457) fields. When bodies mention quota/tenant info, ensure they never expose another organization's budgets or data.

**Retry-After is not a guarantee the next request will succeed.** By then, other requests may have consumed quota or the system may still be overloaded. Pair it with local retry caps.

### 3.2. Distinguishing Related Status Codes

| HTTP status | Common limit-related meaning | How callers should interpret |
|---|---|---|
| **400 Bad Request** | Parameter out of allowed bounds, e.g., `limit=10000` when max is 100 | Fix parameter per contract; do not retry unchanged |
| **408 Request Timeout** | Server did not receive full request within its wait limit | Do not equate with client network timeout |
| **413 Content Too Large** | Request payload exceeds what server can/will accept | Shrink payload, batch, or use supported upload flow |
| **414 URI Too Long** | URI exceeds processing limits | Shorten query or switch to another supported query method |
| **429 Too Many Requests** | Exceeded applied request rate or quota | Slow down; honor Retry-After if present |
| **431 Request Header Fields Too Large** | Header field or total header size too large | Trim unnecessary headers/tokens/cookies per contract |
| **503 Service Unavailable** | Server temporarily unable to serve, e.g., overload or maintenance | Bounded backoff; use Retry-After if provided |
| **504 Gateway Timeout** | Gateway/proxy missed upstream deadline | Upstream outcome may be uncertain; never infer rollback |
| **507 Insufficient Storage** | Insufficient capacity to store state/representation per supported context | Do not treat blindly as request quota error; consult contract |

HTTP statuses are only part of the contract. Distinguish **hard plan quota exhaustion** from **transient rate spikes**: if a daily quota is spent until tomorrow, clients should pause or reschedule rather than retrying every second. Never blindly return HTTP 429 for every memory, CPU, or disk limit.

### 3.3. 503 and Maintenance May Carry Retry-After

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: Fri, 27 Nov 2026 12:30:00 GMT

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "TEMPORARILY_UNAVAILABLE"
}
~~~

This example shows the **HTTP-date form** of Retry-After. The date is illustrative, not a real maintenance schedule. On 503, Retry-After may hint at expected downtime; clients still need deadlines and failure handling if unavailability persists.

### 3.4. Add Limit Metadata Consistently

An API may provide headers like **X-RateLimit-Limit**, **X-RateLimit-Remaining**, or **X-RateLimit-Reset** if semantics are explicitly defined. These are **vendor conventions**; never assume every API uses them or interprets them identically. If adopting **RateLimit** fields from a specification, verify the exact spec version and document calculations for clients.

Illustrative example for a custom contract:

~~~http
HTTP/1.1 200 OK
X-RateLimit-Limit: 120
X-RateLimit-Remaining: 31
X-RateLimit-Reset: 1795766460
Content-Type: application/json

{"data":[]}
~~~

Here, **X-RateLimit-Reset** is assumed to be Unix epoch seconds; in other APIs, a similarly named header means **seconds remaining**. Therefore, **never write clients that guess semantics from header names alone**.

Remaining counts are instantaneous snapshots: concurrent requests or multiple workers sharing the tenant can consume quota between response emission and the next call. Never treat **Remaining: 1** as a guarantee the next request will be accepted.

## 4. Size, Pagination, and Expensive-Work Limits

Not every limit error calls for retrying. When a request breaches a **structural hard limit**, clients must **change how they send data**, rather than waiting a few seconds and resending the exact same body.

### 4.1. Bodies, Headers, and URLs

Suppose an endpoint accepts at most 2 MiB of JSON, yet a client sends 12 MiB. The server returns **413 Content Too Large** and guides:

- Split into smaller batches if supported.
- Use an asynchronous import endpoint with allowed format and size.
- For files, use an appropriate upload protocol instead of embedding inside JSON.
- Omit redundant fields or metadata.

When publishing byte limits, clarify whether limits apply to the **decompressed body** or **wire bytes**, since compressed payloads are small in transit yet huge once expanded. Protect systems against decompression bombs, expensive parsing, and pathological schemas.

Queries containing thousands of IDs can overflow URI or header caps. If the API supports batch POST search endpoints with different input constraints, use them; **never arbitrarily switch GET to POST** if the server has not published that endpoint.

### 4.2. Pagination Is Not Just a Performance Limit

~~~http
GET /v1/orders?status=paid&limit=50&cursor=opaque_cursor HTTP/1.1
~~~

If the API publishes max **limit=100**, clients must not request 10,000 to "save HTTP calls." The server may:

1. Return **400** when `limit` exceeds allowed bounds; or
2. **Clamp** to max and report the actual applied page size.

Both can be valid intentional designs. Contracts must state which applies so callers never confuse requested size with returned count. With cursor pagination, clients should rely on **next_cursor/has_more** instead of estimated totals, and plan for expired cursors or underlying data shifts.

### 4.3. Separating Synchronous and Asynchronous Queries

An endpoint filtering 90 days may reply quickly; the same query over 5 years with heavy joins can blow deadlines and spike load. Better contract partitioning:

| Need | Suitable interface |
|---|---|
| Short lists, paged reads | GET with explicit `limit`, cursor, and timeout |
| Small aggregations within supported range | Query/aggregate endpoint with filter bounds |
| Large data exports | Create async job, get operation ID, download result when ready |
| Heavy per-tenant reports | Dedicated quotas, concurrency limits, status, and retention windows |

Returning **202 Accepted** with an operation resource prevents clients from holding HTTP connections open for minutes. Still, 202 confirms only acceptance per contract, **not report completion**.

## 5. Timeouts, Deadlines, and Indeterminate States

**Timeout** is how long a component waits before deciding it will not or cannot wait longer. **Deadline** is the final cutoff for the whole operation. Both can exist across multiple layers:

~~~mermaid
flowchart LR
    C[Client] -->|Client timeout| G[Gateway]
    G -->|Upstream timeout| A[API Service]
    A -->|Query timeout| D[(Database)]
    A -->|Dependency timeout| P[Payment Provider]
~~~

| Layer | Example | Key point |
|---|---|---|
| **Client HTTP timeout** | Stop waiting after 10 seconds | Client timing out **does not mean server stopped** |
| **Gateway timeout** | Gateway waits 12 seconds on upstream | May return 504 if upstream misses cutoff |
| **Application deadline** | API targets finishing or replying within 8 seconds | Propagate and honor time budget across dependencies |
| **Database query timeout** | Cancel slow query | Does not know whether other transactions committed |
| **Job timeout** | Background task expires after 15 minutes | Needs cancellation, retry, investigation, and terminal state policies |

Suppose the client waits **10 seconds**, while the API commits at second 9 and the response drops on the network at second 10. The client gets an exception, yet the resource **exists**. Contracts must address this explicitly, especially for payment, order-creation, or transfer POSTs.

### 5.1. One Timeout Can Mean Several Things

| Situation | What can be concluded | What cannot be concluded |
|---|---|---|
| Client failed to connect | Client received no server confirmation | Whether server received a request on another attempt |
| Client timed out waiting | Client got no outcome within deadline | Business action definitely did not run |
| Gateway returned 504 | Gateway missed upstream response | Upstream definitely rolled back |
| Server returned 408 | Server did not receive complete request in time | No intermediate layer saw any data |
| Client received 202 + operation ID | Server accepted per contract | Operation eventually succeeded |
| Client received 201 after committed write | Resource created within published scope | Search index or reports updated instantaneously |

**Transport failures can leave outcomes undetermined for callers.** Contracts should explain **looking up status via request ID/operation ID**, or retrying with **`Idempotency-Key`** for the same intent when supported.

### 5.2. Designing Cross-Layer Deadlines

A common mistake: client has a 5-second deadline yet the server calls three dependencies **each with a 5-second timeout** plus independent retries. Work drags on long after the client gave up.

Suppose an API request targets max 8 seconds total:

~~~text
Illustrative budget: 8,000 ms
  Auth and input validation: 300 ms
  Resource data queries: 1,000 ms
  Dependent service calls: 4,000 ms
  Persist results and build response: 1,000 ms
  Variance reserve: 1,700 ms
~~~

These numbers are illustrative, **not universal recommended configs**. The idea is budgeting the entire flow and **never starting work likely to overrun remaining deadline**. In supporting stacks, propagate cancellation and deadlines downstream; still, **sending cancel signals never guarantees rolling back already-executed side effects**.

When publishing timeouts, distinguish **synchronous endpoint wait time**, **maximum job runtime**, and **latency targets**. A 2-second p95 SLO does not mean every request gets killed at second 2.

### 5.3. Callers Need Outcome Lookup After Timeouts

Example job creation with deduplication key:

~~~http
POST /v1/exports HTTP/1.1
Idempotency-Key: export-client42-20261127-01
Content-Type: application/json

{"from":"2026-11-01","to":"2026-11-27"}
~~~

If the response vanishes, the client **must not immediately fire a new POST with a completely different key**. Retry with **the same key and intent** if idempotency is guaranteed, or look up via a saved operation reference. Contracts must specify key retention, payload immutability, and in-flight handling.

## 6. Retries Require Clear Conditions, Budgets, and Ownership

Retries recover transient faults yet can **amplify incidents**. If 100 clients all retry 3 times when a server slows down, load spikes right when capacity is lowest.

### 6.1. Not All Errors Can Be Retried Verbatim

| Response or symptom | Auto-retry? | Notes |
|---|---|---|
| **429** rate limit exceeded | Conditional | Honor Retry-After; retry only within deadline and quota |
| **503** temporary overload | Conditional | Backoff, jitter, attempt cap; avoid synchronized bursts |
| **502/504** at gateway | Conditional | For writes, require idempotency and unknown-outcome checks |
| **408** from server | Conditional | Check method, partial request receipt, and contract |
| **400/422** invalid params | Usually **no** | Fix the request |
| **401** missing/expired token | Never blind retry | Run credential refresh if allowed |
| **403** missing permissions | Usually **no** | Fix permissions/policy; speeding up retries helps nothing |
| **409/412** conflict | Never unconditional verbatim retry | Read latest state, reconcile version or business rules |
| **413/414/431** | **No** with same payload | Shrink size or switch to supported call pattern |
| **Timeout without HTTP response** | Depends on method and idempotency | Uncertain whether server executed side effects |

**GET** generally has safe semantics (not designed to mutate business state), making bounded read retries appropriate. **PUT** and **DELETE** are idempotent in intended HTTP semantics, yet still require checking actual side effects and concurrency preconditions. **POST** creating resources, charging payments, or sending notifications must never retry arbitrarily without deduplication.

### 6.2. Backoff, Jitter, and Deadlines

A client policy might use:

~~~text
base_delay = 500 ms
max_delay = 8,000 ms
max_attempts = 4 (including initial call)
total_deadline = 20,000 ms

delay_cap(attempt) = min(max_delay, base_delay * 2^(attempt-1))
delay = random_uniform(0, delay_cap(attempt))  # illustrative full jitter
~~~

This is an **illustrative policy**, not a universal default. **Jitter** keeps clients from retrying in lockstep. With Retry-After, clients treat server wait guidance as a floor to honor per contract; if waiting exceeds the deadline, **stop and report incomplete status** rather than retrying early.

Before retrying, answer three questions:

1. **Could retrying duplicate side effects?** Payment POSTs need IDs/idempotency and status lookups.
2. **Do time budget and attempt allowance remain?** Retries must never run forever.
3. **Is the server asking to shed load?** Honor 429/503/Retry-After and cut concurrency.

### 6.3. TypeScript Example for a Bounded GET Retry

This example is solely for **read-only GETs**, never verbatim for side-effecting POSTs:

~~~typescript
function retryAfterMilliseconds(
  header: string | null,
  nowMs: number
): number | null {
  if (header === null) return null;
  const value = header.trim();
  if (/^[0-9]+$/.test(value)) {
    const seconds = Number(value);
    return Number.isFinite(seconds) ? seconds * 1000 : null;
  }
  const atMs = Date.parse(value);
  return Number.isFinite(atMs) ? Math.max(0, atMs - nowMs) : null;
}

function sleep(ms: number): Promise<void> {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function getWithRetry(
  url: string,
  initialDeadlineMs = 15000
): Promise<Response> {
  const deadlineAt = Date.now() + initialDeadlineMs;
  const maxAttempts = 4;

  for (let attempt = 1; attempt <= maxAttempts; attempt++) {
    const remaining = deadlineAt - Date.now();
    if (remaining <= 0) throw new Error("GET_DEADLINE_EXCEEDED");

    let response: Response | undefined;
    let transientError: unknown;
    try {
      // Example assumes runtime supports AbortSignal.timeout.
      response = await fetch(url, {
        method: "GET",
        signal: AbortSignal.timeout(Math.min(4000, remaining))
      });
    } catch (error) {
      transientError = error;
    }

    if (response?.ok) return response;

    const retryableStatus =
      response?.status === 429 || response?.status === 503 ||
      response?.status === 502 || response?.status === 504;
    const retryable = transientError !== undefined || retryableStatus;
    if (!retryable || attempt === maxAttempts) {
      throw new Error(
        response ? "GET_HTTP_" + response.status : "GET_NETWORK_FAILURE"
      );
    }

    const retryAfter = retryAfterMilliseconds(
      response?.headers.get("Retry-After") ?? null,
      Date.now()
    );
    const cap = Math.min(8000, 500 * 2 ** (attempt - 1));
    const jitterDelay = Math.floor(Math.random() * cap);
    const delay = retryAfter === null
      ? jitterDelay
      : Math.max(retryAfter, jitterDelay);
    if (delay >= deadlineAt - Date.now()) {
      throw new Error("GET_RETRY_BUDGET_EXCEEDED");
    }
    await sleep(delay);
  }
  throw new Error("GET_ATTEMPTS_EXHAUSTED");
}
~~~

This TypeScript snippet demonstrates **attempt limits, total deadline, Retry-After, and jitter**. Production code must also forward caller cancellation, separate timeouts from non-retryable network faults, guard redirects against untrusted origins, properly consume/close response bodies, and emit telemetry per policy. Clients must never treat Retry-After as **permission to exceed rate limits**; it merely sets a wait floor.

### 6.4. Multi-Layer Retries Multiply Traffic

If the client retries 3 times, gateway retries 3 times, and a backend service retries 3 times, **one initial intent can generate dozens of downstream calls** depending on where failures happen. Never allow every layer to retry independently.

Across an integration chain, assign a **primary retry-owning layer**, share deadlines, cap total attempts, and forbid retrying writes at layers ignorant of idempotency. An overall **retry budget** stops amplification when systems slow down.

## 7. Overload, Backpressure, and Resource Protection

When capacity runs short, dumping every incoming request into unbounded queues spikes latency, exhausts memory, and causes even viable requests to fail. **Backpressure** communicates or enforces slowdown so senders reduce rate, lower concurrency, wait, or shift to another path.

### 7.1. Common Protective Mechanisms

| Mechanism | Goal | Caller behavior to prepare |
|---|---|---|
| **Rate limiting** | Cap request volume per time unit | Pace calls, track quota budgets, handle 429 |
| **Concurrency limit** | Cap simultaneous in-flight tasks | Keep bounded pools/queues, wait for slots or handle rejections |
| **Load shedding** | Drop excess work under overload | Accept 503/429, back off, trim non-essential calls |
| **Bounded queue** | Avoid unbounded request buildup | Never assume every request was queued |
| **Circuit breaker** | Temporarily pause calling failing dependencies | Use fallback or temporary notice; never spam probes |
| **Bulkhead** | Isolate resources by workload or tenant | Prevent heavy jobs from stalling all endpoints |
| **Caching and request coalescing** | Cut valid repeated queries | Respect freshness and permissions; never cross-serve tenant caches |
| **Async jobs** | Move long work off interactive requests | Track operation ID and terminal state |

These mechanisms do not replace one another. A client **circuit breaker** is not license to ignore errors; it stops adding load temporarily and tests recovery controllably. Providers also need **load shedding** instead of queueing until the entire service crashes.

### 7.2. Limiting Contention Across Request Classes

One API might serve:

- Low-latency order GETs for user screens.
- High-integrity order-creation POSTs.
- Expensive summary report GETs.
- Multi-million-row worker exports.

Sharing one unbounded worker pool with a single rate limit lets reporting jobs starve transactional calls. Use **dedicated pools, per-workload concurrency limits, per-tenant quotas, or controlled priorities**. Still, the contract must state when requests get rejected vs. queued.

**Business priorities** should be appropriately transparent; never imply "every request runs immediately" merely because the API accepted the TCP connection.

### 7.3. Clients Need Local Rate Limiters and Bounded Queues

If a client runs 20 workers sharing one credential and each worker independently sends 120 requests/minute, total load vastly exceeds the 120 req/min limit for that credential. **Clients must throttle at the exact scope the server meters**, such as a shared counter or queue per client/tenant.

A solid strategy:

1. Schedule requests against the integration identity's shared budget.
2. Bound both in-flight requests and queue depth.
3. On 429, pause pulling new tasks appropriately and slow pacing.
4. On 503, apply backoff/circuit breakers at the dependency boundary.
5. When backlogs grow large, prioritize critical work, shed load, or surface lag rather than accumulating unbounded queues.
6. Persist checkpoints for large sync jobs so they resume cleanly after outages.

Bounded queues must define full-queue behavior: reject intake, spill to durable queues, or signal upstream sources to slow down. **Never silently drop work** while reporting "accepted" unless contractually permitted.

## 8. Controlled Graceful Degradation When Dependencies Fail

An API may depend on shipping, search, product recommendations, or payments. When one fails, not every endpoint has to die; yet not every operation may return fake data or report partial success.

### 8.1. Distinguishing Graceful Degradation from Data Distortion

| Scenario | Acceptable degradation | Unacceptable degradation |
|---|---|---|
| Product recommender fails | Omit suggestions; keep returning core product info | Fabricate prices or stock to fill UI |
| Search index lags updates | Declare eventual consistency; allow authoritative GET by ID | Claim search results contain all newest writes |
| Thumbnail service fails | Return approved fallback placeholder | Return link pointing to another tenant's file |
| Payment status unknown | Return pending/unknown state and reconciliation path | Report paid or failed without evidence |
| Email service fails | Enqueue notification in outbox for retry if supported | Skip silently while reporting email sent |
| Summary analytics fails | Serve cached numbers labeled **as_of** if allowed | Present stale numbers as live exact truth |

**Graceful degradation must uphold security and business invariants.** Never skip authentication, tenant isolation, or write preconditions merely due to overload. Payment flows demanding strict reconciliation must **fail closed or transition to unknown/pending** instead of fabricating outcomes.

### 8.2. How Does an API Declare Degraded Data?

Example returning core order info without delivery estimate, using contract extensions:

~~~json
{
  "data": {
    "id": "ord_901",
    "status": "confirmed"
  },
  "meta": {
    "degraded": true,
    "unavailable_features": ["delivery_estimate"],
    "data_as_of": "2026-11-27T08:00:00Z"
  }
}
~~~

Here, **data_as_of** must be clearly defined: which fields it covers, source timestamp, and potential drift. If an endpoint never promised partial data, returning 200 with missing fields breaks clients; return a temporary error instead of mutating schemas silently.

Clients must know which fields are **mandatory** for decisions and which are **optional**. For example, never finalize fulfillment off stale inventory estimates if policy requires a confirmed reservation first.

## 9. Data Consistency, Freshness, and Result Lifecycles

Service limits cover more than traffic; callers must understand **how newly written data becomes visible**, how far replicas lag, and how long results persist.

### 9.1. Read-After-Write Behavior

Suppose an order-creation POST returns 201 and the client immediately calls list GET. If the list reads an asynchronously updated search index, the new order may not appear yet.

| Client need | What contract must publish |
|---|---|
| **GET by ID right after 201** | Is read-your-writes guaranteed, and from which source? |
| **Search and list endpoints** | Uses async replica/index? Expected freshness and lag? |
| **Counts/aggregates** | Exact snapshot count, approximation, or cached? |
| **Webhooks/events** | Possible duplicates, reordering, or delay? Dedup and version handling? |
| **Exports** | Point-in-time snapshot or live-mutating query during export? |

**A completed write does not automatically mean every read path reflects it instantly.** With replicas or materialized views, APIs must specify the source of truth, expected lag, and how clients track progress.

### 9.2. Retention and Token/Operation Lifetimes

Publish lifetimes for:

- **Cursors**: how long valid, and whether bound to tenant/filters/snapshot?
- **Operation status**: how long queryable after job completion?
- **Export files**: how long download URLs remain valid and how long files are stored?
- **Idempotency-Key**: window during which same-key requests match the same intent?
- **Webhook event history**: replay support or timestamp reconciliation?
- **Client secrets/access tokens**: expiration and revocation per identity contract?

Never conflate these lifetimes. A signed download URL expiring in 15 minutes does not mean the file gets deleted after 15 minutes. An expired idempotency record does not permit duplicating an earlier financial charge; business invariants and reconciliation still govern.

## 10. Publishing Specific, Measurable SLIs, SLOs, and SLAs

When a partner asks "Is the API reliable?", **99.9%** means nothing without stating **which metric is measured, over which requests, and over what window**.

- **SLI (Service Level Indicator):** actual measured quantity, such as valid request success ratio or latency.
- **SLO (Service Level Objective):** target value for an SLI over a defined window.
- **SLA (Service Level Agreement):** formal agreement specifying targets, scope, exclusions, and remedies when breached per agreed terms.

### 10.1. Example of a Well-Defined SLO

An illustrative statement:

> Over a rolling 30-day window, the objective is **99.9%** of valid production **GET /v1/orders/{id}** requests succeeding, measured at the authenticated API gateway. Client-caused responses like 400 invalid input, 401 missing token, or 403 insufficient permission do not count as service availability errors under this formula. Handling of quota 429s and dependency 5xxs is specified in the measurement definition.

Such statements carry real meaning only when publishing:

1. **Request population**: production, endpoint class, tenant, region, and API version?
2. **Denominator**: all requests or eligible requests excluding client faults?
3. **Numerator**: qualifying successes, e.g., expected 2xx/3xx; which 5xx excluded?
4. **Time window**: 30-day rolling vs. calendar month, timezone, aggregation method?
5. **Measurement method**: client-side, load balancer, or gateway, and request completion point?
6. **Exclusions**: does maintenance leave SLO/SLA intact, and under what terms?
7. **Status publishing**: status page, dashboard, periodic reports, incident notices?

**Never assume every 429 is a service outage.** If a client exceeds published quotas, 429 reflects normal enforcement. Yet if an unannounced limit cut throttles normal traffic unexpectedly, that integration failure warrants investigation. Separate **policy-compliant rejections** from **failing committed service levels**.

### 10.2. Availability Ratio Differs from Latency

An API can return 200 on nearly every request while taking 30 seconds each. Hence define separate SLIs for **latency**, such as fraction of valid requests finishing under 1 second or defined **p95/p99** percentiles.

| Metric | Need reflected | Watch-outs |
|---|---|---|
| **Availability / success ratio** | Valid results returned within expectations? | Status classification and timeout rules must be explicit |
| **Latency p50/p95/p99** | Typical vs. tail experience | Never confuse average latency with p99 |
| **Per-endpoint error rate** | Which operations fail most? | Separate client 4xx from server 5xx contextually |
| **Throttling rate** | How often are clients rate-limited? | Separate fair quota hits from misconfigurations |
| **Queue wait / job age** | How long until background jobs start and finish? | 202 does not mean instant execution |
| **Data freshness lag** | How far replicas/search lag behind primary? | State source and measurement point |
| **Recovery time** | How long to recover from incidents? | Operational goals differ from per-request protocol guarantees |

### 10.3. RTO/RPO for Disaster Recovery Requirements

If contracts cover major outage recovery, you may need:

- **RTO (Recovery Time Objective):** target time to restore service after severe disruption.
- **RPO (Recovery Point Objective):** acceptable data-loss window upon recovery, usually expressed as the point in time to which data recovers relative to failure.

For instance, a 5-minute RPO **does not mean every request sent gets processed in 5 minutes**. It governs data-loss bounds in defined recovery scenarios. Any SLA containing RTO/RPO must specify triggers, scope, and measurement. Never claim a 5-minute RPO solely from a 5-minute backup cron without tested recovery drills.

### 10.4. Error Budgets Are Not Permission to Break the API

With a 99.9% 30-day success SLO, the remaining **0.1%** is the allowed error margin per measurement rules — the error budget. It helps balance velocity against reliability, never authorizing ignoring security, losing funds, or corrupting data invariants. One severe integrity failure can be unacceptable even at tiny error rates.

## 11. Communicating Maintenance, Incidents, and Limit Changes

Limits and operational behaviors must not live only in static docs. When changing rate limits, scheduling downtime, or moving endpoints to async, partners need to know **when it takes effect, which clients are affected, and what changes are required**.

### 11.1. Notification Types to Distinguish

| Type | Minimum info callers need |
|---|---|
| **Planned maintenance** | Expected start/end, timezone, affected regions/endpoints, whether writes remain open |
| **Ongoing incident without ETA** | Impacted scope, symptoms, status tracking channel, temporary workarounds |
| **Temporary capacity reduction** | Reduced limit/concurrency and pacing adjustments |
| **Permanent quota change** | Old/new thresholds, scope, effective date, migration path |
| **Timeout or pagination changes** | Affected endpoints, whether clients must adjust deadlines/limits or switch to async |
| **Data freshness degradation** | Which source/index lags and where authoritative lookups live |
| **Version deprecation** | Deprecated/sunset dates, transition terms, replacement endpoints |

A **status page** helps partners follow incidents, yet does not replace per-request HTTP responses. Likewise, promise "30 days' advance notice" only when operationally achievable with explicit emergency exceptions defined.

### 11.2. Avoid Breaking Clients When Tightening Limits

Dropping an API from **1,000 items/page** to **100 items/page** breaks clients that assumed 1 request got everything. Safer rollout:

1. Publish new limits and effective dates.
2. Instruct clients to check **next_cursor/has_more** instead of hardcoding old page sizes.
3. Provide transition windows when feasible.
4. Monitor requests using old limits and clarify rejection behavior upon cutover.
5. Never silently alter types, field names, or meanings of existing metadata.

When shortening synchronous timeouts, offer async job/operation APIs for long work rather than forcing clients to simply wait longer. When altering pagination, account for old bookmarks/cursors and expiry rules.

### 11.3. Shared Responsibility Between Both Sides

| API provider | API caller |
|---|---|
| Publish limits, scopes, statuses, and wait guidance | Configure schedulers, concurrency, and local rate limiters |
| Return accurate HTTP errors and consistent metadata | Separate transient errors from non-retryable faults |
| Protect resources via quotas, bounded queues, load shedding | Implement backoff/jitter, deadlines, retry budgets, bounded queues |
| Support idempotency or result lookup for sensitive operations | Reuse keys for the same intent; avoid duplicate side effects |
| Publish freshness, retention, and job states | Handle eventual consistency, expired cursors, and pending jobs |
| Monitor and communicate incidents/major changes | Track statuses, save checkpoints, alert, and recover cleanly |
| Protect tenants, credentials, and audits | Protect tokens and avoid leaking data via logs/caching |

Resilience is a **shared responsibility**. Servers should not force clients to guess retry rules, and clients must not blame the server for everything and retry infinitely.

## 12. Writing a "Service Limits & Failure Behavior" Page for Your API

Integration documentation can gather these details in one easy-to-find reference:

### 12.1. Illustrative Contract Template

| Section to publish | Example content |
|---|---|
| **Service scope** | Production Order API, supported operating regions |
| **Quota identity** | Per authenticated tenant + `client_id` pair |
| **Rate / burst** | 120 GETs/minute, max burst per explicitly documented mechanism |
| **Concurrency** | Max 3 export jobs/tenant |
| **Max request size** | 2 MiB JSON after decoding per published rules |
| **Pagination** | Default limit 25, max 100; opaque time-bounded cursor |
| **Timeout** | Sync endpoints enforce explicit deadlines and timeout rules |
| **Error handling** | 429: slow down; 503: temporarily unavailable; 413: resize payload |
| **Retry guidance** | Bounded GET retries; POST requires idempotency/status lookup |
| **Retry-After** | May return delta-seconds or HTTP-date; no guarantee next request succeeds |
| **Async workflow** | POST creates operation, GET tracks `processing/succeeded/failed` |
| **Data consistency** | Which endpoints guarantee read-your-writes; index/reporting lag bounds |
| **Retention** | Lifetimes of operations, export files, cursors, and idempotency records |
| **Service objectives** | SLIs/SLOs and measurement point; SLAs if formally contracted |
| **Incidents & changes** | Status page, maintenance notices, quota change schedule, support channels |

Publish only values **actually implemented, measured, or formally committed**. Never paste illustrative numbers into real contracts without load-testing system capacity.

### 12.2. Example Error Reference Table Clients Can Code Against

Give clients an actionable decision table, not just a list of status codes:

| Signal | Contract meaning | Client action | Look up outcome before retry? |
|---|---|---|---|
| **429 + Retry-After** | Rate limit exceeded in defined scope | Pause sends across quota scope, then slow down | Yes, if a write request might have partially processed per contract |
| **503** | Service temporarily unavailable | Backoff/jitter; possibly pause and enqueue locally | For side-effecting POSTs: yes |
| **413** | Payload exceeds size limit | Split batches / switch upload protocol | Pointless to resend identical payload |
| **504** | Gateway upstream timeout | Mark outcome unknown; query status | **Yes** for sensitive writes |
| **202 + Location** | Operation accepted | Track operation; do not duplicate job | Never create a new operation just to "check" |
| **409/412** | Conflict/precondition mismatch | Read fresh state, re-evaluate | Usually yes, especially on write conflicts |
| **Bodyless 5xx** | Transient error without details | Rely on status, retry budget, and idempotency | Yes if business state could be uncertain |

For error bodies, use a consistent structured schema (such as Problem Details where suitable) with **error codes**, safe descriptions, and secret-free **request_id**s. **Gateways can return HTML or empty bodies**, so clients must handle HTTP statuses safely without assuming JSON always parses.

## 13. Contract Testing Under Limits and Failures

Published limit docs are credible only when the system enforces them accurately. Testing must simulate not only application bugs, but **overload, disconnects, failovers, full queues, and concurrent clients**.

| Test case | Expected |
|---|---|
| 120 req/min within published scope | Permits/rejects matching documented algorithm and burst |
| Multiple workers sharing one credential exceed rate | Limit metered jointly across the exact scope, not per worker |
| Two tenants spike simultaneously | Zero quota bleed or data leaks; isolation holds |
| 429 with Retry-After | Header uses valid format; client parses and waits |
| 429 without Retry-After | Client applies bounded backoff, no infinite loop |
| Retry-After exceeds deadline | Client stops retrying or defers work controllably |
| Oversized body | Rejected per contract; no unintended partial execution |
| Oversized header/URI | Proper error returned; no crashes or resource spikes |
| `limit` above maximum | Server returns 400 or clamps per published behavior |
| Heavy query exceeds sync bounds | Returns limit error or shifts async per contract; never hangs forever |
| Client timeout after server commit | Lookup or same-key retry works; zero duplicate transactions |
| Gateway returns 504 after upstream processes | Caller does not assume unexecuted |
| 202 returned then worker crashes | Operation stays durable, recovers, status remains observable |
| Queue full under overload | Never silently drops accepted work; rejects per policy |
| Client/gateway/downstream all auto-retry | Total load stays bounded within designed budget |
| One dependency unavailable | API degrades or fails closed per feature contract |
| Search index lags writes | API behaves within declared consistency bounds |
| Cursor, operation, or export expires | Contracted response and recovery path |
| Outage spans quota reset boundary | Does not reset/duplicate tasks improperly; checkpoint recovery works |
| Published SLOs | Recomputable from telemetry matching numerator/denominator definitions |
| Logs on 429/503 or timeout | No leaked tokens/sensitive bodies; request ID enables tracing |

### 13.1. Load Tests Must Reflect Mixed Workloads

Measuring lightweight GETs on one test account misses bottlenecks from write POSTs, complex filters, or exports. Scenarios should vary read/write ratios, payload sizes, tenant counts, burst shapes, cold caches, slow downstreams, and concurrent callers sharing quotas.

Track **p50/p95/p99 latency**, error/throttling rates, CPU/I/O, connection counts, queue depth, job lag, and timeout rates. Never present benchmark metrics as production guarantees if workloads and environments differ.

### 13.2. Inject Faults at Every Boundary

For an order-creation POST, sever connections at each boundary:

~~~text
T0: Client sends request
T1: Gateway receives and forwards request
T2: API verifies permissions and quotas
T3: DB commits or records operation
T4: API constructs HTTP response
T5: Client receives response
~~~

Failures at **T3–T5** leave callers without replies even though the resource exists. Idempotency or status lookup contracts must recover cleanly without duplicates. Failures before **T3** must still avoid unintended side effects; across multiple services or jobs, verify each boundary separately.

### 13.3. Measure Retry Policy Safety

Count more than successful retries. Verify:

- Do retries raise error rates or clog queues further?
- Are **total deadlines** and max attempts strictly respected?
- Do retries ever create duplicate orders, payments, or emails?
- After 429, do all workers sharing the **quota scope** actually slow down?
- During prolonged 503s, do clients drop low-priority load and preserve checkpoints?
- When circuit breakers open, do apps report honest status instead of faking success?

A client that behaves fine in calm conditions yet spirals out of control during outages endangers both sides.

## 14. Applied Scenario: Syncing Orders Before and During Peak Hours

An e-commerce platform exposes an API to a partner's accounting system. Illustrative contract:

- **120 GETs/minute per client_id + tenant**, with published burst rules.
- **Max limit 100 orders/page**, expiring cursors.
- **3 concurrent export jobs/tenant**, tracked by operation ID.
- **429** may carry Retry-After; temporary overload may return **503**.
- **Export POST** supports `Idempotency-Key` with a published TTL.
- Export files kept **7 days** post-completion.
- Order lists read from a search index lagging writes per eventual consistency.

The accounting app runs **10 workers**, each sending 50 GETs/minute with no shared local rate limiter. Upon any 429, every worker retries after exactly one second. Meanwhile, a 12-month export times out, prompting the scheduler to submit 5 more jobs with **different Idempotency-Keys**. The accounting app sees newly created orders missing from the list and assumes orders were lost.

**Questions:**

1. What total rate are the 10 workers attempting to generate? Why must throttling match the **shared quota scope**?
2. Why does synchronized retrying after one second worsen things? How should Retry-After, jitter, deadlines, and retry budgets be used?
3. On the timed-out export request, what real states might exist? Why never launch new jobs with new keys?
4. When the server returns 202 with an operation ID, which states must the client wait for before downloading?
5. Does the list missing a new order prove the database lost it? Which source should the client check?
6. If the API cuts max page limit from 100 to 50, what contract and client pagination updates are needed?
7. If a 99.9% SLO is required, what details must be specified before measuring it?

**Reference solutions:** 10 workers × 50 req/min = **500 GETs/min**, exceeding the illustrative **120 GETs/min** per client and tenant. The client needs a shared scheduler/quota limiter, lower concurrency, and jittered backoff; Retry-After does not guarantee next-attempt success. The export timeout leaves an **unknown outcome** — the job may be accepted or finished; keep the same idempotency key or look up the operation ID. 202 does not mean export finished. The list may lag due to search indexing, so check operation status or read the resource directly with stronger guarantees. Reducing max page size must be announced, and clients must follow `next_cursor` rather than assuming old page sizes. SLOs are measurable only after defining endpoint scope, eligible requests, error rules, and measurement windows.

## 15. Summary: Providers Must Specify Clearly; Callers Must Handle Properly

A reliable API contract goes well beyond endpoints and JSON schemas:

1. **Publish clearly scoped limits:** rate, quota, concurrency, payload, query bounds, pagination, deadlines, and data retention.
2. **Use clear HTTP statuses and metadata:** 429, 503, 413, 504, Retry-After, structured error codes, and matching recovery paths.
3. **Never equate timeouts with rollbacks:** for writes, provide idempotency and outcome lookup when responses drop.
4. **Bound retries and concurrency:** backoff, jitter, retry budgets, deadlines, bounded queues, and backpressure.
5. **Declare degradation and consistency:** what may be missing, freshness, pending states, and lookup retention.
6. **Separate objectives from agreements:** SLIs, SLOs, SLAs, measurement rules, incident notices, and breaking changes.
7. **Test all published behaviors**, especially under load, failover, duplicate requests, deadlines, and dependency outages.

**Core principle:** A reliable API never promises zero failures; it **publishes enforceable limits**, emits clear signals when conditions shift, and gives callers ways to **throttle down, retry safely, look up outcomes, or stop cleanly** without compromising integrated system integrity.
