# Prioritizing Essential Functions When a Dependency Fails

## Objective

A service rarely operates independently. A user journey may pass through an identity provider, database, cache, message broker, payment gateway, search service, and multiple internal APIs. When one dependency is slow or unavailable, if all functions continue waiting on that dependency, a small fault can cascade into a wide outage. If the entire service is shut down immediately, functions that could still operate safely are lost as well.

Graceful degradation is how a service continues providing essential value within safe limits when a dependency fails. This requires determining beforehand which functions are most critical, which can be deferred or temporarily suspended, which data is permitted to be stale, which operations must be rejected to protect correctness, and how to return to normal operation when the dependency recovers.

This lesson belongs to the **Graceful Degradation** chapter of the **VALIDATION_TESTING_TYPE_RELIABILITY_TEST** module. It guides how to map functions and dependencies, classify criticality levels, design degraded modes, choose fail-open/fail-closed by risk, apply timeouts/circuit breakers/bulkheads/load shedding, control caches and queues, protect data invariants, and test recovery. The objective is to prove the system can still perform critical functions under defined fault conditions while neither producing corrupt data nor overloading the dependency further.

## 1. Why Prioritize Essential Functions?

When a dependency fails, not all functions hold equal value, nor do all functions need that dependency to complete.

For example, an online store can:
- Display the catalog from cache when the search service temporarily stops.
- Allow viewing orders from recently stored data.
- Pause personalized product recommendations.
- Limit order creation if the inventory service cannot confirm stock.
- Reject payment if the payment provider cannot determine transaction status.
- Continue accepting support requests into a queue if queue capacity remains and the contract allows deferred processing.

Without a priority order, less important requests can consume connections, threads, CPU, and quotas needed for core operations. If fallbacks are too broad, a service might return success for an unexecuted operation or rely on stale data to produce incorrect side effects.

### Goals of Degraded Mode

- Keep core functions operating if sufficient data and safe conditions remain.
- Limit the blast radius of a failing dependency.
- Explicitly reject operations whose correctness cannot be guaranteed.
- Maintain observability of the degraded state.
- Protect resources of both the service and its dependencies.
- Prevent retry storms and unbounded queue growth.
- Recover gradually when the dependency recovers.
- Never lose or duplicate business effects.

Degraded mode must be a pre-designed and pre-tested behavior. Individual endpoints should not invent ad-hoc fallbacks when faults occur.

## 2. Mapping Journeys, Functions, and Dependencies

Start from business journeys rather than a list of services. For each journey, break down the steps and mandatory dependencies.

Example of reading order details:

~~~text
Client
  |
  v
Order API
  |------> Identity provider
  |------> Order database
  |------> Cache
  |------> Search/index service (optional)
  |
  v
Response
~~~

If the search service only powers advanced filters, the system can still return order information from the database and hide those filters. If the identity provider cannot verify identity, the system must never automatically bypass authentication just to preserve availability.

### What a Dependency Map Must Record

- Dependency name and owner.
- Which functions call the dependency.
- Whether the dependency is on the critical path or merely supporting.
- Protocol and timeout.
- Data criticality.
- How faults and health status are detected.
- Whether cache, replica, queue, or fallback exists.
- Quotas, concurrency, and resource limits.
- Behavior on timeout, auth failure, data error, or ambiguous response.
- Recovery conditions and re-verification methods.

A dependency may be essential for one function yet optional for another. Do not assign a single criticality level to an entire service when individual journeys have different requirements.

## 3. Classifying Functions by Criticality

One practical approach is dividing functions into priority tiers. Tier names may vary by organization, but their meaning and ordering must be clear.

| Tier | Meaning | Behavior when dependency fails |
|---|---|---|
| P0 – Safety and correctness | Authentication, access permissions, integrity, preventing bad transactions | Keep controls intact; reject if unable to guarantee |
| P1 – Core business functions | Operations delivering primary user value | Prioritize resources and healthy dependencies |
| P2 – Supporting functions | Advanced search, extended history, secondary reports | Can use stale data, throttle, or temporarily suspend |
| P3 – Non-essential utilities | Recommendations, animations, enrichment, secondary telemetry | Can turn off or defer first |
| Background | Batch jobs, sync, re-indexing | Can slow down or pause in a controlled manner |

