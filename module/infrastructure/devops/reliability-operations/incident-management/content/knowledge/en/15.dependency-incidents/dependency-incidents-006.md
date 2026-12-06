# Controlling Retries So They Do Not Worsen Dependency Incidents

> **Chapter:** Dependency Incidents  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT — Service Incident Management

**Opening scenario.** A payment provider starts responding slowly. Checkout enforces a 4-second timeout; the Payment Adapter SDK automatically retries twice; Checkout also retries twice; the mobile client resends when users do not see a result. Within minutes, a single payment intent generates many requests to the PSP. HTTP 429s and 5xxs climb, connection pools exhaust, and p99 worsens. Several requests were already approved by the PSP yet the application missed the response before its deadline. Users click retry and risk being charged twice.

Retries are usually added to overcome transient faults. Yet when a dependency is slow or overloaded, **retries add load at the exact moment the system is least able to handle it**. Retries without budgets, deadlines, or awareness of side-effect state can turn a minor blip into a retry storm, cascading failure, or corrupted data.

In **DEVOPS_INCIDENT_MANAGEMENT**, retry control is a core response capability: detecting retry amplification, classifying impact severity, organizing Incident Command, investigating fault origins, safely shedding load, confirming transaction states, and improving runbooks/postmortems. The goal is not “retry as little as possible” in every case, but to **retry only when justified, when time remains, when success is plausible, and without duplicating side effects**.

**Learning outcomes:** After this lesson, learners will be able to:

1. Explain **at-most-once, at-least-once, and effectively-once** semantics and the limits of exactly-once.
2. Classify **retryable, non-retryable, and unknown-outcome** errors by phase, contract, and operation type.
3. Detect multi-layer retries and calculate amplification factors from logical operations to upstream attempts.
4. Design **overall deadlines, per-attempt timeouts, retry budgets, backoff, jitter, max attempts, and concurrency limits**.
5. Handle 429/Retry-After, 5xx, transport resets, timeouts, gRPC statuses, and authentication errors in context.
6. Use **idempotency keys, operation IDs, deduplication, status queries, and reconciliation** to protect side effects.
7. Coordinate retries with circuit breakers, bulkheads, rate limits, load shedding, and degraded modes.
8. Manage retries for queues, webhooks, and background jobs, including DLQs, ordering, and poison messages.
9. Measure retry amplification, retry success, duplicate outcomes, queue age, and user SLIs.
10. Coordinate retry-storm response under Incident Command, communications, and blameless postmortems.

## 1. What is a retry and why can it be dangerous?

**Retry** means resending an operation after a prior try failed to finish as expected by the caller. The initial try and subsequent resends are **attempts**. A **logical operation** is the original business intent of a user or system, such as “pay for order 123” or “send appointment confirmation.”

Key distinctions:

- One logical operation can spawn **multiple HTTP attempts**.
- An HTTP attempt may reach the provider even if the client receives no response.
- An error response may arrive **after a side effect already occurred**, or be emitted by a proxy.
- A retry may hit a different instance/provider and yield a different outcome.
- Rising request counts do not mean more users or more business activity.

### 1.1. When do retries help?

- Transient faults likely to self-heal: brief connection resets, draining instances, certain transient 503s.
- **Read-only/idempotent** requests repeatable without unintended state mutations.
- Enough time remains inside the **overall deadline** for the next attempt to finish.
- Upstream has capacity, quota, and contract permission for retries.
- Faults are classified and prior attempts are known not to have created side effects.

### 1.2. When do retries cause harm?

- Upstream is already overloaded/slow, and every retry adds concurrency.
- Independent retry layers multiply attempts.
- Retries continue after the user deadline expired, creating useless work.
- Side-effecting operations lack idempotency or status queries.
- Retrying 401/403 from bad credentials/permissions, 400 from invalid payloads, or config errors that cannot self-heal.
- Ignoring 429/Retry-After, quotas, or rate limits.
- Unbounded retry queues letting poison messages occupy workers and swell backlogs.

**Principle:** Retries are part of load management and data correctness policy, not just an HTTP client option.

## 2. Separating logical operations, attempts, and outcomes

| Concept | Meaning | Payment example |
| --- | --- | --- |
| **Logical operation** | Single business intent | Customer pays order ORD-123 once |
| **Attempt** | One request transmission to a dependency | SDK sends authorize attempts 1, 2, 3 |
| **Provider reference** | ID assigned by provider to request/transaction | PSP transaction reference |
| **Idempotency key** | Key identifying the same intent per contract | Key bound to operation ORD-123 |
| **Outcome** | Final verified result | Authorized, declined, failed definitively, pending/unknown |
| **Retry reason** | Trigger for the next attempt | Connect reset, 503, 429, timeout |

### 2.1. Numerical example

In one minute:

- 1,000 logical checkout operations are initiated.
- Adapter sends 2,400 attempts to the PSP.
- PSP returns 100 HTTP 429 responses.
- 60 logical operations remain UNKNOWN after client timeouts.
- 850 orders complete on time.

You cannot claim “2,400 customers failed” or “10% of customers got 429s.” One customer may generate multiple attempts; one logical operation may get a 429 then succeed; one timed-out request may have already been processed by the PSP.

### 2.2. Correlation pattern

A useful trace/log links:

**`incident_id` → `business_operation_id` → `attempt_number` → `provider_request_reference` → `idempotency_key_reference` → `final_business_state`**.

Sensitive values must be protected or stored as references into access-controlled stores. Never use raw user IDs, tokens, card data, or idempotency secrets as metric labels.

## 3. Delivery semantics and the limits of “exactly once”

Retries always raise the question of **how many times an operation may execute**.

| Semantics | Conceptual meaning | Consequence |
| --- | --- | --- |
| **At-most-once** | Never executes more than once under the defined mechanism | May drop operations without retry/recovery |
| **At-least-once** | Retries until confirmation or stop condition | May process duplicates if consumers lack deduplication |
| **Effectively-once** | Multiple deliveries possible, yet side effects deduplicated/recorded safely via keys and state | Requires idempotency, durable state, and reconciliation |
| **Exactly-once** | Every layer guarantees strictly one execution end-to-end | Very hard to claim across independent systems; specify exact protocol scope |

**HTTP timeouts do not reveal whether the server processed the request.** Clients can lose responses after providers commit. Queue ACKs likewise prove only what the broker contract promises; they do not prove the business consumer finished.

### 3.1. Idempotent operations

An **idempotent** operation yields the same final business effect when repeated with the same identifiers/conditions. For instance, a `PUT` setting a resource to a fixed state can be designed idempotently, yet never assume every `PUT` is safe if side effects exist. `POST /charge` is normally non-idempotent unless the API contract explicitly supports idempotency keys.

### 3.2. Retries cannot fix an unclear contract

If an API fails to specify:

- How long idempotency keys remain valid?
- Whether keys scope by account, endpoint, or merchant?
- What happens when the same key carries a different payload?
- How to query status after post-receipt timeouts?
- Whether the provider can send duplicate or out-of-order webhooks?

then you cannot declare write operations safe just because the client resends identical HTTP requests. You need **clear provider contracts, adapter design, and business reconciliation**.

## 4. Classifying errors: retryable, non-retryable, and unknown

Never apply one generic HTTP code list to every API. Classify based on **error origin, operation semantics, provider contract, side-effect state, and remaining time**.

