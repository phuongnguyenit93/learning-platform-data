# Distinguishing Degraded Service from Complete Service Outage

When a dependency fails or the system is overloaded, a service may still be able to perform part of its work. For example, a product page may still display cached data even though live search is failing; users may still view orders even though they cannot pay yet; or an API may still accept requests and queue them while background processing is temporarily slow. These are forms of degraded service. They differ from a complete service outage, where users cannot complete any essential function within the committed scope.

Distinguishing between these two states is central to reliability testing. A service returning HTTP 200 is not necessarily serving properly: the response may lack critical data, contain overly stale data, fail to persist a write operation, or leave a business flow stuck. Conversely, an endpoint returning an error may only indicate that a secondary feature is temporarily suspended while core user journeys continue to work. Evaluation must be done from the perspective of users and business outcomes, not just process status or HTTP codes.

This lesson explains how to identify core functions, describe service levels, design controlled degradation mechanisms, and test the boundary between degraded service and outage. The goal is to prove that the system maintains critical capabilities within safe limits, communicates status accurately to users, and recovers fully once the fault condition is removed.

## 1. Distinguishing Three Concepts: Healthy, Degraded, and Outage

**Normal service** means that journeys and functions within the committed scope meet the defined SLI/SLO criteria.

**Degraded service** means that one or more functions are limited, slow, deferred, or replaced with a fallback, while at least a core set of functions still completes according to contract. The degradation level must be clearly specified: which functions remain active, which are restricted, how stale data can be, which operations are rejected, and what the recovery conditions are.

**Service outage** means that one or more essential journeys cannot complete according to the committed criteria. An outage may affect the entire system or only a specific function, tenant, region, user group, or dependency. Therefore, it is necessary to distinguish a total outage from a partial outage.

| State | User-observed behavior | How to evaluate |
|---|---|---|
| Normal | Core and supporting functions meet commitments | SLIs/SLOs within thresholds |
| Controlled degradation | Some secondary features are turned off, data may be stale within limits, or operations switch to asynchronous processing; core functions remain accurate | Core function SLIs are met; degradation level is disclosed and bounded |
| Partial outage | One journey or user segment cannot complete | SLIs for the affected journey fail |
| Total outage | No essential journey can complete within the service scope | SLIs for core journeys fail |

These states must not be determined by a single health check alone. A process may be alive while all write operations fail. An API gateway may respond normally while downstream services cannot process requests. Search may fail while users can still browse and buy products through preloaded catalogs. End-to-end business flows must be tested to know what the service is actually delivering.

## 2. Starting from Journeys and Essential Functions

Before designing degradation, list user journeys and determine the criticality of each journey. Classification should be based on service objectives, business impact, data obligations, and user expectations.

Example for an e-commerce platform:

| Journey | Criticality | Minimum outcome to maintain |
|---|---|---|
| Login and authentication | Core | Verify identity and access permissions accurately |
| View product information | Core | Display sufficiently fresh information with a clear source |
| Create order | Core | Do not create duplicate orders; confirm status accurately |
| Payment | Core | Do not report paid when the provider has not confirmed |
| Product recommendations | Supporting | Can be hidden or replaced with a popular items list |
| Advanced search | Important but has alternatives | Can fall back to basic search or catalog browsing |
| Marketing emails | Supporting | Can be queued for later delivery |
| Analytics dashboard | Supporting | Can update more slowly within disclosed limits |

Criticality is not a fixed property of a component. The same dependent service may be optional for the product viewing page yet essential for the checkout flow. It must be evaluated per journey and by the impact of missing results.

For each journey, document:

- Where the user starts and what outcome they need to achieve.
- Participating components and dependencies.
- Which outcomes are mandatory to count as success.
- Which steps can be skipped, delayed, or replaced.
- Which data is allowed to be stale and the data age limit.
- Which operations must not be confirmed as successful without proof.
- What feedback helps users understand whether they can continue, retry, or need to wait.

Do not call a flow operational if it only returns a UI page but cannot complete the action the user needs. For example, if the checkout screen loads but cannot verify inventory or save the order, the order-creation journey has not succeeded.

