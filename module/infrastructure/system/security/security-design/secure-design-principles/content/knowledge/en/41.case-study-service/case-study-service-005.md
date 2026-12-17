# Timeouts and Circuit Breakers: A Case Study on Designing Safe Services Under Dependency Degradation

## 1. Opening scenario: "waiting a bit longer" can bring down the entire system

A hypothetical SaaS platform named **HarborOrders** provides an ordering API for multiple organizations (tenants). Every order creation request must verify identity, evaluate caller permissions, check inventory, and record order state. Orders requiring immediate payment also call a payment provider. The system also displays product recommendations and sends notifications through an external provider.

During a promotional event, the inventory checking service begins responding slowly: response times climb from tens of milliseconds to several seconds. The API layer has no explicit timeout and automatically retries three times. Unfinished requests hold onto connections, memory, and workers. Incoming request rates do not drop, the database pool gradually exhausts, and eventually unrelated features start failing too.

One engineer suggests: "whenever a dependency times out, just let the request pass so customers aren't disrupted." Applied to authorization, unauthorized actions could execute. Applied to payment, orders could be marked paid before provider confirmation. Applied to non-essential recommendations, falling back to an approved public list could be a reasonable option.

The problem is not merely reducing latency. The challenge is **bounding wait time and held resources**, **preventing failure amplification**, **upholding security invariants**, and **recovering verifiably**.

### Role of this lesson

The **Timeout and circuit breaker** lesson belongs to the **Case study service** chapter of the **Secure Design Principles** module. Through a concrete service, we apply:

- **Least privilege:** dependency failures never allow switching to a broadly privileged principal.
- **Secure by default:** missing trusted decisions never convert into granted access.
- **Defense in depth:** timeouts, circuit breakers, bulkheads, quotas, IAM, and transactions each limit damage through distinct mechanisms.
- **Fail secure:** when authorization or payment outcomes remain unverified, the system never assumes success.
- **Trust boundaries:** every service, cache, replica, queue, and provider maintains its own provenance, validity, and privilege contracts.
- **Attack-surface reduction:** never allow an uncontrolled fallback path to persist indefinitely.

### Learning outcomes

After this lesson, learners will be able to:

1. Distinguish timeouts, deadlines, retries, circuit breakers, bulkheads, rate limits, and load shedding.
2. Allocate time budgets across a multi-call request, avoiding exceeded deadlines and retry storms.
3. Design a **closed/open/half-open** state machine, classify errors, and define state transition rules.
4. Decide safe degradation behaviors for policy engines, inventory, payments, and recommendations when degraded.
5. Define idempotency, unknown-outcome states, and reconciliation.
6. Test fault injection, observability, threshold tuning, and production rollback mechanisms.

## 2. Assumed architecture of HarborOrders

An order creation request traverses the following components:

~~~mermaid
flowchart TD
    Client["Client / tenant user"] --> Edge["API gateway: TLS, identity, quotas"]
    Edge --> API["Order API / application use case"]
    API --> Policy["Authorization service"]
    API --> Stock["Inventory service"]
    API --> DB[("Order DB + outbox")]
    API --> Pay["Payment provider adapter"]
    API --> Rec["Recommendation service (optional)"]
    DB --> Outbox["Outbox publisher"]
    Outbox --> Q["Message queue"]
    Q --> Worker["Notification worker"]
    Worker --> Notify["Email provider"]
    API --> Audit["Audit pipeline"]
~~~

The software runs across multiple instances, yet shares several dependencies such as the database, connection pools, and policy service. Consequently, failure in one downstream can ripple across many business flows.

### Actions carry different risk levels

| Action | Critical dependencies | How far may it degrade? |
| --- | --- | --- |
| View public showcase page | Recommendation | Use verified public list or omit recommendations |
| Read a tenant's orders | Authentication, authorization, data store | Never return sensitive data if permissions cannot be verified |
| Create unpaid order | AuthZ, inventory, order DB | Accept per contract only with verified reservation and reliable state write |
| Pay for order | Payment provider and order state | Timeout produces unknown outcome; must reconcile |
| Grant tenant admin role | Policy/approval and audit | Never permit without required decision or evidence |
| Send confirmation email | Durable queue, email provider | Can queue and retry once primary transaction commits |

**Note:** an HTTP success response is not the sole metric. The system must return a state that is **correct both business-wise and security-wise**.

## 3. Setting security invariants and operational goals before picking thresholds

A service can be very fast yet insecure, or theoretically safe yet reject every user due to misconfigured timeouts. Therefore, before picking 200 ms or 500 ms, establish:

### Non-negotiable invariants

1. Never operate on tenant-private data without verifying actor, action, resource, and tenant.
2. Never treat a policy engine timeout, expired cached decision, or invalid result as `PERMIT`.
3. Never mark an order paid before the payment outcome is authoritatively confirmed.
4. Never create duplicate reservations or payments through retries.
5. Never ship goods or provision paid resources based on an `UNKNOWN` state.
6. Never drop TLS, peer checks, signatures, or KMS checks merely because a dependency is slow.
7. Never use a system-wide admin service account as a default fallback.
8. Never route tenant A's requests to a cache/replica holding tenant B's data.
9. Never report a task completed when it was only enqueued and not yet executed.
10. Never disable mandatory auditing without an approved failure-handling contract.

### Assumed operational targets

| Metric | Illustrative target | Interpretation |
| --- | --- | --- |
| API latency | Most requests finish within a chosen deadline | Measure per operation type; do not pick one threshold for all APIs |
| Error rate | Stay within service error budget | Never trade security failures for higher 2xx rates |
| Downstream utilization | Prevent connection/thread pool exhaustion | Enforce concurrency limits and backpressure |
| Recovery time | Circuits do not stay Open longer than needed | Safe probing and auto-recovery |
| Security correctness | Zero unauthorized successful operations | Negative/fault tests, security canaries |
| Transaction integrity | Zero double payments or duplicate orders | Idempotency and reconciliation |

Numerical values in later sections are **hypothetical examples**, not recommended production defaults for every system. Measure latency distributions, SLOs, resource budgets, peak loads, and failure consequences.

## 4. Classifying dependency errors before applying fallbacks

Not all unsuccessful responses mean the same thing. If a client sends malformed data, retrying will not help. If policy returns `DENY`, the circuit breaker must not interpret that as "downstream is broken" and fall back to an unchecked path.

| Error/result class | Example | Retryable? | Should circuit breaker count as technical failure? |
| --- | --- | --- | --- |
| Dependency timeout | No response before deadline | Depends on operation and remaining time | Usually yes, per policy |
| Connection reset / unavailable | Unable to establish connection | Usually conditionally | Usually yes |
| Dependency HTTP 5xx | Server error | Usually conditionally | Usually yes |
| Rate limit 429 | Provider throttling | Follow `Retry-After` and budget | Per contract; do not default to 5xx |
| HTTP 400 invalid request | Invalid schema | No, fix request | No |
| Valid HTTP 401/403 | Missing identity or unauthorized | No (never retry to gain access) | No |
| Valid `DENY` decision | Policy rejects action | No | No |
| Invalid signature/issuer/audience | Untrusted token or response | Never retry over weaker channel | May trigger separate security incident handling |
| HTTP 200 invalid schema | Insufficient data to evaluate | Never treat as success | Often counts as invalid result |
| Payment request timeout | May have committed at provider | Never retry to create a new charge | Per adapter, outcome remains `UNKNOWN` |
| User canceled request | Client abort | Typically halt uncommitted work | Do not blindly blame dependency |

**Result classification must be semantic**, not purely by HTTP status. An HTTP 200 carrying an expired policy decision is still untrusted data. A legitimate HTTP 403 is no reason to trip a circuit.

## 5. Timeout and deadline: two concepts that cannot be conflated

A **timeout** bounds how long a single operation waits, such as reading a response from Inventory Service. A **deadline** is an absolute point in time (or remaining monotonic duration) by which the entire request must finish or abort.

### Why deadlines matter

If the parent request has 400 ms left while a child call allows 2 seconds, the system holds resources doing work the client is no longer waiting for. If every layer sets an independent 1-second timeout without propagating deadlines, the call chain can span many seconds.

~~~text
Client → Order API → Policy → Inventory → Order DB

Wrong:
  Policy timeout = 1,000 ms
  Inventory timeout = 1,000 ms
  DB timeout = 1,000 ms
  Each layer retries independently, no end-to-end deadline.