| Error/observation | Retryable? | Verify first |
| --- | --- | --- |
| **Transient DNS timeout/SERVFAIL** | Possibly with tiny budget if deadline remains | Resolver/route, DNS retry storm, hostname |
| **Connection refused/reset** | Possibly when transient and capacity exists | Reset origin, rollout/drain, whether prior attempt sent payload |
| **TLS verification failure** | Usually do not keep retrying | Certificates, hostname, trust store, mTLS/config |
| **HTTP 400/invalid payload** | Usually no | Fix data/contract; identical retries are futile |
| **HTTP 401/403** | Usually do not auto-retry | Credentials, scopes, permissions, token expiry; refresh via safe flow only |
| **HTTP 404** | Depends on API semantics | Missing resource, wrong route, or eventual consistency |
| **HTTP 408** | Possibly, yet write outcomes can remain UNKNOWN | Who emitted 408; did request reach upstream? |
| **HTTP 409** | Depends on contract | Conflict may require state read/coordination |
| **HTTP 429** | Possibly after respecting quota/Retry-After | Account scope, rate limits, attempts/operation |
| **HTTP 500** | Possibly for idempotent ops within budget | Could provider have executed side effect before returning 500? |
| **HTTP 502/503/504** | Possibly in select cases | Proxy vs. upstream origin; did request commit? |
| **Client timeout/read timeout** | Often ok for reads; writes need status/reconciliation | Did provider receive and process? |
| **Business decline** | Never retry the same intent to force success | Decline is a final contract outcome |
| **Circuit open** | Do not keep calling immediately | Wait for half-open probes per policy |
| **Unknown outcome** | Never blindly send new side effects | Query status, idempotency, reconciliation |

### 4.1. Classification by phase

1. **Before sending request:** DNS/connect/TLS failed before payload transmission; may confirm request never hit upstream app, though verify via client/proxy.
2. **While sending request:** Partial write or reset; never assume server missed the body.
3. **Sent, waiting for response:** Timeout/read reset; operation may have committed.
4. **Response received:** Read status and semantics per API contract.
5. **Business committed:** Never retry side effects; only sync/reconcile state.

### 4.2. “Unknown” is a real state

Do not force every operation into SUCCESS/FAILED without evidence. For payments, bookings, or side-effecting commands, **`PENDING`/`UNKNOWN`/`RECONCILING`** states prevent duplicate side effects and route items to the right owners.

## 5. Why do multi-layer retries cause amplification?

Suppose a call path has three layers:

**Mobile Client → Checkout API → Payment Adapter → PSP**.

If each layer allows up to 3 attempts per downstream call, one logical operation can produce up to:

\[
3 \times 3 \times 3 = 27\text{ provider attempts}
\]

This is an **illustrative bound** when nested retries multiply; real totals depend on how each layer counts attempts, whether downstream failures trigger retries, and whether deadlines permit them.

### 5.1. Amplification table

| Layer | Example policy | Downstream call count |
| --- | --- | --- |
| Mobile | 3 tries | Checkout can receive 3 calls |
| Checkout | 3 tries per request | Adapter can receive 9 calls |
| Adapter | 3 tries per request | PSP can receive 27 calls |

If 1,000 logical operations hit errors together, the PSP can receive up to 27,000 attempts in this boundary example. That can overwhelm quotas, queues, and connection pools, spreading failures to customers who otherwise could have succeeded.

### 5.2. Only one layer should own primary retries

Good designs designate **one primary retry owner** per dependency boundary. Upper layers propagate deadlines/correlation and display status rather than running independent outer retry loops. Multiple layers may retry for distinct purposes only if **total attempts and time budgets are coordinated**, never multiplied implicitly.

### 5.3. User retries are also a layer

Users tapping again, refreshing pages, app auto-resends, or support agents re-running actions can spawn new logical operations. UIs should pass **operation references/idempotency** to distinguish continuing an old intent from creating a new one—avoid UX designs that tempt users to click repeatedly to guess status.

## 6. Retry budgets: bounding total retry effort

A **retry budget** limits the count, ratio, or load permitted for non-initial attempts over a time window or within an operation. Its goal is preventing retries from becoming dominant load when a dependency degrades.

### 6.1. Ways to express budgets

| Budget style | Conceptual example | Watch out for |
| --- | --- | --- |
| **Max attempts per operation** | Up to N total attempts including initial | Specify whether N counts the initial attempt |
| **Max retries per operation** | Up to R resends after initial | Do not confuse with max attempts |
| **Retry ratio** | Retry attempts capped at approved share of original ops | Must use matching windows and denominators |
| **Retry token bucket** | Each retry spends a token; tokens refill over time | Scope properly by service/dependency |
| **Time budget** | Attempts + backoff stay inside remaining deadline | Include pool waits and persistence |
| **Global retry QPS** | Cap total retry traffic hitting dependency | May need per-tenant fairness partitioning |
| **Per-account/provider budget** | Cap per quota/merchant | Never swap keys to dodge quotas |

### 6.2. Reading retry ratios accurately

If one minute sees 10,000 original operations and 1,500 retry attempts, the retry ratio is 15% under consistent definitions. Counting only completed requests, ignoring timeouts, or double-counting layers skews the number. Measure **original logical operations, initial attempts, and retries** separately.

### 6.3. Budgets per layer and system-wide

- **Per-operation:** Never exceed configured attempt caps.
- **Per-instance/service:** No single pod may retry infinitely when upstream fails.
- **Per-dependency/account:** Total retry load stays inside quota/headroom.
- **Per-tenant/priority:** One tenant cannot exhaust the shared budget.
- **Incident-wide:** When the IC activates throttling, service-wide retry budgets can drop per policy.

**When budget runs out:** halt new attempts, return appropriate error/pending status, and route to reconciliation/queues if permitted by contract. Never silently discard committed work.

## 7. Deadlines and timeouts: stop retrying once the operation loses value

Every logical operation should carry an **overall deadline**. A new attempt starts only if enough time remains to:

1. Acquire a connection/pool slot;
2. Run DNS/connect/TLS if needed;
3. Send request and await response;
4. Persist business state;
5. Return a useful status to the caller.

### 7.1. Clocks to align

| Clock | Purpose |
| --- | --- |
| User deadline | How long the user waits |
| Parent/request deadline | Upstream caller's budget |
| Overall operation deadline | Total cap across all attempts |
| Per-attempt timeout | Cap for a single try |
| Pool acquisition timeout | Cap waiting for socket |
| Connect/TLS timeout | Cap transport setup |
| Response/read timeout | Cap waiting for upstream reply |
| Backoff delay | Wait interval between attempts |
| Business deadline | Cutoff where outcome remains useful |

### 7.2. Remaining-time rule

**Never start a new attempt** if remaining time is less than the minimum needed for the attempt, backoff, and commit/response. Propagate **remaining deadline** downstream rather than letting deeper layers mint fresh timeouts longer than their parents.

Hypothetical example: overall deadline 5s; initial attempt burned 3.8s; planned backoff 1s; next attempt needs at least 1s to have a chance. Budget is gone—stop retrying. If a write was sent and outcome is unclear, transition to **UNKNOWN/reconciliation**, rather than marking FAILED just because the caller ran out of time.

### 7.3. Cancellation does not equal rollback

Client cancellation or a gateway closing a socket may not stop work already queued or running at the provider. Systems must know:

- Does cancellation propagate across hops?
- Does upstream support cancellation and guarantee halting side effects?
- If not, how do we query operation state and prevent duplicates?
- Who owns operations that keep running past the deadline?

## 8. Exponential backoff and jitter

Retrying immediately causes clients hit by the same fault to resend **in lockstep**, creating fresh bursts.

### 8.1. Exponential backoff

An illustrative formula:

\[
d_n = \min(d_{max}, d_0 \times 2^{n-1})
\]

Where \(d_0\) is initial delay, \(d_{max}\) is the cap, and \(n\) is retry index. Always constrain delays by **remaining deadline and `Retry-After`/contract**.

For example, delays grow 200 ms → 400 ms → 800 ms → 1.6s then cap at max. Not every retry needs exponential backoff; concrete values depend on dependency type, rate limits, and user goals.

### 8.2. Jitter

Jitter injects randomness into delays so clients do not wake up together. A **full jitter** variant:

\[
d_n = U(0, \min(d_{max}, d_0 \times 2^{n-1}))
\]

Where \(U(a,b)\) picks uniformly across the range. Some systems use equal or decorrelated jitter; select based on tested libraries and policy.

### 8.3. Backoff does not replace rate limiting

When millions of clients retry, full jitter spreads spikes yet **total load can still exceed capacity**. Pair with retry budgets, concurrency limits, token buckets, circuit breakers, and load shedding. Never set max backoff so huge that operations expire long before workers wake up and release resources.

### 8.4. Never retry in a hot loop