P0 does not mean serving at all costs. A safety control or invariant may force the system to reject an operation. For example, when access permissions cannot be verified, failing closed can be the right behavior.

### Classification Criteria

Evaluate each function by:
- Impact if unavailable.
- Impact if returning stale data or uncertain results.
- How mandatory the dependency is.
- Whether it can be delayed or retried.
- Whether compensation is possible if a step has already executed.
- Number of affected users and tenants.
- Legal, financial, or security obligations.
- Relevant RTO/RPO and SLOs.

Do not prioritize purely by request volume. A rarely used operation that writes to a ledger or checks permissions can be far more critical than a heavily called feature.

## 4. Writing a Degraded-Mode Contract for Each Function

Each function needs a contract describing normal behavior and behavior when dependencies degrade.

The contract should state:
- Which dependencies can fail.
- Which conditions trigger degraded mode.
- Which functions continue, degrade in quality, defer, or reject.
- Where fallback data comes from and maximum staleness.
- How the response indicates degradation.
- Whether temporary writes are permitted.
- Which operations must not auto-retry.
- How pending/unresolved states are tracked.
- Conditions to exit degraded mode.
- Owner and runbook.

### Contract Examples

| Function | Failing dependency | Permitted behavior | Prohibited behavior |
|---|---|---|---|
| View catalog | Search | Use catalog cache and omit advanced filters | Claim latest search results when index is unavailable |
| View orders | Recommendation | Omit recommendation section | Block the entire order page |
| Place order | Inventory | Can save draft; confirm only when reservation is verified | Report order confirmed when stock has not been reserved |
| Payment | Payment provider | Query status or mark pending | Blindly retry when previous outcome is unknown |
| Login | Identity provider | Use valid sessions per defined policy | Bypass permission checks for new requests |
| Send notification | Notification provider | Write to outbox/queue if capacity remains | Report sent successfully when provider has not received it |

The contract must distinguish `accepted`, `pending`, `committed`, and `completed`. A request accepted into a queue does not mean the work is finished.

## 5. Identifying the Critical Path and Optional Dependencies

A journey may have multiple parallel branches. Only dependencies required to produce the final outcome lie on the critical path.

Example order creation:
- Identity: mandatory to identify user and permissions.
- Order database: mandatory to persist the order.
- Inventory: mandatory to confirm reservation per contract.
- Payment: mandatory if the order requires immediate payment.
- Recommendation: optional.
- Email notification: can be asynchronous.
- Analytics: can be processed later.

When recommendations fail, they must not block order creation. When inventory fails and stock cannot be confirmed, a draft may be saved, but the order must not move to confirmed status if invariants require reservation.

### Dependency Criticality Matrix

| Dependency | Journey | Criticality | Degraded behavior |
|---|---|---|---|
| Identity | Login, update account | Mandatory | Keep authenticated sessions within policy limits; block operations needing fresh verification |
| Order DB | Create/read order | Mandatory | Read replica/cache if contract allows; do not confirm uncommitted writes |
| Search | Search/filter | Supporting | Use stale index/cache or disable advanced features |
| Payment | Checkout | Mandatory for payment commit | Pending/unknown, idempotent status lookup; no blind retries |
| Notification | Post-order notification | Async supporting | Bounded outbox and retries |
| Analytics | Dashboard/report | Not immediately essential | Pause ingestion or reduce freshness |

## 6. Choosing Fail-Open vs. Fail-Closed by Risk Type

Fail-open allows part of a function to continue when a dependency or supporting control fails. Fail-closed rejects an operation if required conditions cannot be verified.

There is no universal choice for every dependency. Decisions must weigh the consequences of allowing versus rejecting.

### When Fail-Open May Be Appropriate

- Recommendations or personalization are unavailable.
- An enrichment field does not affect core decisions.
- The analytics pipeline is slow.
- A cache miss can fall through to an authoritative data source.
- A display function can use stale data within clear boundaries.

### When Fail-Closed Is Typically Required

- Unable to verify permissions or identity for a sensitive operation.
- Unable to guarantee transaction or ledger correctness.
- Unable to confirm reservation when the business prohibits overselling.
- Unable to determine whether payment has already been executed.
- Unable to verify invariants before commit.
- Unable to ensure writes are durably persisted per contract.

### Decision Table

