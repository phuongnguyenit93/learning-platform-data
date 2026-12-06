# Tuning Timeouts, Retries, and Circuit Breakers Based on Evidence

During a service incident, many requests fail not only because a dependency is slow or down, but because of **how the system waits and retries**. Overlong timeouts hold connections and threads until resources run out; uncontrolled retries amplify traffic; and poorly tuned circuit breakers can cut off a dependency that just recovered. Conversely, overly short timeouts or hypersensitive breakers turn requests that could have succeeded into self-inflicted failures.

This lesson belongs to the **Impact Mitigation** chapter of the `DEVOPS_INCIDENT_MANAGEMENT` module. It develops capability across incident detection and severity classification, *Incident Command* coordination, investigation, and impact mitigation through recovery verification, crisis communication, blameless postmortems, and runbook/drill improvements. The focus is not "finding one magic set of timeout numbers," but **using measurable evidence to adjust policies safely within the right scope and knowing when to stop or reverse**.

**Learning Outcomes**

1. Distinguish timeouts, deadlines, retries, retry budgets, backoff, and circuit breakers; explain how they interact.
2. Read latency distributions, error rates, saturation, retry amplification, and traces to see when a policy causes harm.
3. Allocate wait budgets across an end-to-end request, including time for retries.
4. Decide when **not to retry**, especially for side-effecting transactions with unknown outcomes.
5. Tune circuit breakers with sample thresholds, rolling windows, open durations, and bounded recovery probes.
6. Coordinate changes in Incident Command, measure before/after, and hand off permanent fixes.

## 1. Three Mechanisms Solving Three Different Problems

| Mechanism | Question to Answer | Benefit When Used Right | Risk When Used Wrong |
|---|---|---|---|
| **Timeout / deadline** | "How long should we wait at most before an operation can no longer finish usefully?" | Frees waiting resources, protects end-to-end time budgets | Too-short timeouts raise errors; client timeouts do not guarantee server cancellation |
| **Retry** | "After which failure should we retry, how many times, and when?" | Rides out transient errors, brief disconnects, or recoverable throttling | Multiplies load, adds latency, creates duplicate effects, or shifts failure to dependencies |
| **Circuit breaker** | "When a dependency keeps failing, should we stop calling it temporarily to prevent further harm?" | Fails fast, cuts request buildup, protects resources | Too-sensitive trips cause unnecessary outages; sudden closing triggers load spikes |

These three mechanisms should act as an **ordered control policy**. A request needs to know how much time remains; clients retry only when failures are transient, operations are safe to repeat, and budget remains; breakers block subsequent calls to clearly failing dependencies. Rate limiting, load shedding, and bulkheads can complement them to protect capacity, yet never replace business correctness.

### How Do Failures Propagate?

```mermaid
flowchart LR
    U["User request"] --> A["Service A"]
    A --> B["Slow Service B"]
    B --> C["Database saturated"]
    C --> D["Timeouts rise"]
    D --> E["Multiple layers auto-retry"]
    E --> B
    E --> F["Connections / threads held"]
    F --> A
    X["Reasonable deadline + timeouts"] -. "Bounds wait time" .-> A
    Y["Retry budget + backoff"] -. "Caps retry load" .-> E
    Z["Circuit breaker"] -. "Stops calls to failing dependency" .-> B
```

Simply increasing Service A's timeout to "wait longer" makes A hold connections longer without helping the database run faster. Cutting timeouts and retrying immediately multiplies requests hitting B. Tripping a breaker globally on a single error deprives users of a service that still has capacity. **Observe and choose all three as a single system.**

## 2. What Evidence Must Be Checked Before Editing Configuration?

To tune safely, measure **user state**, **dependency state**, and **behavior of the resilience mechanisms themselves**. Looking only at an aggregate 5xx rate is rarely enough.

| Evidence | How to Analyze | What It Can Suggest |
|---|---|---|
| **Latency distribution** | p50, p95, p99 by endpoint, dependency, region, request class, and timestamp | Tail latency spikes at one hop; client timeouts cut before upstream replies |
| **Error by cause** | Connect timeout, response timeout, resets, connection refused, 429/503, business 4xx | Whether errors are retryable; whether a dependency is throttling |
| **Request attempts** | Actual upstream/source call counts, attempts per original request | Retry amplification is driving load up |
| **Resource saturation** | In-flight, queue depth/age, CPU, connection pools, lock waits, DB I/O | Which resource is congested; whether raising timeouts holds more resources |
| **Tracing** | Per-hop timeline, attempt counts, cancellations, timeouts, called services | Where timeouts occur, which layer retries, which hop eats the deadline |
| **Circuit breaker telemetry** | State, trip counts, reject rates, half-open probes, rolling error rate | Whether breaker is protecting or dropping valid requests |
| **Business outcome** | Valid transaction completion rate, duplicate/missing transactions, unknown states | Whether lower 5xx means real users are actually served |

### Do Not Mix Primary Failures with Mechanism-Induced Errors

A dependency may be slow while user errors appear as "deadline exceeded" on Service A. Conversely, 503s from an open circuit breaker are **client-side rejections**, not necessarily 503s returned by B. Metrics must separate:

- **Original requests:** real user actions initiated.
- **Attempts:** calls issued, including retries.
- **Timeouts by hop and phase:** timed out at connect, response wait, or whole transaction.
- **Breaker rejections:** calls blocked **before** reaching the dependency.
- **Downstream errors:** actual dependency errors across sent attempts.

If you calculate upstream B's error rate only over requests that still reach B, charts may look clean when the breaker is wide open—even though users complete zero transactions.

### Measurement Data Also Carries Bias

Watch for **coordinated omission** and lost traffic from clients giving up: load tests that send a new request only after the previous finishes fail to represent users who keep arriving during slowdowns. Latency stats computed only on successful requests also hide timeouts. When comparing before/after, keep measurement methods, slices, and time windows consistent; otherwise, state evidence limitations clearly.

## 3. Timeouts and Deadlines: Budgeting Time, Not Waiting Forever

A **timeout** bounds how long one operation may wait. A **deadline** is the final point in time by which the entire activity is still allowed to run. They relate closely yet are distinct:

- *Connection timeout*: limit on establishing a connection (covering steps defined by the client/library).
- *Response/read timeout*: limit waiting for a response or between reads, depending on library semantics.
- *Per-attempt timeout*: maximum time allocated to a single call to a dependency.
- *End-to-end deadline*: total remaining time for the whole request, including pre/post processing, hops, and retries.

A setting named `timeout_ms` might mean **total duration** in one SDK yet only **read timeout** in another. Before changing it, verify your library's semantics, including whether DNS, TLS, connection pooling, proxies, and queue waits count. Never assume all timeouts measure the same span.

### 3.1. Deadlines Must Propagate Across Layers

Suppose a checkout flow is designed with roughly a **2,000 ms** budget until returning a result. In a hypothetical example, a team allocates:

| Item | Illustrative Budget |
|---|---:|
| Auth, request validation, and routing | 200 ms |
| Pricing/inventory check | 500 ms |
| Payment service call | 750 ms |
| Finalizing order state and returning response | 350 ms |
| Buffer for jitter/overhead | 200 ms |
| **Total** | **2,000 ms** |

These numbers illustrate budget allocation only; they are **not** recommended timings for a real payment system. Remaining budget must account for queue waits, network, retries if any, and internal processing. If only 400 ms remain when calling payments, setting a 750 ms timeout on that hop can breach the overall deadline. Better design **reads remaining time** and allocates per hop, ensuring enough margin remains to confirm final state and respond.

Pseudocode example:

```python
remaining_ms = request_deadline.monotonic_remaining_ms()
reserve_ms = 150  # Example reserve to finalize and return response.

if remaining_ms <= reserve_ms:
    return deadline_exceeded()

attempt_timeout_ms = min(
    payment_policy.max_per_attempt_ms,
    remaining_ms - reserve_ms,
)
# Only attempt call if budget remains and operation has data safeguards.
```

This snippet is a **design illustration**: it reflects no specific library and is not a complete payment template. Propagating deadlines across hops requires specifying encoding and clock assumptions: within a single process use a *monotonic clock*; across machines agree on encoding expiration time or remaining time budget and account for clock skew. Avoid calculating against unsynchronized wall clocks without safeguards.

### 3.2. Choosing Timeouts from Latency Distributions and Error Tolerance

Qualitative workflow:

1. **Gather representative baselines**: p50/p95/p99 by endpoint, region, normal/peak load, and request class; compare against end-to-end SLOs.
2. **Diagnose tail causes**: cold starts, lock waits, GC, network, external glitches, or queueing. A larger timeout does not fix a bottleneck.
3. **Pick a test threshold**: enough time for normal valid requests while fitting the end-to-end deadline; weigh acceptable false-timeout rates.
4. **Account for resource holding cost**: do long-waiting requests occupy connections, threads, memory, and downstream quotas?
5. **Test under representative load**: timeout counts, business completions, retry amplification, tail latency, and cross-layer impact.
6. **Deploy in controlled scope**, saving prior state with stop/rollback thresholds.

Never mechanically set "timeout equal to p99" for every service: observed p99 can be noisy or exclude timed-out requests, and acceptable false-timeout rates depend on the business. Remote calls or third-party dependencies behave completely differently from same-datacenter internal calls.

### 3.3. A Timeout Is Not a Cancel Command

If a client sends a charge request and times out, the server or provider **may have processed it successfully**. Closing a connection does not automatically undo side effects. Query status by ID/idempotency key and reconcile when needed; **do not** automatically retry as if failure is certain. This safety rule matters more than picking 500 ms vs. 800 ms.

## 4. Retries: Only Retry with Reason and Budget

Retries help for **transient failures likely to recover within remaining budget**: brief connection resets, service discovery updates, or recoverable throttling. They do not fix logic bugs, malformed data, missing permissions, or sustained database saturation—in those cases retries make things worse.

### Retry Selection Matrix by Failure Type