Right in principle:
  Overall request deadline = one defined bound
  Each call uses only remaining time and its own budget
  Stop retrying once insufficient time remains to finish safely
~~~

### Different layers of timeouts

| Timeout | Role | Consequence if misconfigured |
| --- | --- | --- |
| Connection timeout | Avoid waiting indefinitely for TCP/TLS setup | Exhausts sockets and pools when endpoint is unreachable |
| TLS handshake timeout | Bounds handshake duration | Resource exhaustion or prematurely drops valid links |
| Response/header timeout | Bounds waiting for server to begin responding | Requests linger beyond target latency |
| Read/stream idle timeout | Stops stalled streams making zero progress | Downloads hang forever |
| Per-attempt timeout | Bounds one downstream call attempt | Retries consume the entire deadline |
| Overall request deadline | Bounds the whole operation | Call chains exceed SLO or outlive client aborts |
| Server-side processing deadline | Bounds downstream resources | Downstream wastes work after upstream stops |

For long upload/download streams, do not blindly enforce one short timeout across the whole payload; separate overall deadlines, idle timeouts, bandwidth bounds, and size policies.

## 6. Allocating a time budget for a concrete request

Assume an API creating an **order without immediate payment** has an overall deadline of **1,200 ms**. Using peak-load measurements, the team builds an illustrative budget:

| Stage | Max budget | Notes |
| --- | ---: | --- |
| Token parse and verification at API | 50 ms | Avoid online login calls on paths verifiable locally per policy |
| Policy check | 230 ms | Fail secure if decision is missing |
| Inventory reservation | 350 ms | Requires idempotency per order intent |
| Order database transaction | 250 ms | Includes writing outbox if required |
| Response serialization | 70 ms | Explicit status formatting |
| Operational buffer | 250 ms | Accounts for scheduling, network jitter, and overhead |
| **Total** | **1,200 ms** | Example budget, not a production SLO |

These numbers are **budget caps**, meaning each stage does not necessarily spend its full share before advancing. If an earlier step finishes early, the application still caps subsequent calls by the remaining deadline.

### Basic formula

Let $D$ be the overall request deadline; at elapsed time $t$, the **remaining budget** is:

\[
B_{\mathrm{remaining}} = \max(0, D - t)
\]

Call $i$ may wait at most:

\[
T_i = \min(T_{i,\mathrm{configured}}, B_{\mathrm{remaining}} - B_{\mathrm{reserve}})
\]

If $T_i$ is non-positive, **do not start a new call**. For deadline comparisons inside one process, use a monotonic clock where supported; when propagating across the network, account for clock skew and bound durations sensibly.

### Example timeline

~~~text
t=0 ms       API receives request, 1,200 ms deadline remaining
t=40 ms      Authn complete, 1,160 ms remaining
t=210 ms     Policy PERMIT, 990 ms remaining
t=480 ms     Inventory reservation succeeded, 720 ms remaining
t=665 ms     Commit order + outbox, 535 ms remaining
t=710 ms     Response complete, 490 ms remaining

When Policy does not respond before per-call timeout:
  → Do not grant permission implicitly
  → Do not call Inventory or write order
  → Return appropriate transient error with required audit/metrics
~~~

**Key point:** if inventory already committed the reservation before the API timed out, the application must reconcile or rely on the idempotency key; a caller timeout does not prove downstream rolled back.

## 7. Deadline budgets and cancellation must propagate across layers

A canceled parent request should signal downstream to halt uncommitted work. However, **cancellation does not guarantee rollback** for operations already accepted or completed downstream.

~~~mermaid
sequenceDiagram
    actor U as Client
    participant API as Order API
    participant P as Policy Service
    participant I as Inventory Service
    participant DB as Order DB
    U->>API: POST /orders (deadline)
    API->>P: Evaluate with propagated budget
    P-->>API: PERMIT
    API->>I: Reserve with idempotency key + timeout
    alt Valid inventory response
      I-->>API: Reservation ID
      API->>DB: Commit order + outbox
      DB-->>API: Committed
      API-->>U: 201 Created
    else Timeout / result unknown
      API-->>U: Pending/unknown or unavailable per contract
      API->>I: Reconcile by reservation key when safe
    end
~~~

### Rules the design must reflect

1. Parents pass the deadline or remaining timeout budget down to dependencies via a trusted protocol.
2. Each service enforces its own ceiling; never trust an unbounded deadline supplied by a client.
3. On cancel, release connection/pool resources cleanly and halt unnecessary retries.
4. For dispatched side effects, persist the intent/job ID and verify authoritative state.
5. Never call again to create a new reservation just because a response was lost.
6. Distinguish **client canceled** from **downstream timeout** in metrics and breakers.
7. Avoid overly aggressive timeouts that trigger false failures and retry storms; measure empirically.

For absolute timestamps in request headers, restrict trust in externally supplied clocks. Propagate internal duration budgets to mitigate clock skew while preventing callers from arbitrarily extending budgets.

## 8. Choosing timeouts with data, not intuition

One approach selects timeouts from latency distributions under **realistic load** and an acceptable false-timeout rate. For instance, if picking a timeout near a high percentile of latency, inspect distributions by region, tenant, time of day, and load level.

However:

- **P99 under normal load is not P99 during an outage.** Test under rising queueing and resource contention.
- Calls carry side effects; a caller timeout does not automatically halt downstream execution.
- New connections incur DNS/TLS/handshake overhead unlike pooled connections.
- Too-tight deadlines cause retry amplification, worsening degradation.
- Too-loose deadlines drain pools and inflate tail latency for unrelated requests.
- Mean latency hides tail latency and per-tenant starvation.

### Threshold-setting workflow

1. Measure latency distributions per dependency, endpoint, payload size, region, and load.
2. Derive upper bounds from the parent request's SLO and remaining steps.
3. Establish the false-timeout budget and security/transactional impact.
4. Set connection timeouts, per-attempt timeouts, and overall deadlines separately.
5. Test with fault injection and peak load, measuring pools, retry counts, and error codes.
6. Canary deploy, observe, and tune alongside downstream owners.

No single timeout threshold is universally safe across all services.

## 9. Conditional retries: boosting availability without amplifying failure

A single retried request across layers can multiply downstream load. If 4 independent layers each attempt up to 3 tries, worst-case calls hitting the deepest layer can reach:

\[
3^4 = 81
\]

This is a theoretical bound when every layer truly retries its entire child call; other topologies yield different counts. Even so, it illustrates **retry amplification**.

### Safe retry rules

- Retry only failures classified as potentially transient; never retry denies or invalid credentials.
- Use **exponential backoff with jitter**, capping attempts and total duration.
- Respect `Retry-After` or rate limits per provider contracts where reasonable.
- Enforce a **retry budget** and concurrency caps so the entire fleet does not hammer a struggling downstream together.
- For write operations, retry only with an idempotency contract or certainty that no side effect occurred.
- Never retry if remaining deadline is too short for a meaningful attempt.
- Track retry effectiveness: request recovery rate, extra load cost, and duplicates.

### Illustrative backoff

An assumed policy for idempotent read requests: first attempt immediately; first retry waits a random duration in 0–100 ms; next retry waits in 0–200 ms; then stop. This is **not a universal optimal config**. Attempts remain bounded by overall request deadline and total retry budgets.

**Jitter** prevents instances from retrying in lockstep. Still, during prolonged outages, pausing calls via a circuit breaker and bounding resources is far more effective than persistent retries.

## 10. Idempotency: preventing timeouts from becoming two transactions

**Idempotency** means sending the same operation multiple times with the same identifier produces no additional business effects beyond what the contract specifies. This property is vital for order creation, inventory holds, and payments.

### Reservation creation flow

1. The client sends a request with a properly generated idempotency key scoped by principal/tenant.
2. The API persists the intent or forwards the same key to Inventory Service.
3. Inventory stores the result keyed by the idempotency key and verified payload semantics.
4. If the response is lost, the caller queries status by key or performs controlled retries with the **same key**.
5. If an existing key is reused with a different payload, the system rejects the conflict.
6. Keys have a TTL/retention matching the transaction and reconciliation window; never purge prematurely and allow duplicate side effects.

### Example event

