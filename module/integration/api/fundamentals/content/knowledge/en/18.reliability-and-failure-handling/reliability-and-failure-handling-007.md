# Circuit Breakers, Bulkheads, and Concurrency Limits Conceptually

## 1. When One Slow Service Slows Down the Entire System

An e-commerce platform uses **Orders API** to view orders. During processing, Orders API calls:

- **Payment API** to look up payment status.
- **Shipping API** to fetch delivery estimates.
- **Notification API** to send notifications about important updates.

Suppose Shipping API suddenly drops connections or slows from 200 ms to 15 seconds. Each order-view request holds a worker, connection, or processing slot while waiting on Shipping API. As requests arrive, waiting calls climb rapidly, queues fill up, and eventually **Orders API can no longer serve even functions that do not need Shipping API at all**.

The initial fault occurred in just one dependency, yet it **propagated** (*cascading failure*) because shared resources in Orders API were exhausted. Three mechanisms are commonly considered to mitigate this risk:

1. **Circuit breaker:** restricts continuing to send calls to a dependency showing signs of unhealthy operation; tests recovery in a controlled manner.
2. **Bulkhead:** partitions resources or load domains into independent compartments so one group of work cannot exhaust the entire system.
3. **Concurrency limit:** bounds the maximum number of operations executing simultaneously at a boundary, often combined with early rejection or short-bounded waiting.

In the **Reliability and Failure Handling** chapter, this lesson builds a **mental model** for all three mechanisms, clarifies how they differ from timeouts, retries, and rate limits, and ties them into the **API's HTTP contract**: callers must understand responses, wait times, uncertain outcomes, and retry behaviors. This is part of the `INTEGRATION_API_FUNDAMENTALS` module, aiming to design APIs as communication contracts between systems while balancing reliability, performance, security, and integration needs.

> **Key takeaway:** A circuit breaker decides **whether to call the dependency right now**; a bulkhead determines **how much of the resources a fault may consume**; a concurrency limit bounds **the number of simultaneous in-flight tasks**. They can work together, but none replaces the others.

## 2. Example Architecture and Boundaries to Protect

Suppose a request to `GET /v1/orders/ORD-5831` traverses the system:

```mermaid
flowchart LR
    C["Client / partner app"] --> G["API Gateway"]
    G --> O["Orders API"]
    O --> D[("Orders DB")]
    O --> P["Payment API"]
    O --> S["Shipping API"]
    O --> N["Notification API"]
```

Orders API can still read orders from the database and payment statuses normally while Shipping API is slow. However, if every downstream call shares one unbounded pool, a group of requests waiting on Shipping API can consume all:

- Processing threads or workers.
- Connections to dependencies or connections in the HTTP client pool.
- Memory holding payloads and request state.
- Slots in executors, queues, or event-loop tasks.
- Overall processing capacity before client deadlines expire.

**The boundaries requiring design are not just the inbound API Gateway.** Orders API is both a **provider** to clients and a **consumer** of Payment, Shipping, and Notification. Each role carries distinct limits and responsibilities.

### 2.1. Two Goals to Measure Separately

| Goal | Question |
| --- | --- |
| **Protect the failing dependency** | Should we stop calling Shipping API while it repeatedly times out? |
| **Protect the caller and intermediary service** | Should thousands of requests in Orders API be allowed to wait on Shipping API simultaneously? |

A circuit breaker focuses on the decision to call the dependency. Bulkheads and concurrency limits focus on **how the calling service manages its own resources**. A circuit breaker may detect errors, yet before it trips open, many requests are already held up; thus concurrency limits and timeouts remain necessary.

### 2.2. What Must a Reliability Contract State?

When a dependency fails, Orders API can:

- Return **the order without a delivery estimate** if that portion is optional information and its absence is clearly described.
- Return `503 Service Unavailable` if Shipping API is a **mandatory** dependency to produce a valid response.
- Shift the request to asynchronous processing, only if durably accepted and the API has a status-tracking contract.
- Reject certain operations early to preserve capacity for other functions.

**Never turn a Shipping API failure into `200 OK` with `deliveryEstimate = null` if clients interpret `null` as "no delivery schedule set yet" rather than "unable to look up."** When using a *degraded response*, represent data availability explicitly.

## 3. Circuit Breaker: Cutting Calls to a Failing Dependency

### 3.1. Why Is a Circuit Breaker Needed?

Suppose over one minute, 90% of requests from Orders API to Shipping API time out. If Orders API keeps sending full traffic, it will:

1. Spend its own resources on calls unlikely to succeed.
2. Add load onto an already-struggling Shipping API.
3. Lengthen response times for parent requests.
4. Amplify the incident if clients keep retrying.

A **circuit breaker** observes outcomes of an eligible group of calls and, when a threshold policy indicates the dependency is unhealthy, **temporarily stops letting normal calls through**. After a cooldown, the breaker can allow a few test calls through to check recovery.

It **does not fix** Shipping API, replace timeouts, or guarantee the service will recover after a fixed interval. It is a mechanism to **protect the caller and relieve pressure on the dependency**.

### 3.2. Three Conceptual States

| State | Meaning | Handling a new request |
| --- | --- | --- |
| **Closed** | Call path is permitted and outcomes are observed | Call dependency; record successes, failures, and slow calls |
| **Open** | Policy judges the call path unreliable | **Fail fast** or use permitted fallback; send no normal calls |
| **Half-open** | Allows a few trial calls to check recovery | Permit only bounded probes; decide to close or reopen based on results |

Note that state names follow an **electrical circuit breaker** analogy: a "closed" breaker means **the circuit is connected**, so requests pass through. "Open" means **the circuit is broken**, blocking requests from reaching the dependency. Never confuse "closed" with "blocked."

### 3.3. State Transition Diagram

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Error/slowness threshold hit per policy
    Open --> HalfOpen: Cooldown wait expires before probing
    HalfOpen --> Closed: Enough probes succeed
    HalfOpen --> Open: Probe fails or exceeds threshold
