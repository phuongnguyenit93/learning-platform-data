# Preventing One Dependency Failure from Breaking the Entire Experience

A checkout screen may call an aggregated API to fetch product info, a price quote, inventory, shipping address, and recommended items. When the recommendation service fails, users should still be able to view the product and price quote. However, if the pricing validation or ordering permission service is unavailable, the system must never pretend an order was created successfully. Designing APIs at multi-system boundaries requires knowing **which failures can be isolated**, **which parts can degrade gracefully**, and **when operations must halt to protect data integrity**.

This lesson covers *fault isolation* and *graceful degradation* in APIs. The scope spans request-response contract design, dividing roles across gateways/BFFs/business services, timeouts, retries, caching, asynchrony, and observability. Resilience techniques help only when paired with clear boundaries; applying retries or fallbacks indiscriminately can sometimes worsen an outage.

## 1. Why Can One Broken Dependency Break the Entire API?

Consider an aggregated endpoint:

```http
GET /mobile/checkout-preview?sku=SKU-123&quantity=2
```

The BFF fetches data sequentially from three services:

1. **Catalog service:** product name and image.
2. **Quote service:** total amount, currency, and quote expiration time.
3. **Recommendation service:** complementary items to buy alongside.

If the BFF runs sequentially and requires all three calls to succeed before responding, a timeout in the Recommendation service alone causes the entire screen to return `500` or hang for ages. From the user's perspective, this is unacceptable: recommendations are a convenience add-on, not something that determines quote validity.

Common causes of cascading failures go beyond a single service going down:

| Propagation Mechanism | Consequence |
| --- | --- |
| A dependency call without a timeout | Requests hold connections, tie up workers/connections, and build up queues |
| Simultaneous retries across multiple layers | Traffic multiplies right when the dependency is overloaded |
| Requests sharing one pool across all dependencies | Slow dependencies exhaust resources so healthy calls also wait |
| Aggregating data by requiring every source to succeed | Supplemental service failures bring down the whole response |
| Caches/fallbacks lacking clear freshness | API serves stale data as definitively valid, causing bad decisions |
| BFF auto-confirming business actions on upstream errors | Can create duplicate orders, wrong prices, or misrecorded payments |

The goal is shrinking the *blast radius*—the impact zone of a failure. A failing dependency should break at most the features genuinely dependent on it, while the rest continue serving per committed contracts.

## 2. First Step: Classify Dependencies by Business Meaning

Safe fallbacks cannot be chosen without distinguishing **mandatory data** from **optional data** for each operation. The same service may be critical in one action and non-critical in another.

| Action/API | Dependency | Criticality | When Dependency Fails |
| --- | --- | --- | --- |
| View product details | Product images | Optional if contract allows | Show placeholder image or hide image, clearly stating status |
| View product details | Product name/SKU info | Mandatory for the designed response | Return an appropriate error if no trustworthy source exists |
| Checkout preview | Recommendation service | Optional | Hide recommendations without dropping the price quote |
| Checkout preview | Quote service | Mandatory to display usable pricing | Never display a guessed price |
| Confirm order creation | Pricing rules, order state, sale terms | Mandatory | Reject or move to a clearly defined pending workflow |
| Payment | Outcome from payment gateway | Mandatory to conclude transaction finished | Keep state unknown/processing and reconcile; never report payment succeeded |
| Admin overview page | Recent view statistics | Potentially optional | Show last-updated timestamp and temporarily unavailable status |

One design criterion is **the consequence of acting on wrong data**. Missing images or recommendations slightly degrade UX; inaccurate checkout prices, access rights, order statuses, and payment outcomes cause data corruption, financial loss, or security breaches.

Build a *dependency map* for each API: which sources are called, which data is mandatory, which can be served stale, maximum allowed staleness, maximum response budgets, and behavior when each source fails. These are API contract and business decisions, not mere infrastructure configs.

## 3. Dividing Roles Across Gateways, BFFs, and Business Services During Outages

Three layers guard different boundaries:

