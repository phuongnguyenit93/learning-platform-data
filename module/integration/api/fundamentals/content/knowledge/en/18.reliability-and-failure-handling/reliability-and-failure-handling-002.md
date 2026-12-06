# Allocating Deadlines Across a Chain of Dependent Calls

## 1. A Request That Is Fast at Each Service Can Still Be Slow or Fail End-to-End

In the **INTEGRATION_API_FUNDAMENTALS** module, an API is a **communication contract between systems**. When a request traverses multiple services, the contract covers not only endpoints, HTTP, payloads, and error codes; it also needs to describe **how much time each stage is allowed to consume** so the end-to-end call still has a chance of meeting the consumer's expectations.

Suppose a retail application calls the API:

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{
  "orderId":"ORD-81",
  "items":[{"sku":"BOOK-42","quantity":2}],
  "paymentMethodId":"PM-91"
}
~~~

Checkout Service must go through three dependencies:

~~~mermaid
flowchart LR
    C["Mobile / Web Client"] --> G["Gateway"]
    G --> O["Checkout Service"]
    O --> I["Inventory API"]
    I --> O
    O --> R["Risk API"]
    R --> O
    O --> P["Payment API"]
    P --> O
    O --> G
    G --> C
~~~

Each dependency may stay within its own timeout: Inventory at most 1.5 seconds, Risk 1.5 seconds, and Payment 1.5 seconds. However, if they run **sequentially**, waiting across the three calls can reach **4.5 seconds**, not yet counting authentication, queueing, serialization, network, business checks, and sending the response.

Meanwhile, the mobile client may only be willing to wait **2 seconds**. By the time Payment API starts running, the client has already closed the connection. The server may continue doing unnecessary work, and the final outcome becomes indeterminate for the client.

**Core point:** Do not grant a fresh full timeout at each layer as if the end-to-end clock had just been reset. Calls must all follow **one end-to-end deadline**, plus appropriate local limits.

### Learning Outcomes

After this lesson, learners can:

- Distinguish **deadline**, **timeout**, **latency target**, **SLO**, and business processing expiry.
- Calculate time budgets for **sequential chains**, **parallel fan-out**, retries, and queueing.
- **Propagate deadlines** across HTTP/gRPC without trusting values set by unauthorized callers.
- Choose a **per-hop timeout** within the remaining deadline and reserve time to return the response.
- Design **cancellation**, handling post-commit timeouts, idempotency, and indeterminate states.
- Combine **rate limits, circuit breakers, bulkheads, and fallbacks** to avoid amplifying incidents.
- Define API contracts, measure per-stage latency, and test near-deadline scenarios.

## 2. Deadline and Timeout Are Related Concepts, Not Identical Ones

### 2.1. A Deadline Is a Cutoff Point in Time

A **deadline** is the point in time at which an operation **should no longer keep occupying the time of a synchronous call**, or after which the result will no longer meet the caller's commitment.

For example:

~~~text
Request started: 10:00:00.000
Deadline:        10:00:02.000
Budget:          2000 ms
~~~

At 10:00:01.400, the entire path has only **600 ms** left, regardless of how many services the request has passed through.

### 2.2. A Timeout Is a Time Limit for Waiting on an Action

A **timeout** is the maximum duration allocated to one step or one waiting state. There can be:

- **Connection timeout:** waiting for a TCP/TLS connection to the target.
- **TLS handshake timeout:** waiting for the security handshake.
- **Response-header timeout:** waiting for the server to send headers.
- **Read/idle timeout:** receiving no data for a period.
- **Per-attempt timeout:** limiting a single request send attempt.
- **Whole-call timeout:** limiting an entire dependency call, covering multiple stages.
- **End-to-end request deadline:** limiting time for the entire synchronous workflow.

A configuration `readTimeout = 500ms` usually **does not mean the entire HTTP request will never exceed 500ms**; many libraries interpret read timeout as the gap with no data between reads. You must check the specific semantics of the client library.

### 2.3. An SLO/Latency Target Is Not a Per-Request Timer

| Concept | Example | Meaning |
| --- | --- | --- |
| **SLO** | 99% of checkout requests complete within 2 seconds | Statistical objective over a request population and observation window |
| **Latency target** | p95 under 1.2 seconds | Design/operational target |
| **Client deadline** | This request waits only until cutoff D | Concrete limit of a single operation |
| **Per-hop timeout** | Risk API at most 350 ms on this call | Local limit that must stay within the remaining budget |
| **Business expiry** | Hold inventory for up to 15 minutes | Expiry of business state, not an HTTP deadline |

Do not conflate a **2-second POST deadline** with a 15-minute inventory hold expiry. A business operation may continue processing asynchronously after the HTTP connection expires, but the API must return a **state identifier**, describe **how to track it**, and ensure appropriate deduplication.

## 3. End-to-End Budget: There Is Only One Clock Counting Down

For a sequential chain of N steps, the approximate latency is:

\[
T_{\mathrm{end\text{-}to\text{-}end}}
=T_{\mathrm{ingress}}+\sum_{i=1}^{N}T_i+
T_{\mathrm{egress}}+T_{\mathrm{overhead}}
\]

Where `T_i` is the **actual duration** of dependency i, not its configured maximum timeout.

Given a total deadline `D`, the condition to complete on time is:

\[
T_{\mathrm{end\text{-}to\text{-}end}}\leq D
\]

You should keep a **response reserve** and a **safety margin** so there is still time to serialize data, persist required state, return the response through the gateway, and absorb jitter.

### 3.1. Example of a 2,000 ms Budget

A checkout request has **2,000 ms** from when the gateway accepts it until the response must finish sending:

| Component | Allocation | Notes |
| --- | ---: | --- |
| Gateway + parse + authentication | 120 ms | Ingress cost |
| Internal business checks | 80 ms | State reads, validation |
| Inventory API | 500 ms | Max allocation for sequential branch |
| Risk API | 400 ms | Max allocation |
| Payment API | 550 ms | Max allocation |
| Serialize + send response | 200 ms | **Reserve not to be consumed by dependencies** |
| Slack for variance | 150 ms | Absorbs jitter |
| **Total** | **2,000 ms** | Do not re-grant budget at each hop |

With the allocations above, `120 + 80 + 500 + 400 + 550 + 200 + 150 = 2,000 ms`.

**Note:** This is a **design allocation**, not a server guarantee that every step will always finish within its allotted slice. If Inventory takes 700 ms instead of 500 ms, Payment cannot keep its original 550 ms plus unlimited slack; the budget must be **recalculated from the actual remaining time**.

### 3.2. Remaining Budget Formula

At time `now`:

\[
B_{\mathrm{remaining}}=
\max(0,\ D_{\mathrm{absolute}}-\mathrm{now})
\]

Within a single process, elapsed and remaining time measurements should rely on an appropriate **monotonic clock**. Deadline timestamps transmitted across the network must be handled carefully with respect to **clock skew**.

If you want to reserve `R` ms to finish the response and required cleanup:

\[
B_{\mathrm{usable}}=\max(0,\ B_{\mathrm{remaining}}-R)
\]

When `B_usable = 0`, **do not open another synchronous dependency call** just because the library's default timeout still has room.

## 4. Dynamic Allocation Instead of Hard-Locking the Entire Initial Budget

A common mistake: drawing up a budget table at design time and then still granting those exact timeouts after a request has already been abnormally slow.

### 4.1. How to Compute at Each Hop

At a dependency call step:

~~~text
remaining = requestDeadline - monotonicNow()
usable = remaining - responseReserve - mandatoryCleanupBudget

if usable <= 0:
    stopOrReturnDeadlineExceeded()

childTimeout = min(
    usable,
    dependencyPerAttemptCap,
    dependencyBusinessCap
)

callDependency(timeout=childTimeout)
~~~

This is **pseudocode**, where the internal deadline has already been converted into the same time domain as the monotonic clock in the current process. Depending on the library, DNS, connect, TLS, queueing, request upload, and response download must all be counted inside the **whole-call timeout**.

### 4.2. Earlier Step Is Faster: Keep or Reallocate the Surplus

Inventory is budgeted 500 ms but actually takes only 180 ms. More budget remains than expected. You can:

- Keep the Risk cap at 400 ms and Payment cap at 550 ms, using the surplus as a buffer.
- Give a more critical step extra time **if it still stays within the total deadline and local policy**.
- Return the response early rather than trying to spend the full 2 seconds.

**Having spare time does not mean raising every timeout to the maximum.** A per-dependency cap also protects the server from a hung dependency and helps preserve overall performance.

### 4.3. Earlier Step Is Slow: Narrow, Skip, or Switch Mode

Inventory takes 900 ms. If you continue giving Risk 400 ms and Payment 550 ms, you will very likely exceed the deadline. In that case you must:

1. Compute the actual remaining budget.
2. Check which steps are **mandatory** and which have a permitted fallback.
3. If there is no longer enough safe time for Payment, **do not start** an ambiguous synchronous financial operation.
4. You can return an error before performing side effects, or **accept an asynchronous job** according to the contract.

A deadline is a **constraint for making decisions**, not just a value used to set a socket timeout.

## 5. Propagating Deadlines Across Services

If Checkout Service calls Inventory Service, and Inventory in turn calls Stock Ledger, the initial deadline must flow through this chain in an agreed-upon way.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Checkout API
    participant I as Inventory API
    participant L as Stock Ledger
    C->>G: POST checkout (overall deadline)
    G->>O: Context with remaining deadline
    O->>I: Call inventory (child deadline <= parent)
    I->>L: Call ledger (child deadline <= inventory)
    L-->>I: Result within budget
    I-->>O: Reservation result
    O-->>G: Checkout result
    G-->>C: Response before parent deadline
~~~

### 5.1. Two Common Representations

**Absolute deadline:**

~~~text
deadlineAt = 2026-11-27T10:00:02.000Z
~~~

Advantage: hops can recognize the same cutoff point, and network transit time **does not automatically inflate the budget** if applied properly. Disadvantage: requires handling **clock skew** between hosts and the trustworthiness of a timestamp supplied by the caller.

**Remaining duration:**

~~~text
remainingTimeoutMs = 850
~~~

Advantage: no need to compare absolute wall-clocks between two hosts. Disadvantage: if each hop **does not subtract the queue/serialization/network time already spent**, the budget can be inadvertently refreshed.

Never pass `timeout=2000ms` at every layer just because the first request had a 2-second limit.

### 5.2. When Using HTTP

HTTP/1.1 and HTTP/2 **do not have a mandatory end-to-end deadline header understood uniformly by every API**. You can design an application header, for example:

~~~http
POST /internal/v1/inventory/reservations HTTP/1.1
Host: inventory.internal.example.com
X-Request-Deadline: 2026-11-27T10:00:02.000Z
X-Request-Id: REQ-81
Content-Type: application/json

{"orderId":"ORD-81","items":[{"sku":"BOOK-42","quantity":2}]}
~~~

**`X-Request-Deadline` is an example custom header**, not a universal HTTP standard. If used, you must publish:

- Timestamp/duration format and timezone.
- Precision, minimum/maximum values.
- Which hops generate/overwrite the header and which only read it.
- How missing, invalid, or already-expired headers are handled.
- How elapsed time is subtracted, rounding rules, and response reserve.
- Behavior when a request is queued before the application handler runs.
- How callers requesting a deadline beyond what the server allows are rejected.

If an organization uses a different name, what matters is **consistent semantics and enforcement**, not chasing compatibility by header name alone.

### 5.3. When Using gRPC

gRPC has a **deadline/timeout** model at the RPC layer. A caller can set a deadline; the framework/runtime can propagate the time limit via protocol metadata (such as the `grpc-timeout` mechanism), depending on language, middleware, and configuration.

Principles:

- A child RPC **must not exceed the parent deadline** if it is to respect the request context.
- When the deadline expires, the caller may receive `DEADLINE_EXCEEDED`.
- Cancelling an RPC or hitting a client deadline **does not guarantee the server rolled back all side effects**.
- Check whether the current library/framework **propagates context automatically** or requires calling a context-propagation API.
- Do not hand-craft gRPC headers as arbitrary strings when the framework already provides a deadline API.

**Interoperability must be tested across languages**: Java, Go, Node.js, or intermediary proxies may configure propagation differently.

## 6. Where Does Deadline Trust Come From?

A header sent directly by a public client must never have the authority to make the server wait indefinitely or exhaust resources.

### 6.1. The Server Must Cap Client-Requested Deadlines

One possible policy is:

~~~text
requested = parseClientTimeoutOrDefault()
effective = min(
    requested,
    publicApiMaxTimeout,
    tenantPolicyMaxTimeout,
    gatewayRemainingTime
)
~~~

If a client sends 30 minutes for an endpoint that only supports 2 seconds, the gateway can **clamp** it to 2 seconds or reject it per API rules. Do not forward 30 minutes straight down to the database.

### 6.2. Do Not Let Callers Spoof Internal System Deadlines

A trusted proxy can:

- Strip internal deadline headers sent by external callers.
- Create a **trusted deadline context** from configuration/API policy.
- Propagate that context to downstream services that have authenticated with one another.

This also applies to `X-Request-Id` and trace context: IDs can be useful for correlation, but **must not be treated as proof of access rights or time commitments** if the source is unverified.

### 6.3. Clock Skew Between Hosts

If service A and service B have wall-clocks skewed by 100 ms, an absolute deadline may be misinterpreted by B.

Ways to reduce risk:

- Synchronize system time using appropriate infrastructure mechanisms.
- Use a monotonic clock to measure elapsed time **within a single process**.
- When receiving a deadline over the network, compute remaining time once and bind it to an internal monotonic deadline.
- Apply a safety margin rather than assuming host wall-clocks match identically.
- For protocols that transmit duration with proper compensation, prefer built-in mechanisms instead of re-implementing your own.

Never serialize a **host A monotonic timestamp** directly and compare it against host B's monotonic timestamp: monotonic clocks on two machines **do not share a common epoch**.

## 7. Queueing, Thread Pools, and Network All Consume Budget

Many systems only start counting timeout when the handler **calls the HTTP client**, ignoring the time the request already spent sitting in queues beforehand.

For example:

~~~text
End-to-end deadline: 1200 ms
Gateway queue:        250 ms
Authentication:        80 ms
Worker queue:         170 ms
Business logic:        70 ms
--------------------------------
Already spent:        570 ms
Remaining only:       630 ms
~~~

If the handler still calls downstream with a 1,200 ms timeout, the budget has been **stretched** beyond the caller's intent.

### 7.1. Places Easily Overlooked

| Stage | Common Slowdown Mechanism | Where to Measure? |
| --- | --- | --- |
| Gateway queue | Ingress/connection pool overload | Queue wait time |
| AuthN/AuthZ | Identity provider/cache policy | Auth duration |
| Thread pool | Worker saturation | Scheduling delay |
| Connection pool | No idle connection available | Pool acquisition wait |
| DNS/TCP/TLS | Resolve, connect, handshake | Connect/handshake durations |
| Upload body | Large request or slow network | Body receive duration |
| Serialization | JSON/protobuf encode/decode | Serialize/parse duration |
| Downstream queue | Dependency received request but waits to process | Server-side queue metric |
| Response transport | Bandwidth, flow control, slow reader | Response write duration |

**Deadlines must cover every step that can make the client wait**, not just the time code runs inside the handler.

### 7.2. Connection Pool Wait Time Must Be Included

For example, a client has a pool of at most 50 connections to Payment API. When all 50 connections are busy, the 51st call may wait in the pool queue.

If the per-call timeout only starts **after acquiring a connection**, the request can miss its deadline before TCP send even begins. Ensure the **whole-call context** covers **pool wait**, not just socket read.

### 7.3. Deadline-Aware Admission Control

When an incoming request already has too little deadline left to execute a mandatory step, the server can **reject early** or switch to an appropriate mode instead of placing it in a queue where it is guaranteed to time out.

~~~text
if remainingBudget < minimumViableTimeForCriticalPath:
    rejectEarlyOrSwitchToAsync()
~~~

`minimumViableTimeForCriticalPath` is not a hard guarantee; it is a design threshold based on empirical metrics, business constraints, and latency distribution.

## 8. Sequential Chains: Sum the Time of Steps on the Critical Path

If steps truly depend on one another:

~~~text
Inventory -> Risk -> Payment -> Commit -> Response
~~~

then Payment cannot run before Risk's result is available if business rules require that order.

Approximate critical path latency:

\[
T_{\mathrm{critical}}=
T_{\mathrm{Inventory}}+
T_{\mathrm{Risk}}+
T_{\mathrm{Payment}}+
T_{\mathrm{Commit}}
\]

and ingress/egress overhead must still be added.

### 8.1. Successful Timeline Example

The request deadline is **2,000 ms**, measured relative to when the gateway receives it:

~~~text
0 ms        request received
120 ms      gateway + authentication done
200 ms      validation done
380 ms      Inventory done (180 ms)
610 ms      Risk done (230 ms)
990 ms      Payment done (380 ms)
1110 ms     commit + response sent
2000 ms     deadline
~~~

The request completes at 1,110 ms, leaving **890 ms of unused slack**. There is no need to wait near the deadline to use up the entire budget.

### 8.2. Slow Dependency Example

~~~text
0 ms        request received
200 ms      internal work done
1050 ms     Inventory done (850 ms)
1450 ms     Risk done (400 ms)
?           Payment needs roughly 550 ms
2000 ms     deadline
~~~

