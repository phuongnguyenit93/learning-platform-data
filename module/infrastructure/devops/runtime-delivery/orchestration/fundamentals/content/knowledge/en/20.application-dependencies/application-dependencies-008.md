# Controlling Cascading Impact When a Shared Service Fails

An application typically depends on multiple shared services such as DNS, an identity provider, databases, caches, message brokers, API gateways, or storage systems. When a dependency fails, the impact can spread well beyond the workload calling it directly. Requests hang, retries spike, connection pools exhaust, queue backlogs swell, and other services run out of resources to continue serving. This is a cascading failure.

Inside a Kubernetes cluster, running multiple replicas does not automatically eliminate this risk. If all replicas rely on a single database, a single DNS resolver, or a single identity provider, that dependency remains a shared point of failure. Worse, unbounded autoscaling and retries can aggravate the incident by sending even more connections and requests to an already overloaded component.

The goal of resilience design is to identify critical dependencies, determine the blast radius, contain failure propagation, and maintain essential capabilities in a controlled degraded mode. This requires combining application architecture, timeouts/retries, circuit breakers, bulkheads, backpressure, health checks, and observability across the dependency graph.

## 1. Shared dependencies and cascading impact

A dependency is any component a workload needs to complete part or all of its functionality. Dependencies may live in the same namespace, another namespace, another cluster, or outside the organization.

Consider an e-commerce system flow:

- Web/API calls an identity provider to authenticate users.
- Order API reads from and writes to the orders database.
- Order API calls the inventory service to reserve stock.
- Payment service calls an external payment provider.
- Services publish events through a message broker.
- Workers consume events and update order statuses.
- Workloads share DNS, ingress, secrets, and the observability platform.

A shared service can have a large number of consumers. When it fails, multiple branches in the dependency graph can be impacted simultaneously.

### 1.1. Dependency graph

A dependency graph describes which components call or require which other components. Record both direct and indirect dependencies:

| Consumer | Dependency | Role | If dependency fails |
| --- | --- | --- | --- |
| Order API | Identity provider | Authenticate requests | Logins/token refreshes fail; existing sessions may keep working depending on token verification |
| Order API | Order database | Persist orders | Cannot create or update orders; write requests must fail safely |
| Order API | Inventory service | Check/reserve stock | Checkout may not complete; can enter a pending state if business rules permit |
| Payment service | Payment gateway | Process transactions | Transaction outcome unknown if timeout occurs after gateway received request |
| Worker | Message broker | Receive jobs | Queue backlog grows, processing time extends |
| Multiple workloads | Cluster DNS | Resolve service names | New dependency connections fail even though Pods and Services still exist |
| Multiple workloads | Shared cache | Read hot data | Latency and database load can spike when cache drops |

Do not just list dependency names. Know:

- Which consumers use it and for which business flows.
- Protocol, endpoint, port, and authentication method.
- Call frequency, concurrency, timeouts, and retry policies.
- Whether the dependency is synchronous or asynchronous.
- Whether caches, queues, fallbacks, or standby replicas exist.
- Who owns the service and the incident runbook contact.
- Which SLIs/SLOs show the dependency is impacting consumers.

### 1.2. Blast radius

Blast radius is the scope of workloads, users, data, or functions affected when a component fails. A dependency with many consumers, few alternatives, and placement on critical functional paths typically has a large blast radius.

Evaluate across dimensions:

| Dimension | Question |
| --- | --- |
| Consumer scope | How many services, namespaces, or teams use this dependency? |
| Criticality | Does the dependency sit on login, payment, or data write paths? |
| Coupling depth | Can consumers continue in degraded mode or must they halt completely? |
| Tolerance window | How long can caches or queues absorb the outage before users are affected? |
| Substitutability | Are there replicas, backup zones, alternative providers, or fallback data? |
| Recoverability | When the dependency returns, do backlogs and connections recover without creating a load spike? |

A dependency with a large blast radius needs access limits, capacity protection, dedicated monitoring, and rehearsed failover/recovery plans.

## 2. Failure propagation mechanisms

### 2.1. Long timeouts hold resources too long

When a dependency is slow, consumer requests can tie up threads, goroutines, connections, memory, or connection pool slots. If each request waits tens of seconds, in-flight requests can accumulate faster than capacity can drain them.