```

This is a **simplified model**. Real libraries may add disabled, forced-open, metrics-only, or other policies. Not every implementation transitions after **one** probe or uses identical transition criteria.

### 3.4. An Illustrative Timeline

```text
10:00:00  Closed: Shipping API responds normally.
10:01:00  Many requests to Shipping API slow down or fail.
10:01:10  Threshold in observation window exceeded; breaker trips Open.
10:01:11  New requests skip Shipping API; Orders API fails fast/degrades.
10:01:40  Open duration expires; breaker admits a few probes in Half-open.
10:01:41  Probes succeed per system criteria.
10:01:42  Breaker switches Closed and ramps traffic per policy.
```

The timestamps and decisions above are **examples only**, not a standardized algorithm. A breaker may stay Open if probes keep failing; it can also close prematurely if relying on a single lucky success.

## 4. How to Choose Signals That Trip a Circuit Breaker?

### 4.1. Not Every HTTP Status Reflects a Dependency Failure

| Downstream call outcome | Usually count toward breaker? | Explanation |
| --- | --- | --- |
| Timeout to Shipping API | **Yes**, usually failure/slowness signal | Dependency or network path is not responding in time |
| Connection refused, reset, or relevant DNS error | **Yes**, depending on infra and scope | Call path could not complete |
| `500`, `502`, `503`, `504` from downstream | **Usually yes**, per policy | Service or proxy errors may indicate a degraded dependency |
| Successful response that is very slow | **Possibly**, per slow-call threshold | High latency also exhausts resources |
| `400` due to invalid request payload | **Usually no** | Caller may be sending invalid requests; opening the breaker will not fix it |
| `401`/`403` due to wrong credentials or permissions | **Usually no** | Fix auth/config rather than treating as dependency overload |
| `404` because a resource does not exist | **Usually no** | May be a valid business outcome |
| `409` business conflict | **Usually no** | Does not necessarily show the service is unhealthy |
| `429` quota exceeded | **Needs dedicated policy** | May need throttling, `Retry-After`, and quota control; never count blindly as server outage |

Do not count every non-`2xx` response as a "downstream failure." For instance, if a client repeatedly sends a nonexistent `orderId`, `404`s could hit 100%, yet **opening the breaker would block all valid requests** without fixing the root cause.

Conversely, if a service returns `200` after 30 seconds, the system may still miss latency targets. Some circuit breakers measure **slow-call rate** alongside failure rate.

### 4.2. An Illustrative Threshold Policy

Suppose the Shipping API breaker uses:

- Sliding window of the **last 20 calls**.
- Evaluate failure rate only when **at least 10 calls** are in the window.
- Trip Open when **eligible failure rate** reaches 50% or more.
- Calls over **2 seconds** may count as slow per policy.
- Stay Open **30 seconds**, then test up to **3 probes** in Half-open.
- Close again only if probes meet published success criteria.

All numbers are **hypothetical for learning reasoning**, not default production recommendations.

For example, if 20 calls have 12 timeouts and 8 successes, failure rate is 60% and meets the open condition. If only one request has arrived and timed out, the **minimum 10 calls** rule stops the system from declaring a dependency unhealthy from too tiny a sample.

### 4.3. Mistakes When Computing Failure Rates

- A rarely called endpoint has too few samples for stable conclusions.
- Conversely, a very busy endpoint can produce many errors before the breaker registers the threshold.
- Observing only success rate while ignoring latency misses connection/worker exhaustion risks.
- Mixing client-caused auth or validation errors into dependency failures skews the signal.
- Using a single breaker for **every partner and every route** lets one dependency's outage block unrelated tasks.
- Letting the breaker flap open and closed (*flapping*) due to too few probes, lack of hysteresis, or missing ramp-up policies.

What matters is **accurately defining "protected call" and "in-scope breaker failure,"** then monitoring under realistic traffic.

## 5. Half-Open Does Not Mean Letting All Traffic Back In

When the Open duration expires, the dependency **is not guaranteed to have recovered**. If all waiting requests rush through simultaneously, a freshly restarted Shipping API can immediately overload again.

Therefore, Half-open usually:

1. Permits a **small number** of probes through the breaker.
2. Bounds concurrent in-flight probes.
3. Sets clear timeouts and deadlines on each probe.
4. Observes enough successes/failures as criteria require.
5. Reopens normal traffic only when recovery criteria pass.

One successful probe does not prove every endpoint, tenant, or region of the dependency is healthy. If a dependency offers diverse functions, consider **breakers per endpoint/behavior group** rather than one sweeping ungrounded decision.

### 5.1. Probes Must Also Be Safe Calls

Do not send a **new payment request** or **create a new shipment** just to test whether a dependency recovered. If a probe has side effects, it can create unwanted transactions. An appropriate **read/health check** can be used when it truly reflects the protected call path; however, a health endpoint returning `200` does not guarantee critical business operations will succeed.

If the breaker library uses **real business requests** as probes, ensure those requests still execute with full authentication, authorization, idempotency, and normal deadlines.

### 5.2. Multiple Breakers Are Allowed

Example:

```text
breaker.shipping.quote       -> Shipping API: time/cost estimates
breaker.shipping.createLabel -> Shipping API: label creation with side effects
breaker.payments.lookup      -> Payment API: status lookup
```

An outage on label creation **does not necessarily** require blocking payment lookups. Still, creating too many tiny breakers adds complexity, shrinks sample sizes, and complicates configuration. Scope breakers by **failure domain** and real dependencies.

## 6. Bulkhead: Do Not Let One Flooded Compartment Sink the Whole Ship

The term *bulkhead* comes from **ship compartments**: when one compartment floods, other compartments stay operational. In software, a bulkhead **isolates resources and load** across work groups.

If Orders API has 80 total workers and all downstream calls compete in one pool, 80 requests waiting on Shipping API can tie up all 80 workers. With bulkheads, the system reserves bounded capacity for Shipping API calls, preserving remaining capacity for Payment and basic order queries.

### 6.1. Before and After Isolation Diagrams

**Without bulkheads:**

```mermaid
flowchart TD
    A["Inbound orders requests"] --> B["Shared resource pool"]
    B --> P["Payment calls"]
    B --> S["Slow Shipping calls"]
    B --> D["Database reads"]
    S -.-> X["Many slots held, other features starved"]
```

**With bulkheads per dependency group:**

```mermaid
flowchart TD
    A["Inbound orders requests"] --> R["Classify work"]
    R --> P["Payment compartment: separate limit"]
    R --> S["Shipping compartment: separate limit"]
    R --> D["Orders DB read compartment: separate limit"]
    S --> X["Shipping slow: Shipping compartment may saturate"]
    P --> Y["Payment retains protected resources"]
    D --> Z["Basic order reads retain resources"]
