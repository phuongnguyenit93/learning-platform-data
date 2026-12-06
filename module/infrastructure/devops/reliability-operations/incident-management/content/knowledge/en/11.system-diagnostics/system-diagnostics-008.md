# Recognize Retries, Timeouts, and Cascading Failures in Distributed Systems

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish **client/gateway timeouts**, **overall deadlines**, **per-attempt timeouts**, **retries**, and **cascading failures**; explain why one user request can generate many downstream calls.
- Trace propagation paths from a slow or failing dependency to **queueing, connection/thread pool exhaustion, retry amplification, circuit breakers, load shedding**, and user-journey failures.
- Gather evidence from **business SLIs, metrics, structured logs, distributed traces**, and change history to separate symptoms, triggers, and amplifying factors.
- Evaluate retry safety using **idempotency, request deadlines, retry budgets, exponential backoff with jitter, concurrency limits**, and indeterminate outcomes after timeouts.
- Propose mitigation options within **Incident Command**, identify stop conditions, communicate certainty accurately, and verify recovery across both synchronous paths and asynchronous business states.
- Turn analysis into improvements in **runbooks, resilience testing, game days, and blameless postmortems**.

## 1. The Problem: One Local Fault Can Become a System-Wide Incident

Suppose a user clicks **Place Order**. Checkout calls inventory to reserve stock. Inventory suddenly slows down due to database lock waits, so checkout times out and retries. Additional attempts create no new users, yet still consume inventory connections, CPU, and queue slots. As inventory slows further, more checkouts time out and retry. Even requests that were initially healthy begin waiting longer.

That is an example of **retry amplification** leading to **cascading failure**: distress in one component overloads other resources or components, expanding impact scope and duration far beyond the initial fault.

In the `DEVOPS_INCIDENT_MANAGEMENT` module, the goal is not merely finding a `timeout` log line. Responders need to know:

1. **What are users experiencing?** Checkout timeouts, unconfirmed orders, uncertain payments, or only a secondary request lagging?
2. **At which boundary do timeouts occur?** Client, reverse proxy, checkout, inventory, database, or provider?
3. **How many attempts occur per logical operation?** Multiple downstream requests may stem from one user action.
4. **Are retries aiding recovery or amplifying the incident?** Measure additional successful outcomes vs. total attempts and actual load.
5. **Which mitigation reduces impact most safely?** Throttle traffic, pause harmful retries, isolate dependencies, or roll back changes per runbook and authority.
6. **Has the system truly recovered?** Beyond green HTTP rates, check pending transactions, final states, and duplicate-processing risks.

> **Principle:** A timeout is a wait limit at a boundary—it **does not prove the downstream operation failed or was rolled back**. A retry is an active operation with cost and potential side effects, not a "free" reliability booster.

## 2. Vocabulary to Distinguish When Reading Logs and Traces

| Concept | Operational Meaning | Common Signals | Easy Misinterpretation |
| --- | --- | --- | --- |
| **Connection timeout** | Failed to establish connection within limit | TCP/TLS connect or pool acquire timed out | Does not prove server executed the request |
| **Per-attempt timeout** | Single call to a dependency exceeded its limit | `inventory attempt=2 timed_out` | Unclear whether dependency finished after caller gave up |
| **Overall deadline** | Maximum time budget for the entire operation | `deadline_exceeded` even when per-attempt timeout is larger | Retrying near deadline expiration is usually futile |
| **Gateway timeout** | Proxy/gateway waited on upstream past its limit | Commonly HTTP `504` | Does not mean upstream returned 504; gateway may generate it |
| **Upstream 5xx** | Backend server returned an error response | HTTP `500`/`502`/`503` depending on context | Not every 5xx should be retried or shares one cause |
| **Rate limit / overload** | Service rejects calls to protect capacity | `429`, `503`, retry hints, or limit metrics | Check contract; immediate retries worsen overload |
| **Retry attempt** | New try for the same logical operation | `attempt_no`, `retry_reason`, `backoff_ms` | 3 attempts = 1 initial try + 2 retries |
| **Retry storm** | Many clients retry together, spiking load | Downstream RPS climbs while user RPS barely changes | Downstream RPS no longer reflects user volume |
| **Cascading failure** | Faults/load spread from one dependency to many | Pool waits, growing queues, timeouts across services | Open circuit breaker may be a defense, not root cause |
| **Unknown outcome** | Caller timed out; unclear whether side effects committed | Client sees error, payment/order final state unclear | Retrying may double side effects without idempotency |

**Note on HTTP codes:** `504 Gateway Timeout` is a standard HTTP status code; `499` is a logging status used by certain proxies when clients close connections, **not a universally standardized HTTP code**. Check whether the server/proxy emitted a code on the wire or only logged it internally.

### 2.1. An Overall Deadline Is Not Per-Hop Timeout

An operation may have a user patience bound, gateway budget, handler deadline, connect timeout, and per-call wait limit. Together these form a **time-budget tree**, not independent knobs to tune arbitrarily.

Hypothetical example:

```text
Client max wait:            3,000 ms
  Gateway budget:           2,500 ms
    Checkout deadline:      1,900 ms
      Inventory attempt timeout: 900 ms
      Config: 1 initial + max 2 retries
      Configured backoff: 150 ms, then 350 ms
```