For example, an API has 100 concurrent workers. If each request holds a worker for 20 seconds waiting on a dependency, maximum worker throughput drops sharply even while CPU remains low. New requests queue up, latency rises, and timeouts continue cascading upward to calling layers.

Timeouts must be set per hop within the request's overall time budget. If a client has a 3-second deadline, do not give a dependency call a 10-second timeout and expect the request to finish on time.

### 2.2. Retry storms

Retries help overcome transient errors, but unbounded retries amplify load:

1. A dependency slows down or returns errors.
2. Many consumers retry at nearly the same time.
3. Request volume increases even as dependency capacity shrinks.
4. Dependency queues, connection pools, and threads saturate.
5. Response times climb, causing more timeouts and even more retries.

This is a positive feedback loop. If multiple services retry on a fixed schedule, they can synchronize and produce recurring load spikes.

Mitigations:

- Cap the maximum number of retry attempts.
- Use exponential backoff and jitter to spread retry timing.
- Retry only likely transient errors; never retry authentication failures or invalid requests.
- Enforce per-request or time-window retry budgets.
- Avoid retrying at every layer simultaneously when each layer already retries.
- Maintain idempotency for operations with side effects.

### 2.3. Connection pool exhaustion

When a shared database or API slows down, connections are not released quickly enough. Consumers open extra connections or hold them longer, exhausting pools. New requests wait to acquire connections, increasing latency even for queries that are normally fast.

If an autoscaler adds API Pods and each Pod maintains its own large pool, total connections can exceed database limits. Scaling up replicas when a dependency is already capacity-exhausted can make the incident worse.

### 2.4. Queue backlogs and recovery handling

When a broker or consumer stops operating, messages accumulate. Once the system returns, multiple workers may process the backlog simultaneously and overload downstream databases or APIs. Bound consumer concurrency, backlog drain rates, and batch sizes.

Backlogs can also cause stale data to be processed too late. For events with business deadlines, define how to skip, compensate, or prioritize by message age.

### 2.5. Cache failures driving load to data sources

When a shared cache disconnects or loses data, many consumers call the database simultaneously. A cache stampede can occur when many requests concurrently recompute a newly expired hot key.

Reduce impact with TTL jitter, request coalescing/singleflight, stale-while-revalidate, bounded refill concurrency, and rate limits protecting the database. Serve stale data only when the business explicitly accepts the staleness bounds.

### 2.6. Fan-out multiplying load exponentially

A single request may call multiple dependencies in parallel. If an API fans out to 10 services and each calls several more components, internal request counts multiply rapidly. One slow dependency forces the parent request to hold resources even after all other branches have completed.

Bound fan-out, concurrency, deadlines, and batch sizes. For non-essential dependencies, consider skipping or returning partial results rather than waiting on every branch.

## 3. Classifying dependencies by criticality

Not every failing dependency should stop the entire application from accepting traffic.

| Dependency type | Examples | Failure behavior |
|---|---|---|
| Essential for all requests | Primary database of an order-writing API | Reject write requests if commits cannot be guaranteed; return clear errors |
| Essential for one feature | Inventory service needed only during checkout | Disable or mark checkout unavailable; continue serving catalog lookups |
| Non-essential for the response | Analytics, secondary audit, recommendations | Send events to a queue or skip per policy; do not block main response if safe |
| Cacheable data | Product catalog, read-mostly configuration | Serve stale data within TTL bounds if business allows |
| Asynchronous-capable | Emails, reports, exports | Write requests to a queue/outbox and process later |
| External provider with uncertain outcome | Payment gateway | Query status via idempotency/reference before retrying |

Classification must be grounded in business contracts. Never treat a dependency as optional if skipping it can cause data corruption or irreversible side effects.

## 4. Timeouts and deadline propagation

A timeout limits how long an operation waits. A deadline is the latest point in time by which the entire request is allowed to finish. Deadline propagation passes the remaining time budget across services instead of letting each hop wait a fixed interval independently.

Example request with a 3-second deadline:

| Component | Illustrative budget |
| --- | ---: |
| Gateway and authentication | 300 ms |
| Order API internal processing | 400 ms |
| Inventory service | 700 ms |
| Database transaction | 800 ms |
| Serialization/network headroom | 500 ms |
| Total | 2,700 ms |

Numbers are illustrative; derive them from actual latencies and SLOs. Each hop must stop before the overall deadline so calling layers have time to return responses or clean up.

Principles:

- Separate connect, TLS handshake, request, and response body timeouts where libraries support them.
- Never allow a dependency call's deadline to exceed the parent request's remaining time.
- Propagate request cancellation down to child calls whenever possible.
- Never hold threads/connections in unbounded waits.
- Set timeouts on internal waits too, such as pool acquisition and lock waits.
- Track timeouts per dependency and operation, not just aggregate HTTP 5xxs.

## 5. Safe retries

Retries are appropriate only when errors may be transient and operations can safely execute again.

### 5.1. Classifying error types

| Error | Should you retry? | Notes |
| --- | --- | --- |
| Connection reset or timeout before sending request | Potentially yes | Verify whether the request reached the server |
| HTTP 429 or 503 | Potentially yes | Respect `Retry-After` if present; use backoff and budgets |
| HTTP 400 from bad data | No | Fix the request or data |
| HTTP 401/403 | Usually do not retry continuously | Check credentials, scopes, and policies |
| Database deadlock/transient serialization conflict | Potentially yes | Retry the entire transaction with bounds and idempotency |
| Timeout after sending payment request | Inconclusive | Query status by reference/idempotency key before resending |
| Logic bug or schema mismatch | No | Fix code/config/schema; retrying only repeats the error |

### 5.2. Exponential backoff and jitter

Backoff lengthens the wait between attempts. A typical exponential backoff calculation:

~~~text
delay = min(max_delay, base_delay * 2^attempt)
wait  = random(0, delay)  # full jitter
~~~

Jitter prevents many consumers from retrying at the exact same instant. Set maximum retry counts, total retry time, and request budgets. Retries must fit inside the request deadline or be deferred to a queue if business logic permits later processing.

### 5.3. Avoiding retries at every layer

Suppose the gateway retries 3 times, the API retries 3 times, and the database SDK retries 3 times. A single original request can trigger multiple attempts at each layer. Nested retries multiply call counts rapidly and unpredictably.

Choose one layer responsible for retries per error category, or cleanly separate transport retries from transaction retries. Log attempt numbers and correlation IDs to observe actual call volume.

## 6. Circuit breakers

A circuit breaker prevents consumers from repeatedly calling a failing dependency for a period of time. It typically has three states:

- **Closed:** lets requests pass and monitors error rates.
- **Open:** blocks new requests to the dependency, returning a fallback or failing fast.
- **Half-open:** lets a limited number of probe/test requests through to check whether the dependency has recovered.

General flow:

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Errors exceed threshold
    Open --> HalfOpen: Wait interval elapsed
    HalfOpen --> Closed: Probes succeed
    HalfOpen --> Open: Probe fails
~~~

Circuit breakers should be configured per dependency and per operation. An error in recommendations does not necessarily need to open the circuit for payments if they call independent endpoints.

Parameters to choose:

- Error or latency thresholds to open the circuit.
- Statistical window and minimum request volume.
- Duration to stay Open.
- Number of probe requests in Half-open.
- Fallback behavior when Open.
- Avoiding all Pods probing simultaneously at the exact same moment.

A circuit breaker does not fix the dependency. It protects consumers from waiting and hammering, while giving the dependency breathing room to recover.

## 7. Bulkheads and concurrency limits

Bulkheads partition resources into isolated compartments so failure in one dependency cannot exhaust resources across the entire application. For example, an API keeps separate thread pools for the database, inventory, and recommendations; if recommendations slow down, they cannot consume workers needed for order creation.

Available mechanisms:

- Separate thread pools or worker pools per dependency.
- Separate connection pools with appropriate limits.
- Semaphores capping concurrent calls.
- Separate queues per work type.
- Rate limits per consumer or tenant.
- CPU/memory requests and limits curbing resource contention inside Pods.

Limits must be calculated across total replica counts. If each Pod holds 50 database connections and HPA scales to 20 Pods, total pools can reach 1,000 connections. Size system-wide capacity, not just single Pods.

## 8. Backpressure, load shedding, and graceful degradation

### 8.1. Backpressure

Backpressure slows down or rejects new work when consumers/downstream systems run out of capacity. Rather than accepting unlimited inputs and letting queues or memory grow, the system regulates intake speed.

Examples:

- Capping concurrent requests.
- Bounding queue length and wait time.
- Rejecting early with a retryable status code.
- Shrinking batch sizes or consumer speeds.
- Pausing producers when brokers/downstream systems back up.

### 8.2. Load shedding