## 3. Defining Service Modes and Degradation Contracts

A useful model is to define service modes before writing tests. For example:

- **NORMAL:** all committed functions operate normally.
- **DEGRADED:** some secondary functions are disabled or replaced; core functions remain operational.
- **READ_ONLY:** reading sufficiently trustworthy data is allowed, while writes are rejected.
- **ASYNC_ACCEPTED:** work is accepted into a durable queue and a tracking ID is returned; completion is not yet declared.
- **LIMITED_CAPACITY:** rate or concurrency is limited to protect priority flows.
- **UNAVAILABLE:** core functions cannot be completed safely.
- **RECOVERING:** dependencies have returned, but the system is synchronizing data, warming caches, or ramping up traffic gradually.

Not every service needs all modes. Only create a mode when it has specific behavior and verifiable criteria. Each mode should specify:

1. Trigger conditions.
2. Retained functions.
3. Restricted or disabled functions.
4. How to respond to users and clients.
5. Data and consistency rules.
6. Mode exit conditions.
7. Metrics and events to prove the mode was activated.

For example, a degradation contract for viewing products may specify: when the search service is unavailable, the page uses the latest cache if data age is under 10 minutes; displays the last updated timestamp; disables search-dependent filters; and does not use that cache to confirm price or inventory before placing an order. This allows users to continue browsing content while critical decisions remain verified against an authoritative data source.

The degradation contract must be reflected in both the API and the UI. The API should return status, metadata, or error codes clear enough for clients to know whether the result is fallback data, a pending operation, or an unavailable feature. The UI must not present stale data as live data or report success for work that has only been accepted.

## 4. Choosing Which Functions to Retain and Which to Sacrifice

When resources or dependencies degrade, a system often must prioritize certain work. A criticality classification can be used:

- **Critical:** functions required to preserve data integrity, security, transactions, or core service objectives.
- **Important:** high-value functions that can be temporarily limited or substituted.
- **Optional:** functions that can be temporarily turned off without breaking core journeys.

Example:

| Component or feature | Priority | Possible degradation behavior |
|---|---|---|
| Authentication and permission checks | Critical | Fail closed if permissions cannot be verified |
| Transaction ledger writes | Critical | Reject writes if correctness cannot be guaranteed |
| Product page display | Important | Use cache within data age limits |
| Personalized recommendations | Optional | Turn off or use a default list |
| Analytics reports | Optional | Delay processing or reduce update frequency |
| Notification email sending | Important/Optional depending on business | Queue if a durable queue remains available |
| Advanced search | Important | Switch to basic search or catalog browsing |

Correctness, privacy, or access control must never be sacrificed to keep an availability metric looking good. For example, if the authentication service cannot verify permissions, returning sensitive data from a public cache is an unsafe degradation. For financial write operations, temporary rejection can be better than accepting a transaction whose outcome cannot be determined.

A good policy specifies the sacrifice order: disable optional features first, limit important work next, protect critical functions, and transition to unavailable if no safe execution path remains. Stop thresholds are required to prevent the system from continuing to serve in a way that produces incorrect data.

## 5. Common Graceful Degradation Mechanisms

### Feature Shedding

When an optional dependency fails, the system can disable the feature that depends on it. For example, omit personalized recommendations while still displaying the product catalog. Disabling a feature requires clear signaling and must not affect core functions.

### Age-Bounded Cache or Snapshot

Caching helps serve reads when the data source is temporarily unavailable. Define time-to-live (TTL), maximum age per data type, how stale data is marked, and conditions under which cache must not be used. Price, inventory, access permissions, and payment status may need to be verified against an authoritative source before confirming a transaction.

### Switching to Read-Only

When durable or consistent writes cannot be guaranteed, a service can allow reads and reject writes. Read-only mode is only useful if read data remains trustworthy and access permissions are still checked. The API must clearly distinguish transient errors from an intentional read-only state.

### Asynchronous Acceptance