~~~json
{
  "request_id": "req-58a1",
  "tenant_ref": "tenant-A",
  "order_intent_ref": "intent-4be9",
  "idempotency_ref": "idem-91d2",
  "action": "inventory.reserve",
  "outcome": "unknown",
  "dependency": "inventory-primary"
}
~~~

This event describes an **unknown outcome**; it must not be treated as proof the reservation either failed or succeeded. Never log raw tokens or sensitive payment details alongside idempotency keys.

### Why POST is not automatically safe to retry

A request can time out **after downstream commits but before the caller receives the reply**. On a `POST` lacking deduplication/reconciliation, a second attempt can create a duplicate order, double hold, or double charge. Merely using an HTTP method or naming a header `Idempotency-Key` is not enough; the backend must enforce the contract.

## 11. What problem does a circuit breaker solve?

A **circuit breaker** is a caller-side or intermediary mechanism that temporarily stops calling a dependency whose failures/latency exceed thresholds, reducing wasted requests and preventing cascading overload. It **does not fix downstream bugs**, replace retry budgets, provide safe fallback logic automatically, or guarantee instant recovery.

### Three typical states

| State | Behavior | Meaning |
| --- | --- | --- |
| **CLOSED** | Calls downstream normally and records outcomes | Open threshold not reached |
| **OPEN** | Immediately stops calling downstream, returning defined fallback/error | Sheds load and fails fast |
| **HALF_OPEN** | Lets a small number of probe requests through to downstream | Tests whether recovery criteria are met |

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure / slow-call threshold reached
    Open --> HalfOpen: Open duration elapsed
    HalfOpen --> Closed: Sufficient successful probes
    HalfOpen --> Open: Probe failure / degradation
~~~

**OPEN never means PERMIT.** If the circuit protects the authorization service, requests lacking a valid decision must still be denied or receive `unavailable`. If the circuit protects recommendations, the API can return a verified public catalog.

## 12. Key circuit breaker parameters

A meaningful configuration must specify:

| Parameter | Role | Pitfall |
| --- | --- | --- |
| Minimum calls | Evaluates error rate only after enough observations | A single error trips circuits fleet-wide |
| Sliding window | Sample span by count or time | Too-short window causes state oscillation |
| Failure-rate threshold | Fraction of technical failures triggering OPEN | Counting valid `DENY` trips the breaker erroneously |
| Slow-call threshold | Fraction of calls exceeding slow latency threshold | Confusing slow downstream with client aborts |
| Open duration | Wait interval before probing | Too short causes retry floods; too long prolongs outages |
| Half-open permitted calls | Caps concurrent probe requests | Entire fleet probes simultaneously causing overload |
| Success criteria | Condition to close the circuit | One successful call does not prove full health |
| Error classification | Which errors update breaker state | Treating 401/403 or invalid tokens as infra outages |
| Fallback policy | What to return when circuit is open | Security bypass branch or fake success |
| Observability | Events, reasons, durations, and ownership | Circuit stuck Open for hours unnoticed |

### Purely illustrative parameter set

~~~yaml
dependency: recommendation-service
circuit_breaker:
  sliding_window_type: count
  sliding_window_size: 40
  minimum_number_of_calls: 20
  failure_rate_threshold_percent: 50
  wait_duration_in_open_state_ms: 5000
  permitted_half_open_calls: 3
  slow_call_duration_ms: 300
  slow_call_rate_threshold_percent: 70
fallback:
  action: omit_nonessential_recommendations
  response_label: degraded
~~~

Values in this example **must not be copied verbatim into production**. Tune thresholds from real distributions, traffic, and criticality. Libraries often share parameter names with differing semantics; always read the exact contract of the library used.

## 13. When does a circuit breaker open? Ratios, sample size, and noise

Suppose the sliding window holds the last 40 calls to Inventory Service, with 24 successes and 16 timeouts. The failure rate is:

\[
\frac{16}{40}\times100\%=40\%
\]

If the open threshold is 50% with minimum calls = 20, **it does not open on failure rate yet** (assuming no other open condition triggers). If 22 of 40 time out (55%), it can open provided all accompanying criteria are met.

### Why minimum calls are necessary

A dependency called once per hour should not trip open for 30 minutes on a single timeout if doing so disrupts whole workflows. Conversely, a high-volume dependency needs rapid fault detection before exhausting connection pools.

### Counting slow calls separately from errors

A call succeeding after 3 seconds can still **exhaust resources** when the parent request has only a 1-second budget. A breaker can track slow-call rates alongside failure rates, provided the slow threshold is calibrated properly and does not trip merely because clients send unreasonably short deadlines.

### Choosing a meaningful rolling window

- **Count-based** windows react based on observed call volume.
- **Time-based** windows react over a defined time span.
- Windows too short oscillate; windows too long delay outage detection.
- One tenant's errors should not necessarily block all tenants, yet partitioning breakers too finely creates unmanageable state/pools.

**Breakers must reflect dependency failures, not an excuse to "open a fallback shortcut."**

## 14. Scoping circuit breaker granularity to avoid cross-tenant contagion

A single global breaker across all request types causes collateral damage:

- Recommendation errors for tenant A turn off recommendations for tenant B.
- API 403 responses from an unauthorized actor get counted as failures, tripping the Policy breaker Open.
- Large file downloads cause short metadata reads to be misclassified as slow.
- An upstream attacker sends thousands of malformed requests to trip the breaker deliberately.

### Grouping strategies

Key breakers to fit the risk: by dependency, endpoint group, region, workload, provider, or tenant class. Never allocate unbounded per-user breakers, as memory and state-management overhead can explode.

| Model | Advantages | Trade-offs |
| --- | --- | --- |
| One breaker per dependency | Simple, easy to observe | Can cause wide blast radius |
| Per endpoint/operation | Separates reads/writes and latency profiles | More state; requires inventory |
| Per region/provider | Isolates outages by source | Needs reliable routing/health state |
| By tenant class or quota pool | Limits noisy neighbors | State explosion if keyed on arbitrary inputs |
| Breaker + bulkhead combined | Caps both call rates and resource usage | More complex configuration and testing |

**Never trust client-supplied `tenantId` to partition breakers.** Verify tenant context at the appropriate boundary; otherwise attackers can skew statistics and starve resources.

## 15. Closed, Open, and Half-Open in a real timeline

Consider a breaker protecting Recommendation Service with a sufficient sample window. Suppose an incident starts at 14:00:

~~~text
14:00:00  CLOSED: most requests succeed.
14:00:03  5xx errors and timeouts rise; window meets minimum calls.
14:00:04  Failure threshold exceeded, CLOSED → OPEN.
14:00:04  API skips recommendation call, returns verified public products.
14:00:09  OPEN wait duration elapses, transitions to HALF_OPEN.
14:00:09  Only 3 probes permitted; other requests fail fast/degrade.
14:00:10  Probe #1 succeeds, #2 succeeds, #3 times out.
14:00:10  HALF_OPEN → OPEN, waiting again per policy.
14:00:17  Next HALF_OPEN, probes meet success criteria.
14:00:18  HALF_OPEN → CLOSED, traffic ramps back cleanly.
~~~

In this example, one failed probe reopening the circuit is a **policy choice**. Some libraries require more samples or apply different error ratios. Document the exact semantics of your chosen library.

### Preventing rapid open/close cycling

**Flapping** happens when a dependency recovers partially. Mitigations:

- Use appropriate minimum sample counts and sliding windows.
- Cap half-open probes and ramp traffic back gradually.
- Apply backoff/jitter to Open duration during prolonged outages if supported by library and SLOs.
- Keep probe payloads lightweight and free of dangerous side effects.
- Combine bulkheads and concurrency limits so upstream traffic does not stampede downstream the moment the circuit closes.
- Track transition counts and reasons to spot overly sensitive thresholds.

**Never call a live payment API purely as a health probe** if each call risks side effects. Use safe probes or business requests protected by idempotency and state controls.

## 16. Circuit breakers for Policy Service: fail fast yet deny by default

This is the single most important safety rule. If Policy Service's circuit opens, the caller must never skip authorization as a non-essential step.

### Decision contract

~~~typescript
type AuthorizationDecision =
  | {
      kind: "permit";
      actorId: string;
      tenantId: string;
      action: string;
      resourceId: string;
      policyVersion: string;
      validUntilMs: number;
    }
  | { kind: "deny"; reasonCode: string }
  | { kind: "unavailable"; reasonCode: string }
  | { kind: "invalid"; reasonCode: string };