| Layer | Primary Resilience Responsibilities | What It Must Not Do |
| --- | --- | --- |
| **API gateway** | Limit inbound traffic, enforce connection/upstream timeouts, route to healthy backends where mechanisms exist, enforce edge policies, emit metrics/traces | Decide prices, inventory, or declare transactions completed |
| **BFF** | Budget response time for the screen, parallelize independent dependencies, separate essential vs. supplemental parts, return degraded responses per client contract | Ignore mandatory business errors or fabricate transaction data |
| **Business service** | Maintain state invariants, idempotency, transaction control, safe downstream timeouts/retries, manage workflows and compensation | Skip permission and state checks assuming gateway/BFF handled them |

Example flow for the preview screen:

```mermaid
flowchart LR
    Client["Mobile client"] --> Gateway["API gateway"]
    Gateway --> BFF["Checkout BFF"]
    BFF --> Catalog["Catalog<br/>mandatory"]
    BFF --> Quote["Quote<br/>mandatory"]
    BFF --> Reco["Recommendation<br/>optional"]
    Reco -. "timeout" .-> BFF
    Catalog --> BFF
    Quote --> BFF
    BFF --> Result["HTTP 200<br/>full quote<br/>recommendations unavailable"]
    Result --> Client
```

If Quote service fails in this same scenario, the BFF cannot return a valid "confirmed quote." The gateway must not pull stale pricing or turn that failure into a success response. The BFF must return an explicit error to the client, or switch to a view-only mode labeled "price unavailable" **only if product design explicitly defined a contract for that mode**.

## 4. Designing Timeout Budgets from the Outside In

An HTTP request must not wait indefinitely. If the client tolerates roughly one second maximum, every internal hop must consume less than the remaining time so enough buffer stays to assemble the response.

An **illustrative** budget, measured from gateway receipt:

| Component | Suggested Limit in Example | Meaning |
| --- | ---: | --- |
| Total request at gateway | 1,000 ms | Entry-point deadline |
| BFF total internal processing | Max 800 ms | Reserves room for network transit, response encoding, and overhead |
| Catalog | Max 300 ms | Critical call |
| Quote | Max 450 ms | Critical call |
| Recommendation | Max 120 ms | Supplemental; drop recommendations when time expires |

Independent calls should run **in parallel**, avoiding summing 300 + 450 + 120 ms into mandatory wait time. Still, network transit, scheduling, processing, and intermediate hops must fit within the overall budget.

Operational guidelines:

- Set a **total deadline** and **per-dependency timeouts**. Child timeouts must not exceed the parent request's remaining time; if 90 ms remains, do not start a call budgeted for 450 ms.
- Propagate cancellation signals when requests expire or clients disconnect, if supported by the HTTP client/SDK. Do not keep holding connections to finish calls nobody is waiting on anymore, except accepted business work intended to run independently.
- Bound both connect time and response read time where libraries permit; a "connect timeout" alone fails to protect against a backend that connects immediately then streams bytes glacially.
- Pick thresholds using latency distributions, service goals, and dependency profiles. Thresholds set too low trigger false errors; set too high, they accumulate queued requests.

**Note:** A timeout does not mean an external operation never occurred. If an order creation or payment request times out while the backend is still processing, clients cannot infer the order wasn't created. Use idempotency, tracking IDs, and status lookups before retrying.

## 5. Resource Isolation: Bulkheads and Circuit Breakers

### Bulkheads: Bounding the Blast Radius of One Slow Dependency

*Bulkhead* borrows from watertight ship compartments: if one compartment floods, others stay afloat. In APIs, limit concurrent calls or queues dedicated to each dependency.

For instance, the BFF caps concurrent calls to Recommendation service at 20. When exceeded, the BFF quickly drops recommendations or applies a controlled fallback instead of letting 200 requests occupy every process connection. Catalog and Quote calls use independent resource budgets, avoiding blockage from slow recommendations.