If synchronous processing is slow but work can be stored safely, the service can write requests to a durable queue and return a tracking ID. The response must reflect an `ACCEPTED` or `PENDING` status; only when the worker completes should it transition to `COMPLETED`. Idempotency keys, queue limits, dead-letter handling, and backlog processing procedures are required.

### Load Limiting and Request Prioritization

Admission control, rate limiting, and quotas help preserve capacity for critical flows. Less important users, tenants, or transaction types can be throttled during overload. Policies must be fair, observable, and prevent one request group from consuming all resources.

### Reducing Detail or Freshness

Some results can be provided at lower precision or freshness, such as a dashboard updating every 5 minutes instead of near real time. Apply this only when the business permits and the UI clearly discloses the limitation. Do not apply it to data where small discrepancies cause major consequences.

### Controlled Fallback

A fallback may use default data, cache, an alternate provider, or a temporary response. Fallbacks must be tested as real execution paths: they can break, overload, or return wrong data. Never build a fallback that calls back into the failing dependency via another route.

## 6. When Does Degraded Service Still Count as Success?

The answer must come from each journey's contract and SLIs, not from reporting wishes. A journey can count as successful in degraded mode if the minimum outcome still meets the defined commitment. For example, a read page accepting data up to 5 minutes stale can succeed when cache age is 2 minutes. However, a money transfer transaction cannot be considered successful if the API only puts the request into a queue without committing the transaction per contract.

Outcomes should be distinguished as:

- **Completed:** work is finished with proof of outcome.
- **Accepted/Pending:** work is durably accepted but not yet finished.
- **Partially completed:** some steps succeeded while others are waiting or require compensation.
- **Rejected safely:** the request was rejected before causing irreversible side effects.
- **Failed:** work did not achieve the contractual outcome.
- **Unknown:** the outcome cannot be determined due to lost responses or lost observability.

Do not lump `Accepted` into `Completed` if the SLO measures completed transactions. Separate SLIs can exist for acceptance success rate and timely completion rate. This is especially important for asynchronous processing.

For example, an API submitting a report export request can return 202 and a job ID while the queue is healthy. That is a success of the acceptance step, not of report generation. Acceptance SLIs and completion SLIs should be measured separately, along with backlog age and job failure rate.

## 7. Measuring Degradation with Journey-Based SLIs/SLOs

An aggregate SLI can hide a partial outage. If 99% of endpoints respond while the critical payment endpoint fails completely, aggregate availability may look good even though a high-value journey is disrupted.

Build separate SLIs for each critical journey:

| Journey | Suitable SLI | Notes when degraded |
|---|---|---|
| View content | Ratio of requests returning valid content within latency and data age limits | Cache only counts as passing when data age is below threshold |
| Search | Ratio of queries returning valid results | Basic search can be an alternate mode if contract permits |
| Create order | Ratio of orders reaching committed state exactly once | `ACCEPTED` in queue does not equate to order created |
| Payment | Ratio of transactions with a clear and accurate confirmed outcome | `Unknown` requires reconciliation and is not counted as success |
| Send notification | Ratio of notifications accepted and completed within deadline | Separate acceptance SLI and delivery success SLI can be used |

For each SLI, document the denominator, scope, time window, how invalid requests are excluded, and how degraded results are classified. When multiple service modes exist, also track:

- Percentage of time spent in `NORMAL`, `DEGRADED`, `READ_ONLY`, and `UNAVAILABLE`.
- Percentage of requests served in each mode.
- Completion correctness rate of core journeys.
- Rate of optional features disabled or fallbacks used.
- Cache data age, backlog, and catch-up processing time.
- Number of affected users or tenants.

An SLO may allow a brief period of degradation, but the error budget must not be used to justify incorrect data or security violations. Safety invariants remain mandatory conditions.

## 8. Designing State Transitions and Avoiding Oscillation

Repeatedly switching modes between `NORMAL` and `DEGRADED` can expose users to erratic behavior, cause continuous cache refreshes, or toggle features too rapidly. This back-and-forth switching is commonly called flapping.

A simple state machine:

~~~text
NORMAL
  | degradation conditions exceed threshold
  v
