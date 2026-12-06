# Identifying Retry Storms and Load Amplification Effects

A payment provider slows down for several dozen seconds. Clients time out and retry; the API gateway retries as well; the checkout service keeps retrying calls to the payment provider. Initially only a fraction of requests slow down, yet minutes later **calls to the dependency multiply severalfold** even while actual shopping customers remain nearly unchanged. Queues lengthen, connection pools exhaust, CPU spent handling timeouts and logs climbs, and some customers are charged twice. On-call sees rising RPS, assumes an unexpected campaign surge, and adds application pods—inadvertently sending even more requests into the degraded dependency.

This is a **retry storm**: retry behavior meant to improve success probability becomes a **load amplifier and positive feedback loop**, making recovery progressively harder. Handling it properly is never as simple as “turn off all retries,” “increase timeouts,” or “add more machines”; you must identify **who is retrying, for which errors, under what policy, how total attempts scale, how many real transactions finish on time, and whether side effects risk duplication**.

This lesson belongs to the **Performance Incidents** chapter in **DEVOPS_INCIDENT_MANAGEMENT**. The focus is operating a live service incident: detecting impact, classifying severity, organizing Incident Command, investigating and mitigating, confirming recovery, communicating during emergencies, writing blameless postmortems, updating runbooks, and running response drills.

**After this lesson, you will be able to:**

1. Recognize a retry storm and distinguish it from **genuine user demand growth**, normal queueing, and autoscaling.
2. Compute **attempts per logical operation**, multi-layer amplification bounds, and the limits of those calculations.
3. Investigate **timeouts, retry amplification, 429/503s, circuit breakers, queue redeliveries, and dependency saturation** using consistent metrics.
4. Design **bounded, jittered, deadline- and budget-aware retries** that avoid duplicate side effects.
5. Coordinate mitigations, state transitions, and recovery verification via **goodput, errors, latency, incoming load, backlog, and data correctness**—never a single RPS chart.

## 1. What Is a Retry Storm and When Are Retries Still Useful?

A **retry** re-sends an operation after a prior attempt fails, times out, or ends with an unknown result. Retries overcome **transient errors** such as brief packet loss, a restarting node, or an upstream route shift. Well-designed retries raise completion odds **within allowed deadlines**.

A **retry storm** occurs when retry volume grows so large that:

- Attempt load hitting a service/dependency **rises faster than legitimate business demand**.
- Retries consume scarce capacity, driving latency, timeouts, rejections, or errors **even higher**.
- New failures trigger **even more retries**, creating an amplification loop.
- Transactions finish late or trigger **duplicate side effects** because retries are detached from logical operations.

There is no universal threshold like “attempts/operation > 2 equals a retry storm.” Normal baselines vary by network, service type, error class, and deadline. A retry storm is identified by **the relationship among retries, capacity, impact, and trajectory**, not raw attempt count alone.

### Consistent Vocabulary

| Term | Meaning | Interpretation Trap |
|---|---|---|
| **Logical operation** | One unique business intent, e.g., “pay for order A.” | Not every HTTP request represents a new order. |
| **Attempt** | One concrete call at a hop, either initial or retry. | Client retries and payment SDK retries are distinct attempt sets. |
| **First attempt** | Initial attempt of a logical operation at a given tier. | Not necessarily the first attempt across the entire journey. |
| **Retry attempt** | Second or subsequent attempt for the same logical operation/hop. | A label like `attempt=2` alone does not tell whether a side effect occurred. |
| **Attempt outcome** | Success, timeout, 429, 503, network reset, cancellation, etc., of one try. | One failed attempt does not mean the logical operation failed overall. |
| **Final logical outcome** | Terminal state: success, failure, expired, unknown requiring reconciliation. | May still be undetermined even after the client timed out. |
| **Amplification factor** | Attempts relative to logical operations in a defined scope and window. | Never mix HTTP calls across hops with orders from mismatched windows. |
| **Retry budget** | Retry allowance bounded by policy, tokens, or ratio to baseline traffic. | More than “every library gets 3 retries.” |
| **Deadline/timeout** | End-to-end completion limit vs wait cap for one attempt or hop. | A timeout never proves upstream did not execute the operation. |
| **Idempotency** | Re-processing identical requests without duplicate business side effects. | Not automatic simply because the method is POST or carries a request ID. |

### Distinguishing Similar Phenomena

- **Flash crowd:** valid users/orders rise; attempt rate rises proportionally with logical demand, not necessarily a storm.
- **Retry storm:** logical demand holds steady while attempts/operation climb; can also overlap a flash crowd.
- **Hedged requests:** parallel redundant requests sent to cut tail latency per design; also add load and require quotas, cancellation, and idempotency, yet differ from sequential post-error retries.
- **Queue redelivery/replay:** brokers redeliver unacked jobs or replay streams; can amplify load with zero client HTTP retries.
- **Health-check loops or polling:** requests spike because clients poll status too aggressively; creates similar load yet needs separate stream tracking.
- **Telemetry error:** double-counted counters, changed labels, or routing shifts; rule out phantom RPS jumps before acting.

## 2. Which Layers Can Generate Retries?

One logical checkout can pass multiple automatic retry layers. Responders must map the path and identify **which layer owns each retry policy**, because layers rarely see one another's budgets.

~~~mermaid
flowchart LR
    C["Client app<br/>retries on timeout"] --> G["API gateway / proxy<br/>retries upstream"]
    G --> S["Checkout service<br/>retries payment call"]
    S --> P["Payment provider<br/>limited quota/capacity"]
    S --> Q["Queue / worker<br/>redelivery, scheduled retry"]
    Q --> D["Database / notification provider"]
    P --> R["Payment outcome"]
    D --> R
~~~

| Layer | Common Retry Triggers | Specific Risk |
|---|---|---|
| **Browser / mobile SDK** | Network drops, client deadlines, page refreshes, user double-clicks. | Spawns multiple logical attempts when UI lacks double-submit protection. |
| **CDN / gateway / service mesh** | Upstream connect failures, resets, 502/503, proxy rules. | Each client request spawns multiple upstream calls; often hidden in app metrics. |
| **Backend application** | HTTP/gRPC timeouts, 429/503, dependency errors, DB conflicts. | Keeps retrying a saturated dependency; ignores overall deadline. |
| **Dependency libraries/SDKs** | Hidden built-in default retries. | Stacked retries; sudden call spikes after an SDK version bump. |
| **Database driver / ORM** | Transient transaction errors, reconnects, automatic retries. | Unsafe transaction retries if external side effects already ran. |
| **Broker / consumer** | Nacks, expired leases/visibility, process crashes, exceptions. | At-least-once redelivery, duplicate processing, or poison-message loops. |
| **Scheduler / cron / batch** | Job timeouts, workflow restarts, stage retries. | One logical job triggers parallel executions, swelling backlog. |

Some components **disable retries by default** or retry only safe operations. Never guess live settings from technology names; inspect runtime configs, logs, traces, and deployed versions.

### Why Stacked Retries Across Layers Are Dangerous

Suppose during sustained failures:

- Client allows **3 total attempts** (1 initial + 2 retries).
- Gateway allows **2 attempts per client request**.
- Checkout's payment SDK allows **2 attempts per gateway request**.

In the worst case where every attempt reaches the payment SDK and fails:

\[
N_{\text{payment attempts per logical checkout}}
\le 3\times2\times2=12
\]

At **300 logical checkouts/s**, calls hitting payment can climb toward **3,600 attempts/s** if cycles overlap within the window—**12x logical demand**, before counting any other traffic.

This is an **upper bound on the attempt tree**, not a guarantee that every second sees exactly 3,600 calls: deadlines, backoffs, aborts, concurrency caps, caches, circuit breakers, or early hop failures can shrink or shift attempts across windows. Confirm actual amplification by **measuring at every hop**.

**“3 total attempts” differs from “3 retries + 1 initial attempt.”** Runbooks must state exact counting conventions to avoid accidentally doubling budgets.

## 3. Quantifying Load Amplification Factors

### 3.1. Basic Formula at One Boundary

Within a defined set of logical operations:

\[
A=\frac{N_{\text{attempts}}}{N_{\text{logical operations}}}
\]

If 1,000 logical checkouts start and emit 2,500 HTTP calls at **the same hop**, attempts per operation = **2.5**. That includes **1,500 retry attempts beyond first tries** if each operation had exactly one first attempt at that hop—a condition that must be verified.

If a 5-minute dashboard window shows 2,500 calls and 1,000 newly accepted orders, the ratio **can mislead** when calls include retries from earlier windows. For true cohort ratios, join **attempts belonging to those exact logical operations** or explicitly label raw rate ratios as **instantaneous estimates**.

### 3.2. Measurement Table to Avoid Mixing Units

| Metric | Measurement Point and Unit | Question |
|---|---|---|
| **New logical operations/s** | Business entry, operations/s. | How much genuine new demand exists? |
| **Client attempts/s** | Client/edge, requests/s. | How often is each action retried? |
| **Gateway → service attempts/s** | Outbound proxy, calls/s. | Is the gateway multiplying traffic? |
| **Service → payment attempts/s** | Outbound dependency, calls/s. | How many calls hit the payment provider? |
| **Retry attempts/s by cause** | Per layer, retries/s split by timeout/429/503/reset. | Which error triggers the storm? |
| **Business goodput/s** | Final unique successful operations/s. | How many useful transactions complete? |
| **Final failures + pending** | Same logical-operation cohort. | How many customers lack timely outcomes? |
| **Offered vs accepted calls** | Clear pre/post-admission boundary. | How much load is intentionally rejected? |

**Never sum attempts across tiers and divide by users** to fabricate a single factor when one transaction legitimately fans out into multiple dependency calls. Establish a **zero-retry calls/logical-operation baseline** to separate normal fan-out from retry amplification.

### 3.3. Expected Attempts Under Independent Failure Assumptions

If each attempt fails independently with probability \(p\) up to \(n\) total attempts, expected attempts in a simplified model equal:

\[
E[N]=1+p+p^2+\dots+p^{n-1}
=\frac{1-p^n}{1-p}\quad(p\neq1)
\]

For \(p=0.6\) and max \(n=3\) attempts:

\[
E[N]=1+0.6+0.36=1.96
\]

Yet **real incidents violate independence** when attempts hit a single overloaded dependency. Failures **correlate**: if a node is down, an immediate retry likely fails too. Extra retry load also **drives \(p\) higher**, so static expectations fail to capture feedback loops. Use this only for intuition, **never as a final capacity forecast for retry storms**.

### 3.4. Impact on Capacity

If the backend usefully serves ~600 dependency calls/s for the current workload, logical demand is 300/s, and each logical operation averages 3 calls at the same hop, offered load reaches **900 calls/s**—300 calls/s above measured capacity. Raising application concurrency **creates zero dependency capacity** and worsens queues and timeouts.

Real throughput also depends on **request cost, connection pools, rate limits, caches, per-tenant quotas, retry overlap, and service-time distributions**. Verify capacity under matching conditions rather than extrapolating from another endpoint's RPS.

## 4. Positive Feedback Loop: Errors Cause Retries, Retries Cause More Errors

~~~mermaid
flowchart TD
    A["Dependency slows / loses capacity"] --> B["p95/p99 latency and timeouts climb"]
    B --> C["Client / gateway / SDK retries"]
    C --> D["Attempts hitting dependency surge"]
    D --> E["Queues, pools, CPU, workers saturate further"]
    E --> A
    E --> F["Goodput drops; 429/503 and deadline misses rise"]
    F --> C
    G["Retry budget + deadline + jitter"] -.-> C
    H["Admission + backpressure + circuit breaker"] -.-> D
    I["Idempotency + reconciliation"] -.-> F
