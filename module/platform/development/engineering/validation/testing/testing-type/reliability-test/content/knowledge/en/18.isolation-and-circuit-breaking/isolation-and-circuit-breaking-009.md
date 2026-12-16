# Contrasting fault isolation with continued essential service operation

## Lesson objectives

When a dependency suffers an incident, the system must contain impact so errors do not spread to other components. However, isolating faults too broadly can disrupt essential functions that could otherwise continue operating. Conversely, trying to keep every function running by continuing to call a failing dependency can exhaust threads, connections, queues, or capacity across the entire system.

Testing must prove two things simultaneously: failure isolation prevents errors from spreading; essential services maintain the flows defined as critical. This requires classifying dependencies and operations, designing suitable bulkheads/circuit breakers, defining degraded modes, and fault-injecting each dependency to observe both the isolated region and the region that must continue serving.

After this lesson, you can:

- Distinguish failure containment from shutting down all functionality.
- Identify essential services, critical operations, and mandatory dependencies.
- Design bulkheads, timeouts, circuit breakers, fallbacks, and concurrency limits per flow.
- Test dependency failures while independent functions keep working.
- Measure blast radius, goodput, latency, and continuity of essential services.
- Verify degraded mode neither corrupts data nor bypasses security policies.
- Gather evidence showing faults are isolated and critical flows still meet SLOs.

## 1. Two goals to achieve simultaneously

Failure isolation and essential service continuity are related goals, though not identical.

- **Failure isolation:** prevents a failing dependency or workload from consuming all resources, hanging requests, or dragging down other services.
- **Essential service continuity:** keeps high-priority functions operating within defined bounds, even when some secondary functions must degrade or pause.

A system can isolate faults very tightly yet still fail business needs if every request is rejected. Conversely, a system can keep accepting every request without isolation, letting one slow dependency take down the entire worker pool.

### 1.1. Example of a commercial application

An application has these flows:

- Browsing catalogs and product details.
- Logging in and checking permissions.
- Creating orders.
- Reserving inventory.
- Sending confirmation emails.
- Generating analytical reports.

If the email service is unavailable, the system can still create orders and reserve inventory; notifications are queued to send later. If analytics is unavailable, catalog and checkout should keep working. If the identity provider is unavailable, protected operations must follow defined authentication policies; the system must never auto-grant permissions just to maintain availability.

Thus, "essential services continuing to operate" does not mean everything fails open. It means each operation has a pre-designed behavior matching its criticality and data-safety requirements.

### 1.2. Two questions for every fault scenario

1. Which components or operations must be constrained when the dependency fails?
2. Which operations must continue, and what evidence proves they remain correct?

Merely confirming a test tripped a circuit breaker is not enough. You must verify blast radius is actually contained and other critical flows still deliver goodput.

## 2. Classifying operations and dependencies

You cannot design good isolation if every endpoint is treated as equally important. Classify by business value, data risk, security, and dependency relationships.

### 2.1. Reference operation groups

| Group | Examples | Behavior when auxiliary dependency fails |
|---|---|---|
| Critical transaction | Create order, record payment, update balance | Preserve invariants; fail safely if mandatory dependency is unavailable |
| Critical read | Read order status, check required permissions | Continue if a sufficiently reliable data source with fitting freshness exists |
| Essential access | Login/session validation, authorization | Enforce security policies; never grant permissions by default |
| Degradable read | Recommendations, secondary content, rankings | Can return stale data or omit secondary parts within bounds |
| Deferred side effect | Email, analytics events, audit exports | Persist durably to queue/outbox and process later |
| Nonessential background | Reports, aggregations, reindexing | Can pause or throttle concurrency |

This is an example classification, not a universal rule for all products. Business and security owners must determine exactly which operations are essential.

### 2.2. Classifying dependencies

- **Hard dependency:** the operation cannot complete properly if the dependency is unavailable.
- **Soft dependency:** failures can be handled by fallback or partial omission.
- **Deferred dependency:** work can be persisted durably and processed later.
- **Shared dependency:** used by many flows, so failures carry a large blast radius.
- **Control-plane dependency:** affects discovery, config, identity, or orchestration.
- **Data-plane dependency:** sits directly on request or data processing paths.