At 1,450 ms, only 550 ms remain. If **200 ms are reserved for commit/response**, Payment has only **350 ms usable**, not 550 ms. If Payment does not support completing reliably within that budget, starting it may cause a timeout **after money has already been charged**.

Business-dependent options:

- Reject **before calling Payment** because there is insufficient budget for a step that cannot be safely cancelled.
- Return **202 Accepted** for a durably persisted asynchronous operation, if the API supports it.
- Execute a degraded mode **only when business rules allow it**.

Do not assume payment will always finish in 350 ms just because the average is 300 ms; **tail latency** is what usually drives near-deadline failures.

## 9. Parallel Fan-Out: Time Depends on the Slowest Branch

Not all steps need to be sequential. Suppose Checkout Service can query:

- Inventory to check stock.
- Promotions to compute discounts.
- Customer Profile to fetch the address.

If the three calls are independent and run in parallel:

~~~mermaid
flowchart TD
    A["Checkout Service"] --> B["Inventory API"]
    A --> C["Promotions API"]
    A --> D["Customer Profile API"]
    B --> E["Join results"]
    C --> E
    D --> E
    E --> F["Payment API"]
    F --> G["Response"]
~~~

The latency of a fan-out requiring **all branches** is approximately:

\[
T_{\mathrm{fanout}}=
\max(T_{\mathrm{Inventory}}, T_{\mathrm{Promotions}},
T_{\mathrm{CustomerProfile}})
+T_{\mathrm{join}}
\]

It is not the sum of the parallel branches' durations, though total **system resource consumption** still increases because all three branches execute.

### 9.1. Budget for Fan-Out

Suppose 900 ms remain before Payment must start, reserving 150 ms for join processing:

~~~text
Fan-out window: 750 ms
Inventory cap: 500 ms
Promotions cap: 450 ms
Customer Profile cap: 350 ms
Join reserve: 150 ms
~~~

The caps do not add up to 1,300 ms to compare against the 750 ms window, because the branches **run in parallel**. Still, **each branch** must not exceed the shared deadline; the join must know when to **stop waiting for the last branch**.

### 9.2. All-of, Any-of, Quorum, and Fallback

| Wait Mode | Semantics | When Deadline Is Nearly Exhausted |
| --- | --- | --- |
| **All-of** | Needs every result | Cancel/stop waiting for unfinished branches; return error or go async |
| **Any-of** | One suitable result suffices | Can finish early and cancel redundant work |
| **Quorum** | Needs a count/ratio of results | Use only when business rules and data model support it |
| **Best-effort enrichment** | Optional supplemental fields | Can be omitted from the response if contract allows |
| **Required authorization/risk** | Mandatory control | Must never be skipped just to meet a deadline |

**Never skip security, balance, limit, or safety policy checks just because a dependency is slow.** Fallbacks must be evaluated by **business semantics**, not by performance alone.

### 9.3. Fan-Out Increases Tail Latency Risk

Even if each dependency meets its deadline with 99% probability, a request needing **all ten independent dependencies** to succeed together has an approximate probability of:

\[
0.99^{10}\approx 0.9044=90.44\%
\]

This is an **illustration under an independence assumption**, not a real-world forecast; failures may be correlated due to shared network/clusters. The takeaway: the more mandatory branches, the higher the chance of hitting **one slow branch**.

Designs should consider reducing round trips, batching queries, appropriate caching, precomputation, or replacing synchronous flows with async when dependencies grow too complex.

## 10. Each Dependency Needs Its Own Cap While Staying Within the Parent Deadline

An end-to-end deadline does not mean every dependency is entitled to consume the entire remaining time.

### 10.1. Two Simultaneous Constraints

For dependency `i`:

\[
T_{i,\mathrm{allowed}}=
\min(T_{i,\mathrm{localCap}},
B_{\mathrm{remaining}}-R_{\mathrm{required}})
\]

where:

- `T_i,localCap`: the dependency's own timeout policy, potentially informed by latency/error budgets.
- `B_remaining`: the parent request's budget at the moment of the call.
- `R_required`: reserved time for the remaining mandatory steps and the response.

If the right-hand expression is **non-positive**, never call the dependency with timeout 0 and let the library interpret it as **infinite**. Many HTTP libraries treat `timeout=0` as "no timeout"; you must understand the exact semantics.

### 10.2. Allocation Does Not Have to Be Equal

A Risk API call has a p99 of 280 ms and Payment API has a p99 of 650 ms. Splitting 500 ms evenly between them does not reflect reality.

Allocation should consider:

- **Actual latency** by percentile and request type.
- **Business criticality** of the result.
- **Cache/fallback capability**.
- **Side effects on timeout**.
- **Retry cost and concurrency limits**.
- **Remaining time** after prior steps.

Do not take a single p99 number measured in staging and assume production will always stay at that level.

### 10.3. Reserving Response Time Is Not Just a Token Few Milliseconds

Returning a response may require:

- Serializing a large JSON payload.
- Sending through a gateway with extra filters or logging.
- Signing the response or applying compression.
- Waiting on a slow client network or flow control.
- Persisting the operation result durably before sending confirmation.

The reserve should be based on measurements of the real path. A small internal response and a multi-MB file export **do not need the same reserve**.

## 11. Retries Sit Inside the Deadline; They Must Not Reset End-to-End Time

A dependency call may fail transiently and the client wants to retry. However, retries consume:

\[
T_{\mathrm{retryTotal}}
=\sum T_{\mathrm{attempt}_i}
+\sum T_{\mathrm{backoff}_i}
+T_{\mathrm{processingOverhead}}
\]

This total must fit within the **remaining budget** allocated to the dependency and parent request.

### 11.1. Wrong Example: Every Retry Gets a Full Timeout

~~~text
Parent deadline remaining: 800 ms

Attempt 1: timeout 700 ms
Backoff:           200 ms
Attempt 2: timeout 700 ms
-------------------------
Maximum: 1600 ms -> exceeds parent budget
~~~

If the retry library does not receive the parent deadline, it can keep working **after the caller has already given up**.

### 11.2. Viable Retry Allocation Example

Suppose at most **900 ms** is allocated to a dependency with two attempts:

~~~text
Attempt 1 cap:          400 ms
Max backoff:            100 ms
Attempt 2 cap:          300 ms
Overhead + slack:       100 ms
--------------------------------
Total allocation:       900 ms
~~~

If the first attempt succeeds in 150 ms, **do not retry**. If attempt 1 times out at 400 ms, backoff takes 100 ms, and attempt 2 gets 300 ms, the call still has a chance to finish within 900 ms. Any actual elapsed time must be bounded by the **deadline**, not merely by the theoretical allocation table.

### 11.3. Retry Only Under the Right Conditions

Do not retry all errors identically:

| Case | Handling Approach |
| --- | --- |
| Connection fails before sending request | May retry if budget remains and policy permits |
| 429 or 503 with `Retry-After` | Retry only if the suggested time still falls inside the deadline |
| 400/422 due to bad payload | Fix the request; do not retry the identical payload |
| 401/403 | Resolve authentication/authorization; do not retry endlessly |
| Payment creation POST times out after sending | Retry only per **idempotency contract** or look up the operation |
| Request already cancelled by parent deadline | Stop retrying; do not issue a new deadline yourself |
| Downstream reports unverified result | Reconcile; do not create a new intent |

### 11.4. Exponential Backoff with Jitter

~~~text
delay = min(maxBackoff, baseBackoff * 2^attempt) + jitter
~~~

This is an illustrative formula; **the final delay must not exceed the remaining deadline** after subtracting the minimum remaining processing time. Jitter helps reduce synchronized retries, but when the deadline is too short it is sometimes better to **skip retrying** rather than waiting for an interval that leaves insufficient time to finish the attempt.

### 11.5. Retry Storms When Multiple Layers Retry Together

Suppose:

~~~text
Gateway retries 3 times
Checkout Service retries 3 times
Payment Client retries 3 times
~~~

In the worst case, a single intent can trigger **27 attempts** at the final layer (`3×3×3`), not counting worker queues. Never let every hop retry independently without coordination.

Good designs usually place retries at **one or a few layers that have enough context to decide**, backed by retry budgets, deadline propagation, backpressure, and idempotency.

## 12. Per-Attempt Timeout, Whole-Call Timeout, and Socket Timeout

An HTTP client may have settings like:

~~~text
connectTimeout = 200 ms
readTimeout = 500 ms
retryAttempts = 3
retryBackoff = 100 ms
~~~

Yet these numbers **do not guarantee whole-call <= 500 ms**. Depending on the library:

- Connect timeout may apply per IP address/attempt.
- Read timeout is an idle interval between bytes that may reset whenever data arrives.
- DNS resolution may not be covered by the same timeout.
- Retries may restart all timeouts from scratch.
- Waiting to acquire a connection from the pool may not be counted.

There should be **one deadline context spanning the whole chain** alongside per-stage settings to prevent hanging at individual steps.

### 12.1. Streaming and Large Request Bodies

