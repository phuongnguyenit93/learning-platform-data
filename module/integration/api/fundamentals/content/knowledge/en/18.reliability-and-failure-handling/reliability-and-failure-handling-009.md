# Designing Graceful Degradation When an Integration Capability Is Unavailable

## 1. Scenario: One Secondary Service Fails — Why Should the Whole API Go Down?

An e-commerce platform exposes **Product API** for partner apps to display product information. When a client requests a product, the system may need to assemble data from several places:

~~~mermaid
flowchart LR
    C["Partner app"] --> G["Product API"]
    G --> P["Product Catalog"]
    G --> R["Recommendations"]
    G --> I["Inventory"]
    G --> PR["Pricing"]
    R --> ML["Recommendation model"]
~~~

Suppose Product Catalog still returns names, descriptions, and images; Pricing still provides prices; yet Recommendations times out. If Product API treats **every dependency as mandatory**, a single slow recommendation service can make the entire product page return **503**. Users cannot even view basic data that is working fine.

Conversely, if **Inventory** cannot confirm stock, the server must not simply treat "could not reach Inventory" as **"in stock"** and allow ordering. For payments, if Payment API disconnects after receiving a request, the server must not arbitrarily declare "payment failed, go ahead and retry" because the transaction may already have been recorded.

**Graceful degradation** means the system preserves capabilities that remain **safe, contract-compliant, and useful** when one or more dependencies are unavailable, while **surfacing the limits of the result** instead of fabricating false success.

The lesson **"Designing Graceful Degradation When an Integration Capability Is Unavailable"** belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module approaches designing APIs as **communication contracts between systems**, from request-response and HTTP to payloads, errors, versioning, security, performance, and compatibility. In this context, graceful degradation **is not just exception handling**; it is a decision about what business meaning the API can still guarantee.

**After this lesson, learners will be able to:**

1. Classify integration capabilities into **mandatory, optional, and conditional**, per operation.
2. Distinguish **safe fallbacks**, **bounded stale data**, **partial responses**, **async acceptance**, and cases requiring **fail closed**.
3. Design clear HTTP/JSON contracts when part of a result is unavailable, avoiding confusing **unavailable** with **empty**, **false**, or **zero**.
4. Apply timeout budgets, circuit breakers, bulkheads, retries/backoff, and load shedding to prevent fault propagation.
5. Handle side-effecting operations using **unknown outcome** states, idempotency, outboxes, queues, and reconciliation.
6. Define degraded states, recovery mechanisms, observability, SLOs, and fault-injection testing.
7. Write OpenAPI docs and test matrices so clients continue acting safely when dependencies fail.

> **Central principle:** **Degrade only what can degrade without breaking safety, correctness, and the API's business commitments.** When core guarantees cannot be met, reject or transition to an **explicitly designed** asynchronous state rather than faking success.

## 2. The Concept of "Integration Capability" and Failure Boundaries

In an aggregator API, a single request may rely on multiple **capabilities**:

| Capability | Example dependency source | Output provided |
|---|---|---|
| Product lookup | Catalog database/service | Name, description, SKU |
| Current price | Pricing service | Active price and quoting terms |
| Related suggestions | Recommendation service | List of suggested items |
| Stock verification | Inventory service | Reservation ability and available count |
| Taxes/fees | Tax/shipping service | Estimated payable total |
| Payment | Payment provider | Authorization/capture status |
| Audit logging | Event/log pipeline | Activity proof, reconciliation, compliance |
| Identity/permissions | Identity/authorization system | Permission to view or mutate resources |

A **capability** differs from a **server**. Multiple capabilities can run on one service, or one capability may span multiple services. "Recommendations failed" might stem from networking, an ML model, a database, or quotas, yet for Product API the immediate fact is that **the recommendation feature no longer meets its time/contract bounds**.

### 2.1. Unavailability Takes Many Forms

- **Connection refused / DNS / TLS failure:** channel could not be established.
- **Timeout:** no result within deadline; downstream work state may be unknown.
- **HTTP 429 / 503:** dependency rejects due to rate/quota/capacity.
- **HTTP 502 / 504 at gateway:** communication failure or upstream wait timeout.
- **Schema-invalid response:** data arrived yet cannot be trusted/parsed.
- **Valid empty response:** genuinely zero recommendations, completely different from a timeout.
- **Stale result:** returned data fails freshness SLOs.
- **Partial dependency response:** only a subset of data or one shard was read.
- **Permission changed:** access denied, never a case to fall back to a broader-access source.

**Never use a catch-all "on any error return empty array" handler.** Each case above has distinct semantics and recovery actions.

### 2.2. Dependency Faults Differ from Client Contract Violations

A client sending malformed JSON needs **400**; an invalid token needs **401**; missing scopes need **403**. Never call those "system degraded" and switch to a 200 response.

Graceful degradation targets **an authorized capability that is temporarily unable to execute**, never skipping input validation, authentication, or authorization.

## 3. Four Ways an API Can Respond to Dependency Failures

| Pattern | Meaning | Example | Caveat |
|---|---|---|---|
| **Fail fast/closed** | Cannot uphold core behavior so reject | Cannot verify access to sensitive data | Never replace failure with success |
| **Declared partial result** | Return main part and mark secondary capability unavailable | Catalog present, recommendations timed out | Clients must distinguish missing data from truly empty lists |
| **Alternative data fallback** | Use cache/snapshot/backup source per policy | Older suggestions within allowed TTL | Requires freshness, provenance, authorization, and reliability |
| **Asynchronous acceptance** | Persist durably, process later | Create export job when report engine is slow | 202 does not promise completion; requires job status |

### 3.1. Degradation Does Not Always Mean "Return 200"

If the remaining parts still fulfill the core promise, **200** with degraded metadata can make sense. If the core promise cannot be fulfilled, **503** or an appropriate error is more accurate. If the request is **durably persisted for later execution**, **202** can fit.

**The HTTP status depends on whole-request semantics**, not simply how many downstream services are green or red.

### 3.2. Fallbacks Must Be Defined Before Incidents

If an API normally returns real-time prices, yet silently serves a 12-day-old price when Pricing fails without notifying clients, that is poor graceful degradation: users see wrong prices and the contract is violated.

Fallback design must define upfront:

- Where does substitute data come from?
- How old may it be at most?
- Which operations permit it?
- Who is authorized to view it?
- Does the response flag missing/freshness state?
- What happens when no qualifying fallback exists?

## 4. Classifying Critical, Optional, and Conditional per Operation

A capability **does not carry one fixed criticality label across every context**.

| Capability | GET product showcase page | POST order reservation | GET payment receipt |
|---|---|---|---|
| Catalog name/description | **Mandatory** to display product | May already be snapshotted in command | Depends on representation |
| Recommendations | **Optional** | Unrelated | Unrelated |
| Pricing | Reference quote if policy allows | **Mandatory** to confirm total/price | Needs committed transaction price |
| Inventory | May show "stock unknown" | **Mandatory** if contract promises immediate hold | Unrelated |
| Payment status | Usually unneeded | Depends on payment flow | **Mandatory** to confirm "paid" |
| Audit trail | May be secondary metric | May be **mandatory** for compliance | May be mandatory |
| Authorization | **Mandatory** for protected data | **Mandatory** | **Mandatory** |

### 4.1. Critical Means It Cannot Be Safely Faked

For example, an order counts as **PLACED** only after inventory reservation succeeds. If Inventory API times out, it cannot be treated as succeeded. You may create a **PENDING_INVENTORY** state if the business workflow explicitly supports it, yet **never return PLACED**.

### 4.2. Optional Does Not Permit Wrong Data

Recommendations may be optional on product display, yet if a client requests **include=recommendations&require=all**, that same capability becomes **mandatory for that specific request** if the contract supports an "all-or-nothing" mode.

### 4.3. Conditional Depends on Current Request Intent

Example:

~~~http
GET /v1/products/prod_42?include=recommendations,availability HTTP/1.1
Accept: application/json
~~~

If the client wants product display without placing an order, availability can show **UNKNOWN**. If the client uses this page to trigger an immediate purchase, an authoritative inventory verification must occur at **reserve/commit time**, regardless of whether GET returned "inStock=true."

### 4.4. Document the Classification Matrix Explicitly

Every operation should have an agreed **dependency criticality matrix** signed off by API owners, security, domain experts, SRE, and client stakeholders. Docs that merely say "fall back on error" without this matrix lead to bad calls right in the middle of outages.

## 5. Preserving Data Meaning: Empty, Unknown, Unavailable, and Stale

A dangerous mistake:

~~~json
{
  "productId": "prod_42",
  "recommendations": []
}
~~~

If Recommendations API times out and Product API returns an empty array, clients cannot distinguish:

1. System queried successfully and **there are zero recommendations**.
2. System **could not query recommendations**.
3. System queried, yet permission filters hid all items.
4. Data was not requested.
5. System fell back to an empty fallback.

Likewise, never use **stock=0** to mean "could not verify inventory," because **out of stock** and **stock unknown** are two different business states.

### 5.1. Separating Data and Capability State

