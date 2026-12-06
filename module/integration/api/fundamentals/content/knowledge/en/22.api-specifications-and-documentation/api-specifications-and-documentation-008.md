# Publishing Limits, Pagination, Retries, Idempotency, and Compatibility

An enterprise integrates an order API with its ERP system. In testing, developers read `GET /orders` and create orders via `POST /orders`. Because the specification includes complete JSON schemas, the team assumes integration is done. Once live in production, failures emerge one after another:

- A sync job drops orders because docs never explained **pagination ordering and cursor validity**.
- A partner sees `429` and retries immediately, piling load onto an exhausted quota.
- A payment-creation request times out after the server commits; the client sends a brand-new request and risks **recording two transactions**.
- The API alters a monetary field or enum without notice, so legacy apps **still parse JSON cleanly yet misinterpret values**.
- The gateway caps request bodies at 64 KiB, whereas docs state 128 KiB.

The gap here is not missing payload examples—it is a **missing operational and recovery contract**. Well-documented APIs answer: *how fast can I call, how big can a request be, how do I traverse all records, when should I retry, how do I prevent duplicate effects, and how do I prepare when contracts evolve?*

This lesson belongs to the **Specifications and Documentation for Integration** chapter in `INTEGRATION_API_FUNDAMENTALS`. The module treats APIs as **communication contracts between systems**, spanning HTTP request–response and data formats through errors, versioning, security, reliability, performance, and compatibility. Here we focus on **publishing** five critical operational rule sets—limits, pagination, retries, idempotency, and compatibility—so callers can build and verify resilient integrations.

**All endpoints, quotas, TTLs, and application error codes in this lesson are illustrative policies for a hypothetical API**, not mandatory HTTP standards. Before publishing in production, calibrate them against your SLOs, capacity, privacy requirements, and consumer commitments.

## 1. Learning Objectives

After completing this lesson, you will be able to:

- Distinguish **OpenAPI/reference docs**, **developer guides**, and **operational/lifecycle policies**, knowing where each detail belongs.
- Author limit tables specifying **units, scope, defaults/maxes, quota accounting, and threshold responses**.
- Publish **offset/cursor pagination**, stable sorting, consistency semantics, and cursor lifecycles.
- Specify **retry policies** by HTTP status, operation type, `Retry-After`, backoff, jitter, and deadlines.
- Publish **`Idempotency-Key`** rules: scope, fingerprinting, replay, conflicts, in-progress states, TTLs, and reconciliation paths.
- Define **compatibility/versioning/deprecation** policies usable by existing clients.
- Link documented promises to **contract tests, HTTP examples, telemetry, and release workflows**.

## 2. API Documentation Is More Than a Request/Response List

A minimal description:

```http
GET /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json

{"items":[{"id":"ord_2048"}]}
```

This response is insufficient for production consumers. They also ask:

| Client question | What the contract must publish |
|---|---|
| How many orders can one GET return? | `limit` default/max and response-size caps |
| Is order guaranteed? | Sort order, tie-breakers, `NULL` ordering |
| Is there more data? | `nextCursor`, `hasNextPage`, or next links |
| How long is a cursor valid? | Scope, expiry, and error codes |
| What if new data arrives between pages? | Snapshot/keyset semantics and guarantee limits |
| On `429`, can I retry immediately? | Quota rules, `Retry-After`, and retry strategy |
| Does a POST timeout mean no order was created? | Uncertain outcome; requires idempotency/status lookup |
| Will resending the same request run twice? | Idempotency keys and business uniqueness |
| Is adding a new enum safe for my client? | Compatibility policy and consumer fallbacks |
| When will v1 be retired? | Deprecation/sunset dates and migration guides |

**Documentation is an observable promise**, not a snapshot of handler code. If handlers allow `limit=100` while the gateway blocks anything above 50, the docs are still wrong.

## 3. Three Complementary Documentation Layers

```mermaid
flowchart TD
  A["Integration contract"] --> B["Machine-readable spec<br/>OpenAPI / JSON Schema"]
  A --> C["Developer guides<br/>quickstart / recipes / failure modes"]
  A --> D["Lifecycle policies<br/>limits / versions / changelog / support"]
  B --> E["Validators, codegen, reference"]
  C --> F["Integration flows and recovery"]
  D --> G["Operations and migration processes"]
  E --> H["Contract tests"]
  F --> H
  G --> H
```

**Specifications** define paths, methods, parameters, schemas, statuses, and headers. **Developer guides** teach interaction sequences and error recovery. **Operational policies** publish quotas, timeouts, version support timelines, SLOs, and agreed exceptions.

Never bury retry policies solely inside SDK source code or one-off emails to a customer. Keep an **authoritative source with version, owner, update date, and matching tests**.

## 4. Illustrative System: Orders API v1

Endpoints used throughout this lesson:

| Operation | Endpoint | Characteristics |
|---|---|---|
| List orders | `GET /v1/orders` | Cursor pagination, tenant-scoped |
| Get order | `GET /v1/orders/{orderId}` | Supports ETag |
| Create order | `POST /v1/orders` | Side-effecting, requires `Idempotency-Key` |
| Inspect operation | `GET /v1/operations/{operationId}` | Reconciles uncertain outcomes |
| Create export job | `POST /v1/order-export-jobs` | Long-running async task |
| Inspect export job | `GET /v1/order-export-jobs/{jobId}` | Polls status and artifact |

Shared baseline (illustrative):

```text
Base URL: https://api.example.test
Authentication: OAuth 2.0 Bearer token
Representation: JSON UTF-8
Timestamps: RFC 3339 with explicit UTC offset
Authorization: per-tenant + per-resource + per-field
Errors: application/problem+json with stable machine code
```

Real product docs should specify sandbox vs production credentials, scopes, and environments—never exposing internal database hosts, real tokens, or webhook signing keys.

## 5. "API Limits" Span Multiple Boundaries

| Limit category | Example policy | Scope / unit |
|---|---|---|
| HTTP rate | 120 requests/minute | Per client application and tenant |
| Business actions | 100 order creations/minute | Combined across versions per tenant |
| Work cost | 1,000 work units/minute | Based on estimated cost |
| Concurrency | 8 in-flight requests | Per tenant/client, plus global cap |
| Page size | `limit` 1–100 | Per collection read |
| Batch size | 50 IDs | Per batch request |
| Request body | Max 128 KiB | Raw bytes per gateway policy |
| Response body | Max 2 MiB | After field selection/expansion |
| Query complexity | Max 2 expansions | Per query |
| Request deadline | 5 seconds | Per synchronous operation |
| Idempotency retention | Minimum 24 hours | Per key/operation scope |
| Async jobs | Max 2 concurrent jobs | Per tenant |
| Job artifact retention | 48 hours after completion | Per job result |

**This table is illustrative only.** Providers must state whether numbers are fixed or vary by plan tier, whether defaults differ per endpoint, what time window applies, and how callers observe remaining budgets.

### A Bare Number Like "100" Is Not Enough

Writing only "100 requests/minute" leaves out critical rules:

- Is 100 counted per **user, token, client ID, or tenant**?
- Is the window fixed, sliding, or token-bucket?
- Is there a separate burst allowance?
- Do failed requests, retries, and pagination calls consume quota?
- Do `/v1` and `/v2` share the same quota?
- Does a 50-item batch count as 1 request or 50 work units?
- Do limits tighten dynamically under overload?

These are **contract terms**, not hidden implementation details.

## 6. Per-Request Bounds Differ from Time-Window Quotas

Suppose max `limit` is 100:

```http
GET /v1/orders?limit=500 HTTP/1.1
```

`limit=500` **violates a per-request constraint**. Waiting a minute will not make it valid. By contrast, `limit=50` is valid yet may still be rejected once the time-window quota is exhausted.

| Scenario | Illustrative response | Right client action |
|---|---|---|
| Page size above max | `422 PAGE_SIZE_LIMIT_EXCEEDED` | Lower `limit` |
| JSON body exceeds 128 KiB | `413 REQUEST_TOO_LARGE` | Shrink or split payload |
| URI too long | `414 URI_TOO_LONG` | Redesign query or use POST endpoint |
| Filter/expand too complex | `422 QUERY_COMPLEXITY_LIMIT` | Simplify query |
| Caller quota exhausted | `429 REQUEST_RATE_LIMITED` | Back off and honor `Retry-After` |
| Concurrent job slots full | `429 JOB_CONCURRENCY_LIMIT` | Poll existing jobs and wait |
| System capacity saturated | `503 SERVICE_OVERLOADED` | Fail fast or bounded retry |