If all three attempts consume the full 900 ms, total call and wait time alone reaches:

```text
3 × 900 + 150 + 350 = 3,200 ms
```

**3,200 ms exceeds checkout's 1,900 ms deadline.** This retry plan cannot finish on time in the worst case. The runtime may cancel attempts once the caller's deadline expires, yet **caller cancellation does not guarantee downstream stopped processing**.

Design rule: before each attempt, check remaining **parent deadline**, reserve overhead for result handling, and retry only when enough time remains. Never grant a fresh 900 ms timeout when most of the 1,900 ms budget is already spent.

### 2.2. Timeout Does Not Mean Execution Failed

A payment provider might **already have recorded the transaction** while its response arrived too late. The client sees a timeout and does not know whether payment succeeded. Immediately submitting a new payment with a new business identifier creates double-charge risk.

Separate clearly:

- **Known transport/result failure:** e.g., connection never established and reliable evidence shows request never left.
- **Unknown result:** request may have been sent, processed, or committed while the response was lost.
- **Final business outcome:** state reconciled via idempotency contract, status query, or verified webhook.

When the outcome is unknown, the safe action is usually **querying/reconciling by operation or idempotency key**, rather than automatically initiating a new business transaction.

## 3. When Do Retries Help vs. Hurt?

### 3.1. Separate Transient Errors from Persistent Failures

| Signal | Consider Retrying? | Mandatory Conditions |
| --- | --- | --- |
| Transient connection reset, brief upstream blip | **Possibly** | Remaining deadline, attempt cap, proper idempotency, no load piling |
| `429` or `503` with `Retry-After` | **Per contract** | Respect overload/rate-limit hints and deadline; may skip immediate retry |
| Certain gateway `502`/`504` | **Cause-dependent** | Check potential side effects and overload state |
| Bad schema, `400`, or invalid input | **Normally no** | Fix request/contract; repeating is futile |
| `401`/`403` | **Never blindly retry** | Handle auth/authz via designed refresh/reauth flow |
| Intentional business rejection | **No** | Surface proper outcome; avoid turning into a retry storm |
| Timeout on side-effecting call | **Only with safety mechanisms** | Idempotency, transaction states, reconciliation process |
| Saturated service, rising pool wait/queues | **Often reduce retries** | Weigh true recovery benefit against added load |

There is no universal "retry every 5xx" rule. Transience, safe repeatability, retry counts, and remaining time depend on each API's contract and **live incident impact**.

### 3.2. Retry Amplification and Multi-Layer Fan-Out

Suppose a user initiates one logical checkout. Checkout calls service A, A calls B, and B calls DB; **each of the three call layers** allows up to 3 attempts (initial + 2 retries). In extreme cases, nested retries can generate up to:

```text
3 × 3 × 3 = 27 calls at the deepest layer for one inbound operation
```

This is an **illustrative bound for nested structures**, not a claim every system hits 27×; deadlines, fail-fast steps, where failures occur, and fan-out branches alter real multipliers. Still, the math shows why every team adding "2 retries to be safe" makes the whole system fragile.

In real systems, clarify **who owns the retry policy** and which layers should propagate errors instead of retrying. Multi-branch or batch calls multiply RPCs further; measure **attempts per logical operation**, not just inbound request volume.

### 3.3. Backoff, Jitter, and Retry Budgets

**Exponential backoff** spaces out wait intervals across attempts; **jitter** adds randomness so clients do not synchronize spikes. A **retry budget** caps retry overhead relative to current traffic/capacity, complementing fixed attempt limits.

Illustrative model, **not a one-size-fits-all policy**:

```text
wait_cap = min(max_backoff, base_backoff × 2^(retry_index - 1))
wait     = random_uniform(0, wait_cap)  # full jitter
```

Required safeguards:

- **Maximum attempt caps** and total-time caps tied to the parent deadline.
- **Caller/service retry budgets** to avoid unbounded multi-layer retries.
- **Jitter** to break synchronization; never treat backoff as a substitute for concurrency limits.
- **Respect server hints**, such as `Retry-After` when appropriate; if required wait exceeds user deadline, return a controlled response instead of hanging indefinitely.
- **Metrics by retry reason** and attempt outcome to evaluate whether retries actually improve success.

Under overload, retries often fail to lift success rates and only shrink useful throughput. **Reducing or disabling retries on a specific path** can be a valid mitigation, subject to runbooks, authority, and business-impact review.

### 3.4. Idempotency Does Not Mean "Everything Is Safe to Repeat"

A read-only status check is typically safer to retry than **charging money, creating orders, reserving inventory, or sending notifications**. Even reads consume resources, however, and `GET` endpoints are sometimes implemented with non-safe side effects.

For side-effecting operations:

1. Attach a **logical operation ID** and **idempotency key** with an explicit scope, e.g., one payment intent.
2. Store and look up outcomes by key, even after caller timeouts.
3. Reuse the **exact same key across retry attempts** of the same operation; never generate a fresh key per retry.
4. Handle concurrent attempts sharing a key via atomic/transactional locks.
5. Define key expiration and reconciliation for indeterminate outcomes, especially with duplicate webhooks or broker redeliveries.