Bulkheads can use semaphores, separate connection pools, isolated queues, or client-side concurrency caps. Limits must pair with full-capacity behavior: fail fast, fallback, or deadline-bounded queues. An unbounded queue merely converts connection exhaustion into memory bloat and latency spikes.

### Circuit Breakers: Stop Hammering a Failing Dependency

A *circuit breaker* tracks errors or timeouts and temporarily halts calls to a dependency showing signs of unavailability. Common state model:

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error threshold breached in window
    Open --> HalfOpen: Cooldown timer expires
    HalfOpen --> Closed: Probes succeed sufficiently
    HalfOpen --> Open: Probe continues failing
```

- **Closed:** lets requests pass, measuring errors and latency.
- **Open:** fails fast or serves fallbacks, relieving load on the struggling dependency.
- **Half-open:** lets a limited number of probe requests through to test recovery.

Never trip a circuit over a single error. Require sufficient sample sizes, clear failure criteria, and tuned thresholds. Valid business errors like `400 Validation Failed` or `409 Conflict` usually do not indicate backend unavailability; feeding them into breaker failure rates causes the breaker to block normal requests.

Circuit breakers protect resources without replacing timeouts, bulkheads, rate limiting, or admission control. When the circuit opens for a **mandatory** service, the API must still return an explicit error; breakers do not grant license to guess business data.

## 6. Retries Require Budgets, Conditions, and Safeguards Against Error Storms

Retries help recover from transient faults like connection resets or brief `503`s. Yet when gateway, BFF, and services each retry three times, a single user request multiplies into heavy load on an already struggling system.

For example, with three layers each permitting up to three **attempts** (including the initial one): theoretically a call path can amplify up to `3 × 3 × 3 = 27` attempts reaching the deepest dependency. That illustrative figure depends on nesting structure, yet shows why retry policies need coordination.

Designing safe retries:

1. **Retry only recoverable errors.** Connect timeouts, transient network errors, or `503`s are candidates. Never auto-retry validation errors, malformed data, missing permissions, or permanent business conflicts.
2. **Verify operation idempotency.** Read-only `GET` requests normally tolerate retries if side-effect-free. Order-creating `POST`s can retry safely only when the server genuinely enforces idempotency; sending an `Idempotency-Key` header alone is not enough.
3. **Keep attempt counts small and bounded by deadline.** Never launch a retry if insufficient time remains for it to finish meaningfully.
4. **Use exponential backoff with jitter** to prevent synchronized waves of clients retrying simultaneously. Honor `Retry-After` when supported and compatible with the client's budget.
5. **Enforce system-wide retry budgets.** During widespread backend errors, cap the percentage of retry traffic added atop normal traffic.
6. **Avoid retrying at every layer.** Designate which layer owns retries for a hop; other layers typically pass clear semantic errors upward.

For `429 Too Many Requests`, clients can retry after the indicated wait if the operation allows it and budgets/quotas remain. Never turn `429` into an immediate tight retry loop.

## 7. Response Contracts When Only Part of the Experience Works

A useful technique is *partial response*: the API returns available data and marks which portions are unavailable. This fits **non-mandatory** information in read operations—like recommendations, extra images, or homepage stats. Clients must be able to distinguish **valid empty data** from **unable to fetch data**.

Example when Recommendation service times out:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store
```

```json
{
  "product": {
    "sku": "SKU-123",
    "name": "Insulated Bottle"
  },
  "quote": {
    "quoteId": "quote-908",
    "totalAmount": 380000,
    "currency": "VND",
    "expiresAt": "2026-11-27T14:30:00Z"
  },
  "sections": {
    "recommendations": {
      "state": "unavailable",
      "items": null
    }
  },
  "completeness": "partial"
}
```

In this contract, `items: []` with `state: "ready"` means the service returned a valid result with zero recommendations. `state: "unavailable"` means recommendations failed to load. The client can hide the recommendations widget or show a subtle notice without blocking the screen. Never put stack traces, internal hostnames, or sensitive upstream error details into the response.