**HTTP does not force every business limit onto one single status code.** What must stay consistent is **HTTP status + machine code + reason + remediation action**.

### Hard Limits, Work Costs, and Runtime Controls Work Together

Even a 50-ID request can overload backends if each ID expands thousands of child rows. Pair hard item limits with weighted work costs, output byte caps, concurrency limits, deadlines, and backpressure.

## 7. Publishing a Usable Public Limits Table

| Endpoint group | Illustrative policy | Error | Notes |
|---|---|---|---|
| `GET /v1/orders` | `limit` default 20 / max 100 | `422 PAGE_SIZE_LIMIT_EXCEEDED` | Cursor scoped to filter/sort |
| `POST /v1/orders` | 100 order creations/min/tenant | `429 ORDER_WRITE_QUOTA` | Retries must preserve key |
| GET resources | 120 reads/min/client-tenant | `429 REQUEST_RATE_LIMITED` | API versions share budget |
| Query expands | Max 2 relations/request | `422 QUERY_COMPLEXITY_LIMIT` | Separate nested data limit |
| Request body | 128 KiB | `413 REQUEST_TOO_LARGE` | Bytes, not 128,000 JSON characters |
| Export jobs | 2 concurrent jobs/tenant | `429 JOB_CONCURRENCY_LIMIT` | Status endpoint stays callable |
| General overload | Capacity-based | `503 SERVICE_OVERLOADED` | May include `Retry-After` |

Document **tier/plan variations**, how to request higher quotas legitimately, and advance notice windows before tightening committed limits—without exposing internal server pool sizes or infrastructure secrets.

## 8. `429` and `Retry-After`: Implementable Example

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/request-rate-limited",
  "title":"Too many requests",
  "status":429,
  "code":"REQUEST_RATE_LIMITED"
}
```

Documentation must explain:

- `429` indicates **quota exceeded in a published scope**, not malformed JSON.
- `Retry-After: 30` specifies waiting roughly **30 seconds** before retrying.
- The header uses either **delta-seconds** or an **HTTP-date**.
- Waiting does not guarantee the next attempt will succeed.
- If the open request deadline has only 2 seconds left, **do not wait and retry on that open request**.
- When multiple clients hit `429`, apply jitter/fairness so they do not wake up in lockstep.
- If the header is absent, use policy backoff rather than tight retry loops.

HTTP-date example:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: Sat, 28 Nov 2026 08:00:00 GMT
```

That is an **absolute timestamp**, not seconds. Parse HTTP-dates properly and account for clock skew.

### Other Quota Headers

APIs often emit `RateLimit-*` or `X-RateLimit-*` headers, yet **names and units are not uniform across all systems**. If your API emits them, document every header name, quota scope, reset semantics, behavior when multiple limits overlap, and precedence when `Retry-After` is also present. A `remaining` count is informational only—**never a guaranteed capacity reservation**.

## 9. Request-Count Quotas vs Weighted Work Cost

Example weighted work-cost calculation:

```text
Fixed per-request cost  = 1
Simple order read       = 1
Order read with expand  = 5

Batch of 40 expanded orders:
  1 + 40 × 5 = 201 work units
```

If the cap is 200 work units per request, the batch fails even though it is **one HTTP POST**. Docs can publish cost dimensions and examples without disclosing proprietary tuning weights, enabling callers to reduce work by dropping expands, shrinking batches, splitting into async jobs, or simplifying queries.

### Fairness and Security

Callers must not multiply quotas simply by switching API versions or rotating keys. Bind rate/weighted quotas to verified actors/tenants while keeping resource authorization independent. Error responses must never reveal another tenant's resources or quota usage.

## 10. Why Pagination Contracts Matter

Collections can hold millions of orders. Returning everything at once risks bandwidth, timeouts, memory exhaustion, and DB saturation. Simply adding `limit` is not enough.

Documentation must answer:

1. Offset/page-number or cursor/keyset pagination?
2. Default and maximum `limit`?
3. What is the **deterministic sort order** and tie-breaker?
4. How are `nextCursor` or `hasNextPage` interpreted?
5. Which filter, sort, tenant, and permission contexts bind the cursor?
6. When does a cursor expire and what error returns?
7. What guarantees apply when records are inserted or deleted between pages?
8. Is `totalCount` exact or estimated?
9. Can cursors serve as long-term sync checkpoints?
10. How should clients handle network errors or duplicates across pages?

**Never promise a consistent collection snapshot** if the backend merely runs keyset queries over live mutating data.

## 11. Offset Pagination: Pattern and Limits

```http
GET /v1/orders?page=3&pageSize=20 HTTP/1.1
Authorization: Bearer <access-token>
```

```json
{
  "items":[{"id":"ord_041"},{"id":"ord_042"}],
  "page":3,
  "pageSize":20,
  "hasNextPage":true
}
```

Specify whether `page` is 0- or 1-indexed, default sorting, how `totalCount` is computed, and maximum offset caps.

**Live-mutation drift:** if sorted `createdAt DESC`, a newly inserted order after page 1 shifts offsets forward—causing subsequent pages to repeat an already-seen item or skip an item. Snapshots require a dedicated mechanism.

## 12. Cursor Pagination: Full Example

```http
GET /v1/orders?limit=3&status=confirmed HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "items":[
    {"id":"ord_2048","status":"confirmed","createdAt":"2026-11-27T08:00:00Z"},
    {"id":"ord_2047","status":"confirmed","createdAt":"2026-11-27T07:55:00Z"},
    {"id":"ord_2046","status":"confirmed","createdAt":"2026-11-27T07:50:00Z"}
  ],
  "pageInfo":{
    "limit":3,
    "nextCursor":"opaque_cursor_v1_abcd",
    "hasNextPage":true
  }
}
```

Next page:

```http
GET /v1/orders?limit=3&status=confirmed&cursor=opaque_cursor_v1_abcd HTTP/1.1
Authorization: Bearer <access-token>
```

**Cursors are opaque tokens**: clients store and replay them verbatim without decoding, modifying, or treating them as resource IDs. A contract may publish:

| Attribute | Example |
|---|---|
| Page size | Integer 1–100, default 20 |
| Sort | `createdAt DESC, id DESC` |
| End of pages | `nextCursor: null` |
| Cursor scope | Tenant, filter, sort, and authorization context |
| Lifetime | 24 hours in this example |
| Invalid cursor | `400 INVALID_CURSOR` |
| Expired cursor | `410 CURSOR_EXPIRED` |
| Dataset mutations | Keyset traversal; **no snapshot guarantee unless explicit** |

Returning `410` for expired cursors is an **illustrative convention**, not mandatory across all cursor APIs.

## 13. Stable Ordering and Tie-Breakers

Two orders can share the exact same `createdAt`; sorting by timestamp alone creates non-deterministic page boundaries. Contracts should define:

```text
ORDER BY createdAt DESC, id DESC
```

Illustrative SQL keyset query:

```sql
SELECT id, status, created_at
FROM orders
WHERE tenant_id = :authorized_tenant_id
  AND status = :status
  AND (
    created_at < :cursor_created_at
    OR (created_at = :cursor_created_at AND id < :cursor_id)
  )
ORDER BY created_at DESC, id DESC
LIMIT :page_size_plus_one;
```

This SQL is illustrative only and not portable across all databases, collations, or null orderings. Always bind cursors to their scope and verify/store them server-side so callers cannot tamper with tenants or filters.

**Pagination takeaway:** sort order, scope, expiry, and consistency guarantees must be published alongside the `nextCursor` schema—never left implicit in code for consumers to guess.

## 14. Filters, Sort, Permissions, and Cursors Must Move Together

Suppose a client obtains a cursor with `status=confirmed`, then passes it with `status=shipped`. The API must not silently reinterpret the cursor:

```http
GET /v1/orders?limit=20&status=shipped&cursor=cursor_for_confirmed HTTP/1.1
Authorization: Bearer <access-token>
```

Illustrative response:

```http
HTTP/1.1 400 Bad Request
Content-Type: application/problem+json

{
  "type":"https://api.example.test/problems/invalid-cursor",
  "title":"Invalid cursor for this query",
  "status":400,
  "code":"INVALID_CURSOR"
}
```

Bind cursors to **tenant, filter, sort, issuance time, and authorization context**. If caller permissions are revoked between pages, re-check authorization rather than trusting an older cursor as proof of access.