~~~

Inside this loop:

1. **The trigger** can be small: one AZ drops connectivity, 5% of payment calls slow, a deploy introduces locks, or a vendor starts rate limiting.
2. Clients or services **interpret timeouts as transient errors** and retry.
3. Retries hit the exact congested dependency, **stealing headroom** from fresh requests.
4. Remaining requests slow down further and miss deadlines.
5. If clients share fixed backoff timers, retries **synchronize**, creating secondary load spikes.
6. The system fires **CPU, memory, connection pool, queue, and 5xx alerts** almost simultaneously—often symptoms of the same wave.

### Distinguishing Feedback Loops from Coincidence

Seeing attempts and timeouts climb together **is not enough** to blame retries for the whole incident. Look for evidence that:

- Attempts **per logical operation** climbed while logical demand stayed flat.
- Retry rates by error class jumped **after an initial fault signal**.
- Outbound load to the dependency rose sharply above fan-out baseline.
- Capping retries in one cohort **cuts attempted load and improves goodput** or downstream health in controlled tests.
- The dependency shows capacity/latency/429/queue degradation from repeated load.

Traffic-mix shifts or network faults can yield similar charts; keep **hypotheses labeled with confidence** rather than turning correlation into premature RCA.

## 5. Which Errors Are Retryable and Which Are Not?

**Never retry blindly by HTTP status code.** Classify by API contract, idempotency, deadlines, dependency health, and server hints.

| Outcome / Symptom | Retry May Fit When | Risk If Retried Immediately or Unboundedly |
|---|---|---|
| **Connect timeout before sending request** | Evidence shows upstream never received request, with budget/deadline left. | Synchronized clients trigger handshake storms. |
| **Read timeout after sending request** | Operation is idempotent or verified via stable key/ledger. | **Unknown outcome:** upstream may already have committed side effects. |
| **HTTP 503 Service Unavailable** | Service docs allow retries, headroom exists, and `Retry-After` honored. | Overloaded services degrade worse under retries. |
| **HTTP 429 Too Many Requests** | Policy defines retry rules; honor `Retry-After`, tenant quotas, and jitter. | Retrying early fuels endless 429 loops and congestion. |
| **HTTP 500/502/504** | Classified transient by service and operation is safe. | Not all 5xx self-heal; may be persistent bugs. |
| **HTTP 408 or network reset** | Execution boundary relative to commit is safely known. | Connection resets never prove the server rolled back. |
| **HTTP 400/401/403/404/422** | Only on API-documented exceptions after state changes. | Bad input, auth, or permissions **never fix themselves** on retry. |
| **HTTP 409 Conflict** | Contract supports conflict resolution then retry (e.g., optimistic version). | Blindly resending identical payloads loops conflicts; may need fresh state read. |
| **gRPC `UNAVAILABLE` / `RESOURCE_EXHAUSTED`** | Per semantics, idempotency, budget, and server signals. | `RESOURCE_EXHAUSTED` often signals slow down—never retry immediately. |
| **gRPC `DEADLINE_EXCEEDED`** | Only with remaining global deadline and duplicate-prevention guarantees. | Exceeded deadline never proves upstream stopped executing. |
| **Unrecoverable business errors** | Never auto-retry; issue terminal outcome or data-fix path. | Poison message loops, double charges, overload, runaway DLQs. |

**Note on idempotent methods:** GET/HEAD are designed as safe reads in HTTP, yet **real implementations must honor that contract**, including caches, logging, and limits. PUT/DELETE carry idempotent HTTP semantics for target state, though side-effecting integrations need verification. Payment POSTs are **never automatically safe to retry** without idempotency keys and reconciliation.

If a 500 response returns **after funds moved**, clients must never assume failure and submit a fresh payment. **Verify state via business reference** or retry safely with a server-enforced idempotency key.

## 6. Timeouts, Deadlines, and Retry Budgets Must Be Designed Together

Requests need **per-attempt timeouts** and a **total deadline for the logical operation**. When each layer enforces only local timeouts, cumulative duration blows past user deadlines.

### 6.1. Time-Budget Example

Checkout must finish within **3 seconds** from client initiation. An illustrative budget:

| Time Component | Illustrative Max Allocation |
|---|---:|
| Network/gateway and non-payment checkout work | 0.5 s |
| First payment attempt | 1.2 s |
| Backoff before second attempt | Max 0.3 s |
| Second payment attempt | 0.7 s |
| Final response/commit margin | 0.3 s |
| **Total** | **3.0 s** |

This is an **illustrative allocation**, not a universal rule. If attempt one finishes early, spare time may be reused flexibly, yet execution must **halt once total deadline expires**.

In principle:

\[
\sum_i t_{\text{attempt},i}
+\sum_j t_{\text{backoff},j}
+t_{\text{overhead}}
\le D_{\text{end-to-end}}
\]

If only 400 ms remain on the global deadline while the next attempt needs at least 700 ms per contract, **do not fire a doomed retry** that keeps working long after the client gave up. Any permitted post-response async workflow needs its own **independent business deadline and state**, never borrowing infinite time from synchronous requests.

### 6.2. Why “Raising Timeouts” Is Not a Default Fix

Slow dependencies keep connections and workers pinned longer. Bumping timeouts from 2 to 20 seconds can:

- Hide timeout counts in short windows while **worsening customer-perceived p99**.
- Balloon in-flight counts, hold DB connections, and exhaust pools.
- Create **overlapping retries** if earlier attempts were not cancelled.
- Make “lower error rate” look healthy falsely while business deadline misses rise.

Timeouts belong inside your **latency SLO, capacity model, and cancellation/reconciliation design**. Dependencies legitimately needing long runs fit async workflows with explicit status tracking better than stretched synchronous HTTP calls.

### 6.3. Who Owns Retries?

One common pattern lets **only the tier closest to the business deadline** run controlled retries while other layers set **very low retry caps or disable retries** on risky writes. Still, there is no rigid rule that “only clients retry”: a backend holding full idempotency context and routing visibility may fit best.

Mandatory rules:

1. **One policy owner** per operation chain.
2. Every layer honors **the deadline**, or never exceeds total budget.
3. Total attempts carry an **observable cap**.
4. Never retry non-idempotent writes when prior outcome is **unknown**.
5. When servers signal **overload**, client behavior must relieve load rather than amplify it.

## 7. Backoff with Jitter: Preventing Synchronized “Herds”

Immediate millisecond retries make little sense against an overloaded dependency. **Exponential backoff** stretches waits between failures; **jitter** randomizes waits so clients do not retry in lockstep.

### 7.1. Illustrative Formula

Let retry index \(k=0,1,2,\ldots\) (excluding initial attempt), base delay \(b\), and ceiling \(M\):

\[
d_k=\min(M,\;b\,2^k)
\]

With **full jitter**, actual sleep duration is:

\[
\text{sleep}_k \sim U(0,d_k)
\]

Example for \(b=100\) ms, \(M=2{,}000\) ms:

| Retry # | Unjittered Backoff Ceiling | Full-Jitter Sleep Range |
|---|---:|---|
| 1 (\(k=0\)) | 100 ms | 0 to 100 ms. |
| 2 (\(k=1\)) | 200 ms | 0 to 200 ms. |
| 3 (\(k=2\)) | 400 ms | 0 to 400 ms. |
| 4 (\(k=3\)) | 800 ms | 0 to 800 ms. |
| 5 (\(k=4\)) | 1,600 ms | 0 to 1,600 ms. |
| 6 (\(k=5\)) | 2,000 ms | 0 to 2,000 ms. |

Actual waits **vary randomly**, stopping whenever **attempt caps or deadlines expire** before sending another request. Jitter breaks synchronization without creating capacity inside a down dependency; it **never replaces retry budgets, admission control, and circuit breakers**.

### 7.2. Thundering Herds and `Retry-After`

If tens of thousands of clients receive “retry after 10 seconds” and all fire at second 10.000, the dependency suffers a **second flood**. When APIs return `Retry-After`, clients must honor its semantics and contract—adding **staggering/jitter after the minimum valid timestamp**, never calling earlier than requested.

**Never promise “`Retry-After = 10` guarantees success in 10 seconds.”** It is a pacing hint, not an availability guarantee. If user deadlines expire before the allowed retry time, return a clear status or recovery path instead of holding requests until timeout.

### 7.3. Preventing Synchronized Bursts After Restarts/Deploys

Network timeouts are not the only storm trigger. When a region recovers or pods boot simultaneously, health checks, cache warm-ups, consumer reconnects, and scheduled tasks can **fire on identical wall-clock schedules**. Add jitter to **startups, scheduled reconnects, lease acquisitions, and background retries**, paired with global rate caps and priority ordering.

## 8. Retry Budgets: Capping Total Retry Load

**“Max 3 attempts per client”** fails when multiple layers retry. Enforce retry budgets by:

- **Logical operation:** max N total attempts or a shared deadline.
- **Client/tenant:** token buckets or retry rate caps per cohort.
- **Service/dependency:** retries consume dedicated quotas protecting strict-limit dependencies.
- **Fraction of baseline traffic:** e.g., issuing retry tokens proportional to observed first-attempt volume.
- **Error class:** disabling retries on `429`/`RESOURCE_EXHAUSTED` or permanent errors while keeping bounded retries for transient connect errors.

### 8.1. Example Baseline-Proportional Budget

Suppose a service receives 1,000 first attempts in a window and a trial policy grants up to **100 extra retry attempts** in a shared budget. If 400 first attempts time out, not all 400 retry instantly: the budget permits **only a fraction**, allocated by priority and remaining deadline.

This **100/1,000 = 10%** figure is **strictly illustrative**, not a universal SRE standard. Real designs depend on business criticality, fairness, known transient faults, and actual retry success rates.

### 8.2. Avoiding Budget-Reset Load Spikes

Refilling a token bucket in one lump once per minute lets clients burn all tokens at second 00. Use **smooth refills, burst caps, per-tenant fairness, and circuit breakers**. Never cap retries only in service A while service B's SDK fires unlimited calls.

### 8.3. Behavior When Retry Budget Exhausts

When budgets run dry, make actions explicit:

1. **Halt automatic retries** at that layer.
2. Return accurate **final or unknown status** per contract.
3. Give users a way to check transaction status before resubmitting writes.
4. If deferred asynchronously, attach **logical ID, deadline, retry owner, and reconciliation path**.
5. Log **`retry_budget_exhausted` counts** and user impact—never disguise budget halts as successes.

## 9. When Do Circuit Breakers, Admission Control, and Bulkheads Curb Storms?

Each safeguard plays a distinct role:

| Mechanism | Goal | Tradeoff to Monitor |
|---|---|---|
| **Budgeted retries** | Bounded retries for likely-transient faults. | Adds load to an already-degraded dependency. |
| **Circuit breaker** | Pause calls to failing dependency on error criteria; probe recovery carefully. | Requests fail fast; low latency yet availability remains poor. |
| **Admission control / rate limit** | Bound work entering system or dependency. | Some valid demand hits 429/503; must measure and communicate. |
| **Backpressure** | Tell upstream to slow down when downstream lags. | Pushes queues upstream; total latency must stay managed. |
| **Bulkhead / concurrency limit** | Isolate resources across dependencies/tenants/priorities. | Throttles one branch; requires clear fairness and quotas. |
| **Load shedding** | Drop/defer non-essential work to save core flows. | Causes user impact; cannot be declared Resolved automatically. |
| **Cache / fallback** | Serve safe fallback results while downstream degrades. | Staleness or inconsistency; unsuitable for all operations. |
| **Queue / buffer** | Absorb bursts within controllable deadlines and capacity. | Growing backlog, stacked latency, retry/redelivery debt. |