**Correlation IDs stitch telemetry; they do not replace idempotency keys.** Two attempts sharing a correlation ID do not prevent downstream from executing side effects twice.

### 3.5. Circuit Breakers, Bulkheads, Queues, and Load Shedding

| Mechanism | Goal | Observed Behavior When Active | Cautions |
| --- | --- | --- | --- |
| **Circuit breaker** | Curb calls to a failing dependency to fail fast and probe recovery safely | Circuit-open/rejected rate rises; caller latency may drop | Fast errors are still user errors; open circuit can be a **protective effect**, not the trigger |
| **Bulkhead / concurrency limit** | Stop one dependency from exhausting resources of other flows | In-flight hits cap; requests wait or get rejected | Caps set too low cause fail-fast even when downstream is healthy |
| **Load shedding / admission control** | Reject or defer excess load to protect useful throughput | 429/503, ingress queues, or rejection ratios | Needs business priority rules and clear user messaging |
| **Bounded queue / backpressure** | Prevent unbounded task accumulation | Queue depth/age, wait time, accept/reject ratio | Full queues push errors back to users; need DLQ/reconciliation |
| **Timeout / deadline propagation** | Avoid doing work past caller's useful lifetime | Deadline exceeded, cancelled, remaining budget | Cancellation is best-effort; does not guarantee transaction rollback |

These mechanisms **do not cure every root cause**. They **limit blast radius** and may shift how errors manifest: instead of waiting 5 seconds and timing out, users get a fast 503. Evaluate mitigations by **overall SLIs and user outcomes**, not merely the latency of rejected calls.

## 4. How Do Cascading Failures Unfold?

### 4.1. Propagation Model

```mermaid
flowchart TD
    A[DB lock wait or slow downstream] --> B[Inventory RPC latency rises]
    B --> C[Checkout per-attempt timeout]
    C --> D[Caller retries multiple times]
    D --> E[Inventory RPS and in-flight grow]
    E --> F[Connection pools/threads/queues saturate]
    F --> B
    F --> G[Healthy requests also wait]
    G --> H[Gateway deadline exceeded / 504]
    H --> I[User checkout fails or state unclear]
    J[Circuit breaker / load shedding] -. limits load .-> E
    J --> K[Fail fast and contain blast radius]
```

This diagram illustrates **one plausible mechanism**, not proof every timeout incident follows this exact loop. A service might slow due to network loss rather than DB locks, or upstream might time out on DNS before sending requests. Measure each dependency edge directly.

A dangerous property here is **positive feedback**: high load raises latency → latency triggers timeouts → timeouts trigger retries → retries add load. Without limits, systems struggle to self-recover even after the initial fault subsides.

### 4.2. Separate User Load from System-Generated Load

Assume 300 logical checkouts/minute steady:

| Illustrative Phase | Logical Checkouts / min | Inventory Attempts / Checkout | Inventory Calls / min (Est.) |
| --- | ---: | ---: | ---: |
| Normal | 300 | 1.0 | 300 |
| During retry storm | 300 | 2.4 | 720 |

**User traffic is unchanged**, yet inventory must handle **420 extra calls/minute**. If retries run from async jobs at different times than new checkouts, multiplication is only an intuitive estimate; accurate measurement links attempts to logical operations within aligned windows.

When reading graphs, never conclude "traffic exploded" solely from inventory RPS. Separate:

- **New logical operations** at the user edge.
- **Total attempts** downstream, including retries/hedges.
- **Unique operations completed** and final failures.
- **Concurrency/in-flight** and queue wait time.
- **Offered load, rejected load**, and genuinely completed throughput.

### 4.3. Queueing and Saturation

When arrivals exceed sustainable processing speed, queues grow. Long queues inflate response times even when service execution itself hasn't slowed much. Low CPU **does not rule out saturation**: services can stall on locks, pool acquires, I/O, or downstream calls.

Inspect together:

| Metric | Question Answered | What Not to Infer Hastily |
| --- | --- | --- |
| In-flight / concurrent requests | How many operations hold resources? | Does not mean all are running CPU |
| Connection pool wait | How long callers wait for a slot? | Does not mean downstream itself is slow |
| Queue depth / oldest age | Are tasks piling up and how long waiting? | Does not specify producer surge vs. consumer drop |
| p50/p95/p99 duration | How has latency distribution shifted? | High p95 alone doesn't pinpoint the bottleneck |
| Attempt count / retry reason | How much internal load comes from retries? | Do not mistake for user requests |
| Rejected / circuit-open count | Where is the system defending itself? | Not necessarily the incident trigger |
| Business completion SLI | Did journeys actually succeed on time? | Does not replace transaction consistency checks |

**Little's Law** applies under steady-state conditions: average items in the system roughly equal arrival rate times average time in the system, **L ≈ λ × W**. During rapidly growing backlogs, the system is **not in steady state**; do not use the formula as an exact queue-length predictor mid-overload.

### 4.4. Cascading Timeouts Do Not Mean All Failures Happen Simultaneously

A single request might:

1. Wait 400 ms in a checkout pool.
2. Send an inventory attempt, timing out at 900 ms.
3. Start a retry after backoff with **almost no overall deadline left**.
4. Hit gateway's 2,500 ms limit, returning 504.
5. Have inventory keep processing the old attempt or commit a reservation anyway.
6. Trigger async updates to the order after the user already saw an error.