### Expired Cursors: Documentation Needs a Recovery Path

- Retry the same cursor on transient network errors while the token is **still valid**.
- On `CURSOR_EXPIRED`, **never edit the cursor's timestamp, ID, or signature**.
- For UI views, start a fresh traversal; client-side deduplication by resource ID helps.
- For large reliable data syncs needing resume support, consider **change feeds / since tokens**, durable checkpoints, and independent retention rather than open-ended list cursors.
- If consistent snapshots are required, publish explicit snapshot tokens, consistency guarantees, and snapshot retention windows.

**Keyset pagination reduces drift compared to offsets, yet does not create a snapshot of the entire collection.** Deletions or sort-key updates between pages still affect results.

## 15. Total Count and Page Metadata Must Be Honest

If an API exposes `totalCount`, clarify:

| Attribute | Question |
|---|---|
| Exact/estimated | Is the number exact or approximate? |
| Authorization scope | Does the count reflect tenant/resource permissions? |
| Point in time | Which moment does it reflect; can it shift between pages? |
| Cost | Returned on every filter or only cheap queries? |
| End-of-list signal | Is `nextCursor = null` or `hasNextPage = false` authoritative? |

On huge collections, exact counts trigger expensive scans. Systems often return only `hasNextPage`, or clearly labeled estimates. **Never include unauthorized records in counts** or let callers infer data belonging to other tenants.

### Client Cursor Traversal Example

```typescript
type Page = {
  items: Array<{ id: string; status: string }>;
  pageInfo: { nextCursor: string | null; hasNextPage: boolean };
};

// Pseudocode: apiListOrders handles auth, deadlines, and GET retries per policy.
async function synchronizeOrders(): Promise<void> {
  let cursor: string | null = null;
  const seen = new Set<string>();

  do {
    const page: Page = await apiListOrders({
      limit: 50,
      status: "confirmed",
      cursor
    });

    for (const order of page.items) {
      if (!seen.has(order.id)) {
        seen.add(order.id);
        await processOrderIdempotently(order);
      }
    }
    cursor = page.pageInfo.nextCursor;
  } while (cursor !== null);
}
```

Process items incrementally instead of buffering millions of records in RAM. `seen` only deduplicates within a single run and **does not guarantee exact synchronization during concurrent mutations**. Critical data pipelines need persisted checkpoints and change-feed/snapshot contracts.

## 16. Document Retries by Operation Semantics

A policy saying only "retry failed requests" is inadequate. Safe retries require three conditions:

1. The failure is likely **transient**.
2. The operation is **safe to replay**, via HTTP semantics or an explicit idempotency contract.
3. Sufficient **deadline, retry budget, quota, and downstream capacity** remain.

Read-only `GET` orders and charge-capturing `POST`s should never share one blind retry loop. A timeout **never proves** the server skipped side effects.

### Error and Action Matrix

| Observation | Retry? | Conditions |
|---|---|---|
| Transient `GET` connection drop | Possible | Budget and deadline remain |
| `502 Bad Gateway` | Possible | Transient fault and safe operation |
| `503 Service Unavailable` | Possible | Honor `Retry-After` / load shedding |
| `504 Gateway Timeout` | With caution | Write outcome may already have committed |
| `429 Too Many Requests` | Do not retry immediately | Wait per quota / `Retry-After` |
| `408 Request Timeout` | Per contract | Never infer no side effect from status |
| `500 Internal Server Error` | Do not auto-retry all `500`s | May be a deterministic bug |
| `400/422` validation | No | Fix the request |
| `401 Unauthorized` | Do not blindly resend identical request | Refresh/reacquire auth token |
| `403 Forbidden` | No | Missing permission |
| `404 Not Found` | Usually no | Except documented eventual-consistency polling |
| `409 Conflict` | Depends on `code` | `IN_PROGRESS` differs from business conflict |
| `412 Precondition Failed` | Never replay stale write | Re-read resource and rebuild request |
| DNS/TLS/certificate failure | Avoid tight retries | Usually misconfiguration |
| `POST` timeout after sending body | **UNKNOWN** | Requires key / reconciliation |

This table is **guidance**, not a substitute for operation-specific business safety rules. Publish machine-readable codes wherever `409` covers multiple causes.

## 17. Retry Ownership: Preventing Multi-Layer Amplification

An operation flows client → gateway → service → downstream. If each of the first three layers attempts **3 tries**, the worst-case multiplier reaching the deepest layer under nested retries is:

```text
3 × 3 × 3 = 27 attempts
```

Even though each layer thinks "I only retried twice," a struggling downstream absorbs a massive traffic spike. Providers should coordinate internal retries and publish clearly **which layer callers own**.

Example specification:

```text
Read GET:
  Client owns retries, total 3 attempts including first
  Total deadline 2 seconds
  Exponential backoff with jitter
  Honor Retry-After
  Do not retry when caller cancels or deadline is insufficient

Write POST:
  Retries only under documented idempotency contract
  Same logical key/body/operation identity on retry

Gateway/SDK:
  No independent nested retries unless sharing total budget
```

**Retry budgets cap total attempts; jitter spreads out attempt timing.** Never rely on jitter alone to fix exponential attempt multiplication.

## 18. Exponential Backoff, Full Jitter, and Deadlines

Illustrative formula:

\[
d_n=\min(d_{\mathrm{max}},d_{\mathrm{base}}\cdot 2^{n-1})
\]

With full jitter:

\[
d_n^{\mathrm{jitter}}\sim\operatorname{Uniform}(0,d_n)
\]

`n` is the **retry index** starting at 1, excluding the initial attempt. For `base=100 ms`, `cap=1,000 ms`:

| Retry # | Delay ceiling | Jittered delay |
|---|---:|---|
| 1 | 100 ms | Random 0–100 ms |
| 2 | 200 ms | Random 0–200 ms |
| 3 | 400 ms | Random 0–400 ms |
| 4 | 800 ms | Random 0–800 ms |

If the server specifies `Retry-After: 30`, the client **must not add jitter that shortens the wait below 30 seconds**. If the open request deadline has only 2 seconds remaining, fail cleanly or schedule background work if allowed.

### Per-Attempt Timeout vs Total Deadline

Example:

```text
Total operation deadline: 2.0s
Attempt 1 timeout:        0.6s
Backoff:                  0.1s
Attempt 2 timeout:        0.6s
Backoff:                  0.2s
Remaining time:           0.5s
```

Clients do not have to burn every attempt if insufficient time remains for a meaningful call. Propagate **remaining deadlines** and cancellations downstream so abandoned requests do not keep hogging database connections.

## 19. TypeScript: Illustrative GET Retry Helper

```typescript
type Policy = {
  maxAttempts: number;       // Includes initial attempt.
  totalDeadlineMs: number;
  baseDelayMs: number;
  maxDelayMs: number;
};

function jitter(attempt: number, base: number, cap: number): number {
  const ceiling = Math.min(cap, base * Math.pow(2, attempt - 1));
  return Math.floor(Math.random() * ceiling);
}

async function fetchReadOnlyWithRetry(
  url: string,
  headers: HeadersInit,
  policy: Policy
): Promise<Response> {
  const deadline = performance.now() + policy.totalDeadlineMs;
  let lastError: unknown;

  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), remaining);

    try {
      const response = await fetch(url, {
        method: "GET", headers, signal: controller.signal
      });
      clearTimeout(timer);

      if (![502, 503, 504].includes(response.status)) return response;
      lastError = new Error("Transient upstream error");
      await response.body?.cancel();
    } catch (err) {
      clearTimeout(timer);
      lastError = err;
      // Production must classify TLS/DNS vs caller cancellation.
    }

    if (attempt === policy.maxAttempts) break;

    const delay = jitter(
      attempt, policy.baseDelayMs, policy.maxDelayMs
    );
    if (delay + 50 >= deadline - performance.now()) break;
    await new Promise<void>(resolve => setTimeout(resolve, delay));
  }

  throw lastError ?? new Error("Deadline or retry budget exhausted");
}
```

**This is illustrative pseudocode** omitting `429`/`Retry-After` handling, distinct per-attempt timeouts, caller-cancellation propagation during sleep, network error classification, circuit breakers, body reuse, and service-wide retry token budgets. Never copy it verbatim into production, and **never use it for side-effecting POSTs** without idempotency.

Good SDK docs supply **tested samples** for target runtimes along with explicit notes on their limits.