### 9.1. Circuit Breakers Never Prove Recovery

Once a breaker opens, responses fail fast in **30 ms** instead of timing out at 3 seconds. Completed-response latency histograms improve, yet **goodput for that path is still 0**. Track **breaker-open rejections, successes, deadlines, and client impact** separately, using quota-bounded half-open probes.

Allowing all clients to retry simultaneously when half-open triggers a **recovery storm**. Probes need **strict concurrency caps**, steady success verification, and gradual traffic ramp-up per policy.

### 9.2. Never Scale Unsafely into a Shared Bottleneck

If a retry storm saturates a DB connection pool, vendor quota, or queue, adding app replicas can **multiply outbound concurrency**. Verify the true bottleneck and headroom before scaling. When DBs or vendors are overloaded, prioritize **cutting retries, shedding non-essential work, capping concurrency, and fixing the dependency**.

### 9.3. Load Shedding Must Expose Impact

Rejecting 25% of valid requests can stabilize the remaining 75%, yet **25% remains customer harm**. That is **partial mitigation**, requiring full visibility into rejected logical operations, scope, and restoration path.

## 10. Retries in Queues and Background Jobs

Retry storms need no HTTP clients. In queues and workers:

- Consumers fail and **nack/requeue immediately**, pushing the exact item straight back to `ready` to fail again.
- **Short visibility timeouts/leases** redeliver messages while the first worker is still executing.
- Workers crash after committing business state yet **before acking**, causing duplicate delivery.
- Workflow schedulers time out a step without **cancelling the prior run**, creating parallel executions.
- Retry jobs get re-enqueued as fresh work, inflating queue depth and masking real logical demand.
- A **poison message** guaranteed to fail spins in an infinite hot loop.

### 10.1. Measure at Two Levels

**Attempt level:** handler invocations, attempt numbers, processing duration, transient errors, requeues, redeliveries, lease expiries.

**Logical level:** unique jobs accepted, succeeded, final-failed, in-progress, overdue, needing reconciliation.

If 100 logical orders each fail twice and succeed on attempt 3:

- **300 processing attempts**.
- **200 retry attempts**.
- **100 logical successes**—never 300 completed orders.

Never conflate attempts with logical outcomes in throughput, error-rate, or capacity reports.

### 10.2. Poison Messages and DLQs

Jobs with invalid schemas, missing fields, or broken business rules **never turn valid through retries**. Policies must classify:

1. Transient retryables with backoff/jitter and max attempts.
2. Non-retryables → final failure or **owned DLQ**.
3. Unknown external side effects → **reconcile prior to redrive**.
4. Valid redrives → test on **small samples with idempotency and impact checks**, then expand.

**Moving items to a DLQ is not business completion.** An empty main queue is a false recovery if thousands of unresolved orders sit in the DLQ.

### 10.3. Leases and Duplicate Processing

A 90-second job under a 30-second visibility timeout gets picked up by consumer B while A still runs. Setting huge visibility timeouts leaves dead workers' jobs stuck too long. Pair **lease renewal, heartbeats, max processing time, cancellation, and idempotency** aligned to business boundaries.

### 10.4. Retry Storms and Partition Ordering

On ordered partitioned streams, one repeatedly failing message stalls everything behind it (**head-of-line blocking**). Scaling consumers past partition count adds zero parallelism. Ignoring ordering or resetting offsets mid-incident risks **corrupting order state**. Check per-partition lag, assignments, retry-topic/DLQ semantics, and dependencies before intervening.

## 11. Data Correctness: Retrying Payments Is Not Retrying GETs

Retries raise completion odds while raising **duplicate side-effect risk**. Sensitive paths include charges, reservations, inventory writes, invoices, tickets, fund transfers, and external calls.

### 11.1. Unknown Outcomes

Suppose:

~~~text
1. Client sends POST /payments with payment_intent=O-123.
2. Payment provider charges the card successfully.
3. Return response drops; checkout sees a read timeout.
4. Checkout retries using a brand-new request.
5. Without upstream deduplication, the customer gets charged twice.
~~~

**A client timeout never guarantees transaction failure.** The accurate state in many systems is `UNKNOWN` / `PENDING_RECONCILIATION` until verified via an authorized reference.

### 11.2. Idempotency Keys and Scope

A trustworthy idempotency design specifies:

- **Stable key per logical operation**, reused across retries across all relevant tiers.
- **Scope:** merchant/tenant, operation type, endpoint, currency, and contract context.
- **Request fingerprint:** identical keys carrying altered payloads must be handled safely, never treated silently as identical operations.
- **Storage and atomicity:** key checks/writes bound atomically to business side effects or equivalent protocols.
- **TTL** and retention exceeding late retries, replays, and business deadlines.
- **Concurrent duplicates:** simultaneous attempts behave deterministically without double-charging before key commit.
- **Outcome replay:** retries receive identical recorded outcomes or contract-defined in-progress status.

**Simply attaching an `Idempotency-Key` header does not guarantee exactly-once.** Verify that receivers enforce atomic deduplication and that cross-system side effects reconcile cleanly.

### 11.3. States Requiring Reconciliation

During payment incidents, classify:

| Business State | Meaning | Safe Action |
|---|---|---|
| **Confirmed success** | Transaction succeeded; data consistent. | Never issue a new charge; return verified outcome. |
| **Confirmed failure** | Proof of terminal failure; eligible per contract. | Retry/recreate only if policy and deadlines allow. |
| **Pending/unknown** | Upstream commit status unverified. | Query/reconcile via stable reference; never assume failure. |
| **Duplicate suspected** | Signals show multiple side effects for one logical operation. | Halt auto-retries on affected path, protect data, invoke authorized remediation. |
| **DLQ/expired** | Unfinished in main flow. | Assign owner, classify, safely fix/redrive, notify impacted users if needed. |

Never tell users to “keep clicking pay again” when status is unknown; communications must direct users to **check transaction status before retrying**.

## 12. Metrics That Expose Storms, Not Just Errors

A retry-storm triage dashboard must align **demand, attempts, capacity, user outcomes, and error triggers** in the same window.

| Observation Area | Suggested Metrics | What It Reveals |
|---|---|---|
| **Logical demand** | New logical operations/s, unique checkout intents, client sessions. | More real users or merely more attempts? |
| **HTTP/SDK attempts** | Inbound/outbound requests per hop, `first_attempts`, retries by reason. | Which tier multiplies load? |
| **Amplification factor** | Attempts per logical operation/cohort, retry ratio, fan-out vs baseline. | How far do retries exceed normal? |
| **Deadlines and outcomes** | On-time logical success, final failure, pending, client timeouts, abandonment. | Are customers succeeding or hitting fast 5xx? |
| **Latency** | Client E2E p50/p95/p99, dependency success/failure latency, in-flight. | Are slow requests missing from completed histograms? |
| **Errors** | 429/503/5xx, connect/read timeouts, gRPC codes, breaker-open. | Which error triggers the storm? |
| **Saturation** | DB pool active/pending, vendor quotas, CPU, workers, oldest queue age. | Are retries pushing dependencies to limits? |
| **Budgets and pacing** | Tokens remaining/exhausted, dropped retries, backoff durations, `Retry-After` usage. | Do guards curb amplification or merely hide errors? |
| **Async fallout** | Retry queues, redeliveries, DLQs, duplicate side effects, reconciliation mismatches. | Did the storm leave data or backlog cleanup? |
| **Coverage** | Sampling rates, telemetry gaps, zero-sample cohorts/regions. | Empty dashboard from health or lost telemetry? |

### 12.1. Match Scope to Prevent Apples-to-Oranges Ratios

Dividing **global outbound payment attempts** by **one tenant's logical checkouts** yields nonsense. Specify clearly:

1. Exact hop/path and operation type.
2. Time window, event time vs completion time.
3. Region/tenant/route/dependency/version labels.
4. Inclusion/exclusion of health checks, non-retry fan-out, and async replays.
5. How attempts link to logical operations, plus sampling/missing IDs.

Without logical-ID joins, report **retries/s and attempts/s slopes** as evidence without claiming any arbitrary rate division is an exact cohort amplification factor.

### 12.2. Avoid Survivor Bias

During storms, timed-out requests may **never enter** completion-only latency histograms. Once breakers open, rapid 503 responses pull aggregate p95 down while logical success collapses. Always pair latency with **client timeouts, in-flight counts, deadline misses, unique outcomes, and rejections**.

### 12.3. Isolate by Cohort

Storms often strike only:

- One **region** hitting slow vendor endpoints.
- One **mobile version** shipping an aggressive retry policy.
- One **payment method** or currency.
- One **tenant** with a buggy SDK loop.
- One specific **route** and **dependency**.
- One **consumer group/partition** stuck on poison messages.

Never average globally to mask a small cohort. Debug individual transactions via **access-controlled logs/traces**; keep raw user IDs, order IDs, payment tokens, and trace IDs out of high-cardinality metric labels.

## 13. Telemetry and Correlation Patterns for Retry Attempts

### 13.1. Illustrative Attempt Event

~~~yaml
event_at: '2026-12-01T09:06:12+07:00'
environment: production
service: checkout
dependency: payment_gateway
region: region-a
operation_type: capture_payment
logical_reference: 'Hashed/protected reference'
attempt_id: att-003
attempt_number: 3
max_attempts_total: 3
retry_reason: upstream_read_timeout
request_outcome: timeout_unknown_business_result
deadline_remaining_ms: 0
idempotency_reference: 'Access-controlled reference'
retry_budget_status: exhausted
trace_reference: 'Access-controlled trace'
~~~

This is an **illustrative schema**, not a product contract. At `attempt_number=3` with `max_attempts_total=3`, the service **must not spawn a fourth attempt**. With `deadline_remaining_ms=0`, it must **stop retrying** and handle the unknown outcome per business policy. Sensitive fields stay inside protected logs/ledgers, never broadcast onto public dashboards.

### 13.2. Linking Logs with Two ID Tiers

Keep distinct:

- **Logical operation ID:** one checkout/payment intent across all retries.
- **Attempt ID:** one concrete call at one hop.
- **Trace/span ID:** execution path, potentially changing or linked across retries.
- **Idempotency key:** side-effect deduplication key, not necessarily exposed identically as the logical ID.
- **Upstream business reference:** reconciles real charges/orders with providers.

Never reuse one identifier indiscriminately assuming identical semantics. Each serves a distinct role, sensitivity level, and lifecycle; what matters is **safe correlation** during investigation.

## 14. Traps That Hide Retry Storms