| Question | If yes | Handling approach |
|---|---|---|
| Does the fallback preserve invariants? | Yes | Can continue within fallback scope |
| Can stale data cause wrong decisions? | Yes | Limit staleness or reject |
| Could side effects duplicate? | Yes | Idempotency/status lookup before retry |
| Are access permissions unverifiable? | Yes | Fail-closed |
| Can the function be deferred without data loss? | Yes | Bounded queue/outbox |
| Does the fallback increase load on the failing dependency? | Yes | Do not blindly shift traffic; throttle or shed load |

Fail-open does not mean bypassing all controls. Nor does fail-closed mean shutting down the entire service. A specific operation can be rejected while other functions continue.

## 7. Designing Fallbacks and Stale Data Policies

A fallback is an alternative path when the primary dependency is unavailable. A fallback may be a cache, replica, snapshot data, reduced functionality, queue, or handleable error response.

### Cache Fallback

Define:
- TTL and maximum staleness.
- Whether cache refreshes while the dependency is failing.
- Whether stale data displays a timestamp or status indicator.
- Which fields are never allowed to be stale.
- What happens on a cache miss.
- Whether cache can cause a stampede when the dependency recovers.

For example, the catalog may tolerate a few minutes of staleness, whereas inventory status or access permissions typically require fresher data. Do not use stale cache for decisions with side effects unless the contract allows it.

### Read Replica Fallback

Replicas can continue serving reads but incur replication lag. Need to:
- Measure lag and watermarks.
- Bound staleness per query.
- Distinguish read-after-write from eventual reads.
- Avoid using stale data to overwrite newer versions.
- Return degraded status if freshness targets are exceeded.

### Static/Default Fallback

Default values are only appropriate when semantics are safe. Do not use defaults as fabricated business values. For instance, if shipping cost cannot be fetched, do not silently use `0`; hide the quote or return a temporarily unavailable status.

## 8. Timeouts, Retries, and Circuit Breakers

Timeouts limit how long a request waits on a dependency. Retries can overcome transient errors, but unbounded retries overload a failing dependency further. Circuit breakers stop calling a dependency when error or timeout rates exceed thresholds.

### Timeout

- Set journey deadlines and allocate time budgets to each dependency.
- Timeouts must be smaller than the overall request deadline.
- Avoid independent retry/timeout layers whose combined time exceeds SLA.
- Clearly note that a timeout does not determine outcome if the operation may have committed.

### Retry

- Retry only errors likely to be transient.
- Use exponential backoff and jitter.
- Maintain a retry budget or attempt limit.
- Use idempotency keys for side effects.
- Do not retry when transaction status is unknown without looking it up first.
- Avoid concurrent retries across multiple layers.

### Circuit Breaker

Common states include:
- Closed: allow requests through and monitor results.
- Open: fail fast or route to fallback.
- Half-open: allow a limited number of probes to test recovery.

A circuit breaker needs:
- Error/timeout thresholds.
- Rolling window.
- Open duration.
- Probe concurrency.
- Reset behavior.
- Metrics and alerts.
- Fallback policy when open.

Do not set thresholds so sensitive that the breaker flaps; nor leave it open too long after the dependency recovers. Test both real failures and successful probes.

## 9. Bulkheads and Resource Limits

Bulkheads isolate resources so one dependency or request group cannot exhaust the entire capacity of a service.

Isolate by:
- Connection pools per dependency.
- Thread pools or worker pools per function.
- Semaphores/concurrency limits.
- Dedicated queues for background tasks.
- CPU/memory quotas.
- Tenant-level quotas.
- Priority queues or reserved capacity for core functions.

For example, a slow search service should not exhaust the entire thread pool and prevent order lookup from running.

### Designing Limits

- Determine total capacity and capacity reserved for P0/P1.
- Limit concurrent calls per dependency.
- Set queue capacity and maximum wait time.
- Reject early when thresholds are exceeded.
- Monitor saturation, queue age, and rejections.
- Verify limits do not starve low-priority functions indefinitely if they still have deadlines.

Reserved capacity must be based on actual workloads and resources. Do not set total quotas exceeding backend capacity or create multiple pools whose combined connections overload the database.

## 10. Load Shedding and Traffic Prioritization

When a service nears overload, load shedding proactively rejects or defers less important work to protect essential functions.

