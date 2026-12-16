# Mandatory Dependencies and Degradable Dependencies

A business flow typically calls multiple services, databases, external providers, and background processing systems. When a dependency experiences an incident, some flows must stop because they cannot continue safely; other flows can still complete using cached data, alternative functions, or temporary results. Distinguishing between these two groups helps design fault tolerance, limit blast radius, and set appropriate reliability test criteria.

A **mandatory dependency** is a dependency whose result is required for the current business operation to proceed correctly under its contract. If the dependency fails to respond, the system must reject, defer, or safely transition to an indeterminate state. A **degradable dependency** is a dependency whose dependent function can be temporarily skipped, deferred, or substituted while still preserving the core outcome and business invariants.

This classification depends on each user journey and each operation. A notification service may be optional for order creation, yet mandatory for sending a verification code. A cache can speed up reads but is not a system of record; however, if the business requires strictly fresh data, stale cache data cannot be used as a fallback. Therefore, a system should not be labeled mandatory or optional in general terms.

In reliability testing, the team needs to map dependencies per flow, define failure behavior, verify fallbacks and degraded modes, and then prove that data remains accurate after recovery. This lesson focuses on how to classify dependencies, design controlled degradation behavior, and build corresponding test scenarios.

## 1. Dependencies in a Business Flow

A dependency is a component or service that a business step needs to interact with to produce an outcome. It can be:

- An internal service via API or RPC.
- A database, cache, object storage, or search index.
- A message broker, streaming platform, or background processing system.
- An external provider such as a payment gateway, identity service, or mapping service.
- Shared infrastructure such as DNS, network, secret store, identity provider, and configuration.

For example, a purchase flow may include the following steps:

~~~mermaid
flowchart LR
    U[User] --> C[Checkout]
    C --> I[Inventory Service]
    C --> P[Payment Gateway]
    C --> D[(Order Database)]
    D --> O[Outbox]
    O --> Q[Message Broker]
    Q --> N[Notification]
    C --> R[Recommendation]
    C --> A[Analytics]
~~~

In this example, inventory, payment, and the order database are typically on the path of the order outcome. Recommendation and analytics can be skipped or processed later. Notification can be emitted asynchronously after the order has committed. However, the final classification must follow the business contract: if an order is only considered complete when the customer receives confirmation through a mandatory channel, the role of notification must be re-evaluated.

A dependency can be mandatory in one step yet optional in another. For example:

| Dependency | Operation A | Operation B | Reason |
|---|---|---|---|
| Inventory Service | Mandatory when confirming an order | May not be needed when viewing order history | Confirming a new order requires checking availability; viewing history uses stored data |
| Payment Gateway | Mandatory when collecting online payment | Not needed when viewing a paid invoice | Only the payment creation flow requires the provider |
| Recommendation | Degradable when viewing a product | No impact when looking up an order | Recommendations do not determine the core business outcome |
| Notification Service | Deferrable after order creation | Mandatory if the operation is sending a verification code | Dependency role changes with the goal |
| Cache | Skippable if database handles the load | Unusable for data requiring immediate read-after-write | Freshness and load capacity determine fallback |

## 2. Distinguishing Mandatory and Degradable Dependencies

### 2.1. Mandatory Dependencies

A dependency is mandatory for an operation when lacking its result could cause the system to:

- Violate business invariants or regulatory rules.
- Create incorrect, irreconcilable, or hard-to-reverse state.
- Confirm to the user an outcome that has not actually occurred.
- Continue processing based on insufficiently fresh or untrusted data.
- Bypass security boundaries or committed authorization checks.

For example, the payment service is mandatory when the system must confirm payment collection before releasing goods. If the provider does not respond and the transaction status is unknown, checkout must not assume payment failed and submit a new charge. The system should keep an awaiting-verification state, look up the status using a transaction ID or idempotency key, and proceed only when a reliable result is available.

When a mandatory dependency is down, the right behavior may be failing fast, returning a processing status, or placing the transaction into a reconciliation workflow. The goal is to preserve data accuracy and contracts, even when the feature is temporarily unavailable.

### 2.2. Degradable Dependencies

A dependency is degradable when its function does not determine the correctness of the core business operation and the system can:

- Skip secondary functions without affecting primary data.
- Use cached data or replicas within permitted freshness limits.
- Return a minimal or partial result with clear messaging.
- Record work for asynchronous processing later.
- Switch to a verified fallback provider or data source.

For example, a failing recommendation service does not have to block the product page. The page can display primary product details and omit the recommendations section. Analytics can temporarily stop receiving events if events are written to an outbox or durable queue for later delivery.