This timeline shows why **per-hop and per-attempt timestamps** matter rather than staring at one gateway 504. A proxy logging 504 is a **symptom at the proxy boundary**, not proof inventory "returned 504." Likewise, client disconnect does not mean workers stopped.

## 5. Observing with Metrics, Logs, and Distributed Traces

### 5.1. Telemetry Fields to Standardize

A structured log per attempt might contain:

```json
{
  "event_time_utc": "2026-12-01T07:08:14.820Z",
  "service": "checkout-api",
  "version": "v3.2",
  "region": "region-A",
  "route": "POST /checkout",
  "dependency": "inventory-service",
  "correlation_id": "c_a913de",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "span_id": "00f067aa0ba902b7",
  "logical_operation_ref": "op_2084",
  "attempt_no": 2,
  "retry_reason": "per_attempt_timeout",
  "attempt_duration_ms": 900,
  "remaining_budget_ms": 310,
  "outcome": "timeout"
}
```

This is an **illustrative example**; shortened IDs do not reflect production ID generation. Log enough to:

- Join multiple attempts of **the same operation**, separating retries from distinct users.
- Know whether timeouts hit **connect, pool acquire, transport/read, or overall deadline**.
- See **remaining budget when deciding to retry** and why an attempt ran or didn't.
- Compare version, region, route, dependency, and timestamps.
- Mask/redact PII, payment credentials, tokens, and sensitive payloads.

Logs showing only `exception=TimeoutException` without dependency, stage, attempt, deadline, and timestamps invite blaming the wrong service.

### 5.2. Traces Must Show Individual Attempts Instead of One Vague Span

```mermaid
sequenceDiagram
    participant U as User
    participant G as Gateway
    participant C as Checkout
    participant I as Inventory
    participant D as Inventory DB
    U->>G: Checkout request
    G->>C: Forward + deadline
    C->>I: Reserve attempt #1
    I->>D: Query / lock wait
    Note over C,I: Caller per-attempt timeout
    C->>C: Backoff, check remaining deadline
    C->>I: Reserve attempt #2
    I->>D: Query competing for same capacity
    Note over G,C: Parent deadline near expiration
    G-->>U: Gateway timeout (504)
    Note over I,D: Attempt may continue or stop; verify outcome
```

In tracing, distinguish **logical operation spans** from **per-attempt client spans**; annotate retry reason, attempt number, error category, and timeout budget. Depending on SDKs, retry spans may sit as children of a logical span or an equivalent structure; identical layout is not mandatory across all libraries.

Compare error traces with healthy traces on **the same route, region, and version**. Sample multiple requests because tracing uses sampling; a single trace cannot tell system-wide failure rates. Missing spans also never prove no RPC was sent.

### 5.3. Illustrative PromQL Queries

**Assuming** the system exports the metrics below. Adjust names, labels, and units to actual instrumentation; queries support observation and **do not prove causation**.

Checkout HTTP 5xx rate by region and version:

```promql
sum by (region, version) (
  rate(http_server_requests_total{
    service="checkout-api",
    route="/checkout",
    status_code=~"5.."
  }[5m])
)
/
clamp_min(
  sum by (region, version) (
    rate(http_server_requests_total{
      service="checkout-api",
      route="/checkout"
    }[5m])
  ),
  1e-6
)
```

If an error series does not exist for a cohort, division may **omit the series** rather than show 0. Cross-check request counts and client-reported 4xx/timeouts; HTTP 5xx misses some business failures.

Inventory p95 latency with **classic histogram**, in seconds:

```promql
histogram_quantile(
  0.95,
  sum by (le, region) (
    rate(rpc_client_duration_seconds_bucket{
      caller="checkout-api",
      peer="inventory-service"
    }[5m])
  )
)
```

Do not average regional p95s to obtain an overall p95; merge histogram buckets properly. If the metric measures per-RPC attempts, this p95 is not logical checkout completion p95.

Inventory calls per logical checkout, **used only as a same-window estimate**:

```promql
sum by (region) (
  rate(inventory_rpc_attempts_total{
    caller="checkout-api"
  }[5m])
)
/
clamp_min(
  sum by (region) (
    rate(checkout_operations_started_total{
      service="checkout-api"
    }[5m])
  ),
  1e-6
)
```

This ratio skews when retries from older checkouts fall into the new window, or when one checkout legitimately makes multiple inventory calls. For **true attempts per operation**, measure by logical operation ID while considering sampling, fan-out, and varied retry flows.

Requests rejected by circuit breakers or expired deadlines by service:

```promql
sum by (service, dependency, reason) (
  rate(outbound_requests_rejected_total{
    dependency="inventory-service"
  }[5m])
)
```

This assumes rejection reasons live in a `reason` label; otherwise inspect logs/traces or add instrumentation post-incident. Never use correlation ID or request ID as Prometheus labels due to high cardinality.

### 5.4. Questions to Ask When Seeing Many Timeouts