An immediate retry loop lacking deadlines or delays burns CPU, threads, and sockets while flooding logs. Every retry path needs **max attempts, overall deadline, bounded waits, cancellation, and telemetry**.

## 9. HTTP 429 and Retry-After

429 indicates rate limiting/throttling under some scope. Responses may include a **`Retry-After`** header as seconds to wait or an HTTP date; clients must parse per contract and handle clock semantics accurately.

### 9.1. Required behaviors

1. Identify the limit's **scope**: API key, account, tenant, endpoint, region, or whole provider.
2. Read `Retry-After` if present and obey contract bounds; never systematically retry early.
3. Add suitable jitter/cooldowns so clients do not wake up simultaneously.
4. Curb concurrency/original request rates when quota is depleted; retries alone never solve excess demand.
5. Track 429s by **attempt and logical operation**, labeled by account/endpoint scope.
6. When deadline or budget expires, stop and return the right state; never bypass rate limits by rotating keys/accounts against policy.

### 9.2. What if `Retry-After` exceeds the deadline?

Do not hold a synchronous request open waiting out `Retry-After` after the user/business deadline expires. Options:

- Return **temporarily unavailable/pending** per contract;
- Enqueue durably if accepted and the operation remains valid;
- Schedule deferred processing with owner, expiry, and idempotency;
- Advise users not to resubmit side-effecting actions while status is unclear.

### 9.3. `Retry-After` is not an unbounded command

The header may be malformed, huge, or untrusted if emitted by an unexpected proxy. Clients should **parse safely, cap per policy, and log the source**—never letting an adversarial response pin workers indefinitely. If contract compliance mandates waiting longer, escalate to the owner rather than silently violating terms.

## 10. Classification across HTTP, gRPC, and transport

### 10.1. HTTP

| Response | Conceptual handling |
| --- | --- |
| **400/422** | Fix payload/validation; identical retries are usually futile |
| **401** | Check auth; refresh via valid flow only, no blind loops |
| **403** | Check permissions/policies; retries will not grant access |
| **404** | Semantics-dependent; could be eventual consistency or wrong route |
| **408** | Determine emitter and request receipt state |
| **409** | Read conflict/state; may need reconciliation or concurrency control |
| **429** | Honor quota/`Retry-After`, cut load |
| **500** | Bounded retry if operation is safe; side effects may still have occurred |
| **502/503/504** | Identify gateway/upstream origin, deadline, retry contract |
| **2xx** | Does not auto-prove business commit or downstream completion |

### 10.2. gRPC

Statuses like `UNAVAILABLE`, `RESOURCE_EXHAUSTED`, `DEADLINE_EXCEEDED`, `ABORTED`, `INVALID_ARGUMENT`, `UNAUTHENTICATED`, and `PERMISSION_DENIED` carry distinct meanings. Never map every `UNAVAILABLE` to infinite retries; configure **service configs, retryable statuses, retry throttling, per-RPC deadlines, commit semantics**, and verify method idempotency.

### 10.3. Transport errors

DNS/connect/TLS failures can happen before reaching the upstream app, whereas partial writes/resets after sending the body leave **outcomes UNKNOWN**. Use traces, proxy logs, provider request references, and contracts to separate them—never guess from an exception name alone.

## 11. What fields belong in a retry policy?

At minimum:

- **Operation type:** read-only, idempotent write, non-idempotent side effect.
- **Retryable conditions:** which errors, origins, statuses/exceptions.
- **Excluded conditions:** validation, authorization, business declines, open circuits, unknown states.
- **Max attempts/retries** and how initial attempts count.
- **Overall deadline**, per-attempt timeout, and remaining-budget check.
- **Backoff/jitter** and max delay.
- **Retry budgets** by operation/service/dependency/account.
- **Concurrency/rate limits** and fairness across tenants/priorities.
- **Idempotency/status-query/reconciliation** for writes.
- **Stop conditions** when quotas, pools, queues, user SLIs, or data degrade.
- **Owner/version/approval** and rollout/rollback plan.
- **Telemetry** for initial calls, retries, reasons, outcomes, and duplicates.

### 11.1. Retry policy YAML sample (illustrative)

~~~yaml
retry_policy:
  id: payment-authorization-retry
  version: "example-1.0"
  service: payment-adapter
  dependency: psp-a
  operation_type: stateful_payment_authorization
  default_state: ENABLED_WITH_BUDGET

  operation_identity:
    business_operation_id_required: true
    idempotency_contract_required: true
    provider_reference_persisted: true

  retry:
    max_attempts_including_initial: "<approved_limit>"
    max_retries: "<approved_retry_limit>"
    overall_deadline: "<business_deadline>"
    per_attempt_timeout: "<bounded_timeout>"
    backoff: exponential
    jitter: full
    initial_delay: "<approved_delay>"
    max_delay: "<approved_max_delay>"
    retry_budget_scope:
      - service
      - dependency_account
    respect_retry_after: true

  retryable_conditions:
    - classified_transient_connect_error_before_request_send
    - provider_retryable_response_per_contract
  non_retryable_conditions:
    - invalid_request
    - authorization_or_permission_failure
    - business_decline
    - circuit_open
  unknown_outcome:
    - read_timeout_after_request_send
    - partial_write_or_connection_reset_after_send
    action: status_query_or_reconciliation_before_new_side_effect

  guardrails:
    - timely_valid_business_completion
    - attempts_per_logical_operation
    - provider_429_and_retry_after
    - concurrency_pool_and_queue_pressure
    - unknown_transaction_age_and_count
    - duplicate_side_effect_detection
    - telemetry_freshness

  stop_conditions:
    - retry_budget_exhausted
    - overall_deadline_exhausted
    - dependency_rate_limit_or_overload
    - data_state_unknown_without_safe_status_query
    - duplicate_or_conflicting_business_outcome

  owners:
    technical: payments-integration
    data: payment-ledger-duty
    incident: incident-duty
~~~

Replace placeholder values with **approved, tested policies**—never deploy this YAML raw to production. Not every API should enable retries; stateful payment authorizations specifically demand strict contract/idempotency/status handling.

## 12. Idempotency and protecting side effects

For reads, retries are relatively easy to make safe. For writes or side effects, **idempotency is essential** to resend the same intent without creating extra business effects.

### 12.1. Idempotency keys must bind to intent

A sound key:

- Is generated **once per logical operation**, never regenerated per attempt.
- Is durably persisted and linked to the operation, tenant/account, action type, and payload fingerprint per contract.
- Has a known scope/TTL: how long does the provider retain keys, and can keys be reused after expiry?
- Contains no guessable PII/secrets and is redacted from logs.
- Remains identical across client/adapter retries for the **same intent**.
- Is never shared arbitrarily across two distinct business intents.

### 12.2. Same key, different payload

If the same key arrives with a different payload, APIs should define explicit behavior such as rejecting with a conflict rather than silently creating a new transaction. Consumers must recognize **key collisions with mismatched payloads** as anomalies, not valid retries.

### 12.3. Idempotency does not replace reconciliation

Idempotency deduplicates within contract bounds, yet does not automatically solve:

- Keys expiring before a late retry arrives;
- Provider and internal systems using separate namespaces;
- Delayed or out-of-order callbacks;
- Provider committing before the adapter persisted the provider reference;
- An operation sent to provider A then B across unshared key spaces;
- Refunds/captures/settlements needing linkage to the original transaction.

Therefore combine **status queries, durable operation states, webhook inboxes/dedup, and reconciliation**.

### 12.4. Payment operation state model

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> SENT_PENDING: Send attempt
    SENT_PENDING --> CONFIRMED_SUCCESS: Provider confirms
    SENT_PENDING --> CONFIRMED_FAILURE: Provider confirms terminal failure
    SENT_PENDING --> UNKNOWN: Timeout / lost response
    UNKNOWN --> RECONCILING: Status query / reconciliation
    RECONCILING --> CONFIRMED_SUCCESS: Ledger/provider confirms
    RECONCILING --> CONFIRMED_FAILURE: Terminal failure evidenced
    RECONCILING --> UNKNOWN: Insufficient data
    CONFIRMED_SUCCESS --> [*]
    CONFIRMED_FAILURE --> [*]