A dependency can be a hard dependency for one operation and a soft dependency for another. For example, a recommendation service may be a soft dependency for catalog browsing while completely unnecessary for checkout.

### 2.3. Per-operation dependency map

For each operation, map:

- Entry points and owners.
- Direct and indirect dependencies.
- Mandatory and auxiliary dependencies.
- Shared resources: thread pools, connection pools, queues, caches.
- Timeouts/deadlines and retry policies.
- Fallback or degraded behavior.
- SLIs/SLOs and data invariants.
- Responsible owners and runbooks.

Dependency maps must reflect actual request paths. Simply listing service names without showing call paths, shared resources, and failure boundaries makes blast radius hard to predict.

## 3. Identifying essential services

A service is considered essential when stopping it directly harms safety, security, valuable data, or core functionality.

### 3.1. Evaluation criteria

- Impact on transactions or valuable data.
- Impact on authentication, authorization, or mandatory auditing.
- Risk of data loss or irreversible side effects.
- Number of dependent flows and tenants.
- Maximum tolerable outage duration.
- Existence of an approved fallback.
- Recoverability and post-outage reconciliation.

### 3.2. Essential path and optional path

Separate the core processing path from auxiliary features:

~~~mermaid
flowchart TD
    A[Incoming request] --> B[Authentication and authorization]
    B --> C[Core transaction]
    C --> D[Durable database commit]
    C --> E[Optional recommendation]
    C --> F[Notification outbox]
    C --> G[Analytics event]
    E --> H[Response composition]
    D --> H
    F --> I[Deferred notification worker]
    G --> J[Analytics worker]
    H --> K[Client response]
~~~

In this example, recommendations can be omitted; notifications and analytics can be deferred if durably written to the outbox. Authentication, authorization, and core data commits must still obey the contract.

### 3.3. Never turn fallback into a security or data hole

A fallback is valid only if it preserves invariants:

- Never grant access without valid authentication evidence.
- Never return another tenant's data due to an unscoped cache key.
- Never record a transaction without an authoritative data source.
- Never drop mandatory audit events if policy requires durable auditing.
- Never return a false success when an operation has not committed.

If continuing safely and accurately is impossible, return a controlled error for that operation. Independent operations can still keep running.

## 4. Failure isolation means bounding blast radius

Blast radius is the scope of users, operations, services, or resources affected by a fault. Isolation aims to bound this scope.

### 4.1. Isolation by resources

- Dedicated thread pools for slow dependencies.
- Dedicated connection pools for databases or external APIs.
- Bounded queues for background work.
- Semaphores or concurrency limits for expensive operations.
- CPU/memory quotas or container resource boundaries.
- Rate limits by tenant, route, or dependency.

Separating resources prevents a bottlenecked flow from consuming resources dedicated to another flow.

### 4.2. Isolation by workload

Distinguish:

- User-facing requests.
- Background workers.
- Batch jobs.
- Maintenance/reconciliation.
- Synthetic health probes.

Never let batch jobs or retry storms exhaust connections and threads reserved for user-facing critical paths.

### 4.3. Isolation by tenant or partition

In multi-tenant systems, per-tenant concurrency and queue limits keep one tenant from impacting the whole system. For partitioned data, isolate faults to a single shard if other shards can serve independently.

Avoid creating excessive tiny pools/queues that waste capacity or complicate operations. Boundary counts should reflect failure domains and isolation needs.

### 4.4. Isolation must not break consistency

When splitting workloads, continue preserving:

- Required ordering per entity or partition.
- Idempotency on retries or redeliveries.
- Transaction boundaries.
- Leader/lease ownership.
- Tenant isolation and authorization.
- Reconciliation mechanisms once deferred work replays.

## 5. Bulkhead: separating resources across flows

A bulkhead limits resources so faults or heavy load in one area cannot consume the application's full capacity.

### 5.1. Thread pool isolation