| Symptom | Why Easy to Misread | What to Check |
|---|---|---|
| **Ingress RPS climbs with no marketing campaign.** | May be client/SDK retries, polling, or bots. | New logical operations, first vs retry attempts, client versions. |
| **HTTP p95 falls after circuit breaker opens.** | 503 errors return fast. | Goodput, on-time success, error/rejection ratios. |
| **High CPU and full pools.** | May be fallout from retries and slow dependencies, not initial cause. | Timelines, attempts, trace spans, pool hold/acquire times. |
| **Traffic drops post-rate-limit.** | May reflect legitimate users getting blocked. | Rejected logical operations, successes, regions/tenants. |
| **Client times out yet server logs success.** | Server committed after client deadline elapsed. | Payment ledger, idempotency, correlation. |
| **Zero 5xx yet queue age climbs.** | Async retries/redeliveries generate no HTTP 5xx. | Consumer attempts, DLQ, logical completion deadlines. |
| **Retry budget exhausts, errors drop.** | Blocked retries are not business successes. | Exhaustion counts, final failures/pending, user outcomes. |
| **Scaling app yields higher RPS.** | Often sends even more failing calls to DB/vendors. | Outbound dependency RPS, goodput, latency/429s, data. |
| **`Retry-After` makes all clients fire together.** | Synchronized herd at fixed backoff point. | Per-second retry histograms, synchronization, jitter. |
| **Main queue empties.** | Work moved in-flight/DLQ or acked early. | Business ledger, DLQ, attempts/job, reconciliation. |
| **One cohort shows green p99 with zero samples.** | Traffic rerouted or telemetry broken. | Coverage, client synthetics, accepted/attempt counts. |
| **Most retried requests eventually succeed.** | Finish past deadlines, waste capacity, risk double charges. | On-time outcomes, attempts per logical op, duplicate checks. |

**Key takeaway for identification:** Retries are never a “minor side error” once they multiply total load. Treat retry attempts as **a dedicated, budgeted traffic class**, monitored just as closely as first attempts, queue age, goodput, and deadline misses.

## 15. Triaging a Retry Storm: Find the Multiplier Before Scaling

Effective investigation starts from **user impact**, then traces attempt counts. Never start with “high CPU → add pods” or “vendor failing → add more retries.”

### 15.1. Ten-Step Inspection

1. **Verify real impact:** incomplete logical checkouts, deadline misses, client timeouts, 429/503s, pending payments, customer reports.
2. **Verify telemetry:** identical windows, regions/routes/tenants, no anomalous counter resets, adequate sample counts.
3. **Measure fresh demand:** new logical operations over time vs daily/campaign baselines; separate user actions from HTTP attempts.
4. **Measure per-hop attempts:** client → gateway, gateway → checkout, checkout → payment, and async workers; compute `attempts / first_attempts` and `attempts / logical_operation` where joins align.
5. **Find trigger errors:** connect timeouts, read timeouts, 429, 503, circuit breakers, lease expiries, transaction conflicts, final failures; align onset timestamps.
6. **Audit configs:** **total** max attempts, backoff, jitter, `Retry-After`, total deadlines, SDK defaults, feature flags, config rollouts.
7. **Locate saturation:** dependency quotas, pool pending/acquires, worker queues, CPU/throttling, in-flight, oldest queue age, rate limits.
8. **Find amplifying cohorts:** which client version, region, payment method, tenant, or consumer group exhibits abnormally high retries?
9. **Classify severity / declare:** financial/data risk, user scope, and live impact govern response; never wait for RCA proof.
10. **Mitigate with data guards:** executor, approver, scope, rollback, before/after metrics, and verification checkpoints.

### 15.2. Condensed Decision Tree

~~~mermaid
flowchart TD
    A["RPS / timeouts / latency rising"] --> B["Did new logical operations rise proportionally?"]
    B -->|"Yes"| C["Genuine demand surge: check capacity alongside retries"]
    B -->|"No"| D["Find which hop drives higher attempts/operation"]
    C --> D
    D --> E{"Which error drives most retries?"}
    E -->|"429/503/quota"| F["Check overload: budgets, Retry-After, admission"]
    E -->|"Timeout/reset"| G["Check deadlines, unknown outcomes, latency, retry policies"]
    E -->|"Poison/requeue"| H["Check broker leases, max attempts, DLQ, redrives"]
    E -->|"Unclear"| I["Verify metrics, SDK defaults, client versions, traces"]
    F --> J["Protect dependency + data correctness"]
    G --> J
    H --> J
    I --> J
    J --> K["Mitigate stepwise; track goodput and amplification"]
    K --> L["Backlog/reconciliation and cohort recovery guards"]
~~~

This tree sets an **investigation order**, not an automated RCA engine. Real demand growth can overlap a retry storm, or network timeouts can be amplified by gateway retries.

### 15.3. Hypothesis and Counter-Evidence Matrix

| Observation | Hypothesis to Test | Supporting or Refuting Evidence |
|---|---|---|
| Logical demand ~300/s while outbound payment jumps ~330 → ~1,500/s. | Payment retries surging. | First/retry counters, trace attempt IDs, SDK versions, error causes. |
| New mobile app shows much higher attempts/op than older version. | Rollout altered retry loop or client UX. | Feature flags, policies, cohort success, tap-retry frequency. |
| Gateway outbound and checkout ingress jump while client ingress stays flat. | Proxy retrying upstream. | Gateway attempt logs/configs, statuses/timeouts, trace hops. |
| Payment 429s jump right after app scales out. | Combined concurrency broke provider quota. | Provider accepted/rejected/quotas, pools/breakers, replica count. |
| Server logs successes while customers time out. | Unknown outcomes from lost/slow responses. | Ledgers, upstream references, client deadlines, E2E traces. |
| Retries drop post-policy fix yet goodput stays low. | Retry load is no longer the cap; dependency still broken. | Provider health, DB waits, circuit state, final failures/pending. |
| Queue depth falls while DLQ and attempts/job rise. | Poison/requeue loop or diversion. | Delivery histories, final outcomes, DLQ reasons. |
| One tiny cohort shows 100% final failure while global errors stay low. | Critical cohort incident masked. | Synthetics, cohort samples, business impact/risk. |

### 15.4. Investigation Log Avoiding Hindsight Bias

~~~text
09:05 DETECTED
Checkout completion SLI fell; client timeouts and payment attempts rising.
Known: ~300 logical checkouts/s near baseline; payment outbound surging.
Unknown: whether provider slowed first or new retry policy multiplied load first.

09:08 DECLARED
IC assigned, provisional SEV2 by impact; split app/payment/data tracks.
Comms scheduling updates; Scribe recording evidence and review checkpoints.

09:12 HYPOTHESIS
Suspect stacked retries at gateway + payment SDK on read timeouts.
Evidence: traces show multiple outbound attempts/logical checkout and pool pending.
Unconfirmed: whether duplicate charges occurred; data owner reconciling.
~~~

Production logs must record **dates, timezones, actors, sources, confidence, and next actions**. Never rewrite “suspected” to “knew for certain” after postmortem finds the cause.

## 16. Severity Classification and Incident Command

Retry storms carry no fixed severity by raw attempt count. Base severity on **user impact, core functionality, duration, cohorts, data risk, and mitigation options** per internal policy.

| Situation | What to Assess | Appropriate Response |
|---|---|---|
| Attempts up 20%, goodput and on-time success normal, dependency retains headroom. | Is this a regression needing tracking/tickets rather than an incident? | On-call triage; check guards and tune policies via normal process. |
| Retry loop times out one payment method for many users. | Critical cohort affected despite green aggregates? | Declare/escalate per scope and business criticality. |
| Retries push DB/vendor past quota; multi-region checkouts fail. | Cascading impact, backlogs, wider outage risk. | Multi-team Incident Command; rapid containment coordination. |
| Signs of duplicate charges or unknown money transfers. | Financial/data risk can be severe with very few samples. | Trigger data/payment protection immediately without waiting for p95 samples. |
| RPS jumps from bots or accidental polling with zero user impact. | Scope, abuse risk, false-positive block hazards. | Triage with Security if needed; avoid unnecessary high SEV. |

### 16.1. Roles and Deliverables

| Role | Accountability in a Retry Storm |
|---|---|
| **Incident Commander (IC)** | Single coordination authority; scope/severity, mitigation priorities, change authority, state transitions, comms cadence. |
| **Technical Lead** | Maps per-hop retries, analyzes saturation, proposes rollback-backed mitigations, verifies technical effects. |
| **Client/gateway owner** | Checks retry policies, HTTP deadlines, proxy behavior, canaries/rollbacks, cohort impacts. |
| **Application/service owner** | SDK retries, concurrency, business semantics, circuit breakers, idempotency, logs. |
| **DB/vendor/broker SME** | Quotas/capacity, connection pools, 429/503s, leases/DLQs, safe handling paths. |
| **Data/payment owner** | Reconciliation, unknown outcomes, duplicate/missing effects, stuck transactions. |
| **Communications Lead** | Clearly states checkout impact, status-check guidance, update times; discourages blind retrying. |
| **Scribe** | Timeline, metric/trace sources, hypotheses, change approvals, outcomes, handoffs. |

Smaller teams may combine roles, yet **change approvals for payments, databases, production retry policies, and redrives** must obey change/incident policy. IC authority coordinates without bypassing data guards.

### 16.2. One Incident or Multiple Incidents?

A retry storm can fire CPU, pool, gateway 503, payment 429, and queue-lag alerts together. When sharing one impact wave, **link alerts into one incident with workstreams** to avoid duplicate ICs and conflicting policy edits. Split only when **impact is genuinely independent with separate recovery scope** or policy mandates it—linking causal chains where evidenced.

## 17. Mitigations: Breaking Amplification Loops Reversibly

| Intervention | When Worth Considering | Risks & Safety Conditions | Post-Action Evidence |
|---|---|---|---|
| **Cut attempts/operation** | Multi-layer retries multiplying load. | Do not block valid initial traffic; unknown payments still need reconciliation. | Retry attempts fall, dependency relieves, logical goodput holds or improves. |
| **Enable retry budgets/tokens** | Cap service/tenant-wide retries. | Fairness, higher caps for critical ops; budget exhaustion is not success. | Clear exhausted counts, lower amplification, priority SLAs met. |
| **Backoff/jitter & `Retry-After`** | Synchronized retries or upstream rate limits. | Never call early; stop at deadline. | Retry peaks flatten; 429/timeouts drop. |
| **Roll back SDK/proxy retry config** | Rollout evidence links config to attempt growth. | Gateway/client compatibility and in-flight requests. | Per-hop attempts and on-time outcomes improve. |
| **Circuit breaker + limited probes** | Sustained dependency failure tying up pools. | Fail-fast still breaks customers; half-open probes risk recovery herds. | Downstream relieves; serving capacity returns stepwise. |
| **Targeted concurrency/admission caps** | Downstream pools/quotas exhausted. | Rejections harm users; measure 429/503 and fairness. | Admitted goodput rises; rejected demand has recovery plan. |
| **Pause non-essential batches/traffic** | Side workloads compete for DB/vendors. | Side backlogs require owners/deadlines. | Critical goodput climbs; deferred backlog managed. |
| **Scale bottleneck capacity** | CPU/workers truly capped and downstream has headroom. | Scaling callers multiplies vendor/DB concurrency. | Total goodput rises; dependency quotas/latency hold. |
| **Controlled routing/failover** | One vendor/region degraded while standby holds quota. | Split-brain, duplicate charges, new-path quotas, consistency. | Old and new cohorts both pass checks and reconciliation. |
| **Isolate poison jobs / DLQ** | Async redelivery loops block trailing work. | DLQ remains unresolved business impact needing owner/redrive. | Valid queue progresses; errors inventoried and resolved. |
| **Halt duplicate-risk writes** | Suspected duplicate/lost financial side effects. | Product disruption; requires data/payment owner sign-off. | Zero new duplicates, ledger reconciled, safe recovery path. |