## 20. Timeout After Commit: Outcome Must Be Treated as Uncertain

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API
  participant D as Database
  C->>A: POST /orders + Idempotency-Key K
  A->>D: Commit order
  D-->>A: Commit success
  A--xC: 201 response lost
  Note over C: Timeout = UNKNOWN outcome
  C->>A: Retry same K or GET status
  A-->>C: Return stored outcome; no second order
```

Docs saying only "retry POST on timeout" miss the most critical point: **the server may have already executed it**. Publish one or more explicit paths:

- Retry **the same `Idempotency-Key`** per contract.
- `GET` operation status using a known ID.
- Query the business resource by a stable client reference.
- Reconcile with external providers when off-platform outcomes remain uncertain.

Never assume **timeout = FAILED** without proof.

## 21. `Idempotency-Key`: Properties You Must Publish

API idempotency lets callers **resend the same logical operation without causing unintended duplicate effects** within the documented contract.

| Property | Illustrative contract |
|---|---|
| Endpoints | `POST /v1/orders` and `POST /v1/payments` |
| Header | `Idempotency-Key` |
| Mandatory? | Yes, for the illustrative endpoints |
| Who generates? | Caller supplies high-entropy key without PII |
| Scope | `tenant + client + operation/endpoint + key` |
| Preserve on retry | **Mandatory to keep identical** for same logical operation |
| Request fingerprint | Compares method, target operation, and request semantics |
| Same key / same logical request | Replays stored result or returns same operation status |
| Same key / different payload | Rejected with clear machine code |
| Original still processing | `IN_PROGRESS` / status URL or dedicated response policy |
| Retention | Minimum 24 hours in this example |
| After retention | Request-level replay no longer guaranteed |
| Permissions | Re-verify actor/tenant when replaying stored response |
| Across API versions | Do not assume same key prevents cross-version duplicates |
| Uncertain outcome | Status lookup / reconciliation |

**`Idempotency-Key` grants no permissions**, nor does it replace business uniqueness. Payment domains still require transaction identities and independent reconciliation.

## 22. Example: Identical Request and Key Across Retries

First attempt:

```http
POST /v1/orders HTTP/1.1
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-order-cart-71-intent-1

{
  "cartId":"cart_71",
  "deliveryOption":"standard"
}
```

Persisted outcome:

```http
HTTP/1.1 201 Created
Location: /v1/orders/ord_2048
Content-Type: application/json

{"id":"ord_2048","status":"confirmed"}
```

If the response drops, the client retries **same key, body semantics, and endpoint**. In this example contract, the server can **replay `201`** and an equivalent body; other systems choose `200` or `202` + operation status. **HTTP does not mandate one replay status**: providers must publish theirs explicitly.

### Never Generate a Fresh Key per Attempt

Keys must be generated **once per business intent**, not per HTTP attempt. Minting a new key after a timeout causes the server to treat it as a brand-new operation, duplicating orders or payments.

## 23. Same Key, Different Payload: Conflicts Need Machine Codes

A later request reuses the key while switching `deliveryOption` to express:

```http
POST /v1/orders HTTP/1.1
Idempotency-Key: create-order-cart-71-intent-1
Content-Type: application/json

{"cartId":"cart_71","deliveryOption":"express"}
```

In this example, the server responds:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type":"https://api.example.test/problems/idempotency-key-reused",
  "title":"Idempotency key already belongs to another request",
  "status":409,
  "code":"IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST"
}
```

This is an **illustrative policy**, not a universal HTTP mandate for `409`. Key rules:

- Never overwrite the original fingerprint.
- Never treat the altered payload as a valid replay.
- Never leak another caller's request body or PII.
- Fingerprints should capture **meaningful semantics**, rather than raw JSON byte formatting where whitespace or key order is irrelevant.
- Docs must explain conflict resolution: **stop, inspect application logic**, and never tight-loop retry.

## 24. In-Progress States and Concurrent Requests

When two requests carrying the same key hit two API instances concurrently:

```mermaid
sequenceDiagram
  participant C as Client
  participant A as API instance 1
  participant B as API instance 2
  participant S as Shared idempotency store
  C->>A: POST key K
  C->>B: POST key K (retry)
  A->>S: Atomic claim key K
  S-->>A: Acquired
  B->>S: Atomic claim key K
  S-->>B: Already IN_PROGRESS
  B-->>C: In-progress response / status URL
  A->>A: Commit business effect once
  A->>S: Save result
  A-->>C: Final result (may be lost)
```

An API might respond:

```http
HTTP/1.1 409 Conflict
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.test/problems/operation-in-progress",
  "title":"Operation is still in progress",
  "status":409,
  "code":"IDEMPOTENT_OPERATION_IN_PROGRESS",
  "operationId":"op_2048"
}
```

Or return `202 Accepted` + status URI depending on contract. Simply checking existence before writing without an atomic claim lets **two instances both execute the side effect**. Atomic claims, unique constraints, and clean transaction boundaries are mandatory.

**Never retry every `409`**: `ORDER_NOT_CANCELLABLE` is a business conflict, completely different from `IDEMPOTENT_OPERATION_IN_PROGRESS`.

## 25. Retention and Expiration of `Idempotency-Key`

Suppose an API retains request-level idempotency **for at least 24 hours**. Three days later, retrying the same key is no longer guaranteed to replay. Documentation must answer:

- Does TTL count from **key receipt/claim**, completion, or another event?
- Is it a guaranteed minimum or an exact expiry window?
- After TTL, is the key treated as brand new?
- Is there a status/resource lookup to reconcile older operations?
- Does business uniqueness protect effects across longer periods?
- Do external providers maintain different idempotency/reconciliation scopes?

**Never state "24h retention" without explaining what happens to retries after 24h.** In financial domains, business deduplication and ledger invariants must exist independently of request-level idempotency caches.

## 26. Business Identity Differs from `Idempotency-Key`

| Identifier | Question answered | Example |
|---|---|---|
| `Idempotency-Key` | Is this a retry of the same request intent? | `k_checkout_2048` |
| `orderId` | Which order resource? | `ord_2048` |
| `paymentIntentId` | Which payment intent? | `pi_2048` |
| `captureOperationId` | Which valid capture operation? | `cap_2048_1` |
| `requestId` | Which HTTP attempt for log tracing? | `req_921` |
| `eventId` | Which event occurrence? | `evt_71` |

Two distinct `Idempotency-Key`s can still target the same payment capture; request-level deduplication alone is insufficient. Domains need **unique business operation constraints** and reconciliation.

If a domain supports multiple partial captures, never enforce overly simplistic uniqueness on `paymentIntent` alone—distinguish each legitimate capture operation.

## 27. Uncertain Outcomes: Publishing Reconciliation States

| Outcome | Meaning | Client action |
|---|---|---|
| `SUCCEEDED` | Effect completed per contract | Do not submit another operation |
| `FAILED` | Confirmed impossible/rejected | Handle error code |
| `IN_PROGRESS` | Currently executing | Poll/wait; do not submit new intent |
| `UNKNOWN` | Unclear whether external effect committed | Reconcile; do not blindly retry |
| `NOT_ATTEMPTED` | Guaranteed never started | Submit per policy |

APIs need not expose all five states verbatim, yet **must offer a recovery path for uncertain outcomes** whenever external side effects exist. Never leave clients inferring "non-2xx = FAILED."

## 28. Async Jobs and Webhooks: Retry Docs Extend Beyond Synchronous HTTP

A large export job may be created via:

```http
POST /v1/order-export-jobs HTTP/1.1
Idempotency-Key: export-orders-2026-11-a
Authorization: Bearer <access-token>
Content-Type: application/json

{"from":"2026-11-01","to":"2026-12-01","format":"csv"}
```

```http
HTTP/1.1 202 Accepted
Location: /v1/order-export-jobs/job_71
Content-Type: application/json

{"id":"job_71","status":"queued"}
```

Documentation must separate:

- `202 Accepted`: request accepted for processing; **does not prove the job completed**.
- `GET /jobs/{id}`: states `queued/running/completed/failed/cancelled`.
- Polling intervals, `Retry-After`, quotas, and resource retention.
- Does cancelling undo already-committed work? Usually not.
- Does retrying job creation create a second job? Requires idempotency.
- Webhook completion event: `eventId` stays stable across delivery retries; delivery attempt IDs differ; HMAC/signature, ACK, and DLQ policies.
- When webhooks fail to arrive, use `GET` job status to reconcile.