Load shedding drops lower-priority work to protect core functionality. Under overload, the system can reject recommendations, exports, or reporting before order creation and payment suffer.

Policies must be explicit to callers and expose metrics for shed requests. Never silently drop critical data writes.

### 8.3. Graceful degradation

Graceful degradation preserves partial functionality when dependencies are unavailable:

- Recommendations fail: show popular items or omit the recommendation block.
- Analytics fails: write events to an outbox/queue and process later.
- Cache fails: fall back to the database if capacity remains and rate-limit access.
- Inventory slows down: allow browsing the catalog while pausing stock reservation/checkout.
- Email provider fails: persist send requests and retry later; do not roll back committed orders if email is only a secondary notification.

Fallbacks must be bounded. Serving excessively stale data or skipping inventory checks can violate business correctness. Every degraded mode needs clear rules on which data is used, for how long, and which features are disabled.

## 9. Health checks and dependency failures in Kubernetes

Kubernetes probes do not automatically inspect the entire dependency graph. Applications control what startup, readiness, and liveness endpoints return.

### 9.1. Liveness should not depend on shared services

If a liveness endpoint calls a database or identity provider, an outage in that dependency can cause every consumer Pod's liveness probe to fail and trigger mass restarts. Restarting does not fix the dependency, while wiping caches, dropping connection pools, and triggering a startup storm.

Liveness should focus on internal state that a restart can genuinely fix, such as a wedged event loop or stuck internal workers.

### 9.2. Readiness should reflect functional serving ability

Readiness can consider essential dependencies if without them the Pod cannot safely handle primary requests. However, if only a secondary feature fails, do not necessarily mark the whole Pod NotReady.

For example, an API serves two functions:

- Reading the catalog from cache/database.
- Creating orders requiring inventory and the orders database.

If inventory fails, checkout can be disabled while catalog continues serving. A single global readiness endpoint may be too coarse for both states; the application may need per-feature health/status, gateway routing, or endpoint-specific errors for affected operations.

If all Pods become NotReady due to a shared dependency failure, the Service loses all Ready endpoints. That may be the right behavior when no requests can be processed, yet it can widen an outage if the application could still serve independent functions.

### 9.3. Startup and dependency races

Pods can start before databases, DNS, or brokers. Never assume Pod startup ordering in the cluster. Applications need connection retries with backoff, failing readiness until mandatory dependencies are ready, and protection against crash loops caused by slowly starting dependencies.

Init containers can wait for a simple condition before starting the application, but must not be the sole mechanism for dependency availability: dependencies can still fail after Pods are running. Applications still need runtime disconnect handling.

## 10. Kubernetes Service discovery, DNS, and networking

### 10.1. Service DNS does not guarantee healthy backends

Kubernetes DNS provides names for Services and associated endpoints. A Service name can resolve properly even when no endpoints are Ready or backends cannot handle requests.

When DNS fails:

- Newly opened connections may fail to resolve service names.
- Runtime DNS caches may hold stale results for the duration of the TTL.
- Overly aggressive DNS retries can overload the resolver.
- Existing established connections may keep working while new connections fail.

Troubleshooting must separate DNS resolution, TCP connection, TLS handshake, and application response. Do not conclude "the Service is down" from a DNS error on a single Pod.

### 10.2. NetworkPolicies can mimic dependency outages

NetworkPolicies or CNI policies can block traffic from namespaces/Pods to dependencies. When rollouts change labels or namespaces, policy selectors may stop matching.

Check:

- Pod labels and namespace labels.
- Ingress/egress rules.
- DNS egress to the resolver.
- Actual ports/protocols of the dependency.
- CNI policies and flow logs if available.

Never open all egress just as a quick workaround for connection errors. Identify the exact source, destination, and ports required.

## 11. Example: shared identity provider slows down

Suppose multiple APIs call an identity provider to introspect tokens on every request. Identity provider latency rises from 50 ms to 5 seconds.

If each API request waits 5 seconds, thread/connection pools get tied up. Clients time out and retry, generating even more introspection requests. Pod CPU climbs and HPA scales up replicas; each replica opens a new pool and increases connections to the identity provider. The initial slowdown cascades to the API gateway, database sessions, and other services.

An impact-reducing design can include:

1. Using signed tokens verified locally where protocols/architecture allow, instead of introspecting on every request.
2. Caching authentication results within appropriate TTL and revocation policies.
3. Setting short timeouts within the request budget.
4. Very limited retries with backoff/jitter; do not retry all 401/403s.
5. Circuit breaker per introspection endpoint.
6. Bulkhead capping concurrent authentication requests.
7. When the identity provider fails, allowing only already verified, valid sessions per policy; never bypassing authentication.
8. Monitoring auth success rate, introspection latency, cache hit rate, and calls blocked by circuit breakers.

Degraded mode must preserve security requirements. Never allow unauthenticated requests just to maintain availability.

## 12. Example: shared database overloaded

Multiple APIs call the same database. A slow query fills connection pools; requests wait on connections, latency spikes, and clients retry. HPA adds API Pods, increasing total connection pools and overloading the database even more.

Mitigations:

- Bound total pools according to maximum replica counts.
- Set connection acquisition timeouts and query timeouts.
- Use bulkheads or semaphores for heavy query groups.
- Use caching for suitable reads, with clear TTLs and invalidation.
- Separate reporting/batch workloads from the transactional database where possible.
- Load shed or rate-limit non-essential operations.
- Scale the database or read replicas based on appropriate metrics, rather than merely adding API Pods.
- Monitor active connections, pool wait, query latency, lock wait, replication lag, and error rates.

When the database recovers, do not reopen 100% of traffic immediately if backlogs are large. Ramp load gradually, watch connection churn, and limit retries to prevent re-triggering overload.

## 13. Dependency failure runbook

When a shared service fails, follow a structured order:

1. **Identify the dependency and symptoms:** DNS, connect, TLS, timeout, 429/5xx, or corrupted data?
2. **Determine blast radius:** affected consumers, namespaces, zones, features, and user groups.
3. **Measure severity:** request rate, error rate, latency, connection counts, queue depth, and retry volume.
4. **Stop amplification:** cap retries/concurrency, trip circuits, shed load, or throttle producer rates.
5. **Protect business correctness:** do not retry side effects with unknown outcomes; use idempotency and status lookups.
6. **Select degraded mode:** keep independent features online, disable secondary features, or use approved caches.
7. **Restore the dependency:** fail over or recover per the service owner's runbook.
8. **Restore traffic gradually:** close circuits via half-open, ramp concurrency slowly, and watch backlogs.
9. **Reconcile data:** check ambiguous transactions, queued messages, and potentially duplicated operations.
10. **Post-incident review:** address single points of failure, retry amplification, capacity, and needed changes.

Do not scale up all consumers immediately upon dependency recovery. A surge of freshly started Pods can trigger a connection storm and overwhelm the newly recovered dependency.

## 14. Metrics and tracing for dependency graphs

Monitor every dependency at the operation level, not just Pod status.

| Signal | Suggested metrics/fields | Meaning |
| --- | --- | --- |
| Availability | Success rate, error rate, status codes | Is the dependency meeting requirements? |
| Latency | p50/p95/p99, timeout counts | How slow is the dependency? |
| Saturation | Active connections, pool wait, thread usage, queue depth | Where is capacity running out? |
| Retries | Attempts/request, retry rate, retry budget consumed | Are consumers amplifying load? |
| Circuit breaker | State, open counts, rejected calls, half-open successes | Is consumer protection working? |
| Cache | Hit/miss, stale responses, refill concurrency | Is cache failure pushing load to the origin? |
| Queue | Backlog age, oldest message age, consumer lag | How much work is piling up? |
| Business | Checkout success, payment outcomes, order completions | Can users still complete flows? |

Distributed tracing should record spans for each dependency call, including service name, operation, timeout, status, and attempt number. Avoid logging tokens, passwords, or sensitive data in spans/logs. Use correlation IDs to trace requests across gateways, APIs, brokers, and workers.

Alerts should tie to SLOs and user impact. A dependency can show low CPU alongside high latency due to locks or networking; a Pod can be Ready while every database request times out.

## 15. Resilience testing

Testing dependency failures verifies that timeouts, circuit breakers, and degraded modes actually work. Execute tests in lab/staging environments or under bounded chaos engineering plans.

Scenarios to test:

- Dependency refuses connections.
- DNS returns `NXDOMAIN` or times out.
- TCP connect succeeds, but responses are slow.
- Dependency returns 429/503 for an interval.
- Database runs out of connections or hits lock contention.
- Message broker stops accepting messages and later recovers.
- Cache loses all hot keys.
- Identity provider slows down while existing tokens remain valid.
- One zone loses connectivity to a dependency.