### 17.1. Suggested Execution Order

When retry amplification is actively crashing a dependency:

1. **Protect write correctness:** never send un-idempotent fresh charges on unknown outcomes.
2. **Pinpoint multiplying retry layers** and trim the most wasteful retries safely and reversibly.
3. **Isolate the dependency and cap concurrency** to stop overload spreading to core flows.
4. **Verify true dependency capacity recovery** before relaxing limits stepwise.
5. **Clear pending, DLQ, and reconciliation backlogs** rather than stopping once load falls.

Adjust order for risk; suspected duplicate charges prioritize data protection before chasing throughput.

### 17.2. Every Action Needs an “Action Card”

~~~yaml
incident_id: INC-RETRY-026
state: RESPONDING
severity: SEV2
action_id: MIT-04
hypothesis: 'SDK + gateway stacked retries on payment read timeouts'
confidence: probable_not_confirmed
scope: 'Region A card checkout, production'
owner: 'Checkout Technical Lead'
decision_owner: 'Incident Commander'
approval_required: 'Change approver per policy'
change:
  type: reduce_retry_budget
  max_total_payment_attempts_per_logical_operation: 2
  respect_deadline: true
  keep_idempotency_reference: true
risks:
  - 'Transient failures may move to pending handling sooner'
  - 'Unknown payment outcomes must never spawn fresh charges'
rollback: 'Restore approved policy if technical or business guards worsen'
expected_signals:
  - 'Payment attempts per logical checkout drop'
  - 'Provider 429, pool wait, and timeouts drop'
  - 'On-time unique checkout success rises'
  - 'No rise in duplicate or missing charges'
review_at: '2026-12-01T09:20:00+07:00'
~~~

This is an **illustrative decision record**, not a drop-in app config. Verify whether `2` means **2 total attempts** rather than 2 retries + 1 initial, and confirm **which hops** enforce it.

### 17.3. Rollback Guards for Mitigations

Never evaluate rollbacks on CPU alone. Watch **unexpected drops in logical goodput, rising final failure rates, rejected priority flows, duplicates/data mismatches, queue age, and cross-region spillover**. If an action creates fresh risk, the IC and technical owner halt or adjust it, keeping full audits and scope updates.

## 18. Bounded Retry Policy Design and Pseudocode Examples

### 18.1. Instructional Policy Specification

~~~yaml
retry_policy_example:
  operation: capture_payment
  owner: checkout_service
  production_policy_requires_review: true
  client:
    max_total_attempts: 1
    on_unknown_outcome: query_existing_operation_status
  gateway:
    max_total_attempts: 1
    allow_automatic_retry_for_payment_post: false
  payment_sdk:
    max_total_attempts: 2
    retryable_classes:
      - safe_connect_transient
      - rate_limit_with_valid_retry_after_and_budget
    non_retryable_classes:
      - invalid_payload
      - unauthorized
      - confirmed_business_failure
    require_idempotency_key: true
    require_remaining_deadline: true
    max_per_attempt_timeout_ms: 1200
    exponential_backoff_base_ms: 100
    backoff_cap_ms: 1000
    jitter: full
    shared_retry_budget: payment_dependency_budget
  cross_cutting:
    preserve_logical_operation_id: true
    do_not_charge_again_on_unknown_outcome_without_status_check: true
    track_first_attempts_and_retries_separately: true
    emit_budget_exhaustion_and_final_outcomes: true
    retain_reconciliation_path: true
~~~

**Never deploy verbatim.** Live policies depend on payment provider contracts, API idempotency guarantees, payment deadlines, and error-class safety. Providers may implement internal retries or specific semantics that must be verified first.

### 18.2. Conceptual Pseudocode

~~~text
function execute_with_bounded_retry(logical_op, deadline, policy):
    stable_key = get_or_create_idempotency_key(logical_op)
    first_attempt = true

    for attempt_no from 1 to policy.max_total_attempts:
        remaining = deadline - monotonic_now()
        if remaining <= policy.min_safe_remaining:
            return final_or_pending_status(logical_op)

        if not first_attempt:
            if not retry_budget.try_consume(logical_op.scope):
                record_retry_budget_exhausted()
                return final_or_pending_status(logical_op)

        result = call_dependency(
            idempotency_key = stable_key,
            timeout = min(policy.attempt_timeout, remaining)
        )
        first_attempt = false

        if result.confirmed_business_success:
            return confirmed_success(result)

        if result.business_outcome_unknown:
            confirmed = query_status_by_stable_reference(stable_key)
            if confirmed.is_final:
                return confirmed
            if not policy.safe_to_repeat_ambiguous_request:
                return pending_reconciliation(logical_op)

        if not is_retryable_under_contract(result, logical_op):
            return final_or_pending_status(logical_op)

        if attempt_no == policy.max_total_attempts:
            return final_or_pending_status(logical_op)

        delay = compute_exponential_backoff_with_jitter(attempt_no)
        delay = respect_valid_retry_after_minimum(delay, result)
        if deadline - monotonic_now() <= delay + policy.min_safe_remaining:
            return final_or_pending_status(logical_op)

        sleep_cancellable(delay)

    return final_or_pending_status(logical_op)
~~~

This is **not runnable code**. Key notes:

- **The initial attempt** does not consume extra retry budget here; any admission budget must live separately.
- **Timeouts can leave unknown outcomes**, making automatic retries safe only when upstream guarantees idempotency or status verification. `query_status_by_stable_reference` needs its own guarded handling.
- Decode `Retry-After` strictly per HTTP contract, never calling before the minimum window and bounding sleeps by remaining deadline.
- `final_or_pending_status` must return **accurate state** and feed reconciliation when uncertain rather than faking confirmed failures.
- Client cancellation may fail to abort upstream side effects; keep ledgers for late settlements.
- Distributed “shared” retry budgets must handle cross-node races, token enforcement, and safe failovers if the budget service fails.

### 18.3. Pre-Rollout Test Cases

| Test Case | What Must Be Proven |
|---|---|
| Connection fails **before request sent**. | Retries honor budget/backoff within deadline. |
| Upstream charges card yet response drops. | Retry creates zero duplicate charges; unknown reconciles accurately. |
| 429 with `Retry-After`. | Client honors minimum wait, applies jitter, halts at deadline. |
| Dependency returns continuous 503s. | Circuit breaker/budget shields upstream; zero infinite loops. |
| Two concurrent attempts share logical key. | Idempotency blocks duplicate side effects with consistent responses. |
| SDK and gateway both enable retries. | Combined outbound attempts stay within intended policy bound. |
| Consumer crashes between commit and ack. | Redelivery deduplicates/reconciles with zero duplicate orders/charges. |
| Low traffic or lost telemetry. | No-data never flips green as fake recovery. |

## 19. Illustrative PromQL for Monitoring Retry Storms

These metrics are **hypothetical examples**. Replace names and labels with actual instrumentation; never assume every stack exports them.

### 19.1. Same-Hop Attempts and Retry Ratios

Assume `payment_outbound_attempts_total` increments for **every actual call** to the payment provider, labeled `attempt_kind` (`first`/`retry`) alongside `service`, `region`, and `payment_method`:

~~~promql
# Total outbound payment calls/second:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{service="checkout"}[5m])
)

# Retry calls/second at the same hop:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{
    service="checkout",attempt_kind="retry"
  }[5m])
)

# Total attempts / first attempts at the same hop in window.
# Proxy for amplification, not an exact logical-cohort join:
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{service="checkout"}[5m])
)
/
sum by (region, payment_method) (
  rate(payment_outbound_attempts_total{
    service="checkout",attempt_kind="first"
  }[5m])
)
~~~

The final ratio holds meaning only when **first attempts at that hop** follow consistent rules, sample sizes are adequate, and cross-window backlogs do not skew rates. It distorts when retries belong to prior windows, operations bypass payment, or sampling omits items.

For exact **per-logical-operation** ratios, query logical-ID-joined event/trace tables under privacy controls.

### 19.2. Errors, Budgets, and Business Outcomes

~~~promql
# 429 ratio across all recorded payment outbound attempts:
sum(rate(payment_outbound_attempts_total{
  service="checkout",status_class="429"
}[5m]))
/
sum(rate(payment_outbound_attempts_total{
  service="checkout"
}[5m]))

# Retry budget exhaustion rate:
sum by (dependency, region) (
  rate(retry_budget_exhausted_total{service="checkout"}[5m])
)

# Final successful logical checkouts, operations/second:
sum by (region) (
  rate(checkout_logical_final_outcomes_total{
    outcome="success"
  }[5m])
)

# Logical checkout final failures / all finalized logical outcomes:
sum by (region) (
  rate(checkout_logical_final_outcomes_total{outcome="failure"}[5m])
)
/
sum by (region) (
  rate(checkout_logical_final_outcomes_total[5m])
)
~~~

**Warning:** Attempt counters incrementing only upon **receiving an HTTP response** miss connect timeouts; instrument **every attempt with its terminal outcome**. `status_class="429"` here is an illustrative label, not a universal exporter standard. Zero denominators must render as **insufficient data**, never 0% error = healthy.

Final-failure ratios over finalized outcomes **exclude pending items**; add pending/unknown logical operations and deadline misses during live incidents.

### 19.3. Latency and Saturation States

~~~promql
# p95 dependency duration across finished attempts, in seconds:
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(payment_attempt_duration_seconds_bucket{
      service="checkout"
    }[5m])
  )
)

# Pending connection-pool acquires, if instrumented:
sum by (region) (
  db_pool_pending_acquires{service="checkout"}
)

# Logical checkouts currently unknown/pending:
sum by (region) (
  checkout_pending_logical_operations{service="checkout"}
)
~~~

Finished-attempt histograms **omit in-flight requests and unobserved client timeouts**. Never compare pre/post p95 if one filters `success` while the other includes all outcomes. Merge classic histogram buckets with matching semantics, units, and `le` bounds before quantiles; **never average per-pod p95s**.

### 19.4. Minimum Incident Bridge Dashboard

| Row | Charts | Purpose |
|---|---|---|
| **Impact** | On-time logical checkout success, errors, pending/unknown, suspected duplicates. | How are users and data faring? |
| **Demand** | New logical operations, first attempts, outbound attempts per hop. | Is spike from demand or retries? |
| **Amplification** | Attempts/first attempts per cohort, retry reasons, attempt-number histogram. | Which policy multiplies calls? |
| **Dependency** | Vendor latency, 429/503s, quotas, circuit state, DB pool pending. | Are retries saturating dependencies? |
| **Control** | Budget exhaustion, rejection rates, backoff distribution, traffic shifts. | Are guards calming the storm or hiding failures? |
| **Async fallout** | Retry queues, oldest age, DLQ, reconciliation. | Remaining work or data fixes needed? |
| **Change timeline** | Deploys, config/SDK versions, retry policy rollouts, failovers. | Timeline anchors for testing hypotheses. |

## 20. SQL Cohort Analysis of Attempts per Logical Operation

When time-series metrics cannot link cross-window attempts, querying logical operation ledgers and attempt events gives exact cohort factors. **PostgreSQL** example using hypothetical tables:

- `logical_operations`: unique per operation, `accepted_at`, `region`, `payment_method`, `final_status`, `deadline_at`, `completed_at`.
- `payment_attempts`: `attempt_id`, `logical_operation_id`, `attempted_at`, `outcome`—**exactly one row per payment SDK call at the same hop**.