Degradation does not mean ignoring all errors. The system must still bound wait times, protect resources, report accurate status, and record data needing reprocessing.

### 2.3. Decision Table

| Question | If the answer is "yes" | Classification guidance |
|---|---|---|
| Can missing the dependency result corrupt business state? | Yes | Mandatory or requires awaiting-verification state |
| Is there a verified and sufficiently fresh alternative data source? | Yes | Conditionally degradable |
| Can the feature be skipped while the user still achieves the primary goal? | Yes | Degradable |
| Can it be processed later without losing events? | Yes | Can be asynchronous if data is stored durably |
| Could skipping the dependency open access or bypass security checks? | Yes | Must not fail-open; controls must be enforced |
| Can the system not determine whether a side effect occurred? | Yes | Keep indeterminate state and reconcile |

Do not rely on a single question to classify. Simultaneously evaluate correctness, data freshness, security, user experience, and recoverability.

## 3. Classification by Journey and Business Contract

Before labeling dependencies, describe the outcome each operation must guarantee. An operation typically has:

1. Valid input preconditions.
2. Required data or confirmations.
3. Side effects to commit.
4. Outcomes permitted to return to the user.
5. Intermediate states and continuation workflows when a final result is not yet available.

Then, for each dependency, answer:

- Does the dependency provide information or execute a side effect?
- How stale can that information be at most?
- Are there alternative sources, and do they carry the same semantics?
- If the dependency is skipped, which invariants could be violated?
- Can the request be recorded and processed later?
- What message or status does the user need to see?

Example with the checkout flow:

| Step | Dependency | Classification | Behavior on failure |
|---|---|---|---|
| Check inventory | Inventory service | Mandatory for inventory confirmation | Do not confirm order without a valid result |
| Collect payment | Payment provider | Mandatory to confirm payment | Transition to pending/unknown and reconcile |
| Save order | Order database | Mandatory | Do not return order confirmation unless committed |
| Send confirmation email | Notification provider | Deferrable if order has committed | Store event and send later |
| Product recommendations | Recommendation service | Degradable | Hide recommendation area or use default content |
| Record analytics | Analytics pipeline | Can be asynchronous | Write to outbox or bounded buffer |

Classification must state the exact scope. "Payment provider: required" is insufficient if viewing past transactions does not require calling the provider. Record by journey-operation pairs, such as "create online payment" or "view payment history."

## 4. Designing Dependency Maps and Critical Paths

A dependency map shows who calls whom, protocols, exchanged data, synchronicity, and criticality. Include:

- Dependency owner and team responsible for integration.
- Timeouts, retries, circuit breakers, and concurrency limits.
- Authoritative data sources, caches, and replicas.
- Transaction boundaries and commit points.
- Reliance on shared DNS, network, identity, or zones.
- Related SLIs/SLOs and observability signals.

A simple dependency map can be represented as:

~~~mermaid
flowchart TD
    subgraph Critical[Mandatory business path]
        C[Checkout] --> I[Inventory]
        C --> P[Payment]
        C --> DB[(Order DB)]
    end
    subgraph Degradable[Degradable functions]
        C -.-> R[Recommendation]
        DB -.-> Q[Outbox / Queue]
        Q -.-> N[Notification]
        C -.-> A[Analytics]
    end
~~~

The critical path is the set of steps that must complete to fulfill the core outcome. A dependency outside the critical path can still generate load or indirect risk. For example, analytics may not be mandatory for checkout, but if analytics is written synchronously without a timeout, slow analytics will still hold checkout threads and degrade the primary flow. Therefore, examine both business relationships and resource relationships.

Do not rely solely on static architecture diagrams. Cross-check against actual traces to uncover hidden calls, library-level retries, DNS lookups, token refreshes, feature flags, or secondary queries executed during a request.

## 5. Graceful Degradation Patterns

### 5.1. Skipping Optional Features

If a dependency serves only a secondary feature, the system can skip that section when the dependency fails. For example, a product page still displays the title, price, and main description even if recommendations fail to respond.

Conditions:

- The skipped feature does not affect business decisions or invariants.
- Users are not misled into thinking secondary data is up to date.
- Requests to the dependency have short timeouts and resource limits.
- The system records fallback counts to track quality.

### 5.2. Using Caches or Bounded Stale Data

A cache can keep reads working while the primary source is temporarily unavailable. However, define:

- TTL and maximum acceptable data age.
- Which operations are allowed to use stale data.
- How to detect cache misses, cache corruption, or expired data.
- When to reject instead of returning stale data.
- How to synchronize and refresh the cache after recovery.

For example, a product showcase page can use a cached display price briefly if the contract permits it. However, when confirming an order or calculating the amount to charge, the system needs the system of record and a valid active price. Never use stale cache data to decide financial transactions if doing so violates the contract.

### 5.3. Returning Partial Results

An aggregation API can return core data along with per-section status. For example, a dashboard still displays key figures while marking a secondary chart section as temporarily unavailable.

The response should clearly indicate which parts succeeded, which parts are missing, and how stale the data may be. Avoid returning HTTP 200 with a seemingly complete structure if users cannot tell that part of the result was omitted.

### 5.4. Asynchronous Processing

A task can be written to an outbox or durable queue and processed later. This pattern fits notifications, analytics, or post-processing tasks when the business allows latency.

To be safe:

- Write the event within the same transaction boundary as the business change when guaranteeing no lost events.
- Have event IDs and idempotent consumers to handle redelivery.
- Set limits on capacity, event age, and backlog duration.
- Monitor dead-letter queues and have handling procedures.
- After recovery, verify the backlog is drained and data converges.

### 5.5. Failing Over to a Backup Source

Falling back to another provider or replica is safe only when the alternative source shares the same contract, has sufficiently fresh data, valid access permissions, and sufficient capacity to handle load. Check source selection logic, switchover duration, split-brain prevention, and failback conditions.

An unrehearsed backup source can introduce new failures. Do not treat configuring a second URL as proof of failover readiness.

## 6. Limits of Fallbacks and Fail-Open / Fail-Closed Principles

A fallback can keep a service responding while still violating safety or correctness. Define boundaries that must not be crossed:

- **Security and access control:** if identity or permissions cannot be verified, generally fail-closed, meaning reject the protected operation. Do not bypass authorization checks merely to preserve availability.
- **Payments and financial side effects:** if it is unknown whether a transaction was processed, keep an indeterminate state and reconcile; do not automatically submit a new transaction.
- **Data requiring high freshness:** do not use stale replicas if the operation requires the latest data.
- **Uniqueness and inventory limits:** do not confirm multiple transactions competing for a finite resource without reservation or consistency controls.
- **Regulatory or control rules:** do not skip mandatory compliance checks when the control dependency is down.

Fail-open may be suitable for certain low-risk features, but it must be an explicit decision with clear boundaries. For example, a system may continue showing public content if an analytics service is down. Fail-closed applies when an important security or correctness condition cannot be verified.

Do not use "higher availability" as a blanket reason to skip checks. Degradation criteria must stem from the business contract and risk analysis.

## 7. Technical Mechanisms Supporting Dependency Degradation

| Mechanism | Purpose | What to test |
|---|---|---|
| Timeout | Bound dependency wait time | Timeout fits end-to-end deadline and does not hold resources indefinitely |
| Bounded retry | Retry transient errors | Retry only appropriate errors, with backoff/jitter, without load amplification |
| Circuit breaker | Temporarily stop calling a failing dependency | Open, half-open, and close conditions, plus behavior when open |
| Bulkhead | Isolate pools or resources per dependency | One slow dependency does not exhaust resources for other flows |
| Rate limiting | Cap call rate | Controlled rejection or delay when exceeding thresholds |
| Load shedding | Drop non-essential work | Prioritize core business operations and give clear responses |
| Cache | Serve stored data | TTL, stale policy, cache miss, and correctness after refresh |
| Queue / outbox | Decouple secondary processing from main request | Durability, backlog, retries, deduplication, and recovery |
| Fallback provider | Switch to an alternative source | Contract compatibility, data synchronization, and failback |

These mechanisms must work together. A timeout that is too long can exhaust a bulkhead before the circuit breaker opens. Unbounded retries can worsen a dependency's condition. An open circuit breaker whose fallback calls the same failing source through another path also fails to isolate impact.

### 7.1. End-to-End Deadlines

Each dependency's timeout must fit within the time budget of the entire request. If checkout has a 2-second deadline, you cannot set three sequential calls with a 2-second timeout each and expect the flow to finish within 2 seconds. Allocate time per step and reserve headroom for processing, data writes, and responses.

For parallel calls, an overall deadline must still bound the group's wait time. When a request exceeds its deadline, tasks that are no longer needed should be canceled or stopped from consuming resources if the technology supports it.

### 7.2. Retries and Idempotency

