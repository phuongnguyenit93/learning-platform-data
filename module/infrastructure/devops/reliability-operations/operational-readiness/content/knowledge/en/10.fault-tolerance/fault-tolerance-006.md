# Designing Graceful Degradation and Explicitly Bounded Fallbacks

When a dependency becomes slow, loses connectivity, or overloads, a service cannot always continue delivering every feature at full capability. Sound fault-tolerant design determines ahead of time which parts must keep running, which parts can reduce quality, which parts need to pause, and what limits protect the system during an incident. Without explicit rules, fallbacks can return overly stale data, accept work beyond capacity, bypass security controls, or turn a localized fault into a widespread failure.

In `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS`, graceful degradation and fallbacks form part of operational readiness evidence. Teams must prove that critical journeys remain protected, behavior during missing dependencies is predictable, every fallback has bounded duration and load, on-call knows when to activate or deactivate it, and data is reconciled once the system returns to normal. The objective is to preserve essential user value without increasing risk beyond acceptable levels.

## 1. What Are Graceful Degradation and Fallbacks?

**Graceful degradation** is how a service continues delivering a smaller feature set or reduced quality when part of the system is unavailable. The team specifies in advance which features must be protected, which may be restricted, and how status is communicated to users.

**Fallback** is the alternative path selected when the normal processing path cannot respond. A fallback may use cached data, a secondary provider, a queue, read-only mode, precomputed output, or early rejection with a clear message. A fallback does not need to produce an outcome identical to normal processing.

These two concepts are related but distinct. Graceful degradation describes the service's overall behavior when part of its capacity is lost. A fallback is a specific mechanism used to sustain part of that behavior.

For example, an e-commerce site can continue showing product listings and the shopping cart when the recommendation service fails. That is graceful degradation because recommendations are turned off. A read service might serve from cache within a business-approved data age limit; that is a fallback. If the system cannot confirm inventory or payment results, it can reject the checkout step and instruct customers to try again later. Controlled rejection is also a valid way to protect the service.

A fallback is not a way to hide failures by always returning HTTP 200 or showing a success message. If work was not actually performed, the system must reflect the true status so neither users nor calling systems are misled.

## 2. Starting from Business Journeys and Core Capabilities

You cannot decide what to degrade without knowing which outcomes the service must protect. Start from user journeys, consumers, and business outcomes.

For each critical journey, describe:

- Which user or system initiates the journey.
- Which outcome counts as completed.
- Which steps are mandatory to guarantee correctness.
- Which steps enhance experience but can be temporarily skipped.
- Which data must be fresh, accurate, or consistent.
- What happens if an outcome cannot be determined.
- What level of disruption or delay is acceptable.

### Grouping Capabilities

A practical approach divides capabilities into three tiers. Confirm classifications with both business and technical owners, as secondary features can be essential in certain products.

| Tier | Characteristics | Behavior During Incidents |
|---|---|---|
| Core (essential) | Directly creates or protects critical business outcomes, data, or obligations | Maintain within safe bounds; if correctness cannot be guaranteed, fail in a controlled way |
| Degradable | Useful for experience or efficiency, but quality can drop or execution can be deferred | Use an approved fallback with bounded duration, data freshness, and load |
| Optional | Does not affect transaction correctness or primary outcomes | Can be disabled, throttled, or removed from the critical path |

Example for an order-placement flow:

| Capability | Illustrative Tier | Rationale |
|---|---|---|
| User authentication and permission checks | Core | Access controls must never be bypassed |
| Price and sales-condition checks | Core | Avoid recording transactions at wrong prices |
| Inventory confirmation before committing order | Core in sales models requiring accurate stock | Stale data can cause overselling |
| Payment result confirmation | Core | Must never assume success when outcome is unknown |
| Displaying product recommendations | Optional | Can be hidden without corrupting the order |
| Displaying product reviews | Degradable | Can be hidden or served from cache if policy permits |
| Sending notification emails | Deferrable | Can be queued after the transaction is durably recorded |