**Job ID**, **event ID**, and **delivery attempt ID** are distinct identities. Never substitute one for all three.

**Reliability documentation takeaway:** retry and idempotency docs must clarify both **which operations may be retried** and **how to avoid duplicate business effects when outcomes are uncertain**.

## 29. Compatibility: Three Layers Every Policy Must Address

An API can keep returning valid JSON and still break consumers. Compatibility policies should distinguish:

| Layer | Question | Breaking change example |
|---|---|---|
| **Syntax** | Can clients still parse and validate? | `amount` integer → object |
| **Semantics** | Do clients still interpret meaning accurately? | `amount` stays integer yet changes gross → net |
| **Behavior** | Do call sequences and side effects stay unchanged? | POST `201` → `202` + job |
| **Errors & recovery** | Can clients classify failures properly? | `ORDER_LOCKED` renamed; retry TTL shortened |
| **Permissions & privacy** | Do scopes and visibility remain safe? | Cross-tenant read via shared cache |
| **Limits & performance** | Do valid workloads still finish? | Max batch `50 → 10`; timeouts tightened sharply |

**Schema diffs provide only partial evidence.** They miss changes in monetary definitions, sort orders, idempotency, auth scopes, and retry behavior.

### Request and Response Directions Are Asymmetric

- Adding a **required request field** breaks existing clients omitting it.
- Adding an **optional response field** is usually compatible, though strict decoders rejecting unknown fields can fail.
- Adding an enum value can break exhaustive switches even when the type stays `string`.
- Switching omitted fields to `null` alters client branches or triggers null-dereference bugs.
- Changing pagination defaults or sorting can drop or duplicate records even when JSON shapes stay identical.

**Never advertise "non-breaking" without stating which legacy clients and behaviors were tested.**

## 30. Versioning and Running Versions Side by Side

APIs commonly pick:

| Versioning style | Example | What must be published |
|---|---|---|
| URI | `/v1/orders`, `/v2/orders` | Routes, support timelines, redirect policy |
| Custom header | `API-Version: 2027-01-15` | Default/unsupported version errors and cache keys |
| Accept media type | `Accept: application/vnd.example.order.v2+json` | Content negotiation and `Vary: Accept` |
| Date-based contracts | `2027-01-15` | Changelogs, lifecycles, compatibility windows |

`API-Version` here is an **illustrative convention**, not a universal standard HTTP header.

### Legacy Contracts Must Stay Faithful After v2 Launches

V1:

```json
{"id":"ord_2048","totalAmount":250000,"currency":"VND"}
```

V2:

```json
{
  "id":"ord_2048",
  "pricing":{
    "subtotalMinor":280000,
    "discountMinor":30000,
    "payableMinor":250000,
    "currency":"VND"
  }
}
```

In v1, `totalAmount` must keep meaning **final payable amount**. Never change v1's meaning to subtotal simply because v2 introduced a price breakdown. When sharing one underlying domain model, adapters must serialize accurately per requested version contract.

### Never Downgrade Silently

If a client requests an unsupported version, respond with a **clear error policy** rather than silently serving an older version the client does not understand. For `Accept` negotiation, `406 Not Acceptable` can fit; for custom headers, error codes follow contract. Caches must key on both version and authorization.

## 31. Changelogs Must Answer "What Do Consumers Change?"

Helpful changelog entry:

```text
Illustrative release: 2027-01-15
Endpoint: GET /v1/orders
Change: added optional field shippingEta
Compatibility:
  Tolerant decoders: expected compatible
  Strict decoders: must run verification tests
Client action:
  Ignore unknown fields or upgrade schema reader
Validation:
  Legacy SDK contract tests, tenant authorization, response size
Rollout:
  Sandbox before production, canary per eligible consumer
```

For breaking changes:

```text
Version: v2
Changes:
  /v1/orders totalAmount -> /v2/orders pricing.payableMinor
  Offset pagination -> cursor pagination
  Create order synchronous -> optional asynchronous job
Client action:
  Update price mapping; implement cursor loop; add job polling
Compatibility:
  V1 remains supported per published deprecation policy
```

**Never write only "breaking changes" and leave partners guessing fixes.** Migration guides should include before/after HTTP calls, machine error codes, null/default/enum diffs, auth updates, and SDK requirements.

## 32. Deprecation, Sunset, and Caller Notification

Version lifecycles follow stages:

```mermaid
flowchart LR
  A["Supported"] --> B["Deprecated yet supported"]
  B --> C["Retired / sunset per policy"]
  A --> D["New version available"]
  D --> E["Consumer opt-in / migrate"]
  E --> C
```

**Deprecated does not mean immediately shut off.** ERP partners run month-end batches; mobile apps take months to update; webhook subscribers may replay historical events.

Lifecycle notices must specify:

1. Affected version, endpoint, or field.
2. Rationale, old meaning, and new meaning.
3. Announcement date, migration window, and approved sunset date.
4. Migration guide, sample SDKs, and sandbox availability.
5. Support contacts and escalation paths.
6. Behavior after retirement, including error codes and migration links.
7. Commitments for in-flight jobs, cursors, webhooks, and artifacts created on the legacy version.

HTTP headers like `Deprecation`, `Sunset`, and `Link` help signal timelines, yet **emitting headers never completes your communication duty**. Maintain portal notices, changelogs, direct partner outreach, and contract tests.

### Avoid Misusing `426`

`426 Upgrade Required` pertains to **HTTP protocol upgrades**. Never blindly return `426` solely to tell REST clients to migrate from v1 to v2. Pick retirement statuses and payloads aligned with HTTP semantics and policy.

## 33. What Belongs on a Complete Reference Page?

Example outline for `GET /v1/orders`:

| Attribute | Expected content |
|---|---|
| Purpose | Lists orders caller is authorized to view |
| Auth | Bearer + `orders:read`; tenant/resource checks enforced |
| Parameters | `limit` integer 1–100, `status` enum, opaque `cursor` |
| Order | `createdAt DESC, id DESC` |
| Pagination | `items[]`, `pageInfo.nextCursor`, `hasNextPage` |
| Consistency | No cross-page snapshot guarantee |
| Errors | `400 INVALID_CURSOR`, `410 CURSOR_EXPIRED`, `429`, `503` |
| Rate | Illustrative 120 reads/min/client-tenant |
| Retries | GET transient `502/503/504`, deadline and budget |
| Caching | Example `private, no-store` |
| Version | URI v1; link to v2 migration |
| Examples | First page, next page, last page, invalid cursor |

Reference pages can link to shared policies, yet must state **endpoint-specific exceptions**, such as `POST /payments` needing dedicated idempotency rules.

## 34. OpenAPI 3.1 for Collection GET

An OpenAPI 3.1.0 snippet capturing **machine-verifiable structure**:

```yaml
openapi: 3.1.0
info:
  title: Example Orders API
  version: 1.0.0
  description: >
    This is an example contract. See the developer guide for
    limits, pagination consistency, retry and idempotency.
servers:
  - url: https://api.example.test
paths:
  /v1/orders:
    get:
      operationId: listOrdersV1
      summary: List orders visible to the caller
      description: >
        Ordered by createdAt DESC, id DESC.
        The cursor is opaque and bound to the query scope.
      security:
        - bearerAuth: []
      parameters:
        - in: query
          name: limit
          description: Items per page
          schema:
            type: integer
            minimum: 1
            maximum: 100
            default: 20
        - in: query
          name: status
          schema:
            type: string
            enum: [draft, confirmed, shipped, cancelled]
        - in: query
          name: cursor
          description: Opaque token from the previous page
          schema:
            type: string
            minLength: 1
      responses:
        '200':
          description: Page of visible orders
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OrderPage'
        '400':
          description: Invalid cursor or query
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '410':
          description: Cursor expired according to API policy
        '429':
          description: Caller exceeded quota
          headers:
            Retry-After:
              description: Optional delay in HTTP Retry-After format
              schema: {type: string}
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
        '503':
          description: Service temporarily unavailable
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    OrderPage:
      type: object
      required: [items, pageInfo]
      properties:
        items:
          type: array
          items:
            $ref: '#/components/schemas/Order'
        pageInfo:
          type: object
          required: [limit, hasNextPage, nextCursor]
          properties:
            limit: {type: integer}
            hasNextPage: {type: boolean}
            nextCursor:
              type: [string, 'null']
    Order:
      type: object
      required: [id, status, createdAt]
      properties:
        id: {type: string}
        status: {type: string}
        createdAt:
          type: string
          format: date-time
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type: {type: string}
        title: {type: string}
        status: {type: integer}
        detail: {type: string}
        code: {type: string}
```