| Diagnostic Question | Priority Evidence | Result That Changes Decisions |
| --- | --- | --- |
| Where did timeouts start? | Span timelines, pool/connect/read outcomes, proxy logs | Selects right dependency to inspect |
| Did user load surge or did retries amplify load? | Logical checkout rate vs. inventory attempts | Cut retries / cap fan-out if amplification |
| Is downstream serving any requests? | Successful throughput, queue depth, pool wait | Separates total outage from partial overload |
| Did timeout occur before sending request? | Connect/TLS metrics, client instrumentation | Gauges side-effect risk and reconciliation scope |
| Is traffic being actively shed? | 429/503, circuit-open, load-shed counters | Evaluates guardrails and user impact |
| Does cancellation reach downstream? | Cancelled spans/logs, server completion, DB state | Checks for orphaned work post-timeout |
| Did actions improve business SLIs? | Checkout completion, pending, final transactions | Gate recovery confirmation on full criteria |

## 6. Safe Real-Time Diagnostic Procedure

### Step 1. Measure User Impact and Classify Severity

Record the broken journey, end-to-end success rate, payment/order states, regions/versions, symptom onset (**T0**), and telemetry uncertainty. Follow organizational severity policy rather than picking a universal 504 percentage threshold.

**Distinction:** HTTP `504` is a proxy signal, yet client timeouts, abandonments, or pending orders may not show up as 5xx.

### Step 2. Map the Path and Locate Timeout Boundaries

From several failing operations and comparable healthy ones, stitch correlation/trace IDs across gateway, checkout, inventory, and database. Record connect, pool acquire, attempt timeout, and deadline alongside timestamps and versions. Watch for clock skew, ingest lag, and sampling.

If a request reached the server and timed out at the caller, **the outcome may be unknown**. Never re-test with real non-idempotent transactions.

### Step 3. Compare Logical Load Against Attempt Load and Saturation

Plot together inbound checkout RPS, inventory RPC attempts, attempts/operation, errors/timeouts by stage, active requests, pending queues, pool wait, p95/p99, and successful throughput. Look for the **earliest divergence point**: did upstream traffic climb first, or did downstream slow before attempts exploded?

### Step 4. Classify Three Phenomenon Layers

- **Symptoms:** user timeouts, gateway 504s, pending orders, elevated inventory p95.
- **Candidate triggers / initial conditions:** rising DB lock waits, higher provider latency, timeout rollout, campaign surge.
- **Contributing / amplifying factors:** multi-tier retries, misaligned budgets, missing jitter, unbounded pools, absent backpressure, misconfigured circuit breakers.

Verify all of these; **coinciding with a deploy does not make the deploy root cause**.

### Step 5. Test Hypotheses with Predictions and Counter-Evidence

Example:

> **H1:** Inventory slowed due to lock contention before the retry storm. If true, lock waits and inventory p95 must climb before attempts/checkout; non-retried requests should also slow down. **Weakening evidence:** lock waits are normal and latency rises only after retry RPC volume increases.
>
> **H2:** Checkout retries amplified the incident. If true, attempts/checkout rise while inbound checkouts do not increase proportionally; pool waits and cascading errors climb alongside. Safely capping retries should drop downstream load and waiting requests. **Weakening evidence:** attempts stay flat, or retries generate enough extra successes to offset cost without worsening saturation.

Both hypotheses **can hold together**: a trigger creates initial slowness, and retry design magnifies impact. Use language like "supported," "weakened," and "insufficient evidence" instead of prematurely locking onto one cause.

### Step 6. Select Mitigation by Impact and Risk

In severe incidents, the IC can coordinate mitigation **before** every detail is analyzed. Options depending on system and runbooks:

- Disable or reduce a harmful retry layer, pause a retry-policy rollout, or roll back an evidenced change.
- Throttle **new load** or apply business-prioritized load shedding; honor `Retry-After` instead of hammering overloaded dependencies.
- Bound concurrency, isolate pools, and configure sensible circuit breakers to contain propagation.
- Remediate initial slowness, e.g., clear lock contention via approved procedures; never run risky production queries or edits on a hunch.
- Prioritize data correctness on side-effecting paths; verify idempotency before any manual replay/retry.

**Never** raise timeouts, scale replicas, trip circuit breakers, or turn off retries blindly: each alters wait times, queue capacity, downstream load, or visible error rates. Require an owner, guardrails, authority, stop conditions, and reversibility.

### Step 7. Verify Recovery, Then Investigate Deeply

Post-action, observe matching routes/cohorts over a sufficient window:

- Did checkout completion rate, p95/p99, and errors return to business thresholds?
- Did attempts/operation, pool wait, in-flight, queue depth, and circuit-open counts drop?
- Were any client-timed-out transactions **late successes** server-side?
- Do pending orders, uncertain payments, duplicate reservations, or DLQ entries need reconciliation?
- Does the system remain stable as controlled traffic returns?

Only when user outcomes stabilize and backlogged items have remediation plans does the IC confirm recovery status. Detailed root-cause work, retry-policy fixes, and load tests belong in postmortems and subsequent drills.

## 7. Hypothetical Case Study: Retries Amplify an Inventory Lock-Wait Incident

> **All metrics, timestamps, version names, and numbers below are hypothetical.** They are designed to practice reasoning, not represent real configs or standard SLOs.

### 7.1. Architecture and Related Changes

A checkout service calls inventory to reserve stock; inventory reads and updates part of its database. Checkout then waits for the result before recording the order and proceeding to payment.

