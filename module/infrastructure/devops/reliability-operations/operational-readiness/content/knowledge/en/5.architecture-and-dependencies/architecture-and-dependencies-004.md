# Assessing Cascading Impact When a Component Slows Down or Loses Connectivity

A service rarely runs in isolation. APIs, databases, brokers, identity services, payment systems, DNS, networks, and external providers all collaborate to deliver a business journey. When one component slows down or loses connectivity, the impact can spill past that component's boundaries: requests wait longer, threads and connections remain occupied, retries amplify load, queues pile up, and dependent services degrade as well. An Operational Readiness Review (ORR) must assess this chain of effects before promoting a service to production.

Within DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS, assessing architecture and dependencies answers critical operational questions: which components are essential, where failures can propagate into which journeys, how the team can detect and isolate impact, and whether the service can recover within committed limits. An architecture diagram is only the starting point. You must combine actual request flows, timeout/retry configurations, resource limits, telemetry data, failure scenarios, and drill results to reach trustworthy conclusions.

## 1. What Is Cascading Impact?

A cascading failure occurs when an outage or degradation in one component reduces the capacity of other components, expanding the scope or severity of the impact over time. The initial component may still be running yet responding too slowly; callers wait for results, hold resources, and generate extra requests. When many callers do this at once, the system can exhaust threads, connections, memory, or workers, subsequently breaking components that were initially healthy.

Distinguish three states:

- **Slow (degraded/slow):** The component still responds, but latency rises, throughput drops, or timeout rates climb. This state is easily underestimated because simple health checks may still report healthy.
- **Disconnected (unreachable/disconnected):** Callers cannot establish or maintain connections due to network faults, DNS, TLS, firewalls, service discovery, overload, or the target shutting down.
- **Unavailable:** The component stops fulfilling its function or cannot return valid results, even if its process is still running.

A component can transition between these states. For instance, an overloaded database slows queries; connection pools fill up, causing API timeouts; client retries increase requests; the database becomes even more overloaded and eventually unavailable. Monitoring only process liveness can hide degradation until users are impacted.

Cascading impact is not purely technical. It can prevent customers from completing transactions, leave data out of sync, block staff from working, or deprive operations of visibility and control over the system. Therefore, describe consequences in terms of business journeys and time, not solely pod counts or HTTP status codes.

## 2. Mapping the Actual Architecture and Dependencies

Before analyzing incidents, identify the components participating in critical journeys. A useful dependency map shows:

- Providers of functionality and consumers of that functionality.
- Call or data direction, protocol, and interaction type.
- Synchronous and asynchronous dependencies.
- Ownership boundaries: internal teams, shared platforms, or external vendors.
- Observation points, resource limits, and error-handling mechanisms.
- Business journeys impacted if a dependency degrades.

Do not rely solely on deployment diagrams to document dependencies. Two services running on separate clusters can still share DNS, an identity provider, a network zone, or a database. A background job off the request path can share a connection pool or worker capacity with a live API. Shared dependencies like these often create a larger blast radius than anticipated.

### Categorizing Dependencies

| Dependency Type | Examples | What to Clarify |
|---|---|---|
| Synchronous runtime | HTTP/gRPC APIs, database queries, identity service calls | Timeouts, retries, connection pools, latency budgets, and fallbacks |
| Asynchronous | Message brokers, event streams, task queues | Durability, backlogs, consumer lag, replay, dead-letter queues, and idempotency |
| Shared infrastructure | DNS, networking, load balancers, service mesh, storage, compute | Failure domains, shared limits, redundancy, and detection methods |
| Security and identity | Identity providers, secrets managers, KMS, certificate authorities | Behavior on token/cert expiration, caching, emergency access, and rotation |
| Data and storage | Databases, caches, object storage, search indices | Consistency, stale data, failover, backups, and recoverability |
| External | Payment gateways, email/SMS providers, SaaS APIs | Vendor SLAs/limits, rate limits, timeouts, fallbacks, and support contacts |
| Operational | Monitoring, alerting, deployment control planes, artifact registries | How to detect, deploy, or roll back if operational tooling is lost |

For every dependency, record a clear owner and contact channel. A dependency lacking an owner or support details is an operational risk, even when currently stable.

### Identifying Direct and Indirect Dependencies