DEGRADED
  | dependency recovers and probes pass
  v
RECOVERING
  | sync, backlog, and SLIs pass
  v
NORMAL

DEGRADED
  | core functions no longer safe
  v
UNAVAILABLE
  | recovery conditions confirmed
  v
RECOVERING
~~~

Define separate entry and exit thresholds for modes. For example, enter `DEGRADED` when dependency errors exceed 40% in an observation window with sufficient samples; only exit when error rate is below 5% over a longer window and probes pass. The gap between the two thresholds creates hysteresis, helping prevent flapping.

State transition conditions should include:
- Error rate or slow-call rate thresholds.
- Minimum sample count and observation window.
- Independent health probes.
- Cache age or replication lag.
- Queue depth and backlog age.
- Remaining resources.
- Status of critical dependencies.
- Business verification results.

Do not transition to `NORMAL` simply because a health endpoint returns success. Verify that core functions are working, data has converged, and backlog is being processed within limits.

## 9. Testing When an Optional Dependency Fails

This is an ideal scenario to demonstrate graceful degradation. For example, the product recommendation service goes down while catalog and shopping cart remain healthy.

Scenario:
1. Run view product, add to cart, and checkout journeys at representative load.
2. Record baseline SLIs per journey.
3. Inject faults into the recommendation service.
4. Verify recommendations are disabled or switch to a default list.
5. Continue core journeys and measure latency and completion rate.
6. Verify there are no unbounded retry requests to recommendations.
7. Remove the fault and verify the feature re-enables only after probes pass.
8. Verify data or caches refresh properly.

Pass criteria:
- The recommendation feature is indicated as unavailable or using an alternative.
- Product viewing, cart, and checkout continue to meet SLOs.
- Recommendation failures do not exhaust threads or connection pools of other functions.
- No fake data is presented as real personalized recommendations.
- After recovery, the recommendation feature returns without creating an abnormal load burst.

If the entire product page fails to load just because the recommendation service fails, that indicates unnecessary coupling between a secondary feature and a core function.

## 10. Testing When an Essential Dependency Fails

When a critical dependency fails, graceful degradation may no longer be feasible for the associated journey. For example, if access permissions cannot be verified, the service must reject sensitive operations. If the database cannot guarantee durable writes, the system must not report transactions as completed.

Scenarios to verify:
- Which functions remain safe to serve.
- Which functions transition to `READ_ONLY` or `UNAVAILABLE`.
- Whether any cached data is permitted for reading.
- Whether write operations are rejected before causing partial side effects.
- Whether clients receive appropriate error codes and retry guidance.
- Whether in-flight transactions are clearly classified as `Completed`, `Pending`, `Failed`, or `Unknown`.
- That no access permissions are granted simply because the authentication system is failing.
- After recovery, data is reconciled before writes are re-enabled.

Example with the primary database:
- Static help pages and public documentation can still be served.
- Some read pages may use a read replica or snapshot if data age is within limits.
- Order creation or balance updates must be rejected if durable writes cannot be guaranteed.
- Do not return success merely because a request entered memory or a non-durable queue.

In this case, the entire service is not necessarily in outage, though order creation or account update journeys may experience a complete outage. Reporting must state the exact scope.

## 11. Testing Overload and Prioritizing Core Functions

Overload can slow down all functions simultaneously if they share pools, threads, database connections, or queues. Controlled degradation must shed load where sacrifice is acceptable to preserve capacity for critical functions.

A scenario:
1. Generate a mixed workload with critical and optional transactions.
2. Ramp up load in steps toward the saturation zone.
3. Trigger admission control or feature shedding according to policy.
4. Verify optional work is reduced or rejected first.
5. Monitor resources dedicated to critical flows.
6. Hold load during the measurement window, then reduce load.
7. Verify backlog and resources recover.

Signals to collect:
- Rejection rate by priority class.
- Throughput and latency per journey.
- Queue depth and age of the oldest request.
- CPU, memory, threads, connection pools, and I/O.
- Retry counts, timeouts, and circuit breaker transitions.
- Core transaction completion rate.
- Time to return to `NORMAL` after load is removed.