Illustrative response:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "product": {
    "id": "prod_42",
    "name": "Insulated Water Bottle",
    "price": {
      "amount": "350000",
      "currency": "VND",
      "verifiedAt": "2026-11-27T09:00:00Z"
    }
  },
  "extensions": {
    "recommendations": {
      "state": "UNAVAILABLE",
      "items": null
    },
    "availability": {
      "state": "UNKNOWN",
      "quantity": null
    }
  },
  "degradation": {
    "state": "PARTIAL",
    "unavailableCapabilities": [
      "recommendations",
      "availability"
    ]
  }
}
~~~

This is a **custom schema defined by the example API**, with no universal standard dictating **extensions/degradation** fields.

- **UNAVAILABLE** means the capability could not retrieve data in this request.
- **UNKNOWN** means the system cannot assert a domain state such as in-stock vs. out-of-stock.
- **null** here is reserved by contract for "no reliable value to publish," not implicitly "empty."
- **PARTIAL** states clearly that the request fulfilled its core objective while missing requested extensions.

### 5.2. When There Are Truly Zero Recommendations

~~~json
{
  "recommendations": {
    "state": "AVAILABLE",
    "items": []
  }
}
~~~

Here **items=[]** is a confirmed result meaning **zero items**. Never conflate it with **UNAVAILABLE**.

### 5.3. When Fallback Uses Permitted Older Data

~~~json
{
  "recommendations": {
    "state": "STALE_FALLBACK",
    "items": [
      {"id": "prod_57"},
      {"id": "prod_61"}
    ],
    "asOf": "2026-11-27T08:55:00Z",
    "freshnessAgeSeconds": 300,
    "source": "last-known-good"
  }
}
~~~

The client can render suggestions because the product team approved up to 10-minute-old fallbacks. Never apply this to **financial decisions, access control, or stock commitments** if older data is unsafe.

### 5.4. Absent Fields Also Need Clear Semantics

If **include=recommendations** was not requested, the recommendations field may be **omitted**. Yet if the client **requested it**, the API must cleanly separate **not requested**, **no results**, **unknown**, **unavailable**, and **stale data served** per contract.

This is a matter of **schema and communication**, not just implementation.

## 6. Response Envelopes for Partial Results and Compatibility

A minimal contract:

~~~json
{
  "data": {
    "id": "prod_42",
    "name": "Insulated Water Bottle"
  },
  "capabilities": {
    "catalog": {
      "state": "AVAILABLE"
    },
    "recommendations": {
      "state": "UNAVAILABLE",
      "retryable": true
    }
  },
  "degraded": true,
  "requestId": "req_prod_42"
}
~~~

When designing envelopes, weigh:

- **Core content:** what must be present for status 200 to remain valid?
- **Extension contract:** do optional fields carry independent state/status?
- **Client compatibility:** do older clients understand new state enums and nullable fields?
- **Error code:** do capabilities need dedicated refresh hints?
- **RequestId:** aids correlation, though does not replace internal observability.
- **Security:** omit internal hostnames, stack traces, and internal dependency IDs from public responses.

### 6.1. Never Arbitrarily Change Field Types

An API originally publishing:

~~~json
{
  "recommendations": []
}
~~~

cannot abruptly change to:

~~~json
{
  "recommendations": {
    "state": "UNAVAILABLE",
    "items": null
  }
}
~~~

if existing clients expect an array. That is a breaking schema change. More compatible options include:

- Keeping **recommendations** in its existing schema while adding **recommendationsStatus** metadata, if meaning is preserved.
- Introducing the new field/representation under a new API version.
- Supporting an **include** param or new media type so clients opt into degradation metadata.
- Adding only extension-safe properties that older clients safely ignore.

Do not keep serving a "fake" empty array just for compatibility if it causes clients to misdecide: when safe expression is impossible, evolve the contract in a controlled way.

### 6.2. Enums Need an Extensibility Strategy

If using **AVAILABLE**, **UNAVAILABLE**, **STALE_FALLBACK**, clients must handle unfamiliar states fail-safely. For decorative capabilities, an unfamiliar state can hide that UI block. For transaction-deciding capabilities, an unfamiliar state must halt progress rather than defaulting to **AVAILABLE**.

### 6.3. An Aggregate Flag Does Not Replace Per-Capability Status

**degraded=true** alerts clients quickly, yet does not tell **which part** is missing or whether remaining data is usable. Explicit structure for critical capabilities and client guidance are required.

## 7. Choosing HTTP Status Codes for Graceful Degradation

An important question: **should any downstream failure return HTTP 206?** Usually the answer is **no**.

| Situation | Typical suitable HTTP status | Meaning |
|---|---|---|
| Core resource complete, optional extension missing and schema allows | **200 OK** | Whole request succeeded under degraded contract |
| Long task durably accepted for later processing | **202 Accepted** | Final business outcome not yet confirmed |
| Core operation impossible due to capacity/dependencies | **503 Service Unavailable** | Temporarily unavailable |
| Gateway received invalid upstream response | **502 Bad Gateway** | Gateway/upstream response error |
| Gateway timed out waiting for upstream | **504 Gateway Timeout** | Timeout in gateway/proxy role |
| Resource state prevents applying command | **409 Conflict** | Business state conflict |
| Caller lacks permissions/account revoked | **401/403/404** per policy | Never "fall back on permissions" |
| Request rate-limited | **429 Too Many Requests** | Caller must slow down |
| Invalid input | **400/422** per contract | Fix request instead of retrying |

### 7.1. Why Is 206 Partial Content Not "Partial Business Success"?

**206 Partial Content** in HTTP is for **range requests**, returning a byte or unit range of a representation. It is **not a generic code** for "we could not fetch Recommendations."

If an API expresses an aggregated response missing a capability, use **200 + meaningful metadata**, or **503** when core fails. Never redefine 206 against HTTP semantics, which confuses clients and caches.

### 7.2. Should You Use 207 Multi-Status?

**207 Multi-Status** comes from WebDAV for conveying multiple statuses in one response. It is not automatically suitable for every aggregated JSON API just because two downstreams exist. Choosing a multi-status contract requires full semantic documentation and client support; most cases are simpler to integrate using **200 + per-capability status**.

### 7.3. 424 Failed Dependency Is Not Automatically a Universal Answer

**424 Failed Dependency** also comes from WebDAV, not a mandatory universal status for every microservice failure. Many APIs use **503**, gateway **502/504**, or **business-specific error codes** to convey the exact cause.

### 7.4. 503 and Retry-After

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/capability-temporarily-unavailable",
  "title": "Requested capability temporarily unavailable",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE",
  "requestId": "req_checkout_42",
  "action": "RETRY_OR_CHECK_STATUS"
}
~~~

**Retry-After** advises retry timing, not a guarantee the dependency will recover on time. **code/action/requestId** are RFC 9457 Problem Details contract extensions, not standard-mandated fields.

### 7.5. Gateway Errors May Lack JSON Schemas

When a reverse proxy emits 502/504, the body may be HTML or empty. Clients must inspect **HTTP status and Content-Type** for safe fallback rather than assuming every network error carries JSON with an error code. Consistent error contracts across edges require configuring gateways as well.

## 8. Designing the Policy Matrix: Which Failures Allow Fallback?

A real policy matrix must be defined **per operation**.

| Operation | Failing capability | Permitted fallback | Forbidden |
|---|---|---|---|
| GET /products/{id} | Recommendations | Hide suggestions or short-TTL cache with freshness | Returning [] without distinguishing empty from unavailable |
| GET /products/{id} | Product Catalog | Cannot return core resource | Fabricating product name/SKU |
| GET /products/{id} | Availability | Return UNKNOWN for display only | Treating UNKNOWN as inStock=true |
| POST /orders | Inventory reserve | 503 or PENDING_INVENTORY if workflow designed | Returning CONFIRMED without reserving |
| POST /payments | Payment processor timeout | Record UNKNOWN/PENDING and reconcile via idempotency | Retrying with a new payment key claiming "not charged" |
| GET /reports | Analytics aggregate | Return snapshot only if contract allows stale | Labeling stale snapshot as real-time |
| GET /accounts | Authorization service | Fail closed or use policy-valid scoped auth cache | Skipping permission checks to keep serving data |
| POST /audit-sensitive-action | Audit pipeline | Durable local outbox if compliant, or reject | Dropping mandatory audit while reporting success |

### 8.1. A Fallback Allowed on Request A May Be Forbidden on Request B

**Stale stock levels** may suit an "informational" badge yet must never authorize reserving inventory. An **estimated price** can display labeled "estimated," yet must never be charged when contract requires a confirmed quote.

### 8.2. Fallback Contracts Must Preserve Domain Invariants

If business rules require:

~~~text
order.status == CONFIRMED
    => inventory.reservation confirmed
    => payableAmount accurately determined
    => all applicable payment conditions met
~~~

no degraded mode may ever return **CONFIRMED** while those invariants fail. You may use **PENDING**, **AWAITING_VERIFICATION**, or **REQUIRES_ACTION** if state machines and contracts are designed upfront.

## 9. Choosing Fallback Strategies by Data Reliability

### 9.1. Last-Known-Good Cache

When Recommendations fails, serve the latest known suggestions:

~~~json
{
  "state": "STALE_FALLBACK",
  "items": [
    {"id": "prod_57"},
    {"id": "prod_61"}
  ],
  "asOf": "2026-11-27T08:55:00Z",
  "validUntil": "2026-11-27T09:05:00Z"
}
~~~