With a streaming response, each chunk may arrive before the idle timeout, while the entire stream lasts several minutes. That is not necessarily wrong if **the endpoint contract is streaming**, but you must not use an idle timeout as a total deadline when the caller needs completion within 5 seconds.

Distinguish:

- **Time to first byte/header**.
- **Idle interval**.
- **Total duration of the stream**.
- **Deadline to complete the business operation**.

A large file download API can have a different deadline from a checkout API and support **resume/range** instead of trying to inflate the checkout deadline.

### 12.2. Verify Library Semantics

When selecting an HTTP/gRPC client, verify with tests:

- Does the timeout start on enqueue or when sending the first byte?
- Can it cancel DNS, pool wait, TLS, read, and retries?
- Does it automatically propagate context to child calls?
- When the server returns a late response, can the client still receive it?
- On cancellation, is the underlying connection/stream released properly?

Do not rely solely on a config name like `timeoutMs` to infer its scope of enforcement.

## 13. Cancellation: An Expired Deadline Does Not Mean All Work Has Stopped

An expired parent deadline can trigger **cancellation** to child requests. However, cancellation is usually a **cooperative signal**, not an automatic transaction rollback.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Checkout Service
    participant P as Payment API
    participant D as Payment DB
    C->>O: POST checkout, 2s deadline
    O->>P: Create payment with child deadline
    P->>D: Commit payment
    D-->>P: Commit success
    Note over C,O: Client deadline expires
    C--xO: Client stops waiting / closes connection
    O--xP: Cancellation signal
    Note over P: Commit already happened, cannot auto-undo
    P-->>O: Result may arrive too late
~~~

### 13.1. What Can Cancellation Do?

- Stop waiting on a call that is no longer needed.
- Abort CPU or I/O work **that has not yet caused side effects** if the framework supports it.
- Release connections, goroutines, threads, memory, and semaphores.
- Prevent launching subsequent downstream steps when the result is no longer useful.
- Shed load during incidents instead of letting orphaned requests keep running.

### 13.2. What Does Cancellation Not Do by Default?

- It does not undo a committed transaction.
- It does not reliably cancel a payment instruction already received by a provider.
- It does not guarantee no event was published after the client gave up.
- It does not guarantee closing a socket will roll back the database.
- It does not turn a non-idempotent POST into something safe to retry.

### 13.3. Handling Resources That Must Not Be Abandoned Mid-Way

Sometimes even after the deadline has expired, the server still needs to perform **mandatory cleanup** such as releasing locks or persisting reconciliation state. Design it so that:

- Cleanup runs with a bounded timeout and appropriate scope.
- Unnecessary business processing chains **do not continue**.
- If there is durable asynchronous work, it has a clear **operation ID** and state.
- A client deadline is never used as an excuse to break database consistency or lose audit/outbox records.

If an operation cannot be safely stopped once started, **check the budget before starting it** or turn it into a separately managed operation.

## 14. A Timeout Does Not Determine the Business Outcome

The state of a request after a timeout can be:

| Timeout Stage | What the Server May Have Done | What Does the Client Know? |
| --- | --- | --- |
| Before the request reaches the server | No server-side effect yet | May not know for sure if the network stack does not report clearly |
| After server receipt but before validation | Likely no business change yet | Timeout alone does not prove no effect occurred |
| Inside an uncommitted transaction | May roll back or commit depending on timing | Must verify from an authoritative source |
| After commit, before response | **Side effect already occurred** | Client still only sees a timeout |
| After sending command to provider | Provider may have executed it | Needs idempotency/lookup/reconciliation |

### 14.1. Idempotency Is a Mandatory Part of Deadline Design for Critical Writes

Example:

~~~http
POST /v1/payment-operations HTTP/1.1
Host: payments.example.com
Content-Type: application/json
Idempotency-Key: pay-ORD-81-primary

{"orderId":"ORD-81","amountMinor":125000,"currency":"VND"}
~~~

When the deadline expires before a response arrives, the caller can **look up the operation by business ID or operation ID**, or retry **the same intent with the same key** within the supported window. Never generate a new key just because of a 504 error.

### 14.2. ETag/If-Match Solves a Different Problem

For PUT/PATCH resource updates, `If-Match` detects a **lost update** caused by two clients using a stale version. It **does not** confirm whether an earlier write request committed after a timeout.

For instance, retrying with the same `If-Match: "v7"` and receiving `412 Precondition Failed` could mean either:

- The first request itself committed and produced v8.
- Another actor modified the resource to v8.

Therefore, distinguish **concurrency control** from **operation idempotency/result lookup**.

## 15. Choosing the Right HTTP Status When Budget Runs Out

HTTP does not define a single status for every kind of application **deadline exceeded**. You must know **which component ran out of time** and **how far the request had been processed**.

| Status or Signal | Typical Context | What Must Not Be Inferred |
| --- | --- | --- |
| **408 Request Timeout** | Server did not receive a complete request within the allowed time | Not a generic code for every slow upstream operation |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from a required upstream | Does not prove upstream failed to commit |
| **503 Service Unavailable** | Server is temporarily overloaded or unable to serve, may reject early | Does not mean the earlier request had no effect |
| **429 Too Many Requests** | Caller exceeded quota/rate limit | Not purely a latency error |
| **202 Accepted** | Work has been **accepted for processing** under an async contract | Does not prove business completion |
| **409/412** | Business conflict or unsatisfied precondition | Not a general timeout mechanism |
| **Client disconnect** | Client stopped waiting / closed connection | Server may have committed or be committing |
| **gRPC DEADLINE_EXCEEDED** | RPC did not finish before deadline | Does not automatically roll back side effects |
| **gRPC CANCELLED** | RPC cancelled by context | Does not prove the server did not execute |

### 15.1. Distinguishing 504 and 408

If the Gateway waits for Checkout Service and does not receive a response within its configured limit, **504** may be appropriate. If the client sends request headers/body too slowly in partial chunks and the server refuses to wait longer, **408** may be appropriate.

Do not return **408 for every Payment API timeout** just because "time ran out"; the meaning of the code and the actor that timed out are different.

### 15.2. HTTP 499 Is Not a Standard Code

Some proxies, such as nginx, may log **499** to represent the client closing the connection before the server returns a response. This is a **non-standard log code rather than a general HTTP status**, so do not require every client or public API contract to support it as a public response.

For observability, distinguish:

~~~text
upstream_timeout
client_cancelled
deadline_exceeded
server_overloaded
downstream_failure
~~~

because the remediation for each group differs.

### 15.3. Problem Details for Deadline Errors

If the application can return a structured response **before the transport deadline actually expires**, it can provide a contract-defined error:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Retry-After: 2

{
  "type":"https://api.example.com/problems/insufficient-time-budget",
  "title":"Not enough time to complete synchronously",
  "status":503,
  "code":"INSUFFICIENT_TIME_BUDGET",
  "operationState":"not_started"
}
~~~

`code` and `operationState` are **API extension fields**, not required Problem Details fields. **503 is an illustrative choice** for when a service temporarily cannot process synchronously; another API may use another semantically appropriate error.

Only return `operationState:"not_started"` if the server **can verify no business side effect was launched**. If a provider has already been called and the outcome is unclear, never make that promise.

### 15.4. Retry-After Does Not Extend the Current Deadline

The `Retry-After: 2` header instructs the client when to attempt **a new request** if policy permits. It **does not add two seconds** onto an expired deadline. The client needs a new deadline for the new interaction, keeping **the same intent/idempotency key** if it is a safe retry.

## 16. Reject Early to Avoid Wasting Budget

A system can tell in advance that a request no longer has enough time:

~~~text
Remaining deadline:                  180 ms
Minimum viable payment step:         300 ms
Required response reserve:           100 ms
-------------------------------------------
Decision: do not start payment call
~~~

This is **deadline-aware admission control**. Even if payment occasionally finishes in 100 ms, policy may forbid risking an **irreversible-to-cancel operation** with too small a budget.

### 16.1. Reject Before Writing or After Writing?

| Current State | Appropriate Behavior |
| --- | --- |
| Not yet validated, not committed, no downstream command sent | Can fail fast without creating an operation |
| Operation persisted durably for background worker | Return operation ID / 202 / 201 per contract, if response can still be delivered |
| Payment command already sent, result unknown | Record `pending/unknown`, provide lookup/reconciliation |
| Business state already committed | Do not claim "not executed" just because the response is late |
| Only waiting on optional enrichment data | Can omit if response schema and business rules allow |

**Admission control must run before the side-effect boundary** if the goal is to reject with a "not executed" guarantee.

### 16.2. Queue Timeout and Overload

Under overload conditions:

~~~text
Arrivals > service capacity
    |
    v
Queue grows
    |
    v
Wait time consumes deadlines
    |
    v
Requests expire before processing
    |
    v
More retry traffic
~~~

The server should have:

- Limits on queue depth/queue wait.
- Deadline checks **at admission, on dequeue, and before each critical dependency**.
- Prioritization or workload isolation per policy, preventing one tenant from starving all workers.
- Early overload errors when safe processing capacity is exhausted.
- Rate limits and concurrency controls to curb retry amplification.

A request that has already waited 900 ms in a queue against a 1,000 ms deadline **must not be fed into a 2,000 ms payment call**.

## 17. Circuit Breakers, Bulkheads, and Fallbacks Protect the Budget

A timeout only bounds **one request**; it does not by itself stop **thousands of requests** from piling up waiting on a failing dependency.

### 17.1. Circuit Breaker

A **circuit breaker** can temporarily block calls to a severely failing dependency, avoiding tying up connections/threads on calls unlikely to succeed.

~~~text
Closed:    allow dependency calls, measure errors/latency
Open:      reject early for a bounded duration
Half-open: allow a few probes to evaluate recovery
~~~

Limitations:

- Breaker state can differ across instances.
- Probes may not reflect every operation type.
- A breaker does not replace idempotency or retry correctness.
- Fast rejection can **lower latency while increasing business failures** if no valid handling path exists.

### 17.2. Bulkhead and Concurrency Limits

If Payment API is slow, letting every request consume Checkout's entire thread pool will degrade read endpoints too.

A bulkhead can:

- Cap the number of in-flight calls to Payment.
- Separate connection pools or semaphores per dependency.
- Bound the queue for each group.
- Reject early when capacity is exceeded.

The benefit is **preserving availability** for the rest of the system instead of turning one dependency's outage into a system-wide outage.

### 17.3. Fallbacks Are Valid Only When Semantics Allow

Examples:

| Slow Dependency | Potentially Appropriate Fallback | Dangerous Fallback |
| --- | --- | --- |
| Recommendation | Omit product suggestions if field is optional | Automatically add items to the order |
| Currency display rate | Use a cached rate published as approximate | Use a stale rate to settle a payment requiring exact precision |
| Shipping ETA | Return `estimateUnavailable` | Guarantee on-time delivery without confirmation |
| Risk/Authorization | Place into review/pending per policy | Skip fraud or access-control checks |
| Payment provider | Return pending/operation status | Pretend payment succeeded to meet SLA |

**Never treat "fail open to meet the deadline" as a default reliability measure**, especially for security, payments, and compliance.

### 17.4. Hedged Requests Require Strict Conditions

**Hedging** sends a duplicate request to another replica when the first call is slow, taking whichever finishes first. It can improve tail latency for **read-only/idempotent operations** if infrastructure can bear the cost.

However:

- It increases load on the dependency.
- It can worsen overload if triggered at the wrong threshold.
- It is unsuitable for duplicating a **non-deduplicated payment command**.
- It requires cancellation, rate limits, and selecting only replicas/data that meet the required consistency level.

If hedging is used for writes, **idempotency must be guaranteed across replicas**, not just identical HTTP bodies.

## 18. Deadlines and Tail Latency: Design for the Distribution, Not Just the Mean

API latency is a distribution. Two dependencies with the same 100 ms average but very different p99 values can affect end-to-end requests dramatically differently.

### 18.1. Reading Percentiles Correctly

| Metric | Meaning |
| --- | --- |
| **p50** | Roughly 50% of observations do not exceed this value |
| **p95** | Roughly 95% of observations do not exceed this value |
| **p99** | Roughly 99% of observations do not exceed this value |
| **Timeout rate** | Fraction of requests/attempts exceeding the configured limit |
| **Queue wait p99** | Queueing delay at the tail |
| **End-to-end latency** | Actual time observed by client or measured by gateway, with clear boundaries |

Never optimize only p50 and assume a p99 deadline is guaranteed.

### 18.2. Do Not Simply Add Each Dependency's Percentile to Infer End-to-End Percentiles

For the chain:

~~~text
A -> B -> C
~~~

`p99(A) + p99(B) + p99(C)` **does not give the exact p99 of the sum**. Slowdowns may hit different requests or be correlated by shared load, database, or network.

To decide budgets you should:

1. Measure the actual **end-to-end latency distribution**.
2. Use tracing to see which components contribute to the critical path.
3. Examine **correlation** among dependencies.
4. Run load/chaos tests under realistic load and failure modes.
5. Tune caps and reserves from observed data rather than merely summing percentile numbers.

### 18.3. Latency Worsens When Timeouts Are Too Wide

If a client lets Payment hang for 15 seconds while the user waits only 2 seconds, a slow provider can tie up workers and connections long after the request loses value. As request volume grows, queues lengthen and push up latency for new requests.

This is the feedback spiral:

~~~mermaid
flowchart TD
    A["Slow dependency"] --> B["In-flight requests rise"]
    B --> C["Pools/threads fill up"]
    C --> D["Queue wait grows"]
    D --> E["Deadline expirations rise"]
    E --> F["Clients retry more"]
    F --> B
~~~

Deadline propagation, bulkheads, backpressure, and retry budgets help **break these amplification loops**.

## 19. Operational Observability: Measure Where the Budget Went

To improve deadlines, you must trace **time spent before, during, and after dependencies**.

### 19.1. Fields Worth Tracking

| Signal | Recording Guidance |
| --- | --- |
| Request ID / trace ID | Correlate hops; never use as access authorization |
| Operation ID | Distinguish attempts for the same intent |
| Deadline policy | `client-2s`, `internal-5s`, without raw credentials |
| Remaining budget at hop start | Show whether a service received the request too late |
| Local queue wait | Separate internal overload from dependency latency |
| Connection acquisition | Detect pool bottlenecks |
| Attempt count | Spot retry amplification |
| Child timeout and elapsed | Verify caps are applied properly |
| Cancellation reason | Parent expired, client cancelled, local timeout |
| Response reserve consumed | Spot slow serialization/egress |
| Downstream operation state | Committed, pending, unknown, failed per authoritative source |

### 19.2. An Illustrative Trace Timeline

~~~text
checkout.request                    0 - 2000 ms [deadline]
  ingress.parse_auth                0 -  120 ms
  checkout.validation             120 -  200 ms
  inventory.call                  200 -  520 ms
    pool.wait                     200 -  240 ms
    network+service               240 -  520 ms
  risk.call                       520 -  790 ms
  payment.call                    790 - 1430 ms
    connect                       790 -  840 ms
    provider                      840 - 1430 ms
  commit                          1430 - 1510 ms
  serialize+egress                1510 - 1650 ms
  observed completed             1650 ms
  unused budget                   350 ms
~~~

In this trace, **the client finishes after 1,650 ms**, not the sum of configured timeouts. Inspecting the trace reveals pool wait, connection setup, and where most of the budget went.

### 19.3. Avoid Logging Secrets in Traces

Do not record `Authorization`, API keys, session cookies, or sensitive payment payloads in span attributes. Recording controlled internal IDs and dependency-type labels suffices for most investigations.

High-cardinality fields such as `orderId` can live in access-controlled traces/logs with retention policies; do not put them indiscriminately into **metric labels**, which causes cardinality explosion.

### 19.4. Useful Metrics

- End-to-end latency p50/p95/p99 by operation.
- Deadline exceeded rate and client cancellation rate.
- Local queue wait p95/p99, in-flight count, connection-pool saturation.
- Downstream timeout rate **by dependency and attempt number**.
- Retry attempts per business operation.
- Remaining time when starting a critical dependency.
- Rate of requests rejected early for insufficient budget.
- Actual backoff duration relative to budget.
- Rate of operations requiring reconciliation after client timeout.
- Rate of responses delayed by serialization/egress.

Knowing only that "504s increased" is not enough: you need to tell whether the rise came from a **slow provider**, **gateway queueing**, **pool wait**, a **retry storm**, or **slow response delivery**.

## 20. Deadline Allocation Is Also a Security and Privacy Decision

A caller may try to set a huge timeout to tie up resources, or inject untrusted metadata into internal headers.

### 20.1. Limits Enforced by Gateway and Services

- Clamp deadlines by operation/tenant plan/privilege group.
- Never accept a far-future absolute deadline from an untrusted caller.
- Never let a negative or huge deadline turn into **no timeout** due to parsing bugs.
- Enforce queue limits and concurrent request quotas.
- Distinguish synchronous requests from already-accepted background jobs.
- Strip client-forged internal headers and build a trusted context instead.

### 20.2. Deadlines Must Never Replace Authorization

Even when only 50 ms remain on the parent deadline, a request must still be **authenticated and authorized** before sensitive actions. Never skip permission checks or risk policies to "save latency."

If there is not enough time to verify permissions, the safe choice is usually **not performing the mutation**, rather than letting it through and hoping to log it later.

### 20.3. Do Not Leak Internal Structure Through Deadline Metadata