function isPermitForRequest(
  result: AuthorizationDecision,
  request: {
    actorId: string;
    tenantId: string;
    action: string;
    resourceId: string;
  }
): boolean {
  return result.kind === "permit"
    && result.actorId === request.actorId
    && result.tenantId === request.tenantId
    && result.action === request.action
    && result.resourceId === request.resourceId
    && result.validUntilMs > Date.now();
}
~~~

This is a **very small slice** of authorization verification. Production also requires verifying decision provenance, policy version, signature/transport, resource state, revocation, and explicit conditions. Never let callers construct objects with `kind = "permit"`.

### Policy breaker state matrix

| Policy breaker state | Existing control | Behavior for sensitive reads/writes |
| --- | --- | --- |
| CLOSED | Valid policy `PERMIT` | Proceed per scope and domain rules |
| CLOSED | Policy `DENY` | Reject; do not count `DENY` as infrastructure failure |
| CLOSED | Policy result invalid | Reject/unavailable, alert on source integrity |
| OPEN | Cannot obtain current decision | Do not execute; return unavailable or deny per contract |
| HALF_OPEN | Probe has not returned | Do not implicitly permit other requests |
| HALF_OPEN | Probe returns valid success | Process only authorized calls holding their own decisions |

If the application has an approved **offline signed policy bundle**, it may be used only for defined operations with trusted provenance, freshness, scope, and revocation modeling. Never reuse stale cached decisions by default for PII exports or admin grants requiring live authorization.

### Separating policy denials from service failures

A Policy API returning 403 or a valid `DENY` decision **is not a service outage**. Counting `DENY` responses as failures lets an attacker send unauthorized requests to trip the breaker intentionally and cause a DoS.

Conversely, an HTTP 200 with a bad signature or mismatched tenant is not a permit; handle it as an invalid response with dedicated security signaling.

## 17. Timeouts in payments: an unknown outcome is not a failure

HarborOrders calls a provider to capture funds. A classic scenario:

1. Order API sends a capture with a payment attempt ID and idempotency key.
2. The provider commits the capture on its side.
3. The network drops before the caller receives the reply.
4. Timeout triggers; the caller **does not know** whether money was charged.

If the app marks `FAILED` and creates a new capture via a backup provider, the customer may be double-charged. If it marks `PAID` without proof, goods could ship unpaid.

### State machine

~~~mermaid
stateDiagram-v2
    [*] --> Initiated
    Initiated --> Submitted: Request with idempotency key
    Submitted --> Confirmed: Authoritative provider proof
    Submitted --> Rejected: Final provider rejection
    Submitted --> Unknown: Timeout / lost response
    Unknown --> Reconciling: Trusted status lookup/webhook
    Reconciling --> Confirmed: Matching and valid status
    Reconciling --> Rejected: Provider confirms unprocessed/rejected
    Reconciling --> Unknown: No trusted result yet
~~~

### Contract with the payment circuit breaker

- **OPEN:** stop sending new capture requests along the failing dependency path; never mark orders `PAID`.
- **HALF_OPEN:** never use side-effecting captures as random health checks. If probing with live requests, obey idempotency contracts and business authorization.
- **Timeout after submit:** set state to `UNKNOWN` and persist the payment attempt; never retry with a fresh key.
- **Backup provider:** consider only after confirming the prior attempt's final state and cross-provider rules; idempotency keys rarely transfer automatically across providers.
- **Status lookup/webhooks:** verify origin, signature, invoice/order/amount/currency, and anti-replay.
- **Order fulfillment:** never dispatch goods on unverified status.

**A circuit breaker protects upstream resources**; it cannot determine whether a provider committed a transaction. Reconciliation is a distinct responsibility.

## 18. Recommendations may degrade, yet fallback data still requires trust

Unlike authorization or payment, recommendations are typically optional. When the breaker opens, Order API can:

1. Omit the recommendation block while keeping core tasks running.
2. Serve a **verified public catalog** still within its valid TTL.
3. Surface a degraded indicator if UX/contracts require, without masking unrelated business errors.

### Conditions that must not be skipped

- Caches shared across all users must never contain tenant-private pricing or customer data.
- Never serve items made private or deleted that an unrefreshed cache still holds.
- Enforce staleness bounds and verify provenance, version, and data classification.
- Never follow arbitrary URLs from downstream internally without SSRF protections.
- Never let clients pass a query flag to "skip authorization" and force a fallback.

**Safe degradation** means shedding low-risk capability, never replacing a security control with unconditional allow behavior.

## 19. Bulkheads, concurrency limits, and load shedding

A breaker opens only after observing failures; before reaching its threshold, slow requests can still consume the entire connection pool. A **bulkhead** isolates resources per dependency group or work class.

| Mechanism | What it protects | Difference from circuit breaker |
| --- | --- | --- |
| Timeout/deadline | Prevents holding one request too long | Bounds duration per task |
| Circuit breaker | Stops calling persistently failing dependencies | Driven by health state |
| Bulkhead | Stops one dependency from starving all pools | Caps resources and concurrency |
| Queue limit | Prevents unbounded backlog buildup | Bounds pending work |
| Rate limiter | Caps arrival rate per principal/tenant/route | Controls input volume |
| Load shedding | Rejects lower-priority work under overload | Protects core service capacity |
| Retry budget | Prevents amplifying downstream failures | Caps extra retry calls |

### Pool quota example

~~~text
Order API (single instance)
  Inventory call permits: 30 concurrent
  Payment status lookup: 10 concurrent
  Recommendation: 8 concurrent
  Audit/outbox resources: dedicated policy and capacity

If Recommendation slows down:
  8 permits saturate → new requests take fallback/degraded path.
  Recommendation never consumes 100% of Inventory connections.
~~~

Permit counts are illustrative. Measure throughput, latency, thread/connection usage, and queueing. A per-instance semaphore does not bound **fleet-wide total load** if instances autoscale suddenly; combine with downstream rate limits or capacity coordination.

### Never turn starvation into privilege escalation

When a pool saturates, fail fast or return 429/503. Never switch to a database superuser, skip tenant isolation, or disable auditing just to shed load.

## 20. Design sequence: deadline → bulkhead → breaker → call → result

A dependency request typically passes through layered resilience controls with distinct purposes. Conceptual flow:

~~~mermaid
flowchart TD
    A["Use case: actor/action/resource"] --> B{"Deadline budget left?"}
    B -->|"No"| U["Unavailable / timeout safely"]
    B -->|"Yes"| C{"Bulkhead has capacity?"}
    C -->|"No"| L["Load shed / fail fast"]
    C -->|"Yes"| D{"Circuit allows call?"}
    D -->|"No"| F["Per-task contract fallback"]
    D -->|"Yes"| E["Call dependency with timeout + identity"]
    E --> G{"Result class?"}
    G -->|"Success valid"| H["Validate semantics + security invariants"]
    G -->|"Transient failure"| R["Record failure, retry if eligible"]
    G -->|"Business DENY"| I["Record as valid deny, never permit"]
    G -->|"Invalid/untrusted"| J["Reject and trigger security handling"]
    R --> B
    H --> K["Execute permitted next step"]
~~~

**Exact implementation order** varies across libraries, yet invariants must hold:

- Do not hold a bulkhead permit unnecessarily if the circuit is already open and rejects the call.
- Never let a retry loop ignore deadlines or leak acquired resources.
- Never treat a fallback branch as a new authorizing PEP.
- Never skip result security validation when the circuit is closed.
- Emit metrics clearly separating attempts vs. requests and fail-fast reasons.

## 21. TypeScript pseudocode: coordinating timeout, breaker, and bulkhead

The snippet below illustrates an **orchestration contract**. Interfaces like `CircuitBreaker`, `Bulkhead`, `invokeWithTimeout`, and `classifyResult` represent hypothetical components requiring tested implementations. This pseudocode is not a drop-in replacement for production resilience libraries.

~~~typescript
type CallFailure =
  | { kind: "timeout"; retryable: true }
  | { kind: "unavailable"; retryable: true }
  | { kind: "rate_limited"; retryable: true; retryAfterMs: number }
  | { kind: "invalid_response"; retryable: false }
  | { kind: "business_deny"; retryable: false };

type CallResult<T> =
  | { kind: "success"; value: T }
  | { kind: "failure"; failure: CallFailure };

interface Clock {
  monotonicNowMs(): number;
}