Direct dependencies are components a service calls or uses directly. Indirect dependencies sit behind an intermediary component. For example, Order API calls Inventory API; Inventory API queries a database and calls Identity Service. When Identity Service slows down, Order API can be affected even though it does not call identity directly.

Diagrams should show at least the critical paths. For large architectures, map per journey and decompose down to technical dependencies. Avoid packing every component into one giant diagram where readers cannot spot the critical path.

~~~mermaid
flowchart LR
    U[Customer] --> W[Web / Mobile]
    W --> O[Order API]
    O --> I[Inventory API]
    O --> P[Payment API]
    O --> D[(Order Database)]
    O --> B[Event Broker]
    B --> F[Fulfillment Service]
    I --> ID[Identity Provider]
    P --> PG[Payment Gateway]
    F --> N[Notification Provider]
~~~

This diagram illustrates an order flow. When assessing a live system, add data direction, ownership boundaries, timeouts, retries, pools, queues, failure domains, and shared components.

## 3. Identifying Critical Path, Blast Radius, and Criticality

The critical path is the chain of steps a business journey must complete to produce the desired outcome. A dependency on the critical path can typically block the journey directly. A dependency off the critical path can still cause impact if it shares resources or performs essential follow-up work.

Blast radius is the scope of users, functions, data, or systems impacted when a component fails. To estimate blast radius, evaluate:

1. How many services and consumers depend on the component?
2. Is the component shared across multiple products, regions, or tenants?
3. Do requests traverse the component in all cases or only for specific features?
4. Does failure cause data loss, corrupt data, delay processing, or only degrade UX?
5. Can affected tenants, routes, regions, or request types be isolated?
6. Upon recovery, will backlogs or retries create a second wave of load?

Do not judge dependency criticality solely by connection count. A dependency with few callers on the payment journey may be more critical than one called by many systems that has caching and a fallback. Combine role in the journey, impact severity, substitutability, recovery time, and uncertainty.

### Sample Dependency Table

| Component | Relationship to Service | Impacted Journeys | Criticality | Owner / Support |
|---|---|---|---|---|
| Inventory API | Synchronous, stock check | Ordering | High if stock cannot be confirmed | Inventory Team |
| Payment Gateway | External, transaction confirmation | Payment | High; must avoid unknown transaction states | Payment Provider |
| Order Database | Persist order state | Ordering, lookup | Very high; affects data integrity | Data Platform Team |
| Event Broker | Asynchronous, order handoff | Order fulfillment | High; may delay if backlog grows | Messaging Team |
| Notification Provider | Send email/SMS | Status notifications | Potentially medium if notifications can be deferred | Integration Team |

Criticality ratings in the table are examples and must be confirmed against real journeys and policies. Never assume notifications are always low criticality: in some services, notifications are the channel for transaction confirmation or security alerts.

## 4. Mechanisms That Propagate Failures

Understanding propagation mechanisms helps teams pinpoint the right control points. Incidents typically combine multiple mechanisms rather than a single cause.

### Rising Latency Exhausts Caller Resources

When requests wait longer on a dependency, threads or event loops, connections, memory, and request slots are held longer. By Little's Law, under steady traffic, concurrent requests scale with throughput multiplied by average processing time. If latency rises multiple-fold while traffic stays constant, in-flight requests rise too, filling pools or concurrency limits.

For example, Order API normally finishes requests in 100 ms, but Inventory API begins responding in 4 seconds. Order API handlers wait longer; if connection or worker pools have small caps, new requests queue or get rejected even though Order API has no internal bugs.

### Misaligned Timeouts Keep Requests Waiting Too Long

Timeouts across clients, gateways, services, and databases must follow a consistent time budget. If the gateway times out after 2 seconds while the service waits 10 seconds on a dependency, backend work holds resources long after the client has given up. Conversely, timeouts that are too short drop valid requests during peak load.

For a request crossing sequential dependencies, total latency can equal the sum of step durations plus overhead. Each dependency needs a budget fitting the overall deadline. For parallel calls, completion time is usually governed by the slowest branch and aggregation logic.

### Retries Amplify Load

Retries can recover from transient glitches, yet when many clients retry concurrently, load on the dependency spikes just as it is struggling. If retries happen across multiple layers, a single external request can spawn many internal requests. For instance, three layers each retrying twice can multiply initial calls several-fold depending on implementation.