Verify **now <= validUntil** on a trusted server clock, tenant/user scope, feature policy, access permissions, schema compatibility, and cache provenance. Never share another user's cache entry if recommendations are personalized.

### 9.2. Static Fallback

A non-personalized list of popular suggestions can be served from static config when the ML service is down. Label its source and filter against policy violations (e.g., removed products, geo-restrictions, revoked distribution rights).

### 9.3. Alternate Provider

A backup Recommendation provider may be tried, ensuring:

- It receives only minimal authorized data.
- Schema/semantic mappings are equivalent.
- Timeouts and quotas fit within the shared budget.
- PII or provider A's credentials never leak to provider B.
- Cost controls and anti-loop rules exist.

A backup provider **is not automatically reliable or accurate** simply because it returns 200.

### 9.4. Omit/Disable Optional Feature

If no valid data exists, the client hides the suggestions block. Often this is simpler and safer than unbounded caching.

### 9.5. Stale Responses on Mandatory Fields

If an endpoint promises the **current payable price**, it cannot serve stale prices indefinitely while claiming 200 "exact price." Either **reshape the contract** into a time-bounded quote or error out when committed pricing cannot be verified. Fallbacks must never change the meaning of a field clients rely upon.

## 10. Freshness and Staleness Are Part of the Contract

**Having data** does not mean **the data is fresh enough**.

A concrete policy should answer:

| Question | Example decision |
|---|---|
| Max age allowed for suggestion data? | 10 minutes |
| Staleness measured from when? | Verified snapshot timestamp |
| Which clock is used? | Trusted server time |
| If cache expires? | UNAVAILABLE/omit |
| Can another tenant's cache be served? | No |
| When user loses permission after snapshot? | Must re-check authorization |
| Is stale allowed for inventory? | Display-only labeled UNKNOWN/ESTIMATED; never reserve |
| When outage ends, prefer fresh results? | Yes, per recovery-check policy |

### 10.1. Distinguish max-age and Stale Window

Data can have a **freshness TTL** for normal fresh usage and a longer **stale fallback window** used only when the source fails, accompanied by metadata:

~~~text
freshTTL = 60s
maxStaleFallbackAge = 600s
on fresh cache hit: serve AVAILABLE
on upstream failure and age <= 600s: serve STALE_FALLBACK
otherwise: UNAVAILABLE
~~~

Numbers are illustrative. If an expired cache entry lacks **asOf**, you cannot safely judge data age.

### 10.2. Never Keep Stale Data Alive Forever via Cache Hits

An implementation bug: resetting the freshness timestamp to `now` every time a stale entry is served. After a week-long dependency outage, clients still see "just updated" data. Always preserve **sourceAsOf** from the authoritative update, never conflating cache access time with data creation time.

### 10.3. Clock Skew, Precision, and Timezones

Use UTC timestamps with explicit offsets in APIs, e.g., **2026-11-27T09:00:00Z**. Clock skew across nodes can make caches appear "younger" or expire prematurely; measure drift and use consistent time sources with the cache store.

### 10.4. Track Freshness Metrics

Measure more than cache hit rate: track **fallbackAgeSeconds**, max-stale violations, UNKNOWN response counts, per-tenant freshness distributions, and how often clients act on fallbacks.

## 11. Failure Modes Are Not Limited to Timeouts and HTTP 500

A downstream can **return 200 yet be wrong**:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "inventory": "lots",
  "quantity": -99999999
}
~~~

If the schema requires **quantity >= 0** and clear status enums, that response must be treated as **invalid**, not "dependency healthy because status=200."

### 11.1. Validate Response Schemas and Semantic Constraints

Distinguish:

- Transport success: received HTTP 200.
- Protocol success: valid Content-Type and parseable JSON.
- Schema success: valid fields/types.
- Domain success: values obey business rules, e.g., valid currency and non-negative quantity.
- Freshness success: data is recent enough for the operation.

Only when all relevant checks pass should the API use the response as truth for business actions.

### 11.2. Errors That Should Not Retry

- **400/422 from downstream:** request mapping may be broken; retrying verbatim fixes nothing.
- **401/403:** bad credentials/scopes; never bypass auth.
- **404:** may mean valid absence or mapping mismatch; consult contract.
- **409:** business conflict needing domain handling.
- **429/503/504:** bounded retries possible for suitable operations after checking Retry-After/deadlines/idempotency.
- **Malformed JSON/unknown schema:** usually version/contract drift; never treat as valid data.

### 11.3. Item-Specific Errors

If a recommendation returns a nonexistent product ID, it can be filtered out if the API only promises **catalog-valid suggestions** and enough items remain. Yet a failed item inside a payment batch must never be silently dropped while reporting the entire batch succeeded.

**Degradation granularity depends on per-item business semantics**, not merely "a few rows errored."

## 12. Timeout Budgets: Reserving Time for Core and Fallbacks

An API with a 1-second deadline that sequentially calls 4 downstreams each with a 1-second timeout easily produces tail latencies exceeding 4 seconds.

### 12.1. End-to-End Budgeting

Example time limits:

~~~text
Client overall deadline:       1200 ms
Gateway + auth + network:       120 ms
Product Catalog (critical):     250 ms
Pricing (conditional):          200 ms
Recommendations (optional):     150 ms
Inventory (display-only):       150 ms
Response construction margin:   100 ms
Reserved jitter/safety:         230 ms
~~~

This is an **illustrative budget**, not a mandatory formula. Calls can run in parallel when safe; every branch deadline must derive from the **overall deadline**, never resetting to a full timeout on each retry.

### 12.2. Deadline Propagation

~~~text
remaining = overallDeadline - now
if remaining <= requiredResponseMargin:
    stop waiting for optional capability
else:
    childTimeout = min(capabilityTimeout, remaining - responseMargin)
~~~

If Recommendations misses the optional branch deadline, the server can **cancel/ignore** it and return the core response. Ensure downstream tasks either stop cleanly or late arrivals **never silently mutate state/side effects**.

### 12.3. Do Not Wait for Optional Features Until the Last Millisecond

If Product Catalog finishes in 150 ms while Recommendations takes 900 ms, the API avoids dragging out latency when Recommendations is optional. Cap Recommendations at 150 ms and degrade if exceeded, provided the contract does not demand a complete response.

### 12.4. Hedging Has a Cost

Sending a backup request to another replica when the first is slow can lower tail latency for **read-only idempotent** operations in some environments. Yet it **increases downstream load**, is unsuitable for POST/charges or overloaded systems, and requires strict policies, delay thresholds, and retry budgets.

## 13. Retries Are Part of the Error Budget, Not a Default Reflex

When Recommendations times out, the server might retry. Yet if multiple layers retry uncoordinatedly, one root request generates far more downstream traffic than intended.

### 13.1. Retry Amplification

Suppose three layers in the integration chain each allow up to three attempts:

~~~text
Client -> Gateway -> Product API -> Recommendations

Each layer can multiply attempts.
3 * 3 * 3 = 27 downstream attempts in the worst case.
~~~

The number 27 is a simplified model illustrating **load multiplication**; real counts depend on retry/attempt counting and call paths. Bombarding an already-slow dependency only pushes it deeper into overload.

### 13.2. Retry Ownership and Budgets

A solid policy requires:

- Every logical operation has a **total attempt cap** and deadline.
- One designated layer handles which errors retry, avoiding SDK + gateway + service all retrying.
- Every attempt draws from **remaining time of the root request**, never resetting timeouts.
- Never retry side-effecting operations without matching idempotency/operation tracking.
- Honor **Retry-After** and jittered backoff where applicable.
- When the circuit breaker is open, never retry behind the breaker.

### 13.3. Exponential Backoff and Jitter

Example for an optional read capability:

~~~text
attempt 1: immediate
attempt 2: after random 100-200ms, if deadline remains
attempt 3: after random 200-400ms, if deadline remains
then: use fallback or UNAVAILABLE per policy
~~~

Numbers are illustrative. On a 300 ms overall deadline, three attempts whose waits exceed 300 ms are impossible. **Jitter** prevents clients from retrying simultaneously on the exact same tick.

### 13.4. GET and POST Do Not Share the Same Retry Risk

HTTP GET is safe/idempotent in intended effect, yet retries still add load and must be bounded. POST may commit side effects before the caller times out.

**Idempotency-Key** links multiple attempts of one business intent, yet is safe only when the backend genuinely persists/deduplicates the operation. Sending a header alone does not make POST idempotent.

### 13.5. Do Not Retry Deterministic Errors

401/403 from bad credentials/permissions, or 400/422 from invalid inputs or schema mapping bugs are rarely fixed by resending unchanged requests. 429/503/504 may conditionally retry depending on request semantics, TTL, and policy.

## 14. Circuit Breakers: Stop Calling Failing Dependencies

A **circuit breaker** limits new calls to a capability exceeding error/slowness thresholds, preventing wasted work and giving downstream a chance to recover.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: errors/timeouts exceed threshold
    Open --> HalfOpen: cooldown interval expires
    HalfOpen --> Closed: probes pass per policy
    HalfOpen --> Open: probes fail/slow
~~~

### 14.1. Three States

- **Closed:** requests pass through; updates metrics and failure window.
- **Open:** blocks new calls quickly, falls back or returns errors per criticality.
- **Half-open:** admits only a **limited number of probes** before reopening full traffic.