~~~

Never transition UNKNOWN back to NEW simply because a wait expired. If a brand-new payment intent is warranted, treat it as a **distinct business decision** and guard against duplicate charges.

## 13. Retries and concurrency: cutting retry count alone is not enough

When upstream slows, every attempt stays alive longer. Even if attempts/operation stay flat, **in-flight concurrency** can climb and exhaust pools.

### 13.1. Two different quantities

- **Retry rate:** non-initial attempts per logical operation or per unit time.
- **In-flight concurrency:** attempts currently waiting or executing simultaneously.

If each attempt takes 5 seconds instead of 0.5 seconds, the same QPS holds 10x more concurrent sockets. Combine **retry budgets + concurrency limits + admission control**.

### 13.2. Bulkheads

Bulkheads isolate resources so one slow dependency cannot consume the entire service's capacity:

- Dedicated pools/workers per dependency or operation class;
- Concurrency caps on outbound calls to a provider;
- Reserved capacity for critical operations;
- Bounded queues and wait times;
- Blocking batch/background jobs from starving interactive requests.

Bulkheads may reject one group early yet **keep the rest of the system running**. Measure impact and define priorities per business policy.

### 13.3. Retry token buckets

A retry token bucket issues tokens over time. Initial attempts need not consume tokens; retries require tokens. When empty, clients stop retrying and return/transition operations appropriately. Specify scope:

- Per-process: simple, though fleet-wide retries can still surge;
- Per-service/dependency: needs coordination or distributed caps;
- Per-account/tenant: supports fairness while obeying contracts;
- Incident-wide: adjustable via audited policy.

Never assume distributed token buckets stay accurate during control-plane outages or network partitions; enforce **safe defaults** and local caps.

## 14. Coordinating retries with circuit breakers

Circuit breakers monitor errors/latency and pause dependency calls once trip conditions trigger, protecting consumers and easing upstream pressure.

### 14.1. Common states

| State | Behavior |
| --- | --- |
| **Closed** | Allows calls per policy, tracks errors/latency |
| **Open** | Fails fast or takes degraded path; skips normal calls |
| **Half-open** | Permits a small number of probes to test recovery |

### 14.2. Retries must not defeat the circuit

If every retry spawns a new call while the circuit breaker counts errors only at an outer boundary, too many attempts can slip through. Clarify **where the breaker sits relative to the retry loop** and what it counts:

- Logical operations vs. individual attempts?
- Are transport errors, 429s, 5xxs, and timeouts weighted differently?
- Can high slow-call rates trip the breaker even with HTTP 200?
- Are half-open probes capped on concurrency and side effects?
- Is circuit state local per instance or shared?

### 14.3. Half-open is not the time for arbitrary real payments

Probes should be **side-effect-free read-only/synthetic checks**, or explicitly designed idempotent test operations. Real transactions risk unwanted charges just to check health. Close circuits only on sufficient reliable signals, not a single passing request.

## 15. Retries, rate limiting, and load shedding

Rate limiting enforces quotas/capacity. Load shedding rejects excess work to prevent cascading collapse.

### 15.1. When to shed original traffic

If original QPS already exceeds capacity, cutting retries alone falls short. You may need to:

- Throttle non-critical traffic;
- Prioritize high-value/urgent operations per business policy;
- Reject new requests early before tying up threads/connections;
- Defer batches or background jobs;
- Temporarily hide optional features;
- Cap concurrency/queues to preserve stability.

### 15.2. Never retry your own load-shed responses

If your own system emits 429/503 to **actively shed load** and upstream clients immediately retry, they manufacture fresh load and defeat load shedding. Ensure:

- Accurate status codes/metadata and retry guidance;
- `Retry-After` headers where supported and compliant;
- Clients honor deadlines/budgets;
- Jitter prevents synchronized wakes;
- Clear policy on which jobs queue vs. reject.

### 15.3. Retry budgets are not user quotas

Never use retry budgets to reject customers haphazardly. If tenant/operation prioritization is needed, adopt a transparent, fair policy approved by Business Owner and measure impact.

## 16. Retries in queues, webhooks, and background jobs

Asynchronous retries can span minutes or hours, unlike synchronous retries constrained by user deadlines.

### 16.1. Fields to manage

| Field | Meaning |
| --- | --- |
| **Event/operation ID** | Identifies original work and powers dedup |
| **Attempt count** | Number of times consumers ran |
| **First enqueued at** | When work was first accepted |
| **Next eligible retry at** | Earliest allowed retry timestamp |
| **Business expiry/deadline** | Cutoff after which work loses value |
| **Retry reason/error class** | Why prior attempt failed |
| **Provider reference** | Links to external side effects |
| **Last error / trace reference** | Aids debugging and classification |
| **DLQ state/owner** | Tracks items failing automation |

### 16.2. Retry queues must never become infinite storage

Configure max attempts, exponential backoff/jitter, TTL/expiry, queue caps, and DLQs. For expired messages, decide whether to **audited-drop, business-cancel, compensate, or handle manually**—never delete silently.

### 16.3. Poison messages

A message failing due to incompatible schema or invalid payload fails endlessly. Unbounded retries:

- Tie up workers;
- Create log/alert noise;
- Delay healthy messages behind it;
- Risk partial side effects before crashing.

Classify **permanent errors** straight to DLQ/quarantine, preserve payloads in access-controlled storage, assign an owner, and follow repair/replay approvals. Never bulk-replay until root cause is fixed and idempotency tested.

### 16.4. Ordering and partitions

When events carry business order, retrying an older event after a newer event already applied can revert state. Use sequence numbers/versions, partition keys, optimistic concurrency, or stale-event rejection per contract. Never re-route queues/partitions blindly without knowing ordering guarantees.

## 17. Webhooks: provider retries and consumer retries

Providers retry webhooks when ACKs go missing. Consumers may also retry internal handling after accepting events. These are **two independent retry loops**.

### 17.1. Milestones to separate

1. Provider generates event.
2. Provider sends HTTP request.
3. Receiver verifies signature and durably persists event.
4. Receiver returns ACK per contract.
5. Consumer processes event.
6. Business state commits.
7. Downstream effects complete.

ACKing 2xx before durable storage can lose events on crash. Conversely, finishing processing yet losing the ACK causes provider redelivery. Use a **durable inbox + deduplication** before ACKing where contract/architecture calls for it.

### 17.2. Webhook handling pattern

~~~mermaid
sequenceDiagram
    participant P as Provider
    participant W as Webhook receiver
    participant I as Durable inbox
    participant C as Consumer
    participant D as Business DB
    P->>W: Event + event ID + signature
    W->>W: Verify signature / schema
    W->>I: Persist event idempotently
    I-->>W: Durable accept
    W-->>P: ACK per contract
    C->>I: Fetch event
    C->>D: Commit business state idempotently
    D-->>C: Commit result
    C->>I: Mark processed
~~~

This sequence depicts a conceptual pattern; transaction boundaries and processed markers must avoid windows that lose or duplicate events.

### 17.3. Never infinitely retry webhooks on permanent errors

Bad signatures, unsupported schemas, or invalid permissions require quarantine/alerting and vendor coordination—never endless retries of the same payload. For transient DB 5xxs at the receiver, bounded retries per contract can work once durable acceptance is intact.

## 18. Retries and cache stampedes

Simultaneous cache misses send bursts of queries to DB/upstream. If those requests time out and retry, load multiplies further.

Coordinated defenses:

- **Request coalescing/single-flight:** Collapse identical concurrent fetches when semantics allow.
- **Jittered refresh:** Spread cache expiry timestamps.
- **Bounded concurrency:** Limit simultaneous refreshes.
- **Conditional serve-stale:** Only for approved data types and freshness limits.
- **Controlled negative caching:** Avoid repeated lookups for missing keys without hiding fresh writes too long.
- **Retry budgets:** Prevent individual callers from retrying slow misses blindly.

Never serve stale caches for balances, permissions, prices, or inventory without explicit data/business policy approval.

## 19. Retry storms: symptoms and amplification loop