This is a **minimal spec sample**, omitting full endpoint sets, OAuth scopes, examples, and security semantics. `Retry-After` is typed as `string` because HTTP allows either delta-seconds or HTTP-date; clients must parse both per HTTP rules.

OpenAPI does not prove cursors live 24 hours, `429` enforces exact quotas, or GET gives snapshots. Those belong in **guides and contract tests**.

## 35. Declaring `Idempotency-Key` in OpenAPI

Fragment embeddable under `paths` in a complete OpenAPI document:

```yaml
paths:
  /v1/orders:
    post:
      operationId: createOrderV1
      summary: Create an order
      description: >
        Requires Idempotency-Key. Repeat the same logical request
        with the same key for retries within the documented retention.
        See the idempotency policy for replay, conflict and in-progress.
      parameters:
        - in: header
          name: Idempotency-Key
          required: true
          description: >
            Client-generated stable key for one logical operation.
            Do not generate a new key for a retry.
          schema:
            type: string
            minLength: 1
            maxLength: 128
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              required: [cartId]
              properties:
                cartId: {type: string}
                deliveryOption: {type: string}
      responses:
        '201':
          description: Created or replayed stored result
          headers:
            Location:
              schema: {type: string}
        '409':
          description: Key mismatch or in-progress state (see code)
        '422':
          description: Invalid business input
```

**A string header alone is not an idempotency contract.** Docs must add key scoping, canonical payload fingerprinting, retention, mismatch errors, concurrency handling, response replay, authorization, and unknown-outcome reconciliation.

## 36. Error Catalog Using Machine-Readable Codes

| HTTP | Illustrative machine code | Meaning | Client handling |
|---|---|---|---|
| 400 | `INVALID_CURSOR` | Cursor mismatches scope/filter | Restart traversal per policy |
| 410 | `CURSOR_EXPIRED` | Cursor past retention | Fetch fresh cursor |
| 401 | `UNAUTHENTICATED` | Missing/expired token | Handle authentication |
| 403 | `FORBIDDEN` | Unauthorized | Do not blindly retry |
| 404 | `RESOURCE_UNAVAILABLE` | Missing or undisclosed | Avoid enumeration |
| 409 | `IDEMPOTENT_OPERATION_IN_PROGRESS` | Key actively processing | Poll or wait |
| 409 | `IDEMPOTENCY_KEY_REUSED_WITH_DIFFERENT_REQUEST` | Key reused on different payload | Stop and fix client |
| 409 | `ORDER_NOT_CANCELLABLE` | Business conflict | Do not retry identical request |
| 412 | `STALE_RESOURCE_VERSION` | `If-Match` mismatch | GET and reconcile |
| 413 | `REQUEST_TOO_LARGE` | Body too big | Split or shrink request |
| 422 | `PAGE_SIZE_LIMIT_EXCEEDED` | `limit` exceeds cap | Lower page size |
| 422 | `QUERY_COMPLEXITY_LIMIT` | Query too costly | Reduce expansions/filters |
| 429 | `REQUEST_RATE_LIMITED` | Quota exhausted | Honor `Retry-After`/backoff |
| 429 | `JOB_CONCURRENCY_LIMIT` | Concurrent job slots full | Wait or poll active jobs |
| 503 | `SERVICE_OVERLOADED` | Capacity unavailable | Fail fast or budgeted retry |
| 504 | `GATEWAY_TIMEOUT` | Upstream timeout | Write outcome may be unknown |

This is an **illustrative catalog**, not a mandatory list of HTTP mappings. `title` and `detail` may be translated; clients should branch on **stable `code`/`type` and HTTP status**, never parsed prose.

Error codes work only when kept **stable across versions**; never silently rename `ORDER_NOT_CANCELLABLE` to `INVALID_STATE` assuming compatibility holds just because both use `409`.

## 37. Quickstarts Must Teach Both Happy Paths and Recovery

```mermaid
flowchart TD
    A["Get sandbox token/scopes"] --> B["GET a single resource"]
    B --> C["GET collection and nextCursor"]
    C --> D["Simulate 429 + Retry-After"]
    D --> E["POST create with Idempotency-Key"]
    E --> F["Simulate lost response, retry same key"]
    F --> G["GET operation status when UNKNOWN"]
    G --> H["Review versions/changelog/migration"]
```

A practical quickstart contains:

- Copyable method/path, headers/body, and response examples.
- Auth scopes, test tenant/datasets, prerequisites.
- Common error codes and remediation.
- Exact limits, retry, and idempotency rules per endpoint.
- Links to OpenAPI, error catalogs, and versioning policies.
- Warnings against placing real tokens/PII in examples, source code, or support tickets.

Use `api.example.test` and synthetic IDs in documentation; never embed live secrets. Provide cURL and SDK samples configured for sandbox.

## 38. Publish Explicitly What the API Does Not Guarantee

Trustworthy docs state candidly:

- List cursors are **not indefinite checkpoints**.
- Keyset pagination **does not guarantee snapshots**.
- `Retry-After` **does not guarantee** the subsequent attempt succeeds.
- GET retries still consume resources and quota; never retry infinitely.
- POST timeouts **do not prove** no business effect happened.
- Request-level idempotency **does not replace** business uniqueness.
- `202 Accepted` **does not mean** the job finished.
- Webhooks can duplicate or reorder under at-least-once delivery contracts.
- `200` on a batch **does not imply every item succeeded**.
- Servers may add optional fields per published extension policy; strict clients need compatibility strategies.
- Quotas and concurrency may include global safety capacity limits.
- Human error messages may be localized; never parse prose.

**Publishing non-guarantees prevents consumers from depending on accidental behaviors** that break during upgrades.

## 39. Consumers Deploy on Different Schedules

| Consumer | Risk | Needed documentation |
|---|---|---|
| Web client | JS caching and frequent releases | Feature flags, tolerant response parsing |
| Mobile | Old app versions live for months | Support matrix and overlap windows |
| ERP/partner | Month-end / quarter-end batch runs | Migration notices, sandbox, owners |
| SDK users | Strict decoders / codegen | SDK–API compatibility matrix |
| Webhook subscribers | Replays and duplicates | Event schema versions, signatures, retries |
| Warehouse/data ingest | Long-range historical reads | Retention, schema evolution, change feeds |
| Background workers | Jobs spanning deployments | Status and artifact compatibility |

**Never retire v1 just because one week saw zero traffic** when consumers run monthly jobs or offline mobile clients. Gather owner confirmation, per-use-case telemetry, and honor support terms.

## 40. Changes That Quietly Drift Docs Without Touching Handlers

Even without modifying handler code, contracts break when:

- Gateway lowers body cap from 128 KiB to 64 KiB.
- Rate limiter alters window size or quota scoping.
- New SDK enables auto-retries on POSTs.
- Proxy alters default timeouts.
- CDN caches responses by URL while version lives in a header.
- Slow query plans make cursor traversals hit deadlines.
- Feature flags change schemas or error codes for one consumer cohort.
- Webhook relay changes retry schedules or mints new event IDs.
- Auth keys or permission mappings shift without doc updates.

**Test through the live gateway and production-like paths**, not just unit tests inside the service. Keep quota configs, doc versions, and change ownership synchronized.

## 41. Verification Matrix for Documented Promises

| Promise | Test |
|---|---|
| Page `limit` max 100 | `100` succeeds; `101` rejected with right code |
| Cursor bound to filter/tenant | Cross-filter or cross-tenant cursor fails |
| Sort tie-breaker | Records with identical timestamps paginate deterministically |
| Cursor TTL | Expired token returns right code without leaking data |
| Quotas | `429` and `Retry-After` match scope/window policy |
| Body byte cap | `413` returned before exhausting server resources |
| GET retry owner | Total attempts and deadline never exceeded |
| `Retry-After` | SDK never retries early |
| POST same key/intent | Single business effect, exact replay |
| Same key/different body | Conflict with right code, zero new side effects |
| Concurrent same key | Atomic claim prevents double creation |
| Commit-before-response-loss | Retry/lookup creates no duplicate effect |
| Idempotency TTL expiry | Recovery matches docs after expiry |
| V1 contract | Field meanings/statuses/errors stay intact |
| V2 migration | Old/new consumer compatibility matrix passes |
| Webhook retries | Identical event ID deduplicated by consumer |
| Tenant isolation | Cursors, caches, batches, and results never leak |
| Job retention | Status and results remain accessible within retention |