If all downstream calls share one thread pool, a slow dependency can tie up all workers until timeout. Unrelated operations then have no threads left to run.

Separate pools or use concurrency limiters per dependency:

- catalog pool for the catalog dependency.
- identity pool for identity validation.
- notification pool for notifications.
- critical transaction pool for core transactions.

Names are illustrative. Avoid over-allocating each pool such that total threads exceed CPU or memory limits.

### 5.2. Connection pool isolation

Separating connection pools per dependency prevents hung or exhausted connections in one pool from starving other flows.

Monitor:

- Active, idle, and pending connections.
- Borrow timeouts.
- Connection creation rates.
- Connection leaks.
- Query latency and server-side connection limits.

Total connections across all instances must fit within database limits. Separate pools do not create infinite capacity.

### 5.3. Queue isolation

Deferred work should use dedicated queues or separate quotas so notification/analytics backlogs do not block critical events. Define retention, maximum age, dead-letter policies, and replay behavior.

If sharing a broker, verify partitions, quotas, and consumer concurrency so one queue cannot monopolize broker capacity.

### 5.4. Bulkhead sizing

Each bulkhead's capacity should be based on:

- Expected concurrency and service time.
- Operation deadlines.
- Downstream capacity.
- Normal and peak traffic ratios.
- Operation priority.
- Headroom for recovery and retries.

Do not simply increase pool sizes to reduce queueing. Large pools can shift queues from the application onto the database and overload downstreams faster.

## 6. Circuit breaker: stopping calls to failing dependencies

A circuit breaker monitors call outcomes and temporarily stops new requests to a dependency when errors cross a threshold. This cuts wait times and protects resources.

### 6.1. States

- **Closed:** requests are permitted; the breaker monitors errors and latency.
- **Open:** requests are fast-rejected or routed to fallback per policy.
- **Half-open:** only limited probes are permitted to test again.

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Failure threshold reached
    Open --> HalfOpen: Cooldown elapsed
    HalfOpen --> Closed: Probe successes
    HalfOpen --> Open: Probe fails
~~~

### 6.2. Thresholds and observation windows

A breaker can rely on:

- Error rate in a sliding window.
- Consecutive failures.
- Timeout rate.
- Latency exceeding threshold.
- Outcomes by dependency or operation class.

Match thresholds to traffic volume. Under low traffic, error rates over a few requests fluctuate widely; minimum request counts or suitable windows may be needed.

### 6.3. Fallback when the breaker is open

Fallback must tie to the operation:

- Optional recommendations: omit or serve unexpired cached data.
- Notifications: write to outbox and return core transaction outcome.
- Analytics: defer events.
- Critical identity checks: reject operations needing verification if no valid evidence exists.
- Core database writes: never fake success if the transaction has not committed.

An open breaker does not itself determine which fallback is safe. That decision belongs to business policy.

### 6.4. Half-open and recovery storms

When a dependency just recovers, do not let all instances probe at once. Limit probe counts, add jitter, and ramp gradually once metrics stabilize.

Half-open probes should verify a representative function without causing unnecessary side effects. If write paths must be checked, use test data with clear cleanup.

### 6.5. Circuit breakers by dependency and operation

One dependency may serve operations of varying criticality. If all share a single breaker, failures on a minor endpoint can block critical endpoints. Conversely, overly granular breakers become hard to manage.

Choose boundaries by failure modes and call paths; monitor metrics separately per operation class.

## 7. Timeout, retry, and concurrency limit coordinating with isolation

Timeouts, retries, and concurrency limits must work together. Overly long timeouts hold resources; excessive retries raise load; unbounded concurrency can crash dependencies.

### 7.1. End-to-end deadlines

Each request carries a total deadline. Downstream timeouts must be smaller than remaining time so the application still has room for fallbacks and responses.

Do not let every layer retry independently without sharing deadlines. Gateway, service A, and service B retrying separately can multiply attempts.

### 7.2. Retry policy

- Retry recoverable transient errors.
- Use exponential backoff and jitter.
- Cap attempts and total duration.
- Retry only idempotent operations or those carrying idempotency keys.
- Never retry validation/authorization denials as if they were network errors.
- Enforce a shared retry budget per logical operation.