### 14.2. Illustrative Thresholds

~~~text
minimumRequestsInWindow = 20
failureRateThreshold = 50%
slowCallThresholdMs = 250
openDurationSeconds = 10
halfOpenMaxProbes = 2
~~~

Never copy these as universal production defaults. Breakers on low-traffic routes must not trip open off a single failed request; require minimum sample sizes and sound statistics.

### 14.3. Classify "Failures" Semantically

- Timeouts/connection resets/dependency 5xxs can count as failures.
- Quota/rate `429`s need separate policies, not automatically proving the dependency is broken.
- `400/422` usually reflect mapping/schema bugs; fix them rather than tripping breakers to hide bugs.
- `401/403` must never trigger fallbacks that skip authentication/authorization.
- HTTP `200` with domain/schema-invalid payloads can count as capability failure.

### 14.4. Breaker Scope

Breakers can be partitioned by **dependency, operation class, or region/failure domain** so a broken recommender does not halt catalog reads. Still, too many arbitrary breaker keys explode memory and cardinality; pick meaningful boundaries.

### 14.5. Open Breakers Do Not Manufacture Success

If Recommendations is optional, the API can serve cache or `UNAVAILABLE`. If a capability is critical, an open breaker must lead to **an error, pending state, or designed business workflow**, never silently demoting critical to optional.

## 15. Bulkheads: Isolating Resources Between Capabilities

If Product API shares 100 worker slots between Catalog and Recommendations, slow Recommendations can occupy all 100 slots, making healthy Catalog stop responding too.

**Bulkheads** partition pools/concurrency/queues by dependency or workload:

~~~mermaid
flowchart LR
    C["Requests"] --> A["Product API"]
    A --> CORE["Catalog pool: 30 slots"]
    A --> REC["Recommendations pool: 8 slots"]
    A --> INV["Inventory pool: 10 slots"]
    A --> G["Global admission limit"]
    REC -.-> S["Slow: capped at 8 slots"]
    CORE -.-> P["Catalog retains resources"]
~~~

### 15.1. Isolation Levels

- Separate thread/executor pools.
- Separate connection pools and max in-flight caps.
- Semaphores at the dependency client.
- Bounded queues per capability/tenant.
- Process/container resource isolation when warranted.
- Additional global limits protecting the whole cluster.

### 15.2. Bounded Queues and Deadlines

Capping in-flight at 8 with an unbounded queue still explodes memory and tail latency. Enforce **max queued, max wait, cancellation, and total deadlines**. For optional features, reject the secondary branch early rather than delaying core requests.

### 15.3. Differences Between Bulkheads, Breakers, and Timeouts

- **Timeout:** limits wait time.
- **Bulkhead:** limits resources in use.
- **Circuit breaker:** stops flooding a troubled dependency.
- **Retry/backoff:** retries transient issues, though can amplify load.

No single mechanism replaces the others.

### 15.4. Fallbacks Also Have Dependencies and Capacity

If Recommendations fails and falls back to querying an already-overloaded shared database pool, the fallback slows Catalog down further. **Map the fallback's dependency graph too**, set limits, consider independent failure domains, and plan for "fallback also fails."

## 16. Load Shedding and Admission Control Under System-Wide Overload

When CPU, DB pools, queues, or networks near saturation, the API must decide **whether to accept new requests**, rather than admitting everything only to time out.

### 16.1. Prioritize Core Operations

An illustrative priority order:

1. Authentication, authorization, and core data reads.
2. Completing already-committed/accepted business operations.
3. Interactive requests matching fairness and SLO rules.
4. Optional recommendations/analytics.
5. Deferrable background batch exports.

True priority depends on domain rules and audit/payment obligations; never deprioritize a critical workflow merely because it is invisible on the UI.

### 16.2. Shed Optional Work First

~~~text
if globalLoadHigh:
    skip recommendations
    mark recommendations = UNAVAILABLE
else:
    attempt recommendations within optional timeout budget
~~~

This makes sense even before the Recommendation provider fails: **shedding optional resource usage preserves the core**. Use metrics and hysteresis to prevent rapid toggling.

### 16.3. Fairness Across Tenants

One tenant firing heavy exports can monopolize slots from other tenants. Combine per-tenant caps, global caps, weighted fairness, and API rate limits. Never rely solely on IP addresses, as NATs and proxies group many legitimate callers together.

### 16.4. Queues Are Not Infinite

When creating jobs and returning 202, the server must durably persist intents and keep queues within defined capacity. Once queues fill or commitments cannot be upheld, return 429/503 per policy rather than endlessly reporting "accepted."

## 17. Critical Capabilities: Fail Closed When Permissions or Correctness Are Missing

### 17.1. Authorization Must Never Fall Back to Allow-All

A dangerous anti-pattern:

~~~text
try:
    permissions = authorizationService.check(user, resource)
catch timeout:
    permissions = ALLOW_ALL
~~~

This is **fail-open authorization**, risking data leaks. Verified, scoped, unexpired cached entitlements may be an explicit option only if threat models and policies allow; otherwise serve only classified public data or reject.

### 17.2. Inventory, Pricing, and Payment Must Be Verified at Commit Time

- Product pages may display **availability=UNKNOWN**.
- Checkout requires real inventory reservation if the contract promises held stock.
- Final payable price must be confirmed per quote/version/currency/tax rules.
- Payment timeout never proves the transaction failed.

Without proof of critical invariants, the API must never return terminal **CONFIRMED/PAID** states. **PENDING** may be used if the workflow supports and clearly documents it.

### 17.3. Auditing Can Also Be Critical

For auditable transactions, missing an audit record may forbid committing the operation. A **transactional outbox** can durably persist audit intent alongside the mutation if compliance permits deferred publishing. Never drop mandatory audits just to return success.

### 17.4. Fail Closed Does Not Always Mean Returning 500

Return `403` when unauthorized, `503` when dependencies cannot be verified, or `202` when a valid pending operation is durably accepted. The goal is **never authorizing or committing wrongly** while keeping a consistent error contract.

## 18. Unknown Outcome on Writes: The Biggest Risk of Bad Fallbacks

Suppose Orders API calls a Payment provider:

~~~mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant O as Orders API
    participant P as Payment Provider
    C->>O: POST /payments, Idempotency-Key K1
    O->>P: Authorize payment, reference K1
    P->>P: May have recorded payment
    P--xO: Response lost or timed out
    Note over O: Outcome undetermined
    O-->>C: PENDING/unknown outcome per contract
    O->>P: Reconcile via provider reference
    P-->>O: Authoritative status
~~~

**Timeout means the result did not arrive on time, not proof the provider did not commit.**

### 18.1. Never Spawn a Second Payment

Retrying with a **new** provider reference/idempotency key can create a duplicate transaction. You need a durable business operation ID, stable provider reference mapping, and a status lookup API.

### 18.2. Domain States

~~~text
RECEIVED
  -> PENDING_PROVIDER
  -> SUCCEEDED
  -> FAILED_CONFIRMED
  -> REQUIRES_RECONCILIATION
~~~

Workflows transition from REQUIRES_RECONCILIATION to SUCCEEDED or FAILED_CONFIRMED after webhooks/reconciliation. **Never mark FAILED solely from a timeout.**

### 18.3. Idempotency-Key and Resource Version Do Two Different Jobs

Idempotency deduplicates **attempts of the same intent**; version/If-Match protects resources against **competing intents**. Both may be necessary, especially when workers process payment webhooks concurrently with API requests.

### 18.4. Duplicate Webhooks

Webhooks may arrive multiple times or out of order. Consumers must verify origin/signatures, tenant/permissions, deduplicate by event ID, and update states via state machines/transactions. Never regress SUCCEEDED -> FAILED simply because an old event arrived late.

### 18.5. HTTP Choices on Provider Timeouts

If unable to durably accept the operation and core is unavailable, `503` fits. If persisted for ongoing reconciliation, `202` fits. **Never return 200 with a final succeeded outcome when the request was merely sent to the provider.**

## 19. 202 Accepted and Operation Resources for Deferred Processing

An API authenticates the caller, checks permissions, and durably records the intent:

~~~http
POST /v1/orders/ord_42:confirm HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Idempotency-Key: confirm-ord42-20261127
Content-Type: application/json

{"requestedBy":"user_42"}
~~~

Response:

~~~http
HTTP/1.1 202 Accepted
Location: /v1/operations/op_42
Content-Type: application/json
Retry-After: 5

{
  "operationId": "op_42",
  "state": "PENDING",
  "statusUrl": "/v1/operations/op_42",
  "acceptedAt": "2026-11-27T09:00:00Z"
}
~~~

### 19.1. 202 Means Accepted Only, Not SUCCEEDED

The client tracks progress:

~~~http
GET /v1/operations/op_42 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
~~~

While waiting:

~~~json
{
  "operationId": "op_42",
  "state": "PENDING",
  "result": null
}
~~~

Upon completion:

~~~json
{
  "operationId": "op_42",
  "state": "SUCCEEDED",
  "result": {
    "orderId": "ord_42",
    "status": "CONFIRMED"
  }
}
~~~

Upon confirmed failure:

~~~json
{
  "operationId": "op_42",
  "state": "FAILED",
  "error": {
    "code": "INVENTORY_NOT_AVAILABLE",
    "retryable": false
  }
}
~~~