| Symptom | Should Retry? | Conditions |
|---|---|---|
| Transient DNS/network glitch before side-effecting send | Possibly | Remaining deadline, genuinely transient error, retry budget and backoff |
| HTTP 429 / 503 from overload or quota | Possibly if contract permits | Honor `Retry-After` when appropriate, add jitter, cap attempts |
| HTTP 500 from auxiliary service | Possibly within narrow bounds | Assess whether transient, breaker state, and downstream capacity |
| HTTP 400/401/403 from bad request/invalid auth | Usually no | Must fix request or permissions; retrying identical payload rarely helps |
| Timeout on read-only query with no side effects | Possibly | Safe to repeat, deadline remains, avoid overloading |
| Timeout after sending charge or order creation | **Never retry blindly** | Require idempotency key, trusted transaction state, and reconciliation |
| Validation errors or non-transient business conflicts | No | Return meaningful error to user/app |
| Breaker open due to overloaded dependency | Usually do not call | Return fallback/early rejection per contract; wait for half-open probe |

A **GET** request is normally designed to be side-effect-free, yet never assume every GET API in real systems is safe. Conversely, a POST with an idempotency key and durable state tracking can be retried **under a tested contract**. Decide based on **business semantics, not just HTTP method**.

### 4.1. Retry Budgets Differ from Max Attempts

- **Max attempts:** total sends for one operation, usually counting the first try. Max attempts = 3 means at most **2 retries**.
- **Retry budget:** caps total retry volume allowed system-wide or over a time window, often based on a percentage of original requests or a shared token pool.
- **Deadline:** stops retries from extending beyond the time a request remains useful.

Capping each request at 3 attempts is **not enough** when the whole system gets heavy load and three layers each retry independently. Suppose four layers each allow up to three attempts; worst-case calls at the deepest layer can reach \(3^4=81\) per original request **if each upper attempt triggers full lower retries**. This is an illustrative upper bound, not a universal number across architectures. It explains why you must **intentionally pick which layer retries**, curb nested retries, and track attempts per request.

### 4.2. Backoff and Jitter: Preventing Synchronized Client Storms

With exponential backoff, an illustrative delay sequence is:

\[
b_k = \min(b_{\max},b_0 \times 2^k)
\]

where \(b_0\) is initial delay, \(b_{\max}\) is the ceiling, and \(k\) is retry index. Use **jitter** to spread out retry timestamps so thousands of clients do not slam the system simultaneously after identical waits.

For example, *full jitter* picks a random wait between 0 and \(b_k\); real algorithms must fit deadlines, quota policies, and client behavior. Server-provided `Retry-After` headers should be honored per contract; never let an unverified header push requests past deadlines or delay indefinitely.

**Critical confusion:** backoff does not make an **unsafe-to-repeat** operation safe. If payment status is unknown, waiting one extra second before charging again still causes duplicate transactions.

### 4.3. Controlled Retry Pseudocode

The snippet below describes **side-effect-free data reads**. Clocks, retry policies, and breakers are hypothetical interfaces, not production code:

```python
async def fetch_catalog_safely(catalog, deadline, budget, breaker):
    max_attempts = 3  # Total attempts; illustrative figure.

    for attempt in range(max_attempts):
        if deadline.remaining_ms() <= 0:
            raise DeadlineExceeded()

        if not breaker.allow():
            raise DependencyUnavailable("circuit_open")

        # Do not retry if service-wide retry budget is exhausted.
        if attempt > 0 and not budget.try_take_retry_token():
            raise DependencyUnavailable("retry_budget_exhausted")

        timeout_ms = min(
            200,  # Illustrative cap from tested policy.
            deadline.remaining_ms(),
        )
        try:
            result = await catalog.read(timeout_ms=timeout_ms)
            breaker.observe_success()
            return result
        except TransientDependencyError as error:
            breaker.observe_failure(error)
            if attempt == max_attempts - 1:
                raise

            sleep_ms = retry_policy.jittered_delay(attempt, error)
            if sleep_ms >= deadline.remaining_ms():
                raise DeadlineExceeded()
            await sleep(sleep_ms)

    raise DependencyUnavailable("unexpected_exit")
```

This pseudocode omits many real-system details: half-open probe ownership, circuit breaker thread safety, cancellation, SDK-specific error classification, circuit/budget races, bounding per-attempt timeouts when little time remains, and handling rejected retries after writes. **Never copy this to write transactions** without designing idempotency, reconciliation, and exact contracts.

## 5. Circuit Breakers: Stopping Error Buildup, Not Fixing Broken Dependencies

A circuit breaker monitors call outcomes to a dependency and can **temporarily block new calls** once failure signals cross thresholds. It spares callers from hanging, retrying, and wasting resources while giving the dependency breathing room to recover under reduced load.

### Three Conceptual States

```mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Sufficient samples and error rate crosses threshold
    Open --> HalfOpen: Open timer expires / probe point reached
    HalfOpen --> Closed: Bounded probes meet recovery criteria
    HalfOpen --> Open: Probe fails or unstable
```

- **Closed:** lets calls pass and records results. "Closed" does not guarantee the dependency is healthy; it merely means the breaker currently allows calls.
- **Open:** most new calls reject immediately or route to a safe fallback; avoids calling upstream just to "try our luck."
- **Half-open:** lets only a small number of probe calls reach upstream, preventing 100% traffic from hitting a newly recovered service all at once.