### Available Policies

- Reject P3 before P2.
- Reduce refresh or recommendation frequency.
- Throttle requests per tenant.
- Reduce concurrency to failing dependencies.
- Pause batch and background processing.
- Return 429/503 with appropriate retry guidance.
- Keep reserved capacity for core operations.
- Apply admission control based on queue age or saturation.

### Do Not Rely Only on HTTP Status

A rejected request can be proper load-shedding behavior. Distinguish:
- Rejected before acceptance.
- Accepted for asynchronous processing.
- Pending.
- Committed.
- Completed.
- Failed/compensated.
- Unresolved.

Do not report success for work that was merely accepted. Do not immediately retry a 429/503 response unless the retry policy includes backoff/jitter and a retry budget.

## 11. Bounded Queues and Asynchronous Processing

Queues can decouple producers from slow dependencies, but queues do not create infinite capacity. During prolonged dependency failures, growing backlogs can exhaust disk, memory, or retention.

Set:
- Maximum queue depth/bytes.
- Maximum oldest age.
- Message TTL.
- Producer admission policy.
- Consumer concurrency cap.
- Retry/backoff.
- Dead-letter policy.
- Priority or class of service.
- Backlog drain target.
- How accepted messages are reconciled against business effects.

### When the Queue Nears Full

- Reject new non-essential work.
- Reserve capacity for high-priority operations if the contract permits.
- Do not ACK before business effects are durable.
- Route poison messages per policy.
- Communicate pending status clearly.
- Never silently drop messages.
- Track goodput and oldest age.

If a producer receives `202 Accepted`, the contract must make clear the work is pending and how to query status. Do not interpret 202 as a final outcome.

## 12. Protecting Data Integrity in Degraded Mode

Degradation must not turn into corrupt data. When a dependency cannot provide required data or confirmations, the system must preserve invariants.

### Principles

- Do not confirm transactions before committing per contract.
- Use idempotency keys for retries with side effects.
- Use outbox/inbox patterns when coordinating database and messaging.
- Mark `pending`/`unknown` states instead of guessing outcomes.
- Never overwrite newer data with stale data.
- Use versions/conditional updates for concurrent writes.
- Reconcile after dependency recovery.
- Maintain audit trails for compensation and correction.

### Payment Provider Timeout Example

A caller sends a payment request. The provider may have charged the card, yet the response timed out. If the service retries with a new request, it might charge twice.

Safe behavior:
1. Send payment with a stable idempotency key.
2. On timeout, mark outcome as unknown.
3. Query the provider by key/reference.
4. If already succeeded, save the result and continue the workflow.
5. If not executed and provider confirms, retry per policy.
6. If still undetermined, keep `pending`/`unresolved` and reconcile.
7. Only communicate final status with evidence.

Never use a "default payment succeeded" fallback to preserve conversion rates.

## 13. Recovery When a Dependency Returns

A dependency returning success again is not necessarily ready for full traffic. There may still be replication lag, queue backlogs, cold caches, rate limits, or unstable circuit breaker states.

### Recovery Sequence

1. Confirm health using safe probes.
2. Verify the dependency has capacity and consistent data.
3. Transition the circuit breaker to half-open.
4. Send a limited number of probes.
5. Ramp traffic in steps.
6. Monitor latency, error rate, saturation, and retries.
7. Drain backlog under a concurrency cap.
8. Run reconciliation for pending/unresolved operations.
9. Refresh caches in a controlled manner to avoid stampedes.
10. Exit degraded mode only when SLIs remain stable over a settling window.

### Do Not Recover Too Fast

If all clients retry simultaneously as soon as a dependency recovers, a retry storm can knock it back down. Use jitter, ramp-up, and admission control. If the dependency has rate limits, respect quotas and `Retry-After`.

### Exit Criteria for Degraded Mode

- Probes pass per policy.
- Dependency health is stable.
- Latency and error rates are below thresholds.
- Replication lag/freshness is within bounds.
- Queue backlog decreases per target.
- No unresolved operations exceed deadlines.
- Invariants and reconciliation pass.
- Circuit breakers are not flapping.
- Owner or automation confirms state transition.

## 14. Designing a Dependency Failure Matrix

Each dependency must be tested across multiple failure modes, not just a single complete disconnect.