**Why can HTTP 200 still fit?** If the endpoint's purpose is delivering a preview screen with optional recommendations, the request succeeded under a **contract supporting graceful degradation**, making `200 OK` a reasonable choice. Document partial states in schemas/OpenAPI, client docs, and contract tests. Never blindly use `206 Partial Content`: in HTTP, `206` is reserved for returning one or more byte ranges matching a `Range` request, not a general convention for missing aggregated sections.

If Quote service is mandatory and reliable pricing is missing, the endpoint must fail cleanly. Example:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 5
```

```json
{
  "type": "https://api.example.test/problems/quote-unavailable",
  "title": "Price quote is temporarily unavailable",
  "status": 503,
  "code": "QUOTE_UNAVAILABLE",
  "traceId": "7d5f02a1"
}
```

`503` fits when the aggregating service is temporarily unable to serve; `504 Gateway Timeout` fits when a component acting as a gateway/proxy times out waiting upstream. HTTP statuses must reflect **actual error semantics** and the API contract—never force every timeout to `500` or every scenario to `200`. Include `Retry-After` only when the server has a basis to suggest a retry delay; 5 seconds above is illustrative.

### Fallbacks That Must Never Corrupt Business Logic

- Display a placeholder image: usually safe if UI distinguishes it from real photos.
- Serve cached help articles: appropriate within bounded staleness.
- Use a stale price as a **committed checkout price**: unsafe unless re-verified by the pricing service.
- Treat a payment gateway timeout as "paid": unsafe; state may be unknown.
- Bypass access control when IAM/authorization fails: unsafe; deny or apply a specifically designed and approved policy.

Never "fail open" on security checks or business invariants merely to boost `200` response rates.

## 8. BFF Implementation Example: Parallelism, Deadlines, and Degraded Output

The TypeScript snippet below illustrates an endpoint aggregating product info, a quote, and recommendations. This is **illustrative code**: `catalogClient`, `quoteClient`, and `recommendationClient` represent application HTTP adapters that must propagate `AbortSignal` down to real connections and bound internal queues. The example assumes runtime support for `AbortSignal.timeout()` and `AbortSignal.any()`.

```typescript
type Product = { sku: string; name: string };
type Quote = {
  quoteId: string;
  totalAmount: number;
  currency: string;
  expiresAt: string;
};
type Recommendation = { sku: string; name: string };

async function withinDeadline<T>(
  call: (signal: AbortSignal) => Promise<T>,
  requestSignal: AbortSignal,
  timeoutMs: number
): Promise<T> {
  const signal = AbortSignal.any([
    requestSignal,
    AbortSignal.timeout(timeoutMs)
  ]);
  return call(signal);
}