### 5.1. Do Not Trip a Breaker on a Handful of Isolated Errors

A breaker policy typically defines:

| Setting | Meaning | Risk If Misconfigured |
|---|---|---|
| **Failure classification** | Which errors count: timeouts, connect errors, 5xx, certain slow calls | Counting caller-caused 400/403s can cut off a healthy dependency |
| **Rolling window** | Time or request-count window used to compute rates | Too short causes flapping; too long reacts slowly |
| **Minimum sample count** | Must observe enough calls before concluding error rate is significant | 1 failed call out of 1 becomes 100% error rate |
| **Trip threshold** | Error/slow-call ratio that triggers Open | Too low self-inflicts outages; too high keeps failing requests running |
| **Open duration** | Wait period before allowing probes | Too short retries constantly; too long delays recovery |
| **Half-open concurrency** | Number of permitted probe requests | Too many floods recovery; too few misreads noise |
| **Breaker scope** | By endpoint, host, region, dependency, or tenant | Too broad breaks healthy slices; too narrow fails to shed shared load |
| **Fallback/rejection policy** | What happens while Open | Can return fake success or call another failing dependency |

Breaker configs only make sense alongside traffic volume and topology. For instance, 50% errors across two calls is far less conclusive than 50% across 1,000 calls; yet a very low-traffic dependency can still suffer a severe outage and needs alerts or active health checks rather than waiting for an arbitrary sample count.

### 5.2. Breaker Scope Must Match the Failure Domain

If only region A of Recommendation API fails, tripping a breaker **across all regions** removes functionality from healthy region B. If multiple instances share a failing database, per-instance breakers alone might not shed enough load. Understand routing addresses, pools, regions, tenants, and shared dependencies when setting scope.

Breakers should also distinguish **reads** from **writes** when criticality, timeouts, and safety differ. Never apply a recommendation "return empty list" fallback to payment confirmation.

### 5.3. Half-Open Means Bounded Probing, Not Sudden Full Reopening

Once Open duration expires, send **a small number of probes** to check latency, correctness, and capacity. Test on a narrow scope, using *hysteresis* or sufficient stability conditions before fully closing. If upstream just recovered with cold caches or remaining queues, surging traffic back immediately can knock it down again.

Note that changing breaker configuration may **reset statistics or state** depending on the library; never assume editing a threshold affects only future requests. Record rules/revisions, inspect state per instance, and watch live requests after changes.

### 5.4. Circuit Breakers Differ from Bulkheads and Rate Limits

| Mechanism | Decisions Based On | What It Protects |
|---|---|---|
| Circuit breaker | Dependency errors/latency over an observation window | Stops calling an unhealthy path |
| Bulkhead | Concurrent resource quotas per work class | Stops one path from exhausting the pool |
| Rate limit | Allowed request count/cost per interval | Prevents traffic exceeding policy budgets |
| Load shedding | Remaining capacity and current saturation | Rejects early when overloaded |

When a database saturates, a **breaker alone is insufficient** if other callers keep opening connections. Combine concurrency caps, backpressure, and load shedding to relieve end-to-end pressure.

## 6. Distinguishing "Slow Dependency" from "Misconfigured Client"

When timeouts rise, do not reflexively raise or lower timeout values. Follow a diagnostic sequence:

1. **Which exact endpoint/region?** Slice requests by operation, version, payload size, and region.
2. **Where did time go?** Do traces show queue waits, DNS/connect/TLS, network, downstream processing, DB locks, or response serialization?
3. **Are there saturation signs?** Exhausted connection pools, rising CPU, growing backlogs, or climbing retries?
4. **Client timeout or upstream timeout?** Do configured limits match actual timeout events, or is a proxy/service mesh cutting earlier?
5. **Were requests truly canceled?** Does the server keep working after clients give up, consuming load and creating side effects?
6. **If we change policy, what proves it worked?** Business completion rate, attempt amplification, in-flight count, and data errors.

**Never use "lower latency" as sole proof** if the system dropped slow requests from samples via early timeouts. Measure latency across completed requests, timeout rates, rejection rates, and business outputs.

## 7. Decision Workflow in Incident Command

```mermaid
flowchart TD
    A["Incident: timeouts / errors / retries rising"] --> B["IC confirms impact and opens coordination"]
    B --> C["Technical lead gathers traces, latency, attempts, saturation"]
    C --> D{"What is the main impact source?"}
    D -->|Waiting too long| E["Review timeouts / deadlines / pools"]
    D -->|Retry amplification| F["Cut retries, raise backoff, apply retry budget"]
    D -->|Sustained dependency failure| G["Circuit breaker / isolation / safe fallback"]
    E --> H["Check data and safety of the option"]
    F --> H
    G --> H
    H --> I{"Acceptable for business risk?"}
    I -->|Not yet| J["Controlled rejection, consult data/business leads"]
    J --> C
    I -->|Yes| K["IC locks owner, scope, stop thresholds, rollback"]
    K --> L["Apply audited change and monitor"]
    L --> M{"Users better off, load/data safe?"}
    M -->|No| N["Stop, re-evaluate, revert when safe"]
    N --> C
    M -->|Yes| O["Monitor stability, communicate, fix root cause"]
```