Only retry potentially transient errors and when you can guarantee repeated operations do not produce duplicate side effects. Use backoff and jitter to prevent many clients from retrying simultaneously. For transaction-creating operations, pass an idempotency key or transaction ID across all attempts.

If a dependency times out after performing a side effect, the client cannot infer the result from the timeout alone. Query status or route the transaction to a reconciliation workflow.

### 7.3. Circuit Breakers and Fallbacks

A circuit breaker transitions from closed to open when error or timeout rates exceed a threshold, then to half-open to test with limited requests. Verify:

- Are requests blocked while the breaker is open returned fast?
- Is the fallback truly independent and safe enough?
- Do half-open probes crowd or overwhelm the dependency?
- When the dependency recovers, does closing the breaker cause a sudden traffic surge?
- Do metrics distinguish dependency errors from errors proactively rejected by the breaker?

## 8. Designing Degraded Mode and User Messaging

Degraded mode is a state in which the system provides partial functionality when a dependency or resource is unresponsive. It must be designed as a product state with an explicit contract, not an ad-hoc error branch.

A degraded mode should define:

1. Trigger conditions and exit conditions.
2. Which features continue and which are disabled or deferred.
3. Which data may be stale, missing, or indeterminate.
4. What message or status users see.
5. Which events must be stored for reprocessing.
6. Which SLIs track degraded mode.
7. How to prevent flapping when a dependency is intermittent.

For example, when recommendations do not respond, the UI can hide the recommendation widget and keep showing primary content. When the notification provider fails, the order is still created and notification status is marked pending. Users should not see an "email sent" message if the provider has not accepted the email.

If degraded mode affects user decisions, surface that limitation. For example, cached report data from 10 minutes ago must display its update timestamp. Do not present stale data as live data.

## 9. Test Scenarios for Mandatory Dependencies

For mandatory dependencies, the goal is to prove the system does not produce incorrect outcomes without required data or confirmation.

| Scenario | Injected fault | Expected behavior | Evidence |
|---|---|---|---|
| Inventory unresponsive | Timeout or connection refused | Checkout does not confirm order without inventory check | Order state, trace, timeout |
| Payment returns unknown result | Response lost after provider processes | Transaction enters pending/unknown and is reconciled; no double charge | Transaction ID, idempotency key, provider status |
| Database fails to commit | Inject write failure in test environment | Do not return order creation confirmation if commit is unconfirmed | Commit log, post-test records, response |
| Identity provider unavailable | Authentication timeout | Operations requiring authentication are safely rejected | Audit log, access decision, response |
| Unsynchronized replica | Inject replication lag | Operations requiring fresh data do not read stale replica outside contract | Commit timestamp, replication lag, read result |

Metrics to measure include properly rejected transaction rate, count of indeterminate states, detection time, reconciliation time, and invariant violations. A "request returns 503" result is insufficient if the system already created side effects or saved irreconcilable state.

## 10. Test Scenarios for Degradable Dependencies

For degradable dependencies, the goal is to prove that core features continue working and skipped work can recover.

| Scenario | Injected fault | Expected behavior | Evidence |
|---|---|---|---|
| Recommendation failure | Recommendation service timeout | Product page still renders primary content | Response, trace, page SLI |
| Notification failure | Email provider refuses connection | Order commits; notification event stored for redelivery | Outbox, queue, notification status |
| Slow analytics | Consumer cannot keep up | Main request is not held; backlog is bounded | Request latency, queue age, throughput |
| Cache unavailable | Cache timeout or miss | Read from system of record if capacity allows and load is controlled | Cache metrics, DB load, read results |
| Delayed search index | Index misses new events | System displays delayed-update status or uses permitted fallback | Index lag, event age, UI notice |

Do not mark a test as passed solely because the main request succeeded. Verify that deferred secondary work is durably recorded, backlog is bounded, and after recovery data is processed completely without duplication.

## 11. End-to-End Example: Checkout with Mixed Dependency Roles

Suppose checkout needs to confirm inventory, process payment, and write an order. After the order commits, the system publishes events to send email and record analytics. The checkout page may also load recommendations.

Classification for the "create order" operation:

| Dependency | Role | Policy |
|---|---|---|
| Inventory | Mandatory | Do not confirm without valid check or reservation |
| Payment | Mandatory to confirm payment | Unknown status must be reconciled |
| Order database | Mandatory | Confirm order only after commit is verified |
| Outbox | Mandatory for reliable event publishing if architecture relies on outbox | Save in the same transaction as the order |
| Notification | Deferrable | Store event and process later |
| Analytics | Deferrable or droppable within limits | Bounded buffer, do not block checkout |
| Recommendation | Degradable | Hide recommendation area on error |

