# Avoiding Traffic Amplification from Multi-Layer Retries

In integrated systems, retries help recover from certain transient errors: flaky connections, a recently restarted instance, or a momentarily unavailable dependency. However, retries can also turn a minor glitch into a major outage. A single user request may pass through an app, SDK, API gateway, service, internal HTTP client, message broker, and database. **If every layer retries independently without knowing what other layers are doing, call volume to a failing component can grow exponentially.**

Consider an app calling an order API. The mobile app retries up to three times, the gateway also retries three times, order service calls inventory service three times, and inventory service retries the database three times. In the worst case, **one user request can trigger up to 81 attempts reaching the database** if every loop runs all the way to the deepest layer. When a database is slow due to overload, 81 attempts will not help it recover; they make queues and wait times grow much faster.

This lesson belongs to the **Reliability and Failure Handling** chapter of the `INTEGRATION_API_FUNDAMENTALS` module. The module builds foundations for designing APIs as communication contracts between systems — from HTTP request-response, errors, and data exchange to security, reliability, performance, and compatibility. We will design **retries as a budgeted policy with clear ownership**, rather than ad-hoc loops, to improve resilience without amplifying incidents.

**All retry thresholds, timeouts, budget points, and code in this lesson are illustrative examples.** No single fixed configuration fits every API: tune based on SLOs, real traffic, latency, operation traits, infrastructure capacity, and partner contracts.

After this lesson, you will be able to:

- Calculate and explain **retry amplification** when multiple layers repeat requests.
- Distinguish retryable errors from errors requiring request fixes, and understand why **timeout does not prove an operation did not execute**.
- Choose the **retry-owning layer**, bound attempts with budgets and deadlines propagated across the call chain.
- Apply **exponential backoff with jitter**, `Retry-After`, and proper idempotency conditions.
- Combine retries with **load shedding, circuit breakers, bulkheads, admission control**, and concurrency limits.
- Test, observe, and handle incidents without overloading a degrading system.

## 1. A Familiar Scenario: Service Slows Down, Every Layer Is "Helpful"

Suppose a system has the flow:

```mermaid
flowchart LR
    U["User"] --> C["Mobile/Web client"]
    C --> G["API gateway"]
    G --> O["Order service"]
    O --> I["Inventory service"]
    I --> D[("Database")]
```

Each layer is deployed separately with a retry policy that looks reasonable in isolation:

| Layer | Max attempts per call | Configuration rationale |
|---|---:|---|
| Client calling gateway | 3 | Survive mobile network glitches |
| Gateway calling order service | 3 | Survive instance restarts |
| Order service calling inventory | 3 | Survive service/connection errors |
| Inventory service calling DB | 3 | Survive transient DB connection errors |

**Attempts = initial send + retries.** If a config says "max 2 retries," total attempts equal 3.

When the DB degrades, every upper-layer attempt can trigger all lower-layer attempts. Thus:

```text
Maximum attempts reaching DB for one user operation
= 3 (client)
  × 3 (gateway)
  × 3 (order service)
  × 3 (inventory service)
= 81
```

This is an **illustrative upper bound** when attempts reach the deepest layer before failing; real systems also involve deadlines, circuit breakers, caches, connection limits, and alternative paths. Yet it highlights the **architectural flaw**: each component thinks "I'm only retrying a little," while the final component absorbs a massive surge of attempts.

### Load Consequence

If 100 user requests arrive initially in a window, the upper bound on DB attempts can reach:

```text
100 × 81 = 8,100 database attempts
```

This does not claim every request executes 81 SQL queries: an attempt may trigger multiple queries or none; multiplication reflects **attempts at the deepest layer** when all layers retry. Crucially, **generated load is no longer linear with user count** as designers assumed.

## 2. What Is Retry Amplification?

**Retry amplification** is the phenomenon where extra attempts from multiple clients or multiple layers inflate the number of operations sent to a dependency, typically becoming severe when that dependency is slow or returning errors.

In a call chain with `k` retrying layers, if each layer allows up to `a_i` attempts per call, the upper bound of attempts reaching the final downstream can be:

\[
A_{\max}=\prod_{i=1}^{k}a_i
\]

If every layer allows the same `a` attempts:

\[
A_{\max}=a^k
\]

Examples:

| Retrying layers | 2 attempts/layer | 3 attempts/layer | 4 attempts/layer |
|---|---:|---:|---:|
| 1 | 2 | 3 | 4 |
| 2 | 4 | 9 | 16 |
| 3 | 8 | 27 | 64 |
| 4 | 16 | 81 | 256 |
| 5 | 32 | 243 | 1,024 |

The table shows **nested-model bounds**, not a forecast for every real request. Yet it clarifies why "adding just one small retry at each layer" produces huge jumps in load.

### Retries Differ from Fan-Out but Can Compound

A service calling **three different downstreams** in parallel is fan-out, not necessarily retry. If each branch also retries, both request counts and pressure on downstreams increase.

```text
1 user operation
  -> 3 downstream calls
  -> 3 attempts per call
  => up to 9 downstream attempts
```

If a downstream has sub-resources or recursive fan-out, total cost grows much larger. Therefore, measure **downstream calls per root request**, not just per-HTTP-client retry counts.

## 3. Why Do Retries Create a Spiral That Worsens Incidents?

Suppose a service normally handles 1,000 requests/s. When a dependency slows down, capacity drops to 400 requests/s. If 800 original requests still arrive every second, the system is already overloaded **even before retries**. Retries increase incoming attempts, causing:

1. Longer queues, higher latency.
2. More requests timing out.
3. Clients treating timeouts as transient errors and retrying.
4. New attempts consuming connections, CPU, memory, and workers.
5. Even longer queues; more timeouts.
6. The system losing capacity to process even salvageable traffic.

```mermaid
flowchart TD
    A["Downstream slow or capacity drops"] --> B["Queues and latency increase"]
    B --> C["Timeouts / transient errors rise"]
    C --> D["Multiple layers retry more requests"]
    D --> E["Load on downstream increases"]
    E --> B
    E --> F["Connection pools/CPU exhausted"]
    F --> B
```

This is a dangerous **positive feedback loop**. Retries help when failures are statistically independent, cheap to retry, and the service retains headroom to recover; retries hurt when failures stem from **saturation**, capacity shortages, or prolonged dependency outages.

### "Transient" Errors Should Not Always Be Retried

A `503` might come from a newly booting instance that recovers quickly, or from an entire cluster running out of DB connections. A timeout might be a dropped packet, or a service genuinely taking longer than usual. Evaluate **cause, load state, operation type, and remaining time** before deciding.

## 4. Distinguishing Attempt, Retry, Operation, and Root Request

A system should use consistent terminology:

| Term | Meaning | Example |
|---|---|---|
| **Logical operation** | One user/business intent | Create order from `cart_71` |
| **Root request** | First request representing the operation at the system boundary | `POST /orders` from app |
| **Attempt** | A single try at sending a call | Gateway sends one HTTP request to order service |
| **Retry** | An attempt after the first for the same logical call | Resend after timeout |
| **Hedge** | Sending a backup attempt while the first attempt is still running | Send second request to cut tail latency |
| **Redelivery** | Same message/event delivered again by a broker | Worker receives `evt_771` a second time |
| **Business effect** | Final committed business outcome | One order created, one charge recorded |