A system achieves graceful degradation when it rejects less important work in a controlled manner, keeps critical journeys within thresholds, and does not create an unrecoverable backlog. If all requests time out, the system has lost serving capability more broadly.

## 12. Testing Stale Data, Caching, and Consistency

Using cache during dependency failures can preserve read availability, but also creates the risk of users making decisions based on outdated data. Each data type needs its own policy:

| Data | Can cache be used when degraded? | Required controls |
|---|---|---|
| Images, static content | Usually yes | TTL, versioning, and source |
| Product descriptions | Possible | Update timestamp and age limit |
| Selling price | Depends on business | Re-verify before finalizing order |
| Inventory | Very limited | Do not confirm in-stock if authoritative source is unavailable |
| Access permissions | Do not use inappropriate cache | Check permissions per security policy |
| Payment status | Do not infer from cache | Reconcile with payment ledger |
| Balances or financial data | Only per defined consistency model | Do not return stale values as current balance |

When serving stale cache, return metadata such as update timestamp or data age if the contract permits. Test stale-while-revalidate, expired TTL, cache stampede, and behavior when the data source does not recover.

A test should:
- Disconnect the primary data source.
- Verify the cache only serves data within the age limit.
- Generate modified data in a test source or after dependency recovery.
- Restore connectivity and verify the cache updates.
- Verify stale data does not overwrite newer data.
- Verify business invariants and record versions.

Do not call a stale response a success if the SLI requires fresh data. A separate SLI can be tracked for the ratio of stale responses within allowed limits.

## 13. Queues and Asynchronous Processing in Degraded Mode

Queues can absorb load spikes or temporarily decouple callers from slow workers. However, successful message acceptance does not guarantee the work will eventually complete.

An async policy must define:
- Whether the queue is durable across restarts and failovers.
- Maximum capacity and behavior when full.
- Maximum age of work before expiration.
- Idempotency keys to avoid duplicate processing.
- Retry policy, backoff, and attempt limits.
- Dead-letter queue and handling procedures.
- How users query status.
- Separate SLIs for acceptance and completion.

When a queue nears capacity, apply backpressure or admission control. Stop accepting work if durable storage is no longer possible. A 202 response should only be returned when work has been accepted under durability commitments.

During recovery, workers can create load bursts while draining backlog. Ramp concurrency up slowly and monitor load on dependencies. If backlog recovery overloads the system again, degradation mode may be prolonged or re-entered.

## 14. Communicating Accurate Status to Users and Clients

Part of graceful degradation is accurately communicating what is happening. Unclear messages can cause users to resubmit actions, create duplicates, or mistake stale data for fresh data.

APIs should distinguish:
- Completed results.
- Requests accepted and pending.
- Features currently unavailable.
- Requests rejected due to load limits.
- Unknown results requiring a status query.

With HTTP, use appropriate status codes such as 202 for asynchronous acceptance, 429 for rate limiting, and 503 for temporarily unavailable features, along with `Retry-After` when a retry window can be determined. Specific codes must follow API semantics and not replace business metadata.

The UI should:
- Show which features are restricted.
- Indicate that data may be stale and when it was last updated.
- Not show completed status before confirmation.
- Preserve tracking IDs for async work.
- Avoid auto-retrying non-idempotent write operations.
- Provide paths to continue or check status when appropriate.

Client behavior should also be tested. A backend that degrades properly paired with a client that continuously retries or hides notifications can turn degradation into overload or cause users to create duplicate operations.

## 15. Distinguishing Partial Outage from Degraded Service

These two concepts are close but not identical. Degraded service usually describes a system providing an intentional alternate mode while still meeting a minimal contract. Partial outage describes a part of the service or a group of users being unable to use committed functionality.

Examples:
- Advanced search is disabled while basic search still meets contract: may be degraded service.
- Search does not work at all for users in one region: partial outage.
- Some tenants cannot log in due to an identity partition fault: tenant-scoped partial outage.
- Dashboard updates slowly while transaction data remains accurate: degraded reporting.
- Order creation returns 202, but workers cannot process and backlog exceeds committed deadlines: the order creation journey may already be in outage even though the API still accepts requests.