~~~mermaid
flowchart TD
    A["Dependency slow / 429 / 5xx"] --> B["Client timeouts"]
    B --> C["SDK retries"]
    C --> D["Service retries"]
    D --> E["User retries / background replays"]
    E --> F["Attempts and concurrency spike"]
    F --> G["Pool / quota / queue saturation"]
    G --> H["Latency climbs and more timeouts occur"]
    H --> B
~~~

### 19.1. Warning signs

- Attempts per original operation climbing fast;
- Retry success rate dropping;
- Rising 429s, 503s, timeouts, and connection resets;
- Rising in-flight requests, pool waits, worker queues, or NAT pressure;
- Circuit breakers opening/flapping repeatedly;
- Provider p99 climbing even while original business QPS stays flat;
- User SLIs worsening while HTTP requests/second surge;
- Retry queue/DLQ counts and oldest age rising;
- p99 appearing to drop artificially when traffic is dropped or circuits open.

### 19.2. Separating triggers, amplifiers, and latent weaknesses

| Layer | Example | Learning action |
| --- | --- | --- |
| **Trigger** | Provider latency/429 spikes | Vendor escalation, SLI and quota monitoring |
| **Amplifier** | Multi-layer retries, no jitter, user resends | Retry budgets, deadlines, idempotency |
| **Latent weakness** | Shared pools, missing bulkheads, missing operation state | Isolation, backpressure, durable state |
| **Recovery gap** | Uncertain which transactions committed | Reconciliation, status queries, runbooks |

Postmortems must never stop at “PSP overloaded” or “client retried too much”; explain **why the system allowed retries to amplify and why guardrails failed to halt it early**.

## 20. Workflow to investigate retry amplification

### 20.1. Data to gather

| Question | Metrics/logs to inspect |
| --- | --- |
| How many initial intents? | Eligible logical operations, original request counts |
| How many attempts? | Attempts by dependency, operation, attempt index |
| Who is retrying? | Retry layer/owner, client version, SDK/config revision |
| Why retrying? | Error class, HTTP/gRPC status, timeout phase |
| Any deadline left? | Remaining deadline at attempt, total elapsed, backoff |
| Did upstream receive it? | Provider request IDs, proxy/upstream logs, send phase |
| Any side effects yet? | Provider ledger, operation state, idempotency records |
| Did load rise? | QPS, in-flight, pool wait, quota, queue age |
| Are users impacted? | Timely valid completion, abandoned, pending, duplicates |
| Is telemetry trustworthy? | Freshness, sample coverage, missing regions/cohorts |

### 20.2. Facts/hypotheses table

| Hypothesis | Supporting facts | Falsifiable test |
| --- | --- | --- |
| Slow provider triggered retries | Provider latency climbed ahead of attempt surge | Request IDs/account timings and independent source |
| Client retrying across multiple layers | Attempt tree/traces show nested layers | Compare configs and retry owners at each boundary |
| Retry policy too broad | 400/401/declines are retried too | Error classes and retry reasons |
| Deadlines not propagated | Child attempts keep running past parent deadline | Remaining deadline in traces |
| Pool starvation creating false timeouts | High pool waits before sending requests | Pool acquisition vs. upstream duration |
| Idempotency ineffective | Same operation holds multiple provider refs/side effects | Key scope, TTL, payload fingerprint, ledger |
| Retry queue lacks expiry | Oldest age/DLQ climbing indefinitely | Message TTL, attempt count, poison payloads |
| Missing metrics | Retry rate “drops” right as collector loses samples | Ingest freshness, gateway counts, independent source |

Every hypothesis needs an **owner, next test, update time, and conclusion bounds**. Never resend duplicate real transactions during an incident just to test idempotency.

## 21. Decision tree: to retry or not?

~~~mermaid
flowchart TD
    A["Attempt failed / unclear response"] --> B{"Side effects possible or outcome UNKNOWN?"}
    B -->|"Yes"| C["Query status / idempotency / reconciliation"]
    B -->|"No"| D{"Error retryable per contract & phase?"}
    C --> E{"Terminal failure proven or safe same-key retry?"}
    E -->|"No"| F["Hold UNKNOWN/PENDING; send no new side effects"]
    E -->|"Yes"| D
    D -->|"No"| G["Stop retrying; return error/route to owner"]
    D -->|"Yes"| H{"Deadline and retry budget remain?"}
    H -->|"No"| I["Stop; return suitable state or bounded queue"]
    H -->|"Yes"| J{"Upstream/circuit/quota allow?"}
    J -->|"No"| K["Backpressure / hold / safe mode"]
    J -->|"Yes"| L["Backoff + jitter + concurrency limit"]
    L --> M["Send next attempt and log correlation"]
~~~

**This tree is a decision framework**, not a substitute for API-specific contracts. For write operations, checking side effects/outcome comes first—never jump straight from timeout to retry.

## 22. Coordinating retry storms via Incident Command

### 22.1. Workstreams

| Role | Responsibilities | Output to IC |
| --- | --- | --- |
| **Service on-call** | Measure user impact, operation volume, deadline success | Affected journeys/cohorts and severity |
| **Integration owner** | Locate retry layers, timeouts, idempotency, SDK/config | Attempt tree, retry reasons, reduction plan |
| **Platform/Network** | Pools, egress, NAT, DB, queues, capacity | Saturation/shared failure domains |
| **Data/Business owner** | UNKNOWNs, duplicates, ledger/booking consistency | Hard stops, reconciliation plan |
| **Vendor liaison** | Account quotas, 429/Retry-After, request IDs | Vendor evidence and support checkpoints |
| **Technical Lead** | Propose retry budget/circuit/limit adjustments | Change plan, scope, rollback/stop |
| **Incident Commander** | Severity, priorities, policy approvals, update cadence | Decision records and canonical timeline |
| **Communications/Scribe** | Customer guidance, facts/unknowns, decision logs | Bulletins and audit trail |

### 22.2. Initial actions on suspected retry storm

1. Confirm **user impact** and telemetry freshness.
2. Compare logical operations vs. attempts; pinpoint retrying layers.
3. Inspect deadlines, attempt counts, backoff, 429s, and retry budgets.
4. Identify side-effecting/UNKNOWN operations and block blind resends.
5. Curb attempts/concurrency per policy; evaluate circuits/load shedding.
6. Monitor upstream, pools, queues, and business outcomes post-change.
7. Engage Data Owner and Vendor Liaison when transactions or quotas apply.

Never tweak retries, timeouts, circuits, and concurrency across multiple services simultaneously without coordination—otherwise you cannot tell which change helped or hurt.

### 22.3. When to escalate incident severity?

Do not judge solely by retry count. Weigh **critical journeys, user count, UNKNOWN/duplicate transactions, shared resource saturation, backlog growth rate, and controllability**. A small retry storm on background jobs may be low urgency; even a handful of UNKNOWN payments warrants escalation for financial risk.

## 23. Communicating while actively curbing retries

### 23.1. Internal update

~~~text
RETRY CONTROL UPDATE — INTERNAL
Incident ID: <INC-ID>
As of: <timestamp + timezone>
User impact: <journey, timely completion, scope>
Original operations: <count/rate>
Attempts: <count/rate, retry ratio definition>
Retry sources: <client / service / SDK / queue / user>
Error classes: <429 / 5xx / transport / timeout / business>
Data state: <UNKNOWN / pending / duplicate / reconciled>
Action: <budget/concurrency/circuit change, scope, approver, change ID>
Guardrails: <deadlines, quotas, pools, queues, data invariants>
Result: <before/after and sample window>
Next checkpoint: <timestamp + owner>
~~~

### 23.2. Customer notice

~~~text
We are seeing some <feature> requests taking longer than expected
or not returning results within normal timeframes.
Our response team is limiting automated retries to prevent duplicate actions
and is verifying the status of already-submitted requests.
If your transaction is pending, please <approved lookup guidance>
before trying again. We will share an update at <channel> by <time>.
~~~

Never tell customers UNKNOWN transactions “failed.” Never promise all pending transactions will auto-complete without provider/ledger proof.

## 24. Verifying that cutting retries actually helped

Cutting retries can drop HTTP requests immediately, yet you must verify **business success and fallout**.