```

The boxes depict **logical boundaries**; each group does not require a separate OS process, thread pool, or server. You can use semaphores, independent pools, dedicated executors, bounded queues, separate instances, or a multi-layer combination per architecture.

### 6.2. Ways to Partition Compartments

| Partitioning axis | Goal | Caveats |
| --- | --- | --- |
| **By downstream dependency** | Slow Shipping API does not starve Payment API | Identify which groups truly share underlying resources |
| **By task type** | Fast interactive requests not blocked by large export jobs | Define priority policies and separate backlog caps |
| **By tenant/partner** | One high-volume partner does not starve others | Balance fairness, large tenant needs, and tenant count |
| **By endpoint/route** | Heavy label creation does not block order lookup GETs | Avoid too many tiny underutilized pools |
| **By physical resource** | Separate connection pools or worker pools by risk level | Sum limits against real machine/DB capacities |

There is no single partitioning scheme right for every API. If two tasks still share a **tiny database connection pool** underneath, separating upper-level thread pools may **fail to stop fault propagation**. You must find the **contended resource**.

### 6.3. Bulkheads Do Not Infinitely Duplicate Resources

Allocating 30 slots to Shipping, 30 to Payment, and 20 to the database is just an illustration. If the sum of all limits exceeds machine and DB capacity, the system still overloads. If limits are set too low, valid requests get rejected even while other compartments sit idle.

Evaluate **isolation level, utilization, and overall throughput**. Some systems let compartments borrow spare headroom by policy while keeping **protective caps** during sudden spikes in one group.

### 6.4. Bulkheads Can Protect Multiple Failure Domains

Consider an app with:

- Order list reads (low latency priority).
- Shipping label creation (depends on Shipping API).
- CSV report exports (CPU/DB heavy).
- Email notifications (can run asynchronously).

Separating each group with suitable resources keeps CSV processing issues from piling up payment transactions. When offloading tasks to a queue, **the queue also needs limits and pacing**, otherwise backlog simply moves from server RAM to the broker.

## 7. Concurrency Limits: Maximum Simultaneous In-Flight Calls

A **concurrency limit** caps *in-flight* work — admitted into the processing zone and not yet finished — at a given instant. It differs from a **rate limit**, which caps how many requests start within a time window.

### 7.1. A Concrete Example

Suppose Orders API allows **at most 20 concurrent Shipping API calls** per instance.

```text
At time t:
  15 Shipping requests waiting -> admit up to 5 more.
  20 requests waiting -> compartment is full.
  21st request -> may wait briefly in a bounded queue,
                  or be rejected early per policy.
```

An implementation might use a semaphore/pool for permits:

```text
function callShippingWithLimit(request):
    permit = shippingBulkhead.tryAcquire(within = shortQueueDeadline)
    if permit not acquired:
        return controlledOverloadFailure()

    try:
        return callShipping(
            request,
            timeout = remainingDeadline(request)
        )
    finally:
        release(permit)