Reports must break down by journey, function, and user segment. A single overall availability number cannot show blast radius when different groups experience different outcomes.

## 16. Defining Conditions to Transition to UNAVAILABLE

Degradation only makes sense when a safe way to serve remains. If conditions guaranteeing correctness, security, or durability no longer hold, transition the affected functions to `UNAVAILABLE`.

Example transition conditions:
- Unable to verify access permissions.
- Unable to durably persist writes for critical transactions.
- Unable to determine the outcome of a financial transaction and no reconciliation mechanism exists.
- Cache exceeds maximum allowed age for critical data.
- Queue is full or can no longer store work safely.
- Critical dependencies fail simultaneously with no valid fallback.
- Data corruption or business invariant violations are detected.

When transitioning to `UNAVAILABLE`:
1. Stop accepting operations that risk creating invalid state.
2. Return understandable errors and appropriate guidance.
3. Retain identifiers to query operations with unknown outcomes.
4. Preserve logs, events, and reconciliation data.
5. Trigger alerts and record the impact scope.
6. Reopen only when safe serving conditions are verified.

Do not transition the entire product to `UNAVAILABLE` if only a secondary feature is broken. Isolate scope as precisely as possible so the rest can continue serving.

## 17. Recovering from DEGRADED to NORMAL

A dependency responding again does not mean the service has fully recovered. There may still be backlog, stale caches, replica lag, unknown-outcome transactions, or circuit breakers not yet allowing normal traffic through.

The recovery procedure should include a `RECOVERING` phase:

1. Confirm the dependency is healthy through appropriate probes.
2. Restore connections and check pools, threads, and queues.
3. Synchronize data and reconcile unknown-outcome transactions.
4. Refresh caches within load limits.
5. Increase concurrency or traffic gradually instead of dumping the entire backlog.
6. Monitor core journey SLIs/SLOs.
7. Confirm secondary features are working again.
8. Transition to `NORMAL` when criteria are met over a stability window.

Gradual ramp-up, canarying, or traffic rate limits can be used to avoid simultaneous recovery causing another overload. Exit conditions for `RECOVERING` must be clear, such as backlog below threshold, oldest message age within limits, acceptable replication lag, appropriate cache freshness, and stable SLIs over an observation window.

If some features remain disabled after dependency recovery, state and reason must be clear. Avoid automatically re-enabling every feature simply because a health check turned green.

## 18. End-to-End Example: Order Service When Payment Provider Degrades

Suppose an ordering system depends on a payment provider, an inventory service, and a recommendation service. When the payment provider times out, recommendations remain healthy and inventory remains operational.

### Before fault injection

- Run a representative workload for product viewing, add-to-cart, and order creation.
- Record baseline SLIs per journey.
- Generate unique order IDs and idempotency keys.
- Verify initial inventory and payment ledger state.
- Record timeout, retry, circuit breaker, and queue configurations.

### When the payment provider degrades

- Inject controlled timeouts at the payment provider.
- Verify the breaker opens when threshold is reached.
- Recommendations continue working or are deprioritized if resources need protection.
- Product viewing and shopping cart continue working.
- New order creation can transition to `PENDING_PAYMENT` if business rules permit and the request is durably stored.
- If a safe pending state cannot be guaranteed, reject order creation and return clear messaging.
- Do not mark orders as `PAID` or `COMPLETED` without payment confirmation.

### When the dependency recovers

- Allow the breaker to transition to `HALF_OPEN` and verify probes.
- Process pending orders according to defined order and policy.
- Use idempotency keys to prevent duplicate charges.
- Reconcile payment status with orders.
- Check backlog and SLIs.
- Re-enable full payment functionality when conditions are met.

### Pass criteria

- Product viewing and shopping cart continue meeting SLOs.
- Payment functionality is reported as pending or unavailable per contract.
- No order is reported as paid when unconfirmed.
- No duplicate payment transactions occur during retries or backlog processing.
- Pending orders have queryable status.
- Upon recovery, all orders complete or are rejected per rules, leaving no unknown states beyond limits.
- Journey SLIs accurately reflect service levels throughout the test.