Never classify capabilities purely by technical name. Notifications are often secondary, yet in safety-alert workflows or mandatory confirmations, a notification may be part of the core outcome.

### Defining Service Levels in Degraded Mode

For each journey, define the minimum outcome to protect. Separate targets can be set for:

- Availability of core capabilities.
- Accuracy and freshness of data.
- Maximum permitted delay.
- Percentage of requests served in degraded mode.
- Scope of users served.
- Ability to recover back to normal mode.

Avoid relying on a single overall SLO for the entire experience when capabilities vary in importance. A page that loads while checkout fails cannot be treated as a successful journey simply because overall HTTP availability is high.

## 3. Choosing the Right Fallback Pattern

A fallback must fit operation semantics, data characteristics, and the consequences of inaccurate results. No single alternative works safely for every dependency.

| Fallback Type | Potentially Appropriate When | Risks Requiring Bounds |
|---|---|---|
| Cached recent data | Read features tolerate stale data for a defined window | Data age, invalidation, access permissions, and consistency |
| Read-only mode | Reads remain safe while writes cannot be durably confirmed | Clearly show writes are unavailable; never fake write acceptance |
| Queue/deferred processing | Work can complete asynchronously and is durably stored | Queue capacity, message age, ordering, duplicates, and processing deadlines |
| Backup provider | A compatible secondary provider exists with sufficient capacity | Credentials, data sync, quotas, consistency, and failback capability |
| Precomputed output | Content or figures can be prepared ahead of time | Generation timestamp, freshness, scope, and stale-data disclosure |
| Disabling optional features | Feature is not on the critical path | Hidden dependencies, UI assumptions, and consumers assuming presence |
| Fail fast | No safe substitute result exists | Error messaging, client retries, and risk of repeat load spikes |
| Restricted mode | Only a subset of tenants, regions, or request types can be served | Fairness, priority, limits, and preventing cross-impact |

### Caching and Stale Data

Caching can sustain reads when a dependency is slow or unreachable. However, caching requires explicit policies:

- Which data types are allowed to serve stale copies?
- What is the maximum staleness allowed?
- What is the maximum duration allowed in stale mode?
- Which data still requires fresh permission checks?
- When cache expires while origin is still down, does the system reject or continue serving?
- When origin recovers, how are updates and invalidations handled?

Data freshness is part of the business contract. Showing product descriptions that are a few minutes old may be acceptable; using stale account balances or inventory counts to commit transactions may be unsafe. If data is not fresh enough for a decision, stop operations requiring high accuracy rather than silently using cache.

### Read-Only Mode

Read-only mode helps when reads still deliver value while writes cannot be guaranteed durable or consistent. When enabled:

- Block write operations at all entry points, not just by hiding UI buttons.
- Return clear error codes or statuses to API consumers.
- Never report success when changes were not saved.
- Enforce current read access permissions properly.
- Specify whether read data may be stale and display update timestamps if needed.
- Define exit criteria and verification before reopening writes.

### Queues and Deferred Processing

Queues fit work that can finish later without breaking contracts. Enqueue only after durably persisting processing intent, and return a meaningful status such as accepted/pending. Define finite queue bounds, retention time, replay rate, dead-letter handling, idempotency, and how final outcomes are communicated.

Never use a queue to accept unbounded work when downstream is completely down. When the queue fills, reject in a controlled way or apply published priority rules. A queue only shifts pressure off the request path; it does not create downstream capacity by itself.

### Backup Providers

Failing over to a second provider is safe only when contracts, data, permissions, quotas, and error semantics align. Verify:

- Can the backup provider absorb the shifted load?
- Are credentials and certificates ready with least-privilege permissions?
- Is data synchronized or reconcilable?
- Can duplicate processing be avoided if a request reached the primary before timing out?
- Are there time limits and conditions to halt failover?
- Could failing back to the primary cause split-brain or data loss?

An untested backup provider must never be treated as proven recovery capability.

## 4. Placing Explicit Limits on Every Fallback

