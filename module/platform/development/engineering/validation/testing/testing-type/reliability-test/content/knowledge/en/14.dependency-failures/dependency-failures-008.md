# Verifying Fallbacks Preserve Business Rules

When a dependency is slow, failing, or temporarily unreachable, a service may use a fallback to continue providing partial functionality. A fallback might use cached data, default values, a replica, a most recent result, a deferred processing queue, or an alternative capability. However, returning a technically successful response does not prove the system remains business-correct. A fallback value may be stale, lack authorization, be inconsistent, or violate a critical invariant.

For example, if an inventory service stops responding, defaulting to "in stock" can lead to overselling. If an authentication service is unavailable, skipping permission checks to preserve availability can allow unauthorized access. If a pricing service fails, serving stale cached prices can execute transactions at expired rates. If an anti-fraud service times out, automatically approving every transaction dismantles risk controls. Such fallbacks can make availability dashboards look greener while business correctness and safety deteriorate.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, long-running tests, fault injection, failover, and post-incident recovery. Within the Dependency Failures chapter, it covers defining fallback contracts, distinguishing fail-open vs. fail-closed, protecting business invariants, controlling stale data, bounding degraded modes, verifying consistency and idempotency, and measuring user impact via controlled fault injection.

## 1. What Fallbacks Solve and What They Do Not Solve

A fallback is an alternative execution path triggered when the primary path cannot complete within defined conditions. Its goal is usually to sustain a bounded capability, reduce user impact, or defer work until the dependency recovers.

Fallbacks may include:

- Reading from a cache or replica with known freshness status.
- Returning the most recent result within an allowed data-age limit.
- Temporarily disabling a secondary capability, such as recommendations or analytics.
- Routing requests to an alternate replica/region.
- Enqueuing commands into a durable queue for deferred processing.
- Switching to a simpler, verified algorithm.
- Reducing result quality or quantity within explicit limits.
- Rejecting controllably and guiding users to retry when no safe fallback exists.

Fallbacks do not fix the underlying dependency failure, do not guarantee fresh data, and do not make an unsafe operation safe. A fallback is merely an alternate handling choice. Every choice must have a contract, trigger conditions, duration bounds, data-usage permissions, and behavior when invariants cannot be met.

### 1.1. Availability and Correctness Are Two Independent Dimensions

An HTTP 200 response can still be business-wrong. For instance, the system returns default `available=true` while actual stock is 0. Endpoint availability appears to rise, yet correctness drops.

Evaluate fallbacks along at least two axes:

1. **Serviceability:** did the request receive an outcome within its deadline?
2. **Correctness:** did the outcome preserve invariants, permissions, freshness, and business semantics?

For high-risk capabilities, correctness is mandatory. Never trade an invariant violation for a higher success response rate.

### 1.2. Fallbacks Must Be Designed Upfront

Do not improvise fallbacks inside generic exception handlers. Clearly define:

- Which dependencies have fallbacks.
- Which failures trigger fallbacks: timeouts, connection refused, 5xx, stale replicas, or overload.
- Which failures must never trigger fallbacks: authentication failures, schema mismatches, invalid requests, or data corruption.
- Where fallback data/components originate.
- Freshness, version, and authorization conditions.
- Maximum degraded-mode duration.
- Conditions for returning to the primary path.
- Metrics, alerts, and evidence proving the fallback behaves correctly.

## 2. Identifying Business Invariants Before Choosing a Fallback

A business invariant is a condition that must always hold in a valid system state. A fallback is safe only if it preserves all invariants applicable to that capability.

Examples:

| Business Domain | Invariant to Preserve | Dangerous Fallback |
|---|---|---|
| Inventory | Never confirm quantities exceeding fulfillable capacity per policy | Defaulting `in_stock=true` on inventory timeout |
| Payments | Never capture twice for one operation; amount/currency must match | Retrying payments without idempotency or using stale amounts |
| Authorization | Only authorized principals may perform actions | Permitting access when authorization service fails |
| Pricing | Applied prices must belong to an active policy/version | Using cached prices without expiry or version checks |
| Credit/Limits | Never exceed quota/credit limits | Defaulting to remaining limit available when risk/limit service fails |
| Orders | State transitions must be valid without version regressions | Writing state from stale data |
| Queues | ACKed messages must have durable handoffs or committed side effects | ACKing before persisting work |
| Personal Data | Never expose data past access rights | Falling back to a cache unpartitioned by tenant |

### 2.1. Data-Level Invariants

Some invariants can be stated directly:

- Available stock quantity is non-negative.
- Total ledger debits and credits balance per accounting rules.
- One operation ID creates at most one unique side effect.
- State versions increase monotonically and are never overwritten backward by stale data.
- A record belonging to tenant A is never returned to a principal of tenant B.
- Prices, taxes, and currencies used in a transaction come from the same valid policy/version set.
- A message is ACKed only after processing or durable handoff per contract.

Invariants must be verified at the final authoritative data store, not solely on fallback responses. If a fallback returns a value unsafe to persist, distinguish clearly between a preview/read-only hint and a binding business decision.

### 2.2. Process-Level Invariants