## 19. Degradation Level Test Matrix

Scenarios can be organized by failing component and expected service level:

| Fault trigger | Expected behavior | Scope to verify |
|---|---|---|
| Recommendation service failure | Disable recommendations or use default list | Product view, cart, and checkout remain operational |
| Search index failure | Fall back to basic search or catalog browsing | Limited results are disclosed |
| Expired cache, read source failure | Reject overly stale data or use snapshot within limits | Data age and UI behavior |
| Payment provider timeout | Pending or safe rejection | No duplicate charges, no false success |
| Database write failure | Read-only or unavailable for writes | Durability and transaction state |
| Queue near full | Backpressure, rate limit, or reject intake | No loss of confirmed work |
| CPU overload | Feature shedding and admission control | Critical functions stay within SLO |
| Single region failure | Shift traffic or limit scope | Blast radius and data consistency |
| Identity provider failure | Reject functions requiring authentication | No access control bypass |

For each case, record preconditions, workload, fault, expected mode, SLIs, data criteria, recovery time, and stop conditions upfront.

## 20. Evidence and Drawing Conclusions

Evidence must answer which functions the system served during degradation, which functions were stopped, and which users were affected.

Collect:
- Mode transition events: `NORMAL`, `DEGRADED`, `READ_ONLY`, `ASYNC_ACCEPTED`, `UNAVAILABLE`, `RECOVERING`.
- SLIs per journey and user segment.
- Rates of successful, rejected, pending, and failed requests.
- Cache age, replication lag, and queue backlog.
- Counts of fallbacks, feature shedding, and circuit breaker transitions.
- Latency, throughput, resources, and retries.
- List of test transactions with final states.
- Timeline of fault, mode transitions, recovery, and reconciliation.
- Messages returned by the API and UI.

Reports should separate:
1. **Serving scope:** which journeys, functions, tenants, or regions continued operating.
2. **Degradation or outage scope:** which functions were restricted and for how long.
3. **Correctness:** whether data, access permissions, and transactions preserved invariants.
4. **Experience:** whether users recognized the status and how to proceed.
5. **Recovery:** whether backlog, caches, data, and SLIs returned to normal conditions.

Only conclude degraded service succeeded if retained functions completed according to the minimum contract. If endpoints still respond but a journey cannot complete, record an outage for that journey. If data or evidence is insufficient to determine state, classify as inconclusive rather than guessing.

## 21. Test Completion Checklist

- [ ] Core journeys and functions identified based on user needs.
- [ ] `NORMAL`, `DEGRADED`, and `UNAVAILABLE` defined with specific behaviors.
- [ ] Dependencies and features classified as critical, important, or optional.
- [ ] Identified which functions are retained, restricted, replaced, or disabled.
- [ ] Data age limits, consistency, and durability defined.
- [ ] `Completed`, `Accepted/Pending`, `Failed`, and `Unknown` distinguished.
- [ ] Separate SLIs exist for critical journeys and degraded outcomes.
- [ ] Feature shedding, caching, read-only, queues, and admission control verified where applicable.
- [ ] Security and data invariants verified to hold during degradation.
- [ ] Mode transitions, hysteresis, and anti-flapping verified.
- [ ] Partial outage and blast radius tested by user group.
- [ ] Conditions to transition to `UNAVAILABLE` verified when no safe serving path remains.
- [ ] `RECOVERING`, backlog, cache refresh, and transaction reconciliation tested.
- [ ] Events, metrics, traces, and final states collected.
- [ ] Conclusion accurately reflects working functions and failing scope.

Degraded service is valuable when it preserves a critical set of functions with accurate outcomes, clear boundaries, and transparent communication to users. Complete or partial service outage must be determined by journeys that cannot complete, not by whether servers still respond. When modes, SLIs, data invariants, and recovery conditions are defined upfront, testing can prove the system degrades safely and knows when to stop serving to avoid creating further errors.