An unbounded fallback can create a prolonged, hard-to-control failure mode. Every fallback needs defined scope, activation conditions, limits, an owner, and exit criteria.

### Types of Limits

| Limit | Question to Answer | Example Specification |
|---|---|---|
| Duration | How long may the fallback stay active at most? | On expiration, require formal review or switch to fail-safe |
| Data age | How stale can data be at most? | Serve snapshots only within business-approved freshness window |
| Load | How many requests or jobs are accepted? | Cap concurrency, request rate, and queue capacity |
| Scope | Which users or regions may use it? | Enable only for selected tenants, regions, or request groups |
| Operation type | Which actions are allowed? | Reads only; prohibit creating transactions or changing permissions |
| Attempt count | How many retries are allowed? | Per-request and per-dependency retry budget |
| Cost | Maximum resource usage or backup spend? | Cap backup provider spend, workers, and storage |
| Permissions | Does fallback preserve auth and authorization? | Never bypass authorization; backup secrets/providers have scoped permissions |
| Integrity | How are duplicate writes or data loss prevented? | Idempotency keys, outbox, deduplication, and reconciliation |
| Owner | Who monitors and decides extensions/shutdown? | Designated on-call owner and service owner |

### Minimum Fallback Profile

For each fallback, document:

1. **Trigger:** Which signal or event activates it?
2. **Precondition:** What must be true before using it?
3. **Allowed behavior:** Which features and request types are permitted?
4. **Limits:** Maximum duration, data freshness, load, scope, and cost.
5. **Forbidden behavior:** Which operations must not run.
6. **Owner:** Who monitors and makes decisions?
7. **Observability:** Which metrics, logs, traces, and alerts show the fallback is active?
8. **Exit criteria:** Which conditions allow exiting or force stopping?
9. **Recovery:** How sync, replay, reconciliation, and generated data are handled.
10. **Evidence:** Test or drill results proving the behavior.

Without a duration cap or exit criteria, a fallback can quietly become permanent operating mode with nobody re-evaluating the risk.

## 5. Deciding Between Fail-Open and Fail-Closed

Fail-open means continuing to allow an action when a control or dependency cannot verify state. Fail-closed means rejecting or halting the action when required conditions cannot be verified. The choice must reflect business and security consequences.

| Scenario | Typically Appropriate Handling | Rationale |
|---|---|---|
| Cannot verify access permissions | Fail-closed | Never grant access merely because the identity provider failed |
| Cannot verify payment outcome | Do not report success; keep unknown status and reconcile | Avoid duplicate transactions or false recording |
| Recommendation service unavailable | Fail-open for recommendations by omitting them | Optional feature should not block the core journey |
| Cannot fetch user avatar | Show a placeholder | Does not affect correctness |
| Cannot verify exact inventory | Usually fail-closed for order commits unless pre-approved backorder model exists | Avoid overselling |
| Cannot send email after order saved | Queue and process later | Order outcome is already durably recorded independently |
| Cannot evaluate security policy | Fail-closed | Never weaken security controls to preserve availability |

Fail-closed does not mean the entire service must halt. You can fail-closed on a sensitive action while continuing to serve reads or unrelated features. Conversely, fail-open on an optional feature never means skipping authentication, authorization checks, or input validation.

Never use fallbacks to disable security controls, auditing, or compliance obligations. When a protective check cannot run, select a pre-approved safe behavior and escalate appropriately.

## 6. Designing Fallback Order and Activation Conditions

Fallback activation can rely on automated signals, operator action, or both. Signals must reflect actual service capability and impact rather than a single isolated failure.

### Activation Signals

- Dependency timeout or error rate exceeds threshold over a defined window.
- p95/p99 latency exceeds the journey's time budget.
- Circuit breaker opens, or connection pools/concurrency reach saturation.
- Queue age or consumer lag exceeds business-allowed latency.
- Provider returns rate-limit errors or announces an incident.
- Health/readiness checks show a region or replica cannot serve.
- On-call activates manually per incident procedure given clear evidence.