Multi-step workflows often enforce ordering—for instance, capturing payment only after confirming the order; emitting `OrderShipped` only after committing the shipment record; granting access only after checking policy and tenant context.

Fallbacks must not skip a mandatory step merely because its dependency failed. If the full workflow cannot complete, transition to `PENDING`, `REQUIRES_REVIEW`, or `DEGRADED` per the designed state machine. Intermediate states must have owners, timeouts, and reconciliation.

## 3. Fail-Open and Fail-Closed

Fail-open permits actions to proceed when a controlling dependency is unavailable. Fail-closed rejects or defers actions when mandatory conditions cannot be verified. Neither choice fits every dependency; decisions must weigh the cost of false permits against false rejections.

| Capability Type | Typically Safe Direction | Rationale to Evaluate |
|---|---|---|
| Authorization/permission | Fail-closed | Without verifying permissions, new access should not be granted |
| Payment capture | Fail-closed or pending | Avoid captures with unclear or duplicate outcomes |
| Inventory reservation | Fail-closed or pending reservation | Prevent overselling and double reservations |
| Recommendations | Degraded/fail-open on secondary capability | Recommendations can be omitted while serving core content |
| Analytics events | Bounded durable queue/buffer | Can process later if required data is not lost |
| Search suggestions | Simpler cache/fallback | Quality may dip, yet permissions must hold |
| Fraud/risk decisions | Per risk policy; often fail-closed or review | Approving unassessed transactions raises loss exposure |

### 3.1. Never Use Fail-Open Just to Hit Availability Targets

If the authorization service fails, never generate a success response by skipping permission checks. If the fraud service times out, never default every transaction to valid. If quota checks cannot run, never assume unlimited quota.

Approved exception policies may exist for low-risk actions, yet they must be defined upfront with strict scope, duration, auditing, and limits. Allowing reads of certain public content when the entitlement service fails may be valid; allowing mutations of sensitive data without verifying permissions usually is not.

### 3.2. Fail-Closed Must Still Avoid Cascading Failures

Fail-closed does not mean holding requests indefinitely or exhausting threads. When mandatory checks cannot be verified:

- Return classified errors with retry guidance.
- Enforce finite timeouts and bulkheads.
- Avoid holding connections/locks while waiting on dependencies.
- Record pending status if supported by business logic.
- Let users query operation status.
- Maintain recovery/reconciliation workflows when dependencies return.

A system that rejects safely yet leaves thousands of requests hanging can still trigger a wider outage.

## 4. Categorizing Fallbacks by Alternate Source

### 4.1. Cache Fallback

Caches can supply recent results when the primary dependency is unresponsive. Know what the cache stores, when it was populated, its version, its tenant/authorization scope, and maximum tolerable staleness.

Cache fallbacks are safer for slowly changing or display-only data. For write decisions, prices, limits, stock, or access control, stale data can break invariants. Restrict by capability: caches may render read views without being trusted to confirm transactions.

### 4.2. Alternate Replica or Region

Replicas can exhibit replication lag. Routing reads to a replica requires checking consistency requirements, watermarks/versions, and read-your-writes. Shifting writes to another region requires verifying fencing, single-writer ownership, and split-brain prevention.

Do not equate a healthy replica with a fresh replica. Health checks must incorporate lag and role. For data requiring read-your-writes, route to primary or wait until the replica surpasses the commit watermark.

### 4.3. Default Values

Default values work when they are semantically neutral. Zero recommendations may be acceptable when recommendations are optional. Defaults such as `authorized=true`, `stock=unlimited`, or `credit_limit=unbounded` routinely break business rules.

Do not conflate `null`, `unknown`, and `false`. When a condition cannot be verified, explicitly represent an `unknown` state rather than forcing `true`/`false` to keep code flowing.

### 4.4. Alternate Algorithms

A simpler algorithm may stand in for a complex model or dependency during outages. Verify input domain limits, minimum accuracy, versions, and invariants. If the fallback computes an estimate, label the response as an estimate and disallow it for final decisions requiring exact figures.

### 4.5. Queues/Buffers and Deferred Processing

When a command-receiving dependency is temporarily unavailable, persist commands into a durable queue. Distinguish what you confirm to users: accepted vs. completed. Never report `completed` when work was only enqueued.

Queue fallbacks need capacity limits, retention, ordering, deduplication, backpressure, and deadlines. When full, reject controllably rather than accepting unboundedly and losing data.

## 5. Fallback Contracts

Every fallback should carry an explicit contract that can be reviewed and tested. The contract defines inputs, trigger conditions, alternate outputs, and invariants to preserve.

A minimal fallback contract includes:

| Element | Question to Answer |
|---|---|
| Capability | Which feature does the fallback serve? |
| Trigger | Which errors activate the fallback? |
| Exclusions | Which errors must never use the fallback? |
| Source | Where does alternate data/logic come from? |
| Freshness | How stale may the data be? |
| Version | Are schemas/policies/versions checked? |
| Authorization | How are principal/tenant scopes preserved? |
| Invariants | Which business rules must always hold? |
| Side effects | Does the fallback persist data or issue commands? |
| Idempotency | How are retries/redeliveries handled? |
| Duration | How long may degraded mode persist? |
| Exit condition | When does traffic return to primary? |
| Observability | Which metrics, logs, traces, and alerts prove behavior? |
| Recovery | How is temporary data reconciled? |