| Axis | Evidence to inspect |
| --- | --- |
| **User outcome** | Timely valid completion per logical operations |
| **Retry behavior** | Attempts/operation, retry ratio, reasons, and layers |
| **Dependency health** | p95/p99, 429s, 5xxs, quotas, provider latency |
| **Consumer capacity** | Pool wait, in-flight, workers/CPU, queues |
| **Business integrity** | UNKNOWNs, duplicates, provider ledger, reconciliation |
| **Async work** | Queue age, DLQs, webhooks, callbacks |
| **Coverage** | Adequate traffic, cohorts/regions/tenants, metric freshness |

### 24.1. Two outcomes that can occur together

- Retries drop and upstream p99 improves, yet some user operations fail early. That is **load mitigation**, not yet full business recovery.
- Retries drop, user success climbs, pools/quotas recover, and UNKNOWNs reconcile. That is strong evidence of overall improvement.

### 24.2. Recovery criteria

Never declare recovered solely because attempts fell. Verify timely user SLIs, stable capacity and quotas, unambiguous operation states, owned or drained backlogs, and fresh telemetry. If pending transactions remain, communicate remaining scope clearly.

## 25. Sequence of steps during a suspected retry storm

### 25.1. What to do first

1. **Establish user impact:** Which journeys fail, which cohorts, since when, and is data fresh?
2. **Count logical operations and attempts:** Never confuse request counts with user or transaction counts.
3. **Locate retry owners:** Client, SDK, service, gateway, worker, broker, or user clicks?
4. **Classify errors and phases:** 429/5xx/timeout/connect/validation/business decline; did the provider receive requests?
5. **Check side effects:** Which operations are UNKNOWN; could the provider have committed; is there duplicate risk?
6. **Check capacity:** Pools, in-flight, threads, NAT, quotas, queues, and DB locks.
7. **Select bounding actions:** Cut retry budgets, concurrency, or rates; open circuits or shed load per authority and runbook.
8. **Verify post-change:** User outcomes, upstream, data, backlogs, and telemetry freshness.

### 25.2. Never change multiple variables at once

If you cut retries, raise timeouts, scale pools, and switch providers simultaneously, you lose causal clarity. Prefer **one targeted change with scope and stop conditions**, except in coordinated emergencies executed under an IC/owner-approved plan.

### 25.3. Immediate protective stops

If duplicate payments, consistency breaks, or uncontrolled side effects appear, treat it as a **hard stop**. Halt risky new attempts, preserve evidence, bring in Data/Business Owners, and pivot to reconciliation—never wait for larger sample sizes before stopping harm.

## 26. Retry reduction options and trade-offs

| Option | Effect | Trade-offs/risks |
| --- | --- | --- |
| **Lower max attempts** | Cuts load and resource hold times | Can lower auto-recovery of transient errors |
| **Disable retry for an error class** | Stops futile retries on permanent errors | Must classify accurately without dropping useful retries |
| **Shrink retry budget** | Caps overhead load on dependencies | Must inform callers/queues and manage pending work |
| **Increase backoff/jitter** | Spreads bursts | Raises total latency, risking deadline breaches |
| **Cap concurrency** | Protects pools/upstreams | More requests rejected or queued |
| **Circuit breaker** | Fails fast when dependency degrades | Does not provide a business fallback on its own |
| **Load shedding** | Keeps system out of saturation | Some requests visibly rejected |
| **Durable queues** | Decouples acceptance from processing | Must manage expiry, ordering, dedup, DLQs |
| **Idempotency/status queries** | Guards side effects on unclear outcomes | Requires contract support, storage, reconciliation |
| **Degraded mode** | Protects core features | Needs Business/Risk Owner approval and comms |

### 26.1. Reducing retries to zero is not always right

When a dependency suffers brief transient errors on safe read operations with clear budgets/deadlines, bounded retries improve user outcomes. Aim for **sufficient, conditional retries**—never one dogmatic max-attempts constant for everything.

## 27. Retries by operation type

| Operation type | Conceptual policy | Must protect |
| --- | --- | --- |
| **Read-only GET** | Retry transient errors inside deadline | Respect quotas; cache consistency |
| **Expensive reads** | Tight budget, concurrency caps, coalescing | Prevent thundering herds |
| **Contractually idempotent PUT/DELETE** | Retry when semantics and preconditions are clear | Versions/ETags, races, resource states |
| **Create/charge/booking POST** | Retry only with idempotency and outcome tracking | Duplicate side effects, status queries |
| **Refund/capture** | Follow state machine and transaction references | Prevent double execution or wrong ordering |
| **Auth/token refresh** | Bounded retry on transient errors | Never loop bad credentials; preserve MFA |
| **Webhook consumer** | At-least-once with dedup/state | Duplicates, ordering, poison events |
| **Email/SMS send** | Retry per delivery contract with idempotent message identity | Duplicate notifications, consent, expiry |
| **Batch jobs** | Checkpointing, resumable processing, bounded retries | Avoid re-running whole batch or dropping records |
| **Schema/config validation** | Do not retry permanent errors | Fix input/contract before replaying |

### 27.1. Read retries can still cause harm

A `GET` can hit heavy DB queries or compute. When upstream is overloaded, retrying `GET`s saturates CPU/IO/connection pools and drags down critical writes. **Read-only does not mean zero cost**; still enforce budgets, caching/coalescing, and concurrency limits.

### 27.2. Write retries must verify payload consistency

Retrying with the same idempotency key yet a modified payload (e.g., changed price, currency, or account) violates contracts. Operation state should store a **request fingerprint/immutable intent** and reject invalid mutations instead of minting new intents.

## 28. Designing queue retry workers

### 28.1. Bounded retry policy

A worker should define:

- Max attempts and whether attempt #1 counts;
- Error classification: transient/permanent/unknown;
- Exponential backoff/jitter and next eligible time;
- Business expiry and queue TTL;
- Concurrency/rate limits per dependency/account;
- Deduplication keys and transaction boundaries;
- DLQ/quarantine, owners, and replay approvals;
- Metrics: age, attempts, successes, permanent failures, DLQ.

### 28.2. Prevent retries from starving fresh work

Separate into:

- **Fresh work queue** for new tasks;
- **Retry queue** for transient failures;
- **DLQ/quarantine** for permanent failures or manual review;
- **Priority lanes** for tasks nearing business deadlines where semantics permit.

Prevent starvation in both directions: old retries must not hog all workers, yet fresh tasks must not push older operations past expiry forever. Priority and fairness are business/architectural decisions, not mere broker knobs.

### 28.3. DLQ replay requires a procedure

Before replaying:

1. Confirm the root cause is fixed.
2. Validate schema/version and payloads.
3. Check whether side-effecting operations partially succeeded earlier.
4. Use small, rate-limited batches with abort controls.
5. Enforce dedup/idempotency and watch downstream health.
6. Record actor, approver, batch ID, counts, and outcomes.

Never click “replay all” while the provider is still overloaded.

## 29. Retries when multiple clients/tenants share a dependency

One tenant can burn through a service-wide retry budget. Enforce fairness and blast-radius controls:

- Partition limits per tenant/account when quotas and contracts isolate tenants;
- Reserve capacity for designated critical operations;
- Stop older client versions from triggering retry storms that hurt other clients;
- Monitor retry ratios and user success by tenant/cohort;
- Never swap credentials/merchant accounts to dodge limits;
- Communicate accurate customer impact scope.

### 29.1. One failing tenant need not trip a global circuit

If provider throttling targets one merchant account, a service-wide circuit breaker wrongly blocks healthy tenants. Conversely, pod-local breakers may miss account-wide quota exhaustion. Align breaker/budget scopes with the **actual scope of the fault/rate limit**.

## 30. Telemetry signals for retries

### 30.1. Recommended metrics