Do not conflate these terms. **Five HTTP attempts can still create only one order** if idempotency works. Conversely, **one HTTP attempt** can dispatch multiple downstream commands or emit multiple events if the handler is poorly designed.

### Why Separate Them?

If dashboards only measure total HTTP requests, a spike in retry attempts can be mistaken for user traffic growth. If they only measure business effects, you miss that every effect now costs 20x the resources. Track **root traffic, attempts, and effects** together.

## 5. Rule Number One: One Clear Retry Owner

An effective way to curb multiplication is **assigning which layer owns retries** for each call type. You need not ban retries at every other layer in every scenario, but **never allow independent nested retry loops**.

Example policy:

| Call hop | Chosen retry owner | Other layers |
|---|---|---|
| App → public Order API | App performs bounded network retries with idempotency | Gateway does not auto-retry side-effecting POSTs |
| Gateway → Order service | Gateway may retry **untransmitted connection errors** or safe GETs within budget | Order service has no uncontrolled nested retry loop |
| Order → Inventory | Order service owns retries for idempotent reads, capped attempts | Underlying HTTP SDK does not retry independently |
| Inventory → DB | DB client retries only specific deterministic transaction errors per strategy | Upper layer knows deadline and errors already retried |
| Broker → worker | Broker/consumer coordinates redelivery with idempotent inbox | Handler does not re-enqueue endlessly |

A practical choice is **retrying at the layer with enough context to judge safety**, since that layer understands method, state, idempotency keys, business deadlines, and reconciliation paths.

### Assign Retry Ownership by Operation Type, Not Team Name

- **Read-only GETs** and queries may be retried boundedly at the gateway or client, provided they do not overload downstream.
- **Payment POSTs** retry only with idempotency/business identity and matching provider contracts.
- **Webhooks** are normally retried by the provider/broker; consumers must handle redelivery safely.
- **Database transactions** may require retrying the whole transaction on certain serialization failures, not random individual statements.

**If retrying at two layers**, enforce a **shared budget or explicit boundary** so they cannot multiply unintentionally. "Three times per layer" is not an end-to-end contract.

## 6. Retry Budget: Bounding Total Effort

A **retry budget** constrains how many attempts or retry cost a logical operation may spend. It has two dimensions:

1. **Per-operation budget:** how many attempts, wait time, and total deadline one root request gets.
2. **Fleet/service budget:** how much **extra retry traffic** relative to original traffic the whole system may emit in a window.

Illustrative policy:

```text
Root operation deadline: 2.5 seconds
Total downstream attempts allowed: 3
Total extra retries allowed: 2
Do not retry when < 150 ms remains
Service-wide retry traffic: max 10% of original traffic
```

Every number must be measured and tuned against SLOs. "10%" here merely illustrates **capping the retry ratio**, not a universal constant.

### Budgets Are Not Just Local Process Counters

A request crossing multiple services must not reset its budget back to 3 attempts at each hop. If using **retry budget propagation**, layers must agree on format and trust:

```text
requestId: req_871
deadline: absolute timestamp set by trusted caller/server
remainingRetryBudget: 2
```

This is an **internal model**, not a standard HTTP header. Never trust an external `X-Retry-Budget: 999999` header from the public Internet to inflate retry allowances. The gateway must normalize/cap budgets; internal services trust metadata only from authenticated peers.

### Budget by Attempt Count or by Cost?

A cached GET is far cheaper than a POST calling a PSP or a heavy SQL aggregate. Complex systems may **count cost units** rather than raw attempt counts, though that is an advanced step. Start with a clear attempt ceiling and shared deadline, which already cuts amplification sharply.

## 7. End-to-End Deadlines: Never Restart the Clock at Each Layer

Another mistake is having each service set a 2-second timeout **from when it receives the request**, even if upstream only had 200 ms left before timing out for the user.

Example:

```text
Client deadline: 2 seconds
Gateway own timeout: 2 seconds
Order service own timeout: 2 seconds
Inventory service own timeout: 2 seconds
DB own timeout: 2 seconds
```

If each hop starts a fresh clock without coordination, total time and work far exceed what the client waits for. Long after the client gives up, downstream keeps running, holding resources while new retries pile on top.

### Propagating a Shared Deadline

A better design:

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order service
    participant I as Inventory service
    C->>G: Request with total deadline 2.5s
    G->>O: Pass reduced remaining deadline
    O->>I: Pass reduced remaining deadline
    I->>I: Execute only if enough time remains
    alt Dependency replies in time
      I-->>O: Result
      O-->>G: Result
      G-->>C: Result
    else Deadline expired/cancelled
      I-->>O: Deadline exceeded
      O-->>G: Do not retry endlessly
      G-->>C: Timeout/error per contract
    end
```

A deadline is not a promise that all side effects **automatically roll back** upon expiration. Especially for payments, a request may commit even if the caller times out; idempotency and reconciliation remain mandatory.

### Time Budget Formula

If an operation has `T` milliseconds left and is considering a retry:

\[
T_{\mathrm{remaining}}
\ge T_{\mathrm{backoff}}+
T_{\mathrm{attempt}}+
T_{\mathrm{response\ overhead}}
\]

If the inequality fails, **do not retry merely because configured attempts remain**. In practice, leave margin for gateway, serialization, and network transit.

## 8. Per-Attempt Timeouts and Total Deadlines Are Different Limits

- **Per-attempt timeout:** prevents a single call from hanging forever.
- **Total operation deadline:** prevents the whole retry chain from exceeding UX/SLO goals.
- **Queue wait timeout:** prevents requests from sitting in queues until they are pointless.
- **Connection timeout:** protects connection setup, distinct from response timeout.

Example GET request with a 1.5-second total deadline:

```text
Attempt 1: 500 ms timeout
Backoff:   120 ms
Attempt 2: 500 ms timeout
Backoff:   200 ms
Attempt 3: at most 180 ms left, usually skip due to insufficient budget
```

This arithmetic shows **configured max attempts** need not all be used. If earlier attempts took longer or jitter was high, later attempts get skipped.

### Cancellation Must Accompany Deadlines

When the caller cancels a request, propagate the signal down to HTTP clients, RPCs, and DB queries within library capabilities. If downstream keeps running after the client quits, resource load does not drop.

Note: cancellation is **best effort** and does not reverse committed operations. An API must separate "caller received no response" from "business action never happened."

## 9. Which Errors Should Retry, and Which Should Not?

Never write a mechanical rule like "retry all 5xx, never retry 4xx." Inspect **status, method, error origin, side effects already incurred, and endpoint policy**.

| Situation | Should retry? | Conditions |
|---|---|---|
| `GET` hits transient connection reset | Possible | Within deadline/budget, downstream has capacity |
| `503 Service Unavailable` with `Retry-After` | Possible | Honor directive, backoff, attempt cap |
| `429 Too Many Requests` | Usually **do not retry immediately** | Wait for `Retry-After`/quota reset, avoid amplification |
| `502 Bad Gateway` in some cases | Possible | Truly transient error, safe/idempotent request |
| `504 Gateway Timeout` | Cautious | Upstream may have processed; needs idempotency/reconciliation |
| `408 Request Timeout` | Possible per contract | Request not guaranteed unprocessed; check operation |
| `500 Internal Server Error` | Never unconditionally retry by default | Could be a deterministic bug, unclear side effects |
| `400 Bad Request` | No | Fix syntax/input |
| `401 Unauthorized` | Do not retry identical request | Handle authentication; avoid infinite token-refresh loops |
| `403 Forbidden` | No | Missing permissions; retrying does not grant access |
| `404 Not Found` | Usually no | Except published eventual consistency like polling a new job |
| `409 Conflict` | Depends on error code | State conflict differs from "operation in progress" |
| `412 Precondition Failed` | Do not replay blindly | GET/reconcile then send fresh request if appropriate |
| `422 Unprocessable Content` | No | Fix data or business conditions |
| Bad DNS/TLS/certificate | Usually do not tight-loop retry | Often persistent misconfiguration |
| Connection dropped after sending POST | **Outcome unknown** | Retry only with guaranteed idempotency |

This is a guiding table, **not a mandatory law of status codes**. Many APIs use Problem Details/application error codes to separate transient from business errors. Clients should consult the specific contract rather than parsing localized prose messages.

## 10. Idempotency: Prerequisite for Retrying Side-Effecting Operations

Retrying a read-only GET and retrying a payment POST **are fundamentally different**.

Suppose:

```http
POST /v1/payments HTTP/1.1
Content-Type: application/json
Idempotency-Key: pay-order-2048-attempt-1