### 5.1. Triggers Must Separate Transient Errors from Logic Errors

Timeouts, connection resets, or 503s may be transient failures. HTTP 401/403, schema validation failures, invalid signatures, or payload conflicts normally should not trigger fallback substitution. Triggering fallbacks on every exception can mask code bugs or security denials.

Maintain an explicit error taxonomy and mapping:

- Transient dependency failure: retry/fallback per policy.
- Dependency overload: backpressure, circuit breaker, or degraded mode.
- Authentication/authorization denial: preserve the denial.
- Invalid input/schema: reject and surface data error.
- Data corruption/invariant violation: fail closed, alert, and investigate.
- Unknown outcome: hold pending/unresolved and reconcile before retrying side effects.

### 5.2. Fallback Responses Should Expose Provenance

Responses should indicate whether data came from primary, cache, replica, or estimate; update timestamp; version; freshness level; and restricted capability. Internal mechanics need not be exposed to end users, yet systems and operators must distinguish result sources.

Example internal metadata:

```json
{
  "source": "cache",
  "source_version": 1842,
  "observed_at": "2026-12-10T04:00:00Z",
  "fallback": true,
  "capability": "read-only",
  "freshness_budget_seconds": 300
}
```

This is a structural example; real schemas must use appropriate timestamps/versions. Never trust client-supplied metadata to determine provenance.

## 6. Freshness, Versioning, and Consistency of Fallback Data

Fallback data is typically older than primary data. Define freshness budgets per business domain rather than using one global TTL across all data.

Examples:

- Product descriptions may tolerate cache staleness of several minutes.
- Displayed prices may require versions and validity windows.
- Inventory may show estimated counts without confirming reservations from stale data.
- Access permissions may require near-live state when privileges were just revoked.
- Balances/ledgers should never rely on stale caches to authorize spendable funds.

### 6.1. Freshness Budget

A freshness budget is the maximum data age a capability permits. Determine it by the impact of stale data.

A basic check:

\[
data\_age = now - source\_observed\_at
\]

Use fallback data only if `data_age` stays within the capability's budget and the version/policy remains valid. Use monotonic clocks for in-process deadlines; synchronize source timestamps and account for clock skew.

### 6.2. Versioning and Monotonicity

Versions prevent stale data from overwriting newer data. Compare fallback versions against previously observed/committed versions. If lower, allow at most labeled display; disallow state updates or unauthorized decisions.

State transitions must check expected versions or conditional updates. For instance, advance an order only from version 12 to 13; a cached version 11 response must never regress state.

### 6.3. Read-Your-Writes and Session Consistency

Users who just modified data may immediately read it back. If primary fails and reads fall back to a lagging replica, users may see outdated state. Support read-your-writes via commit tokens/watermarks, routing to fresh sources, or returning pending status instead of pretending updates never occurred.

### 6.4. Stale-While-Revalidate

Stale-while-revalidate serves older cached entries while refreshing asynchronously. Apply only to capabilities tolerating stale data. Cap stale age, never serve beyond expiry, and never execute side effects from unverified background refreshes. If refresh fails, preserve provenance and stale markers.

### 6.5. Cache Keys and Authorization Scope

Cache keys must include every factor affecting results: tenant, principal scope, locale, currency, policy version, feature flags, or resource identity. Omitting tenant or permission context lets fallbacks leak another user's data.

Never treat a cache as a trusted authorization decision without versioning, expiry, and matching invalidation. Once permissions are revoked, stale positive authorizations allow unauthorized access.

## 7. Protecting Business Rules by Domain

### 7.1. Authorization and Entitlement

When authorization dependencies fail, fallbacks must uphold permission boundaries. Signed, versioned, short-TTL policy snapshots may be used if permitted by the threat model; if policy cannot be verified, deny or ask to retry.

Test:

- Principal held access before the outage and was revoked during the outage.
- Principal from another tenant requests the same resource.
- Cache holds an outdated policy version.
- Permission service timeout vs. genuine HTTP 403.
- Fallback failing to separate read vs. write scopes.
- Audit logs recording which source produced the decision.

### 7.2. Inventory and Reservation

Cached inventory can display estimated counts, yet reservations require atomic checks at the authoritative source or bounded reservation tokens. When the inventory service fails, orders can enter pending states, yet must never confirm stock allocation without a durable reservation.

Example invariant:

\[
available\_quantity = on\_hand - reserved - allocated
\]

Never let `available_quantity` turn negative. Concurrent requests and fallbacks across instances must enforce transactions, conditional updates, or designed allocation mechanisms.

### 7.3. Pricing, Tax, and Currency

Cached prices must carry currency, price list version, effective timestamp, region, customer segment, and tax context. Never cross-apply prices across tenants/segments. Once expired, old quotes can display with warnings without confirming orders if policy mandates current pricing.