Unbounded retries, immediate retries, or retries on non-recoverable errors can turn a brief blip into a broad outage. Retry only likely transient errors, cap attempts, use exponential backoff with jitter, enforce a retry budget, and respect remaining deadlines. For writes, enforce idempotency keys or mechanisms ensuring duplicate handling is safe.

### Queues and Workers Back Up

In asynchronous architectures, consumers processing slower than producers generate messages cause backlogs to grow. Without queue caps or proper retention, backlogs consume storage, stretch processing times, and expire events. When consumers recover, draining a backlog too aggressively can overload databases or downstream APIs.

Track queue depth alongside oldest message age, consumer lag, ingress/egress rates, and dead-letter rates. Watching message count alone can miss a small queue holding messages that have waited past their deadline.

### Connection Pools and Shared Resource Limits

A slow dependency holds connections longer, exhausting pools. Unrelated requests sharing the same pool get blocked too. The same happens with thread pools, file descriptors, CPU, memory, ephemeral ports, or vendor API quotas.

Bulkheads partition pools or concurrency by dependency, tenant, or job type so one request group cannot starve others. However, splitting pools too finely causes early rejections; size limits based on actual load, latency, and capacity.

### Failover Shifts Load onto Remaining Capacity

When a replica or zone fails, traffic shifts to surviving replicas. If the system was already running near full capacity, the remainder can overload and fail sequentially. That is why you must test partial-capacity loss, not only normal load.

Failover can also induce split-brain, data loss, or duplicate writes if leader election, fencing, and consistency are improperly designed. Never assume having multiple replicas guarantees safe failover.

### Post-Recovery Retry Storms

Right as a dependency comes back online, thousands of queued or retrying requests can flood in together. Without ramp-up, rate limits, or concurrency caps, the dependency overloads again. Recovery plans must cover the recovery phase, not just initial fault detection.

## 5. Analyzing Slowness and Connectivity Loss Separately

### When a Dependency Slows Down

Check:

- How p50/p95/p99 latencies shifted, and on which endpoints or operations?
- Do callers time out at the deadline, or keep holding resources after external callers gave up?
- Are request concurrency, queues, thread pools, and connection pools climbing abnormally?
- Are retries rising, occurring across multiple layers, or firing in synchronized intervals?
- Can the service return cached/stale data, drop non-essential features, or shed load?
- Is only one tenant, region, or request type affected, or the entire service?

Slowness typically calls for controlled degradation: concurrency limits, aligned timeouts, circuit breakers, bulkheads, freshness-bounded caches, or disabling secondary features. Fallbacks must uphold business semantics. Showing stale stock counts might be acceptable on a catalog page, whereas confirming an order using stale stock data can cause overselling.

### When a Dependency Loses Connectivity

Distinguish root causes:

- DNS resolution failure or service discovery returning stale endpoints.
- TCP connection failure, resets, or firewall blocks.
- TLS handshake, certificate, or mTLS failures.
- Non-existent endpoint, load balancer fault, or all replicas unhealthy.
- Expired credentials, unissued tokens, or revoked permissions.
- Dependency stopped, overloaded, or enforcing rate/connection limits.

Each cause requires different diagnostics. Do not conclude every connection error means "service down". Telemetry must log the target endpoint or dependency, error class, connect duration, processing duration, retry count, and trace context without exposing secrets or sensitive data.

When a dependency is unreachable, define behavior per request type: fail fast, enqueue, serve from cache, fail over to a backup provider, or continue degraded. Not every function has a safe fallback. For monetary writes or state mutations, an "unknown outcome" response needs reconciliation rather than infinite retries.

## 6. Control Patterns to Limit Propagation

No single mechanism solves every failure. Combine prevention, detection, isolation, controlled degradation, and recovery.