{
  "orderId": "ord_2048",
  "amount": 250000,
  "currency": "VND"
}
```

If the server captured funds yet the response was lost, retrying **with a new key** can create a second charge if business rules and provider integration are weak. A solid idempotency contract requires:

- Client **keeps the same `Idempotency-Key`** across retries for the same logical operation.
- Server scopes keys by client/tenant/operation and compares request fingerprints.
- Atomic claim ensures two concurrent requests do not execute twice.
- Business invariants still block duplicates if requests arrive under two distinct keys.
- With external providers, use stable operation IDs, provider idempotency, and reconciliation.
- Never treat timeout as proof of "uncommitted."
- Never replay sensitive responses to a user whose permissions were revoked.

**API-level idempotency does not replace business-level deduplication.** Retry budgets curb load; idempotency/unique constraints curb duplicate effects. The two mitigate different risks.

### Identifying Uncertain Outcomes

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant D as Database
    C->>A: POST payment + key K
    A->>D: Commit payment result
    D-->>A: Success
    A--xC: 201 Created (response lost)
    Note over C: Timeout does not mean payment failed
    C->>A: GET operation status / retry same K
    A-->>C: Existing result returned; no second charge
```

Without operation identification and reconciliation, retrying POSTs turns network glitches into **duplicate transactions**.

## 11. Exponential Backoff: Spacing Out Attempts

Immediate retries pile extra load onto a downstream right when it is struggling. **Exponential backoff** lengthens waits after consecutive failures.

A familiar formula:

\[
d_n=\min(d_{\max},d_{\mathrm{base}}\times 2^{n-1})
\]

Where `n` is the **retry index** (1 for the first retry), `d_base` is base delay, and `d_max` is the cap.

Example with `d_base = 100ms`, `d_max = 1,000ms`:

| Retry # | Backoff without jitter |
|---|---:|
| 1 | 100 ms |
| 2 | 200 ms |
| 3 | 400 ms |
| 4 | 800 ms |
| 5 | 1,000 ms (capped) |
| 6 | 1,000 ms (capped) |

Backoff stops tight retry loops, yet **deterministic fixed backoff can still synchronize many clients**.

## 12. Jitter: Preventing Thousands of Clients from Waking Up Together

Suppose a gateway sees thousands of requests fail simultaneously. If all retry at exactly 100 ms, 200 ms, 400 ms, traffic arrives in synchronized "waves" — commonly called a **thundering herd**.

**Jitter** injects randomness into wait durations. A common approach is **full jitter**:

\[
d_n^{\mathrm{full\ jitter}}
=
\operatorname{Uniform}(0,\min(d_{\max},d_{\mathrm{base}}\times 2^{n-1}))
\]

For example, retry three with temporary cap 400 ms waits **randomly between 0 and 400 ms**, instead of every request waiting exactly 400 ms.

### Options

| Strategy | Waiting behavior | Trade-off |
|---|---|---|
| No backoff | Retry immediately | High risk of retry storm |
| Fixed backoff | Always 200 ms | Simple but easily synchronizes |
| Exponential without jitter | 100, 200, 400, 800 ms | Spaces load yet stays synchronized |
| Full jitter | Random `[0, cap]` | Disperses retry timing; may produce very short waits |
| Equal/decorrelated jitter | Random variants with different spread | Useful per workload; requires measurement |

No single variant is universally optimal. For load errors, **exponential backoff with jitter** is a better starting point than immediate retries.

### Jitter Does Not Replace a Retry Budget

Even if 81 attempts are randomly dispersed, **total attempts can still be 81**. Jitter flattens synchronized spikes, while retry budgets/ownership cut **total extra load**.

## 13. Retry-After: Honoring Server Signals

The server can use `Retry-After` to tell clients how long to wait before retrying in certain responses, commonly `429` and `503`.

Example:

```http
HTTP/1.1 429 Too Many Requests
Content-Type: application/problem+json
Retry-After: 30
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/rate-limited",
  "title": "Too many requests",
  "status": 429,
  "code": "RATE_LIMITED"
}
```

`Retry-After: 30` means **wait roughly 30 seconds** per HTTP. The header may also carry an **HTTP-date**, not just seconds.

### Client Policy

1. Read `Retry-After` and parse both valid formats (delta-seconds or HTTP-date).
2. Bound wait time by the **logical operation's deadline** and app policy.
3. If server wait exceeds the deadline, **stop or schedule work for later**, never retry early to "beat the clock."
4. Apply jitter **without violating the server's minimum wait**.
5. If missing or malformed, fall back to documented default backoff rather than hot-retrying.
6. Respect per-tenant/client quotas and limit concurrent retries.

**Never treat `Retry-After` as a guarantee the next request will succeed**. It is only a timing hint; the server may still be overloaded when the client retries.

### Retry-After and Multi-Layer Retries

If a gateway receives `503 Retry-After: 10` from downstream, it should not silently retry three times in 50 ms before returning `503` to the client; that defies the overload signal. Either surface appropriate info to the retry-owning layer or fail fast per budget.

## 14. End-to-End Retry Policy for a GET

Suppose a public API uses:

```http
GET /v1/orders/ord_2048 HTTP/1.1
Authorization: Bearer <access-token>
Accept: application/json
```