```mermaid
flowchart LR
    U[Customer] --> G[Gateway]
    G --> C[Checkout API]
    C --> I[Inventory Service]
    I --> D[(Inventory DB)]
    C --> O[(Order state)]
    C --> P[Payment workflow]
```

Normally, inbound checkouts run around **300 logical operations/minute**. Inventory p95 is about **0.18 seconds**, most checkouts call inventory once, and checkout completion hits roughly **99.2%** within the business deadline.

- **14:02:** Inventory DB experiences rising lock waits due to a batch write job; **candidate trigger**. Deep contention causes must be checked without blaming the batch operator.
- **14:03:** A new retry policy in checkout enables in region A, allowing up to **3 attempts** instead of one—an **amplifying** factor once downstream slows.
- **14:05:** Inventory p95, pool wait, and attempts/checkout climb; gateway starts emitting 504s.
- **14:09:** Alert flags falling completion SLI; IC coordinates response.
- **14:16:** Per runbook and after checking idempotency/capacity, the team reduces the retry policy in region A.
- **14:21:** DB team resolves contention using an approved procedure.
- **14:35:** After monitoring and reconciling stuck transactions, recovery is confirmed per business criteria.

Distinguish **T0 of degradation** from **T_detect**: if metrics show inventory slowed at 14:02 while completion SLI started dropping at 14:05, user-impact T0 is around 14:05; the 14:09 alert arrived later, and the 14:03 retry change must not be automatically called the root trigger.

### 7.2. Measurements Before, During, and After Two Mitigations

| Hypothetical Metric | Baseline 13:50–14:00 | Incident 14:06–14:16 | Post-Retry Reduction 14:17–14:21 | Recovery 14:25–14:35 |
| --- | ---: | ---: | ---: | ---: |
| Logical checkouts/min | 300 | 305 | 301 | 297 |
| Inventory attempts/checkout (est.) | 1.0 | 2.4 | 1.1 | 1.0 |
| Inventory RPCs/min (approx.) | 300 | 732 | 331 | 297 |
| Inventory p95 | 0.18 s | 1.9 s | 1.1 s | 0.21 s |
| Gateway 504 rate | 0.2% | 8.0% | 3.0% | 0.3% |
| On-time checkout completion | 99.2% | 84.5% | 92.0% | 99.0% |
| Pool wait queue | Low | High | Shrinking | Near baseline |

The table shows:

1. Inbound checkouts barely changed; inventory RPC growth tracked **attempts/operation**.
2. Reducing retries sharply lowered attempts and pool wait, yet completion **did not return to baseline**: evidence that upstream retries amplified the fault rather than explaining all inventory latency.
3. Once DB contention cleared, inventory p95 and completion improved further, consistent with **multiple contributing links**.
4. The table cannot prove exact percentage contributions of each mitigation because they occurred close together, telemetry lags, and other shifts (autoscaling, batch completion) may overlap.

These rates are illustrative; "attempts/checkout" must measure matching logical operations or be treated as a time-window approximation. Do not treat `305 × 2.4` as an exact reconciled RPC total if attempts from earlier operations execute in the next window.

### 7.3. Distinguishing Symptoms, Triggers, and Amplifiers

| Role | Corresponding Evidence | Conclusion Level in Example |
| --- | --- | --- |
| **User impact** | Completion down to 84.5%; gateway 504s up | Observed in hypothetical data |
| **Technical symptom** | Inventory p95/pool wait rising | Observed; does not prove cause alone |
| **Candidate trigger** | DB lock wait rose before retry policy enabled | Supported by timing and mechanism; verify locking transaction |
| **Amplifying factor** | Attempts/checkout 1.0 → 2.4; RPCs up on flat user traffic | Consistent mechanism and evidence |
| **Cascading failure** | Inventory pool waits; checkout/gateway time out | Matches dependency path |
| **Data risk** | Client timed out while reservation may have committed | Inspect business operation/idempotency; do not infer from 504 |
| **Defense** | Lowering retries and clearing contention both improved metrics | Consistent with mitigation; do not claim a single change |

Retries themselves can **worsen lock waits**, creating a feedback loop. Claiming that requires comparing lock timelines, transaction attempts, and non-retried requests rather than merely observing high locks post-incident.

### 7.4. Tracing a Sample Checkout

A simplified error trace might show:

```text
operation_id = op_2084, correlation_id = c_a913de
14:07:10.000  gateway receive, deadline ≈ 2,500 ms
14:07:10.120  checkout handler starts
14:07:10.200  inventory attempt #1 begins
14:07:11.100  checkout sees attempt #1 timeout (900 ms)
14:07:11.250  inventory attempt #2 begins after backoff
14:07:12.150  checkout sees attempt #2 timeout
14:07:12.500  gateway deadline expires; returns 504
later           inventory attempt outcome needs DB/trace verification
```

This is a **hypothetical progression trace**, not proof that attempt #2 was aborted or the reservation rolled back. When gateway deadline expires, checkout may still hold active work unless cancellation propagates. If downstream committed, users see 504 even though a reservation exists.

Investigators compare this against a healthy checkout in the same region/version: healthy requests show one short inventory span with zero pool wait, while failing requests show multiple timed-out spans and queue waits. Aggregate metrics and multiple samples are still required to avoid generalizing from one trace.