Test daylight-saving/timezone shifts, promotion expirations, and policy updates during pricing outages. Fallbacks must avoid combining new price versions with incompatible old tax versions.

### 7.4. Payments and Ledgers

Never use a fallback to infer payment success on provider timeouts. The outcome may be unknown: the provider captured funds while the response dropped. Use idempotency keys, status queries, or reconciliation. Never emit `PaymentSucceeded` without contract-defined evidence.

Ledger entries must be idempotent by operation ID and never double-posted on retries. When providers cannot confirm, move to pending/review rather than fabricating a final status.

### 7.5. Quotas, Rate Limits, and Fraud/Risk

If quota services fail, defaulting to unlimited invites abuse and cost overruns. Pre-allocated local budgets using bounded leases/tokens may work if total quota stays protected; otherwise fail closed or degrade capabilities.

Fraud/risk fallbacks must follow approved policies. Some transactions may route to manual review; low-risk categories may use versioned rule-set snapshots. Never silently bypass risk checks just to sustain throughput.

### 7.6. Search, Recommendations, and Secondary Content

Secondary capabilities allow simpler fallbacks: popular lists, cached results, or omitting recommendation widgets. Still preserve tenant isolation, visibility/entitlements, and content filtering. Search fallbacks must never surface documents the principal lacks rights to view.

## 8. Degraded Mode and Time Bounds

Degraded mode is an operating state offering reduced capabilities when one or more dependencies fail. Define it as an explicit operational mode rather than an ambiguous state.

Document per mode:

- Active capabilities.
- Disabled or pending capabilities.
- Stale-data rules.
- Permission and tenant scopes.
- Request/concurrency limits.
- Maximum duration.
- Exit/recovery conditions.
- Owner and alerts.

### 8.1. Degraded Modes Must Not Run Indefinitely

Over time, cached entries breach freshness budgets, buffers fill up, local quota tokens run out, or policy snapshots expire. Define maximum degraded duration and expiration actions: fail closed, route to manual review, reject writes, or require operator intervention.

### 8.2. Hysteresis and Avoiding Flapping

Toggling fallbacks on single failures causes flapping between primary and fallback. Use thresholds, consecutive successes/failures, circuit breaker states, and recovery windows. Yet hysteresis must never delay blocking an invalid or unsafe output.

### 8.3. Capability-Specific Readiness

A service may remain ready for reads while unready for writes. Expose explicit route/capability statuses or response states. Never report the entire service healthy while a critical capability runs degraded without dedicated metrics/alerts.

## 9. Circuit Breakers, Timeouts, Retries, and Bulkheads

Fallbacks often activate alongside resilience mechanisms. Coordinate them so fallbacks do not become a secondary overload source.

### 9.1. Timeouts

Timeouts must be shorter than remaining request deadlines and reflect dependency latency budgets. Waiting too long on primary before falling back renders the fallback useless. Setting timeouts too short triggers unnecessary fallbacks on slight slowdowns.

### 9.2. Circuit Breakers

Circuit breakers open once dependency failures exceed thresholds, halting further pressure on the dependency. While open, services can return fallbacks if contracts permit. Half-open allows limited probes to verify recovery.

Never treat an open breaker as proof that fallback outputs are safe. Validate fallback sources, freshness, and business invariants while open.

### 9.3. Retries

Retries apply only to transient errors on safely repeatable operations. Retrying before falling back raises latency; retrying after falling back risks duplicate effects without idempotency. Establish shared attempt budgets and deadlines across layers.

### 9.4. Bulkheads and Concurrency Limits

Separate pools/threads/queues for primary and fallback if backed by different resources. Cap fallback concurrency so caches, replicas, or local compute do not saturate. If fallback hits the same database, it can worsen the struggling dependency.

### 9.5. Avoiding Retry/Fallback Amplification

One request could call primary, retry twice, fall back, and trigger a cache-refresh retry. If layers act independently, total work and duration far exceed budgets. Trace attempts, enforce global deadlines, and cap total work per logical request.

## 10. When Fallbacks Produce Side Effects or Enqueue Deferred Work

Queue/buffer fallbacks are not simple substitute responses. They create stateful work needing tracking until completion.

### 10.1. Accepted Differs from Completed

When enqueueing commands, responses must indicate `accepted/pending` with an operation ID rather than `completed`. Users and downstream callers must know state can transition later.

### 10.2. Durable Handoff

Before confirming acceptance, commands must persist durably per durability contracts. In-memory buffers lose commands on crashes. Verify replication, persistence, retention, and queue-full behavior.

### 10.3. Idempotency and Ordering

Commands may be resent on client timeouts. Use stable operation IDs/idempotency keys. When multiple commands affect one aggregate, preserve ordering or version checks so older state never overwrites newer state.

### 10.4. Post-Recovery Reconciliation

When primary recovers, never blindly replay the entire buffer. Reconcile completed, pending, duplicate, expired, and conflicting commands. Replay with bounded batching/concurrency to prevent recovery storms.

## 11. Transitioning from Fallback Back to Primary

Recovery paths can break invariants if transitions are uncontrolled. Dependencies may report healthy before data syncs, replicas catch up, or circuit breakers stabilize beyond half-open.