```

This is **pseudocode**, not production code. Critically:

- Always **release the permit** on success, error, timeout, and cancellation; otherwise the system suffers "slot leaks."
- If downstream work is not truly aborted after the client stops waiting, define **until when the slot remains held**.
- If a request retries multiple times, **each actual downstream call** still consumes a slot and time.
- A limit of 20 **per instance** does not mean 20 across the whole cluster; 10 instances allow up to 200 without a global limit.

### 7.2. Concurrency Limits Differ from Rate Limits

| Mechanism | What it measures | Example | Primary protection |
| --- | --- | --- | --- |
| **Rate limit** | Requests started per time interval | 100 requests/sec per API key | Quotas, fairness, temporal burst control |
| **Concurrency limit** | Requests **processing simultaneously** | Max 20 in-flight Shipping calls | Workers, connections, RAM, downstream capacity |
| **Queue limit** | Requests **waiting for a slot** | Max 30 queued requests | Prevents unbounded queues and deadline exhaustion |
| **Timeout/deadline** | Duration for one task/call | 1.5 seconds per downstream call | Bounds resource hold duration |
| **Circuit breaker** | Should the path to dependency stay open? | Trips when failure rate is high | Cuts futile calls to failing dependencies |
| **Bulkhead** | How much resource scope a workload may take | Separate compartments for Shipping and Payment | Isolates faults, preserves capacity for other groups |

A client sending only **20 requests/second** — well under a 100 req/s rate limit — can still drive concurrency high if each request takes 5 seconds. Thus **rate limits do not replace concurrency limits**.

### 7.3. Little's Law Explains the Load–Latency Relationship

In a relatively stable system, Little's Law applies as a reference:

\[
L = \lambda W
\]

Where:

- `L` is the average number of tasks inside the system.
- `\lambda` is the average completion/arrival rate in steady state.
- `W` is the average time a task spends in the system.

With **80 calls/second** and average processing time **0.25 seconds**, average concurrent calls in scope are roughly:

\[
L = 80 \times 0.25 = 20
\]

If latency rises to **2 seconds** while throughput completes at the same rate in steady state, average concurrent tasks can reach:

\[
L = 80 \times 2 = 160
\]

This is a **relational model**, not an exact prediction once a system is overloaded. Once timeouts, rejections, backlogs, or throughput drops occur, assumptions and metrics must be re-measured. It explains why **a slow dependency inflates in-flight requests even when incoming request rates stay flat**.

### 7.4. Setting Limits Too Low or Too High Both Have Costs

- **Too low:** valid requests get blocked or delayed while spare capacity sits unused.
- **Too high:** slowdowns consume excessive connections, threads, and memory before protections engage.
- **Queue too long:** rejection rate looks low, yet latency skyrockets and clients time out before processing begins.
- **Fixed ceiling ignoring operation cost:** a cache read and a label-purchase command have different costs; identical slots may misrepresent real load.

Appropriate limits must be **measured and tuned** to traffic, latency, resource budgets, and service levels; no single default like "20" or "100" fits every API.

## 8. Backpressure and Bounded Queues: Early Rejection Beats Infinite Waiting

Suppose the Shipping compartment has 20 slots, 10 queued requests, and 500 new requests arrive. Without queue limits, requests queue deeply, consume memory, and reach execution after clients have already left.

**Backpressure** forces work producers to adjust pace when receivers lack capacity to keep up. Manifestations include:

- Rejecting new requests early with clear overload errors.
- Reducing admitted requests / downstream dispatches.
- Pausing reads or limiting prefetch in workers/streams.
- Client-side throttling driven by quotas, retry advice, and wait times.
- Offloading suitable work to **bounded queues** with contracted status reporting.

### 8.1. Adding Queues Does Not Automatically Increase Reliability

If a request has a **3-second** total deadline and waited **2.8 seconds** for a slot, only **0.2 seconds** remain for connecting, processing, and returning the response. Sending it downstream likely wastes resources.

The system should check **remaining deadline**, queue wait time, and practical utility before admitting another request. A short, bounded queue with early rejection delivers far more **predictable latency** than an unbounded queue.

### 8.2. Admission Control and Accurate Responses

Admission control decides **whether a request enters the processing zone** based on capacity and policy. If rejected, the response should accurately reflect why:

- Caller exceeded its own policy quota: `429 Too Many Requests` may fit.
- Service is temporarily unable to serve due to system or dependency overload: `503 Service Unavailable` may fit.
- Durably accepted for asynchronous processing: `202 Accepted` may fit **only with durable job persistence and tracking**, never merely to hide lack of capacity.

**Never return `202` when the server actually drops the request after intake.** Issuing `202` obligates the API to clearly define status tracking, terminal failures, job retention, and consumer polling.

## 9. Timeouts, Retries, and Deadlines Must Coordinate with All Three Mechanisms

### 9.1. Timeouts Bound One Call; Deadlines Bound the Whole Journey

Suppose a client gives Orders API at most **3 seconds** to reply. Orders API must budget time across:

```text
Read order from DB
+ Look up Payment
+ (if needed) Look up Shipping
+ Process results / serialize
+ Transmit response over network
```

Never grant **3 seconds per dependency plus 3 seconds per retry**, because total duration can multiply far beyond the parent request's goal.

A **total deadline** stops child calls from wasting resources once results are no longer useful. Connect timeouts, read timeouts, and overall deadlines differ; know which part of the call path each protects.

### 9.2. Retries Are Not a Cure-All

When Shipping API fails transiently, retrying helps if the glitch is brief. Yet unbounded retries easily cause:

- Extra requests hitting a struggling dependency.
- More waiting requests filling up bulkheads.
- Higher failure rates keeping breakers Open longer.
- Retry storms when many clients share identical wait intervals.

Retries should include:

1. **Attempt caps or retry budgets.**
2. **Overall deadlines**; never retry when insufficient time remains.
3. **Backoff and jitter** to avoid synchronized spikes.
4. **Error classification**: never auto-retry validation/auth errors as if transient.
5. **Operation safety checks**: GET differs from POST creating payments or shipping labels.
6. **Curbing multi-layer retries**: if gateway, SDK, and service each retry 3 times, call counts multiply dramatically.

For example, a client calls Orders API, which calls Shipping API. If both client and Orders API retry up to 3 times without coordination, one intent can trigger **up to 9 Shipping calls**, excluding other layers. This illustration assumes each layer runs all 3 attempts without early termination.

### 9.3. How Do Circuit Breakers and Retries Interact?

A logical arrangement:

```mermaid
flowchart TD
    A["Orders request, has deadline"] --> B["Select retry policy"]
    B --> C["Circuit breaker permits call?"]
    C -->|Open| X["Fail fast / fallback per contract"]
    C -->|Closed or Half-open probe| D["Acquire bulkhead / concurrency slot"]
    D -->|No slot within limit| Y["Controlled overload"]
    D -->|Acquired| E["Call Shipping with timeout"]
    E -->|Success| F["Return result"]
    E -->|Failure| G{"Budget left and retry safe?"}
    G -->|Yes| H["Backoff with jitter"]
    H --> C
    G -->|No| X
```

The diagram stresses that **every retry must pass through protective policies again**. Exact wrapper ordering varies by library and breaker metric definitions: if retry sits **inside** the breaker, the breaker observes the **final outcome of the whole retry chain**; if **outside**, it sees each attempt. Explicitly design and test **which call unit the breaker counts**.

### 9.4. Retrying Writes Must Account for Uncertain Outcomes

A request:

```http
POST /v1/shipments HTTP/1.1
Host: logistics.example.test
Authorization: Bearer <access-token>
Content-Type: application/json
Idempotency-Key: create-shipment-ORD-5831-01