Do not trip a fallback on a single failed request. Combine error rate, duration, scope, dependency status, and affected journeys. Conversely, for high-severity signals like permission verification failure, protective controls may need to halt immediately.

### Preventing Flapping

If the system toggles between normal and degraded every time a metric hovers around a threshold, users experience erratic behavior and the dependency gets hammered on every turn-on. Use:

- Evaluation windows long enough for traffic characteristics.
- Distinct entry and exit thresholds (hysteresis).
- Minimum hold duration in a state.
- Bounded probing before reopening.
- Gradual traffic ramp-up after recovery.
- Audited, time-bounded manual overrides.

Hysteresis stops rapid toggling around a single number. For example, enter degraded mode when error rate exceeds threshold A for one window; exit only when error rate stays below threshold B for several consecutive windows, where B is lower than A.

### Reference State Machine

~~~mermaid
stateDiagram-v2
    [*] --> Normal
    Normal --> Degraded: Trigger confirmed
    Degraded --> RecoveryCheck: Dependency recovers
    RecoveryCheck --> Degraded: Probe fails
    RecoveryCheck --> Normal: Probes pass and traffic ramps safely
    Degraded --> SafeStop: Fallback hits limit or becomes unsafe
    SafeStop --> RecoveryCheck: Owner authorizes recovery check
    Normal --> [*]
~~~

Actual state machines may include additional modes—such as read-only, queue-only, secondary-provider, or tenant-limited. Define valid transitions, who is authorized to trigger them, event logging, and behavior if the control plane itself is unavailable.

## 7. Combining Fallbacks with Fault-Tolerance Mechanisms

Fallbacks should work seamlessly alongside timeouts, retries, circuit breakers, bulkheads, rate limiting, and load shedding. If these controls contradict one another, they can produce erratic behavior.

| Mechanism | Role in Degraded Mode | Limits to Define |
|---|---|---|
| Timeout/deadline | Stop waiting when results cannot arrive on time | Overall deadline and per-dependency timeouts |
| Retry/backoff | Controlled retry for transient failures | Attempt count, jitter, retry budget, and retryable errors |
| Circuit breaker | Stop calling a failing dependency | Open threshold, open duration, and half-open probes |
| Bulkhead | Cap resources dedicated to each dependency/feature | Pool size, concurrency, and full-pool behavior |
| Rate limiting | Cap request rate entering fallback or backup provider | Rate per tenant, caller, and dependency |
| Load shedding | Drop or reject low-priority work | Priority ordering and error codes returned |
| Bounded queue | Bound pending deferred work | Capacity, TTL, overflow policy, and DLQ |
| Cache | Sustain reads within freshness window | TTL, maximum staleness, and invalidation |
| Feature flag | Disable optional features or switch modes | Who toggles, auditing, expiration, and scope |

For example, when the Inventory API slows down, a circuit breaker stops further calls. However, if the fallback reads cached inventory, it needs an explicit data-age policy and must apply only to permitted journeys. Once cached data grows too stale, the system must stop committing orders rather than continuing on expired data.

Never retry simultaneously across client, gateway, service, and provider without an aggregate budget. A fallback might cut downstream volume, yet if clients retry endlessly, pressure returns anyway.

## 8. Protecting Data Correctness and Write Operations

The most dangerous fallbacks are those that make users believe an operation succeeded when the actual outcome is undetermined. For writes, distinguish:

- **Not sent:** safe to retry if the request remains valid.
- **Sent, outcome unknown:** never resend blindly; query status or reconcile.
- **Accepted and durably persisted:** may return a pending status if processed asynchronously.
- **Completed:** return the confirmed outcome.
- **Rejected:** return the appropriate reason with no side effects.

### Idempotency and Deduplication

An idempotency key ensures multiple submissions of the same request execute as a single logical operation, preventing duplicate transactions when clients retry or responses are dropped. Keys need defined scope, retention time, conflict rules, and linkage to recorded outcomes.