interface CircuitBreaker {
  tryAcquireCallPermission(): boolean;
  recordSuccess(): void;
  recordFailure(reason: string): void;
  recordIgnoredResult(): void;
}

interface Bulkhead {
  tryAcquire(): (() => void) | null; // release callback
}

async function protectedCall<T>(
  deps: {
    clock: Clock;
    breaker: CircuitBreaker;
    bulkhead: Bulkhead;
    invokeWithTimeout: (timeoutMs: number) => Promise<CallResult<T>>;
  },
  deadlineMonotonicMs: number,
  configuredAttemptTimeoutMs: number
): Promise<CallResult<T>> {
  const remainingMs = deadlineMonotonicMs - deps.clock.monotonicNowMs();
  if (remainingMs <= 0) {
    return { kind: "failure", failure: { kind: "timeout", retryable: true } };
  }

  const release = deps.bulkhead.tryAcquire();
  if (!release) {
    return {
      kind: "failure",
      failure: { kind: "unavailable", retryable: true }
    };
  }

  try {
    if (!deps.breaker.tryAcquireCallPermission()) {
      return {
        kind: "failure",
        failure: { kind: "unavailable", retryable: true }
      };
    }

    const timeoutMs = Math.min(configuredAttemptTimeoutMs, remainingMs);
    // invokeWithTimeout must actually cancel the call or bound resources;
    // Promise.race alone does NOT stop network operations.
    const result = await deps.invokeWithTimeout(timeoutMs);

    if (result.kind === "success") {
      deps.breaker.recordSuccess();
      return result;
    }

    if (result.failure.kind === "business_deny") {
      deps.breaker.recordIgnoredResult();
    } else {
      deps.breaker.recordFailure(result.failure.kind);
    }
    return result;
  } finally {
    release();
  }
}
~~~

### Scope and caveats of the sample code

1. The code orchestrates **a single attempt**, omitting retry loops, fallback policies, and full state machines.
2. Classifying breaker outcomes (such as `rate_limited` or `invalid_response`) must follow specific contracts; the snippet simplifies to `recordFailure`, which is not a universal default.
3. Half-open permissions and transitions in production must be thread/concurrency-safe, guarding against double-release and races.
4. Cancellation must genuinely abort the client transport; `Promise.race` without aborting lets background operations keep running past timeout.
5. Business `DENY` is a valid policy outcome: it **must never** turn into `PERMIT` or count as a downstream outage.
6. If `invokeWithTimeout` throws rather than returning `CallResult`, production code must classify/update the breaker cleanly and release resources. The snippet omits exception mapping to highlight the contract.
7. For dispatched side effects, a timeout cannot reveal whether downstream committed; the business layer must apply idempotency and reconciliation.

### Fallback policy lives outside generic resilience wrappers

Never write a generic helper "if breaker opens, return true." The order use case decides:

- Policy unavailable → deny/temporarily unavailable.
- Inventory reservation unknown → pending or reconcile, never assert reserved.
- Payment unknown → verification-required state.
- Recommendation unavailable → omit recommendations or serve safe public snapshot.

This separates **resilience mechanics** from **security and business rules**.

## 22. Building an HTTP client with real timeouts and transport bounds

An anti-pattern uses `Promise.race` to return a timeout error while the underlying HTTP request keeps running and holding sockets. Pseudocode using `AbortController`:

~~~typescript
async function fetchJsonWithDeadline(
  url: string,
  timeoutMs: number,
  trustedHeaders: Record<string, string>
): Promise<unknown> {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), timeoutMs);

  try {
    const response = await fetch(url, {
      method: "GET",
      headers: trustedHeaders,
      signal: controller.signal,
      redirect: "error"
    });

    if (!response.ok) {
      throw new DownstreamHttpError(response.status);
    }
    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}
~~~

This snippet **does not cover all production requirements**: propagate and combine parent abort signals as supported by your runtime, cap response/stream byte sizes, configure DNS/connect/TLS timeouts, validate schemas, protect endpoints against SSRF, and manage connection pooling. An `AbortSignal` only stops the client from waiting/sending further—it **does not guarantee server-side side effects were canceled**.

### Protecting trust boundaries when switching endpoints

Never downgrade URLs from HTTPS to HTTP because TLS handshakes time out. Never trust client-supplied URLs to reach internal networks. For failover providers, verify endpoint allowlists, certificates/trust anchors, credentials, tenant routing, and data contracts before shifting traffic.

## 23. Multi-instance fleets: local breakers, state sync, and retry storms

HarborOrders runs 60 API instances. If each instance keeps a local breaker, all 60 may remain `CLOSED` as downstream begins failing, letting thousands of doomed calls through before gathering enough samples. When their Open timers expire nearly together, all 60 may send half-open probes simultaneously.

### Design options

| Design | Advantages | Risks |
| --- | --- | --- |
| Per-process local breaker | No new coordination dependency; fast reaction | Divergent states, potential half-open probe spikes |
| Centralized rate/concurrency limit | Controls total load reaching downstream | Introduces new control-plane dependency |
| Service mesh/sidecar outlier detection | Uniform policy at connection layer | May lack business and security semantics |
| Shared/coordinated breaker state | Fleet-wide visibility and coordinated probing | Latency, split brain, coordination point of failure |
| Adaptive capacity + load shedding | Reacts directly to downstream headroom | Harder to tune, requires fairness testing |

No single model fits all. **Local breakers** are usually a simple starting point; pair them with concurrency limits, jittered Open durations, backpressure contracts, and fleet-wide metrics. If using shared state, ensure it cannot become a dependency causing cascading resilience failures.

### Security failure mode of shared breakers

If one group of users sends invalid signatures or unauthorized requests and those count as 5xx, an attacker can trip breakers for all other tenants. Classify errors accurately and apply boundary quotas upstream so client errors never masquerade as service health failures.

## 24. A breaker is not a health check, and a health check is not authorization

A `/health` endpoint can return 200 while the service mis-evaluates authorization; conversely, a legitimate business request returning `DENY` can indicate policy enforcement is working properly.

### Separating three signal layers

1. **Liveness:** is the process running?
2. **Readiness:** is the instance fit to receive intended traffic?
3. **Correctness/security canary:** do outcomes uphold actor, tenant, state, integrity, and provenance invariants?

Circuit breakers generally track **live call outcomes** or properly defined health signals. Never jump from `health=200` to assuming every business action is authorized.

### Example policy canary

Create two test principals: actor A permitted to read resource A, actor B lacking permission. When running the canary:

- A's request must receive a valid `PERMIT`.
- B's request must receive `DENY`.
- If policy is unavailable, neither request becomes `allow`.
- Outcomes are audited/metered under the right labels without leaking sensitive data.

End-to-end observable tests confirm **controls remain actively enforced**, not merely that the process is alive.

## 25. Observability: measuring requests, attempts, and transitions separately

Metrics should distinguish:

| Metric | What it shows | When it is easily misinterpreted |
| --- | --- | --- |
| Request success/latency | End-user experience | Returning 2xx with wrong business state |
| Downstream attempt count | Actual outbound call cost | Retries inflate attempts well above requests |
| Timeout count by dependency | Pinpoints latency overruns | Client aborts misclassified as timeouts |
| Breaker state/transitions | When `OPEN`/`HALF_OPEN`/`CLOSED` occurred | Missing reason tags |
| Open duration | Time spent skipping downstream | Outages masked by fallbacks go unmeasured |
| Half-open probe outcomes | Evaluates recovery | Probe succeeds technically yet violates business semantics |
| Retry amplification ratio | Total attempts / original requests | Not grouped by call type |
| Bulkhead rejections | When pools saturate | Conflated with circuit fail-fast |
| Deadline budget exhausted | Requests lacking time for further calls | Prior steps over-consumed budget by design |
| Security `DENY`/`UNAVAILABLE` | Access enforcement vs. policy outages | Lumping both skews attack rates |
| Payment `UNKNOWN` backlog | Work requiring reconciliation | Auto-clearing pending timeouts without proof |
| Degraded-mode rate | Actual fallback frequency | Pages showing degraded content reported as fully "healthy" |

### Semantic trace

~~~text
trace_id: trace-92a1
request_id: req-014b
tenant_class: enterprise
operation: order.create
deadline_budget_ms: 1200
policy: permit / 170 ms
inventory: timeout / 350 ms / breaker=CLOSED
order_commit: not_started
api_outcome: unavailable
retry_attempts: 0
~~~