An illustrative retry contract:

| Attribute | Example value | Meaning |
|---|---|---|
| Method/action | GET read order | Safe per HTTP semantics |
| Retry owner | API client | Gateway/downstream SDK do not nest default retries |
| Total attempts | 3 | One initial attempt, up to two retries |
| Total deadline | 2 seconds | Do not exhaust attempts if deadline runs out |
| Per-attempt timeout | Max 600 ms | Still bounded by remaining deadline |
| Backoff | Exponential + full jitter | Spread attempts |
| Retryable errors | Transient connect failures, `502/503/504` per policy | Never retry deterministic business errors |
| `429` | Per `Retry-After` and quota | Never resend immediately |
| On budget exhausted | Return error per contract/UI | Never start a new retry loop at another layer |

**GET can be idempotent yet still very expensive** if queries involve heavy counts, joins, or searches. Therefore, "GET is safe" never justifies infinite retries.

## 15. TypeScript Example: Backoff, Jitter, Deadline, and Attempt Cap

The snippet below is a **client-side illustrative sample**, not a complete production retry SDK. It shows four constraints: max attempts, shared deadline, retryable status filtering, and jittered delay.

```typescript
type RetryPolicy = {
  maxAttempts: number;       // Includes initial attempt.
  totalDeadlineMs: number;
  perAttemptTimeoutMs: number;
  baseDelayMs: number;
  maxDelayMs: number;
};

function fullJitterDelay(
  retryNumber: number,
  baseMs: number,
  capMs: number
): number {
  const exponentialCap = Math.min(
    capMs,
    baseMs * Math.pow(2, retryNumber - 1)
  );
  return Math.floor(Math.random() * exponentialCap);
}

// Use only for logical operations proven safe to retry.
// Never apply automatically to payment POSTs lacking idempotency.
async function fetchReadOnlyWithRetry(
  url: string,
  headers: HeadersInit,
  policy: RetryPolicy
): Promise<Response> {
  const deadline = performance.now() + policy.totalDeadlineMs;
  let lastError: unknown;

  for (let attempt = 1; attempt <= policy.maxAttempts; attempt++) {
    const remaining = deadline - performance.now();
    if (remaining <= 0) break;

    const attemptTimeout = Math.min(
      policy.perAttemptTimeoutMs, remaining
    );
    const controller = new AbortController();
    const timer = setTimeout(
      () => controller.abort(), attemptTimeout
    );

    try {
      const response = await fetch(url, {
        method: "GET",
        headers,
        signal: controller.signal
      });

      clearTimeout(timer);
      if (response.ok) return response;

      // Return non-retryable errors to caller for separate handling.
      if (![502, 503, 504].includes(response.status)) {
        return response;
      }

      lastError = new Error("Transient upstream HTTP error");
      // Cancel/consume body as needed by runtime to release connection.
      await response.body?.cancel();
    } catch (error) {
      clearTimeout(timer);
      lastError = error;
      // Production must classify network errors vs. aborts.
    }

    if (attempt === policy.maxAttempts) break;

    const retryNumber = attempt;
    const delay = fullJitterDelay(
      retryNumber, policy.baseDelayMs, policy.maxDelayMs
    );
    const remainingAfterAttempt = deadline - performance.now();

    // Skip retry when insufficient useful time remains.
    if (remainingAfterAttempt <= delay + 50) break;

    await new Promise<void>(resolve => setTimeout(resolve, delay));
  }

  throw lastError ?? new Error("Operation deadline exceeded");
}
```

**Limitations of the example:** does not yet separate DNS/TLS/certificate errors from transient errors; lacks `Retry-After` handling, per-service retry token budgets, external caller cancellation, circuit breakers, and tracing. Nor should it be used verbatim for streaming responses, non-replayable request bodies, or side-effecting methods.

Real implementations should add:

- Cancel waits/attempts when the caller cancels; if `fetch` aborts due to explicit user action, **do not auto-retry**.
- Use a monotonic clock for local deadlines; mind clocks/timezones when parsing HTTP-date `Retry-After`.
- Never retry auth/permission, validation, or business conflict errors.
- Bound memory/size when cloning requests/responses.
- Record attempts and retry reasons in telemetry.
- On `429`, wait appropriately/enforce quotas rather than looping like `503`.
- Prevent lower SDKs from nesting retries beneath this function, or share a true global budget.

## 16. Retry-After, Deadlines, and Background Applications

Sometimes the server returns:

```http
HTTP/1.1 503 Service Unavailable
Retry-After: 120
```

yet the frontend only has 800 ms left to display a result. Retrying after 120 seconds **cannot occur inside the open request**. Two choices:

- **Return a temporary error state** prompting the user to try again later, without holding hundreds of connections open.
- **Convert to a job/background workflow** if business rules allow, persisting an operation ID and appropriate retry schedule. This is a **new async contract** needing auth, retention, idempotency, and status tracking.

Never rely on timers inside an ephemeral browser tab or long-lived HTTP connections to guarantee completion of critical work. For retries spanning minutes or hours, use a durable scheduler/queue with deadlines and business deduplication.

## 17. Gateways and Service Meshes: Retries Can Happen Outside App Code

An engineering team might write an order service with "no retries," yet the system still multiplies requests because:

- API gateway is configured to retry `5xx`.
- Reverse proxy retries connections to upstream instances.
- Service mesh applies route-level retry policies.
- HTTP client/SDK enables default retries automatically.
- Database driver auto-retries certain errors.
- Client app also retries in the UI.

**The mistake is failing to view these layers as one unified chain.**

### Pre-Policy Inventory Checklist

| Component | Questions to inspect |
|---|---|
| Mobile/web | Are there hidden retries in SDKs/interceptors? |
| CDN/edge | Does it retry origin requests on 502/503? |
| Gateway | Which methods, statuses, and max attempts does it retry? |
| Service mesh | Does it have route retries and its own retry budget? |
| Application HTTP client | Does it auto-retry connection resets/timeouts? |
| Database driver | Does it retry statements/transactions, and when? |
| Queue | How does redelivery behave after lease/ACK timeouts? |
| Webhook provider | On what schedule and for how long does the provider retry? |

Never let the gateway retry **every POST** simply because upstream returned `503`: a POST may have reached the service and caused side effects before the response failed. Even if retrying only errors **before the request is sent to upstream**, understand the exact proxy and transport guarantees rather than guessing from a config flag's name.

### One Centralized Policy Config Source?

An organization may centralize retry policy in a shared library/service mesh while offering per-endpoint overrides. What matters is that **the retry owner and total budget are documented and tested**, not that every service uses the exact same tool.

## 18. Service-Wide Traffic-Based Retry Budgets

Capping three attempts per request is still insufficient when thousands of users hit errors together. A complementary mechanism is a **rate budget for retry attempts**.

Example over a window:

```text
Original requests: 1,000
Allowed extra retries: max 100
Total admitted attempts: max 1,100
```

The controller can use a dedicated token bucket for retries. When tokens run out, new requests **stop issuing retries**, even if per-operation budgets remain. At that point, fail fast or return outcomes/guidance per contract.