Never reuse the same idempotency key across two distinct business operations. Never expire keys too early if clients may validly retry over a longer window.

### Outbox and Asynchronous Processing

When a business transaction needs to emit an event while the broker is temporarily down, a transactional outbox persists the event inside the same transaction as the business data. A separate publisher relays it once the broker recovers. Consumers still need idempotency because messages may be delivered multiple times.

Cap pending outbox rows, maximum age, replay rate, and behavior as storage fills. Alert when oldest event age nears business deadlines. If processing intent cannot be persisted durably, never return accepted/pending.

### Post-Fallback Reconciliation

When the dependency returns, the team must identify uncertain transactions or states and reconcile against authoritative sources. Reconciliation can:

- Query transaction statuses from the provider.
- Compare outbox records against published messages.
- Detect and resolve duplicates.
- Synchronize inventory or order states.
- Route failed messages to dead-letter queues for controlled manual handling.
- Notify users if the final result differs from a temporary status.

Do not reopen all write paths until mandatory integrity checks are complete.

## 9. Recovering and Exiting Degraded Mode

A healthy dependency does not mean the service can immediately snap back to normal. There may be backlogs, stale data, in-flight requests, queued retries, or out-of-sync provider state.

### Exit Criteria

Define criteria per fallback:

- Dependency meets health and latency targets across multiple check windows.
- Circuit breaker half-open probes succeed.
- Spare capacity suffices for projected traffic.
- Queues/backlogs sit within limits with a drain plan.
- Required data has been refreshed or freshness is verified.
- Uncertain transactions have been reconciled.
- On-call or owner confirms no stop conditions remain.

### Staged Recovery

1. Verify the dependency and network path.
2. Allow a small volume of probes or traffic.
3. Confirm errors, latency, and resource usage do not spike abnormally.
4. Reopen traffic incrementally under rate limits.
5. Drain backlogs at a pace that does not overload downstream.
6. Refresh caches or stale datasets.
7. Reconcile uncertain transactions and states.
8. Return to normal, disable fallback, and notify stakeholders.
9. Keep monitoring to catch recurring failures.

If metrics deteriorate during recovery, revert to degraded or safe-stop per the state machine. Never force failback completion solely because an external provider marked its incident resolved.

## 10. Example: Graceful Degradation in an Order Flow

An online store includes: Catalog API, Recommendation API, Inventory API, Order API, Payment Provider, and Notification Service.

**When Recommendation API fails:** Recommendations are off the critical path. The system hides the recommendation widget, keeps showing the catalog, and lets customers place orders. The fallback is time-bounded and avoids per-request calls to recommendations while the circuit is open.

**When Notification Service fails:** Orders can still be recorded once core steps finish. Notification events are durably persisted in an outbox/queue. The queue enforces capacity and max age limits; if limits are hit, the system alerts and applies appropriate rejection or throttling policies. Once notifications recover, consumers replay at a capped rate with deduplication.

**When Inventory API is slow:** The team checks whether cached inventory is fresh enough for the journey. If business rules allow a freshness window, the system serves within that limit and caps order volume. Once data goes stale, new order commits halt. For items requiring exact stock, order commits fail closed.

**When Payment Provider times out:** Never treat a timeout as guaranteed failure or guaranteed success. Order API keeps the order in `payment-pending/unknown`, uses an idempotency key, and queries provider status. No new charge is submitted until the outcome is resolved. If a backup provider is used, safeguards prevent the same transaction from executing on both providers.

| Incident | Degraded Behavior | Primary Limits | Recovery Conditions |
|---|---|---|---|
| Recommendation failure | Hide recommendations, keep catalog and checkout | No continuous retries; fallback duration tracked | Probes succeed and error rate stabilizes |
| Notification failure | Queue notifications | Queue capacity, message age, replay rate, and deduplication | Consumers healthy, backlog draining safely |
| Slow Inventory | Bounded cache or pause order commits | Maximum staleness, orders/tenant cap, degraded duration | Data refreshed, inventory checks succeed |
| Payment timeout | Keep unknown status, reconcile | No blind transaction retries; idempotency | Provider confirms status and reconciliation completes |