Public responses do not need to expose individual service names or sensitive internal details like "risk DB timed out on specific tenant shard." Return a stable error code and a request/operation ID for investigation support. Detailed traces belong in systems with proper access control.

## 21. What Should an API Contract Describe About Time Limits?

A sufficiently clear API contract should answer:

1. **Default deadline** if the client sends no timing information.
2. **Minimum/maximum bounds**, and how the server handles out-of-range values.
3. **Measurement scope**: from when the gateway receives headers, receives the full body, or when the handler starts?
4. **How to send a deadline request** if the API allows callers to configure one.
5. **Behavior on expiration before side effects**.
6. **Behavior on expiration after the operation was accepted/committed**.
7. **Errors/statuses** the client may receive, noting that a timeout may mean **receiving no response at all**.
8. **Idempotency/retry rules** for operations with side effects.
9. **Operation status endpoint** if indeterminate outcomes must be resolved.
10. **Observability commitments**: internal timeouts, cancellation, and impact on background work.

### 21.1. Example Contract Table

| Item | Illustrative Rule |
| --- | --- |
| Endpoint | `POST /v1/checkout-operations` |
| Default mode | Synchronous within up to a 2-second window if budget suffices |
| Client budget | May send custom `X-Request-Timeout-Ms` |
| Max server budget | Clamped to at most 2,000 ms |
| Minimum admission budget | Do not start Payment if expected duration plus reserve is insufficient |
| Safety margin | Reserve budget for commit/serialization/response |
| Idempotency | Key required for payment creation |
| Async fallback | Only when a durable operation resource is created |
| Timeout before execution | Return contract error; record no business effect |
| Timeout after calling provider | Return status when possible; otherwise look up/reconcile via operation ID |
| Cancellation | Child calls receive cancel signal on parent expiry; rollback not guaranteed |

These numbers are **educational examples**, not production recommendations. `X-Request-Timeout-Ms` is a **custom header** that must be documented; do not assume every HTTP library reads it automatically.

### 21.2. Example Caller Requesting a Deadline

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Authorization: Bearer <redacted>
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01
X-Request-Timeout-Ms: 1800

{
  "orderId":"ORD-81",
  "paymentMethodId":"PM-91"
}
~~~

The gateway can:

1. Authenticate and check client policy.
2. Parse `1800` ms and clamp if needed.
3. Create a **deadline context starting at the published boundary**.
4. Pass the trusted context internally downstream.
5. Reject/cancel per deadline if the server has not finished.

If the client wants a **total send-and-receive limit** rather than just server processing time, the client still needs its own **local total timeout** covering connect, body upload, and response read.

### 21.3. A Timeout Configuration Is Not a Latency Promise

A rule saying "the server times out after 2 seconds" does not mean "every request always receives a response within 2 seconds"; network drops, crashes, and gateway failures can still happen. **SLOs** express service rates over an observation window, whereas a timeout is a **processing/waiting boundary**.

To avoid misunderstandings, documentation must separate **latency targets**, **processing limits**, and **business durability after the client stops waiting**.

## 22. Case Study: Checkout with a 2-Second Synchronous Deadline

### 22.1. Requirements

A Checkout API has:

- Client expects a synchronous result within roughly **2,000 ms**.
- Inventory is mandatory.
- Risk decision is mandatory.
- Payment has side effects and must not be retried under a new operation ID.
- Results can be retrieved via `GET /v1/checkout-operations/{operationId}`.
- Requests carry `Idempotency-Key` and the server stores a durable operation record.
- Every dependency receives a child deadline **not exceeding the parent deadline**.

### 22.2. Design Allocation

| Step | Allocation |
| --- | ---: |
| Gateway + Auth | 120 ms |
| Validation/internal logic | 80 ms |
| Inventory | 500 ms |
| Risk | 400 ms |
| Payment | 550 ms |
| Commit + response | 200 ms |
| Slack | 150 ms |
| **Total** | **2,000 ms** |

These values provide only a **starting point for setting caps**. Runtime must still compute the **remaining budget after each step**.

### 22.3. Flow A: Fast Success

~~~text
Request accepted     T+0
Auth/validation      T+200
Inventory done       T+380
Risk done            T+610
Payment confirmed    T+990
Commit/response done T+1110
Deadline             T+2000
~~~

The server can return `200 OK` or the endpoint's appropriate status once finished, including the operation/payment ID. There is no need to delay just to consume the remaining 890 ms.

### 22.4. Flow B: Insufficient Budget Before Calling Payment

~~~text
Request accepted   T+0
Auth/validation    T+200
Inventory done     T+1050
Risk done          T+1450
Deadline           T+2000
Available for Payment after 200ms reserve: 350ms
~~~

If policy states **Payment needs at least 450 ms to start safely**, the server must **not open a synchronous payment call**. It can:

- Reject before executing Payment, refunding/releasing the inventory reservation per rules.
- Persist a durable operation/job for a worker to continue, returning 202 if there is still time to send it and the API supports it.

If Inventory already held stock, you cannot claim **"the entire checkout had no side effects."** You must describe the reservation state and its release/expiration plan. A deadline does not erase actions already taken.

### 22.5. Flow C: Payment Committed but Response Lost

~~~text
Checkout -> Payment: create charge (idempotency K)
Payment -> PSP: charge using provider operation ref
PSP: committed
Payment -> Checkout: response lost
Checkout -> Client: timeout / connection closed
~~~

The checkout state is **unknown/pending reconciliation**, not definitely `payment_failed`. The server must:

- Record the operation ID and provider request ID.
- Query authoritative status from the PSP.
- Never retry creating a charge with a new key/reference.
- Update the operation and audit/outbox once verified.
- Allow the client to query via an authorized endpoint.

### 22.6. Flow D: Client Actively Closes the Connection

A mobile app moves to the background and cancels the request before the deadline. Checkout Service should:

1. Receive the cancellation signal if the platform supports it.
2. Stop **not-yet-started** steps that are no longer needed.
3. Cancel read-only child calls when appropriate.
4. Not automatically roll back already-committed business actions.
5. If an operation was already persisted for background execution, update its state according to policy.

**Client cancelled** is a distinct event from **server deadline exceeded**, so metrics and tracing must keep them separate.

## 23. Pseudocode: Propagating and Enforcing Deadlines

Architectural example at the Checkout layer:

~~~text
handleCheckout(httpRequest):
    caller = authenticate(httpRequest)
    authorize(caller, "checkout.create")
    validateRequest(httpRequest.body)

    effectiveBudget = clampRequestedBudget(
        httpRequest.customTimeout,
        defaultBudget,
        maxAllowedBudgetForCaller(caller)
    )

    # In practice, the deadline start point is established at the published
    # boundary, which may be earlier than when the handler runs.
    context = trustedDeadlineContext(httpRequest, effectiveBudget)

    operation = claimIdempotentOperation(
        caller, httpRequest.idempotencyKey, semanticFingerprint
    )
    if operation.alreadyExists:
        return returnExistingOperationOrStatus(operation)

    if not context.hasBudgetFor(validationAndResponseReserve):
        return rejectBeforeBusinessExecution()

    inventory = callInventory(
        deadline = context.childDeadline(inventoryCap, requiredRemainingBudget)
    )
    if inventory.failed:
        return handleInventoryFailure(operation)

    risk = callRisk(
        deadline = context.childDeadline(riskCap, requiredRemainingBudget)
    )
    if risk.failed:
        return handleRiskFailure(operation)

    if not context.hasBudgetFor(paymentMinimumStartAndResponseReserve):
        return deferOrRejectAccordingToOperationState(operation)

    payment = callPaymentWithSameOperationId(
        deadline = context.childDeadline(paymentCap, responseReserve)
    )
    if payment.unknown:
        persistReconciliationState(operation)
        return operationStatusWhenPossible()

    commitResultAndAudit(operation, payment)
    return successBeforeDeadlineIfPossible()
~~~

**Pseudocode illustrates only the design flow**, not complete production code. Specifically:

- The deadline should be created **at the ingress boundary**, rather than waiting until after auth if policy includes auth.
- `requiredRemainingBudget` variables should be computed from **actual remaining time**, not fixed constants.
- Operation/idempotency claim and commit require appropriate **atomicity/durability**.
- The rejection branch after Inventory must handle the **already-created reservation**.
- The payment provider may commit even if the local call times out.
- Sending a response over the network carries no guarantee of reaching the client; the API still needs status lookup.

### 23.1. Crucial Rule for Child Contexts

~~~text
childDeadline = min(
    parentDeadline,
    localDeadlineFromPerHopCap,
    latestSafeTimeForRemainingWorkflow
)
~~~

If the computed child deadline has already expired, **do not start the call**. Ensure the server never turns a "deadline=0" edge case into "wait forever."

## 24. When Should You Switch to Asynchronous Processing?

A 30-second workflow or one depending on partners with highly variable latency should not pretend to finish in 2 seconds by raising timeouts at every hop.