### 7.3. Concurrency limits

Limit concurrent calls to dependencies. When reached, bound queues or fast-reject per policy. Never use unbounded queues to hide saturation.

### 7.4. Backpressure

When a dependency falls behind, slow producer rates, pause consumers, or return retry-after errors where suitable. Backpressure must reach the load source; pausing one worker while upstream keeps sending endlessly merely grows backlogs.

### 7.5. Coordinating mechanisms

A flow can apply:

1. Deadlines to bound time.
2. Bulkheads to bound resources.
3. Circuit breakers to stop calling failing dependencies.
4. Retry budgets for transient errors.
5. Fallbacks or degraded behavior per operation.
6. Telemetry to guide recovery decisions.

Ordering and combination must match the framework; avoid placing retries inside breakers or breakers inside retries in ways that skew metrics and thresholds.

## 8. How do essential services keep operating?

To prove continuity, predefine the flows to preserve and their minimal dependencies.

### 8.1. Independent read paths

If the recommendation service fails while the catalog database and cache remain up, the catalog can return products and omit recommendations. Verify responses clearly mark optional degraded parts, latencies stay within SLO, and the failing backend is not repeatedly called.

### 8.2. Critical write paths

If the notification provider fails, order transactions can still commit and record notification events in the outbox within the same transaction. Workers send notifications once the provider recovers.

If the core database fails, order writes cannot report success merely because the API responds. Requests might enter a durable queue if semantics permit, yet must return clear accepted/pending statuses and guarantee idempotency.

### 8.3. Authentication and authorization

Identity is a security dependency. Continue only with valid policy-compliant proof, such as locally verifying tokens with trusted unexpired keys under allowed policies. Never convert identity errors into default allow.

### 8.4. Auditing and observability

Telemetry usually must continue even when business dependencies fail. Use bounded buffers, controlled sampling, and local health signals. If auditing is mandatory, provide a durable path or reject operations requiring audits when recording per policy is impossible.

### 8.5. Control plane and data plane

Some control-plane services can be unavailable while the data plane serves using current configs. Define how long stale configs/caches may be used, how stale state is detected, and stop conditions once freshness expires.

## 9. Designing degraded mode per function

Degraded mode describes the remaining capabilities available when one or more dependencies are unavailable.

### 9.1. Degraded behavior matrix

| Failing dependency | Constrained functionality | Functionality able to continue | Condition |
|---|---|---|---|
| Recommendation service | Personalization/recommendations | Catalog and checkout | Core data and auth remain healthy |
| Email provider | Immediate email sending | Order creation and outbox write | Outbox commits durably |
| Analytics pipeline | Analytical dashboards delayed | Core transactions | Events persisted/deferred per policy |
| Search index | Search may be stale | Detail reads from source of truth | Alternate read path exists with clear freshness |
| Identity provider | New logins/online introspection | Offline-permitted session/token validation | Keys/tokens/policies still valid |
| Core database | Core business writes | May serve static/public content | No false success for writes |

### 9.2. Fallbacks require bounds

Each fallback defines:

- Data source and trustworthiness.
- Maximum staleness.
- Tenant/region scope.
- Permitted usage duration.
- Metrics indicating fallback is active.
- Conditions for stopping fallback.
- Post-recovery reconciliation steps.

### 9.3. Response contracts

Clients must distinguish:

- Full success.
- Success with degraded auxiliary features.
- Accepted for asynchronous processing.
- Temporary rejection.
- Rejection due to policy or invalid input.

Do not return one generic success response for all states, as clients may assume the operation fully completed.

## 10. Testing fault isolation and continuity together

Each experiment must measure both the faulted component and essential services outside the fault scope.

### 10.1. Baseline

Before injecting faults:

- Run representative workloads for both critical and optional paths.
- Record goodput, latency, error rates, and resource utilization.
- Record dependency call rates and connection pool states.
- Check data invariants and side effects.
- Verify dashboards, alerts, and stop switches.

### 10.2. Inject faults

Pick one dependency and one failure mode:

- Hard timeouts or connection refusals.
- Elevated latency.
- Partial errors or HTTP 5xx.
- Network partitions.
- Rate limits or quota exhaustion.
- Dependency process restarts.
- Dependency failing on only a single endpoint.

Faults need explicit scope, duration, and rollback. Avoid faulting multiple dependencies simultaneously when the goal is isolating a single fault's blast radius.

### 10.3. Observing isolation

- Breakers transition properly.
- Bulkheads reach limits without exhausting shared resources.
- Requests to failing dependencies fail fast or use fallback.
- Queues stay bounded and do not grow infinitely.
- Retries stay within budget.
- Optional workloads do not steal critical-path resources.

### 10.4. Observing continuity

During the exact same fault window, run essential operations:

- Log in or verify identity per policy.
- Read core data.
- Create core transactions if mandatory dependencies remain healthy.
- Read statuses of committed operations.
- Write audits or outbox records per contract.

Verify goodput, latency, error rates, and invariants for each operation. Do not check only health endpoints.

### 10.5. Heal and recover

- Clear faults and verify the dependency is truly healthy.
- Transition breakers to half-open per policy.
- Ramp probes/traffic gradually.
- Drain queues and replay deferred work with idempotency.
- Reconcile data and side effects.
- Verify critical paths remain unaffected during recovery.

## 11. Reference scenario matrix

| ID | Fault | Isolation assertion | Essential continuity assertion |
|---|---|---|---|
| ISO-01 | Recommendation timeout | Recommendation pool/breaker isolates calls | Catalog still returns core data |
| ISO-02 | Email provider 5xx | Notification queue bounded, retry budget finite | Order commits and outbox keep working |
| ISO-03 | Slow analytics worker | Batch concurrency is capped | Transactional API preserves goodput |
| ISO-04 | Search index unavailable | Search fallback avoids unbounded calls | Detail reads from source of truth per policy |
| ISO-05 | Shared downstream saturation | Bulkheads stop app-wide pool exhaustion | Health and independent operations keep responding |
| ISO-06 | Identity introspection timeout | Identity calls are bounded | Protected operations honor fail-closed/freshness |
| ISO-07 | One tenant drives heavy load | Per-tenant quota/bulkhead bounds blast radius | Other tenants retain fair capacity |
| ISO-08 | Circuit breaker open | New calls to failing dependency blocked | Optional feature degraded, core path keeps SLO |
| ISO-09 | Queue backlog grows | Consumer concurrency capped | User-facing requests retain headroom |
| ISO-10 | Dependency just recovered | Half-open probes limited | Essential path avoids recovery storms |

## 12. Measuring blast radius and continuity

### 12.1. Blast radius

Measure:

- Number of affected operation classes.
- Number of affected tenants/regions/instances.
- Rate of requests failing due to the dependency.
- Shared resources consumed.
- Time from fault start until isolation takes effect.
- Number of secondarily impacted downstream dependencies.

Compare blast radius against design targets, not merely against total service counts.

### 12.2. Essential service SLIs

Define separate SLIs for each critical operation:

- Goodput of valid logical operations.
- Availability by operation class.
- p95/p99 latency.
- Error/timeout rates.
- Data invariant violations.
- Durable acceptance or commit confirmations.
- Recovery time and duration in degraded mode.

Do not merge all endpoints into one aggregate availability percentage when critical paths have different requirements from optional paths.

### 12.3. Isolation SLIs

- Calls blocked by breakers.
- Bulkhead saturation and rejected calls.
- Retry attempts per logical operation.
- Queue depth/age and overflows.
- Pending thread/connection pool requests.
- Fallback invocations and fallback age.
- Secondary failure counts.

### 12.4. Goodput instead of total responses

Total responses can include retries, fallbacks, or error responses. Goodput counts only operations completing correctly per contract. In fault tests, a system returning many HTTP 200s while generating duplicates or losing side effects still fails.

## 13. Pass/fail criteria

A test can be evaluated across these groups:

**Isolation passes when:**