This example shows fallbacks vary by semantics. Recommendations can be turned off outright; notifications can be deferred; inventory may require a freshness window; payments require safeguarding transaction state. Applying one blanket "retry or cache" rule to all four creates data and business risk.

## 11. Bounded Fallback Policy Template

The template below illustrates how to document a fallback so developers, reviewers, and on-call share the exact same mental model. Durations, counts, and thresholds must come from real measurements, SLOs, capacity, and business sign-off; never copy template placeholders into production.

~~~yaml
fallback_policy:
  service: "Order API"
  dependency: "Inventory API"
  normal_behavior: "Verify live inventory directly before committing order"
  fallback:
    name: "bounded_inventory_read"
    mode: "degraded"
    trigger:
      signals:
        - "dependency_timeout_rate"
        - "dependency_latency"
      evaluation_window: "[approved window]"
      activation_owner: "Application on-call"
    allowed:
      operations:
        - "Read inventory info for display"
      data_source: "Inventory cache"
      maximum_data_age: "[business-approved freshness limit]"
    limits:
      maximum_duration: "[approved duration]"
      maximum_request_rate: "[tested rate]"
      maximum_concurrency: "[tested concurrency]"
      scope: "[approved tenant or product scope]"
    forbidden:
      - "Commit orders using expired data"
      - "Bypass authorization"
      - "Unbounded retries"
    exit:
      conditions:
        - "Inventory latency and error rate stabilized"
        - "Cache refreshed"
      recovery:
        - "Bounded probing"
        - "Ramp up traffic"
        - "Reconcile orders in unknown state"
    observability:
      metrics:
        - "fallback_active"
        - "fallback_duration"
        - "cache_age"
        - "rejected_order_attempts"
      alert_owner: "Application on-call"
    approval:
      service_owner: "[role]"
      business_owner: "[role]"
      reviewer: "[role]"
~~~

Store fallback policies alongside configuration and operational procedures. If triggers are automated, audit state transitions and protect against unauthorized changes. If manual activation is required, runbooks must state permissions, verification steps, and how to turn it off.

## 12. Observing and Alerting While Fallbacks Are Active

Operations teams must know whether a service is normal or degraded, which fallback is active, how long it has been running, and how much headroom remains within its bounds.

Useful metrics:

| Metric | Meaning |
|---|---|
| Fallback active state | Which fallback is enabled and its active scope |
| Fallback activation count | Activation frequency by dependency or journey |
| Fallback duration | How long degraded mode has been active |
| Fallback request rate | Requests handled via the fallback path |
| Rejected/deferred count | Requests rejected or deferred |
| Cache age / stale response ratio | Data age and share of responses using stale data |
| Queue depth / oldest message age | Backlog size and wait time |
| Retry count / circuit state | Retry levels and circuit breaker state |
| Reconciliation backlog | Transactions or states awaiting reconciliation |
| Recovery ramp rate | Pace at which normal traffic is reopening |

Dashboards should combine technical signals with journey outcomes. For example, an inventory fallback might keep the API responding while order-rejection rates climb; a notification fallback might keep orders flowing while queue age breaches user-acceptable limits.

Design actionable alerts:

- Alert when a fallback activates or expands scope.
- Alert before a fallback hits its maximum duration, cache age, or queue capacity.
- Alert when retries, circuit breakers, or queues show cascading impact.
- Alert when exit criteria are met yet the fallback remains active too long.
- Alert when reconciliation backlogs or duplicates rise.

Do not merely alert that "fallback is on." On-call needs to know which capabilities are affected, remaining bounds, the owner, the runbook link, and the next action.

## 13. Testing Fallbacks and Rehearsing Degraded Modes

Fallbacks must be verified under conditions matching how they trigger. Unit tests confirm code branches, but do not prove the whole system behaves properly when dependencies slow down, circuits open, caches expire, or queues fill.