| Metric | Suggested units/labels | Question answered |
| --- | --- | --- |
| **Logical operations** | ops/s, operation type | What is initial demand? |
| **Initial attempts** | attempts/s, dependency | How many first calls? |
| **Retry attempts** | attempts/s, retry reason/layer | Where are retries growing? |
| **Attempts per operation** | ratio/histogram | How big is amplification? |
| **Retry success rate** | share of retry attempts succeeding, cleanly defined | Are retries helping? |
| **Remaining deadline** | histogram at attempt start | Are retries starting too late? |
| **Backoff wait** | histogram | Are clients obeying policy? |
| **429/Retry-After** | count by dependency/account scope | Quota/rate limit hits? |
| **Idempotency duplicates/conflicts** | count | Is the same intent re-sent? |
| **UNKNOWN operations** | count + age | How long do unclear outcomes linger? |
| **Circuit state/transitions** | state/gauge + event count | Is the breaker flapping? |
| **Queue retry/DLQ age** | count, oldest age | Is work expiring? |

### 30.2. Metric labels to avoid

Never attach **raw business IDs, user IDs, payment references, tokens, emails, phones, or payloads** as high-cardinality or leaky labels. Stick to bounded labels like dependency, operation type, error class, retry layer, region, and version; look up transaction details in access-controlled logs/traces.

### 30.3. Freshness and denominators

When collectors drop samples, retry rates look artificially low. Counting only completed requests drops failed attempts and in-flight operations. Dashboards must display:

- Initiated original operations;
- Initial attempts and retries;
- In-flight/timed-out/abandoned;
- Final outcomes and pending/unknown;
- Sample count, ingest lag, and missing regions/tenants.

## 31. SLOs and retry alerting

A high retry ratio alone does not mandate an incident if user outcomes stay healthy and load fits capacity. Yet a sudden jump in retry ratio is an **early warning** ahead of user SLI degradation.

### 31.1. Combining multiple signals

| Alert | Combined signals |
| --- | --- |
| **Retry amplification** | Attempts/logical operation rising + retry success falling |
| **Overload risk** | Retries rising + in-flight/pool/queue rising |
| **Provider throttling** | 429s rising + quota/headroom shrinking |
| **Data integrity risk** | Post-send timeouts + UNKNOWN/duplicates rising |
| **Deadline waste** | Attempts starting with insufficient remaining deadline |
| **Queue retry spiral** | Oldest age rising + retry queue/DLQ rising + throughput falling |
| **False recovery** | Error rate falling alongside falling original volume/user completion |

### 31.2. Alerts must not worsen retry storms

Alert receivers or automation must not hammer a failing dependency with frequent checks. Synthetic probes need **isolated rates, timeouts, and scopes**, bounded budgets, and zero side effects. If `/health` shares quota with production APIs, excessive probing adds to overload.

## 32. Sample incident evidence for a retry storm

The YAML below is a **training data template**, not an operational config:

~~~yaml
retry_incident:
  version: "example-1.0"
  incident_id: INC-EXAMPLE-2026-506
  journey: paid-checkout
  dependency: psp-a
  observed_at: "2026-11-20T10:14:00+07:00"

  user_impact:
    eligible_logical_operations: "<count and window>"
    timely_valid_completion: "<percent and baseline>"
    unknown_payment_operations: "<count and age>"
    duplicate_side_effects: "<count or verified none>"
    affected_scope:
      - region-a
      - prepaid-methods

  retry_observations:
    original_operations_per_second: "<measured>"
    initial_attempts_per_second: "<measured>"
    retry_attempts_per_second: "<measured>"
    attempts_per_operation: "<measured distribution>"
    retry_layers:
      - mobile-client
      - checkout
      - payment-adapter
    retry_reasons:
      - read_timeout
      - provider_429
    remaining_deadline_at_retry: "<histogram reference>"

  dependency_and_capacity:
    provider_p95_p99: "<window and sample count>"
    provider_429_5xx: "<counts and source>"
    pool_wait_and_in_flight: "<metric references>"
    quota_headroom: "<verified source>"
    queue_age_and_dlq: "<metric references>"
    telemetry_freshness: VERIFIED_AT_CHECKPOINT

  data_safety:
    operation_state_unknown: true
    idempotency_contract_verified: "<yes/no/partial>"
    provider_status_query_available: "<yes/no>"
    reconciliation_owner: payments-data-duty
    no_blind_retry: true

  hypotheses:
    - id: nested_retry_amplification
      confidence: CREDIBLE
      evidence: attempt_count_by_layer
      owner: payments-integration
    - id: provider_latency_trigger
      confidence: INVESTIGATING
      evidence: provider_request_timing
      owner: vendor-liaison

  decisions:
    - id: DEC-EXAMPLE-01
      action: reduce_retry_budget_and_bound_concurrency
      approval: "<approver and timestamp>"
      scope: "<operation/tenant/region>"
      stop_conditions:
        - duplicate_charge
        - data_state_uncontrolled
        - telemetry_unavailable
      next_checkpoint: "<timestamp + timezone>"
~~~

## 33. Deadline- and budget-aware retry pseudocode

This is **conceptual pseudocode**, not a production library. It highlights retrying only after error classification, deadline/budget verification, and side-effect protection.

~~~text
function execute(operation, policy):
    state = load_durable_operation_state(operation.id)

    if state.is_confirmed:
        return state.result

    if state.is_unknown:
        return query_or_reconcile_before_new_side_effect(state)

    deadline = operation.overall_deadline

    for attempt in allowed_attempts(policy):
        remaining = deadline - monotonic_now()

        if remaining <= policy.minimum_useful_attempt_time:
            return mark_pending_or_fail_by_contract(operation)

        if attempt.number > 1 and not retry_budget_available(operation.dependency):
            return stop_with_budget_exhausted(operation)

        if circuit_is_open(operation.dependency):
            return use_approved_degraded_path_or_fail_fast(operation)

        result = send_attempt(
            operation,
            timeout=min(policy.per_attempt_timeout, remaining),
            same_idempotency_key_for_same_intent=true
        )

        persist_attempt_result(operation.id, attempt, result)

        if result.is_confirmed_success:
            return persist_confirmed_business_state(operation, result)

        if result.is_unknown_after_send:
            return mark_unknown_and_schedule_reconciliation(operation)

        if not is_retryable_by_contract(result):
            return return_final_or_route_to_owner(result)

        if attempt.is_last:
            break

        delay = backoff_with_jitter(attempt.number, policy)
        if delay + policy.minimum_useful_attempt_time >= remaining:
            break

        sleep_or_schedule_retry(delay)

    return stop_with_retry_exhausted(operation)
~~~

**Details requiring real implementation:** Deadlines must use a monotonic clock; operation state must persist durably; retry budgets need explicit scoping; cancellation and async scheduling must not pin threads indefinitely; write side effects need idempotency/status queries; retries must be audited. Never copy pseudocode straight to production without verifying race conditions and transaction boundaries.

## 34. Scenario A — Slow PSP amplified by retries into charge risk

### 34.1. Context

Checkout sends payments to PSP-A. Over a short window:

- PSP p95 climbs from 500 ms to 6s while 2xx remains high.
- Gateway deadline is 4s.
- Adapter retries 2x; Checkout retries another 2x.
- Attempts/operation jump from 1.1 to 4.5.
- PSP returns 429s on several merchant accounts.
- Several transactions show authorized while Order DB remains pending.

Numbers are **hypothetical for training**.

### 34.2. Questions to answer

1. Which layers are retrying? Are clients/mobile apps also resending?
2. Which attempts reached the provider? Are provider references present?
3. Was the same idempotency key preserved across all attempts?
4. Are provider 429s scoped by account, endpoint, or whole merchant?
5. Do retries still have remaining deadlines and budgets?
6. How can UNKNOWN transactions be queried for status?
7. If retry budgets drop, how are unfinished operations managed?

### 34.3. Actions

- Disable retries on layers that do not own the primary retry policy.
- Lower attempts/concurrency per policy; honor rate limits and `Retry-After`.
- Keep the same idempotency key for the same intent where contract guarantees hold.
- Mark post-send lost-response requests UNKNOWN; reconcile before any new side effects.
- Bring in Vendor Liaison and Data Owner rather than blaming the PSP alone.
- Re-measure **timely valid checkout completion**, attempts/operation, pending counts, and duplicates.

### 34.4. What never to do