### Token Bucket for Retries — Model

- **Original attempts** draw from the base rate/concurrency budget.
- **Retry attempts** must additionally acquire a token from the retry budget.
- If no retry token remains, **skip the retry**; never draw infinitely from the fresh-request pool.
- Token refills follow chosen policy and service health, avoiding unbounded retry ratios when original traffic drops.
- Partition by tenant, caller, or downstream to prevent noisy neighbors.

This is an advanced policy; not every system needs a centralized token service. Yet in multi-layer architectures built by independent teams, shared budgets prevent every SDK from assuming "3 times is harmless."

## 19. Circuit Breakers: Stop Calling Severely Failing Components

A **circuit breaker** switches from normal calling to **fail fast** when a downstream exhibits high failure rates, curbing useless calls to a degrading component.

Illustrative state machine:

```mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Errors/timeouts exceed policy threshold
    OPEN --> HALF_OPEN: Cooldown window expires
    HALF_OPEN --> CLOSED: Probes succeed per criteria
    HALF_OPEN --> OPEN: Probe fails
```

- **CLOSED:** permits requests and tracks errors/latency.
- **OPEN:** rejects quickly or falls back appropriately; avoids continuously sending new attempts.
- **HALF_OPEN:** allows a **controlled number of probes** to test recovery.

### Caveats to Remember

- Circuit breakers **do not replace authentication, authorization, or idempotency**.
- They do not automatically protect the DB if direct traffic arrives via other paths.
- If all clients reopen at the exact same instant, probes can still spike load; apply jitter/admission control.
- Never treat caller-caused `4xx` validation errors as signals that downstream is broken.
- Use fallbacks only when **semantically valid**: serve stale cached data if the contract allows stale reads, never fake "payment succeeded" when the PSP has not confirmed.

**Combining circuit breakers and retries in the right order:** before retrying, verify the circuit permits calls and budget remains. If the circuit is OPEN, retrying immediately makes no sense.

## 20. Load Shedding, Backpressure, and Bulkheads

When downstream runs out of capacity, simply waiting longer and retrying solves nothing. **Load shedding** proactively rejects a portion of requests to protect processing capacity for the rest.

### Three Mechanisms

| Mechanism | Purpose | Example |
|---|---|---|
| **Load shedding** | Reject fast under overload | Return `503` before acquiring DB connections |
| **Backpressure** | Tell upstream not to send faster than downstream can handle | Bound queues/concurrency, reply `429/503`, or protocol flow control |
| **Bulkhead** | Isolate resources so one workload cannot starve the whole system | Separate pools for reads/reports vs. checkout |

For example, a high-SLO order-creation endpoint can use a separate resource pool from expensive analytical reports. When reports overload, the service rejects or queues them into jobs instead of stalling checkout.

### Admission Control Before Execution

```mermaid
flowchart TD
  A["Request arrives at API"] --> B{"Quota / concurrent slot available?"}
  B -->|No| C["429 or 503 per cause"]
  B -->|Yes| D{"Deadline sufficient and circuit allows?"}
  D -->|No| E["Fail fast / contract-valid fallback"]
  D -->|Yes| F["Call downstream within budget"]
  F --> G{"Succeeded?"}
  G -->|Yes| H["Return result"]
  G -->|No| I{"Retryable error, idempotent,<br/>retry token and time remain?"}
  I -->|Yes| J["Backoff + jitter then retry"]
  J --> D
  I -->|No| K["Return error / reconcile per contract"]
```

Choose statuses by cause: `429` ties to **caller quota/rate limits**, `503` signals **temporary service unavailability**. Never collapse both into one code that misleads clients into endless retries.

## 21. Hedged Requests: Do Not Treat Speculative Sends as Free Retries

**Hedging** sends a backup attempt when the first attempt is slow, cutting tail latency for some **read-only** workloads, yet **increases load even before the first attempt has failed**.

Example:

```text
GET request A starts at t=0
No response after 150 ms -> send GET request B
Receive response B at 200 ms -> cancel attempt A if possible
```

If the backend is overloaded, thousands of hedges make things **worse**, much like retry amplification.

### Use Only When All Conditions Hold

- Operation is **safe/idempotent** and replays cause no external side effects.
- Explicit **hedge budget** and very low, controlled hedge rate.
- Hedge only on abnormal latency while downstream retains spare capacity.
- Cancel losing attempts when possible; track uncancellable background work.
- Never hedge payment POSTs or side-effecting transactions unless a specialized design proves safety.
- Hedged attempts count toward the **total effort budget**, never treated as free traffic.

Tail-latency optimizations do not replace capacity planning and SLOs.

## 22. Retries in Queues, Schedulers, and Webhooks: Amplifying Load Over Time

In asynchronous architectures, retry amplification happens not just over HTTP, but also via **message redelivery**.

Suppose:

```text
Order service -> broker -> worker -> email provider
```

When the email provider fails transiently:

- Worker retries 5 times internally within one second.
- Broker receives no ACK and redelivers the message.
- Scheduler scans failed jobs and re-enqueues them.
- Webhook provider simultaneously sends duplicate callbacks.

If those mechanisms act independently, calls to the provider skyrocket from **a single business event**.

### Questions Queue Policies Should Answer

1. **Who owns retries?** Internal worker, broker redelivery, or scheduler?
2. **Max deliveries per message?** Is attempt count propagated across redeliveries?
3. **Where does backoff delay live?** Broker/scheduler or worker? Avoid double-looping.
4. **When to dead-letter (DLQ)?** Is manual triage/replay supported?
5. **Can messages expire by business rules?** Never email payment reminders after an order is cancelled.
6. **Is the consumer idempotent?** Event ID/inbox/business operation ID to prevent duplicate side effects.
7. **Are poison messages** retried endlessly despite bad schemas?
8. **Do replay workloads** have separate quotas so they do not starve fresh messages?

### Example Async Policy

```text
Message: send-order-confirmation / eventId evt_2048
Retry owner: scheduler/queue
Max deliveries: 5
Delays: 30s, 2m, 10m, 30m (jitter per policy)
On permanent validation error: DLQ immediately
On success: ACK after durable effect/outcome is recorded
Consumer dedupe: (provider, eventId) + business email operation ID
```

This policy is educational. With email, external providers do not always offer complete idempotency; if the API times out after the provider accepted the email, systems must accept/minimize duplicates through operation tracking and reconciliation.

### When Is a DLQ Useful?

A message failing for reasons retries cannot fix — such as missing required fields — must not be resent thousands of times. Route it to a DLQ for investigation, alerting, and data remediation instead of pushing it through endless backoff cycles.

## 23. Multi-Layer Retries and Uncertain States

One of the most dangerous mistakes is treating **"did not receive 2xx" = "server did nothing."**

A POST may have:

1. Never reached the server.
2. Reached the server and been rejected before side effects.
3. Reached the server and still be processing.
4. Committed while the response was lost.
5. Dispatched a command to the PSP, unclear whether the PSP committed.

All five cases **look identical from a client timeout**, yet safe retry policies differ completely.