{"orderId":"ORD-5831","carrierId":"CAR-17"}
```

may have succeeded in Shipping API before the connection timed out. Orders API sees a timeout and later the circuit breaker trips Open. Neither the circuit breaker, bulkhead, nor concurrency limit **automatically knows whether the POST committed**. If Orders API retries once the breaker closes, it must **preserve the same idempotency key** for the same intent if the dependency supports deduplication, or reconcile status before sending again.

**An Open circuit breaker only blocks new calls; it does not cancel or roll back calls already accepted beforehand.**

## 10. How Do the Three Mechanisms Combine in a Real Incident?

### 10.1. Before the Incident

Orders API receives 80 requests/second, of which 25/second require Shipping. Shipping responds quickly; actual concurrency in the Shipping compartment stays below its ceiling. Circuit breaker is **Closed**.

### 10.2. During the Incident

Shipping API slows sharply and many calls time out. Initially, Shipping slots fill rapidly. Once the concurrency limit hits its ceiling:

- Additional requests needing Shipping get rejected early or enter a short bounded queue.
- Features not depending on Shipping **remain operational** thanks to the bulkhead, provided remaining resources are properly isolated.
- The circuit breaker gathers signals from admitted calls and trips **Open** upon crossing its threshold.

Orders API can keep serving order-status read requests. For requests requiring Shipping confirmation before completion, the service returns a structured temporary error instead of fabricating a fake "success."

### 10.3. During Recovery

After the Open window, the breaker allows a few **Half-open probes**. Concurrency limits still cap active probes; bulkheads ensure test calls do not exhaust other groups' resources.

Once Shipping stabilizes, the breaker closes. Yet if tens of thousands of waiting clients all retry at once, the dependency can overload again. Thus **backoff, jitter, concurrency limits, and gradual traffic ramp-up** remain vital after the breaker closes.

### 10.4. Summary Table: "Who Does What?"

| Event | Circuit breaker | Bulkhead | Concurrency limit |
| --- | --- | --- | --- |
| Shipping API repeatedly times out | Trips Open to cut new calls | Keeps Shipping from starving Payment | Stops waiting Shipping requests from growing unbounded |
| One tenant submits too many reports | Not primary mechanism if reports do not fail a dependency | Isolates tenant/job resources | Caps simultaneously running reports |
| Dependency recovers slowly | Controlled Half-open probes | Other groups keep their resources | Bounds probes/recovery calls |
| Client sends 1,000 req/s while service stays fast | Breaker may stay Closed | Separates load groups if needed | Bounds in-flight, though rate limit/quota still needed |
| POST committed yet response timed out | Does not know business outcome | Does not know business outcome | Does not know business outcome |

The last row is critical: **availability mechanisms** do not replace **data idempotency, reconciliation, and consistency**.

## 11. Designing Fallbacks and Graceful Degradation Without Hiding Failures

When Shipping API is temporarily unavailable, Orders API does not always have to fail the entire request. If a customer only wants to see ordered items, delivery estimate may be secondary data.

### 11.1. Explicitly Declared Degradation Example

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{
  "orderId": "ORD-5831",
  "status": "CONFIRMED",
  "totalAmountMinor": 850000,
  "currency": "VND",
  "shippingEstimate": {
    "availability": "UNAVAILABLE",
    "estimatedDeliveryAt": null,
    "reasonCode": "SHIPPING_ESTIMATE_TEMPORARILY_UNAVAILABLE"
  }
}
```

The example contract permits **returning accurate core order data** with an explicit `UNAVAILABLE` state on secondary fields. In another API, the estimate might be mandatory and require failing the whole request. What decides is **the semantics promised to consumers**.

Never populate `estimatedDeliveryAt` with a plausible-looking default timestamp: users or downstream systems might schedule logistics off fabricated data.

### 11.2. Falling Back to Cached Data

If using previously cached delivery estimates, publish:

- **Data source:** cache vs. real-time.
- **Update timestamp:** e.g., `asOf` per RFC 3339.
- **Staleness bound:** under what conditions cache remains acceptable.
- **Authorization scope:** cached data must belong to the current order/tenant/user.
- **Business reliability:** reference display only, or safe for automated decisions?

Example:

```json
{
  "shippingEstimate": {
    "availability": "STALE",
    "estimatedDeliveryAt": "2026-11-29T10:00:00+07:00",
    "asOf": "2026-11-27T08:30:00Z"
  }
}
```

**Never use stale cached data for high-risk decisions** such as confirming payments, granting access, or verifying balances just because a dependency is slow. Fallbacks must match **business semantics**, not just keep dashboards "green."

### 11.3. Fallbacks Must Not Turn a Write into a Fake Success

If `POST /v1/payments` must execute a real transaction when Payment API is down, the server cannot return `201 Payment Created` with a fabricated payload. Reject with `503` or accept for later processing with `202` **only when a durable queue, status tracking, and published guarantees exist**.

Do not equate "the page rendered" with "the business operation succeeded."

## 12. From Internal Mechanisms to HTTP Error Contracts

External clients usually **do not need to know whether a breaker is Open or Half-open**, but they need to know why the request failed and what to do next.

### 12.1. Distinguishing 429, 503, 504, and 502

| HTTP status | Typically appropriate situation | What clients must not infer |
| --- | --- | --- |
| `429 Too Many Requests` | Consumer exceeded published rate/quota policy | Server is definitely broken |
| `503 Service Unavailable` | Service temporarily unavailable due to overload, maintenance, or unavailable required dependency | Prior write commands definitely did not execute |
| `504 Gateway Timeout` | Gateway/proxy component did not get timely upstream response | Upstream definitely rolled back |
| `502 Bad Gateway` | Gateway/proxy received HTTP-invalid response from upstream | All business validation errors are 502 |
| `500 Internal Server Error` | Server hit unexpected condition | All 500s should retry infinitely |
| `202 Accepted` | Server accepted request for later processing per contract | Business outcome already succeeded |

A backend API can choose `503` when its breaker is open and a required dependency is unreachable. If the server itself acts as a gateway/proxy and upstream times out, `504` can fit. **Never emit `429` just because a circuit breaker is Open** if the caller did not breach its own quota.

### 12.2. Illustrative Temporary Error Response

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 10
Cache-Control: no-store
X-Request-Id: req-7731