- Faults affect only the targeted dependency/operation.
- Critical-path resource pools and queues are not exhausted.
- Breakers, timeouts, and concurrency limits act per policy.
- Retries do not amplify load beyond budget.
- No cascading failures escape permitted blast radius.

**Continuity passes when:**

- Independent essential operations sustain goodput within SLO.
- Critical writes never claim success before committing or durable acceptance per contract.
- Authentication/authorization are never relaxed.
- Data invariants and tenant boundaries hold.
- Degraded responses accurately reflect constrained features.

**Recovery passes when:**

- Dependency recovers and breakers close per probes/gates.
- Deferred work processes without loss or duplicates.
- Queues/backlogs return to target ranges.
- Caches/configs/policies converge per freshness rules.
- Essential-path SLIs stay steady after reopening optional paths.

Specific thresholds must derive from system SLOs and policies.

## 14. Example: notifications fail while orders keep working

Suppose the Order API writes orders to the database and emits notification events. The email provider is unavailable.

### 14.1. Expected design

1. Order API authenticates and checks permissions.
2. Within one database transaction, write the order and outbox event.
3. Commit the transaction.
4. Return order success per contract.
5. Notification worker reads the outbox and calls the email provider.
6. On provider failure, the breaker opens and the worker retries within budget.
7. The outbox holds events durably; queues do not grow infinitely.
8. Once the provider recovers, workers drain backlogs within limits.

### 14.2. Assertions

- Orders are created exactly once.
- Outbox events share the same transaction as orders.
- Email provider errors do not consume Order API threads/connections.
- Order goodput and latency remain within SLO.
- Notification backlogs are observable and age-bounded.
- Post-recovery, emails send per policy without duplicates.

### 14.3. Failure cases to test

- Database commits successfully, yet the worker crashes before sending.
- Email provider receives the request, yet the response is lost.
- Worker retries after visibility timeout.
- Outbox publisher replays the same event.
- Provider returns 429 or 5xx while backlogs drain.

Use idempotency keys or provider message IDs if available; otherwise, reconcile to confirm delivery state.

## 15. Example: recommendations fail while catalog keeps serving

Catalog API calls the product database and recommendation service. Recommendations are a soft dependency.

When recommendations time out:

- Circuit breaker stops new calls from waiting.
- Dedicated recommendation pool does not steal catalog threads.
- Catalog returns product data while omitting recommendations or using fresh cache.
- Responses indicate recommendations are degraded if required by contract.
- Product database sees no extra load from infinite retries.

Tests must verify catalog goodput, p99 latency, cache age, breaker state, and blocked call counts. After recovery, recommendations retry via half-open probes and refresh cache within limits.

## 16. Testing runbook

### Before running

1. Identify critical and optional operations.
2. Draw the dependency graph and shared resources.
3. Verify fault scope and isolated environment.
4. Capture baseline SLIs, resources, and data invariants.
5. Verify stop switches, owners, and rollbacks.
6. Prepare synthetic workloads per operation class.

### During execution

1. Inject one clearly scoped fault.
2. Verify the dependency actually fails.
3. Observe breakers, bulkheads, retries, and queues.
4. Run critical operations concurrently.
5. Verify goodput, latency, error rates, and data correctness.
6. Abort the test if blast radius exceeds bounds or invariants break.

### After execution

1. Clear the fault and verify dependency recovery.
2. Monitor half-open probes and traffic restoration.
3. Drain deferred work with bounded concurrency.
4. Reconcile databases, outboxes, queues, and external side effects.
5. Verify essential SLIs return to baseline.
6. Save timelines, dashboards, logs, and pass/fail outcomes.

## 17. Sample YAML test plan

~~~yaml
experiment:
  id: ESSENTIAL-CONTINUITY-009
  environment: isolated-reliability-test
  fault_target: notification-provider
  fault_mode: timeout
  duration_seconds: 180
operation_classes:
  essential:
    - create_order
    - read_order_status
  optional:
    - send_notification
    - publish_analytics
isolation:
  notification_bulkhead_concurrency: 4
  notification_retry_max_attempts: 3
  circuit_breaker_enabled: true
  queue_max_depth: 50000