### Decision Table

| Observation | Know business effect did not happen? | Action |
|---|---|---|
| Input parse failure before handler, API returns 400 | Usually yes, request rejected | Fix request |
| `If-Match` precondition mismatch, returns 412 | Have proof change was not accepted | GET/reconcile |
| Client times out after sending body | **Unknown** | Idempotency key + status lookup |
| Gateway 504 due to slow upstream | **Uncertain** | Avoid blind POST retries |
| PSP callback reports success | Proof external side effect occurred | Record/reconcile once |
| Broker redelivers after worker crash | Worker may have committed | Inbox/unique business ID |

**Rule:** when outcomes are uncertain, maintain an `UNKNOWN/IN_PROGRESS` state and reconciliation path; retries are never a substitute for confirmed state.

## 24. Layered Retries and Privacy/Security

Automatic retries must never bypass other controls:

- **Authentication:** tokens can expire after the first try; refresh per policy rather than sending stale credentials forever.
- **Authorization:** resource permissions may be revoked; retries/replays must re-check permissions properly.
- **Tenant isolation:** idempotency keys and operation statuses must be scoped per tenant/client.
- **Personal data:** never log raw bodies, tokens, user IDs, or transaction IDs as metric labels.
- **Rate limiting:** retries still consume quota/resources; never open loopholes via client-supplied `X-Retry-Attempt`.
- **Anti-abuse:** attackers may craft millions of requests forcing servers into downstream retries.
- **Circuit/health metadata:** do not expose internal cluster/DB details unnecessarily.
- **Auditing:** trace attempts and business effects without duplicating ledger entries or business audit events as if they were new transactions.

A non-browser client may send fake `Retry-After` headers in requests or forge internal retry metadata; the server must derive policy from **trusted sources**. `Retry-After` is normally a **server response header**, not caller authority.

## 25. Observing Amplification: Where to Measure?

Measuring only root API p95 latency can hide massive work generated against databases or brokers. Useful observability fields:

| Metric / field | Meaning |
|---|---|
| `root_requests_total` | Logical entry requests, separate from attempts where possible |
| `downstream_attempts_total` | Total attempts sent to dependencies |
| `retry_attempts_total` | Extra attempts caused by retries |
| `retry_budget_exhausted_total` | Operations whose retries were cut by budget |
| `retry_reason_total` | Retry cause (status class, connection reset, timeout...) |
| `retry_delay_ms` | Actual backoff distribution |
| `retry_after_observed_total` | Count of received Retry-After headers |
| `deadline_exceeded_total` | Operations exceeding deadlines |
| `cancelled_downstream_total` | Cancelled downstream work |
| `circuit_open_total` | Circuit breaker opens/fail-fast rejections |
| `load_shed_total` | Requests intentionally dropped for capacity |
| `queue_retry_age_seconds` | Age of messages undergoing retry |
| `dlq_messages_total` | Messages routed to dead-letter |
| `business_effects_committed_total` | Actual committed business effects |
| `ambiguous_outcomes_total` | Operations with undetermined outcomes |
| `dependency_pool_wait_ms` | Connection/worker pool wait durations |
| `downstream_p95_p99_ms` | Tail latency of dependencies |

These are **suggested metric names**, not mandatory standards. Traces should carry **root request ID, attempt number, hop, remaining deadline, and retry reason** via trusted metadata.

### Calculating the Amplification Factor

If a window sees 1,000 root operations and 2,600 attempts to a dependency, we can express:

\[
\text{Amplification factor}
=\frac{2600}{1000}=2.6
\]

This metric is meaningful only when defining **what constitutes the root-request denominator** and **which dependency attempts form the numerator**. A normal operation with 3-call fan-out has a factor above 1 even with zero retries; establish a baseline or count `retry_attempts` directly to avoid confusing natural fan-out with retry amplification.

**Never use raw URLs, requestId, orderId, Idempotency-Key, or error prose as metric labels** due to cardinality explosion and data exposure risks. Keep correlation IDs in access-controlled logs/traces.

## 26. Alerts and SLOs: Spot Retry Storms Before Downstream Collapses

Early warning signs:

- Retry attempts surge even while root traffic is flat.
- p99 latency and timeouts climb simultaneously across multiple hops.
- Connection pool wait queues lengthen and queue depth rises.
- Numerous `429/503` responses emitted yet callers keep resending instantly.
- Circuit breakers open across many instances at once.
- In-progress operations accumulate and reconciliation backlogs stop draining.
- Traffic share from a single caller/tenant spikes far above baseline.
- Committed business effects stay flat while HTTP request counts surge.

### Combined Alerting Pattern

Instead of alerting on every `503`, condition alerts on multiple signals:

```text
If:
  downstream_attempts / root_operations rises sharply
  AND downstream p99 latency degrades
  AND resource utilization/pool wait is high
then:
  alert on retry amplification risk
  and trigger/runbook: reduce retries, lower concurrency, enable load shedding
```

This is an analytical framework, not copy-pasteable Prometheus syntax. Distinguish normal fan-out, legitimate traffic growth, and retry surges.

### Goal of Reliability

**Optimize the rate of business operations completing cleanly within SLO, not raw attempt counts.** Retries improve success rates on random glitches; uncoordinated retries reduce system-wide success rates.

## 27. Operational Playbook When a Retry Storm Hits

Suppose inventory DB is overloaded; order service times out en masse while gateway and clients retry simultaneously.

### Response Priorities

1. **Identify the bottlenecked dependency**: DB connections, CPU, lock contention, network, queues.
2. **Stop amplification immediately**: disable/cut redundant-layer retries, stop non-idempotent retries, reduce max attempts or retry token budgets.
3. **Load shed/fail fast**: return `503`/`429` appropriately instead of holding requests until timeout.
4. **Limit concurrency**: shield the DB from thousands of parallel attempts.
5. **Honor Retry-After** and surface backpressure to the true retry-owning caller.
6. **Monitor uncertain effects**: never blindly replay payments/orders after lost responses.
7. **Recover cleanly**: half-open probes, jitter, gradually ramp capacity/load.
8. **Business reconciliation** once stable: payments, orders, duplicate messages, DLQs.
9. **Postmortem**: inventory hidden retry loops across clients/gateways/SDKs/workers and update contract/chaos tests.

In real operations, some config changes require formal change approval. The principle here is **relieve pressure on the bottleneck first**, rather than raising attempt counts trying to "rescue" individual requests.

## 28. Illustrative Configs: Before and After Comparison

### Before: Independent Layer Retries

```yaml
# Illustrative pseudoconfig; not a specific gateway's exact format.
client:
  maxAttempts: 3
  delay: 0ms
gateway:
  maxAttempts: 3
  retryStatuses: [500, 502, 503, 504]
orderServiceHttpClient:
  maxAttempts: 3
  retryOnTimeout: true
inventoryDbClient:
  maxAttempts: 3
  retryOnAnyDatabaseError: true
```

Problems:

- Upper bound reaching DB is `3 × 3 × 3 × 3 = 81` attempts.
- Immediate retries without jitter easily trigger thundering herds.
- `500` may be a deterministic bug rather than transient.
- Retrying arbitrary DB errors can repeat a transaction that committed before response loss.
- No global deadline, quota, idempotency, or visibility into lower-layer attempts.

### After: Policy with Clear Owner and Budget

```yaml
# Illustrative pseudoconfig expressing intent, not production commands.
publicOrderRead:
  retryOwner: client
  maxTotalAttempts: 3
  totalDeadlineMs: 2000
  retryOn: [transientConnectionFailure, 502, 503, 504]
  backoff:
    strategy: exponentialFullJitter
    baseMs: 100
    capMs: 500
  honorRetryAfter: true

gatewayToOrderService:
  automaticRetries: disabled

orderToInventory:
  automaticRetries: disabled
  timeoutUsesRemainingDeadline: true

inventoryToDatabase:
  automaticStatementRetries: disabledByDefault
  transactionRetry:
    onlyKnownSafeSerializationFailures: true
    budgetDerivedFromRoot: true

dependencyProtection:
  maxInFlight: 100
  circuitBreaker: enabled
  rejectWhenOverloaded: true
  retryTokenBudget: enabled
```

This **does not claim all retries belong on the client**: another system might assign ownership to the gateway or a backend service. What matters is that **every loop and failure mode is designed into one shared policy**, with budgets, deadlines, and provable safety for side effects.

### Checking Expected Impact

In this example, once gateway and order clients stop retrying independently, maximum attempts along a simple call path drop dramatically. Still, **measure actual cost**, because a single attempt may trigger multiple queries, cache misses, or fan-out. Never equate "total attempts" with "SQL query count" in reports.

## 29. Contract Testing and Fault Injection

A test saying "when server returns 503 once, client succeeds on try two" is necessary but **not sufficient**. You must verify that retries do not overload dependencies or duplicate business operations.

### Testing Matrix

| Test | Expected |
|---|---|
| `GET` hits one connection error then succeeds | Only owner retries, finishes within budget |
| `GET` returns `400` | Does not retry, returns validation error |
| `GET` returns `401`/`403` | Does not retry verbatim request |
| `GET` returns `503 Retry-After: 5`, 1s deadline left | Does not retry within current request |
| `GET` returns `429 Retry-After: 30` | No hot retries; honors quota |
| Downstream continuously returns `503` | Total attempts stay within cap |
| Four layers configured in retry test | Test catches/alerts on unintended amplification |
| 10,000 clients fail simultaneously | Jitter spreads attempts; retry budget caps total |
| Gateway times out while upstream continues | Does not assume operation failed |
| Payment POST loses response after commit | Retries same key/reconciles, no double charge |
| POST without idempotency contract | Gateway never auto-retries side-effecting request |
| Circuit OPEN | Sends no futile attempts |
| Circuit HALF_OPEN | Bounded probes, no thundering herd |
| Connection pool exhausted | Admission control rejects fast, avoids unbounded queuing |
| Client disconnects | Best-effort downstream cancellation |
| Queue worker crashes before ACK | Idempotent redelivery, no duplicate effect |
| Webhook provider bulk retries | Backoff/quotas; inbox deduplication |
| Poison message validation error | DLQ/terminal failure, no endless retries |
| Tenant A triggers retry storm | Tenant B retains capacity per isolation policy |
| HTTP-date `Retry-After` | Parses accurately, never retries before timestamp |
| Retry budget propagated from untrusted caller | Server normalizes, refuses to raise attempts |
| Cache hit vs. field expansion | Attempt metrics distinguish cache/fan-out from retries |
| Crash during instance shutdown/restart | Leaves no orphan work past deadline |

### Intentional Fault Injection

In test environments, inject faults at:

1. Before gateway picks upstream.
2. After gateway sends request, before receiving headers.
3. After order service writes DB, before sending response.
4. Inside the order → inventory connection.
5. When database committed yet client connection resets.
6. When circuit transitions CLOSED → OPEN.
7. When queue committed effect yet ACK is lost.
8. When 1,000 root requests arrive together while downstream capacity drops.

Each test must measure **attempts at each layer, remaining time, business effect counts, and downstream load**, not just assert the final status code.

## 30. Anti-Patterns and Fixes

| Anti-pattern | Why dangerous | Fix |
|---|---|---|
| "Retry three times per layer to be safe" | Attempts multiply exponentially | Single retry owner + shared budget |
| Retry immediately on error | Creates synchronized load and retry storms | Exponential backoff + jitter |
| Retry every `5xx` | Includes deterministic bugs and already-committed effects | Error classification and idempotency |
| Retry `429` immediately | Ignores quota, triggers even more 429s | Honor Retry-After and rate budgets |
| Reset timeout at every hop | Work keeps running after caller quits | End-to-end deadline |
| Ignore cancellation | Orphaned downstream work | Best-effort cancellation propagation |
| Retry POST with a new key | Can create two business effects | Keep logical key + business deduplication |
| Cache failed response when outcome unclear | Wrong business state | In-progress/UNKNOWN + reconciliation |
| Hidden auto-retries inside SDK | Adds an unaccounted retry loop | Inventory/disable/configure SDK |
| SDK keeps retrying when circuit OPEN | Burns attempts with zero capacity | Fail fast, budgets, half-open probes |
| Unbudgeted hedging | Multiplies load even before errors | Hedge budgets and strict criteria |
| Queue and scheduler both retry | Redelivery multiplies calls | Single retry owner for background jobs |
| Infinite poison-message retries | Wastes workers and clogs queues | Attempt caps + DLQ |
| `503` without guidance | Clients guess and hot-retry | Contracted status/code/Retry-After |
| Raise timeouts to "fix errors" | Holds queues/connections longer | Measure bottlenecks, cap load and deadlines |
| Rely on body prose "try again later" | Brittle natural-language parsing | Status, Retry-After, error codes |
| Measure request count instead of effects | Confuses retries with real business volume | Layered metrics: requests/attempts/effects |
| Skip concurrency testing | Races only surface under load | Multi-instance/fault-injection tests |

## 31. Scenario Exercises

Suppose a system has client → gateway → order service → inventory service → database; APIs use HTTP, and some actions have side effects. All configuration numbers below are examples.

**Q1.** Four layers each allow up to 3 attempts. What is the upper bound on attempts reaching the DB from one root operation? Why is it not simply `3 + 3 + 3 + 3`?

**Q2.** There are 200 user operations. In the worst case from Q1, how many attempts hit the deepest layer? Does that number equal committed transactions?

**Q3.** Gateway and order service both retry `503` three times. If only one retry owner may remain for inventory GET, what criteria guide the choice?

**Q4.** API returns `429 Retry-After: 30`, yet client only has a 2-second deadline. What should the client do?

**Q5.** Why can fixed backoff `100, 200, 400ms` still trigger a thundering herd when thousands of clients fail together?

**Q6.** Payment POST committed yet the response was lost. Client resends POST with a new idempotency key. What is the risk? How to mitigate it?