### Step 1 — Confirm User and System Impact

The Incident Commander (IC) classifies severity per organizational SEV rules based on broken features, customer counts, duration, transaction success rate, data correctness, and spread rate. Never infer severity solely from CPU or total timeout counts. The *Technical lead* presents **original requests, attempts, where retries originate, p95/p99, errors by cause, pool/queue saturation, and breaker states**.

### Step 2 — Pick a Testable Hypothesis and Measure

Illustrative decisions:

- "Client timeout is 3s while the proxy cuts at 1s; confirm which config governs the real path before editing."
- "A service calls a dependency three times while it returns 503; lower max attempts, add backoff, and enable a tested circuit breaker to shed load."
- "Synchronous recommendations are blocking checkout; open the breaker or toggle a feature flag so core flows continue—without skipping auth or payments."
- "Payment command timed out at client with unknown outcome; pause retries and reconcile via idempotency key before retrying."

**Each hypothesis needs success metrics and a failure plan.** You do not need the complete root cause to start mitigating, but you must know which impact path the change targets and the risk if the guess is wrong.

### Step 3 — Lock Scope and Decision Authority

The **IC** aligns objectives, priorities, scope, and review checkpoints; **on-call/technical lead** verifies config semantics, applies changes, and measures impact; **communications lead** notifies affected users and recovery progress. Bring in business/data/security specialists if changes touch writes, access controls, or hard-to-reverse outcomes.

Record prior state including **service/endpoint, SDK/version, timeout types, max attempts, retry budget, backoff/jitter, breaker threshold/window/scope, fallback**, plus operator and timestamp. Keep the ability to trace original config, yet never auto-revert to an old state that is actively causing harm.

### Step 4 — Change Under Control, Avoid Overlap

Prefer the smallest effective enforcement point: one dependency, one endpoint, one region, or one client version. If global intervention is needed due to rising data risk, set rapid checkpoints, minimize simultaneous changes, and log why.

Watch **config changed → requests actually applying config → user impact improving**. SDKs, proxies, or service meshes can have caches, policy precedence, or slow rollouts; seeing success on a config dashboard is not enough. Changing timeouts, retries, and breakers all at once makes attribution hard; separate into steps when urgency permits.

### Step 5 — Decide to Continue, Stop, or Switch

Do not keep tightening timeouts if completed transactions drop; do not re-enable retries if downstream just overloaded; do not close a breaker on a single passing probe. If abnormal data effects or duplicate retry transactions appear, **block the harm source first**, reconcile, and escalate instead of optimizing latency at all costs.

Monitor stability across a window suited to the failure mode, as connection leaks or retry storms can reappear over longer intervals. Update status accurately: **impact mitigated**, **core flow recovered**, **features still degraded**, or **permanent fix applied**.

## 8. End-to-End Scenario: Retry Storm from a Slow Database

**Hypothetical context:** Checkout API calls Inventory API to check stock. Inventory's database suffers lock contention after a batch job. A recent client change lowered timeout from 800 ms to 300 ms and auto-retried twice immediately. Original requests were not necessarily failing, yet many Inventory calls kept running after clients gave up.

Illustrative metrics for reasoning only, **not SLO thresholds or production recommendations**:

| Time | Evidence | Decision / Meaning |
|---|---|---|
| 10:02 | Checkout p95 jumps from 500 ms to 3s; order failure rate climbs | IC opens incident, prioritizes ordering impact |
| 10:05 | Traces show high Inventory DB lock waits; client timeout 300 ms | Timeout mismatches processing time under current load |
| 10:08 | Attempts/checkout request rise from ~1 to ~2.7; DB connections climb | Retries contribute to amplifying pressure on Inventory |
| 10:10 | Engineers cap retries and enforce backoff/jitter per tested policy | Cuts secondary load rather than raising attempt counts |
| 10:12 | Temporarily throttle lock-causing batch and keep Inventory concurrency within DB budget | Addresses bottleneck and reduces load source |
| 10:15 | Attempts per request drop, DB lock waits fall; checkout still fails for some cohorts | Evidence of load relief, **not yet** full recovery |
| 10:22 | Valid order rate and p95 return within acceptable bounds; reconcile incomplete orders | Evidence core flow recovered; continue observing |
| Post-stabilization | Analyze queries, transaction locks, timeouts/deadlines, retry policies, load tests | Fixes root cause and prevents recurrence |

### Should We Immediately Raise Timeout from 300 to 800 ms?

**You cannot answer from one chart.** If 300 ms causes false timeouts while Inventory safely finishes around 500 ms and checkout still has deadline margin, raising timeouts can cut wasted retries. Yet if the database cannot keep up, raising timeouts holds connections longer and starves new requests. Decisions must pair with **latency distributions, in-flight counts, DB resources, requests succeeding post-client-timeout**, and re-evaluation checkpoints.

### How Should Circuit Breakers Work Here?