Testing should combine **schema validation**, **semantic fixtures**, **integration/fault injection**, **consumer-driven contracts**, and post-rollout monitoring—never only sunny-day requests in error-free environments.

**Specification takeaway:** OpenAPI covers machine-readable interfaces, while **eligibility rules, failure recovery, and transition duties** require operational documentation and cross-system testing.

## 42. Monitoring: Observing Whether Consumers Understand the Docs

| Suggested metric | Question |
|---|---|
| `requests_by_api_version` | Are consumers still on v1 or migrated to v2? |
| `rate_limit_rejections_total` | Are too many clients hitting quotas? |
| `invalid_cursor_total` | Are clients reusing cursors across scopes? |
| `cursor_expired_total` | Does TTL fit real workloads? |
| `page_size_rejections_total` | Does an SDK default exceed the cap? |
| `retry_attempts_total` | Is retry amplification happening? |
| `retry_budget_exhausted_total` | Are clients honoring deadlines? |
| `idempotency_replay_total` | How many requests are replaying? |
| `idempotency_conflicts_total` | Are clients reusing keys on different bodies? |
| `idempotency_in_progress_total` | Are concurrent duplicates occurring? |
| `unknown_outcomes_total` | How many operations await reconciliation? |
| `business_effects_committed_total` | How many real business effects committed? |
| `unsupported_version_total` | Are clients calling retired versions? |
| `consumer_decode_errors_total` | Did new schemas/enums break old clients? |
| `webhook_redeliveries_total` | Are duplicate deliveries spiking? |
| `job_status_poll_rate` | Are clients polling jobs too aggressively? |

Metric names are **illustrative**, not prescribed standards. Never put `Idempotency-Key`, cursors, order IDs, user IDs, or tokens into **metric labels** due to cardinality explosion and data exposure risks. Keep trace details inside restricted logs/traces with appropriate retention.

### Misleading Dashboard Conclusions

- Few support tickets **do not prove clear docs**: clients may be silently dropping records.
- Fewer HTTP calls via batching **does not prove lower DB load**.
- Rising v2 traffic **does not prove all use cases migrated**.
- Zero weekly v1 traffic **does not rule out month-end batches**.
- Elevated `429`s may indicate either tight quotas or broken client retry loops—inspect context.

Pair telemetry with **data correctness audits, reconciliation incident counts, partner feedback, and contract tests**.

## 43. Review Process for Contract or Policy Changes

Changing quotas, pagination, or idempotency can break clients even when OpenAPI schemas stay untouched.

```mermaid
flowchart TD
  A["Proposed change"] --> B["List impacted consumers/use cases/versions"]
  B --> C["Assess syntax/semantics/behavior impact"]
  C --> D["Update OpenAPI + developer guides + policies"]
  D --> E["Contract tests via gateway/SDK"]
  E --> F{"Compatible with supported clients?"}
  F -->|Yes| G["Canary + metrics + changelog"]
  F -->|No| H["Opt-in/new version or expand-migrate-contract"]
  H --> I["Migration guide + partner notice"]
  I --> G
```

Review checklist questions:

1. Does the change sit in **handlers, gateway, CDN, quota service, or SDKs**?
2. Will previously valid requests begin failing?
3. Do response/error/header semantics stay intact?
4. Do published **retry windows, timeouts, cursor lifetimes, or rate limits** change?
5. Does it impact security, tenant isolation, or personal data?
6. Can traffic roll back cleanly without stranding incompatible stored data?
7. Who owns docs, tests, partner notices, and support timelines?

Never let gateway operators tighten production limits before updating docs and verifying compatibility within scope.

## 44. Partner Pre-Production Client Checklist

Partners can verify internally:

- Do we know the exact API version we target?
- Do we cap total requests/concurrency and forbid unbounded retries?
- Do we honor `429` and `Retry-After` (delta-seconds and HTTP-date)?
- Do we lower page sizes on max-limit errors rather than retrying invalid inputs?
- Do we preserve cursor, sort/filter, and tenant scope across pages?
- Do we handle expired cursors and restart/resume per policy?
- Do we understand actual snapshot/consistency guarantees?
- Do we generate stable `Idempotency-Key`s per logical POST and persist them across retries?
- Do we separate lost responses from confirmed business failures?
- Do we branch on machine error codes instead of localized `detail` prose?
- Did we test same-key retries, conflicts, in-progress states, and network timeouts in sandbox?
- Do we have reconciliation flows for uncertain job/payment outcomes?
- Do we monitor changelogs, SDK–API compatibility, and deprecation notices?

**Client-side checklists** complement provider verification: even with perfect docs, a consumer can write a tight retry loop or mint a new key per attempt.

## 45. Anti-Patterns When Publishing Contracts

| Anti-pattern | Consequence | Replace with |
|---|---|---|
| Publishing only OpenAPI without guides | Consumers fail recovery flows | Operational guides and endpoint recipes |
| Writing "limit 100" without units | Clients miscompute quotas | Scope, window, max/default |
| Hiding batch work costs | One HTTP call overloads backend | Explicit cost/concurrency budgets |
| `429` says only "try later" | Retry storms | `Retry-After`/backoff/deadlines |
| "Retry 3 times" without clarifying attempts | SDKs disagree on counts | Total attempts including first call |
| Retrying all `5xx` on all POSTs | Duplicate business effects | Idempotency and reconciliation |
| Minting new keys per retry | Server runs duplicate operations | Stable key per logical intent |
| Omitting idempotency TTL | Late retries lose protection | Retention window and post-expiry behavior |
| No in-progress policy | Clients hammer `409` | Status URLs / distinct machine codes |
| Cursors missing sort order | Duplicates or skipped items | Deterministic tie-breaker |
| Letting clients decode cursors | Encoding upgrades break clients | Opaque tokens |
| Treating cursors as eternal checkpoints | Expiry breaks sync jobs | Explicit TTL and change-feed policies |
| Ambiguous `totalCount` | Misleading UI numbers | Exact vs estimated semantics |
| HTTP statuses without error codes | Fragile text parsing | Stable machine-readable codes |
| `202` without job docs | Clients assume immediate completion | Polling/status/result lifecycle |
| Declaring compatible from schema diff alone | Misses currency meaning or behavior shifts | Semantic and behavioral tests |
| Releasing v2 while altering v1 meanings | Breaks v1 clients | Version-specific adapters |
| Unversioned docs | Partners read wrong contract version | Docs per API version |
| Gateway limits differ from portal | Surprise production errors | End-to-end contract checks |
| Examples with real credentials | Secret leakage | Synthetic data and placeholders |
| Errors leaking other tenants' IDs/quotas | Data exposure | Strict scoping and sanitization |

## 46. Scenario Exercises

Suppose Orders API publishes this illustrative contract: `GET /v1/orders` uses cursors sorted `createdAt DESC, id DESC`, `limit` default 20 / max 100, tenant/filter-bound cursors expiring after 24 hours. Read quota is 120 req/min/client-tenant, max body 128 KiB. `POST /v1/orders` requires `Idempotency-Key` with at least 24h retention. Numbers are for study only.

**Q1.** Client calls `GET /v1/orders?limit=500` and receives `422 PAGE_SIZE_LIMIT_EXCEEDED`. Should it wait 30 seconds and resend the exact URL?

**Q2.** Client gets `429 Retry-After: 30` with only 2 seconds left on its request deadline. What should it do?

**Q3.** Docs state only "120 requests/minute." Which missing details prevent consumers from throttling accurately?

**Q4.** A request expands 40 items at 5 work units each plus fixed overhead 1, against a 200-unit per-request cap. Does it exceed the limit?

**Q5.** A client decodes a cursor to increment an ID and jump to another page. Does this honor the contract?

**Q6.** A cursor created with `status=confirmed` is passed with `status=shipped`. How should the API respond?

**Q7.** Two orders share identical `createdAt`; sorting omits a tie-breaker. What breaks at page boundaries?

**Q8.** After page 1, a new order inserts at the top of the list. Does keyset pagination guarantee a snapshot automatically?

**Q9.** Cursors expire after 24 hours, yet a consumer runs quarterly reconciliation. Should it edit the cursor's timestamp?

**Q10.** The API returns `totalCount=100000`. Can clients assume this is exact, fixed across pages, and permission-filtered?