| Failure mode | Example | Behavior to verify |
|---|---|---|
| Timeout | Dependency misses deadline | Fallback or clear rejection, no unbounded resource holding |
| 5xx | Dependency returns server errors | Bounded retries, breaker operates |
| 429/throttling | Quota exceeded | Respect `Retry-After`, slow down |
| Network partition | Unable to connect | No retry storm or duplicate side effects |
| High latency | Tail latency spikes | Bulkheads protect other functions |
| Partial response | Missing fields or incomplete data | Proper validation and fallback |
| Stale data | Slow replica/cache | Freshness guard prevents wrong decisions |
| Auth failure | Expired credentials | Do not fail-open for sensitive functions |
| Capacity exhaustion | Full pools/queues | Priority-based load shedding |
| Recovery flapping | Dependency oscillates up/down | Probes and breakers stay stable |
| Data corruption | Syntactically valid but wrong response | Invariants and reconciliation detect it |

For each scenario, document:
- Dependency and fault scope.
- Affected journey/function.
- Priority class.
- Expected degraded behavior.
- SLIs and invariants.
- Stop condition.
- Recovery procedure.
- Evidence to collect.

## 15. Sample Test Case: Search Fails While Checkout Continues

**ID:** DEG-ESSENTIAL-SEARCH-01

**Objective:** verify that search failure does not disrupt checkout and does not cause the service to use stale data for inventory decisions.

**Preconditions:**
- Search is a supporting dependency, not on the checkout critical path.
- Inventory and order services have separate contracts.
- Synthetic catalog, accounts, and orders exist.
- Ability to inject timeouts/5xx into search.
- Per-journey and per-dependency metrics exist.
- Stop conditions and kill switches exist.

**Execution:**
1. Run baseline for search, product detail, and checkout.
2. Inject controlled timeouts or 5xx on search.
3. Continue sending search requests and checkout journeys.
4. Verify search switches to cache/fallback or returns a search-feature error.
5. Verify checkout does not wait on search and still executes mandatory inventory/order checks.
6. Monitor connection/thread pools to ensure search does not exhaust checkout capacity.
7. Restore the search dependency.
8. Transition breaker to half-open and ramp traffic gradually.
9. Verify cache refresh does not cause a stampede.
10. Reconcile orders and final states.

**Pass criteria:**
- Checkout journey meets defined SLO or degraded target.
- Search is marked degraded and does not falsely claim latest results.
- No order confirmed when inventory is unverified.
- No duplicate side effects.
- Search failure does not exhaust shared pools.
- Dependency recovery does not cause a retry storm.
- SLIs, breaker transitions, and evidence are traceable.

## 16. Measuring Degraded Mode

It is necessary to know which functions are degraded, which dependency caused it, and what quality users are receiving.

### SLIs and Metrics

- Journey success by priority class.
- Request rejection/shedding rate.
- Fallback activation rate.
- Cache hits and stale age.
- Dependency timeouts/5xx/429.
- Circuit breaker state and transitions.
- Bulkhead saturation and queue wait.
- Retry amplification.
- Queue depth and oldest age.
- Verified goodput.
- Pending/unresolved operations.
- Data invariant violations.
- Recovery probe success and settling time.

Do not use high-cardinality resource IDs or transaction IDs as metric labels. Use logs/traces for correlation, and keep metric labels bounded to dependency, journey, operation class, region, and deployment cohort.

### Response States

Responses can carry:
- Normal: processed via normal path.
- Degraded: used fallback or omitted secondary feature.
- Pending: accepted but not yet completed.
- Rejected: rejected before accepting responsibility.
- Unavailable: no safe way to serve.
- Unknown: operation outcome not yet determined.

States need clear semantics in the API/event contract. Do not rely solely on an arbitrary header if clients do not know how to handle it.

## 17. Pass/Fail Criteria