{
  "type": "https://api.example.test/problems/temporary-unavailable",
  "title": "Service temporarily unavailable",
  "status": 503,
  "code": "DEPENDENCY_TEMPORARILY_UNAVAILABLE",
  "detail": "This feature is temporarily unable to complete. Please retry per guidance.",
  "requestId": "req-7731"
}
```

The example contract uses **Problem Details** with extension fields `code` and `requestId`. `Retry-After: 10` advises **waiting a period**, not proof the dependency will recover in exactly 10 seconds or that retrying a write is safe.

Never return:

```json
{
  "internalHost": "shipping-db.internal",
  "breakerState": "OPEN",
  "stackTrace": "..."
}
```

in a public response just to aid debugging. Keep operational internals in access-controlled logs/metrics.

### 12.3. When Concurrency Limits Reject Early

If Orders API runs out of slots in the Shipping compartment, `503` fits per contract if it is temporary capacity exhaustion. If it is **the client's own quota**, `429` fits. Responses should include a machine-readable code so clients can differentiate:

```json
{
  "type": "https://api.example.test/problems/temporary-overload",
  "title": "Service temporarily overloaded",
  "status": 503,
  "code": "CAPACITY_TEMPORARILY_EXCEEDED",
  "detail": "Unable to serve request due to temporary capacity limits."
}
```

**Providers do not need to publish exact worker/slot counts**, as those are mutable implementation details. Contracts should state **stable semantics**: temporarily unavailable, under what conditions retries are allowed, request ID, and how to reconcile writes.

## 13. Data Safety During Fail-Fast, Timeouts, and Retries

### 13.1. Circuit Breakers Do Not Perform Rollbacks

Suppose Orders API sends a **create shipping label** request. Shipping API may have purchased the label while the response was lost. Orders API sees a timeout and the circuit breaker trips Open.

Separate the two sides:

| Observer | What is known |
| --- | --- |
| **Orders API** | Call to Shipping did not return a reliable result before deadline |
| **Shipping API** | May or may not have committed purchasing the label |

An Open breaker affects only **subsequent calls** passing through it. It does not delete already-created labels, replace **idempotency keys**, or restore a transaction already committed in another system.

### 13.2. Preserve the Same Intent When Retrying Side-Effecting Operations

If Shipping API publishes `Idempotency-Key` for label creation, Orders API should store a stable key for **that specific label-purchase intent**, keeping the same payload and key across allowed retries.

On `503` or an unclear timeout outcome, the client can:

1. Look up the operation/resource by business identifier if the API supports it.
2. Perform bounded retries with **the same key** if downstream guarantees deduplication.
3. Stop and reconcile if safe information is lacking.

**Generating a new key to "escape a breaker" or retry an ambiguous payment can create duplicate transactions.** Good concurrency limits and circuit breakers still require data consistency strategies alongside them.

### 13.3. Never Use Fallbacks for Access Control

If the dependency responsible for tenant authorization is unavailable, Orders API **must not allow by default** merely because "the circuit breaker is Open." Some public/cached data may still be served under verified policies; yet for sensitive authorization checks lacking basis, the safe rule is **deny outside verified policy**.

Bulkheads, timeouts, and fallbacks do not replace authentication, object-level authorization, or protecting personal data in caches.

## 14. Choosing Protection Scope: Route, Dependency, or Tenant?

### 14.1. Never Put All Operations Behind One Single Breaker

Poor fit:

```text
globalBreaker: shared across all Orders, Payments, and Shipping calls.
```

A Shipping API failure can trip the breaker Open and **block a healthy Payment API**, even though they do not share a failure domain. Instead, use dedicated breakers for call paths with genuinely shared failure modes.

### 14.2. Avoid Creating Tiny Fixed Pools for Every Tenant

If a small tenant spikes, dedicated limits can protect other tenants. However, dedicating a fixed thread pool for **each of tens of thousands of tenants** costs more in overhead and complexity than it saves.

One design combines:

- **Service-wide limits** so host/cluster capacity is never exceeded.
- **Per-downstream limits** so one dependency cannot consume everything.
- **Per-tenant quotas/concurrency** where fairness must be guaranteed.
- **Bounded queues** and transparent priority policies.

When layering multiple limits, know **which layer rejected** for accurate error handling and metrics.

### 14.3. Background and Critical Features Have Different Priorities

For example, Notifications can slow down without breaking `GET /orders`, whereas Payment may be mandatory before confirming an order as paid. Never apply the same fallback to both groups.

| Dependency class | Example | Handling on temporary failure |
| --- | --- | --- |
| **Mandatory for business correctness** | Payment check before confirming completion | Reject/wait appropriately/reconcile; never fake success |
| **Optional, degradable** | Delivery estimate on order view page | Return `UNAVAILABLE` or cache with `asOf` |
| **Deferrable asynchronously** | Send email after order confirmation | Persist to durable outbox/job; process and retry later |
| **Observability-only** | Analytics/telemetry | Should not block business requests if policy allows |

Classifying dependencies during API design helps users understand what remains guaranteed during outages.

## 15. Observing and Tuning the Three Mechanisms

Never stop at "Circuit breaker enabled = system is safe." You must track how many requests get rejected, remaining wait durations, and impact on business success rates.

### 15.1. Useful Metrics

| Group | Signal to measure | Meaning |
| --- | --- | --- |
| Circuit breaker | Closed/Open/Half-open per dependency | Understand states and transition frequency |
| Circuit breaker | Counted failures, slow calls, sample count | Verify thresholds use proper data |
| Circuit breaker | Fail-fast rejections, probe successes/failures | Measure impact and recovery |
| Bulkhead | Used slots per compartment | Spot saturating compartments |
| Bulkhead | Rejected requests and reasons | Detect poorly balanced capacity allocation |
| Concurrency | In-flight, limits, and queued counts | Spot slot/queue exhaustion |
| Latency | p50/p95/p99 per operation/dependency | Measure tail latency instead of averages |
| Timeout/retry | Retry count, backoff, deadline exceeded | Catch retry amplification |
| Business | Order view success rate, labels created, reconciled transactions | Ensure the system stays genuinely useful |
| Infrastructure | CPU, memory, connection pools, thread pools | Verify logical limits match real resources |

**Never use raw resource IDs, idempotency keys, or URLs containing secrets as metric labels**, as that causes cardinality explosion and data leaks. Label by normalized dependency/operation name, environment, and controlled status groups.

### 15.2. Warning Signs to Watch

- Breaker stays Open continuously: dependency truly has a prolonged outage or thresholds/error classification are misconfigured.
- Breaker stays Closed despite heavy timeouts: failure signals are not being recorded properly or breaker scope is too diluted.
- Breaker flaps Open/Closed repeatedly: unstable probe/tuning settings, dependency recovering inconsistently.
- Bulkhead frequently full while CPU sits idle: limit may be too low or threads are blocked on network/DB; analyze before raising.
- Queue keeps lengthening: **capacity mismatch**; adding queue space only increases timeouts.
- 2xx rate stays high while `shippingEstimate.availability = UNAVAILABLE` spikes: service is degraded, yet looking only at HTTP statuses misses it.
- Clients retry in bursts after `Retry-After`: missing jitter, everyone waits until the exact same second.

### 15.3. Tune Through Controlled Testing

Tuning should rely on:

1. Normal load and burst load.
2. Dependency latency distributions.
3. DB capacity, connection pools, CPU, and downstream limits.
4. Instance counts and limit scope (local vs. global).
5. Latency targets, error budgets, and business priorities.
6. Behavior during scaling, partial dependency failure, and recovery.

Never copy the numbers in this lesson as default production config. Test in environments with **fault injection and postcondition checks**.

## 16. Typical Implementation Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Timeout only, no in-flight cap | Many slow calls still exhaust resources before timing out | Bounded concurrency/bulkhead |
| Rate limit only | Rising latency still accumulates many in-flight requests | Combine with concurrency limit |
| Breaker counts all 4xx as infra errors | Bad caller inputs trip the breaker Open | Classify errors per contract |
| One shared breaker for all dependencies | Shipping fault blocks Payment | Scope by failure domain |
| Half-open admits all requests at once | Recovering dependency immediately overloads again | Limit probes, ramp traffic gradually |
| Bulkhead splits pools yet shares one tiny DB pool | Fault still cascades at the DB layer | Identify true contention point |
| Unbounded queues | Memory grows, latency climbs, requests expire past deadline | Bounded queues, admission control |
| Forgetting to release permit on error/cancel | Compartment locks up and rejects forever | Cleanup/finally and task lifecycle handling |
| Every layer retries independently | Downstream call counts multiply | Retry budget, deadlines, clear ownership |
| Returning `429` whenever breaker is Open | Consumers misread as quota violation | Choose `503` for overload/dependency issues |
| Returning `200` with fake data/ambiguous `null` | Clients make wrong decisions | Meaningful fallbacks, `UNAVAILABLE`/`STALE` markers |
| Returning `202` without durable job persistence | Client thinks work is queued, yet work is lost | `202` only with operation contract and durable write |
| Treating POST timeout as uncommitted | Retries create duplicates | Idempotency/reconciliation |
| Fallback "allow all" when auth service fails | Unauthorized access/data leaks | Fail closed on sensitive policies |
| Unbounded per-tenant breakers/pools | Overly complex config and resource waste | Partition based on actual needs |

## 17. Testing Matrix for Circuit Breakers, Bulkheads, and Concurrency Limits

A thorough test observes **which requests reach the dependency, which are rejected, which resources remain free**, and **business side effects**, not just HTTP statuses.

| Code | Scenario | Expected |
| --- | --- | --- |
| CB01 | Healthy dependency, breaker Closed | Calls pass through, results accurate |
| CB02 | Errors meet window threshold | Breaker trips Open per policy |
| CB03 | Single error below minimum sample | Does not trip breaker prematurely |
| CB04 | Client sends invalid input yielding 400 | Not counted as infra failure if excluded by policy |
| CB05 | Dependency returns 200 very slowly | Slow-call metric/threshold triggers if enabled |
| CB06 | Breaker Open, new request arrives | Normal calls not sent to dependency |
| CB07 | Open duration expires | Only allowed probes pass in Half-open |
| CB08 | Half-open probe fails | Breaker returns Open per policy |
| CB09 | Enough probes succeed | Breaker closes without uncontrolled traffic burst |
| CB10 | Shipping breaker Open | Payment calls not blocked by Shipping breaker |
| BH01 | Shipping compartment full from timeouts | Payment/Orders DB requests still have promised capacity |
| BH02 | System has small shared connection pool | Tests confirm logical compartments actually protect the real bottleneck |
| BH03 | Tenant A spikes traffic | Tenant B retains minimum capacity per isolation policy |
| CC01 | Exactly 20 concurrent calls | Never exceeds published cap within scope |
| CC02 | 21st request arrives when full | Short wait or fail fast per policy |
| CC03 | Call completes successfully | Slot released |
| CC04 | Call times out, fails, or cancels | Slot released cleanly across lifecycle, no permit leak |
| CC05 | Queue hits ceiling | Does not grow unboundedly or exhaust RAM |
| CC06 | Multiple backend instances | Local/global limits match scope; no mistaken cluster-wide assumption |
| RT01 | Retries with backoff+jitter | No synchronized spike when dependency recovers |
| RT02 | Parent deadline nearly expired | Does not launch downstream call exceeding deadline |
| RT03 | Gateway, SDK, and service all retry | Total attempts bounded and observable |
| RT04 | Downstream POST committed before response timeout | No duplicate effect on retry when contract deduplicates |
| FB01 | Optional shipping estimate dependency fails | Degraded response shows clear `availability`, core data remains accurate |
| FB02 | Mandatory payment dependency fails on write | Does not return 2xx creating fake transaction |
| FB03 | Using stale cached data | Includes `asOf`/staleness rules and authorization checks |
| FB04 | Authorization service temporarily unavailable | Never grants access outside policy |
| ER01 | Caller exceeds own quota | `429`/metadata per contract |
| ER02 | Service temporarily overloaded | `503` or appropriate status, no fake empty result |
| ER03 | `Retry-After` present | Client honors timing without assuming POST retry is safe |
| ER04 | `202` response | Durable operation/job exists and status is queryable |

### 17.1. Gherkin Scenarios: Shipping API Slow Yet Payment Unblocked

```gherkin
Feature: Limiting downstream fault propagation

  Scenario: Circuit breaker opens when Shipping hits error threshold
    Given Shipping API repeatedly times out per threshold policy
    And Orders API uses a dedicated circuit breaker for Shipping
    When failed calls reach the threshold with sufficient sample size
    Then the Shipping breaker transitions to Open
    And new Shipping calls are rejected early per contract
    And no normal Shipping calls are sent through the breaker

  Scenario: Shipping compartment saturates
    Given the Shipping compartment is using all concurrent slots
    And the Payment compartment retains protected resources
    When a Payment lookup request not needing Shipping arrives
    Then the Payment request is still processed within its compartment capacity
    And excess Shipping requests wait briefly or reject per policy

  Scenario: Dependency begins recovering
    Given the Shipping breaker is Open
    When the recovery cooldown expires
    Then only bounded probes pass through Half-open
    And the breaker closes only when probe outcomes meet criteria

  Scenario: Retrying side-effecting operation creates no duplicate
    Given a label-purchase request may have committed in Shipping API
    And the initial response timed out
    When Orders API retries per the idempotency contract
    Then the purchase intent reuses the same idempotency key
    And two labels are never created for the same intent