Measure:

- Percentage of affected requests.
- Time until circuit breakers open.
- Number of retries generated.
- Remaining threads/connection pool slots.
- Impact on unrelated services.
- Recovery time and backlog drain rate.
- Data correctness after retries or failovers.

Do not inject failures across multiple dependencies simultaneously before understanding blast radius. Start with a narrow fault, explicit stop conditions, and clear recovery procedures.

## 16. Common design mistakes

- **All Pods sharing one dependency with no fallback:** many replicas still leave a single point of failure.
- **Excessively long timeouts:** requests hold resources and exhaust pools.
- **Unbounded or synchronized retries:** trigger retry storms.
- **Retrying non-idempotent operations:** risks duplicate writes, double charges, or repeated notifications.
- **Liveness checking external dependencies:** one service outage triggers simultaneous restarts across many Pods.
- **Readiness bundling all features:** one minor dependency failure stops the entire API from receiving traffic.
- **Unbounded consumer autoscaling:** adds connections to an already overloaded dependency.
- **Unbounded queues:** backlogs exhaust storage and prolong recovery.
- **Fallbacks with no TTL or policy:** serve stale data indefinitely or bypass required checks.
- **Single circuit breaker threshold across all operations:** minor features trip circuits for critical operations.
- **No bulkheads:** one slow dependency starves the application of all workers/connections.
- **Monitoring only Pod health:** misses latency, retries, backlogs, and business errors.
- **Restoring traffic too fast:** newly recovered dependency gets hit by a connection storm.

## 17. Dependency review checklist

- [ ] Does the dependency graph list both direct and indirect dependencies?
- [ ] Have owner, endpoint, protocol, authentication, and SLO been identified for each dependency?
- [ ] Has blast radius been assessed by consumer, feature, zone, and user group?
- [ ] Which dependencies are essential for all requests vs. only secondary features?
- [ ] Do timeouts fit within the overall deadline and propagate across hops?
- [ ] Do retries have limits, backoff, jitter, and a retry budget?
- [ ] Do side-effecting operations have idempotency keys and status lookup?
- [ ] Are connection pools, thread pools, and concurrency bounded across total replicas?
- [ ] Are circuit breakers and bulkheads in place for high-risk dependencies?
- [ ] Are backpressure, queue limits, and load shedding implemented?
- [ ] Are fallbacks/caches bounded in staleness and approved by the business?
- [ ] Does readiness evaluate only essential dependencies, while liveness stays independent of external services?
- [ ] Are DNS, Service discovery, NetworkPolicies, and endpoints verified separately?
- [ ] Are metrics/traces tracked per dependency with correlation IDs?
- [ ] Are runbooks ready for load shedding, failover, traffic ramp-up, and data reconciliation?
- [ ] Have dependency outages been rehearsed and verified not to disrupt unrelated services?

## 18. Practice exercises

### Exercise 1: Draw a dependency graph

Pick an application with an API, database, cache, broker, and identity provider. Diagram direct and indirect calls, mark shared dependencies, and identify which features are impacted if each component fails.

Answer: Which dependency has the largest blast radius? Which features can still be served without that dependency?

### Exercise 2: Observe a retry storm

In a lab environment, configure a mock service returning 503 and run many concurrent clients against it. Compare fixed retries against exponential backoff with jitter and retry limits. Observe request rates, latency, and dependency recovery time.

### Exercise 3: Add a circuit breaker and bulkhead

Separate the connection/worker pool calling recommendations from the pool calling the orders database. Slow down recommendations and observe order creation capacity. Add a circuit breaker and fallback for recommendations.

### Exercise 4: Simulate cache failure

Flush hot cache keys in a test environment. Measure database QPS before and after adding request coalescing, TTL jitter, and refill concurrency limits.

### Exercise 5: Test degraded mode

Stop the inventory service from responding. Determine which APIs can still serve, which APIs must return errors, and which data must never be stale. Check readiness, endpoints, and business metrics.

## 19. Learning summary

Learners master this topic when they can map a dependency graph, assess a shared service's blast radius, explain how timeouts/retries/connection pools propagate failures, and choose appropriate protections. In Kubernetes, distinguish Pod state from dependency health; readiness can regulate traffic, yet does not replace circuit breakers, backpressure, or business verification. The objective is containing incidents within the smallest possible scope, keeping independent features serving, and restoring traffic in a controlled manner when dependencies return.