A safe recovery flow:

1. Verify dependency readiness and correct role.
2. Check schema/version/policy compatibility.
3. Measure lag/freshness and confirm watermarks.
4. Reconcile pending/unknown operations.
5. Throttle or stop accepting new work into fallback if needed.
6. Shift a portion of traffic/probes to primary.
7. Compare primary/fallback outputs on safe traffic where appropriate.
8. Ramp traffic in batches while watching guardrails.
9. Drain queues/buffers boundedly while preserving idempotency.
10. Exit degraded mode once SLIs and invariants remain stable long enough.

### 11.1. Never Let Stale Fallbacks Overwrite Newer Data

If fallbacks accept temporary writes, temporary records need versions, operation IDs, and merge/reconciliation policies. When primary recovers, never overwrite primary with full stale snapshots. Use conditional updates, event sequences, or explicit conflict resolution.

### 11.2. Split-Brain and Dual Writes

If both primary and fallback accept writes during outages, two write authorities emerge. Enforce single-writer ownership, fencing tokens, or rule-based conflict resolution. Never rely solely on DNS or health checks to guarantee a single writer.

### 11.3. Circuit Breaker Recovery

Half-open probes must be sparse and controlled. Opening full traffic after a single successful probe can overwhelm a dependency still low on capacity. Ramp traffic gradually, watch latency/errors, and reopen the breaker if failures return.

## 12. Designing Fault Injection to Verify Fallbacks

Fault injection must test both triggers and business outcomes. Create controlled failure modes in safe environments and prove fallbacks uphold contracts.

### 12.1. Fault Profiles

| Profile | How to Induce Fault | Test Question |
|---|---|---|
| Dependency timeout | Delay response past deadline | Does fallback trigger accurately and on time? |
| Connection refused/reset | Refuse or reset connections | Is error classification accurate? |
| HTTP 5xx | Dependency returns server errors | Does fallback activate for permitted errors? |
| HTTP 401/403 | Dependency denies auth/permissions | Does system preserve denials rather than wrongly falling back? |
| Stale replica | Induce controlled replication lag | Do reads/writes preserve consistency rules? |
| Stale cache | Stop refreshes or serve old versions | Is the freshness budget enforced? |
| Cache miss storm | Induce simultaneous cache misses | Do fallback/source avoid overload? |
| Dependency overload | Cap capacity or add latency | Do circuit breakers/backpressure stop amplification? |
| Partial response | Omit fields or return old schema/version | Does validation reject invalid data? |
| Unknown outcome | Drop response after target commits | Are retries idempotent and reconcilable? |
| Recovery/flapping | Flap dependency up and down | Are mode transitions stable with hysteresis? |

### 12.2. Pre-Fault Baseline

Record:

- Dependency name/version, endpoint/region/role, and health baseline.
- Fallback source, cache age/version, policy version, and TTL.
- Business invariants and expected outcomes per test case.
- Principal/tenant/authorization context.
- Request mix, SLIs/SLOs, latencies, error rates, and capacity.
- Circuit breaker, retry, timeout, bulkhead, and concurrency settings.
- Side-effect markers, operation IDs, and idempotency keys.
- Queue depth, buffer capacity, and pending operation baselines.

Never start fault injection with unreconciled pending operations or fallback caches lacking clear provenance. Dirty baselines obscure whether results stem from the new fault or leftover state.

### 12.3. Injecting Faults Per Dependency

1. Select one dependency and affected capability.
2. Record run ID, fault ID, timestamps, and scope.
3. Inject the targeted fault: timeout, 5xx, stale data, or unknown outcome.
4. Send representative workloads across distinct tenants/principals.
5. Observe primary path, fallback triggers, and provenance.
6. Check outputs against business invariants.
7. Verify side effects, duplicates, authorization, and versions.
8. Restore the dependency and verify transition back to primary.
9. Reconcile queues/caches/pending operations and clean up.

Do not combine multiple dependency faults at the outset. Establish individual fallback behavior first, then test combined faults to uncover interactions and cascading failures.

### 12.4. Data-Variation Test Matrix

For each capability, test:

- Fresh data with unavailable dependency.
- Data right at freshness budget expiry.
- Data past freshness budget.
- Cache/replica version lower than committed version.
- Recently revoked permissions.
- Distinct tenants/principals.
- Legacy schema payloads or missing required fields.
- Committed side effects with dropped responses.
- Full or expired fallback queues.
- Primary recovering while fallback is actively serving requests.

## 13. Oracles: Proving Fallbacks Preserve Business Rules

An oracle independently determines correctness apart from the fallback implementation. Do not check only HTTP status codes or response schemas.

Oracle layers:

1. **Response contract:** statuses, fields, provenance, stale indicators, and pending/completed semantics.
2. **Authorization oracle:** principal/tenant/resource permissions remain intact.
3. **Data oracle:** versions, freshness, invariants, and source of truth.
4. **Side-effect oracle:** operations/ledgers/reservations/payments recorded the exact expected number of times.
5. **State-machine oracle:** valid transitions without skipped or regressed versions.
6. **Recovery oracle:** pending work reconciled and primary/fallback converged.
7. **Operational oracle:** SLIs/SLOs, error budgets, RTO/RPO, and capacity.