You can design:

~~~http
POST /v1/checkout-operations HTTP/1.1
Host: checkout.example.com
Content-Type: application/json
Idempotency-Key: checkout-ORD-81-01

{"orderId":"ORD-81","paymentMethodId":"PM-91"}

HTTP/1.1 202 Accepted
Location: /v1/checkout-operations/OP-81
Content-Type: application/json

{"operationId":"OP-81","state":"queued"}
~~~

Followed later by:

~~~http
GET /v1/checkout-operations/OP-81 HTTP/1.1
Host: checkout.example.com
Accept: application/json

HTTP/1.1 200 OK
Content-Type: application/json

{
  "operationId":"OP-81",
  "state":"completed",
  "paymentId":"PAY-81"
}
~~~

### 24.1. Two Different Kinds of Deadlines

| Deadline | Scope |
| --- | --- |
| **HTTP acceptance deadline** | Time the client waits for **operation creation/acceptance** |
| **Background operation deadline** | Deadline by which the worker must finish or transition to a terminal/reconciliation state per workflow |

A background operation **must not receive infinite time just because the HTTP request returned 202**. It needs its own TTL, retry budgets, leases, queue limits, status endpoint, and compensation/cancellation policy.

### 24.2. Return 202 Only When Truly Accepted

Do not return:

~~~http
HTTP/1.1 202 Accepted
~~~

and then keep the job **only in memory** without proper persistence, causing a restart to lose the work while the client believes it was accepted.

The contract must clarify: is it a **durably stored operation**, **already enqueued**, or only **under check**? If 202 only confirms acceptance, the system needs status and reconciliation semantics matching that promise.

### 24.3. Cancelling a Background Job Differs from Cancelling an HTTP Request

A user closing the browser does not inherently mean they want to **cancel an accepted checkout operation**. If cancellation is supported, the API needs a dedicated endpoint or command specifying:

- Permissions and states in which cancel is allowed.
- Scope of steps that can still be stopped.
- How committed payments/reservations are handled.
- Final cancellation outcome and compensation tasks.

## 25. When the Consumer Has a Shorter Deadline Than the Server

Suppose the Gateway has a max timeout of **5 seconds**, while the Mobile Client allows only **1.5 seconds** total for the request. Without propagating the client's deadline, the Gateway may wait 5 seconds even after the client has walked away.

### 25.1. Who Determines the Effective Deadline?

One model:

~~~text
effectiveDeadline = earliestOf(
    callerDeadlineWhenTrustedOrValidated,
    ingressServerPolicyDeadline,
    internalOperationDeadline
)
~~~

With some clients/browsers, the server cannot know the exact total timeout the client configured locally if the client does not transmit it or the connection has not closed yet. Thus **you cannot promise the server will always know the client's true deadline**.

### 25.2. Network Margin Between Service and Caller

If the client deadline is 1,500 ms, a server returning a response at 1,490 ms may not get the full response to the client before expiry. You must account for:

- Network round-trip and jitter.
- Gateway buffering.
- Response serialization/transfer.
- Client parsing and post-receipt processing.

Set the **server-side effective deadline earlier than the caller's deadline** by a margin suited to the SLO and network characteristics. The margin should be measured, not picked arbitrarily.

### 25.3. Do Not Equate "Fast Server" with "User Received It on Time"

Server latency of 900 ms plus an extra 700 ms for the client over a weak network can still breach a 1,500 ms UX deadline. Client-observed latency and server-measured latency must be measured separately.

## 26. Testing Deadlines Across Multiple Hops

Having a unit test in each service saying "timeout=500ms returns an error" is not enough. You must test **the entire chain** under failure and concurrency conditions.

### 26.1. Test Matrix

| Scenario | What to Verify |
| --- | --- |
| Whole chain finishes fast | Response returned before deadline without waiting to exhaust budget |
| Inventory consumes 90% of budget | Risk/Payment do not automatically receive full default timeouts |
| Remaining budget smaller than response reserve | No new dependency call is made |
| Request waits long in gateway queue | Spent budget is subtracted before application handler |
| Waiting for connection pool | Whole-call timeout covers pool wait |
| Slow DNS/TLS | Parent deadline is not exceeded by separate phase timeouts |
| Three-branch parallel fan-out | Join obeys published all-of/quorum/fallback rules |
| One fan-out branch hangs | Parent does not wait forever; child is cancelled where appropriate |
| Optional branch times out | Fallback matches schema; mandatory security steps are never skipped |
| Two retries with backoff | Total attempts + backoff do not exceed budget |
| Gateway, service, HTTP client each retry | No uncoordinated retry amplification beyond policy |
| Payment times out after downstream commit | State becomes unknown/reconciliation, no double charge |
| Client cancels mid-gRPC call | Signal propagates; rollback is not falsely claimed |
| Absolute deadline with clock skew | Remaining time calculated sensibly, budget never grows infinitely |
| Relative timeout across hops | Elapsed time subtracted, not reset at each hop |
| Client sends oversized deadline | Clamped/rejected per tenant/API max |
| Client spoofs internal deadline header | Gateway strips/overwrites with trusted context |
| Zero/negative/overflow deadline | Never silently becomes "no timeout" |
| Request sends body slowly | Body receive is bounded; ingress deadline is respected |
| Multi-chunk streaming response | Distinguishes idle timeout from total deadline |
| Insufficient budget before side effects | Fails fast or creates async operation per contract |
| 202 when job is not persisted | Test catches and rejects false acceptance guarantee |
| 504 from gateway after backend commit | Client does not treat as failure without side effect |
| Idempotency key reused after timeout | Same operation, no duplicate business effect |
| Circuit breaker open | Fast rejection, appropriate metrics/responses |
| Bulkhead full | Does not exhaust all threads and queues |
| Hedged GET | No business side effect, load increase stays bounded |
| System restarts mid-queue/call | Deadlines, operation state, and recovery remain consistent |
| Two different tenants | Quotas/deadlines cannot be bypassed by another caller |

### 26.2. Testing Network Failure After Commit

An important integration test:

~~~text
given a checkout with idempotency key K
and a provider that commits payment before replying

when the provider response is deliberately dropped
and the parent deadline expires
and the client retries using the same operation K

then:
    only one logical payment operation exists
    no second charge is created
    operation has pending/unknown state until reconciliation
    final result is discoverable through operation status
    downstream call never exceeds effective child deadline
~~~

This is **criteria pseudocode**, not a command-line network simulation. Test in a safe environment using a payment sandbox/simulator; never try to trigger real charges to test timeouts.

### 26.3. Time Testing with Artificial Delays

For example, mock Inventory delayed 800 ms, Risk 300 ms, and Payment 450 ms. The test must:

- Verify whether the **1,500 ms parent deadline** is enforced.
- Confirm Checkout can **stop before opening Payment** if the reserve is insufficient.
- Count actual calls made, not just check the response status.
- Verify no unnecessary child requests continue after parent cancellation.
- Distinguish valid teardown/cleanup from launching new business execution after the deadline.

Do not write tests relying purely on `sleep(1500)` and comparing a single timestamp; timing tests easily become flaky due to schedulers/CI. Use fake clocks/injected time sources where appropriate, paired with integration tests using toleranced thresholds.

### 26.4. Testing SLOs and Tail Latency

Run load tests observing:

- p95/p99 latency of each dependency and end-to-end.
- Connection pools near saturation.
- Varying 429/503/504 error rates.
- Retries with and without jitter.
- Different fan-out counts and queue depths.
- Serialization time for large responses.

Evaluate **on-time request rate and consistent business operation rate**, not just averages.

## 27. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting a 2-second timeout at every hop | An N-hop chain can wait multiples of 2 seconds | Propagate remaining deadline |
| Measuring time only inside the handler | Queue/connection wait is ignored | Measure from the published ingress boundary |
| Leaving no time to return the response | Dependency finishes but client never gets reply | Reserve time for commit/serialization/egress |
| Using read timeout as total timeout | Streams/slow reads stretch indefinitely | Whole-call deadline covering everything |
| Retrying independently at each hop | Retry amplification and overload | One budget-aware retry strategy |
| Retrying payment POST after timeout with a new key | Double charge | Operation ID/idempotency and reconciliation |
| Treating 504 as uncommitted | Duplicate writes or payments | Query authoritative source |
| Assuming deadline expiry auto-rolls back | Business side effects remain | Treat cancellation as a cooperative signal |
| Sending wall-clock deadlines ignoring skew | Wrong budget calculation | Monotonic local timer + suitable propagation |
| Sending monotonic timestamps across hosts | Clocks have different epochs so deadline is meaningless | Send duration or well-governed absolute timestamp |
| Accepting 1-hour timeout from public caller | Ties up threads/connections, DoS | Clamp by policy and tenant |
| Using zero timeout that library treats as infinite | Hung requests | Reject when budget expires; test config |
| Skipping risk/auth to make the deadline | Security/business vulnerability | Fail closed or use permitted workflow |
| Returning 202 while keeping job only in RAM | Operations lost on restart | Durable operation acceptance |
| Not cancelling read-only child calls after client disconnect | Wasted CPU/network | Propagate cancellation per policy |
| Measuring only p50 | p99 failures and timeouts go unnoticed | End-to-end p95/p99 + tracing |
| Adding every hop's p99 and calling it end-to-end p99 | Misleading distribution analysis | Measure actuals and correlation |
| Fan-out with unbounded branch count | Higher load and tail latency | Concurrency/parallelism caps |
| Using hedging for non-idempotent writes | Duplicated side effects | Hedge only with safety guarantees |
| Treating deadlines as internal config details | Consumers do not know how to retry or query | Publish contract and operation status |