~~~sql
WITH cohort AS (
  SELECT
      operation_id,
      region,
      payment_method,
      final_status,
      deadline_at,
      completed_at
  FROM logical_operations
  WHERE accepted_at >= TIMESTAMPTZ '2026-12-01 09:00:00+07'
    AND accepted_at < TIMESTAMPTZ '2026-12-01 09:05:00+07'
),
attempts_per_operation AS (
  SELECT
      c.operation_id,
      COUNT(a.attempt_id) AS attempt_count
  FROM cohort c
  LEFT JOIN payment_attempts a
    ON a.logical_operation_id = c.operation_id
  GROUP BY c.operation_id
)
SELECT
    c.region,
    c.payment_method,
    COUNT(*) AS logical_operations,
    SUM(a.attempt_count) AS payment_attempts,
    AVG(a.attempt_count::numeric) AS attempts_per_logical_op,
    COUNT(*) FILTER (
      WHERE c.final_status = 'success'
        AND c.completed_at <= c.deadline_at
    ) AS completed_on_time,
    COUNT(*) FILTER (
      WHERE c.final_status IN ('pending', 'unknown')
    ) AS unresolved
FROM cohort c
JOIN attempts_per_operation a USING (operation_id)
GROUP BY c.region, c.payment_method;
~~~

**Interpretation conditions:**

1. Wait until the cohort matures **past its deadline and telemetry ingestion lag** before calling outcomes final; pending items remain provisional.
2. Attempts must share **the exact same hop**; if `payment_attempts` mixes gateway and SDK rows, filter properly first.
3. Operations blocked upstream record **0 payment attempts**, making global `AVG` answer “payment calls per logical checkout” rather than “retries per operation reaching payment.”
4. Logging retries may write duplicate attempt rows; deduplicate by `attempt_id` within scope.
5. Keep raw IDs, payment references, and PII out of public reports; query in access-controlled warehouses and publish cohort aggregates.

### Checking Traffic Mix

If `v3` carries 80% of post-rollout requests with a high retry ratio, overall attempts climb from **two effects**: shifted traffic mix and v3's policy. Measure **attempts/logical op inside each version and region** alongside sample counts to avoid misleading aggregates.

## 21. End-to-End Scenario: Checkout Amplifies Load Against Payment Provider

**Hypothetical scenario:** Region A checkout handles ~**300 logical payment operations/s** at peak, mostly card payments. A new SDK version and proxy policy enable retries. The payment provider slows down; timeouts trigger stacked retries. Provider useful capacity for this mix is roughly **600 calls/s** before latency/429s degrade sharply. Numbers and timestamps are **instructional scenarios**, not real telemetry or universal severity thresholds.

### 21.1. Metrics at Three Checkpoints

| Metric | 08:55 — Normal | 09:06 — Retry Storm | 09:20 — Post Initial Retry Cap |
|---|---:|---:|---:|
| **New logical checkouts/s** | 300 | 300 | 300 |
| **Payment outbound first calls/s** | ~300 | ~300 | ~300 |
| **Payment outbound retry calls/s** | ~30 | ~1,200 | ~150 |
| **Payment outbound total calls/s** | ~330 | ~1,500 | ~450 |
| **Attempts / first calls at hop** | ~1.1 | ~5.0 | ~1.5 |
| **Logical checkout goodput/s** | ~297 | ~120 | ~245 |
| **Client timeouts / deadline misses** | Low baseline | Clearly rising | Down, not zero |
| **Provider 429/5xx & pool wait** | Low | High | Beginning to fall |
| **Pending/unknown transactions** | Stable/low | Rising | Needs continued reconciliation |

**Explanation:**

- 300 first calls/s plus 1,200 retry calls/s yield **1,500 total outbound calls/s**, a **1,500/300 = 5x** hop ratio—an approximate windowed rate ratio rather than an exact cohort join.
- Fresh demand never grew: still ~**300 logical checkouts/s**. Never call 1,500/s outbound “4.5x more customers.”
- The provider faces ~1,500 offered calls/s against ~600/s capacity. Excess load **does not mean 900 calls/s sit neatly in one queue**: many get rejected, time out early, drop, or remain in-flight.
- At 09:20, capping retries drops outbound calls to ~450/s, giving the dependency room to recover and lifting goodput from ~120 to ~245/s. Still, ~55 logical checkouts/s fail/pend/time out—**not yet Resolved**.

**Never divide 245/300 as final cohort completion at 09:20** if those 245 successes/s include draining older accepted orders. Measure **on-time completion per accepted cohort** as in Section 20.

### 21.2. Incident Timeline

| Time (UTC+07:00) | Observation / Decision | What On-Call Knew at That Moment |
|---|---|---|
| **08:55** | Normal state; ~300 logical/s and ~330 outbound payment calls/s. | Baselines and dashboards active. |
| **09:00** | SDK/proxy config rolled out to one cohort; provider latency shows wobble. | Change marker; **no single confirmed cause yet**. |
| **09:02** | Client deadline misses and payment pool waits begin climbing. | Estimated **impact start** from RUM/traces. |
| **09:05** | Good-event ratio and outbound retry alerts fire; on-call verifies. | **DETECTED**; logical demand unchanged. |
| **09:06** | Outbound ~1,500/s, ~5 attempts/first call; logical goodput ~120/s. | Suspect retry amplification; provider 429s and p99 climb. |
| **09:08** | IC declares provisional SEV2 for checkout; pages checkout/gateway/payment/data. | IC, Technical Lead, Comms, Scribe, bridge, next update. |
| **09:12** | Traces reveal gateway + SDK retries on identical checkouts; some timeouts have unknown outcomes. | Stronger stacked-retry hypothesis; duplicate charges still unconfirmed. |
| **09:15** | IC approves trimming proxy payment retries, capping SDK budgets/concurrency, keeping idempotency. | Mitigation owner, approver, rollback, data guards. |
| **09:18** | Provider calls fall, pool wait/429s drop; logical goodput starts climbing. | Initial mitigation effect; **users still failing**. |
| **09:20** | Outbound ~450/s, goodput ~245/s, pending/unknown unresolved. | **MITIGATING**, no full recovery claim. |
| **09:24** | Data owner checks charge references, pending orders, retry overlap; no auto-replay. | Controlled reconciliation tracking duplicate/missing effects. |
| **09:30** | Provider steadies, rate limits return to baseline; team relaxes caps stepwise with guards. | Monitor relaxed groups, receiving regions, quotas. |
| **09:34** | Payment outbound ~330/s, goodput ~297/s, fresh on-time outcomes meet thresholds. | First-call traffic healthy; backlog verification still required. |
| **09:38** | Ledger and previously pending transactions reconciled per policy; zero unmanaged data mismatches. | Business/data owner signs off on evidence. |
| **09:40** | IC enters **MONITORING** with 20-minute continuous window and recurrence guards. | All known impacted cohorts show representative signals. |
| **09:50** | Attempt ratios, provider errors, goodput, client deadlines, backlog steady; zero recurrence. | Monitoring continues; not yet Resolved. |
| **10:00** | 20 stable minutes, E2E, and reconciliation pass; IC confirms **RESOLVED**. | Recovery decision with timestamp, source, scope. |
| **10:05** | Communications Lead publishes confirmed recovery notice. | Public update time **distinct** from `recovered_at`. |
| **10:15** | Coordination closes; hands off action items to owners. | CLOSED; postmortem and testing proceed. |

### 21.3. Decisions Explained

**At 09:06:** Payment RPS jumped ~4.5x baseline (~1,500/330) while logical checkouts **stayed flat**. Investigation prioritized retries before app scaling.

**At 09:12:** Traces proved stacked retries, yet timeouts could have occurred **after provider commit**. The team enforced idempotency and reconciliation before retrying unknown transactions. Any confirmed duplicate charges trigger severity/data escalation per policy.

**At 09:15:** Capping retry budgets/concurrency curbs amplification at the choke point, though it may return pending/failure sooner for some requests. Therefore prove **on-time unique business success climbs, user timeouts/rejections fall, and zero duplicate side effects appear**.

**At 09:20:** Lower outbound calls alone do not prove recovery. Goodput remained below demand and unresolved payments persisted, keeping state at **MITIGATING**.

**At 09:40:** Only once providers stabilized, retries normalized, and **all previously impacted cohorts plus data fallout** passed checks did the IC enter Monitoring. Ensure representative traffic/samples rather than counting 20 idle minutes.

### 21.4. Timestamps

- Estimated impact start **09:02**; detected **09:05** → **3-minute** detection delay.
- Declared **09:08** → detected to declare **3 minutes**.
- Mitigation action **09:15**; improvement observed **09:18** → distinct timestamps.
- Monitoring **09:40–10:00** → **20-minute** illustrative stability window.
- Impact start to recovered decision **09:02–10:00 = 58 minutes** per scenario convention.
- Public update **10:05** and Closed **10:15** do not add to downtime once user impact is verified ended.

This measures **one incident**, not average MTTD/MTTR. If postmortem finds impact ended earlier than recovery confirmation, log both **evidence-backed `impact_end`** and **decision time** per convention without silently rewriting history.

### 21.5. Actions Not to Take Without Verification

| Rash Move | Why Risky | Better Alternative |
|---|---|---|
| 5x checkout pods. | Pushes more concurrency into quota-bound provider. | Check bottleneck and cut attempts first. |
| Raise timeouts from 3 to 30 seconds. | Balloons in-flight and pools; business deadlines still break. | Enforce global/per-hop budgets; go async if contract allows. |
| Retry every 503 immediately. | Fuels feedback loops and herds. | Budgets, backoff/jitter, `Retry-After`, breakers. |
| Disable idempotency checks to boost throughput. | Duplicate charges and corrupted data. | Keep guards and reconciliation; trade peak speed for transaction safety. |
| Close incident once vendor 429s drop. | Pending users and unreconciled data remain. | Verify goodput, deadlines, unknowns, reconciliation, Monitoring. |
| Tell users to keep clicking pay. | Generates fresh load and duplicate payments. | Direct users to check order status before retrying. |

## 22. Guards for Monitoring and Resolved

### 22.1. When Can You Enter Monitoring?

Transition only once:

- Attempts/operation returned to safe bounds against baseline **and live policy**.
- Dependency errors, 429s, latency, and pool/queue saturation are controlled.
- **Logical goodput and on-time completion** recover meaningfully toward SLO—not just lower attempt RPS.
- Rejected logical demand, client timeouts, pending/unknowns, and DLQs have clear impact assessments.
- **Duplicate/missing transaction** risks carry guards, a data owner, and a reconciliation plan.
- **Monitoring owner, duration, cohort scope, recurrence triggers, and update cadence** are defined.

Monitoring is **a stability verification phase**, not a declaration of full recovery.

### 22.2. Recovery Evidence Pack