### 13.1. Expected-Result Matrix

| Dependency State | Fallback Source | Expected Behavior | Business Assertion |
|---|---|---|---|
| Primary healthy | Primary | Normal path | Invariants hold |
| Timeout, fresh cache | Cache | Read-only/degraded per policy | No writes confirmed from cache unless allowed |
| Timeout, stale cache | Cache not used | Pending/fail closed | Expired data never used |
| Authorization unavailable | Valid policy snapshot or deny | Per security policy | No access granted outside scope/TTL |
| Inventory unavailable | Estimate or pending | No fake reservations confirmed | Available non-negative; reservations atomic |
| Payment unknown | Status lookup/idempotent retry | Pending until resolved | No duplicate captures |
| Replica lag | Primary or reject stale reads | Per consistency rules | Read-your-writes/versions preserved |
| Primary recovered | Primary post-validation | Gradual recovery | No version regression; reconciliation complete |

### 13.2. Verifying Responses and Final State

Responses can match schemas while being business-wrong. For an order command, inspect both the response and resulting order/inventory/payment states. For authorization, verify actual accessed data—not merely `allowed=false/true`. For queue fallbacks, verify operations execute once and transition cleanly from pending to completed/failed.

### 13.3. Property-Based and Invariant Testing

Generate combinations of dependency states, cache ages, tenants, versions, and retry schedules, then assert invariants after every run. For example:

```text
for each generated scenario:
    result = execute_request_with_dependency_profile(scenario)

    assert no_unauthorized_access()
    assert no_negative_inventory()
    assert no_duplicate_operation_effect()
    assert no_state_version_regression()
    assert stale_data_never_confirms_write()
    assert every_accepted_command_has_durable_status()
```

Implement pseudocode using oracles reading from authoritative stores. Never treat the fallback response itself as the sole oracle for fallback correctness.

## 14. SLIs/SLOs for Fallbacks and Degraded Modes

Fallbacks can lift endpoint availability while reducing correctness or freshness. Measure these dimensions separately.

| SLI | How to Measure | Meaning |
|---|---|---|
| Fallback activation rate | Requests using fallback / eligible requests | How often is fallback triggered? |
| Fallback success rate | Fallback requests meeting contract / fallback requests | Is the fallback actually serving validly? |
| Invariant violation rate | Operations violating business invariants / operations | Is the fallback breaking business rules? |
| Stale response rate | Responses exceeding freshness threshold / fallback responses | Is stale data exceeding policy? |
| Authorization denial correctness | Denials/allows matching policy | Does the fallback preserve permissions? |
| Duplicate side-effect rate | Duplicate logical effects / operations | Are retries/fallbacks causing duplicates? |
| Pending age | Max/percentile age of pending operations | Is deferred work getting stuck? |
| Recovery time | From first impact to stable primary/fallback service | How long does recovery take? |
| Reconciliation backlog | Unfinished operations needing reconciliation | How much recovery debt remains? |
| Capacity headroom | CPU/connections/queues/fallback source usage | Is the fallback overloading itself? |

### 14.1. Never Merge Correctness into Availability

Report two separate SLIs:

\[
Availability = \frac{Eligible\ requests\ served\ within\ deadline}{Eligible\ requests}
\]

\[
Correctness = \frac{Eligible\ operations\ satisfying\ business\ invariants}{Eligible\ operations}
\]

A fallback returning quickly with bad data may count as served under transport metrics, yet must never count as a successful business operation.

### 14.2. Error Budgets and Fallback Budgets

SLOs may bound request errors, while fallbacks can carry dedicated budgets: stale response rates, degraded durations, pending ages, or manual-review volumes. Frequent fallback activation indicates the primary dependency is failing its SLO even while endpoints still respond.

### 14.3. RTO/RPO and Reconciliation

Measure RTO until business capabilities stabilize, not merely when the first fallback responds. RPO must account for accepted commands/events, committed side effects, and potential loss of temporary data. When fallback queues accept commands, queue durability and user ACK timing govern the recovery point.

## 15. Practical Example: Inventory Service Failure

A storefront calls the inventory service to display stock and create reservations. Caches refresh every 30 seconds. When inventory times out, fallback reads the cache.

### 15.1. Contract

- Cache may display estimated stock for up to 2 minutes.
- Cache must never confirm reservations.
- Reservations must execute atomically at the inventory authority or durable reservation service.
- If reservations cannot be confirmed, orders transition to `PENDING_INVENTORY`.
- Never confirm `ORDER_CONFIRMED` without a reservation ID.

### 15.2. Fault Scenarios

1. Inventory timeout when cache is 10 seconds old.
2. Inventory timeout when cache is 90 seconds old.
3. Cache exceeding the 2-minute freshness budget.
4. Two customers concurrently ordering the last remaining unit.
5. Cache shows 1 unit while primary dropped to 0 before the outage.
6. Inventory recovers while orders sit pending.

### 15.3. Assertions