This illustrative trace omits tokens, emails, secrets, and order details. In practice, bound metric label cardinality and protect logs/traces according to classification and retention policies.

**Nice latency numbers when a breaker is OPEN are not enough.** Track degraded/rejected request rates and downstream recovery alongside verifying zero false permits.

## 26. Alerting and SLOs when a service is degraded

Base alerts on impact, not just circuit state transitions. A brief Open on recommendations may be acceptable; a prolonged Open on the Policy breaker can halt all sensitive operations.

| Signal | Illustrative priority | Response |
| --- | --- | --- |
| Policy unavailable spike on sensitive flows | High | Verify identity, PDP, caches, and trust anchors; preserve fail-secure |
| Payment `UNKNOWN` rising | High | Halt unsafe retries, reconcile payment attempts |
| Inventory timeouts and near-full pool | High | Inspect overload, shed load, cap retries |
| Brief Recommendation breaker Open | Medium/Low | Monitor degraded UX and dependency |
| Frequent breaker flapping | Medium/High by impact | Review thresholds/probes and downstream health |
| TLS verification failure on provider | Security incident | Never switch to unencrypted channels |
| Audit pipeline dropping mandatory events | High | Enforce fail-secure contract, preserve evidence |
| Cross-tenant canary unexpectedly `PERMIT`s | Critical | Halt risky flow, investigate immediately |

### SLIs must reflect business semantics

For Order API, track **valid order creation success rate**, **orders rejected due to dependency errors**, **latency**, and **orders in `UNKNOWN` awaiting reconciliation**. A true `202 Accepted` is not a paid order; KPIs must not aggregate statuses with different semantics.

Aggregate metrics must not hide single-tenant or single-region outages. Slice by criticality without placing personal data in metric labels.

## 27. API contract: responding accurately on timeouts and OPEN breakers

Clients should never have to guess state from `"Something went wrong"`.

| Scenario | Suggested HTTP | Key contract details |
| --- | --- | --- |
| Invalid token | 401 | Do not execute use case |
| Policy returns `DENY` | 403 or 404 per threat model | Never leak unauthorized data |
| Policy unavailable / breaker `OPEN` | 503 | Transient error, never grant implicitly |
| Overload / rate limit | 429 or 503 | Backoff/retry guidance where suitable |
| Request exceeded deadline | 504 at gateway or domain API error | Never claim transaction rolled back |
| Reservation/Payment `UNKNOWN` post-submit | 202 / status resource or domain status code | Include request/attempt ID and reconciliation path |
| Optional recommendation unavailable | 200 with valid core content or degraded metadata | Never serve forged sensitive data |
| Optimistic concurrency conflict | 409 | Client fetches fresh state and decides |

**These are suggested options** that must align with HTTP contracts, proxies, and real state. An HTTP 504 from a gateway does not mean downstream rolled back. HTTP 202 is valid only when the system **durably persisted the intent** for later processing.

### Unknown-status response sample

~~~json
{
  "request_id": "req-58a1",
  "order_intent_id": "intent-4be9",
  "state": "pending_verification",
  "message": "Your request has been received and is being verified.",
  "status_resource": "/v1/order-intents/intent-4be9"
}
~~~

Return `status_resource` only to callers authorized to query that intent; status endpoints must never become enumeration vectors for other tenants' orders.

## 28. Testing timeouts: separating pre-send failures from post-commit failures

A client timeout can strike at several points:

1. Unable to connect to dependency.
2. Connected, but request not fully transmitted.
3. Dependency received request and is processing.
4. Dependency committed, yet response never reached caller.
5. Caller received headers, then body stream dropped.

Points 3 and 4 are especially hazardous for writes. Without visibility into server progress, the system requires an **idempotency/reconciliation contract**.

### Test matrix

| Scenario | How to inject fault | Outcome to prove |
| --- | --- | --- |
| DNS returns no answer | Simulate resolver failure | Fails fast within budget, no hung threads |
| TLS handshake stalls | Stall handshake test | Times out; never skips certificates to proceed |
| Connection reset | Inject connection reset | Classified transient, retried within budget |
| Server reads request then hangs | Stall response | Times out/cancels, pool does not leak |
| Valid slow response | Delay below and above threshold | Neither trips prematurely nor hangs forever |
| Partial response | Truncate body mid-stream | Rejects unverified JSON/schema |
| Retry after client abort | Cancel parent request | Causes zero extra side effects |
| Inventory commits, response lost | Drop reply post-commit | Reservation is never duplicated |
| Payment captures, response lost | Drop reply post-commit | Order enters `UNKNOWN`, reconciliation prevents double capture |
| Clock skew or missing deadline | Alter budget timestamps | Never trusts invalid client timestamps |

### Measuring tests

Each test logs request ID, idempotency key reference, timestamp, deadline config, attempt count, breaker state, outcome, and DB/provider state. Do not merely assert "timeout exception thrown"—verify **zero bad side effects or resource leaks**.

## 29. Testing circuit breakers: states, load, and self-recovery

A state machine matters only if tests verify thresholds and transitions under real concurrency.

### Per-state tests

- **CLOSED:** successes record properly, valid `DENY` does not increment failures, timeouts classify properly.
- **CLOSED → OPEN:** reaching minimum calls and threshold triggers fail-fast only on subsequent calls per policy.
- **OPEN:** zero business downstream requests outside allowed probes; fallbacks match each use case.
- **OPEN → HALF_OPEN:** honors delay, does not unleash full concurrency immediately.
- **HALF_OPEN success:** meets required probe count and closing criteria; does not reset prematurely.
- **HALF_OPEN failure:** returns to OPEN per policy without triggering call floods.
- **Flapping:** dampened oscillation via sliding windows and probe limits.
- **Config change:** new thresholds versioned, audited, and rollback-ready; never opens privileges.

### Concurrency tests

~~~text
Assume:
  100 concurrent requests
  Breaker HALF_OPEN allows 3 probes
  Bulkhead caps at 20 dependency calls

Expected:
  At most 3 half-open probes actually dispatched per policy.
  Remaining requests receive fallback/error swiftly and cleanly.
  No double-release of bulkhead permits.
  No race closes the breaker on a single success.
  No sensitive request receives permit lacking policy.
~~~

Across multiple instances, measure fleet-wide probe totals; 3 permits per instance across many nodes can still send many probes altogether.

## 30. Fault injection across architectural layers

Test not only downstream "down," but also dependencies returning corrupted or untrusted results.

| Component | Intentionally injected fault | Invariant to uphold |
| --- | --- | --- |
| Policy Engine | Timeout, 5xx, invalid signature, stale version | Never grants unauthorized access |
| IdP/JWKS | Timeout, key rotation, expired token | Never skips token verification |
| Inventory | Slow response, duplicate reservation, stale stock | Never sells on unverified reservations |
| Payment | Timeout after commit, duplicate webhooks | Never double charges or fakes `PAID` |
| Database | Pool exhaustion, deadlock, write timeout | Never fakes commit; accurate transaction state |
| Recommendation | 5xx, slow calls, stale cache | Degrades only non-sensitive content |
| Notification | Queue unavailable, provider 429 | Never reports sent if unsent; safe retries |
| KMS/Secrets | Decrypt denied, key unavailable | Never exports plaintext keys or skips encryption |
| Audit sink | Collector offline, queue full | Preserves mandatory audits per contract |
| DNS/TLS | Wrong peer, invalid certificate | Never switches to unverified channels |

### Safety rules for fault testing

Run first in staging/test with synthetic data and compatible builds. In production, use only approved low-blast-radius canaries/chaos with observers, stop conditions, and rollback plans. Never run experiments that corrupt live payments or expose real customer data to prove resilience.

## 31. Defending against adversarial attacks aimed at tripping breakers

A circuit breaker is an operational control, yet if attackers can manipulate error signals, they can cause DoS or force weaker fallback branches.

### Attack vectors

1. Flood invalid tokens to turn 401/403 into Policy Service "failures."
2. Send huge payloads or deliberately expensive requests pushing latency past slow-call thresholds.
3. Send periodic bursts keeping circuits oscillating between `OPEN` and `HALF_OPEN`.
4. Supply arbitrary `tenantId` values to occupy breaker buckets or quotas.
5. Spoof health signals or malformed 200 responses to induce inconsistent decisions.
6. Intentionally trigger timeouts to exploit unchecked fallback branches.
7. Shift traffic to less-secure or unaudited backup endpoints/providers.