**HTTP 200 on GET operation** means reading status succeeded; the **business operation** may still be PENDING or FAILED.

In the `202` example, **Retry-After: 5** only guides when the client should poll next per API contract; **it does not guarantee completion in 5 seconds**. Clients still need deadlines, backoff, and polling caps.

### 19.2. Workers Must Not Reuse Expired User Access Tokens

Store actor, tenant, intent, and policy version securely in the operation record; workers execute using service identities and verify entitlements as needed. When callers fetch results, **re-authenticate and re-authorize against the current request**.

### 19.3. Queues Must Have Capacity, TTL, and Reconciliation

During prolonged outages, backlogs grow. Enforce max pending counts, max age, tenant quotas, cancellation, DLQ/reconciliation, and rejection when durable acceptance can no longer be guaranteed.

### 19.4. Idempotent Job Creation

If a client resends the same Idempotency-Key + payload, link it to the **same operation** per contract rather than creating three jobs and reporting accepted three times. Reject same-key/different-payload requests with a clear conflict code.

## 20. Outbox, Inbox, and Message Delivery When Integration Links Break

An order saved in the database needs to emit an **OrderCreated** event to Shipping. If the broker is down at commit time, an unprotected "INSERT order then publish event" leaves **the order created yet never dispatched**.

### 20.1. Transactional Outbox

~~~text
BEGIN TRANSACTION
    INSERT orders (...)
    INSERT outbox(event_id, aggregate_id, event_type, payload)
COMMIT

Outbox publisher:
    read unpublished events
    publish with bounded retry/backoff
    mark published after acknowledgement
~~~

Condition: **order mutation and outbox insert share the same authoritative transaction**. If inserting the event intent fails, do not half-commit when policy requires atomicity.

### 20.2. Outbox Does Not Automatically Guarantee End-to-End Exactly-Once

The publisher may publish successfully then crash before marking sent. Brokers or consumers may deliver events multiple times. Therefore you still need **stable eventIds**, inbox/deduplication or idempotent handlers, state machines, and provider idempotency for external side effects.

**An outbox keeps event intents durable; it does not mean all downstreams finished when upstream returned 201.**

### 20.3. Event Lag Is a Degraded State

If the API returns 201 once the order and outbox commit while Shipping has not yet received the event, the contract must state **201 means the order was created**, not necessarily "accepted by carrier." Use domain states like **PENDING_DISPATCH**, **DISPATCHED**, or **FAILED_DELIVERY**.

### 20.4. Backlog Schema Compatibility

After a long broker outage, events written under an older schema version may be delivered after consumers deploy a newer version. Maintain event schema versioning, backward compatibility, event expirations, and handling for unknown/poison messages.

## 21. Healthy, Degraded, Unavailable, and Recovering States

A service is not simply **UP/DOWN**.

~~~mermaid
stateDiagram-v2
    [*] --> Healthy
    Healthy --> Degraded: optional capability fails
    Healthy --> Unavailable: core capability fails
    Degraded --> Unavailable: core guarantee lost
    Degraded --> Recovering: dependency begins recovering
    Unavailable --> Recovering: probes can run
    Recovering --> Healthy: stable long enough
    Recovering --> Degraded: partial recovery only
    Recovering --> Unavailable: failures recur
~~~

### 21.1. Healthy

Contracted capabilities meet SLOs. That does not mean zero individual request failures.

### 21.2. Degraded

Core API keeps serving under **partial/fallback contract**. For example, Catalog works while Recommendations is disabled; responses remain unambiguous.

### 21.3. Unavailable

A core guarantee can no longer hold: e.g., unable to verify permissions for private data or safely commit/accept checkouts.

### 21.4. Recovering

Some probes pass, yet proof is insufficient that the dependency can handle full traffic. You can:

- Limit half-open probe traffic.
- Gradually ramp concurrency and rate.
- Re-verify schemas/freshness of incoming responses.
- Drain queues within true capacity rather than flooding immediately.
- Monitor latency/error rates and fallback ratios.

### 21.5. Anti-Flapping Hysteresis

One green probe is not enough to reopen all traffic. Use minimum sample counts, hold-down windows, progressive ramp-up, and stable transition thresholds.

### 21.6. Health Must Be Per-Operation

**GET /products** can be Healthy while **POST /orders** is Unavailable. Health dashboards and runbooks should reflect capability/operation granularity instead of a misleading single service-wide flag.

## 22. Liveness, Readiness, and Dependency Health

### 22.1. Liveness

Answers: is the process alive or deadlocked and needing restart? If Recommendations fails while Product API still serves core traffic, liveness must not fail and trigger pointless restart loops.

### 22.2. Readiness

Answers: can this instance handle traffic the router plans to send it? Losing a critical DB pool should fail readiness; an optional dependency outage can keep `readiness=true` if endpoints degrade safely.

### 22.3. Capability Health

An internal status:

~~~json
{
  "service": "product-api",
  "state": "DEGRADED",
  "capabilities": {
    "catalog": "AVAILABLE",
    "pricing": "AVAILABLE",
    "recommendations": "UNAVAILABLE",
    "inventoryDisplay": "STALE_FALLBACK"
  }
}
~~~

This is an illustrative schema. Public health endpoints must not expose internal hostnames, DB IPs, tenants, secrets, or sensitive deployment IDs.

### 22.4. Health Checks Must Not Generate Heavy Load

If every probe hits every downstream too often, probes themselves amplify incidents. Use passive signals, cached health state, bounded active probes, and separate local liveness from downstream health.

### 22.5. Readiness Can Differ by Request Type

An instance might remain capable of serving degraded GETs yet lack capacity for checkout. Route by operation/capability where supported, or keep shared readiness and return appropriate errors on unavailable endpoints.

## 23. Observability: Measuring Degraded 200s Too

If the API returns **200** while Recommendations is down for hours, dashboards watching only HTTP 5xx stay green even as user experience degrades.

### 23.1. Metrics by Capability and Impact

| Group | Metrics |
|---|---|
| Core availability | Requests satisfying core guarantee |
| Full-feature availability | Requests receiving all requested capabilities |
| Degradation ratio | Responses marked PARTIAL |
| Fallback | Last-known-good/static/omitted counts |
| Freshness | Age p50/p95/p99; fallbacks exceeding max stale |
| Dependency | Timeouts, invalid schemas, 429/5xx, latency |
| Circuit breaker | Open duration, trip counts, probe outcomes |
| Bulkhead | In-flight, queue depth, rejections, wait time |
| Retry | Attempts per request, retry amplification |
| Async | Pending age, completion rate, DLQ/reconciliation backlog |
| Correctness | Duplicate charge prevention, unknown outcomes |
| Recovery | Time degraded, queue drain, re-failure frequency |
| Client UX | Checkout conversion, feature errors |

### 23.2. Logging Fallback Decisions

~~~json
{
  "event": "degradation_decision",
  "route": "GET /v1/products/{id}",
  "requestId": "req_prod_42",
  "capability": "recommendations",
  "decision": "STALE_FALLBACK",
  "reasonCategory": "DEPENDENCY_TIMEOUT",
  "fallbackAgeSeconds": 300,
  "policyId": "recommendations-display-v1",
  "responseStatus": 200
}
~~~

Never log raw Authorization headers, payment data, PII, or full request bodies. Metric labels should use route templates, reason categories, and operation classes, avoiding per-value userId/orderId/token cardinality spikes.

### 23.3. Distributed Tracing

A trace can show Catalog finishing in 50 ms, Recommendations timing out at 150 ms, fallback cache hitting in 2 ms, and Product API returning 200 PARTIAL in 220 ms. Never put secrets, PII, raw tokens, or internal stacks into broadly shared spans.

### 23.4. SLOs Must Distinguish Core from Full-Feature

~~~text
coreAvailability =
    requests meeting core guarantee / eligible requests

fullFeatureAvailability =
    requests with all requested capabilities / eligible requests

degradedResponseRatio =
    responses with degraded marker / eligible responses

fallbackWithinFreshness =
    fallbacks within allowed age / fallback requests
~~~

This is a **conceptual metrics model**, not mandatory standard names. Define eligible requests (e.g., whether client 400 errors count toward availability SLOs) and look beyond 2xx/5xx because **200 degraded** and **202 pending** exist.

### 23.5. Alert by Impact

Prolonged `200` fallbacks may warrant alerting due to degraded quality; brief upstream `5xx` spikes might not warrant paging if core stays intact. Evaluate **error budget burn, degraded duration, business correctness, backlog age, and user impact**.

## 24. Privacy, Security, and Compliance in Fallbacks

### 24.1. Personalized Caches Can Leak Data Across Users

If user A's recommendations depend on purchase history, a cache keyed only by `productId` can leak private preferences to user B. Key caches by tenant/principal/entitlement/personalization scope and enforce authorization on the current request, never treating a cache hit as proof of access.

### 24.2. Backup Providers Must Stay Within Permitted Trust Boundaries

When provider A fails, never automatically forward PII, addresses, credentials, or raw bearer tokens to an unapproved provider B. Require data-processing contracts, data minimization, and resource-scoped credentials.

### 24.3. Stale Caches and Revoked Permissions

Users can lose access after a snapshot was cached. Never use stale data to bypass current entitlement checks; absent a policy-approved safe mechanism, fail closed or serve only public data isolated from sensitive resources.