## 28. Guided Scenario Exercises

### Exercise 1 — Adding Timeouts

A client waits at most 1,800 ms. The gateway calls three services sequentially, each configured with a 1,000 ms timeout. Does this configuration guarantee end-to-end latency stays within 1,800 ms?

**Hint:** No. Three calls can take up to 3,000 ms before counting overhead; propagate the 1,800 ms deadline and assign child timeouts based on remaining budget and reserve.

### Exercise 2 — Budget After Queueing

Deadline is 1,200 ms; the request waits 400 ms in a queue and spends 100 ms in auth. How much time remains before the remaining steps?

**Hint:** `1,200 - 400 - 100 = 700 ms`, before subtracting the response reserve and mandatory subsequent steps.

### Exercise 3 — Add or Take the Max?

Three independent APIs run in parallel and take 250, 400, and 300 ms respectively, excluding join. Is the fan-out duration 950 ms or around 400 ms?

**Hint:** Around **400 ms** plus join overhead if they truly execute concurrently and all three are needed; total resource usage still spans all three calls.

### Exercise 4 — 200 ms Left, Payment Needs 500 ms

Checkout has 200 ms left before its deadline, while Payment is a step that cannot be safely cancelled. Should you call Payment with a 500 ms timeout just to "give it a try"?

**Hint:** No. Check budget before side effects; reject safely or switch to a durable async operation per contract.

### Exercise 5 — Will the Retry Fit the Budget?

700 ms remain. Attempt 1 times out at 450 ms, backoff is 200 ms, and attempt 2 plans to use 450 ms. Will it finish on time?

**Hint:** No; before attempt 2 only **50 ms** remain (even before overhead/reserve). Drop attempt 2 or take a safe alternative.

### Exercise 6 — HTTP 504

Gateway returns 504 after Payment API already sent the instruction to the provider. Can you guarantee "no money was charged"?

**Hint:** No. 504 means the gateway did not receive a timely response; query the provider/operation ID and rely on idempotency.

### Exercise 7 — 408 and 504

A client sends a request body slowly to the server and times out; in another case, the gateway waits too long for an upstream service. Should 408 be used for both?

**Hint:** No. 408 normally relates to the server waiting to receive the request; 504 is the gateway waiting for an upstream. The application API may define context-specific errors.

### Exercise 8 — Cutting Out the Risk Call

Risk API is slow. A developer proposes skipping the risk check to meet the checkout deadline. Is that reasonable?

**Hint:** Only if the business contract and security policy **permit a mode such as review/pending**. Never automatically skip mandatory checks.

### Exercise 9 — Non-Standard HTTP Header

A service reads `X-Request-Deadline` and assumes every HTTP client understands this header. What is wrong?

**Hint:** It is a custom convention requiring documentation, proxy/SDK propagation, and format/trust/clamping checks. There is no universal deadline header understood automatically by all HTTP implementations.

### Exercise 10 — Clock Skew

Service A sets an absolute deadline; Service B's clock is 150 ms fast. What can happen?

**Hint:** B may calculate a shorter remaining budget than reality; if its clock were slow, the budget could be stretched. Handle skew and use monotonic local timing.

### Exercise 11 — gRPC Cancellation

A client receives `DEADLINE_EXCEEDED` for a write RPC. Can it assert the DB transaction rolled back?

**Hint:** No. The server may have committed; cancellation does not auto-rollback. Query operation state or rely on idempotency.

### Exercise 12 — Fan-Out Tail Latency

A request requires 10 independent dependencies all to respond within the deadline; each dependency has a 99% probability of doing so. What is the ideal probability that all respond on time?

**Hint:** `0.99^10 ≈ 90.44%` under the independence assumption. Consider reducing mandatory branches, caching, bulkheads, and measuring real behavior.

### Exercise 13 — Two Deadlines with a Background Job

The server returns 202 after persisting a job. Can the job run indefinitely since the HTTP response has ended?

**Hint:** No. Background jobs need their own deadline/TTL/retry/lease/status and termination policy.

### Exercise 14 — Response Reserve

A dependency finishes at T+1,950 ms of a 2,000 ms deadline, and serializing JSON plus returning through the gateway takes roughly 100 ms. Will the system meet the deadline?

**Hint:** No, since only 50 ms remain. Reserve response time upfront so dependencies cannot consume the whole budget.

### Exercise 15 — Application Receives an Expired Context

A server receives a deadline context whose remaining budget is 0. Should it pass `timeoutMs=0` down to an HTTP library without checking semantics?

**Hint:** No. Some libraries use 0 to mean "no timeout." Reject/cancel before calling and test configuration behavior.

### Exercise 16 — Circuit Breaker and Payment Outcome

The Payment breaker is open so Checkout does not call the provider. Can Checkout mark the order "paid" to return 200 quickly?

**Hint:** No. Reject/defer clearly; there is no evidence of a committed payment.

## 29. Pre-Deployment Checklist for Cross-Service Deadlines

- [ ] An **end-to-end deadline** is defined from a clear ingress boundary.
- [ ] Overall deadline is distinguished from **connect/read/idle/per-attempt/whole-call timeouts**.
- [ ] Default per-hop timeouts are not stacked to accidentally multiply the budget.
- [ ] **Response reserve**, queue/serialize/network costs, and an appropriate margin are allocated.
- [ ] Each hop computes **actual remaining budget**; child deadlines never exceed the parent.
- [ ] All mandatory stages are analyzed for both **sequential critical path** and **parallel fan-out**.
- [ ] Any/quorum/fallbacks are used only when **business semantics allow**.
- [ ] Custom HTTP deadline header format, scope, trust boundary, and clamping policy are documented.
- [ ] gRPC deadline/cancellation propagation is tested with the actual runtime/proxies/languages in use.
- [ ] Local elapsed time is measured with a **monotonic clock**; monotonic timestamps are never compared across hosts.
- [ ] Absolute deadlines have a **clock skew** strategy and handling for missing/invalid/expired headers.
- [ ] Queue wait, pool wait, DNS/connect/TLS, and body upload are not excluded from the total limit.
- [ ] **Deadline-aware admission control** sits before side effects that cannot be safely cancelled.
- [ ] Retry budgets include **attempts + backoff + overhead**, use jitter and caps, and never reset the parent deadline.
- [ ] Independent layers cannot retry simultaneously to cause uncontrolled **amplification**.
- [ ] Critical write operations have **idempotency/operation ID/reconciliation** after timeouts.
- [ ] Client cancellation, 504, or `DEADLINE_EXCEEDED` is never treated as proof of transaction rollback.
- [ ] Fallbacks never bypass authentication, authorization, risk, or mandatory constraints.
- [ ] Bulkheads/circuit breakers/backpressure prevent a slow dependency from exhausting system-wide resources.
- [ ] When switching to async, **durable acceptance**, a status endpoint, and separate worker deadlines exist.
- [ ] The contract specifies **200/202/408/429/503/504** and behavior after an operation has been accepted.
- [ ] Error responses do not leak secrets, tokens, or unnecessary internal structure.
- [ ] Tracing/metrics capture **remaining budget, queue wait, attempt count, cancellation reason, p95/p99**.
- [ ] Tests cover post-commit response loss, delayed queues, clock skew, cancellation, fan-out, retry storms, and nested timeouts.
- [ ] Both **client-observed latency** and **server end-to-end latency** have been measured under realistic load.

---

**Key Takeaway:** An end-to-end deadline is **one shared budget counting down across every hop**, not a collection of local timeouts that can be restarted at will. For sequential chains, sum the **critical path**; for parallel fan-out, account for the **slowest branch and load amplification**; for retries, fit **attempts, backoff, and overhead** inside the remaining budget. Deadlines must propagate across HTTP/gRPC under a trusted contract, include queueing and network time, reserve time to return the response, and enable **cancelling work that is no longer useful**. Yet once a request reaches a side effect, **neither a timeout nor cancellation proves the business action did not commit**: idempotency, operation status, and reconciliation are essential. This design combines **reliability, security, performance, and interoperability** so every service honors the shared deadline without sacrificing system correctness.