async function checkoutPreview(
  sku: string,
  quantity: number,
  requestSignal: AbortSignal
) {
  // Independent calls execute in parallel.
  const [productResult, quoteResult, recommendationResult] =
    await Promise.allSettled([
      withinDeadline(
        signal => catalogClient.getProduct(sku, { signal }),
        requestSignal, 300
      ) as Promise<Product>,
      withinDeadline(
        signal => quoteClient.getQuote(sku, quantity, { signal }),
        requestSignal, 450
      ) as Promise<Quote>,
      withinDeadline(
        signal => recommendationClient.getBySku(sku, { signal }),
        requestSignal, 120
      ) as Promise<Recommendation[]>
    ]);

  // These two sources are mandatory for the preview contract.
  if (productResult.status !== "fulfilled" ||
      quoteResult.status !== "fulfilled") {
    return {
      status: 503,
      body: {
        code: "CHECKOUT_PREVIEW_UNAVAILABLE",
        message: "Unable to load checkout details at this time"
      }
    };
  }

  // Recommendation failure degrades only one UI block.
  const recommendationsReady =
    recommendationResult.status === "fulfilled";

  return {
    status: 200,
    body: {
      product: productResult.value,
      quote: quoteResult.value,
      sections: {
        recommendations: recommendationsReady
          ? { state: "ready", items: recommendationResult.value }
          : { state: "unavailable", items: null }
      },
      completeness: recommendationsReady ? "complete" : "partial"
    }
  };
}
```

Key highlights of the example:

- Recommendations wait at most 120 ms; recommendation failures never block the quote.
- Both mandatory dependencies must succeed; `200` is returned only when essential data exists.
- Responses distinguish valid empty recommendations from load failures.
- Timeouts must be respected by the underlying HTTP client. Timing out a `Promise` without aborting the underlying network request still leaks resources.

In production, **the 300/450/120 ms budgets must be clamped to the BFF request's remaining deadline**; wrap the entire handler and avoid starting new work once expired. Enforce per-dependency concurrency caps, classify errors/timeouts, propagate trace context, and manage retries inside adapters. This snippet omits quotas, circuit breakers, and input validation, which remain mandatory in their respective layers.

Another clean optimization is skipping the Recommendation service altogether when the client is on a poor network or remaining response budget is tiny, provided the mobile contract allows omitting that block. This is an *experience optimization*, not a change to business outcomes.

## 9. Stale Data, Caching, and Asynchrony: Use Only Under Explicit Contracts

### Caching and Stale Data

Caching helps an API keep serving during dependency outages, provided you define:

- **What can be cached?** Public content, images, and some metadata often qualify; tokens, personal info, or transactional prices carry stricter rules.
- **Who is it cached per?** Account/tenant-specific data must partition by identity or permissions to prevent cross-user leaks.
- **How stale may it get?** Set TTLs, stale-serving limits, and how last-updated timestamps appear.
- **What if the cache misses?** Ensure a proper error path; fallbacks cannot assume a warm cache always exists.
- **When must caches invalidate?** Price updates, permission changes, order cancellations, quote expirations, or critical content updates.

For example, a news page may show a saved feed labeled "updated at 10:30" when the news backend briefly fails. On `POST /orders`, a stale quote cache cannot finalize prices: Order service must check live conditions or a valid quote per contract.

HTTP includes directives like `stale-while-revalidate` and `stale-if-error` for suitable caching contexts, yet never assume every gateway, CDN, or client supports them identically. Shared caches must be extra cautious with authenticated data and cache-control headers.

### Shifting Long-Running Operations to Asynchronous Processing

Tasks like generating reports, ERP syncs, or batch jobs can take minutes. Forcing callers to keep HTTP connections open until the final dependency finishes increases timeouts and retries. Design an acceptance API instead:

```http
POST /exports
Idempotency-Key: export-2026-11-27-001
Content-Type: application/json

{"format":"csv","period":"2026-11"}
```

```http
HTTP/1.1 202 Accepted
Location: /exports/jobs/job-127
Content-Type: application/json

{"jobId":"job-127","state":"queued"}
```

Clients poll `GET /exports/jobs/job-127` for `queued`, `running`, `completed`, or `failed`. Return `202 Accepted` only after the system has **durably stored or accepted** the job per commitment, avoiding promising "accepted" while losing messages on process restart. Document result retention, job retries, dead-letter queues, and unrecoverable errors in the contract.

Asynchronous design does not automatically create atomic transactions across systems. For ordering/payment workflows, business services must handle intermediate states, idempotency, reconciliation, and compensating actions if later steps fail.

## 10. Proper Observability: HTTP Success Does Not Mean Every Dependency Is Healthy

When a BFF returns `200` with `completeness="partial"`, dashboards tracking only `5xx` rates miss Recommendation service degradation completely. Measure **endpoint availability** alongside **experience component quality**.

| Metric | Question Answered |
| --- | --- |
| Request rate, latency, HTTP `5xx` rate by route | Is the endpoint meeting its overall commitment? |
| `api_partial_responses_total` | How many successful requests lacked optional sections? |
| `dependency_requests_total{dependency,outcome}` | Which dependencies are succeeding, timing out, failing, or circuit-broken? |
| `dependency_duration_seconds` | How is each dependency's latency distribution shifting? |
| `fallback_activated_total{component,reason}` | Which fallbacks triggered, and why (timeout, error, concurrency cap)? |
| Queued requests, active concurrent calls, breaker state | Is the system nearing overload or failing fast? |
| Valid quote rate, order creation success rate, `pending` count | Are users completing critical business actions? |

Metric names are illustrative. Labels like `route`, `dependency`, `outcome`, and `component` must come from controlled vocabularies. Never attach `order_id`, `client_id`, or `trace_id` to metrics to avoid unbounded cardinality; use access-controlled traces/logs to look up individual requests.

A clean trace shows every BFF-to-dependency call, wait times, timeouts, retries, and fallback choices:

```text
GET /mobile/checkout-preview         460 ms    HTTP 200 (partial)
  ├─ Catalog.getProduct               72 ms    OK
  ├─ Quote.getQuote                  410 ms    OK
  └─ Recommendation.getBySku         120 ms    TIMEOUT -> fallback