### Test Types

| Test | Goal | Observed Outcome |
|---|---|---|
| Dependency timeout | Confirm deadlines and fallback activation | Requests do not hold resources forever; behavior matches contract |
| Dependency unavailable | Verify fail-fast / circuit breaker | No retry storm; users receive clear status |
| Stale/expired cache | Verify freshness boundary | Expired data is never used for forbidden operations |
| Full queue | Verify overflow policy | System rejects or throttles in a controlled way without silent data loss |
| Provider failover | Verify switching providers and failing back | No duplicate transactions, adequate capacity, and accurate data |
| Read-only mode | Verify all write paths are blocked | API/UI never reports false success |
| Recovery/ramp-up | Verify exiting degraded mode | No retry storm or secondary overload on recovery |
| Reconciliation | Verify uncertain states and duplicates | Final data is consistent with an audit trail |

### Designing Drills

1. Pick a journey and risky dependency to validate.
2. Write a hypothesis: when component X slows down or disconnects, capability Y transitions to mode Z.
3. Define environment, scope, timing, owner, and observers.
4. Set success criteria, abort thresholds, and rollback plan.
5. Inject controlled faults in an appropriate environment.
6. Observe metrics, logs, traces, alerts, and user experience.
7. Verify fallback limits, exit conditions, and recovery steps.
8. Record findings, deviations, remediation owners, and deadlines.

Never run broad impact tests in production without proper approvals and guardrails. Start in representative environments; test in production only when the organization can tightly contain impact and abort immediately if safety conditions are breached.

## 14. On-Call Runbook

Runbooks must clearly instruct how to verify status, activate or disable fallbacks, watch limits, and recover data.

### Upon Activation

- Confirm symptoms via SLIs and dependency metrics.
- Identify affected journeys, tenants, regions, and features.
- Verify trigger conditions and fallback preconditions.
- Activate automatically or via authorized manual controls.
- Confirm actual fallback state and active scope.
- Monitor bound metrics: duration, cache age, queue depth, request rate, and concurrency.
- Notify business owner/support if user-visible behavior changes.

### During Prolonged Fallback

- Track remaining time before hitting maximum duration.
- Inspect stale data, backlogs, and capacity.
- Evaluate whether to narrow scope or transition to safe-stop.
- Escalate to service owner or business owner if extension or behavior changes are needed.
- Record decisions, risk acceptors, and new deadlines if policy allows.

### During Recovery

- Check the dependency via probes.
- Verify capacity and health of related components.
- Ramp traffic incrementally.
- Refresh caches, drain queues, and reconcile in proper order.
- Confirm zero duplicate transactions or lost data.
- Disable the fallback, logging timestamp and operator.
- Monitor for recurring errors and close the incident per procedure.

On-call must never extend a fallback past its bounds simply because traffic is still flowing. Once limits expire, transition to safe behavior or obtain properly authorized extension sign-off.

## 15. Evidence Required in Operational Readiness Review

ORR must confirm fallbacks have clear purpose, respect business contracts, enforce strict bounds, and have been tested. A document saying "we cache when the API fails" is insufficient if it omits which data, how stale it may get, and what happens after expiration.

| Topic | Evidence to Inspect | Review Question |
|---|---|---|
| Critical journeys | Journeys, core/optional capabilities, and owners | Which parts must be protected during degradation? |
| Fallback inventory | Fallback list, dependencies, and failure modes | Does each failure mode have defined fallback behavior? |
| Data correctness | Freshness, consistency, idempotency, and reconciliation | Could the fallback produce wrong results or duplicates? |
| Limits | TTL, max duration, rate, concurrency, queue capacity, and scope | Does the fallback have clear stopping points? |
| Security | Authorization, audit, secrets, and policy in degraded mode | Are any controls bypassed when a dependency fails? |
| Activation | Triggers, thresholds, hysteresis, and override authority | When does the fallback toggle and who is authorized? |
| Observability | Dashboards, alerts, fallback state, and runbook links | Does on-call know fallback is active and what bounds remain? |
| Recovery | Probes, ramp-up, backlogs, cache refresh, and reconciliation | Can the system return to normal without secondary errors? |
| Testing | Fault injection, full-queue, stale-cache, failover, and recovery tests | Does runtime behavior match the design? |
| Ownership | Service owner, business owner, on-call, and risk approver | Who owns decisions when a fallback runs long or hits limits? |