- Mint a new key on every timeout;
- Shift all operations already sent to A onto PSP-B;
- Immediately retry 429s;
- Mark timed-out transactions FAILED without querying;
- Close the incident when attempts fall while customers still cannot pay.

## 35. Scenario B — Webhook and consumer retries duplicating notifications

### 35.1. Context

An SMS provider sends delivery-status webhooks. Receiver persists the event to DB yet times out returning ACK. Provider resends. Consumer processes the first event successfully then crashes before marking it processed; the second event gets reprocessed and triggers a second follow-up SMS.

### 35.2. Analysis

| Layer | Failure | Guardrail |
| --- | --- | --- |
| Provider delivery | Missed ACK, retried webhook | Event ID, provider retry policy |
| Receiver | Persisted yet lost ACK | Durable inbox, unique constraint |
| Consumer | Side effect done before marking processed | Idempotency/transaction boundary |
| SMS send | Sent follow-up twice | Message intent ID, provider idempotency if supported |
| Customer outcome | Received duplicate message | Dedup, reconciliation, support |

### 35.3. Lesson

At-least-once delivery is normal across distributed systems. Designs must anticipate **duplicate delivery** and protect side effects. Raising ACK timeouts alone is insufficient; enforce durable state and idempotent processing.

## 36. Scenario C — Retry queue delaying fresh work

### 36.1. Context

Notification Worker uses a single shared queue. The email provider slows down, and each message retries up to 10 times with short delays. Old messages occupy all workers; fresh OTPs, upcoming appointment notices, and background reports all lag. DLQ swells and oldest age breaches deadlines.

### 36.2. Plan

- Separate permanent/transient/unknown errors.
- Route retries onto scheduled delayed queues instead of holding workers blocked.
- Separate fresh work, retry work, and DLQs where semantics allow.
- Guarantee priority/fairness by business deadline without dropping accepted events.
- Cap concurrency toward the provider; monitor oldest age and delivery completion.
- Quarantine poison messages; replay in small batches after fixes.

### 36.3. Recovery

Never watch queue depth alone. Verify **processed message IDs, expired messages, DLQs, delivery receipts, and unnotified customers**. Customers may need approved alternate lookup instructions per policy.

## 37. Scenario D — Endless retries on 401 and config faults

### 37.1. Context

A secret rotated while a group of instances still holds old credentials. Provider returns `401/invalid signature`. The SDK retries all non-2xx codes three times by default. Retries boost load and log noise with zero chance of succeeding.

### 37.2. Safe handling

1. Classify 401 as an auth failure, never blindly transient.
2. Check token/secret versions, propagation, and clocks per security runbooks.
3. Stop retrying this error class per policy.
4. Update credentials via approved secret management; never paste keys into chat.
5. Inspect pending/unknown-outcome requests separately if write side effects exist.
6. Verify logins/API operations actually succeed after credential propagation.

**Never keep retrying 401s “until the provider recovers”** when the fault is credentials/config. Likewise never disable signature verification to bypass errors.

## 38. Scenario E — Retrying during DB lock contention

### 38.1. Context

An inventory batch job holds locks for long periods. Order update requests hit deadlocks/lock timeouts; the app retries immediately. Every retry contends on the exact same rows/locks, worsening contention.

### 38.2. Actions

- Distinguish DB-chosen deadlock victims from query/transaction timeouts.
- Retry only when transaction rollback is confirmed and operations are idempotent or concurrency-controlled.
- Apply backoff/jitter and cap attempts.
- Review transaction duration, lock ordering, batch size, and isolation semantics.
- Throttle batch/background concurrency with owner approval.
- Avoid retrying partial transactions when commit state is uncertain.

Retrying deadlock victims can help in certain DB designs, yet never substitutes for fixing **long transactions or lock ordering**.

## 39. Blameless postmortems for retries

Analyze four layers:

1. **Trigger:** Slow provider, 429s, network resets, DB locks, or credential rotation?
2. **Amplifier:** How many layers retried; were backoff/jitter, budgets, and deadlines present?
3. **Latent weakness:** Missing idempotency, operation state, bulkheads, telemetry, or quota awareness?
4. **Recovery gap:** Who detected it, who owns retry policies, how were UNKNOWNs reconciled, did runbooks have guardrails?

### 39.1. Postmortem questions

- Which retries helped operations finish vs. merely adding load?
- Did retries fire after deadlines/business expiries had passed?
- Did layers retry unaware of other layers retrying?
- Did error classification mistake 401/400/declines as transient?
- Did any attempt trigger side effects whose response was lost?
- Were idempotency keys stable and properly scoped?
- Did clients ignore 429/`Retry-After`?
- Did retry queues harbor poison messages or lack DLQs?
- Did dashboards separate logical operations, attempts, unknowns, and user outcomes?
- Which actions prove guardrails work via tests/game days?

### 39.2. Good action item examples

| Action | Owner | Acceptance criteria |
| --- | --- | --- |
| Consolidate retry policy across Checkout→Adapter→PSP | Payments Integration | Test proves attempts/operation never multiply beyond budget |
| Add operation state and reconciliation for payment UNKNOWNs | Payments Data | Reconciliation test produces zero duplicate charges |
| Add alerts for attempts/original operation and 429 scope | SRE | Tabletop detects amplification before user SLI breach |
| Separate retry queues from fresh work | Messaging owner | Game day prevents poison messages from blocking fresh work |
| Classify auth/permanent errors | SDK owner | Tests verify 400/401 never retry fruitlessly |

Never write “engineers must be more careful”; fix **mechanisms, defaults, observability, and processes**.

## 40. Competency acceptance checklist for retry control

- [ ] Distinguished **logical operations, attempts, retries, provider references, and business outcomes**.
- [ ] Understand at-most-once, at-least-once, effectively-once, and limits of exactly-once.
- [ ] Recognize post-send write timeouts can create **UNKNOWN** states rather than assuming FAILED.
- [ ] Classified retryable/non-retryable/unknown by **error origin, phase, contract, and operation type**.
- [ ] Assigned one clear retry owner per dependency boundary; accounted for total attempts across layers.
- [ ] Enforced **max attempts, retry budgets, overall deadlines, per-attempt timeouts, backoff, jitter**, and cancellation.
- [ ] Never start retries past deadlines or without enough time for attempt/commit.
- [ ] Handle 429/`Retry-After` per scope/quota without immediate retries or limit evasion.
- [ ] Never blindly retry 400/401/403/business declines or permanent config errors.
- [ ] Maintain stable idempotency keys per logical operation with known scope/TTL/payload rules.
- [ ] Implemented status queries, durable operation states, webhook dedup, and reconciliation for writes.
- [ ] Coordinated retries with **circuit breakers, bulkheads, rate limiting, load shedding, and admission control**.
- [ ] Queue retries enforce TTL/expiry, max attempts, DLQs, poison-message handling, and replay approvals.
- [ ] Webhook receivers persist durably and consumers block duplicate side effects per contract.
- [ ] Metrics separate **original operations, initial attempts, retries, attempts/operation, in-flight, UNKNOWNs, and user SLIs**.
- [ ] Dashboards track telemetry freshness, sample counts, retry reasons/layers, quotas, and queue age.
- [ ] Incident runbooks cover detecting retry storms, hard stops, and named owners.
- [ ] Reduce retries carefully; avoid changing multiple uncoordinated variables without plans/owners.
- [ ] Customer comms never call UNKNOWN transactions failed and provide safe lookup steps.
- [ ] Recovery verified via **business outcomes, data integrity, capacity, and backlogs**, not just falling request counts.
- [ ] Drilled slow/429 providers, post-commit timeouts, multi-layer retries, duplicate webhooks, poison messages, and auth failures.
- [ ] Blameless postmortems cover trigger/amplifier/latent weakness/recovery gaps with owned, retested actions.

**Key takeaway:** Retries only help when **faults are recoverable, time remains, total load fits budgets, and side effects are protected**. When uncertain whether a request processed, preserve UNKNOWN state and reconcile. When dependencies saturate, curbing retries can be a vital load-shedding step—provided you still verify **user outcomes, data, capacity, and pending work**. Disciplined retry control lets responders cut impact without turning one dependency glitch into a wider incident.