### 7.5. Communications and IC Coordination

**Hypothetical update at 14:11:**

> Checkouts in region A are experiencing elevated wait times and some requests are not completing on time since around 14:05. User traffic is nearly unchanged, while inventory calls per checkout rose alongside dependency latency. The team observed lock waits in the inventory database and is checking involvement of the recent retry policy; no single root cause is confirmed. The Incident Commander is coordinating safe load reduction and reviewing transactions with uncertain outcomes.

**Hypothetical update at 14:23:**

> After capping retries and resolving inventory wait conditions, repeated calls and latency decreased and checkout completion rate is recovering. Some timed-out requests may require final-state reconciliation; the team continues monitoring impact and preventing duplicate reservations/payments before declaring full recovery.

Never announce "resolved" simply because circuit breakers closed or 504s dropped; fulfill **business obligations for pending operations**.

### 7.6. Items Required in the Postmortem

A blameless postmortem should answer:

- What started DB lock waits? Transaction contention, missing indexes, transaction scope, or abnormal batch load?
- Why did the new retry policy allow 3 attempts when checkout's deadline could not fit them?
- Why didn't rollout guardrails block when attempts/operation, p95, or completion SLI degraded?
- On timeouts, who owns reconciling reservations/payments with unknown outcomes?
- Do alerts cover **business completion**, attempts per operation, queue waits, and exhausted deadlines?
- Do runbooks cover capping retries and safely recovering stuck transactions?
- What drills are needed: slow downstream, overload, retry storms, open circuit breakers, and incomplete cancellation propagation?

Never conclude "person who deployed retry caused the incident" or "DBA created bad locks" based solely on who touched things near T0; focus on change controls, capacity, observability, and safeguards.

## 8. Response Runbook: From Detection to Recovery

### 8.1. Triage Template for the Incident Bridge

```text
INCIDENT / CORRELATION: [internal ID]
User impact & business SLI: [path, cohort, rate, T0]
Timeline: [T0 / T_detect / deploy / mitigation / recovery]
Timeout boundary: [client/gateway/handler/dependency/DB]
Deadline hierarchy: [parent budget, per-attempt, backoff, max attempts]
Retries: [attempts/operation, rate, reason, success-after-retry]
Saturation: [pool wait, in-flight, queue, CPU/I/O/locks]
Unknown outcomes: [operation refs, final states, reconciliation]
Hypotheses & confidence: [trigger? amplifier? refutation signals]
Decision: [chosen mitigation, owner, stop conditions]
Guardrails: [business success, extra load, duplicate side effects]
Communications: [knowns, unknowns, next update]
```

During urgent calls, coordinators must maintain **one source of truth for decisions**, never letting multiple responders tweak timeouts/retries/concurrency blindly. Independent observations can run in parallel; production mutations must be coordinated.

### 8.2. Safe Mitigation Checklist

- [ ] Measured **user impact**, not only CPU or 504 counts.
- [ ] Identified **which layer** timed out and how much overall deadline remained.
- [ ] Checked **attempts/operation**, new logical traffic, and retry cost across layers.
- [ ] Verified whether operations carry side effects, idempotency, and unknown outcomes.
- [ ] Reviewed overload signals, `Retry-After`, pool/queue saturation, and circuit breakers.
- [ ] Prepared owner, authority, reversion steps, guardrail metrics, and stop conditions.
- [ ] Refrained from running load tests, resubmitting payments, or bulk-replaying messages on degraded production.
- [ ] Updated hypotheses distinguishing triggers and amplifiers rather than lumping everything as "timeouts."
- [ ] Monitored both **fail-fast** errors and **long-wait** failures post-change instead of hiding failures by swapping status codes.
- [ ] Reconciled operations with unknown outcomes before confirming recovery.

## 9. Common Diagnostic Traps

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Seeing 504 and assuming inventory returned 504 | Misidentifies failing layer, investigates wrong service | Check gateway logs, upstream status, per-hop traces |
| Assuming caller timeout rolled back transaction | Retries cause double side effects | Check final state, idempotency, reconciliation |
| Treating downstream RPS as user volume | Retry amplification mistaken for campaign surge | Measure logical operations and total attempts separately |
| Setting per-attempt timeouts independent of parent deadline | Retries have no chance to finish in time | Propagate deadlines and check remaining budget before retrying |
| Enabling retries at every layer | Nested attempts grow exponentially | Designate retry owner, budget, and contract limits |
| Omitting jitter or retrying simultaneously | Herd effects, repeated post-timeout spikes | Add jittered backoff and concurrency limits |
| Blindly raising timeouts | Holds resources longer, deepens queueing | Find bottlenecks, set sensible deadlines and guardrails |
| Treating open circuit breaker as initial cause | Misses prior downstream errors | Inspect dependency error timeline and breaker state |
| Disabling retries then declaring full recovery | Initial slow trigger, fail-fast errors, and pending items remain | Measure business SLI, queues, and unknown outcomes |
| Manually replaying payments/orders after timeout | Duplicate transactions, corrupted state | Use idempotency, reconciliation, and bounded runbooks |
| Judging from one error trace | Unrepresentative of whole incident | Sample traces across cohorts, aggregate metrics, logs |
| Blaming deployer near T0 | Misses lessons on defenses and capacity | Use evidenced chains and blameless postmortems |