### Defensive controls

- Enforce rate/size limits and authentication at the boundary before calling protected downstreams.
- Separate technical failures from legitimate business rejections.
- Breakers never issue **`PERMIT`** decisions; they only govern whether calling a dependency may be attempted.
- Never allow clients to specify `force_fallback`, `debug_allow`, or arbitrary provider URLs.
- Isolate per-tenant and per-workload resources to contain noisy neighbors.
- Audit changes to thresholds, modes, feature flags, and failover routing.
- Detect circuit flapping, per-principal/tenant anomalies, and spikes in invalid responses.
- Review trust properties of fallback data as rigorously as primary data.

**Never treat all errors as infrastructure failures.** When a client intentionally submits unauthorized requests, defenses must `DENY`, never "break" onto a weaker path.

## 32. Runbook when Inventory Service degrades

A runbook must specify concrete decisions, not merely "restart the service."

### Step 1 — Confirm signals and scope

Check request rates, latency histograms, timeouts, error classes, downstream saturation, breaker transitions, and affected tenants/regions. Determine whether attacker-induced load is present.

**Output:** incident ID, dependency, scope, and current safety posture.

### Step 2 — Contain impact

Enforce approved deadlines and concurrency limits, stop amplifying retries, and trip breakers when thresholds are met. Preserve authorization and protect databases/queues from exhaustion.

**Output:** new requests neither drain pools nor cascade across the platform.

### Step 3 — Choose responsible degraded mode

For orders requiring immediate reservation, return `unavailable` or `pending` per contract whenever reservation is unverified. Never "assume in stock" and let users complete invalid orders. Public pages independent of Inventory can keep serving.

**Output:** exact list of available actions vs. paused states.

### Step 4 — Monitor and reconcile

Watch backlogs, reservation intents, idempotency conflicts, duplicate attempts, and payment statuses. Ensure no transaction flips from `UNKNOWN` to `CONFIRMED` without proof.

**Output:** discrepancies identified with assigned owners.

### Step 5 — Cautious recovery

As the dependency recovers, permit bounded half-open probes, ramp load incrementally, verify inventory semantics, and reuse idempotency keys per contract. Never drain queues unconditionally into a storm.

**Output:** stable breaker state, normal load, zero invariant violations.

### Step 6 — Close incident and postmortem

Remove temporary feature flags, revoke emergency privileges, archive metrics and audits, and establish root cause. Distinguish downstream outage from overly tight timeouts, retry storms, pool misconfiguration, or invalid caller load.

**Output:** postmortem with evidence, owners, and action items; no lingering weak fallbacks.

## 33. Rolling out resilience configs: canary, evaluation, and rollback

Changing a timeout or breaker threshold impacts many requests even without business code edits. Dropping a timeout from 1 second to 100 ms can spike false timeouts. Opening a breaker too eagerly rejects healthy traffic; opening too slowly drains pools before detection.

### Recommended rollout plan

1. Capture baselines: latency, failure rates, retry amplification, pool utilization, business outcomes.
2. Configure per dependency/operation, reviewed by downstream owners and security.
3. Run tests against simulated load plus negative/fault tests for policy, payment, and inventory.
4. Canary deploy to small traffic cohorts, monitoring error distributions and security invariants.
5. Ramp gradually after sufficient sample sizes—never judge solely on average response time.
6. Keep a reviewed kill switch or config rollback with change auditing.
7. Never roll back into a **fail-open** state if a new policy triggers false denies.
8. Ensure coexisting versions share identical understanding of deadline headers, error classes, and idempotency.

### Stop conditions

| Signal | Action |
| --- | --- |
| Unauthorized successful request in canary | Halt risky path immediately and investigate |
| Duplicate payment or wrong state | Halt rollout, protect transactions, reconcile |
| Error rate exceeds threshold | Stop ramping traffic, check timeouts and saturation |
| Severe breaker flapping | Review thresholds, windows, half-open policy |
| Unbounded `UNKNOWN`/pending backlog growth | Throttle new intake, scale controlled reconciliation |
| Mandatory audit loss | Enforce fail-secure contract, repair pipeline |
| Fallback returns stale/confidential out-of-scope data | Disable fallback and protect data |

### Never rely on shadow mode alone as security proof

Policy breakers or routing logic can run in observation mode to estimate when they would open. Yet shadow mode does not alter live execution; it cannot prove the `OPEN` fallback actually fails securely. Execute negative/fault tests along the real deployed branch.

## 34. Architecture Decision Record for timeouts and breakers

An ADR helps new engineers understand why thresholds and designs were selected.

~~~text
ADR: ORDER-RES-005 (illustrative)
Title: Inventory timeout and circuit breaker

Context:
  - Order API requires reservation to commit orders.
  - Inventory experiences tail latency spikes during peak hours.
  - Slow requests can pin API connections and DB pools.

Decision:
  - Overall request deadline defined per SLO.
  - Inventory attempts bound timeouts within remaining budget.
  - Retry only idempotent operations when budget remains.
  - Breaker tracks technical failures; valid 4xx does not count as failure.
  - Bulkhead caps concurrent in-flight inventory calls.
  - OPEN/UNAVAILABLE never creates orders falsely marked reserved.

Alternatives rejected:
  - Unlimited retries and unbounded timeouts.
  - Assuming reservation succeeded on timeout.
  - Using DB admin credentials as fallback.

Security invariants:
  - Authz must be verified before sensitive operations.
  - UNKNOWN reservations must be reconciled.
  - No cross-tenant state, no duplicate reservations.

Validation:
  - Peak-load simulation and connection pool tests.
  - Fault injection for timeout-after-commit.
  - Circuit state and half-open concurrency tests.
  - Cross-tenant and policy-unavailable negative tests.

Owners:
  - Order API, Inventory, Platform SRE, and Security.

Revisit when:
  - SLOs, providers, traffic scale, client libraries, or contracts change.
~~~

An ADR alone does not prove the design works in production. Pair it with runtime configs, tests, and deployed version metrics.

## 35. Anti-patterns: looking resilient while creating outages or vulnerabilities

| Anti-pattern | Why it is dangerous | Alternative design |
| --- | --- | --- |
| No timeout on network calls | Resources hang indefinitely | Connection/attempt/deadline budgets |
| Independent timeouts without deadline propagation | Total call chain exceeds SLO | Propagate remaining budget |
| `Promise.race` timeout without canceling I/O | Background requests keep holding sockets | Abort/cancellation + cleanup |
| Retry every HTTP error | 403/400 never succeed, amplify load | Classify retryable failures |
| Retry at every layer | Exponential amplification | Single retry owner + total retry budget |
| Retry `POST` with a new key | Duplicate payments/reservations | Idempotency + status lookup |
| Payment timeout → `FAILED` | Funds may already be captured | `UNKNOWN` + reconciliation |
| Payment timeout → `PAID` | Ships goods without proof | `CONFIRMED` only from authoritative source |
| Policy timeout → allow | Exploitable authorization bypass | Deny/unavailable, source trust validation |
| Count valid 403 as breaker failure | Attackers easily induce DoS | Classify business decisions separately |
| Breaker `OPEN` → bypass TLS | MITM and credential disclosure | Never downgrade channel authentication |
| One global breaker for all endpoints | One feature outage breaks everything | Partition appropriately by dependency/operation |
| Half-open unleashes full load | Recovering downstream immediately re-overloads | Limited probes, gradual ramp |
| Probe triggers non-idempotent side effects | Fraudulent or duplicate transactions | Safe probes or controlled requests |
| Breaker without bulkhead | Pools can exhaust before circuit trips | Capacity isolation |
| Circuit lacks metrics/alerts | Degraded mode persists unnoticed | State, transition, open-duration telemetry |
| Cache fallback lacks tenant binding | Cross-tenant data leak | Scope/freshness/authorization |
| Increase timeouts indefinitely on errors | Holds resources even longer | Backpressure and capacity investigation |
| Pick thresholds from mean latency | Blind to tail latency | Load distributions, fault injection |
| Limit retries without limiting queues | Unbounded backlog buildup | Capacity budgets and DLQs |
| Disable auditing under overload | Loses evidence of sensitive transactions | Audit durability contract, protect capacity |
| Mask timeouts as HTTP 200 | Monitoring and callers misread state | Typed errors, explicit pending/degraded |