```

### 17.2. Fault-Injection Testing

Beyond unit tests, intentionally simulate:

- Shipping API **responding slowly** without errors.
- Shipping API **dropping connections**, returning 503, or controlled timeouts.
- Faults isolated to **one region/endpoint/tenant**, not all paths.
- Saturated queues or tasks cancelled while holding slots.
- Partial dependency recovery, followed by renewed failures under load.
- A POST command **committed before response loss**.

The goal is **measuring fault-propagation boundaries**, not just verifying "the breaker changed color." Confirm healthy paths stay responsive, no data is fabricated, no side effects duplicate, and no queues/slots deadlock.

## 18. Scenario Exercise: Order Lookup API During a Sale Event

A platform receives heavy traffic:

```text
GET  /v1/orders/ORD-5831
GET  /v1/orders/ORD-5831/shipping-estimate
POST /v1/orders/ORD-5831/payments
POST /v1/orders/ORD-5831/notifications
```

During a flash sale, Shipping API latency jumps from 200 ms to 4 seconds; Payment API stays healthy; Notification API intermittently returns 503. Orders API has an overall resource limit and currently shares a worker pool across endpoints.

**Analysis questions:**

1. If Orders API keeps forwarding all requests to Shipping API, through which resources can the fault spill over to Payment?
2. Pick a reasonable placement for the **Shipping API circuit breaker**; why not share one breaker with Payment?
3. Propose **bulkhead** partitioning for Shipping, Payment, and Notification jobs; what might still remain a shared bottleneck?
4. With a Shipping concurrency limit of 20, what happens when the 21st request arrives? When is a brief wait appropriate vs. failing fast?
5. Using `L = \lambda W`, estimate in-flight calls at 50 calls/s and 0.2s latency, then at 4s latency assuming steady state. What risk does the result reveal?
6. When the Shipping breaker is Open, can `GET /orders/{id}` return `200` without delivery estimate? Which fields must be declared to avoid confusion?
7. If `POST /payments` executed yet the response timed out, do circuit breakers and retries alone prevent double-charging?
8. As Shipping API starts recovering, how many probes should Half-open allow and what data decides closing? What tests verify this?
9. If Notification is unavailable yet email is secondary, when can an outbox/queue be used while returning success for the primary order operation?
10. Since partner quota exhaustion and Orders API capacity exhaustion are distinct cases, why separate `429` and `503` responses?
11. Which metrics show the Shipping compartment is full, queues are backing up, and clients are retrying too aggressively?
12. For callbacks and cached data, how do you avoid serving another order's or tenant's data during a temporary dependency outage?

### 18.1. Suggested Solutions

**Q1–4:** With a shared pool, slow Shipping calls hold workers/connections and starve Payment. A dedicated breaker for Shipping cuts futile calls; bulkheads partition resources; concurrency caps bound in-flight Shipping calls. When full, use a bounded-wait queue or fail fast per SLA. Check remaining shared resources such as the DB pool or CPU.

**Q5:** At 50 calls/s and 0.2s, `L ≈ 10`. If still completing 50 calls/s at 4s latency in steady state, `L ≈ 200`; this illustrates why higher latency saturates pools. Under real overload, throughput and wait times shift so measure directly rather than applying mechanically.

**Q6–8:** Degraded responses are valid only when the contract permits. Ambiguous payment POSTs require idempotency/reconciliation; breakers do not roll back. Half-open probes must be few, timed out, and judged by error/slowness thresholds and observed capacity; no single probe count fits every workload.

**Q9–12:** Outbox/queues work only when durably persisted with reliable consumers. `429` signals caller quota; `503` signals lack of service capacity. Track breaker state, in-flight, queue wait, fail-fast counts, retries, latency, and business outcomes. Caches, fallbacks, and authorization must all enforce tenant and object boundaries.

## 19. Pre-Contract Checklist for Protective Mechanisms

1. **Map dependencies and request flows:** who calls whom, which routes are mandatory/optional, which produce side effects.
2. **Define failure domains:** scope breakers per dependency/operation; never lump everything into one breaker.
3. **Classify outcomes:** separate timeouts/5xx/slow calls from validation, auth, and business errors.
4. **Design Closed/Open/Half-open:** window, minimum samples, thresholds, cooldown, and bounded probes.
5. **Isolate real resources:** partition bulkheads by dependency/job/tenant with clear resource and priority rules.
6. **Set concurrency limits:** state instance vs. cluster scope, constrained resource, and full behavior.
7. **Bound queues:** never wait infinitely; check remaining deadlines and admission control.
8. **Coordinate timeouts/retries:** end-to-end deadlines, backoff+jitter, retry budgets, prevent multi-layer attempt multiplication.
9. **Separate side-effecting methods:** timeouts do not prove rollback; apply idempotency and reconciliation when needed.
10. **Publish valid fallbacks:** secondary data may be `UNAVAILABLE`/`STALE`; never fabricate business success.
11. **Preserve HTTP semantics:** `429` for quotas, `503` for temporary unavailability, `502/504` when acting as gateway/proxy, `202` when durably accepted per contract.
12. **Never treat `Retry-After` as a recovery guarantee:** it is timing advice only; retries still require operation-safe semantics.
13. **Avoid leaking internals:** access-controlled logs/metrics, stable error codes and request IDs in responses, no hosts/stack traces/credentials.
14. **Enforce authorization during degradation:** never let caches/ETags/fallbacks bypass tenant or resource permissions.
15. **Test worst-case scenarios:** slow/down dependencies, recovery, failing probes, full queues, permit leaks, multi-instance, retry storms, lost POST responses.
16. **Verify postconditions:** check not just breaker state, but client latency, business completion rate, remaining resources, and absence of duplicate side effects.
17. **Maintain operational runbooks:** alerts, dashboards, owned tuning/config changes, rollbacks, and plans for stuck or overly sensitive breakers.

## 20. Summary

**Circuit breakers**, **bulkheads**, and **concurrency limits** are three ways to protect API **availability and stability** when a dependency slows down, fails, or faces traffic spikes. Circuit breakers curb continuing to call a degrading dependency across **Closed–Open–Half-open** states. Bulkheads isolate resource pools so faults in one group do not stall the entire system. Concurrency limits cap **in-flight** work; they differ from time-window rate limits and work alongside bounded queues, timeouts, and backpressure.

These three mechanisms are truly effective only when **designed together with API semantics**. Clients need to know when to expect `429` vs. `503`, what `Retry-After` means, when responses may degrade, and what to do if a write times out with an uncertain outcome. Providers must protect data permissions, side effects, retry limits, and recovery behavior rather than merely dropping a resilience library into code.

Once dependencies, resource boundaries, failure behaviors, and HTTP contracts are properly defined, integrated systems can **isolate faults, fail fast cleanly, and recover without load amplification**, while preserving business correctness and interoperability.