**Q7.** HTTP SDK internally retries 3 attempts, and service wrapper also retries 3 attempts. Why does the wrapper look like "only three tries" while downstream can receive nine?

**Q8.** Gateway returns `504` after timeout; is it certain order service has not created the order?

**Q9.** Root request exceeded its deadline while inventory service is still querying the DB. Besides avoiding retries, what should the system do to shed load?

**Q10.** A GET with heavy search filters is still idempotent. Should it retry endlessly simply because GET is safe?

**Q11.** Circuit breaker is OPEN. An SDK still immediately retries three times upon seeing no success response. Where is the design flaw?

**Q12.** Broker redelivers a message after a worker crash. The worker already sent an email before crashing without ACKing. What measures are needed?

**Q13.** Operations sees HTTP requests triple while business effects stay flat. What hypotheses should be investigated?

**Q14.** A request sees 2 attempts from client, 3 from gateway, and 2 from service. What is the upper bound of attempts at the downstream service?

**Q15.** Client receives `503 Retry-After` as an HTTP-date. Should it just call `parseInt` on the header to pick wait time?

**Q16.** Client sends header `X-Retry-Budget: 10000` asking the service to retry heavily. Should the service trust it?

**Q17.** Why can raising timeouts from 2 seconds to 30 seconds worsen a slow-DB incident?

**Q18.** Two layers retry a failing event: worker retries 5 times immediately, broker redelivers 3 times, scheduler re-enqueues 2 times. If nested fully, what is the upper bound on worker attempts? How to redesign?

**Q19.** Error `400 INVALID_FILTER` occurs repeatedly while client retries cleanly with backoff. Should retries continue?

**Q20.** With 1,000 root operations and 2,500 downstream attempts, what is the attempts/root ratio? Why be careful before calling this retry amplification?

### Suggested Answers

1. **`3^4 = 81` attempts** in the nested model. Attempts **multiply** because each upper-layer attempt can trigger all lower-layer attempts.
2. **`200 × 81 = 16,200` downstream attempts** is the model upper bound; it does **not** mean 16,200 committed transactions or business effects.
3. Choose the layer that **understands operation semantics, deadlines, idempotency, failure origin, and downstream capacity**. Disable/limit the duplicate loop at the other layer or enforce a shared budget.
4. **Do not retry within the current deadline**. Return an error/guidance, or schedule a background job if contract and business rules permit.
5. Because all clients share the exact same schedule and start time, attempts cluster in waves. **Jitter** spreads timing.
6. Risks **double charging**. Retry with the same key, business uniqueness, stable provider keys, and reconcile unknown outcomes.
7. Each wrapper attempt spawns up to three SDK attempts, so `3 × 3 = 9`. Inventory hidden retries.
8. **Uncertain.** Timeout can occur after commit. Use operation ID/idempotency/GET status to reconcile.
9. **Propagate cancellation**, use DB statement timeouts/connection budgets, and check for orphaned work.
10. **No.** Safe GET does not mean cheap; check cost, quotas, budgets, deadlines, and dependency health.
11. The SDK is **ignoring the circuit breaker / not sharing retry budget**; an OPEN circuit should fail fast, probing carefully only in HALF_OPEN.
12. Need **idempotent consumer/business email operation ID**, state tracking, backoff, and ACK policy; never assume external side effects roll back.
13. Check **retry storms, proxy/SDK auto-retries, queue redelivery, fan-out, and bot traffic**; measure attempts per root/effect separately.
14. **`2 × 3 × 2 = 12` attempts** to the deepest layer in the model.
15. **No.** `Retry-After` can be seconds or HTTP-date; parse both accurately and check deadlines and clocks.
16. **No.** Untrusted retry metadata must be bounded and normalized by server/gateway; it never grants resource abuse rights.
17. Requests hold connections/workers/locks longer, queues grow, and caller retries keep arriving. Apply **load shedding, coordinated timeouts/deadlines, and cancellation**.
18. If loops truly nest fully: `5 × 3 × 2 = 30` attempts. Pick **one retry owner**, cap attempts, apply backoff/DLQ, and enforce consumer idempotency.
19. **No.** Bad filter requests fail permanently; retrying only wastes resources. Client must fix input.
20. **`2.5` attempts/root**. If each root naturally makes multiple downstream calls (fan-out), that ratio is not entirely retries; use baselines and retry-attempt counters.

## 32. Pre-Enable / Pre-Change Retry Policy Checklist

- [ ] Inventoried all layers with retries: client, SDK, CDN, gateway, service mesh, service, DB, queue, webhook.
- [ ] Every logical operation has a clear **retry owner** and total max attempts.
- [ ] No independent retry loops nested without a shared budget.
- [ ] Have **end-to-end deadlines**, per-attempt timeouts, queue timeouts, and best-effort cancellation.
- [ ] Never exhaust remaining configured attempts when **deadline is insufficient**.
- [ ] Retry only likely transient errors per **status/code/method/contract**, never blindly all 5xx.
- [ ] `429/503` and `Retry-After` handled properly; no retry storms.
- [ ] Use **exponential backoff with jitter** instead of immediate or identical fixed schedules.
- [ ] Rate/concurrency budgets protect both original and retry traffic with tenant/caller fairness.
- [ ] Side-effecting POST/PATCH retry only when **idempotency/business deduplication** guarantees safety.
- [ ] Timeouts/504 treated as **outcome unknown** for writes; operation status/reconciliation provided.
- [ ] Never mint a new idempotency key per retry of the same intent.
- [ ] Circuit breakers, load shedding, bulkheads, and backpressure coordinate with retry policies.
- [ ] Hedged requests, if used, count toward budgets and apply only to suitable workloads.
- [ ] Queues/webhooks specify retry owner, attempts, backoff, DLQ, and inbox/business deduplication.
- [ ] Gateways and error handlers do not mask `401/403/409/412/429` as "503 to trigger retry."
- [ ] Internal retry metadata bounded, never trusted from public clients.
- [ ] Caching, tenant scope, authorization, and privacy are never bypassed during retries/replays.
- [ ] Metrics separate **root requests, downstream attempts, retry attempts, and business effects**.
- [ ] Tested concurrency, network resets, commit-before-response-loss, half-open circuits, and load spikes.
- [ ] Runbooks prioritize throttling retries during incidents, not just raising timeouts/capacity.
- [ ] Retry limits and success/error semantics are published in API contracts and tested for compatibility.

**Conclusion:** Retries are a recovery tool when failures are truly transient, yet **uncoordinated multi-layer retries amplify load on the exact component needing protection**. Reliable API design assigns an appropriate retry owner, bounds total attempts via **retry budgets** and **end-to-end deadlines**, spaces attempts using **backoff with jitter**, classifies errors, and retries only contract-safe operations. When downstream overloads, prioritize **fail fast, load shedding, circuit breakers, and backpressure** over sending more requests. For operations with side effects, **idempotency and reconciliation** keep network glitches from turning into duplicate transactions. End-to-end testing and observability across the entire call chain — rather than isolated services — safeguard performance, compatibility, and reliability in integrated systems.