| Mechanism | Purpose | What to Verify |
|---|---|---|
| Timeout / deadline | Bound wait time and resource retention | Layered timeouts align with overall deadline; requests cancel cleanly |
| Controlled retry | Overcome transient errors | Retry only eligible errors, with backoff/jitter, retry budget, and idempotency |
| Circuit breaker | Stop calling a failing dependency temporarily | Open/close thresholds, half-open probes, metrics, and fallback behavior |
| Bulkhead | Isolate resources across dependencies or request types | Separate pools/concurrency, caps, and behavior when pool is full |
| Rate limiting | Cap inbound or outbound traffic | Keys per tenant/client, limit-exceeded responses, downstream protection |
| Backpressure | Signal callers to slow down when system falls behind | Producers/consumers throttle rates without unbounded accumulation |
| Bounded queue | Cap backlog and memory/storage growth | Capacity, retention, overflow policy, and message age alerts |
| Load shedding | Reject low-priority work early to preserve critical path capacity | Business priorities, clear responses, avoid dropping critical work |
| Cache / fallback | Reduce dependency or keep limited functionality | Freshness, stale policy, consistency, conditions prohibiting fallback |
| Redundancy / failover | Keep serving when an instance/zone/provider fails | Failure domains, remaining capacity, fencing, data, and failback |
| Graceful degradation | Preserve core functionality | List of droppable features, UI/API behavior, user messaging |
| Idempotency / deduplication | Prevent duplicate execution on retries or replays | Keys, retention duration, uniqueness scope, reconciliation |

### Timeouts and Deadlines

Set deadlines at the request boundary and propagate remaining time down to internal calls where supported by the framework. Never let individual layers set timeouts longer than the total time users will tolerate. When a deadline expires, cancel cancellable work and release resources. For operations that cannot be safely canceled, track outcomes and reconcile.

### Retries with Backoff and Jitter

A common strategy increases wait intervals between attempts and adds jitter so clients do not retry in lockstep. Retries must be bounded and applied only to likely transient errors. Never retry validation errors, invalid permissions, or writes lacking idempotency. Avoid simultaneous retries at every layer due to load multiplication.

### Circuit Breakers and Bulkheads

A circuit breaker opens when error rates or timeouts breach a threshold, preventing callers from adding load to the dependency. After a cooldown, probe requests test recovery in half-open state. Thresholds should avoid tripping too aggressively or opening too slowly after caller resources are already exhausted.

Bulkheads separate resource limits per dependency or request class. For example, notification calls must not consume workers serving order placement. When a pool fills, the system rejects cleanly or queues within limits instead of stalling every request.

### Backpressure and Bounded Queues

Producers need to know when consumers cannot keep pace. They can slow down, pause intake, reject requests, or write to bounded queues. Define overflow policies when queues fill: reject, persist durably, move to dead-letter, or drop non-essential events. Never silently drop critical events without reconciliation.

### Fallbacks and Graceful Degradation

Fallbacks must preserve contracts and business semantics. Options include:

- Returning cached data with timestamps and stale indicators if business rules permit.
- Hiding or temporarily disabling non-essential features.
- Queuing work durably and informing users of delayed processing.
- Returning a retryable error to clients with clear guidance.
- Failing over to a backup provider if data, security, and consistency are preserved.

Never return a fake success when work was not performed. Never rely on stale caches to confirm transactions where current accuracy is mandatory.

## 7. Designing Behavior for Synchronous and Asynchronous Dependencies

### Synchronous Flows

For HTTP/gRPC calls or database queries, requests typically wait directly for results. Check total deadlines, per-dependency timeouts, concurrency, pools, retries, and fallbacks. Sequential calls must divide the latency budget across steps. Parallel calls must handle one slow branch while other branches finish.

For example, checkout calls Inventory, Pricing, and Payment. If Inventory slows down, the system should not hold requests indefinitely. However, if Payment already accepted a transaction and the response was lost, retries must rely on idempotency keys and status inquiry workflows to avoid double charging.

### Asynchronous Flows

With message brokers or queues, producers and consumers are decoupled in time yet still coupled on schemas, durability, throughput, and operations. Clarify:

- Who owns the topic/queue, schema, and retention?
- When is a message acknowledged: on receipt, on durable write, or after processing?
- Can consumers process duplicates; how long are idempotency keys or deduplication records retained?
- What maximum backlog and message age still meet business requirements?
- Who monitors and handles the dead-letter queue?
- During replay, is rate limiting enforced to prevent overloading downstream systems?
- If the broker disconnects, does the producer halt, buffer, or write to an outbox?