### 11.1. When Inventory Fails

Checkout cannot confirm an order based on unchecked inventory counts. The system returns a retryable status or a message stating it is temporarily unable to confirm. If a reservation was created before the failure occurred, query the reservation using a unique ID to avoid duplicate holds or missed releases.

### 11.2. When Notification Fails

The order transaction can still complete if notifications are not part of the confirmation condition. The outbox records the event in the same transaction; a worker resends once the provider works again. Checkout SLIs may remain within target while notification freshness SLIs degrade. Both results must be reported separately.

### 11.3. When Analytics Overloads

Checkout should not wait synchronously for analytics processing. A buffer or queue can absorb bursts within limits, but backpressure or load shedding must apply beyond thresholds. If the buffer fills up, the system needs an explicit policy: reduce or drop non-essential analytics events while recording dropped event counts under defined rules.

### 11.4. When Recommendation Is Down

The UI omits the recommendation region and still renders product info, cart, and checkout actions. Ensure recommendation timeouts do not hold requests or exhaust thread pools. When the dependency recovers, recommendations reappear without changing prices or cart state.

## 12. Measuring SLIs/SLOs for Degraded Mode

Do not measure only overall availability. Track quality in both normal mode and degraded mode:

- Rate of core transactions completing accurately.
- Rate of requests blocked due to mandatory dependency unavailability.
- Rate of requests completed in degraded mode.
- Fallback usage rate and fallback success rate.
- Data age when using caches or standby replicas.
- Pending event count, oldest event age, and backlog drain rate.
- Time from dependency recovery until the system exits degraded mode.
- Count of state flaps caused by an intermittent dependency.

A system may maintain its checkout SLI while its notification SLI drops. This can be acceptable if notifications are durably stored and delivered within committed deadlines. Conversely, if notification events are lost, the system cannot consider degraded mode successful merely because checkout returned fast.

SLOs should separate core and secondary features when user experience or deadlines differ. Do not combine them into a single percentage that allows degradation in secondary features to mask errors in core features, or vice versa.

## 13. Recovery Criteria After Dependency Restoration

Recovery is not simply the dependency responding again. The system must:

1. Verify the dependency's health and contract have stabilized.
2. Close circuit breakers through a controlled mechanism.
3. Refresh caches or synchronize replicas if data may be stale.
4. Drain backlogs at a rate that does not trigger another overload.
5. Reconcile events, transactions, and indeterminate side effects.
6. Restore disabled or degraded features.
7. Confirm SLIs/SLOs return within target ranges.

When the notification provider recovers, do not replay the entire backlog at once if doing so could create a burst. Use rate limiting and monitor event age. When a cache recovers, do not allow floods of concurrent requests to reload the same data from the database; request coalescing or rate-limited cache warming may be needed.

For fallback providers, establish explicit failback criteria. Do not switch back to the primary source based on a single successful health check; verify stability, data parity, and load capacity. Flipping back and forth repeatedly can cause more errors than staying on a stable backup source.

## 14. Dependency Design and Testing Checklist

- [ ] Dependencies are classified per specific journey and operation.
- [ ] Critical paths and indirect resource relationships are identified.
- [ ] For mandatory dependencies, behavior when outcomes cannot be verified is documented.
- [ ] For degradable dependencies, skipped features, fallbacks, and limits are defined.
- [ ] Fallbacks do not violate security, integrity, freshness, or business invariants.
- [ ] Timeouts and retries fit within end-to-end deadlines.
- [ ] Circuit breakers, bulkheads, rate limits, and load shedding have clear criteria.
- [ ] Caches and replicas have freshness bounds and stale-data policies.
- [ ] Asynchronous work is durably stored, idempotently processed, and backlog-monitored.
- [ ] Users receive status consistent with actual outcomes.
- [ ] Individual dependency failures are tested with SLIs, traces, logs, and data recorded.
- [ ] After recovery, backlogs, caches, replicas, and indeterminate transactions are reconciled.
- [ ] SLIs/SLOs of core and secondary features are tracked separately.

Distinguishing mandatory from degradable dependencies enables a system to respond deliberately when part of the architecture fails. Mandatory dependencies must protect correctness and move transactions to a safe state when unable to proceed. Degradable dependencies require fallbacks, resource bounds, durable deferral for later processing, and clear recovery criteria. Testing must prove both behavior during faults and the ability to finish remaining work once dependencies come back online.