- Fresh caches display estimated counts and provenance.
- No reservations are confirmed from stale cache data.
- Zero negative inventory or duplicate reservations occur.
- Pending orders hold operation IDs and queryable status.
- Post-recovery, pending orders process per ordering/policy and confirm only upon securing reservations.
- SLIs separate read availability from reservation success.

## 16. Practical Example: Authorization Service Failure

An API checks entitlements before letting users read or modify resources. The authorization service stops responding temporarily.

### 16.1. Policy

With a valid signed policy snapshot, matching policy version, tenant scope, and active TTL, the system may use the snapshot for an approved set of actions. If the snapshot is expired, signature fails, principal/tenant mismatches, or sensitive actions fall outside policy, fail closed.

### 16.2. Test Scenarios

- User authorized in snapshot within valid policy TTL.
- User recently revoked while cache remains uninvalidated.
- Snapshot belongs to a different tenant.
- Policy version incompatible with application version.
- Authorization service returns a genuine 403.
- Authorization service times out.
- Dependency recovers while the snapshot is active.

### 16.3. Assertions

- Genuine 403s are never turned into allows via fallback.
- Snapshots apply strictly within permitted scope/TTL.
- Revoked privileges do not exceed maximum revocation propagation budgets.
- Every fallback decision carries audit/provenance records.
- Zero cross-tenant data exposure occurs.
- When snapshots are invalid, APIs reject controllably without hanging requests indefinitely.

## 17. Practical Example: Payment Provider Timeout After Processing

A payment provider receives and executes a capture request, yet the response back to the service drops. If the service falls back by reporting failure and letting clients create a new operation, double captures occur.

Safe workflow:

1. Generate a stable operation ID/idempotency key for the payment attempt.
2. Send the capture request with the key.
3. On timeout, mark outcome `UNKNOWN`—never conclude failed.
4. Query provider by key/reference or retry using the same key per contract.
5. Transition to `CAPTURED` only upon provider evidence.
6. Transition to `FAILED` only when the provider confirms final failure.
7. Reconcile overdue pending operations and alert.

Assertions:

- Never produce two captures for one operation.
- Amount/currency/customer references match the manifest.
- Timeouts are never interpreted as rollbacks.
- Clients can query pending state.
- Fallbacks never emit `PaymentSucceeded` prior to verification.

## 18. Combining Fallbacks with Failover and Dependency Recovery

Fallbacks and failover can happen together—for example, reading caches during database failover; once the new primary rises, data may lag. Verify:

- Primary/replica roles and fencing.
- Replication lag/watermarks.
- Cache invalidation and versioning.
- Pending writes and operation reconciliation.
- Read-your-writes and monotonic reads.
- Circuit breaker half-open states and traffic ramp-up.
- Retries/backoff avoiding recovery storms.

Never shift traffic/writes solely because a primary endpoint returns health 200. Verify roles, consistency, and capacity before ramping traffic.

## 19. Comprehensive Test Matrix

| Scenario | Expected Fallback | Invariant/Oracle |
|---|---|---|
| Primary timeout, fresh cache | Read-only cached result | Tenant, version, freshness accurate |
| Primary timeout, stale cache | Pending/deny | Over-budget data never used for decisions |
| Authorization timeout | Valid signed snapshot or deny | No access granted outside scope/TTL |
| Authorization 403 | Preserve denial | Never fail-open on business errors |
| Inventory timeout | Estimated display/pending reservation | No overselling; atomic reservations |
| Pricing timeout | Versioned/expiry-checked quote or pending | Currency, tax, effective time accurate |
| Payment unknown | Pending + idempotent query/retry | No duplicate captures |
| Replica lag | Route/deny per consistency policy | No stale reads when read-your-writes required |
| Queue fallback | Durable accepted/pending | Never report completed before side effects |
| Queue full | Backpressure/reject | Never ACK undurably persisted commands |
| Cache stampede | Single-flight/rate limit | Dependency source protected from overload |
| Primary recovery | Gradual traffic return | No version regression; reconciliation complete |
| Dependency flapping | Hysteresis/circuit breaker | No infinite mode oscillation |
| Fallback duration exceeded | Fail closed/escalate | Never serve stale data indefinitely |

## 20. Common Mistakes

- **Falling back on every exception:** hides configuration, authorization, and data-corruption bugs.
- **Optimistic defaults:** defaulting to authorized, unlimited, or in-stock violates invariants.
- **No freshness budgets:** stale data gets served indefinitely.
- **Cache keys missing tenant/permission:** leaks data across users.
- **Using healthy-but-lagging replicas:** serves stale data or writes to wrong roles.
- **Reporting completed on enqueue:** misleads users about business state.
- **Retrying unknown payments as new operations:** creates duplicate side effects.
- **Uncapped fallback capacity:** caches/replicas/queues saturate under fallback load.
- **Unbounded degraded durations:** systems linger degraded too long.
- **Switching back to primary prematurely:** primary lacks capacity or synced state.
- **Dual-writing primary and fallback:** creates split-brain or conflicts.
- **Missing provenance observability:** operators cannot tell where results originated.
- **Measuring only HTTP success:** overlooks business correctness and user journeys.
- **Skipping reconciliation of pending work:** commands get stuck or double-processed after recovery.
- **Not testing revocation/expiry:** fallbacks honor expired permissions or policies.