```

Such telemetry helps operators distinguish "requests returned success" from "user experience quality is degraded." You can define separate SLIs/SLOs for screen load times, optional block completeness, and business action completion rates. Avoid paging on-call at payment-outage urgency for recommendation errors, yet never let fallbacks run silently unnoticed.

## 11. Test Scenarios for Preventing Cascading Failures

Before shipping a multi-dependency endpoint, run controlled tests in suitable environments:

| Injected Scenario | Expected Behavior | Evidence to Measure |
| --- | --- | --- |
| Recommendation times out | Preview API still returns full product/quote; recommendations marked unavailable | HTTP `200` per contract, `partial` count increases, total time stays within budget |
| Quote service fails | No fake price shown or order confirmation allowed on unverified pricing | Stable error code returned, zero invalid orders created |
| Recommendation slows under high concurrency | Catalog/Quote resource pools remain unexhausted | Bounded concurrency, bounded queues, critical path p95 stays controlled |
| Uncoordinated retries across gateway and BFF | Detects load amplification to consolidate retry ownership | Attempt count per request and downstream traffic volume |
| Client disconnects or deadline expires | Cancellable downstream calls terminate | In-flight work and connections do not grow endlessly |
| Resent `POST` after ambiguous timeout | No duplicate orders or double payments | Idempotency and state reconciliation |
| Cache holds data past allowed freshness | Stale data never confirms transactions | Contract-compliant error/unavailable outcome |
| Dependency recovers | Circuit breaker closes smoothly, traffic ramps back cleanly | Half-open probes and error metrics normalize |

Testing goes beyond HTTP status codes; inspect response times, system resources, deep call counts, and data consistency. An API with "zero 500s" that creates duplicate orders or returns wrong prices is still a severe failure.

## 12. Decision Process When Designing an Aggregated Endpoint

When building an API or adding a new dependency, teams can follow this sequence:

1. **Inventory experience components.** Which data is essential for the user's task, and which can be hidden or delayed?
2. **Set ownership boundaries.** Gateways handle communication policies, BFFs aggregate experiences, business services validate conditions and own state.
3. **Define the degradation contract.** For each optional part, specify `ready`, `unavailable`, `stale` (if allowed), freshness limits, and client display rules.
4. **Set deadlines and resource caps.** Total deadlines, per-hop timeouts, concurrency pools, circuit breakers, and budgeted retry policies.
5. **Safeguard data and state-changing actions.** Enforce permissions, idempotency, transaction states, reconciliation, and avoid reporting success while outcomes remain ambiguous.
6. **Publish contracts and measure quality.** Write schemas/OpenAPI, error examples, partial/fallback metrics, and traces; test timeouts, overload, and recovery.

**Remember:** Preventing one dependency failure from breaking the whole experience does not mean always trying to return `200 OK`. For supplemental data, systems can degrade transparently so users continue working. For pricing, permissions, orders, and payments, systems must preserve correctness—even when that means returning errors or processing asynchronously. Clear API boundaries make explicit what remains usable, what is uncertain, and who is responsible for recovering each part.