### 24.4. Error Contracts Must Not Leak Internals

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/capability-unavailable",
  "title": "Capability temporarily unavailable",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE",
  "requestId": "req_42"
}
~~~

Never expose DB hostnames/IPs, internal stacks, provider secrets, or other tenants in error bodies. Public responses carry only actionable guidance; root causes stay in access-controlled logs.

### 24.5. Data Residency and Retention

Falling back to another region/provider can violate tenant data residency or retention rules. Never trade away contractual/security boundaries for availability on sensitive data.

## 25. Compatibility When Adding Degraded Mode to Existing APIs

### 25.1. A Field That Was an Array Cannot Suddenly Become Null

Legacy contract:

~~~json
{
  "product": {"id": "prod_42"},
  "recommendations": [{"id": "prod_57"}]
}
~~~

When Recommendations fails, returning **recommendations=null** can crash legacy clients expecting an array. **Graceful degradation can be a breaking change**, even when URI and HTTP status stay unchanged.

### 25.2. Migration Strategies

- Opt-in format via API version or dedicated media type.
- Add **recommendationsStatus** if the existing schema permits extensions without distorting array semantics.
- If partial state cannot be safely expressed in the old contract, fail the whole request instead of faking success.
- Upgrade SDKs, supply full/degraded/error samples, and announce migration windows.
- Distinguish **not requested**, **available empty**, and **unavailable** in the schema.

### 25.3. Never Redefine State Machine Meanings

If **CONFIRMED** previously guaranteed stock was held and payment captured, never loosen it to mean "will confirm later." Use **PENDING** or a separate operation resource and version contracts/events if needed.

### 25.4. Feature Flags Need Ownership

Emergency flags disabling recommendations during outages need owners, change permissions, runbooks, audits, safe defaults if the config service fails, tests for both on/off, degraded metrics, rollbacks, and cleanup plans once obsolete.

### 25.5. Stale Prices Do Not Become Live Prices

Adding an **asOf** timestamp does not make an old price valid for charging. Checkout needs an authoritative quote/price or an error when domain rules are unmet.

## 26. Orchestration Pseudocode with Deadlines and Fallbacks

~~~typescript
type Capability<T> =
  | { state: "AVAILABLE"; value: T }
  | { state: "STALE_FALLBACK"; value: T; asOf: string }
  | { state: "UNAVAILABLE"; value: null };

async function getProductPage(
  productId: string,
  auth: VerifiedAuthContext,
  deadline: Deadline
) {
  const product = await catalog.getVisibleProduct(
    productId,
    auth,
    deadline.child("catalog")
  );

  // Missing core resource or permission: never return 200.
  if (!product) throw new ProductNotFoundOrNotVisible();

  // Optional capability with budget, breaker, bulkhead, and cache policy.
  const recommendations: Capability<ProductSummary[]> =
    await policy.evaluateOptional({
      name: "recommendations",
      deadline: deadline.child("recommendations"),
      live: () => recommender.getRecommendations(productId, auth),
      fallback: () => safeCache.getAuthorizedRecommendations(
        productId, auth
      ),
      maxStaleSeconds: 600
    });

  return {
    product,
    extensions: { recommendations },
    degradation: {
      state: recommendations.state === "AVAILABLE" ? "FULL" : "PARTIAL"
    }
  };
}
~~~

This is **architectural pseudocode**, not production-ready code. You must implement deadlines, breakers, bulkheads, cancellation, auth-aware caching, schema validation, and policy resolution.

### 26.1. Do Not Catch Every Error and Turn It Into UNAVAILABLE

- Timeouts/503 on optional Recommendations can degrade.
- 400/422 from broken mapping code must trigger bug alerts and contract fixes.
- 401/403 must never bypass authorization.
- Schema-invalid responses are not valid data.
- Expired or cross-tenant caches must not be served.
- Exceptions corrupting core state must never be masked with 200.

### 26.2. Parallel Calls Only When Safe

Independent capabilities can execute in parallel to cut latency, yet never forward PII before authentication or create side effects before authorization. Optional branches must cancel/ignore cleanly per end-to-end deadline.

### 26.3. Fallbacks Are Not Authoritative Sources

Cached snapshots used for display must never write back to the live database lacking reconciliation, version checks, and domain-owner policies.

## 27. OpenAPI 3.1 for Full/Degraded/Error Contracts

~~~yaml
openapi: 3.1.0
info:
  title: Product and Order Integration API
  version: 1.0.0
servers:
  - url: https://api.example.test
components:
  securitySchemes:
    bearerAuth:
      type: http
      scheme: bearer
  schemas:
    Product:
      type: object
      required: [id, name]
      properties:
        id:
          type: string
        name:
          type: string
    ProductSummary:
      type: object
      required: [id]
      properties:
        id:
          type: string
    RecommendationsCapability:
      type: object
      required: [state, items]
      properties:
        state:
          type: string
          enum: [AVAILABLE, STALE_FALLBACK, UNAVAILABLE]
        items:
          type: [array, 'null']
          items:
            $ref: '#/components/schemas/ProductSummary'
        asOf:
          type: string
          format: date-time
          description: Present when state is STALE_FALLBACK.
    ProductPage:
      type: object
      required: [product, extensions, degradation]
      properties:
        product:
          $ref: '#/components/schemas/Product'
        extensions:
          type: object
          required: [recommendations]
          properties:
            recommendations:
              $ref: '#/components/schemas/RecommendationsCapability'
        degradation:
          type: object
          required: [state, unavailableCapabilities]
          properties:
            state:
              type: string
              enum: [FULL, PARTIAL]
            unavailableCapabilities:
              type: array
              items:
                type: string
    OperationStatus:
      type: object
      required: [operationId, state]
      properties:
        operationId:
          type: string
        state:
          type: string
          enum: [PENDING, SUCCEEDED, FAILED, REQUIRES_RECONCILIATION]
        result:
          type: [object, 'null']
        error:
          type: object
          properties:
            code:
              type: string
    Problem:
      type: object
      required: [type, title, status, code]
      properties:
        type:
          type: string
          format: uri-reference
        title:
          type: string
        status:
          type: integer
        code:
          type: string
        requestId:
          type: string
        action:
          type: string
paths:
  /v1/products/{productId}:
    get:
      summary: Read product; recommendations may be unavailable.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: productId
          required: true
          schema:
            type: string
      responses:
        '200':
          description: Valid core product, may be PARTIAL.
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/ProductPage'
        '401':
          description: Missing or invalid credentials.
        '403':
          description: Insufficient permissions.
        '404':
          description: No accessible product found.
        '503':
          description: Core capability unavailable.
          headers:
            Retry-After:
              schema:
                type: string
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
  /v1/orders/{orderId}:confirm:
    post:
      summary: Request order confirmation; supports async processing.
      security:
        - bearerAuth: []
      parameters:
        - in: path
          name: orderId
          required: true
          schema:
            type: string
        - in: header
          name: Idempotency-Key
          required: true
          schema:
            type: string
      responses:
        '202':
          description: Durably accepted, not yet completed.
          headers:
            Location:
              schema:
                type: string
          content:
            application/json:
              schema:
                $ref: '#/components/schemas/OperationStatus'
        '409':
          description: Business state conflict.
        '429':
          description: Caller rate limit exceeded.
        '503':
          description: Unable to accept safely.
          content:
            application/problem+json:
              schema:
                $ref: '#/components/schemas/Problem'
~~~

### 27.1. State and Data Must Be Contractually Constrained

- **AVAILABLE**: items is an array, may genuinely be empty.
- **STALE_FALLBACK**: items is an array and `asOf` is mandatory.
- **UNAVAILABLE**: items=`null`, not an empty result.

Merely declaring enums in OpenAPI does not enforce these cross-field rules. When machine-checkable validation is needed, express conditional branches with JSON Schema as supported by OAS 3.1.

### 27.2. OpenAPI Does Not Automatically Execute Resilience

Schemas alone do not enforce tenant/freshness caching, fault isolation via breakers/bulkheads, durable `202` persistence, operation deduplication, or backlog recovery. Implementations, contract tests, load tests, and fault injection are required.

## 28. HTTP Practice with curl: Observing Full, Partial, and Unavailable

URLs at **api.example.test** are illustrative placeholders. When practicing, use authorized staging/lab environments — never induce production overload to "test if fallback works."

### 28.1. Reading Product API

~~~bash
curl -i \
  -H 'Accept: application/json' \
  'https://api.example.test/v1/products/prod_42'
~~~

When all required capabilities are healthy, the response may be:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "product": {
    "id": "prod_42",
    "name": "Insulated Water Bottle"
  },
  "extensions": {
    "recommendations": {
      "state": "AVAILABLE",
      "items": [
        {"id": "prod_57"}
      ]
    }
  },
  "degradation": {
    "state": "FULL",
    "unavailableCapabilities": []
  }
}
~~~

### 28.2. Checking Partial Responses

When Recommendations is unavailable and no valid cache exists:

~~~http
HTTP/1.1 200 OK
Content-Type: application/json

{
  "product": {
    "id": "prod_42",
    "name": "Insulated Water Bottle"
  },
  "extensions": {
    "recommendations": {
      "state": "UNAVAILABLE",
      "items": null
    }
  },
  "degradation": {
    "state": "PARTIAL",
    "unavailableCapabilities": ["recommendations"]
  }
}
~~~