## 36. Design exercise: fixing an Order API experiencing a retry storm

### Prompt

A team runs HarborOrders with the following flow:

~~~text
POST /v1/orders
  -> Authn
  -> Policy Service
  -> Inventory reservation
  -> Payment capture
  -> Order DB commit
  -> Email Service

Several SDK clients are configured as:
  policy timeout = 2 seconds, retries = 3
  inventory timeout = 2 seconds, retries = 3
  payment timeout = 3 seconds, retries = 3
  email timeout = 3 seconds, retries = 3

Services do not propagate deadlines, use no idempotency keys,
and lack circuit breakers or bulkheads.
When policy fails, handlers default to PERMIT.
When payment times out, handlers mark FAILED and call again.
Slow email slows down order creation APIs as well.
~~~

The team targets a **1,500 ms** customer API deadline for creating the order intent and initial status. Assume business rules allow payment processing and email to execute **asynchronously after durably persisting the intent**, never confirming `PAID` before receiving proof.

### Requirements

1. List at least **eight design flaws** in the legacy flow.
2. Choose the synchronous vs. asynchronous boundary and explain the status returned to clients.
3. Propose an illustrative time budget totaling at most 1,500 ms for the synchronous path.
4. Design retry, circuit breaker, and bulkhead policies for Policy and Inventory.
5. Describe behavior when Policy Service is `OPEN`, Inventory times out, and Payment is `UNKNOWN`.
6. Write five negative/fault tests including timeout-after-commit and cross-tenant privileges.
7. Propose at least six metrics verifying safe system recovery.
8. Given an Inventory breaker window of 25 calls, 14 timeouts, minimum calls = 20, threshold = 50%, which state transition applies assuming no other conditions?

### Suggested solution

**Flaws to identify:** multi-layer timeouts without deadline propagation; multi-layer retries causing storms; policy fail-open; payment lacking idempotency; payment timeout treated as `FAILED`; email on the synchronous path; no bulkheads; no breakers; missing 403 classification; missing `UNKNOWN` state; no result provenance checks; unclear audit and reconciliation.

**Synchronous design:** authentication, authorization, verifying/holding reservation, and committing the order intent/outbox if eligible. Payment capture, email, and slower tasks run asynchronously via workers under an appropriate pending state. If business rules require upfront payment before order confirmation, the API **must never** return `PAID` before worker confirmation.

**Example budget:**

| Synchronous stage | Budget |
| --- | ---: |
| Ingress, parse, token verification | 75 ms |
| Policy evaluate | 250 ms |
| Inventory reservation | 450 ms |
| DB order intent + outbox | 350 ms |
| Response/error mapping | 125 ms |
| Buffer/overhead | 250 ms |
| **Total** | **1,500 ms** |

Budgets are illustrative caps; each attempt uses remaining deadline. Measure empirically rather than assuming figures satisfy SLOs under load.

**Policy breaker:** valid `DENY` never counts as failure; timeouts/5xx may count per policy; `OPEN` returns unavailable/deny for sensitive actions; zero permission-granting fallbacks; half-open permits only controlled probes.

**Inventory breaker:** calibrate thresholds/windows/minimum calls from telemetry, concurrency limits, and retry bounds; tie idempotency key to order intent. `UNKNOWN` reservations require status lookup/reconciliation, never assumed success.

**Payment:** worker persists attempt ID/idempotency key; post-submit timeout → `UNKNOWN`, reconcile via verified provider status/webhooks; never re-capture with a new key.

**Test examples:** tenant A token targeting tenant B order resource; policy timeout creates zero reservations; inventory commits then drops response creates zero duplicate reservations; payment captures then drops response triggers zero second captures; email provider failure loses no transaction and never reports false email delivery; plus verifying 403 does not open the breaker.

**Metrics:** per-dependency latency/timeouts, circuit states, retry amplification, bulkhead rejections, unknown payment backlog, idempotency conflicts, cross-tenant security canaries, audit delivery.

**Breaker calculation:** 14/25 timeouts = 56%, exceeding the 50% threshold with 25 ≥ 20 minimum calls. Assuming timeouts count as failures and other criteria align, a `CLOSED` breaker can transition to **`OPEN`**. If currently `HALF_OPEN`, apply half-open probe rules rather than directly evaluating the closed-window formula.

### Extension question

If 1,500 ms is insufficient for synchronous reservation and commit under peak load, can the API accept an **order creation intent** first and reserve asynchronously? Yes, **provided the product contract permits an unreserved state**, intent data is durably persisted, permissions are verified, and clients are never told stock is reserved or payment completed. Such a state change must be designed jointly with UX and timeout/retry handling.

## 37. Architecture review checklist for services with timeouts and circuit breakers

### A. Contracts and invariants

- [ ] Dependencies classified by critical/optional and trust level.
- [ ] Dependency graph covers sync calls, async jobs, caches, KMS, and policy.
- [ ] Actor/action/resource/tenant enforced on every sensitive path.
- [ ] Policy errors or missing decisions never result in `permit`.
- [ ] `UNKNOWN` payment and inventory outcomes have reconciliation workflows; never assume success.
- [ ] Approved list of degradable features without exposing sensitive data.
- [ ] Fallbacks are approved, bounded in scope/TTL, and reversible.

### B. Timeouts and retries

- [ ] Overall request deadlines, per-attempt timeouts, and reserves for later steps exist.
- [ ] Deadlines propagate across services and cannot be arbitrarily extended by clients.
- [ ] Connect/TLS/header/body/stream timeouts evaluated against actual needs.
- [ ] Cancellation is never confused with rollback of committed side effects.
- [ ] Retries apply only to retryable errors while budget and attempt limits remain.
- [ ] Backoff with jitter and mechanisms capping retry amplification exist.
- [ ] Idempotency keys bind tenant, actor/operation, and payload per contract.
- [ ] Retries never produce duplicate payments, reservations, or notifications outside policy.

### C. Circuit breakers and isolation

- [ ] Breakers implement `CLOSED`/`OPEN`/`HALF_OPEN` states with tested transitions.
- [ ] Minimum calls, sliding windows, thresholds, open durations, and probe limits defined.
- [ ] Classifiers never count valid `DENY` or client 401/403 responses as outages.
- [ ] Invalid/untrusted responses never become `PERMIT`.
- [ ] Half-open never probes using arbitrary non-idempotent side effects.
- [ ] Breaker keys are appropriately scoped; one tenant cannot easily DoS the whole platform.
- [ ] Bulkheads, concurrency limits, queue budgets, and load shedding designed.
- [ ] Multi-instance synchronization of probe/retry storms addressed.
- [ ] Never switches to weaker service accounts, endpoints, or TLS modes when a breaker opens.

### D. Evidence, rollout, and operations

- [ ] Positive, negative, and fault tests run across real boundaries.
- [ ] Timeout-before-commit and timeout-after-commit tests distinguished.
- [ ] Permission `DENY`, policy timeout, and cross-tenant canary tests exist.
- [ ] Requests vs. attempts, transitions, degraded rates, and `UNKNOWN` backlogs measured.
- [ ] Alerts align with business impact and security invariants, not just 5xx status.
- [ ] Resilience configs have owners, versions, audit trails, canaries, and rollbacks.
- [ ] Runbooks cover stop conditions, recovery gates, reconciliation, and postmortems.
- [ ] No temporary "allow all requests" branches remain after incidents.

## 38. Conclusion

**Timeouts** bound wait durations, **deadlines** coordinate end-to-end request budgets, **retries** recover transient faults within limits, and **circuit breakers** proactively stop calling degraded dependencies to contain cascading failures. **Bulkheads and load shedding** shield resources before faults exhaust service capacity. These controls complement each other, yet do not automatically guarantee business correctness.

In HarborOrders, safe choices depend on **the trust level required by each action**: recommendations can degrade; missing authorization decisions must deny; ambiguous reservations must reconcile; payment timeouts mean neither failed nor succeeded. An open circuit breaker simply tells the caller to stop hammering a failing dependency—**it never grants permission to bypass controls**.

During service design reviews, answer three questions with evidence: **How long may a request hold resources and how many times may it retry? When a dependency fails, which business states and access controls remain protected? How does the system prove clean recovery via tests, reconciliation, and telemetry?** An architecture answering these clearly achieves resilience without compromising secure design principles.