If Inventory truly fails continuously and checkout has a **safe** rejection path, a breaker prevents wasted retries. However, never return "in stock" when inventory cannot be checked. Appropriate behavior is returning a temporary inability to confirm the order rather than faking success. Once Inventory recovers, half-open probes must stay bounded, verify accuracy, and avoid re-overloading the DB.

### Lesson

Tuning resilience policies must tie to **failure sources and data risk**, not request latency alone. Retrying less can raise overall success rates by giving dependencies breathing room; conversely, for brief network blips against a healthy dependency, a single budgeted retry can help.

## 9. Data-Sensitive Scenario: Indeterminate Payment Timeout

**Hypothetical context:** Client calls Payment Gateway to capture funds. Gateway responds slowly and the client times out after sending the payload; the user may click "Pay" again. There is no proof the prior transaction failed.

Do not reflexively "lower timeout, raise retries." A safer plan:

1. **Attach an idempotency identifier** designed for payments and reuse it for lookups/retries per provider contract.
2. **Record an unknown outcome** when a request was sent without a definitive reply; never turn a timeout into "not charged."
3. **Query status** from the provider or trusted confirmation events, syncing and reconciling internal records.
4. **Block blind retries** from clients/workers lacking safeguards. Consider throttling new payment intake or marking transactions pending to prevent harm.
5. Only after confirming status and duplicate guards should you retry, refund, void, or compensate per business workflows.

A circuit breaker here can shield the system from a failing gateway, yet when Open, checkout must answer **honestly**: never claim payment succeeded without confirmation. On-call must work with payment, data, and customer support owners.

## 10. When Fallbacks Are Unsafe

A breaker's success depends heavily on **the branch taken when the primary path is blocked**.

| Call Type | Acceptable Fallback When Tested | Fallback Never Allowed as Success |
|---|---|---|
| Product recommendations | Empty list or publishable popular items | Blocking the whole product page over a slow auxiliary service |
| Extra metadata | Omit optional fields, show degraded state | Showing another user's mismatched data |
| Analytics reports | Timestamped snapshot if business allows | Pretending stale data is live |
| Inventory check | Reject/set pending when unverifiable | Defaulting to in-stock and confirming orders |
| Auth/authorization | Protective mode per access policy | Disabling permission checks when dependency fails |
| Payments | Unknown state, status lookup & reconciliation | Auto-reporting "success" or retrying charges unconditionally |

When no safe fallback exists, **intentional early rejection** is usually better than continuing to hit a known-failing dependency. Users will experience clear disruption; measure and communicate that impact rather than hiding behind success rates of surviving requests.

## 11. Sample Resilience Policy Change Runbook

The YAML template below is for **recording incident decisions**, not an executable SDK/service-mesh config. Policy numbers must come from baselines, tests, and real system approvals.

```yaml
incident_id: "INC-EXAMPLE-709"
service: "checkout"
dependency: "inventory-api"
operation: "check_stock"
phase: "impact_mitigation"
severity: "Per internal SEV scale"
decision:
  incident_commander: "On-duty IC"
  technical_owner: "On-call checkout/inventory"
  communications_owner: "Communications lead"
  data_owner: "Orders and inventory owner"
impact:
  observed: "Checkout timeouts; attempts rising; high Inventory DB lock waits"
  critical_journey: "Accurate and safe order confirmation"
  data_risk: "Do not confirm inventory without evidence"
baseline:
  end_to_end_slo: "Reference real checkout target"
  original_rps: "Measured on original requests"
  attempt_ratio: "Measured attempts / original requests"
  per_attempt_timeout: "Record value and SDK semantics"
  end_to_end_deadline: "Record propagated hop deadline"
  retry_policy: "Record max attempts, budget, backoff, and jitter"
  circuit_breaker: "Record scope, window, samples, threshold, open/half-open"
hypothesis: "Retries after timeout amplify load on lock-waiting Inventory"
planned_changes:
  - "Reduce retry amplification and cap end-to-end"
  - "Keep deadline; adjust timeouts only with evidence"
  - "Apply breaker/safe-rejection fallback when dependency unhealthy"
preconditions:
  - "Clear error taxonomy and whether operation is retry-safe"
  - "Checkout never skips inventory verification"
  - "Metrics separate original requests, attempts, timeouts, breaker rejects"
scope: "check_stock endpoint in evaluated scope"
expected_results:
  - "Attempts per original request and DB in-flight drop"
  - "Checkout completes accurately; p95 and error rate improve"
  - "Zero invalid orders or wrong inventory updates"
stop_conditions:
  - "Valid transaction completion rate drops further"
  - "Breaker rejects rise even after dependency recovers"
  - "Inconsistent data states emerge"
  - "Retries or DB saturation keep climbing"
failure_response: "Halt expansion; assess safe rollback or dependency isolation"
verification:
  - "Latency p50/p95/p99 including timeouts and failed outcomes"
  - "Traces by hop and by attempt"
  - "Breaker state, half-open probes, rejected request counts"
  - "DB pool, lock waits, queue age, and checkout success rate"
  - "Reconcile orders in indeterminate states"
remaining_impact: "Some requests may be safely rejected while Inventory fails"
review_at: "At IC-confirmed checkpoint and shift handoff"
restoration:
  - "Investigate lock contention root cause and fix"
  - "Load/retry-storm test; relax policy via canary when safe"
  - "Monitor correctness and stability across appropriate window"
follow_up:
  - "Update SLOs, dashboards, alerts, and runbook"
  - "Blameless postmortem and resilience drills"
```