Clients can display the product name and hide the suggestions block. **Never display "no recommended products found" as a verified fact** when state is UNAVAILABLE.

### 28.3. When Core Catalog Is Unavailable

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 5
Content-Type: application/problem+json

{
  "type": "https://api.example.test/problems/capability-unavailable",
  "title": "Unable to provide product information currently",
  "status": 503,
  "code": "CAPABILITY_UNAVAILABLE"
}
~~~

A well-behaved client does not try to parse a 503 error as Product JSON and show a fake product. It honors valid Retry-After headers, enforces retry budgets, or presents an appropriate error UX.

### 28.4. Creating an Async Operation

~~~bash
curl -i -X POST \
  'https://api.example.test/v1/orders/ord_42:confirm' \
  -H 'Content-Type: application/json' \
  -H 'Idempotency-Key: confirm-ord42-20261127' \
  --data '{"requestedBy":"user_42"}'
~~~

On **202**, the client reads **Location/statusUrl** and tracks the operation. If the response is lost, the client uses the same business intent/idempotency key or operation lookup per contract rather than issuing a brand-new confirm command just to "try again."

### 28.5. Curl Exit Codes Differ from HTTP Statuses

Curl can finish a transfer with exit code 0 when receiving HTTP 503 unless fail-on-error flags are passed. Tests must assert **status/headers/Content-Type/body semantics**, not just process exit codes.

Use verbose/trace flags carefully as they can print **Authorization** headers, cookies, query parameters, or internal info. Redact logs before attaching to tickets.

## 29. Runbook for Entering and Exiting Degraded Mode

A runbook for a Recommendations provider outage:

1. **Isolate scope:** provider, region, tenant, operation class, and start time.
2. **Verify core:** are Catalog, Pricing, and Authorization still meeting the contract?
3. **Activate approved policy:** breaker, feature flag, or fallback — never invent ad-hoc response schemas.
4. **Protect capacity:** timeouts, bulkheads, retry budgets, bounded queues.
5. **Verify fallback safety:** freshness, tenant/permission cache scoping, content accuracy.
6. **Monitor user impact:** degraded ratio, core SLO, UI feature unavailability, support tickets.
7. **Check pending workflows:** queue age, unknown payment outcomes, outbox backlog, and DLQs.
8. **Bounded recovery probes:** half-open then concurrency ramp-up.
9. **Reconcile:** side effects, duplicate events, stale data, operation states.
10. **Close out:** exit degraded mode after sustained stability and complete postmortem.

### 29.1. Do Not Open Full Load After One Green Probe

A freshly recovered provider may not survive backlog + live traffic simultaneously. Rate-limit queue draining, prioritize operations needing reconciliation, and watch p99 latency and error rates.

### 29.2. Unknown Outcomes Must Have Owners and SLAs

A payment in **REQUIRES_RECONCILIATION** needs an alert/owner, stable reference, provider lookup procedure, and terminal resolution steps. Never leave it hanging indefinitely or flip it to FAILED on a hunch.

### 29.3. Notify Partners Per Contract

During prolonged outages, status pages/service notices may be required per policy. Communicate affected feature scope, API behavior, and safe client continuation steps; offer ETAs only when grounded in evidence, without leaking sensitive internal topology.

### 29.4. Learn from Incidents

Post-recovery, evaluate:

- Did core truly preserve accurate data?
- Did fallbacks serve cache past TTL or across tenants?
- Did retries/queues amplify failures?
- Were any operations/payments duplicated or lost?
- Did any clients crash on null or unfamiliar enums?
- Did probes/hysteresis curb flapping?
- Should criticality boundaries or monitoring thresholds change?

## 30. 60-Case Graceful Degradation Testing Matrix

| # | Scenario | Expected |
|---|---|---|
| 1 | All dependencies healthy | 200 FULL, all capabilities per contract |
| 2 | Recommendations times out | 200 PARTIAL if optional, core unaffected |
| 3 | Recommendations returns valid empty set | AVAILABLE, items=[], not marked UNAVAILABLE |
| 4 | Recommendations returns 200 with bad JSON | Not treated as valid data; fallback/alert |
| 5 | Recommendations returns unknown enum | Not consumed without validation |
| 6 | Catalog unavailable | Never fabricate product core; return appropriate error |
| 7 | Pricing unavailable when showing estimate | Show only per policy with label/timestamp |
| 8 | Pricing unavailable at checkout | Never charge unconfirmed price |
| 9 | Inventory times out on display | May show UNKNOWN if contract permits |
| 10 | Inventory times out on reserve | Never return fake CONFIRMED order |
| 11 | Payment times out after sending request | Outcome UNKNOWN/PENDING, never auto-FAILED |
| 12 | Payment succeeds yet response lost | Reconcile via provider reference |
| 13 | Retry payment with same idempotency key | No duplicate charge |
| 14 | Retry payment with different key for same intent | Policy blocks or catches duplicate |
| 15 | Payment webhook delivered twice | Dedup/idempotent state transition |
| 16 | Old event arrives after newer event | Never regress state wrongly |
| 17 | Authorization service times out | Never fail-open to disclose private data |
| 18 | User loses permission while cache holds entry | Never serve stale entitlement violating policy |
| 19 | Personalized fallback cache belongs to another user | No cross-user data leak |
| 20 | Fallback cache belongs to another tenant | No cross-tenant data leak |
| 21 | Fallback just under max stale | STALE_FALLBACK with accurate asOf within age limit |
| 22 | Fallback past max stale | UNAVAILABLE/503 per criticality |
| 23 | Refresh only cache access time, not sourceAsOf | Never falsely rejuvenate data age |
| 24 | Static fallback contains restricted product | Filtered per policy or unused |
| 25 | Unapproved alternate provider | Never forward PII/tokens to that provider |
| 26 | Alternate provider returns different schema | Map/validate, never treat as automatic success |
| 27 | Dependency returns HTTP 429 | Retry/backoff per quota and budget, no flooding |
| 28 | Dependency returns HTTP 503 | Backoff/Retry-After when operation is safe |
| 29 | Dependency returns 401/403 | Never bypass auth, never retry endlessly |
| 30 | Optional call exceeds deadline | Stop waiting, core response stays accurate |
| 31 | Whole request exceeds deadline | Stop waiting on optional and skip late side effects violating policy |
| 32 | Three layers all retry | Test catches retry amplification |
| 33 | Retries with jitter during mass outage | No out-of-policy synchronized storm |
| 34 | Breaker closed on healthy dependency | Calls pass through, metrics accurate |
| 35 | Breaker open when errors pass threshold | Blocks fast, fallback per criticality |
| 36 | Breaker half-open | Bounded probes, does not reopen full traffic immediately |
| 37 | Errors in tenant A | Does not trip unrelated tenant B's breaker if isolated by policy |
| 38 | Slow Recommendations holds many slots | Bulkhead protects Catalog capacity |
| 39 | Bounded queue full | Controlled rejection, no memory blowup |
| 40 | Optional request cancelled | Slots/cancellation state cleaned up properly |
| 41 | Cluster-wide core overload | Proper load shedding/503; never fake 200 |
| 42 | Async 202 when job record committed | Durable operation ID, status endpoint |
| 43 | Async queue cannot persist durably | Never return fake 202 |
| 44 | Client retries 202 POST with same key | No duplicate operation created |
| 45 | Worker crashes after accept | Job recovers/reconciles |
| 46 | Job runs after user access token expires | Does not reuse stale user token, GET reauthorizes |
| 47 | Outbox insert fails inside business transaction | Never commit mutation while losing event intent |
| 48 | Worker crashes after outbox publish | Event may repeat, consumer deduplicates |
| 49 | Broker down, event backlog grows | Queue age, capacity, DLQ monitored |
| 50 | Old backlog carries older event schema version | Consumer backward compatibility works |
| 51 | Dependency recovers with huge backlog | Bounded ramp-up/drain, avoids re-collapse |
| 52 | Healthy/Degraded flapping | Hysteresis and probe policies hold steady |
| 53 | Only optional capability down | Liveness/readiness per contract avoid pointless restarts |
| 54 | Core dependency down | Readiness/operation availability accurate |
| 55 | 200 PARTIAL response | Degraded ratio metric climbs even if HTTP 5xx is flat |
| 56 | Public 503 error body | No stack trace, internal host, secret, or tenant leaked |
| 57 | Gateway 502/504 returns HTML | Client falls back using status/Content-Type |
| 58 | Legacy client receives recommendations=null | Compatibility test/migration prevents crashes |
| 59 | Degraded feature flag toggled | Audit, observability, and rollback work |
| 60 | Cross-region fallback violates data residency | Forbidden even if it boosts availability |

**Note:** Specific enum names, statuses, and age limits in this matrix must be agreed upon in the concrete contract; tests must adhere to the schema rather than inventing new state names.

### 30.1. Contract Tests vs. Resilience Tests

**Contract tests** verify statuses, schemas, required/optional fields, state enums, timestamps, error codes, and client actions.

**Integration tests** use dependency stubs or test providers to simulate timeouts, 429, 503, malformed JSON, stale caches, failovers, and authorization.

**Load tests** measure high concurrency, memory, bounded queues, breakers, retry budgets, p95/p99, and tenant fairness.