A transactional outbox synchronizes business data writes with event emission: the application writes business state and an outbox record in the same transaction, then a publisher relays the event to the broker. This pattern does not eliminate duplicates on its own; consumers still need idempotency and duplicate handling.

### Example Asynchronous Failure Flow

Suppose Order API writes an order successfully while the broker is temporarily unavailable. If the app writes the database and tries publishing once, the event can be lost. If it retries unboundedly, threads and connections remain held. A design with an outbox, backoff retries, alerts on unpublished record age, and idempotent consumers keeps the system safer. ORR requires evidence that backlogs can be replayed, processed in order where needed, and do not create duplicate orders or jobs.

## 8. Evaluating Shared Component Failures and Failure Domains

A shared component can create a wide blast radius. For example, many services may rely on the same DNS resolver, secrets manager, or identity provider. If that dependency fails, services can lose the ability to connect or authenticate simultaneously, even if each service has multiple replicas.

Identify failure domains:

- **Process/container:** A single process or pod fails.
- **Node/host:** A server or worker node fails.
- **Zone/rack:** An infrastructure zone or network group fails.
- **Region:** A geographic region or control plane fails.
- **Network/DNS/identity:** Shared foundational services fail.
- **Provider/account/quota:** A vendor, account, or shared limit is affected.
- **Data/control plane:** Central configuration, orchestration, or data systems fail.

Redundancy matters only when copies do not share a common failure cause. Two replicas across two zones can still depend on the same DNS, credentials, KMS key, or quota. Identify both technical failure domains and administrative boundaries.

For each shared dependency, ask:

1. Is there genuinely independent redundancy?
2. Does the backup have enough capacity when taking full shifted load?
3. Is data or state synchronized, and is there split-brain risk?
4. Have detection and failover mechanisms been tested?
5. If both primary and backup fail, which functions must stay up?
6. Which team has authority and capability to execute failover/failback?

Do not assume a vendor SLA guarantees the application will self-heal. An SLA describes vendor commitments under contract terms; your service architecture and runbooks must still handle timeouts, limits, notifications, and recovery.

## 9. Measuring and Observing Cascading Impact

To spot cascading effects before users report outages, combine experience metrics, component metrics, and resource signals.

### Key Metrics to Track

| Category | Suggested Metrics | Signals to Watch |
|---|---|---|
| Experience | Journey completion rate, request success, p95/p99 latency | Users failing or waiting too long |
| Dependency | Per-dependency latency, timeouts, connection errors, retry counts | A dependency degrading before the main service |
| Caller resources | Active requests, thread/worker saturation, connection pool usage, CPU/memory | Caller holding resources and rejecting new requests |
| Queues | Depth, oldest message age, consumer lag, ingress/egress throughput, DLQ | Backlog accumulating or processing falling behind |
| Resilience | Circuit state, rejected requests, fallback counts, shed load | Isolation or degradation controls activating |
| Infrastructure | DNS errors, TLS handshakes, network retransmits, connection resets | Faults at the connectivity layer or shared platform |
| Recovery | Failover duration, replay rate, restore duration, duplicate count | Recovery actions causing secondary impact |

Track metrics per dependency and per journey. Service-wide aggregates can mask a single slow downstream service. Distributed tracing helps pinpoint which span consumes time and which components requests visit, provided sampling, retention, and data protection are appropriate.

Logs should include correlation/trace ID, dependency name, operation, error class, timeout/retry count, and connect/processing durations. Never log tokens, passwords, secrets, card data, or sensitive payloads. Identifiers must suffice for investigation while complying with data policies.

### Symptom-Based and Cause-Based Alerts

Symptom-based alerts reflect impacted users or journeys, such as dropping checkout success rates. Cause-based alerts point to dependency timeouts, pool saturation, or rising queue age. Both are needed:

- Symptom alerts quantify business impact and trigger response.
- Cause alerts narrow down which component triggered the issue.

Avoid alerting on every retry or isolated error when no action is needed. Prioritize signals with clear impact, trends, and actionable thresholds. For critical dependencies, alerts should link to owners, runbooks, and first checks.

## 10. Failure Scenario Analysis and Isolation Testing

A dependency map has value only when used to test scenarios. Select risk-based scenarios and specify:

- Initial failing component and failure mode: slow, disconnected, erroring, corrupt data, or overloaded.
- Potentially affected journeys and consumers.
- Protection mechanisms that must engage.
- Metrics/alerts that must change and who receives them.
- User-visible behavior.
- Recovery conditions for backlogs or in-flight requests.
- Evidence to retain after testing.

### Sample Scenario Matrix

| Scenario | Potential Impact | Controls to Verify | Evidence |
|---|---|---|---|
| Inventory API latency spike | Order API holds requests, pool fills, checkout slows | Deadlines, bulkheads, circuit breakers, business fallback | Traces, pool metrics, checkout results, and alerts |
| Database connectivity loss | Read/write requests fail; write outcomes may be unknown | Timeouts, safe retries, failover, reconciliation, recovery | Failover results, data integrity, recovery time |
| Broker unavailable | Unpublished events; outbox/backlog grows | Durable outbox, bounded retries, message age alerts | Outbox age, replay tests, duplicate handling |
| Payment Gateway slow | Unknown whether transactions processed | Idempotency, status inquiry, deadlines, reconciliation | Timeout tests after gateway received transaction |
| DNS or identity provider failure | Multiple services unable to connect/authenticate | Bounded cache, redundancy, token lifecycle, break-glass | Resolution/auth tests, logs, escalation procedure |
| Single zone loss | Surviving replicas absorb higher load | Capacity headroom, failover, load limits | Zone-loss game day, latency, error rates |
| Slow consumer | Queue grows, data arrives late | Bounded queues, backpressure, scaling, DLQ | Message age, consumer lag, replay/rate limits |

### Executing Tests Safely

Fault injection or game days can test how the system responds when a dependency slows or disconnects. Tests require scope, owner, schedule, environment, blast-radius limits, stop conditions, and a recovery plan. Start in representative test environments; test in production only with approvals, controls, and clear abort mechanisms.

Example tests:

- Inject bounded latency into a dependency and confirm deadlines/circuit breakers engage.
- Block connectivity from a service to a test endpoint and verify responses, alerts, retries, and resource release.
- Stop a consumer to observe queue age, backlog, alerts, and scaling recovery.
- Simulate losing a replica or zone in an appropriate environment to verify remaining capacity.
- Have a provider return rate-limit errors to confirm backoff without retry storms.

Never cause widespread outages or destroy data just to prove resilience. Every test needs a hypothesis, success criteria, observer, and stop plan. If the system lacks guardrails to test safely, record and address that as a finding.

## 11. Runbooks for Slow or Disconnected Dependencies

Runbooks must help on-call engineers determine impact, isolate the issue, and coordinate with the right owners. Generic advice like "check service" is insufficient for cascading incidents.

### Reference Response Sequence

1. **Confirm symptoms:** Check journey SLIs, error rates, latency, and onset time.
2. **Isolate the dependency:** Use traces, per-dependency metrics, connection logs, and relevant component dashboards.
3. **Assess blast radius:** Identify impacted consumers, tenants, regions, functions, and request types.
4. **Stop propagation:** Inspect retries, concurrency, pools, and queues; apply rate limits, load shedding, circuit breakers, or feature flags per approved runbooks.
5. **Coordinate with owners:** Engage dependency owners or vendors with timestamps, trace IDs, error classes, and impact scope.
6. **Recover under control:** Reopen traffic or replay backlogs at bounded rates; watch for retry storms and downstream load.
7. **Verify results:** Check SLIs, data integrity, in-flight transactions, duplicates, queue age, and user feedback.
8. **Document and learn:** Save timeline, decisions, impact, evidence, and preventive actions.

### Information Runbooks Must Include

| Field | Content |
|---|---|
| Trigger conditions | Alerts, SLIs, or user symptoms |
| Related dependencies | Name, endpoint/service, owner, and contact channel |
| Confirmation signals | Metrics, traces, logs, and common errors |
| Impact scope | Consumers, journeys, regions, and potentially affected data |
| Isolation actions | Circuit breakers, rate limits, feature flags, routes, or queue policies |
| Execution authority | Who is permitted to modify limits or trigger failover |
| Recovery actions | Recovery order, ramp-up, replay, and reconciliation |
| Stop conditions | Thresholds requiring rollback or escalation |
| Post-recovery verification | SLIs, data, backlogs, transactions, and notifications |