| Area | Required Evidence | Insufficient for Resolved |
|---|---|---|
| **User journey** | On-time logical operation success across affected cohorts. | HTTP 200/202 or successful-request p95. |
| **Attempt amplification** | First/retry rates, attempts/op, budgets, and policies working properly. | Falling RPS from user abandonment or total gateway blocking. |
| **Dependency** | Provider 429/5xx/timeouts, pool pending, latency, quotas within bounds. | Low app CPU or fast 503s from circuit breaker. |
| **Admission/rejections** | 429/503 impact down to acceptable level with coverage/fairness. | Healthy backend while one cohort stays blocked. |
| **Async fallout** | Retries/requeues, oldest age, DLQs, unresolved logical jobs managed per policy. | Empty main queue or zero retry attempts. |
| **Data** | Reconciliation confirms no duplicates/gaps/unknowns beyond approved criteria. | Zero new data alerts or service success logs. |
| **Segments** | Previously impacted regions, payment methods, client versions, tenants verified. | Aggregate success masking small groups. |
| **Coverage** | Representative transaction samples or valid synthetics; healthy telemetry. | Zero requests in window read as healthy. |
| **Stability** | Sufficient continuous window or business cycle with recurrence guards. | Single green metric point or 200 on rollback. |
| **Decision** | Technical Lead + data/business owners confirm; IC logs `recovered_at`/source. | Bot auto-resolving when one alert stops firing. |

### 22.3. When Must the Incident Stay Open?

If **the payment outage ended yet a batch of orders remains in unknown state** with material impact, keep the incident open or track the remaining work under explicit guarded workstreams rather than hiding it under “fully recovered.” Policies must distinguish **acceptable post-check work** from **ongoing user harm**.

If retries climb again during Monitoring, the IC returns to **RESPONDING**, checks policies, and **restarts the stability window** when continuous stability is required. Post-Resolved recurrences record new events under **reopen or linked-incident** rules without erasing prior history.

## 23. Communicating When a Retry Storm Hits Payments

Customers rarely need to know “the gateway multiplied calls 5x,” yet need to know **which features are slow/failing, that transaction states may be unclear, and how to avoid duplicate actions**.

### 23.1. Initial Update

> **09:10 — Investigating.** Some users are experiencing slow payments or missing confirmation results. Engineering is inspecting payment processing capacity and transaction accuracy. If a transaction has no final result yet, please check your order status before retrying; next update at 09:25.

### 23.2. Mitigating Update

> **09:21 — Mitigating.** We adjusted retry handling and payment processing load; slow responses are decreasing. Some earlier transactions still require final-state verification, so full recovery is not yet confirmed. Next update at 09:35.

### 23.3. Monitoring Update

> **09:42 — Monitoring.** New payment transactions are completing more steadily. The team continues verifying previously affected cohorts, pending transactions, and related data before confirming full recovery. Next update at 10:00.

### 23.4. Resolved Update

> **10:05 — Resolved.** Payments were verified back to steady operation at 10:00 after engineering adjusted request handling and completed end-to-end transaction verification. Affected transactions have been reconciled or processed under established procedures. We continue analyzing the event to prevent recurrence.

**Never publish unconfirmed root causes**, credentials, transaction references, tenant names, or unauthorized internal data risks. If scope widens, the Communications Lead must update wording and checkpoints—never leave “minor slowness” up once payment failures or confirmed duplicates emerge.

## 24. Blameless Postmortems and Systemic Improvements

A strong postmortem never stops at “engineer configured retries wrong” or “weak payment provider.” Explain **why stacked retries were permitted, who could observe true attempts, why load amplified, and which guards were missing or ineffective**.

### 24.1. Questions to Answer

1. **Impact:** how many unique users/logical operations slowed, timed out, missed deadlines, needed reconciliation, or suffered duplicate side effects?
2. **Trigger:** was onset driven by vendor slowness, network, deploy, SDK/default config, or traffic shift? What evidence and confidence?
3. **Amplification path:** how did client, gateway, SDK, DB driver, and queues retry; what was the real combined attempt bound?
4. **Feedback:** as attempts climbed, in what order did dependency latency, 429s, pool waits, and goodput shift; which were causes vs effects?
5. **Deadlines:** were per-hop timeouts and global deadlines consistent; did cancellation and `Retry-After` work?
6. **Semantics:** which operations lacked idempotency or suffered unknown outcomes, duplicates, gaps, or out-of-order effects?
7. **Observability:** why did early dashboards make RPS look like genuine demand? Were first vs retry and logical outcomes separated?
8. **Rollout:** did pre-release tests/canaries simulate vendor 429/timeouts and multi-layer retries?
9. **Incident Command:** what decisions rested on live data; were approvals and handoffs clear and informed?
10. **Mitigations:** which moves cut attempts without yet restoring business success; did rate limits/failovers create side effects?
11. **Recovery:** were data and low-traffic cohorts checked across a representative Monitoring window?
12. **Prevention:** which retry budgets, idempotency checks, guardrails, dashboards, runbooks, and game days need verifiable rollout?

**Blamelessness** still describes decisions clearly: e.g., an SDK tuned for safe reads was reused for payment captures; the gateway enabled default retries; nobody saw **end-to-end chain attempts**; alerts watched only 5xx. Effective actions fix **design/process guardrails** instead of telling people to “be more careful.”

### 24.2. Acceptance-Testable Action Items

| Gap | Concrete Action | Illustrative Owner | Verification |
|---|---|---|---|
| Missing per-hop attempts/logical op. | Instrument first vs retry, reasons, and logical outcomes per protected cohort. | Observability/checkout owners | Multi-layer retry test surfaces exact amplification on dashboards. |
| SDK and proxy both retried payment POSTs. | Clarify retry ownership, cap/disable per tier, add config review rules. | Gateway + payment owners | Fault injection proves combined payment attempts stay inside budget. |
| Synchronized retries after 503/429. | Add jitter, `Retry-After` compliance, rate caps, controlled breaker probes. | Platform/SDK owners | 10,000-simulated-client test produces zero synchronized retry spikes. |
| Timeouts blurred failed vs unknown. | Add pending/reconciliation states and end-to-end idempotency keys. | Payment/data owners | Dropped post-charge reply creates zero duplicate charges and clean ledger. |
| App scaling spiked provider 429s. | Guard autoscaling on dependency capacity and outbound concurrency budgets. | SRE/platform owners | Pod-scaling load test never lowers provider goodput. |
| Main queue empty while DLQ held orders. | Add pending/DLQ/side-effect checks to recovery checklist. | Order worker/data owners | DLQ-growth game day blocks Resolved while data remains unhandled. |
| One client version stormed silently under aggregate. | Add SLIs and sample counts by client cohort and payment method. | Mobile/observability owners | v3 fault test alerts despite low overall error rate. |
| Runbook suggested “retry more.” | Write playbooks by error class, budgets, deadlines, owners, rollbacks. | Reliability owner | Storm drill succeeds without policy guesswork. |
| Comms encouraged users to resubmit. | Draft status-check messaging and support procedures. | Comms/product owners | Unknown-payment drill avoids telling users to generate fresh charges. |

Production action items require **named owners, deadlines, priorities, tickets, and acceptance tests**. Never mark “fixed retries” complete after tweaking one config variable without testing total attempts and business outcomes.

## 25. Game Day: Controlled Retry Storm Drills

Effective drills test **detection, decisions, safe changes, communication, and recovery**—never HTTP RPS charts alone.

### 25.1. Multi-Step Scenario

1. **Baseline:** 300 logical operations/s, ~330 payment calls/s, p95 and goodput on target.
2. **Transient slowdown:** add latency to test/mock payment dependency; some attempts time out.
3. **Multi-layer retries:** enable proxy and SDK retries in test; observe amplification vs logical demand.
4. **Retry synchronization:** send 503/`Retry-After` to many simulated clients; compare herd vs jitter.
5. **Unknown business outcome:** mock payment commits then drops reply; test idempotency/ledger handling.
6. **Circuit breaker:** sustained dependency failure; confirm fail-fast and herd-free half-open probes.
7. **Admission/retry budget:** cap attempts; inspect outbound load, goodput, and rejected logical demand.
8. **Async fallout:** inject retry jobs/poison messages; verify DLQ, redrives, and duplicate guards.
9. **Dependency recovery:** relax traffic stepwise across cohorts and capacity; confirm zero secondary faults.
10. **Monitoring/Resolved:** verify 20 minutes or representative cycle, business ledger, reconciliation, comms, and handoff.

### 25.2. Additional Fault Injects

| Inject | What On-Call Must Detect |
|---|---|
| **Timeout yet charge succeeded** | Unknown outcome; query status and keep idempotency. |
| **429 with `Retry-After`** | Do not retry early; apply jitter/staggering against herds. |
| **Client v3 retries 5x, v2 retries 1x** | Isolate cohort and config rather than claiming genuine demand jump. |
| **Stacked gateway + SDK retries** | Compute tree bound and measure real attempts at payment hop. |
| **Scaling app adds DB/pool connections** | Verify downstream headroom and quotas pre-scale. |
| **Circuit breaker fail-fast** | Good p95 alongside poor user success remains ongoing impact. |
| **Queue depth zero via DLQ** | Recovery guards block false Resolved. |
| **Zero samples in one region** | Check synthetics and telemetry coverage; never call zero traffic healthy. |

### 25.3. Verification Rubric

- Team **separates logical operations from HTTP attempts** and per-hop retries.
- Records **impact, detection, and declaration timestamps** with impact/data-based severity.
- Forms sound hypotheses with **counter-evidence checks** rather than trusting raw RPS.
- Mitigations carry **owner, approver, scope, rollback, and data guards**.
- Catches **rising attempts/logical op** and avoids scaling app into quota-capped vendors.
- Prevents **duplicate side effects** on post-commit timeouts or redeliveries.
- Communications **never encourage unbounded retries**, stating update times and scope.
- Monitoring/Resolved checks **goodput, deadlines, DLQs, unknowns, and data**.
- Postmortem defines **verifiable action items** rather than blaming individuals.

Never inject mass retries, artificial vendor outages, bulk replays, or unknown charges into live customer production without isolation plans, approvals, rollbacks, and data safeguards.

## 26. Emergency On-Call Runbook

~~~text
1. CONFIRM USER IMPACT
   Logical checkout success, deadline misses, client timeouts, data risk.

2. VALIDATE SIGNAL
   Metric source, samples, window, cohorts; telemetry healthy?

3. SPLIT TRAFFIC
   New logical operations vs first/retry attempts at each hop.

4. FIND AMPLIFICATION
   Gateway, service SDK, client, broker, retry reasons and versions.

5. IDENTIFY TRIGGER & BOTTLENECK
   429/503/timeouts, vendor quota, DB pool, queue, CPU, connection wait.

6. CHECK RETRY SEMANTICS
   Max total attempts, backoff/jitter, Retry-After, deadlines, budgets.

7. PROTECT BUSINESS DATA
   Idempotency, unknown outcomes, pending, duplicates, DLQ, ledger.

8. DECLARE / ORGANIZE
   Impact-based severity; IC, Tech Lead, dependency/data owners, Comms.

9. MITIGATE SAFELY
   Scope, owner, approver, cap retries, concurrency, breakers, rollback.

10. VERIFY EFFECT
    Attempts ratio + goodput + timeouts + 429/503 + pool/queue + data.

11. RESTORE GRADUALLY
    Probe dependency, relax admission with guards, no recovery herd.

12. MONITOR & RESOLVE
    Cohort coverage, stability window, E2E, reconciliation, IC approval.

13. COMMUNICATE & LEARN
    User-impact updates, handoff, blameless postmortem, game day.
~~~

### 26.1. Incident Commander Checklist