## 21. Fallback Testing Procedure

1. **Identify capabilities and dependencies:** which services depend on what, read/write types, and failure boundaries.
2. **Enumerate business invariants:** authorization, consistency, uniqueness, ordering, freshness, and state transitions.
3. **Author the fallback contract:** triggers, exclusions, sources, freshness, scopes, duration, exit conditions.
4. **Select independent oracles:** sources of truth, operation manifests, audits, versions, and side-effect states.
5. **Measure baselines:** SLIs/SLOs, dependency latencies, cache/replica versions, capacity, and pending work.
6. **Select fault profiles:** timeouts, 5xx, stale data, overload, unknown outcomes, or flapping.
7. **Inject controlled faults:** scopes/run IDs, timeouts, kill switches, and cleanup.
8. **Verify fallback triggers:** only permitted errors trigger fallbacks; excluded errors remain unchanged.
9. **Verify business outcomes:** invariants, authorization, freshness, versions, idempotency, and side effects.
10. **Measure degraded mode:** activation rates, success/correctness, stale rates, pending ages, and capacity.
11. **Restore primary:** validate readiness/roles/lag, reconcile pending work, ramp traffic, and verify stability windows.
12. **Clean up and report:** clear faults, buffers/fixtures, reconcile data, and archive evidence.

Overall flow:

```mermaid
flowchart TD
    A[Define capability and invariants] --> B[Fallback contract and oracle]
    B --> C[Baseline dependency/data/SLI]
    C --> D[Inject dependency fault]
    D --> E{Is error eligible for fallback?}
    E -->|No| F[Preserve denial/error or pending]
    E -->|Yes| G[Select fallback with freshness/scope]
    G --> H[Verify business invariants and side effects]
    F --> I[Reconcile and measure results]
    H --> I
    I --> J[Dependency recovers]
    J --> K[Validate primary and reconcile pending]
    K --> L[Gradual traffic return and stability window]
    L --> M[Cleanup and report]
```

## 22. Evidence and Reporting

A reviewable report must retain:

- Service/build, dependency/version/region/role, and fallback implementation.
- Fallback contract: triggers, exclusions, sources, freshness, scopes, and maximum durations.
- Business invariants and expected-result matrices.
- Principal/tenant/action contexts used in tests.
- Cache/replica/policy versions, source timestamps, watermarks, and ages.
- Fault IDs, run IDs, fault profiles, start/end timestamps, and blast radius.
- Primary/fallback decisions, provenance, and circuit breaker states.
- Response statuses, capability modes, pending/completed semantics.
- Side-effect manifests, operation IDs, idempotency keys, and reconciliation results.
- Invariant violations, stale responses, duplicates, missing items, mismatches, and unresolved items.
- SLIs/SLOs, latencies, fallback activation, capacity, queue ages, and RTO/RPO.
- Recovery timelines, traffic ramps, stability windows, and cleanup outcomes.
- Logs, metrics, traces, query versions, and timestamp/telemetry limitations.

Clearly distinguish `observed`, `derived`, and `estimated` findings. A response returned from cache is observed; data age computed from timestamps is derived; the exact instant an external API committed side effects may be estimated if independent records are unavailable. Never use fallback logs as the sole evidence of fallback correctness.

## 23. Completion Criteria

A fallback test passes when:

- Fallbacks trigger strictly on defined error classes; authorization/validation/data-corruption errors are never masked.
- Business invariants hold across all completed operations.
- Caches/replicas preserve provenance, versions, and freshness within budget.
- Tenant/principal scopes and permissions remain intact.
- Zero duplicate side effects or misinterpreted unknown outcomes occur.
- Queues/buffers confirm acceptance only upon durable persistence; never report completed prematurely.
- Degraded modes enforce capacity, duration, and exit conditions.
- Circuit breakers/retries/bulkheads avoid amplification or overload.
- Upon primary recovery, roles/consistency/capacity are verified before ramping traffic.
- Pending work reconciles without data loss, duplication, or state regressions.
- Availability SLIs are evaluated alongside correctness, freshness, and RTO/RPO.
- Evidence suffices to reproduce faults and prove invariants.
- Test faults, fixtures, and degraded modes are cleaned up; the environment returns to baseline.

Never conclude a fallback is safe merely because responses return success. Prove appropriate data sources, matching tenants and versions, active freshness budgets, authorized decisions, non-duplicated side effects, and invariant-compliant final state. If mandatory conditions cannot be verified, fallbacks must hold pending or fail closed per policy. When dependencies recover, return to primary only after verifying consistency, reconciling pending work, and controllably ramping traffic.

Verifying that fallbacks preserve business rules lets systems retain partial capabilities during outages without sacrificing correctness. Combining fallback contracts, invariant oracles, fault injection, provenance, freshness budgets, idempotency, and recovery reconciliation reveals whether degraded modes are truly safe and reliable—or merely returning faster responses while introducing subtle business defects.