assertions:
  order_goodput_within_slo: true
  order_duplicate_count: 0
  outbox_event_durable: true
  notification_backlog_bounded: true
  analytics_does_not_block_order: true
recovery:
  half_open_probe_limit: 2
  drain_concurrency_initial: 2
  require_backlog_decreasing: true
evidence:
  - critical_operation_goodput
  - dependency_breaker_state
  - bulkhead_pool_metrics
  - outbox_and_queue_reconciliation
  - recovery_timeline
~~~

Values are illustrative only. Pool sizes, retry budgets, queue bounds, and probe limits must rest on capacity tests, SLOs, and downstream quotas.

## 18. Evidence to collect

### Metadata

- Run ID, build/config revision, and environment.
- Failing dependency, fault type, scope, and duration.
- Operation classes and workload mix.
- Breaker/bulkhead configurations.
- Degraded mode start and end timestamps.

### Isolation evidence

- Breaker state transitions and blocked call counts.
- Bulkhead active/pending/rejected counts.
- Thread/connection pool usage.
- Retry counts and budget consumption.
- Queue depth, oldest age, and overflows.
- Downstream request rate during the fault window.

### Continuity evidence

- Goodput and latency per essential operation.
- Response statuses and degraded indicators.
- Database commit or durable acceptance references.
- Authentication/authorization results.
- Data invariants, duplicate counts, and tenant isolation.
- Critical-path resource headroom.

### Recovery evidence

- Dependency health and half-open probe results.
- Backlog drain rate and completion counts.
- Fallback age and cache freshness.
- Reconciliation report.
- Time for essential SLIs to return to target.

Artifacts must avoid containing tokens, secrets, or sensitive payloads. Use correlation IDs and reproducible test data to link evidence across services.

## 19. Common mistakes

- **Treating isolation as shutting down all requests:** optional paths may need stopping, yet independent critical paths must keep serving.
- **Sharing one pool across all dependencies:** one slow dependency can tie up all workers.
- **Opening breakers without verifying fallback:** requests may fail fast while business flows lack valid outcomes.
- **Using stale fallbacks indefinitely:** secondary data can become wrong or violate policy.
- **Failing open for identity:** preserving availability by granting access without proof.
- **Setting unbounded queues:** deferred work can exhaust memory or storage.
- **Retrying without budgets:** outages turn into retry storms.
- **Increasing pool sizes unboundedly:** load merely shifts onto the database.
- **Measuring only health endpoints:** fails to prove essential operations deliver goodput.
- **Measuring only total RPS:** retries and duplicates can inflate throughput artificially.
- **Skipping recovery tests:** newly recovered dependencies can be slammed by half-open probes and backlogs.
- **Skipping reconciliation of deferred work:** notifications or events can be lost or duplicated after the system returns.

## 20. Completion checklist

- [ ] Classified essential, critical, degradable, and deferred operations.
- [ ] Built dependency maps and identified hard/soft dependencies.
- [ ] Defined target blast radius for each fault.
- [ ] Bulkheads isolate resources between critical and optional workloads.
- [ ] Timeouts, retry budgets, and concurrency limits are bounded.
- [ ] Circuit breakers have clear thresholds, half-open probes, and fallbacks.
- [ ] Degraded mode preserves security, data integrity, and tenant isolation.
- [ ] Fault-injected each auxiliary dependency while running critical workloads.
- [ ] Essential goodput and latency are measured separately.
- [ ] Queues/backlogs have bounds, priorities, and recovery plans.
- [ ] No cascading failures exceed the blast radius.
- [ ] Verified deferred work and external side effects post-recovery.
- [ ] Evidence links fault timelines, isolation metrics, and business outcomes.

Contrasting fault isolation with continued essential service operation confirms that the system both caps blast radius and sustains critical functions. Both sides must be tested within the same fault window: failing dependencies are protected by bulkheads, timeouts, and circuit breakers, while essential operations preserve goodput, security, and data invariants per policy. After dependency recovery, deferred work and fallbacks must be reconciled controllably before closing out recovery.