**Q11.** Client, gateway, and service each retry up to 3 attempts. Under nested retries, how many attempts can reach the deepest tier for one operation?

**Q12.** `POST /orders` committed yet the response dropped. Should the client mint a new key and retry?

**Q13.** Retry keeps the same key while changing delivery from standard to express. What should the server do?

**Q14.** Two instances receive the same `Idempotency-Key` concurrently. Is `if (!found) process()` safe?

**Q15.** A client retries after three days when key retention is 24 hours. Is replay still guaranteed?

**Q16.** Two distinct keys target the same payment capture. Does `Idempotency-Key` alone prevent a double charge?

**Q17.** API returns `202 Accepted` and a job URL. Does that mean the work is complete?

**Q18.** Provider adds `status=on_hold` while keeping the field type `string`. Why can legacy clients break?

**Q19.** Provider keeps `totalAmount` an integer yet changes its meaning from payable to subtotal. Does a schema diff catch the full problem?

**Q20.** API v2 replaces offset with cursor pagination. What must the migration guide cover?

**Q21.** Gateway caps bodies at 64 KiB while the portal states 128 KiB. Who must act and with what evidence?

**Q22.** Consumer receives `409`. Should it retry every `409`?

**Q23.** A cursor has a valid cryptographic signature from Tenant A and is replayed by Tenant B. Is the signature sufficient defense?

**Q24.** A partner made zero v1 calls for two weeks, yet runs a month-end batch job. Should v1 be sunset immediately?

**Q25.** Webhook `eventId=evt_71` retries three times. Should three new event IDs be minted for tracing?

**Q26.** A batch endpoint returns `HTTP 200` containing two `results[].status=404` entries. Did every item succeed?

**Q27.** A new SDK auto-retries all POSTs on timeout while the server lacks idempotency. Is that a syntax change or a behavioral change?

**Q28.** The same `429` fires both when a tenant hits quota and when the global service overloads. Why are machine codes/scopes needed?

### Answers and Explanations

1. **No.** `limit` violates a hard request limit; shrink it to 1–100—waiting will not fix invalid input.
2. **Do not retry within the open request.** Honor `Retry-After`; fail transiently or schedule background retry if appropriate.
3. **Quota scope, window model, burst allowance, whether retries/errors/batches count, reset rules, and tier differences.**
4. `1 + 40×5 = 201` > 200, **exceeds cost cap**; split batch or reduce expansions.
5. **No.** Cursors are opaque; never decode or edit them for business logic.
6. **Reject invalid cursor per contract**, because query/filter scope changed.
7. Non-deterministic ordering causes duplicates or skipped records; add a unique tie-breaker.
8. **No.** Keyset traversal does not create snapshots; require dedicated snapshot/change-feed protocols.
9. **No.** Start a fresh traversal or use durable checkpoints/change feeds with longer retention.
10. **No.** Docs must specify exact vs estimated, point in time, and authorization scoping.
11. `3×3×3=27` attempts at the deepest tier under nested retries; define a single retry owner or shared budget.
12. **No.** Retry the same logical key/request or look up operation status; a new key risks duplicate side effects.
13. **Reject mismatched payload on same key** with a stable code—never treat as a replay.
14. **No.** Races occur across instances; use atomic claims or unique DB constraints.
15. **No guarantee** once TTL expires; rely on domain deduplication and reconciliation.
16. **No.** Business operation IDs and unique domain constraints must prevent duplicates across keys.
17. **No.** `202` confirms acceptance only; poll job status or wait for webhook.
18. Strict decoders or exhaustive switches may throw or misbranch; publish explicit enum policies.
19. **No.** That is a breaking semantic change that can cause billing errors.
20. Request/response mapping, cursor loop, sorting/consistency, errors, TTL, SDK changes, and rollout plan.
21. **Documentation/gateway drift**; gateway and docs owners must align and verify through live edge tests.
22. **No.** `IN_PROGRESS` can wait/poll; business conflicts generally do not retry.
23. **No.** Signatures only prove integrity; verify tenant, filters, authorization, and expiry too.
24. **Not justified.** Account for monthly jobs, offline clients, owner confirmation, and sunset timelines.
25. **No.** Keep `eventId` stable per occurrence and use distinct delivery attempt IDs.
26. **No.** `HTTP 200` covers the batch envelope per contract; inspect each item's status.
27. **Breaking behavioral/reliability change** capable of creating duplicate effects without altering schemas.
28. Machine codes and quota/capacity scopes guide proper recovery, preventing retry storms and misdiagnosis.

## 47. Provider Pre-Publish Checklist

- [ ] Every endpoint documents method, path, content types, auth, request/response schemas, statuses, headers, and examples.
- [ ] Limits specify **scope, unit, window, max/default, accounting rules, errors, and recovery actions**.
- [ ] Distinguishes page/batch/body caps, rate quotas, weighted work units, concurrency, and deadlines.
- [ ] `429/503` define `Retry-After` policies; clients handle both delta-seconds and HTTP-dates.
- [ ] Quota headers declare exact names/units without promising capacity locks.
- [ ] Pagination specifies sort, tie-breaker, filters, cursors, `pageInfo`, expiry, and end-of-list signals.
- [ ] Cursors are opaque, scoped to tenant/permissions, and never treated as bearer tokens.
- [ ] Cross-page consistency is stated honestly, never promising snapshots unless supported.
- [ ] Retries separate GETs, side-effecting POSTs, validation/auth failures, and unknown outcomes.
- [ ] Defines retry ownership, max total attempts, deadlines, backoff/jitter, and cancellation.
- [ ] `Idempotency-Key` specifies scope, optional/required status, fingerprinting, replay, mismatch, and in-progress behavior.
- [ ] Idempotency TTL and post-expiry behavior are published; domain enforces independent business uniqueness.
- [ ] Status lookup/reconciliation handles write timeouts after submission.
- [ ] Async jobs/webhooks cover lifecycles, status URLs, retention, delivery retries, and signatures.
- [ ] Error catalog uses stable machine codes without forcing clients to parse localized prose.
- [ ] Compatibility policy covers syntax, semantics, behavior, errors, auth, quotas, and pagination.
- [ ] Maintains API version support matrix, changelog, deprecation/sunset rules, and migration guides.
- [ ] OpenAPI matches live implementation; guides contain schema-validated examples.
- [ ] Quickstarts use sandbox/synthetic IDs with zero real tokens, secrets, or PII.
- [ ] Contract tests run through the gateway covering size, quotas, cursors, retries, idempotency, and tenant isolation.
- [ ] Telemetry and named owners exist to catch drift and integration issues.
- [ ] Docs promise zero guarantees unproven by the implementation.

## 48. Consumer Pre-Production Checklist

- [ ] Know exact target API version, scopes, limits, and quota scope.
- [ ] Keep page/batch/body sizes within bounds; shrink invalid inputs rather than retrying.
- [ ] Traverse collections via cursors keeping filter/sort/tenant constant; never decode opaque tokens.
- [ ] Handle cursor expiry and restart/resume per policy without assuming snapshots unless promised.
- [ ] Honor `429/503`, `Retry-After`, and total deadlines.
- [ ] Cap retries with exponential backoff and jitter; avoid nested multi-layer retry loops.
- [ ] Never retry side-effecting POSTs without an explicit idempotency contract.
- [ ] Use stable keys per logical operation with durable key storage and TTL handling.
- [ ] Distinguish `IN_PROGRESS`/`UNKNOWN` from `FAILED` and query operation status.
- [ ] Branch recovery on machine error codes, never parsed prose messages.
- [ ] Test network timeouts, duplicates, same-key/different-body conflicts, and `429` backoff in sandbox.
- [ ] Monitor changelogs/deprecations and maintain SDK–API compatibility.
- [ ] Keep tokens, cursors, and sensitive keys out of public logs.
- [ ] Monitor business effects and reconciliation beyond raw HTTP success rates.

**Conclusion:** **An API with valid OpenAPI still causes failed integrations when operational rules are missing.** Limits need units, scopes, and counting rules; pagination needs ordering, cursors, and consistency notes; retries need preconditions, budgets, deadlines, and `Retry-After`; idempotency needs key scopes, fingerprints, retention, in-progress handling, and reconciliation; compatibility needs version policies, changelogs, and migration paths. Combining **machine-readable specifications, developer guides, error catalogs, failure examples, and contract tests** turns promises into testable contracts—empowering consumers to build accurate, secure, and resilient integrations.