Real runbooks should add **config paths, release/SDK versions, propagation scope, rollback steps, edit permissions, and where to view traces/metrics**. Never store tokens or secrets in incident logs.

## 12. Verifying Impact After Tuning

To conclude a change truly helped, verify multiple layers together:

| Layer | Passing Evidence | Signs the Option Is Wrong or Insufficient |
|---|---|---|
| **Config effective** | New timeout/retry/breaker values loaded in target instances and scope | Dashboard changed yet old clients, proxies, or other routes use old policy |
| **Amplification reduced** | Attempts/original request drops; retry rate bounded | Attempts stay high from retries at another layer or external clients |
| **Bottleneck relieved** | DB pool, queue waits, in-flight, downstream saturation drop | Retries fell yet lock contention persists; bottleneck untouched |
| **Breaker behaves right** | Opens cleanly on failing dependency, probes boundedly, closes stably | Trips on tiny sample counts or blocks an entire healthy region |
| **Core flow recovered** | Valid transaction rate, p95/p99, errors, intentional rejections acceptable | 5xx dropped yet pending/rejected transaction rates stay high |
| **Data accurate** | Zero duplicate, missing, or wrong operations; unknown results reconciled | Client timeouts + retries double-charge or duplicate orders |
| **Stable over time** | Held under representative load; no recurrence when breaker closes and backlog drains | Briefly green while breaker stayed wide open, then fails again |

If outcomes **fail**, never call a change successful on local metrics alone. The IC can retune one policy, isolate dependencies, degrade features, or switch risk-appropriate strategies. Avoid *config thrashing*: constantly tweaking thresholds muddies telemetry and destabilizes the system.

### Hysteresis and Observation Windows

Set stricter return-to-normal criteria than protection-trigger criteria when appropriate: e.g., breakers close only after representative probes pass, and retry budgets relax slower than they tighten on overload. There is no universal minimum duration; hourly accumulation bugs need longer observation than one-minute blips.

## 13. Communicating While Degraded

Timeouts, retries, and breakers are technical details. Users and stakeholders need to know **which functions currently work, which requests are delayed/rejected, and how far recovery is verified**.

Sample internal update during mitigation:

> "Checkout is seeing elevated latency and errors because the inventory check dependency is responding slowly. On-call has capped retries and enabled protective controls to ease load on the dependency. Some requests may be temporarily rejected rather than hanging; we are monitoring completed transactions and data correctness. Full recovery is not yet confirmed. Next update at the IC-announced checkpoint."

Once evidence arrives:

> "Valid order rates have improved and latency is returning to acceptable bounds. The system continues enforcing retry limits and may reject some requests while inventory remains unstable. The team keeps checking indeterminate transactions and monitoring before removing temporary controls."

Never give specific ETAs without supporting facts. For payment/order flows, prefer messages guiding customers to **check status** rather than repeatedly clicking retry.

## 14. Restoring Policies Once Dependencies Stabilize

Relaxing timeouts, retries, or closing breakers must not be an unconditional "reset to old values":

1. **Confirm root cause is controlled:** DB lock contention cleared, auxiliary service recovered, network/deploy bugs fixed, or proper fallbacks added.
2. **Confirm capacity and backlog:** dependency has headroom; pending requests/jobs, queues, caches, and connection pools are safe.
3. **Keep retry budgets:** relax gradually if needed, never letting multiple layers turn on full retries at once.
4. **Probe and reopen under control:** half-open with bounded probes, ramp traffic in steps after success evidence; maintain stop thresholds.
5. **Reconcile data:** unknown-state transactions, duplicate effects, and intentional rejections must have resolution paths.
6. **Close the loop:** update customer status, hand off shifts, remove workarounds with owners, and create action items for postmortems, load tests, and drills.

Temporary policies turn into **operational debt** without owners and review dates: e.g., a breaker left Open erases a secondary feature, or disabled retries leave brief network blips unhandled. Distinguish **incident-time measures** from tested, approved **long-term config changes**.

## 15. Common Mistakes