Never embed credentials or secrets directly in runbooks. Link to secure access procedures and verify on-call permissions before handoff.

## 12. Evidence Required in an Operational Readiness Review

ORR must demonstrate that the team understands dependencies, knows the impact when they fail, and can control the situation. Static architecture docs are not enough.

| Topic | Evidence to Review | Evaluation Question |
|---|---|---|
| Dependency map | Flow diagrams, dependency list, owners, and failure domains | Are direct, indirect, and shared dependencies known? |
| Critical path | Journeys, request paths, data, and mandatory steps | Which components can block critical journeys? |
| Timeouts/retries | Actual configs, deadlines, retry policies, idempotency | Is there risk of unbounded waiting or load amplification? |
| Isolation | Circuit breakers, bulkheads, rate limits, bounded queues | Can one failing dependency exhaust another service's resources? |
| Degradation/fallbacks | API contracts, cache policies, feature flags, UI behavior | Do fallbacks preserve business semantics and data integrity? |
| Capacity/failover | Load tests, headroom, failover tests, quota limits | Can remaining capacity handle load after losing one failure domain? |
| Async processing | Queue depth/age, DLQ, replay, outbox, deduplication | Can backlogs grow unboundedly or replays create duplicates? |
| Observability | Dashboards, traces, logs, alert tests, owners | Can the failing component and user impact be identified? |
| Incident readiness | Runbooks, on-call schedules, escalation, game days | Can the team isolate and recover in tested sequence? |
| Recovery/data integrity | Restores, reconciliation, RTO/RPO where applicable | Are data and transaction states consistent after recovery? |

Each piece of evidence must match the target service, version, environment, and timeframe. If architecture or configs change significantly after testing, determine which evidence must be re-run.

### Minimum Readiness Criteria for Critical Dependencies

For every dependency on the critical path or with a large blast radius, the team needs:

- Confirmed owner and support channel.
- Documented behavior on slowness, timeouts, and connectivity loss.
- Known resource limits and retry policies.
- Ways to detect journey impact.
- Isolation controls or an explicit rationale for why they are unnecessary.
- Business-appropriate fallback/degradation behavior.
- Recovery, replay, or reconciliation paths if data or work is interrupted.
- Test or drill results commensurate with risk.

If a critical dependency lacks an owner, failure handling, or observability, ORR should record a blocker/risk per policy and escalate to authorized decision-makers.

## 13. Comprehensive Example: Slow Inventory API Degrading Checkout

Suppose an online store's checkout calls Order API. Order API calls Inventory API to confirm stock and Payment API to process payment. Inventory API normally responds in 80 ms, but suddenly spikes to 5 seconds.

**Initial phase:** Inventory API still returns responses, so health checks report healthy. Order API holds requests waiting on stock. Active requests and connection pools climb, and checkout p95 rises. Users start resubmitting requests because the UI responds slowly.

**Propagation phase:** Concurrent client retries increase requests. Some retries occur at both gateway and service layers, turning one user action into multiple Inventory calls. Order API's pools fill up, slowing other requests as well. Payment may process some transactions while overall responses time out, leaving transaction status unknown to clients.

**Signals to observe:** Inventory p95/p99 latency, per-dependency timeouts, retry counts, active requests, pool utilization, checkout success rate, Payment transaction status, and count of requests with unknown outcomes.

**Controls:** Overall checkout deadline; Inventory timeout shorter than overall deadline; bounded retries with backoff/jitter and no retries on writes lacking idempotency; bulkhead for Inventory calls; circuit breaker when the dependency degrades; clear user messaging when stock cannot be confirmed. For Payment, use idempotency keys and query transaction status before retrying.

**Recovery:** Once Inventory stabilizes, close the circuit via half-open state, ramp traffic gradually, and monitor pools and retries. Reconcile payments with unknown outcomes, check for duplicate orders, and verify inventory state. Do not stop at confirming all pods are healthy.

ORR for this scenario requires evidence that the team tested a slow Inventory scenario, observed the impact, verified circuit breakers and bulkheads operated, confirmed alerts reached the right on-call engineer, and proved payment handling avoided duplicate transactions. Without evidence for these points, polished architecture diagrams or functional tests alone cannot prove readiness.

## 14. Sample Dependency Assessment Record