| Area | Pass condition | Fail condition |
|---|---|---|
| Priority | P0/P1 protected per contract | Secondary features consume core capacity |
| Fallback | Fallback matches semantics and stale limits | Returning stale data causes bad decisions |
| Security | Access controls remain enforced | Bypassing auth when dependency fails |
| Data correctness | Invariants and transaction semantics hold | False success, duplicates, or data loss |
| Isolation | Pools/workers/queues isolated | One dependency exhausts resources for entire service |
| Retry | Budget, backoff, and idempotency present | Retry storm or duplicate effects |
| Load shedding | Clear rejection by priority | Silent drops or accepting beyond capacity |
| Recovery | Controlled ramp-up and backlog drain | Dependency re-overloaded upon recovery |
| Observability | Degraded state and dependency cause traceable | Unknown which functions are degraded |
| SLO/RTO | Degraded/recovery targets met | Critical journey breaches thresholds without clear status |

Intentional rejection of a function can be correct behavior if the dependency does not allow safe processing. A fallback returning stale data can pass if it falls within the freshness contract. The deciding factor is whether behavior conforms to contract and violates no invariants.

## 18. Common Mistakes

**Shutting down the entire service when one dependency fails.** Independent functions can still operate. Classify the critical path.

**Failing open for every dependency.** Can bypass authentication or confirm bad transactions. Choose policies by consequence.

**Using stale cache for write-decision data.** Can oversell or overwrite newer state. Enforce freshness guards.

**Unbounded retries.** Overloads the failing dependency even further. Use backoff, jitter, and retry budgets.

**Sharing one connection pool across all functions.** Slow search can block checkout. Isolate with bulkheads.

**Unbounded queues.** Backlogs can exhaust disk/memory. Set capacity, TTL, and admission policies.

**Reporting accepted as completed.** Users think a transaction finished when it merely entered a queue. Separate pending from committed.

**Closing the circuit breaker after one successful probe.** The dependency may not have full capacity yet. Use half-open and ramp-up.

**Restoring all traffic at once.** Can create retry storms or cache stampedes. Ramp gradually according to capacity.

**Not reconciling unknown operations.** Timeouts may have caused side effects. Query by idempotency key.

**Monitoring only dependency health.** A dependency can return 200 with corrupt or overly stale data. Check correctness and freshness.

**Not defining degraded-mode exit conditions.** A service can stay degraded too long or oscillate continuously. Define recovery gates and settling windows.

## 19. Checklist for Prioritizing Essential Functions on Dependency Failure

### Design

- [ ] Journeys and critical paths are documented.
- [ ] Dependency map has owners, timeouts, quotas, and failure modes.
- [ ] Functions are classified by criticality tier.
- [ ] Degraded-mode contracts specify behavior per dependency.
- [ ] Fail-open/fail-closed chosen according to risk.
- [ ] Caches/replicas have freshness limits.
- [ ] Timeouts, retries, circuit breakers, and bulkheads have policies.
- [ ] Queues have capacity, TTL, and admission control.
- [ ] Idempotency and reconciliation protect side effects.
- [ ] Security and data invariants are never bypassed.

### Testing

- [ ] Timeouts, 5xx, 429, partitions, and high latency tested.
- [ ] Partial responses, stale data, and auth failures tested.
- [ ] Queue/pool exhaustion and load shedding tested.
- [ ] Failing dependencies do not exhaust capacity of core functions.
- [ ] Fallbacks do not produce false success or bad data.
- [ ] Retries do not create duplicates or retry storms.
- [ ] Circuit breaker open/half-open/closed states verified.
- [ ] Dependency flapping and recovery ramp-up tested.
- [ ] Pending/unresolved operations reconciled.
- [ ] SLIs and business journeys measured in degraded mode.

### Recovery and Evidence

- [ ] Recovery probes have thresholds and bounded concurrency.
- [ ] Traffic ramps gradually according to capacity.
- [ ] Cache refreshes do not cause stampedes.
- [ ] Queue backlog drains per goodput and deadline targets.
- [ ] Circuit breakers exit degraded mode stably.
- [ ] Invariants and side effects reconciled.
- [ ] Evidence includes Experiment ID, Run ID, Fault ID, and dependency versions.
- [ ] Owner, stop conditions, and rollback/kill switches recorded.
- [ ] Targets, actuals, gaps, and limitations reported.

Prioritizing essential functions when a dependency fails enables a system to preserve its most critical value while still protecting correctness. When critical paths are mapped, degraded behaviors are specified per function, resources are isolated, retries and load shedding are bounded, and recovery is verified via probes, ramp-up, and reconciliation, teams can prove that dependency faults do not have to turn into system-wide outages or corrupt data.