| Misconception | Why Dangerous | Right Practice |
|---|---|---|
| "Higher timeouts always help requests succeed." | Holds resources longer, can exhaust pools | Inspect deadlines, latency tails, saturation, business outcomes |
| "Low timeouts fail fast—just retry many times." | Retry storms crush struggling dependencies | Cap attempts, budgets, backoff/jitter; measure amplification |
| "Client timeout means server didn't run it." | Can create duplicate charges/orders | Idempotency keys, status queries, and reconciliation |
| "All 5xx should be retried." | Logic/overload errors may not clear on retry | Classify errors by semantics and recoverability |
| "HTTP GET/POST alone decides retry safety." | APIs may violate expected idempotency | Rely on business contracts and real side effects |
| "Open breaker means upstream is completely dead." | Breakers can false-trip on low samples or bad config | Check sample counts, rolling windows, scope, telemetry |
| "Breaker closed means no more monitoring needed." | Load surge hits newly recovered dependency | Half-open probes, gradual ramp, watch overload |
| "Lower errors mean service recovered." | Breaker may block all calls while users fail | Measure original requests, breaker rejects, end-to-end success |
| "Tweak one knob and watch CPU." | Ignores data, retries elsewhere, queues, SLOs | Multi-layer before/after checks, hypotheses, stop thresholds |
| "After incident, restore all old thresholds." | Can re-trigger retry storms or drop requests | Relax carefully with proof of dependency capacity |

## 16. Scenario Exercises

**Scenario A — Overlapping timeouts.** Checkout has a 2s end-to-end deadline, yet Service B sets a 3s timeout for a dependency and a proxy in front of B cuts connections after 1s. The team suggests raising Checkout's timeout to 5s.

*Hint:* Identify which layer cuts first, where wait time actually occurs, end-to-end SLO, and slowdown source. Raising Checkout's timeout will not fix a 1s proxy cutoff and may hold resources longer. Rebuild per-hop deadline budgets, test, and measure real outcomes.

**Scenario B — Retry amplification.** One original request can get up to 3 attempts from the API gateway; the downstream service also tries the database up to 3 times. The database starts saturating.

*Hint:* Worst case sends up to 9 DB calls per original request under nested retries; assign which layer owns retries, apply shared budgets, backoff+jitter, and stop retrying when DB saturates. Verify attempts per original request before/after.

**Scenario C — Breaker opens on tiny samples.** A low-traffic endpoint sees one error in a minute; its breaker uses a 50% error threshold with no minimum request count, so it trips open immediately.

*Hint:* 100% error across one sample is not enough to conclude the dependency is broadly down. Tune minimum sample counts/windows to traffic, add supplementary health signals, track false trips, and ensure critical functions are not blocked groundlessly.

**Scenario D — Written transaction without ACK.** Client times out after sending a charge command; gateway delivers a late confirmation webhook while the worker prepares to retry immediately because it saw no HTTP 200.

*Hint:* Never retry blindly. Record unknown state, use idempotency keys/transaction IDs, reconcile against gateway and webhook; take next steps only with reliable evidence. If needed, throttle new transaction intake and communicate status.

**Scenario E — Breaker closed means incident over?** After 30s Open, a breaker goes half-open, one probe passes, and it lets 100% traffic back in. Upstream overloads again.

*Hint:* One probe does not represent full load. Require bounded probes, stability criteria, concurrency/bulkhead management, and stepped traffic ramp; monitor downstream saturation and stop on bad signals.

**Scenario F — 5xx dropped yet customers still fail.** After enabling a breaker, upstream 5xx drops near 0, yet 70% of checkout requests reject client-side because the breaker is Open.

*Hint:* Never declare recovery. Measure original transaction completion and breaker rejections, evaluate fallbacks/intentional rejections, announce degraded status, and continue restoring the dependency or switching approaches.

## 17. Brief On-Call Shift Checklist

**Before tuning**

- [ ] Verify user impact, severity, and data correctness.
- [ ] Measure original requests, attempts, per-hop timeouts, p95/p99, errors, queue/in-flight, and saturation points.
- [ ] Verify SDK/proxy/service-mesh timeout semantics and end-to-end deadlines.
- [ ] Classify whether operations are retry-safe; check idempotency and unknown outcomes.
- [ ] Inspect breaker state, rolling window, sample count, scope, fallback, and half-open probes.
- [ ] Lock scope, owner, before/after policies, stop thresholds, and backout plan.

**After tuning**

- [ ] Confirm new configs actually took effect across relevant clients/instances.
- [ ] Compare attempts per original request, timeout errors, breaker rejects, and downstream load.
- [ ] Check core business flows, useful throughput, latency, duplicate/missing data, and rejected requests.
- [ ] Monitor stability and retries/breakers as dependency recovers, avoiding overlapping edits.
- [ ] Communicate degraded status with update checkpoints; hand off owners and remaining consequences.
- [ ] Relax policies carefully, reconcile backlog, update runbooks and blameless postmortems.

## Takeaways

- **Timeouts/deadlines** bound waiting and protect end-to-end budgets; timeouts do not prove server tasks never finished.
- **Retries** help only for transient errors, safe-to-repeat operations, and remaining time/load budgets; use backoff, jitter, attempt caps, and retry budgets.
- **Circuit breakers** stop pushing load into failing dependencies, yet require sufficient samples, matching scope, safe fallbacks, and bounded recovery probes.
- **The most important evidence** is accurate business completion rates, safe data, and stable downstream load—not timeout or HTTP 5xx counts alone.

In Incident Command, tune policies using **testable hypotheses, data risks, and before/after metrics**, never reflexive timeout or retry bumps. Post-mitigation, recover in steps, clarify remaining risks, and feed lessons into postmortems, runbooks, and drills so future decisions are safer and more consistent.