### Minimum Readiness Criteria

Prior to handover, demonstrate:

- Core, degradable, and optional capabilities are classified per journey.
- Each fallback defines triggers, preconditions, allowed/forbidden behavior, and owner.
- Each fallback enforces appropriate time, data, load, scope, and permission limits.
- Stale data is never used for operations requiring current accuracy without explicit approval.
- Write operations handle idempotency, unknown states, and reconciliation properly.
- Fallbacks never bypass authentication, authorization, auditing, or mandatory controls.
- Metrics and alerts track fallback state, duration, bounds, and outcomes.
- Exit criteria, probes, ramp-up, and recovery procedures exist.
- Critical failure scenarios have been tested or rehearsed.
- Runbooks, toggle permissions, owners, and escalation paths have been handed over.
- Residual risks and exceptions have properly authorized sign-off.

If a fallback is untested or lacks clear bounds, record it as a readiness gap. Never count an unexecuted code branch as proof of fault tolerance.

## 16. Common Mistakes

**Fallback always returns success.** This hides uncertain states and can cause consumers to take wrong next steps. Return pending or actionable error states until outcomes are confirmed.

**Using cache for every operation.** Stale data suits reference content, not account balances, stock levels, or access permissions. Set freshness limits by data semantics.

**Unbounded queues.** Queues only defer pressure and can exhaust storage. Set capacity, TTLs, overflow policies, oldest-message alerts, and replay rates.

**No duration cap on degraded mode.** Long-running fallbacks accumulate stale data, costs, and risk. Enforce maximum duration and designate who authorizes extensions.

**Automatic provider failover without reconciliation.** Requests may already have reached the primary before timing out. Use idempotency and check status before resending.

**Bypassing security controls to preserve availability.** Never fail-open on authorization or mandatory policies. Choose safe behavior and restrict capabilities instead.

**No fallback exit plan.** The dependency heals yet queues, caches, and transaction states remain unaddressed. Define recovery criteria and restoration sequence.

**Not tracking fallback as an explicit state.** On-call cannot tell the service is degraded or nearing limits. Provide metrics, dashboards, alerts, and runbook links.

**Confusing tested fallbacks with newly designed ones.** Mark verified only when backed by test results matching the current scope and version.

## 17. Closing Assessment Checklist

Before ORR signs off on graceful degradation and fallback readiness, verify:

- Critical journeys and minimum outcomes to protect are clear.
- Capabilities are classified by criticality and business impact.
- Every failure mode has explicit degraded/fallback behavior or a fail-safe decision.
- Fallbacks enforce appropriate bounds on duration, data age, load, concurrency, queues, scope, and cost.
- Fail-open/fail-closed choices match consequences without bypassing security or access controls.
- Caches, queues, and backup providers preserve data and transaction semantics.
- Write operations safely handle uncertain outcomes, retries, and duplicates.
- Triggers, hysteresis, override permissions, and exit criteria are defined.
- Dashboards and alerts expose fallback state, active duration, and remaining headroom.
- Runbooks cover activation, monitoring, escalation, recovery, and reconciliation.
- Timeout, unavailable, stale-data, full-queue, and recovery scenarios have been tested according to risk.
- Owners and risk acceptors are identified; any exceptions are time-bound.

Sound degradation design does not try to keep every feature alive at any cost. It protects core outcomes, dials back or defers what can wait, strictly bounds every fallback, and recovers in a controlled sequence. When these behaviors are tested, observable, and assigned to clear owners, the service can continue delivering value during incidents without masking state or introducing extra production risk.