**Chaos tests** simulate network partitions, dependency restarts, slow responses, broker outages, cache evictions, clock skew, and rollouts while degraded.

### 30.2. Domain Properties to Assert

~~~text
if coreCapabilityUnavailable and no durable async workflow:
    do not report core business SUCCEEDED

if recommendationsState == UNAVAILABLE:
    recommendationsItems must not be interpreted as empty result

if staleFallbackUsed:
    sourceAsOf must be present
    age(sourceAsOf) <= maxStalePolicy

if authorizationNotVerified:
    do not disclose protected data

if paymentOutcomeUnknown:
    do not create a new payment intent while reconciling old one

if operationState == SUCCEEDED:
    critical domain invariants must hold
~~~

This is **invariant pseudocode**, not a one-size-fits-all formula across APIs. Translate into concrete assertions over **storage, side effects, responses, and logs**, not just HTTP status.

### 30.3. Fault-Injection Stop Conditions

Never inject faults into production arbitrarily. In authorized staging environments, define duration, max load, network boundaries, test tenants, synthetic data, rollback triggers, and stop conditions if shared downstreams/DBs suffer impact.

## 31. Scenario Exercise: Recommendations Out, Inventory Slow, Payment Timed Out

**Context:** A client wants to display a product and then confirm an order. During the same incident:

1. Catalog is healthy, returning product info.
2. Recommendations provider is down.
3. Inventory takes 2 seconds per request, exceeding the display branch's 500 ms deadline.
4. Pricing still holds authoritative prices.
5. When the customer places the order, Inventory reserve responds late.
6. Payment provider times out after receiving the authorization command.
7. Broker dispatches shipping events 15 minutes late.

### 31.1. What Can the Product Page Do?

- Return **200** with valid product core.
- Return Recommendations as **UNAVAILABLE** or bounded stale cache, never equating with real `[]`.
- Display availability as **UNKNOWN**, never claiming `IN_STOCK`.
- Bound Inventory display call timing and avoid delaying core 2 seconds when its budget is 500 ms.

### 31.2. How Must Order Confirmation Differ?

- Never treat `availability=UNKNOWN` from Product GET as proof of reservation.
- Use a **PENDING_INVENTORY** operation state if workflow permits, or reject with 503 when unable to proceed.
- If Inventory reserve committed yet response was lost, look up reservation by business reference and idempotency key.
- Never send a fresh Payment charge with a new key while the first outcome is undetermined.
- Return **CONFIRMED/PAID** only after verifying domain conditions hold.

### 31.3. Does Slow Shipping Broker Lose the Order?

If the order committed alongside an outbox intent, the event can publish later via retries; the API can return the committed order state while **never claiming shipping accepted it**. Surface **shippingStatus=PENDING_DISPATCH** per contract and monitor backlog.

### 31.4. What Must Recovery Do?

- Half-open Recommendations, ramp traffic gradually.
- Drain Inventory/Shipping queues within capacity.
- Reconcile Payment by provider reference before creating new intents.
- Verify no duplicate charges, duplicate reservations, or lost events occurred.
- Confirm fallback caches returned to fresh data, degraded ratio dropped, and core SLOs hold.

### 31.5. Self-Check Questions

1. Why is Recommendations optional on GET Product while Inventory is critical on reserve?
2. Why does returning an empty array when Recommendations times out distort data meaning?
3. Is 206 Partial Content the right status for partial business responses?
4. When is 200 PARTIAL appropriate vs. when must 503 be returned?
5. What does 202 Accepted commit to, and what does it not commit to?
6. Why does payment timeout not mean payment failed?
7. What does `Idempotency-Key` help with when a response is lost?
8. Why do fallback caches need `sourceAsOf` and dedicated TTLs?
9. How does a circuit breaker differ from a bulkhead?
10. Why is one green probe not enough to reopen full load?
11. What does an outbox solve and why is consumer deduplication still needed?
12. How can a degraded 200 distort availability metrics if only HTTP 5xx are measured?
13. Why should liveness health not fail when an optional provider is down?
14. If a user loses permissions, can stale cache still be served?
15. When can changing a nullable field break backward compatibility?

**Hints:** (1) Depends on operation commitments. (2) Empty differs from unavailable. (3) No, 206 is for HTTP range semantics. (4) When core remains valid vs. core cannot execute. (5) Accepted for processing, not terminal completion. (6) Outcome is undetermined. (7) Links attempts of the same intent. (8) Bounds use of stale data. (9) Stops sending calls vs. isolates resources. (10) Must prove stability. (11) Persists intent durably; at-least-once still duplicates. (12) 200 alone misses answer quality. (13) Core keeps running. (14) Only if current entitlement policy allows. (15) Legacy clients may crash or misinterpret.

## 32. Graceful Degradation Design Checklist

1. **Core guarantee:** What does each operation guarantee on 2xx?
2. **Criticality:** Which capabilities are mandatory/optional/conditional?
3. **Dependency map:** Where do both live and fallback paths point?
4. **Failure classes:** Are timeouts, 429, 5xx, malformed data, stale, and unauthorized distinguished?
5. **Data semantics:** Are empty, null, unknown, unavailable, stale, and not-requested explicit?
6. **Fallback sources:** Are cache/static/alternate providers authorized and trustworthy?
7. **Freshness:** Are sourceAsOf, max stale, TTL, and clock skew accurate?
8. **Authorization:** Do fallbacks re-check tenant/user/field permissions?
9. **Security:** No PII/tokens crossing trust boundaries or data residency?
10. **Budgets:** End-to-end deadlines, per-branch timeouts, and response margins?
11. **Retries:** Ownership, attempt caps, backoff/jitter, Retry-After, and retry budgets?
12. **Circuit breakers:** Failure thresholds, half-open, probes, and scope?
13. **Bulkheads:** Thread/connection/queue isolation, bounded waits, and cancellation?
14. **Admission:** Load shedding protecting core and tenant fairness?
15. **HTTP:** Proper semantics for 200 PARTIAL, 202 PENDING, 503/502/504, 429/401/403?
16. **Schema:** State enums/nullability/versioning and fallback handling documented?
17. **Idempotency:** Write retries cannot duplicate, stable business references?
18. **Unknown outcome:** Pending/reconciliation states and provider lookup paths?
19. **Async:** 202 backed by durable acceptance, operation status, expiry, and auth?
20. **Outbox:** Atomic mutation/event intent where needed, consumer deduplication?
21. **Recovery:** Half-open, ramp-up, backlog draining, and anti-flapping?
22. **Observability:** Metrics for degraded 200s, fallback age, breakers, queues, retry amplification?
23. **SLOs:** Core availability separated from full-feature availability?
24. **Health:** Proper policies for liveness, readiness, and capability health?
25. **Compatibility:** Older clients handle null/new enums/partial responses safely?
26. **Feature flags:** Owners, audits, safe defaults, and rollbacks?
27. **Testing:** Contract, integration, load, chaos, security, and fault injection?
28. **Runbooks:** Owners, toggle conditions, reconciliation, and postmortems?
29. **Compliance:** Audits, personal data, and financial obligations preserved?
30. **Client UX:** Experience communicates unknown/pending states honestly?

## 33. Key Takeaways

- **Graceful degradation** preserves capabilities that stay **accurate and safe** when another capability fails; it is never "catch exception and return 200."
- **Criticality depends on the operation.** Recommendations may be optional on GET Product, yet Inventory/Payment are usually critical for checkout commitments.
- **Empty differs from unavailable, unknown differs from false, stale differs from fresh.** Contracts must express these clearly so clients do not misdecide.
- **200** can fit partial responses when core stays valid; **202** fits durably accepted operations; **503** fits when core cannot execute. **206** is not a generic code for business partial results.
- **Fallbacks must be bounded** by data age, provenance, tenant scope, authorization, schema, and business precision.
- **Timeout budgets, retry budgets, circuit breakers, bulkheads, and load shedding** protect the system together; no single tool replaces the others.
- **Timeouts on write operations can yield unknown outcomes.** Idempotency, operation tracking, reconciliation, and state machines are needed — never duplicate side effects.
- **Transactional outboxes** keep event intents durable, yet delivery can repeat; consumers still need deduplication.
- **Recovery requires a plan too:** probes, hysteresis, ramp-up, backlog draining, stale-data checks, and operation reconciliation.
- **Observability must measure degraded 200s**, not just 5xx errors, separating core SLOs from full-feature SLOs.
- **Schema changes for degraded mode can break compatibility**; publish and test against legacy clients.
- Security, authorization, and auditing must never be bypassed in the name of availability.

**References:** [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) (200, 202, 206, 502, 503, 504, Retry-After), [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585) (429), [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457), [OpenAPI Specification 3.1](https://spec.openapis.org/oas/v3.1.0), and distributed-system resilience patterns such as retry budgets, circuit breakers, bulkheads, idempotency, and transactional outboxes. No single HTTP standard mandates one JSON schema for degraded state across all APIs; **business meaning and recovery actions must be defined in the API contract**.

A resilient integrated API does not merely try to "always reply"; it knows **when to return a narrower yet truthful result**, **when to return a transparent error**, and **when to hold an operation in pending state to protect correctness**. That design stops a single dependency fault from cascading into lost data, duplicate charges, or unauthorized access.