- [ ] Separated **real transaction demand, first attempts, retry attempts, and business goodput**?
- [ ] Identified **which layers retry** (client/proxy/app/SDK/DB/queue), policies, and max **total attempts** per tier?
- [ ] Reviewed **attempts/logical or attempts/first attempts** with matching cohort/hop and sample count?
- [ ] Confirmed **trigger errors and saturation source** with evidence rather than CPU/RPS alone?
- [ ] Monitored **429/503s, timeouts, `Retry-After`, circuit breakers, and budget exhaustion**?
- [ ] Enforced **idempotency, stable references, pending/unknown tracking, and reconciliation** on writes?
- [ ] Checked **client deadlines and per-hop timeouts** before tuning retry counts?
- [ ] Attached **owner, approver, scope, rollback, expected impact, and checkpoint** to every mitigation?
- [ ] Measured **rejected or incomplete valid demand** when capping retries/admission?
- [ ] Evaluated **dependency headroom/quotas, sessions, and consistency** before scaling/failing over?
- [ ] Audited **retry queues, in-flight items, DLQs, and duplicate/missing side effects**?
- [ ] Verified every **region, payment method, client version, and critical tenant** previously impacted?
- [ ] Defined **window, watcher, sample coverage, and return-to-RESPONDING triggers** for Monitoring?
- [ ] Confirmed **Resolved from business E2E and reconciliation**, not merely lower attempt RPS?
- [ ] Published **impact, status-check guidance, and next update time** via Communications Lead?
- [ ] Assigned **owners and acceptance tests** in the postmortem for missing guardrails?

## 27. Common Mistakes

| Mistake | Why Wrong | Replace With |
|---|---|---|
| **High RPS = more customers.** | Each logical operation may emit multiple attempts. | Per-hop first/retry counts and unique business operations. |
| **Each library retries 3 times so total is 3.** | Stacked retries across tiers multiply calls. | End-to-end bounds, single policy owner, global/local budgets. |
| **Retry every 5xx immediately.** | 5xx may persist or signal overload. | Error classification, backoff/jitter, deadlines, circuit breakers. |
| **Retry 429 right away.** | Worsens rate-limit pressure. | Honor `Retry-After`, quotas, jitter, budgets. |
| **Timeout means the charge never happened.** | Response may drop after commit. | Idempotency, status inquiries, reconciliation. |
| **Raising timeouts eliminates errors.** | Grows in-flight/pools while still breaching deadlines. | Global deadlines, per-hop budgets, async paths if valid. |
| **Adding pods expands every dependency.** | Vendor/DB quotas never scale with app pods. | Check bottleneck and concurrency budgets. |
| **Lower p95 post-breaker = recovered.** | Fast 503s pull aggregate latency down. | Logical goodput, on-time success, errors/rejections. |
| **Budget exhausted means system healthy.** | Blocked retries produce zero business wins. | Monitor pending/failures and UX. |
| **Moving jobs to DLQ means done.** | Thousands of business operations remain unfinished. | DLQ owners, idempotent redrives, reconciliation. |
| **Zero requests in cohort = healthy cohort.** | Traffic rerouted or telemetry broken. | Sample coverage, synthetics, E2E checks. |
| **Dividing multi-hop traffic sum by orders.** | Fan-out and mismatched windows skew denominators. | Same-hop, same-cohort correlation IDs with clear semantics. |
| **Replaying entire event stream after timeout.** | Duplicate side effects, overload, ordering breaks. | Audit committed work, scoped replay, dedup, approval. |
| **Disabling all retries permanently.** | Loses resilience against genuine transient faults. | Error-classified retries with deadlines/budgets and success tracking. |
| **Blaming someone for “enabling retries wrong.”** | Overlooks SDK defaults, missing budgets, rollout tests. | Blameless RCA fixing guardrails, visibility, and organization. |

## 28. Self-Check Exercises and Answers

### Exercise 1 — Three-Tier Amplification

Client allows max 3 total attempts, gateway allows max 2 per client attempt, and payment SDK allows max 2 per gateway attempt. When everything hits payment and fails continuously, what is the upper bound on payment calls per logical checkout?

**Answer:** \(3\times2\times2=12\) calls/logical checkout worst case. This is an **upper bound**, not guaranteed in practice; deadlines, backoffs, and aborts can trim it. Measure attempts at the payment hop to confirm.

### Exercise 2 — Do Not Confuse Attempts with Users

A system serves 300 logical operations/s; outbound payment jumps from 330 to 1,500 calls/s while logical demand holds steady. Can we conclude user traffic grew ~4.5x?

**Answer:** **No.** Outbound calls jumped ~\(1500/330\approx4.55\times\) while logical demand stayed flat. Investigate retry amplification, fan-out, SDK/proxy policies, and dependency errors.

### Exercise 3 — Calculating Attempts / First Attempts

In a window measured cleanly at one hop, payment records 300 first attempts/s and 1,200 retry attempts/s. Roughly what is attempts/first attempts?

**Answer:** \((300+1200)/300=5\). This is a **single-hop windowed proxy**, not an exact cohort factor if retries span older operations.

### Exercise 4 — “3 Retries” vs “3 Attempts”

One doc says `max_retries=3`, another says `max_total_attempts=3`. If the initial attempt is separate in `max_retries`, how many total calls does each allow?

**Answer:** `max_retries=3` permits **4 calls** (1 initial + 3 retries); `max_total_attempts=3` permits **3 calls**. Verify exact library contracts/configs before deploying.

### Exercise 5 — Failure Expectation in a Simple Model

With independent per-attempt failure probability 0.6 and 3 max total attempts, what is the expected attempt count in the idealized model?

**Answer:** \(1+0.6+0.6^2=1.96\). **Never use this as a live storm forecast**, since failures on a shared dependency correlate and retries worsen capacity/failure rates.

### Exercise 6 — Should We Retry After Deadline Expiration?

A client has 200 ms left before deadline, while the next payment attempt can take up to 700 ms per contract plus 100 ms minimum backoff. Should it retry?

**Answer:** **No** under a global deadline policy. Time budget is exhausted; return an appropriate status and manage pending/unknown state if upstream side effects remain unverified.

### Exercise 7 — HTTP 429 and `Retry-After`

A provider returns HTTP 429 requesting retries **not before 10 seconds**. The client retries at second 1. What went wrong?

**Answer:** It violates flow-control signaling and worsens overload. Honor the minimum timestamp, add jitter **without calling early**, respect budgets/deadlines, and halt or transition state if the deadline expires first.

### Exercise 8 — Thundering Herd

10,000 clients time out together and retry at exactly 5 seconds. Why can fixed exponential backoff still trigger a storm?

**Answer:** Clients **synchronize** and hit the server at the exact same instant, creating a secondary spike. Add jitter/staggering, rate/concurrency budgets, circuit breakers, and dependency relief.

### Exercise 9 — Charge Succeeded Yet Response Timed Out

Payment provider committed the charge, the response dropped, and checkout saw a read timeout. Should checkout create a brand-new payment request with a new ID?

**Answer:** **No.** Checkout faces an unknown outcome; query/reconcile via a **stable idempotency key / business reference** instead of launching a fresh payment risking a double charge.

### Exercise 10 — Circuit Breaker Makes p95 Look Better

Post-breaker, completed-response p95 drops from 2.5 seconds to 30 ms while 40% of checkouts get 503. Can we declare recovery?

**Answer:** **No.** Fail-fast makes error responses fast while logical success, deadline misses, and rejected demand stay poor. That is containment at best, not user recovery.

### Exercise 11 — Scaling App When Vendor Quota Exhausts

Provider handles ~600 useful calls/s; payment attempts sit at 1,200/s and gateway 429s climb. Does 5x-ing checkout pods guarantee recovery?

**Answer:** **No.** Scaling the app adds zero provider quota and can multiply pools/concurrency, worsening the storm. Cut retries, cap concurrency/quotas, enforce retry budgets, and check true capacity first.

### Exercise 12 — Calculating a Retry Budget

An illustrative policy grants up to 100 extra retry attempts per 1,000 first attempts in an interval. If 300 initial attempts time out, can all 300 retry immediately?

**Answer:** **No under the illustrative budget.** At most 100 retries are allowed within that budget, allocated by policy/priority/deadline; 10% is an example rather than a universal constant.

### Exercise 13 — Queue Retries vs Business Success

100 logical orders each run three attempts: failing twice and succeeding on the third try. Find total attempts, retry attempts, and logical successes.

**Answer:** **300 attempts**, **200 retry attempts**, and **100 logical successes**. Calling 300 orders succeeded or treating 200 retries as 200 new orders is wrong.

### Exercise 14 — DLQ Is Not Success

Main queue drops to 0 after moving 5,000 payment jobs to the DLQ; many customers lack confirmations. Can we mark Resolved?

**Answer:** **No** while business impact remains unmanaged under guards. Inventory the DLQ, assign owners, inspect payment states, run idempotent redrives, and reconcile before confirming recovery.

### Exercise 15 — Cohort-Aligned Before/After Comparison

A dashboard divides retries in 09:10–09:15 by new logical operations in 09:10–09:15, yet many retries belong to orders accepted at 09:00. Is this an exact attempts/logical-operation factor?

**Answer:** **No.** It is a rate ratio skewed by cross-window backlogs/retries. For exact cohort factors, join attempts belonging to **the exact logical operations accepted in that cohort**.

### Exercise 16 — One Payment Method Failing

A retry storm hits only region A card payments (3% of traffic) while overall checkout p95 stays normal. Can it be ignored because aggregates look healthy?

**Answer:** **No.** Inspect deadline success, timeouts, duplicates/unknowns, and cohort impact; severity depends on business value and risk, not raw traffic share.

### Exercise 17 — Calculating Incident Milestones

Impact starts 09:02, detected 09:05, declared 09:08, mitigation starts 09:15, Monitoring 09:40, Resolved 10:00, notice 10:05, Closed 10:15. Find detection delay and impact-to-recovered duration.

**Answer:** Detection delay **3 minutes**; 09:02 to 10:00 is **58 minutes**. Mitigation, public update, and Closed milestones stay separate rather than defining impact end.

### Exercise 18 — Retries Drop Yet Recovery Remains Incomplete

Post-cap, outbound calls return near baseline, and CPU plus DB pools look fine. Yet 20% of new transactions miss deadlines and some charges sit unknown. Can we move to Resolved?

**Answer:** **Not yet.** Investigate residual causes, logical goodput/deadlines, dependencies, pending/unknowns, and reconciliation. Lower load amplification is **mitigation**, not proof that user experience and data recovered.

## 29. Conclusion

**A retry storm is a load-control and business-correctness problem—never just an HTTP error chart.** One logical operation can expand into many attempts across clients, gateways, service SDKs, and queues. When dependencies slow down, those attempts eat capacity, spike timeouts, and spawn further retries—a positive feedback loop that must be **detected via real demand, per-hop attempts, retry reasons, saturation, and business outcomes**.

Proper retries require **error classification, capped attempts, global deadlines, jittered backoff, retry budgets, and idempotency/reconciliation**. Circuit breakers, backpressure, admission control, bulkheads, failover, and scaling help only when matched to the real bottleneck with guards for rejected users and duplicate-risk data.

During incidents, the Incident Commander coordinates amplification-cutting moves with named owners, approvals, checkpoints, and rollback paths. **Never declare recovery merely because attempts, p95, or CPU dropped**: confirm logical operations finish on time, impacted cohorts are served, unknowns/DLQs are safely handled, data reconciles, and Monitoring holds steady. Afterward, blameless postmortems, runbooks, and game days turn dangerous retry loops into bounded, observable, dependable resilience.