Use the following template to record a critical dependency and its failure scenarios. Adjust fields to match your actual architecture and governance process.

~~~yaml
dependency_assessment:
  service: "Order API"
  dependency:
    name: "Inventory API"
    type: "synchronous_http"
    owner: "Inventory team"
    critical_journeys:
      - "Checkout"
  contract:
    operation: "Check available stock"
    timeout_ms: 800
    retry:
      max_attempts: 2
      backoff: "exponential_with_jitter"
      idempotent: true
  failure_modes:
    - mode: "slow_response"
      impact: "Checkout latency increases; requests may hold connections"
      controls:
        - "Deadline propagation"
        - "Bulkhead"
        - "Circuit breaker"
    - mode: "connection_lost"
      impact: "Unable to confirm inventory"
      controls:
        - "Bounded retry"
        - "Fail fast"
        - "Clear user-facing response"
  observability:
    metrics:
      - "dependency_latency"
      - "dependency_timeout_rate"
      - "retry_count"
      - "checkout_success_rate"
    alert_owner: "Application on-call"
  recovery:
    runbook: "[verified runbook link]"
    reconciliation: "Check orders in unknown state"
  evidence:
    - "Latency injection test"
    - "Circuit breaker test"
    - "Alert delivery test"
  open_risks:
    - "Confirm capacity when one zone is lost"
~~~

The timeout values, retry counts, and owner names in this example are not default recommendations. Derive them from business deadlines, observed latency, system capacity, provider policies, and testing. Do not copy sample configurations into production without evaluation.

## 15. Common Mistakes

**Mapping only service-to-service calls.** Diagrams omitting DNS, identity, networking, quotas, secrets managers, or shared connection pools underestimate blast radius. Include infrastructure, data, and operational dependencies.

**Checking only whether a dependency is up.** A dependency returning success too slowly can still exhaust caller resources. Track latency distributions, timeouts, and concurrency, not only availability.

**Retrying every error.** Unbounded retries or multi-layer retries amplify load. Classify errors, cap attempts, and use backoff/jitter, deadlines, and idempotency.

**Assuming replicas are enough.** Replicas can share a failure domain or lack capacity on failover. Test partial-capacity loss and verify data, fencing, and failback capability.

**Fallbacks returning semantically wrong data.** Stale cache data may fit catalog browsing but not balance or stock confirmation. Define explicitly when stale data is permitted.

**Monitoring only queue depth.** A small queue can still hold aged messages. Track oldest message age, consumer lag, throughput, and DLQ.

**Restoring full load immediately.** Upon dependency recovery, retries and backlogs can trigger a fresh overload. Use controlled ramp-up, rate limits, and throttled replay.

**Runbooks lacking permissions and owners.** Procedures fail if on-call engineers lack permissions or do not know whom to call. Verify access rights and run handoff drills.

**Using functional tests to claim resilience.** Tests passing against healthy dependencies do not prove tolerance for latency, connection loss, or partial failure. Run failure scenarios matching real risks.

## 16. Checklist to Conclude Cascading Impact Assessment

Before ORR declares the service ready, confirm:

- The dependency map covers direct, indirect, shared, and external dependencies.
- Critical paths, blast radius, failure domains, and owners are identified.
- Dependency slowness, connectivity loss, and recovery scenarios are analyzed separately.
- Timeouts/deadlines, retries, concurrency, and connection pools have appropriate limits.
- Circuit breakers, bulkheads, rate limits, backpressure, or load shedding are selected by risk and verified where needed.
- Fallbacks/degradation preserve business semantics and do not create invalid data.
- Queues are bounded; backlogs, message age, DLQ, replay, and duplicates are managed.
- Failover has adequate capacity, independent failure domains, and safe failback procedures.
- Dashboards, traces, logs, and alerts surface both user symptoms and dependency causes.
- Runbooks specify owners, execution permissions, isolation actions, recovery, and data verification.
- Test scenarios define hypotheses, success criteria, impact limits, and archived results.
- Open risks have owners, mitigations, deadlines, and sign-off from authorized approvers.

When a critical component slows down or disconnects, the organization must know how far the impact spreads, how to stop propagation, and how to recover without triggering secondary failures. Assessing these questions with real evidence gives ORR a sound basis for launch decisions and equips operations to take over the service with clear understanding of its dependencies.