## 10. From Incident to Prevention and Drills

Improvements should tie directly to **verified links**:

| Link | Improvement Direction | Verification Method |
| --- | --- | --- |
| Overlapping deadlines, retries exceed budget | Propagate deadlines across services; reserve completion budget | Unit/integration tests with mocked clocks and latency injection |
| Attempts spike when dependencies slow | Retry owner, retry budgets, exponential backoff + jitter, bounded concurrency | Downstream timeout drills measuring attempts/operation |
| One slow dependency drains entire pool | Bulkheads, pool isolation, circuit breakers, proper fail-fast | Game day throttling one dependency while checking unrelated flows stay healthy |
| High load creates unbounded queues | Bounded queues, backpressure, admission control, load shedding | Staging load tests monitoring queue age and user SLIs |
| Timeouts yield unknown outcomes | Idempotency, status lookup, transactional safeguards, reconciliation | Test retry-after-timeout and duplicate webhooks/messages on test data |
| Retry storms detected late | Alerts on attempts/operation, pool wait, p95/p99, rejections, completion SLI | Drills ensuring alerts fire before broad impact |
| Hard recovery after infrastructure recovers | Backlog-draining runbooks, order/payment reconciliation, DLQ monitoring | Game day clearing stuck items without duplicates or data loss |

Regularly drill **slow-but-alive dependencies**, timeouts occurring after writes, synchronized client retries after 503s, and fail-fast circuit breakers. Use sandboxes/staging or approved production game-day frameworks with guardrails. **Never induce faults or real payments outside authorized scope** just to test hypotheses.

## 11. Practice Exercises and Suggested Answers

**Exercise 1 — Who timed out?** The gateway logs 504 after 2.5 s, while inventory's trace shows HTTP 200 returned after 3.1 s. Can we say inventory returned 504?

**Hint:** No. The gateway likely hit its deadline and generated 504 itself; inventory finished later. Verify timestamps, proxy logs, cancellation propagation, and whether side effects committed. A late 200 does not prove the user saw success.

**Exercise 2 — How many calls?** Three nested layers each allow at most 1 attempt + 2 retries. What is the theoretical deepest-layer limit for one operation if all attempts execute?

**Hint:** `3 × 3 × 3 = 27` attempts; this is an illustrative upper bound, not a real-world constant. Deadlines, errors at different layers, and circuit breakers can reduce attempts.

**Exercise 3 — Broken budget.** Checkout deadline is 1,900 ms, configured with three 900 ms attempts and backoffs of 150 ms + 350 ms. What is the flaw?

**Hint:** Worst-case wait is 3,200 ms, exceeding 1,900 ms before counting processing overhead. Retries must check remaining time, shorten or skip attempts that won't make the deadline, and never assume cancellation rolls back data.

**Exercise 4 — Users or retries creating load?** Logical checkouts remain 300/min while inventory RPCs climb from 300 to 720/min. What should be measured next?

**Hint:** Attempts per logical checkout, retry reasons, downstream pool waits, incremental successes from retries, and user SLIs. `720 / 300 = 2.4` attempts/checkout is an approximate window/cohort ratio and can be skewed by async timing and fan-out.

**Exercise 5 — Timeout after charging.** A client times out, unsure if the payment provider charged the customer. Should we retry with a new idempotency key?

**Hint:** No. First query/reconcile state by operation and provider contract; if retrying is allowed, reuse the same key within appropriate scope and follow idempotency rules. Generating a new key can turn one logical payment into a second charge.

**Exercise 6 — Circuit breaker trips frequently.** After enabling a breaker, checkout p95 drops while fail-fast 503 rate rises. Can we declare recovery?

**Hint:** Not yet. Breakers protect resources, yet user requests are still failing. Measure completion SLI, rejection rate, downstream state, and reconciliation. This may be blast-radius containment rather than full recovery.

**Exercise 7 — Trigger and amplifier.** DB lock wait rises at 14:02; retries turn on at 14:03 and attempts/operation spike at 14:05. Classify the two factors.

**Hint:** Lock contention is the candidate latency trigger, and the new retry policy is the candidate load amplifier; both must be verified via timelines, traces, lock metrics, and non-retried groups. Temporal proximity alone never proves sole causation.

**Exercise 8 — On-call action.** There are 5,000 pending orders; someone proposes replaying the entire queue to "speed up recovery." What should you do?

**Hint:** Never bulk-replay before understanding the backlog and idempotency. Check consumer throughput, downstream headroom, retry/DLQ errors, and business states; if recovery replays are needed, follow a rate-limited runbook with dry runs/samples, guardrails, authority, and result reconciliation.

---

**Remember:** **Timeouts** signal a boundary stopped waiting; **retries** can overcome transient errors yet also multiply load and side effects; **cascading failures** occur when slowdowns or overload spread across shared resources and nested call layers. Inspect **deadlines, attempts per logical operation, saturation, and business outcomes** together, distinguish triggers from amplifiers, mitigate safely via Incident Command, and verify recovery through final states. Lasting improvements come from budgeted retry policies, idempotency, isolation mechanisms, observability, runbooks, and blameless postmortems.
