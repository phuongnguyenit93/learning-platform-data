# Gradual Traffic Restoration and Avoiding Load Spikes Upon Recovery

## Lesson Objectives

When a service just recovers from an outage, reopening 100% of traffic immediately can knock it down again. During an outage, requests may have accumulated in queues, clients may be retrying, caches may be empty, connection pools may be cold, and autoscalers may not yet have spun up enough capacity. A sudden traffic spike right after recovery can create a thundering herd, exhaust connections, inflate latency, trigger cascading retries, or overload downstream dependencies.

Gradual traffic restoration is the process of bringing load back in controlled steps. Each step expands only when the service and its dependencies demonstrate sufficient capacity, SLIs stay within thresholds, and backlogs drain according to plan. If signals deteriorate, the system must be able to hold traffic flat, scale back, or revert to degraded mode.

After this lesson, you will be able to:

- Explain why a post-outage traffic spike can trigger a secondary incident.
- Distinguish service health, readiness, capacity readiness, and business recovery.
- Design recovery stages with gates, owners, and stop conditions.
- Ramp traffic by percentage, tenant, region, partition, or workload class.
- Control retries, queue draining, cache warm-up, and connection ramp-up.
- Use canaries, rate limits, concurrency limits, and backpressure to bound blast radius.
- Measure goodput, latency, error budget, saturation, and recovery time.
- Execute repeatable recovery tests and capture evidence at every stage.

## 1. Why You Should Not Reopen All Traffic Immediately Upon Recovery

A health endpoint returning OK only proves a few baseline checks at that instant. It does not prove the service can handle full traffic, dependencies are stable, or data/caches are synchronized.

### 1.1. Load Accumulated During the Outage

During an outage, surrounding components can pile up work:

- Queues hold unprocessed messages.
- Clients hold waiting requests or retry failed ones.
- Schedulers accumulate due jobs.
- Batch processors queue up pending files or partitions.
- Webhook senders schedule retries for unacknowledged events.
- Cache misses spike due to node restarts or evictions.
- Autoscalers take time to provision new instances and warm up runtimes.

If all these sources emit load together when the service recovers, offered load can far exceed normal traffic.

### 1.2. Dependencies May Not Recover Simultaneously

A service may restart before its database, broker, identity provider, DNS, or downstream services. Some dependencies may answer requests while still syncing replicas, rebuilding indexes, or recovering connection pools.

Restoring a single service without checking the dependency chain can shift the failure onto the next component.

### 1.3. Initial Capacity Is Lower Than Steady State

After a restart or failover:

- Healthy instance counts may be lower than normal.
- JIT compilation, class loading, and local caches have not stabilized.
- Connection pools lack enough ready connections.
- TLS handshakes, DNS lookups, and service discovery add overhead.
- Database buffer caches and query plan caches may be cold.
- Replication or background compaction still consumes resources.
- Autoscalers have not reached desired replica counts.

Therefore, capacity measured at steady state before an incident is not necessarily available immediately after recovery.

### 1.4. Retries Can Amplify Load

When a dependency slows down, many clients time out around the same time and retry together. Without backoff, jitter, and retry budgets, one original request can generate multiple attempts. Upon recovery, old retry attempts converge with new requests to form a load spike.

### 1.5. Thundering Herd Example

Suppose an API normally receives 2,000 requests/second. During a 3-minute outage, clients and queues accumulate 180,000 additional operations. When the endpoint returns, if the entire queue opens and clients retry in unison, the service can receive multiples of normal traffic within a short window.

If the database only has modest spare headroom, the API may survive while the database saturates. Uncontrolled recovery can trigger a longer second outage.

## 2. Distinguishing Health, Readiness, and Recovery

Never rely on a single signal to decide when to open traffic.

| State | Question | Example evidence |
|---|---|---|
| Process alive | Is the process running? | Liveness probe, process heartbeat |
| Service healthy | Do basic functions respond? | Internal health checks, critical errors |
| Dependency ready | Can mandatory dependencies serve representative operations? | Query test, broker metadata, identity validation |
| Capacity ready | Is there enough resource headroom to take more load? | CPU, memory, pool, queue, and concurrency headroom |
| Data ready | Are data and replicas in a usable state? | Replication lag, consistency checks, schema state |
| Business recovered | Do business flows finish accurately and on time? | Goodput, invariants, error rate, and latency |

### 2.1. Liveness Is Not Readiness

Liveness answers whether a process needs restarting. If an external dependency fails temporarily, the process may remain alive and self-heal; repeated restarts add load and discard useful state.

Readiness decides whether an instance should receive new traffic. An instance can be alive yet unready because cache warm-up is unfinished, dependencies are out of sync, or capacity is insufficient.

### 2.2. Capacity Readiness

Capacity readiness must evaluate both the application and its dependencies. For instance, an API instance with low CPU should still not take expanded traffic if the database connection pool is nearly exhausted.

A gate can inspect:

- Healthy instance count versus desired replica count.
- CPU, memory, GC pauses, and thread pool saturation.
- Database active/pending connections and query latency.
- Broker publish/consume rates, lag, and partition health.
- Dependency error rates and p95/p99 latencies.
- Cache hit ratio, warm-up progress, and evictions.
- Rate limits, concurrency limits, and queue depth.

### 2.3. Business Recovery

Business recovery must confirm operations finish correctly. An API returning HTTP 200 while corrupting writes, duplicating messages, or dropping transactions has not fully recovered.

Define SLIs by logical operation and verify data invariants before raising traffic levels.

## 3. Staged Recovery Model

Breaking recovery into stages bounds risk and establishes clear evaluation checkpoints. Names and percentages here are examples; tailor them to service capacity, SLOs, and criticality.

### 3.1. Stage 0 — Isolation and Safety Verification

Goal: prevent new load from hitting a system that has not proven serving capability.

- Keep traffic on defined degraded, maintenance, or failover routes.
- Verify the outage root cause is resolved or mitigated.
- Verify database, broker, identity, network, and storage are in healthy states.
- Check data integrity, replication lag, and operations in unknown states.
- Verify stop switches and rollback routes work.
- Identify recovery lead, service owners, and dependency monitors.

Do not open traffic simply because alerts cleared. Require evidence of root cause resolution and current state.

### 3.2. Stage 1 — Limited Smoke Traffic

Send a small batch of synthetic requests or canary traffic through real flows.

Verify:

- Authentication and authorization.
- Representative read/write paths.
- Database transactions and broker interactions.
- Cache behavior.
- Metrics, logs, traces, and alerts.
- Zero duplicate side effects.

Smoke traffic must be small, identifiable, and use safe test data. If smoke tests create business side effects, include cleanup or reconciliation.

### 3.3. Stage 2 — Canary Traffic

Open a small traffic share or an isolated tenant/region group. Observe long enough to capture p95/p99 latencies, error rates, and cumulative effects.

Increase share only when:

- Goodput meets targets.
- Error rates and latencies stay within thresholds.
- Dependencies retain headroom.
- Queues/backlogs do not grow unexpectedly.
- Zero consistency violations or duplicate side effects occur.
- No signs of retry amplification appear.

### 3.4. Stage 3 — Staged Ramp-Up

Increase traffic in steps separated by observation intervals. Expand by percentage, tenant, region, route, or workload class.

Each step needs:

- Target traffic share.
- Maximum ramp rate.
- Minimum observation window.
- Gate metrics and approving owner.
- Stop thresholds and rollback actions.

Avoid changing multiple dimensions simultaneously. Raising traffic, concurrency, consumer counts, and batch sizes together makes it hard to tell which change caused saturation.

### 3.5. Stage 4 — Full Recovery and Stabilization

Return traffic to normal levels only when the service and dependencies have headroom, backlogs are shrinking, caches and runtimes have stabilized, data is reconciled, and SLIs meet targets over an adequate observation window.

After traffic returns to normal, keep monitoring for delayed leaks, queue growth, retry storms, or late-emerging saturation.

## 4. Choosing How to Partition Traffic

Not every service can split by request percentage. Pick a ramp-up unit that controls blast radius while preserving business consistency.

### 4.1. By Traffic Percentage

Use weighted routing or load balancers to gradually shift a fraction of requests to the recovering service.

Pros:

- Easy to observe traffic share.
- Fast to increase or decrease.
- Suits stateless services and canary deployments.

Limitations:

- One user might traverse multiple versions or states.
- Session affinity and cache locality can skew results.
- Some side-effecting requests cannot be arbitrarily shifted back and forth.

### 4.2. By Tenant or Customer Cohort

Open traffic for selected tenant groups. This limits blast radius and isolates group behavior.

Ensure cohorts have representative workloads—do not pick only inactive tenants. Check quotas, fairness, and avoid letting one massive tenant skew metrics.

### 4.3. By Region or Availability Zone

Restore one region or zone first, then expand. Suits failures isolated to a specific failure domain.

Verify replication, data ownership, routing, cross-region latency, and receiving region capacity. Never shift more load to a backup region than its headroom permits.

### 4.4. By Route or Workload Class

Reopen read-only traffic first, then writes or side-effecting operations. Alternatively, prioritize critical-path APIs and defer non-urgent batches.

Do not classify solely by HTTP method. A `GET` can trigger heavy downstream load; a `POST` may be idempotent and safe to restore. Classify by business semantics.

### 4.5. By Partition or Shard

For partitioned systems, restoring individual partitions/shards reduces concentrated load. Maintain proper ordering, ownership, and routing; never let two consumers process the same partition during handoffs unless semantics support it.

## 5. Gates Before Every Traffic Increase

A strong gate combines technical metrics, business metrics, and data conditions. Never raise traffic based on a single isolated metric looking green.

### 5.1. Error and Latency Gates

- Error rate stays below threshold across the observation window.
- p95/p99 latencies do not climb steeply across steps.
- Timeouts and retry rates do not grow exponentially.
- No new errors emerge in dependencies or downstream services.

### 5.2. Capacity Gates

- CPU, memory, GC, and thread pools retain headroom.
- Database connection pools show idle capacity and low pending borrowers.
- Query latencies and lock waits stay stable.
- Brokers, caches, and storage stay below quotas.
- Autoscalers already provisioned enough replicas or have plans to scale before raising load.

### 5.3. Data Gates

- Replication lag stays within bounds.
- Unknown-outcome transactions do not exceed thresholds.
- Queue consumers neither drop nor duplicate items.
- Cache invalidation and version states are synchronized.
- Business invariants and reconciliation report zero discrepancies.

### 5.4. Operational Gates

- Dashboards and alerts are active.
- An owner is watching throughout the ramp window.
- Stop switches and traffic rollbacks have been tested.
- No overlapping deployments or maintenance confound results.
- Runbooks and communication channels are ready.

### 5.5. Using Multiple Time Windows

Short error spikes may not show trends; overly long windows can mask developing incidents. Use short windows to catch spikes and longer windows to assess stability.

Advancing load may require all gates to hold continuously over a duration, not just a single scrape.

## 6. Controlling Retries and Client Reconnects

Client retries are a major load source immediately after recovery. Restore retry behavior alongside traffic routing.

### 6.1. Exponential Backoff and Jitter

Retries should widen intervals between attempts and add jitter so clients do not retry in lockstep. Bound attempts and total retry budgets per operation.

Never infinitely retry unrecoverable errors like validation failures, authorization denials, or non-idempotent requests.

### 6.2. Retry Budgets

Set retry budgets by ratio or attempts per logical request. When budgets exhaust, return controlled errors or route work to an appropriate queue.

Calculate retry budgets across layers. If API gateway, service A, and service B each retry three times, one initial request can trigger many downstream calls.

### 6.3. Reconnect Ramp-Up

Once an endpoint recovers, avoid letting all clients open connections simultaneously. Use reconnect backoff, jitter, connection attempt caps, and staged connection pool warm-up across instance groups.

Track:

- New connection rate.
- TLS handshake rate and failures.
- DNS/service discovery query rate.
- Connection pool active/idle/pending counts.
- Authentication/token refresh rate.

### 6.4. Half-Open Circuit Breakers

Half-open probes must be bounded. If every client retries together when breakers turn half-open, the recovering dependency gets flooded.

Use a few small probes with timeouts and expand only after results stabilize. Breakers must not close based on a single successful response.

## 7. Controlled Queue and Backlog Draining

Queue backlogs must be drained per real capacity and business priority. Draining everything immediately competes for resources with fresh traffic.

### 7.1. Measuring Backlog

Track:

- Queue depth and age of oldest message.
- Arrival rate and completion rate.
- Consumer lag by partition.
- Retry and dead-letter rates.
- Processing latency and goodput.
- Healthy consumer counts and current concurrency.

If arrival rate exceeds completion rate, backlog grows. If completion rate barely matches arrival rate, existing backlog never clears.

### 7.2. Prioritizing Work

Group by:

- Critical transactions or deadline-bound work.
- Events updating business state.
- Notifications that can tolerate delay.
- Analytics or deferrable batches.
- Retries/DLQs needing separate investigation.

Never discard old messages merely to make queue depth look smaller. Policies must respect ordering, fairness, and deadlines.

### 7.3. Ramping Consumer Concurrency

Step up consumer counts or concurrency while watching DB pools, broker partitions, downstream services, and processing latency. Adding consumers does not always raise throughput; it can increase lock contention, connection pressure, or duplicate processing if ownership breaks.

### 7.4. Backpressure and Pause/Resume

When dependencies saturate, throttle consumer rates or pause partitions/queues as broker capabilities allow. Resume groups gradually when downstream regains headroom.

Propagate backpressure back to producers or ingress when needed. Pausing consumers while producers keep publishing infinitely still inflates backlogs and storage pressure.

### 7.5. Estimating Drain Time

Estimate drain time from backlog, completion rate, and arrival rate:

\[
T_{drain} \approx \frac{B_0}{\mu-\lambda}
\]

Where \(B_0\) is initial backlog, \(\mu\) is completion rate, and \(\lambda\) is arrival rate. The formula only holds when \(\mu > \lambda\) and rates stay relatively steady.

For example, with 120,000 backlogged messages, consumers completing 900 messages/second, and new traffic adding 300 messages/second, net backlog reduction is 600 messages/second; drain time is roughly 200 seconds. In practice, account for retries, partition skew, message size, and dependency saturation.

## 8. Cache and Runtime Warm-Up

Empty caches or cold runtimes drive up miss rates and latency when traffic returns.

### 8.1. Bounded Cache Warm-Up

- Identify hot keys from actual access patterns.
- Warm up in small batches with bounded concurrency.
- Use TTL jitter so keys do not expire simultaneously.
- Prioritize keys serving critical paths.
- Monitor cache hit ratios, evictions, and backend QPS.
- Pause or throttle warm-up if the source of truth overloads.

Never load the entire dataset if it exceeds cache capacity or evicts hot keys.

### 8.2. Runtime Warm-Up

For JVMs or JIT runtimes, class loading, compilation, and internal caches need time to stabilize. Track latency by instance age, GC, allocations, and CPU.

Bounded synthetic traffic can run before placing instances into rotation. Synthetic requests must be safe, identifiable, and produce no unintended side effects.

### 8.3. Connection Pool Warm-Up

Do not open maximum connections on every instance at once. Ramp connections in steps, cap handshakes, and verify database capacity. Size pools relative to total instance count, not per process alone.

### 8.4. Autoscaler Warm-Up

Autoscalers take time to boot instances, pull images, mount secrets, join service discovery, and warm runtimes. Configure minimum replicas or reserved capacity aligned with recovery objectives; never ramp traffic faster than capacity scales.

## 9. Orchestrating Traffic with Canaries and Weighted Routing

Canarying is a technique for gradual restoration when a service can receive an independent slice of traffic.

### 9.1. Orchestration Flow

```mermaid
flowchart TD
    A[Dependency and service checks] --> B{Recovery gates pass?}
    B -->|No| C[Keep traffic restricted]
    B -->|Yes| D[Send small canary share]
    D --> E[Observe SLI, capacity and data]
    E --> F{All gates remain healthy?}
    F -->|No| G[Stop ramp and reduce or rollback]
    F -->|Yes| H{Target share reached?}
    H -->|No| I[Increase one step]
    I --> E
    H -->|Yes| J[Full traffic with continued watch]
```

### 9.2. Selecting a Canary Cohort

Pick a cohort representative in:

- Request rates and payload sizes.
- Tenant/region mix.
- Read/write ratios.
- Dependency paths.
- Authentication and authorization types.
- Message/event volumes.

Too small a cohort or read-only traffic cannot prove write paths recovered.

### 9.3. Keeping Cohorts Consistent

If requests for one operation cross multiple versions or regions, state becomes hard to reconcile. Use stable routing keys, session affinity, or fixed cohort assignments where appropriate.

For side-effecting operations, enforce idempotency and trace IDs to spot retries/duplicates when routing changes.

### 9.4. Weighted Routing Does Not Replace Capacity Gates

Shifting 5% of traffic can still overload a dependency if that cohort sends huge payloads or expensive queries. Measure actual load and dependency utilization rather than inferring capacity from percentages alone.

## 10. Stop Conditions, Rollback, and Load Reduction

Recovery plans must specify when to stop ramping load and who holds authority to act.

### 10.1. Stop Conditions

Halt ramp-up on any of these signs:

- Goodput drops or fails to scale with offered load.
- p95/p99 latency breaches thresholds.
- Error/timeout/retry rates climb rapidly.
- Database pending connections, lock waits, or query latencies exceed limits.
- Queue lag grows instead of shrinking.
- Cache misses/fallbacks push backend past budget.
- Replication lag or data integrity violations occur.
- CPU, memory, GC, or thread pools saturate.
- Dependency or downstream alerts begin firing.

### 10.2. Traffic Rollback

Rollback actions can include:

- Stepping weighted traffic back to the prior level.
- Returning tenants/regions to degraded routes.
- Pausing queue consumers or batches.
- Lowering concurrency or rate limits.
- Opening circuit breakers per policy.
- Suspending non-essential workloads.

Rollbacks must be fast, observable, and independent of failing components. Test rollback paths before running drills.

### 10.3. Preserving Data and In-Flight Operations

Reducing traffic does not mean arbitrarily killing every operation. Identify which requests are in-flight, which transactions committed, which messages lack ACKs, and which jobs need resuming. Use idempotency, checkpoints, and reconciliation to avoid lost or duplicated side effects.

### 10.4. Hysteresis to Prevent Oscillation

If scale-up and scale-down share the same threshold, controllers can toggle repeatedly as metrics hover near the line. Use distinct thresholds for stepping up versus stepping down, plus minimum stabilization periods.

Never ramp up immediately after a rollback. Require a stable observation window and root-cause confirmation before retrying.

## 11. SLIs/SLOs and Goodput During Recovery

Recovery is not merely restoring prior RPS counts. The goal is restoring accurate, timely logical operations without violating invariants.

### 11.1. SLIs to Monitor

| SLI | How to interpret during recovery |
|---|---|
| Goodput | Valid logical operations completed per second |
| Offered load | Requests/operations sent into the system |
| Success/error rate | Completion and failure rates by type |
| p95/p99 latency | Latency of both succeeded and failed operations |
| Retry amplification | Attempts per logical operation |
| Queue age/lag | Backlog age and drain speed |
| Dependency saturation | Pool, CPU, storage, connection, and quota utilization |
| Cache hit ratio | Cache recovery relative to workload |
| Data consistency | Duplicates, missing updates, and invariant violations |
| Recovery convergence | Time for instances/regions to converge to steady state |

### 11.2. Goodput vs. Throughput

Throughput can rise artificially because the system is retrying the same message repeatedly. Goodput counts only unique logical operations completed accurately per business rules.

For example, 1,000 attempts/second yielding only 700 unique completed operations equals 700 operations/second of goodput. During recovery, track both attempts and logical operations to spot retry amplification.

### 11.3. Error Budgets in Recovery

SLO error budgets guide acceptable risk, yet should not be burned down solely for recovery speed. If ramping causes errors above target, holding load lower can reduce total user impact duration.

### 11.4. Recovery Objectives

Set explicit targets for:

- Time to service ready.
- Time for canary to meet SLIs.
- Time to full traffic restoration.
- Time to drain backlog.
- Time to complete data reconciliation.
- Time to dependency convergence.

A service can begin taking fresh traffic before old backlogs finish draining, provided the two streams do not compete beyond capacity limits.

## 12. Designing Gradual Restoration Experiments

Good tests state clear hypotheses, baselines, faults, recovery stages, workloads, and stop conditions.

### 12.1. Example Hypothesis

"After database recovery, if traffic and queue consumers open in steps with bounded retry budgets and cache warm-up, goodput will rise steadily while p99 latency, database saturation, and duplicate operations stay within SLO."

### 12.2. Independent Variables

- Traffic share per step.
- Interval duration between steps.
- Consumer concurrency.
- Retry budget and backoff.
- Cache warm-up rate.
- Instance count and pool size.
- Workload mix and payload size.

Change only one variable or controlled group per experiment to isolate causality.

### 12.3. Observed Variables

- Goodput, offered load, and retry amplification.
- p95/p99 latency and error rates.
- DB connection/pool/query saturation.
- Queue lag, oldest message age, and drain rate.
- Cache hits/misses, warm-up progress, and evictions.
- CPU, memory, GC, and thread pools.
- Data integrity and duplicate side effects.

### 12.4. Sample Test Scenario

1. Run baseline with representative workload.
2. Induce controlled service or dependency outage in test environment.
3. Keep ingress/queues under degraded policy and record backlog.
4. Restore dependency without opening full traffic yet.
5. Run readiness, capacity, and data gates.
6. Open small canary share and observe.
7. Step up load over fixed observation intervals.
8. Ramp consumer concurrency and cache warm-up within separate budgets.
9. Stop ramping on reaching target or triggering stop conditions.
10. Reconcile backlog, data, and side effects once traffic stabilizes.

## 13. Example Staged Recovery Policy

```yaml
recovery:
  service: order-api
  initial_state: restricted
  gates:
    require_dependency_health: true
    require_data_reconciliation: true
    require_capacity_headroom: true
    max_p99_latency_ms: 450
    max_error_rate_percent: 1.0
    max_db_pool_pending: 5
    max_replication_lag_seconds: 2
  traffic_steps:
    - share_percent: 2
      observe_seconds: 120
    - share_percent: 10
      observe_seconds: 180
    - share_percent: 25
      observe_seconds: 300
    - share_percent: 50
      observe_seconds: 300
    - share_percent: 100
      observe_seconds: 600
  queue_drain:
    start_after_canary_pass: true
    initial_concurrency: 2
    max_concurrency: 12
    increase_step: 2
    require_backlog_decreasing: true
  retry:
    max_attempts: 3
    exponential_backoff: true
    jitter: true
    shared_retry_budget: true
  cache_warmup:
    enabled: true
    max_backend_qps: 200
    batch_size: 100
    concurrency: 2
  stop_if:
    - p99_latency_above_limit
    - error_rate_above_limit
    - db_pool_saturation
    - backlog_increasing
    - data_integrity_failure
```

Values are illustrative. Real policies must reflect SLOs, baselines, capacity tests, and business priorities. Controllers must re-evaluate gates before every step; never execute an entire schedule blindly if conditions changed.

## 14. Example: Restoring Order Service After Database Outage

Suppose the Order API and consumers share a database. During an outage, ingress throttles traffic, producers keep writing messages to the broker, and consumers pause to avoid endless retries.

### 14.1. Initial State

- Database just returned, yet replica lag remains high.
- API instances are alive, with freshly initialized connection pools.
- Queue backlog grew.
- Order summary cache is cold.
- Some clients are retrying timed-out requests.

### 14.2. Ordered Recovery

1. Verify database primary/replica, transactions, and replication lag.
2. Restore a group of API instances and run read/write smoke tests.
3. Open canary traffic to a bounded cohort.
4. Monitor goodput, p99 latency, DB pool pending counts, and query latency.
5. Expand API traffic in steps as gates pass.
6. Enable consumers at low concurrency and track backlog drain rate.
7. Raise consumer concurrency while DB retains headroom.
8. Warm caches on hot keys within a QPS budget.
9. Resolve retried requests and unknown operations via idempotency/reconciliation.
10. Reconcile orders, inventory reservations, and emitted events.

### 14.3. Stop Conditions

If DB pending connections rise rapidly, p99 breaches SLO, or backlog stops draining, halt traffic expansion. Scale back canary share or consumer concurrency, protect critical flows per policy, and investigate bottlenecks.

### 14.4. Completion Criteria

- Order API goodput stabilizes at target.
- Queue backlog drops and oldest message age meets recovery objectives.
- Zero duplicate orders or inventory reservations.
- Database pool/query latencies retain headroom.
- Cache hit ratio and latency return to baseline ranges.
- Replication and data reconciliation pass criteria.

## 15. Dependency-Graph-Ordered Recovery

When multiple services depend on one another, restore in proper order. Never open traffic to upstream services before downstream has capacity.

Example flow:

```mermaid
flowchart LR
    A[Identity and configuration] --> B[Database and broker]
    B --> C[Core domain services]
    C --> D[API gateway and user traffic]
    B --> E[Background consumers]
    E --> F[Search and analytics projections]
```

This diagram illustrates one dependency order. Actual plans depend on the real dependency graph, ownership, and failure modes. Some read paths can recover independently from write paths; some consumers must wait for schema or source data completion.

### 15.1. Avoiding Simultaneous Recovery

If every service reconnects, refreshes config, loads caches, and drains queues at once, shared dependencies take a massive burst. Use recovery waves, jitter, and per-service quotas.

### 15.2. Shared Capacity Budget

Account for total load from:

- Fresh user traffic.
- Client and service-to-service retries.
- Queue consumers.
- Cache warm-up.
- Health checks and synthetic probes.
- Replication, compaction, backups, or recovery jobs.

All share CPU, network, connections, and storage. Capacity budgets must include recovery load, not user traffic alone.

## 16. Observation Time and Traffic Increase Decisions

Observation intervals must be long enough to reveal effects of request duration, retry delays, cache TTLs, queue processing, and autoscalers. A few healthy seconds are insufficient for long transactions or background jobs.

Size observation windows around:

- p99 request duration and timeouts.
- Maximum retry backoff.
- Consumer processing time and visibility timeouts.
- Cache refresh/TTL behavior.
- Autoscaler stabilization windows.
- Replication lag and consistency check intervals.

For rare events or periodic workloads, repeat tests or hold traffic lower for longer observation.

## 17. Recovery Evidence and Reporting

Every recovery run needs a timeline linking faults, gates, traffic shares, and metrics.

### 17.1. Metadata

- Run ID, service, build/config revision.
- Fault start/end and affected dependencies.
- Recovery owner and approver.
- Traffic share per stage.
- Consumer concurrency and queue pause/resume events.
- Cache warm-up rate and connection ramp-up.
- Stop/rollback events and reasons.

### 17.2. Metrics

- Offered load and goodput per stage.
- Error rate, p95/p99 latency, and timeouts.
- Retry attempts per logical operation.
- Queue depth, oldest age, arrival/completion rates.
- DB pool active/idle/pending counts and query latency.
- Cache hit ratio, miss rate, and backend QPS.
- CPU, memory, GC, thread pools, and network.
- Replication lag and data integrity results.

### 17.3. Conclusions to Answer

- Did every gate pass before raising traffic?
- Which capacity bottleneck limited recovery speed?
- Did backlog shrink while new traffic was served?
- Were there any duplicates, missing operations, or consistency violations?
- Was rollback or concurrency reduction required?
- Did recovery meet RTO/SLO objectives?
- What changes are needed to ramp schedules, retry budgets, or warm-up policies?

Never report only "service green." State traffic shares, workloads, observation durations, and evidence limitations.

## 18. Common Mistakes

- **Opening 100% traffic as soon as health checks turn green:** proves neither capacity nor dependency readiness.
- **Draining the entire queue immediately:** can overload databases and downstream services.
- **Ignoring client retries:** old requests pile on alongside fresh traffic.
- **Unbounded cache warm-up:** backend overloads before user traffic rises.
- **Ramping consumer concurrency too fast:** exhausts connections and spikes lock contention.
- **Looking only at CPU:** DB pools, networks, queues, or storage may already be saturated.
- **Changing multiple variables at once:** impossible to pinpoint causes when SLIs degrade.
- **Using unrepresentative cohorts:** canary passes while real workloads fail.
- **Lacking a stop switch:** unable to shed load quickly when recovery goes wrong.
- **Ignoring background load:** health probes, replication, and recovery jobs consume capacity too.
- **Confusing throughput with goodput:** retries or duplicates artificially inflate throughput.
- **Skipping post-recovery data checks:** APIs succeed while business state is corrupt.
- **Ramping traffic again right after rollback:** the system had no stabilization time and the root cause remains unresolved.

## 19. Completion Checklist

- [ ] Liveness, readiness, capacity readiness, and business recovery distinguished.
- [ ] Dependency graph and recovery sequence defined.
- [ ] Stages exist for restricted, smoke, canary, staged ramp, and full recovery.
- [ ] Each stage defines traffic target, observation window, gates, and owner.
- [ ] Traffic partitioned by suitable unit: percentage, tenant, region, route, or partition.
- [ ] Retries enforce backoff, jitter, and shared budgets.
- [ ] Reconnects, half-open breakers, and connection warm-up bounded.
- [ ] Queue draining enforces concurrency caps, priority, and backpressure.
- [ ] Cache warm-up rate-limited with backend load monitored.
- [ ] Capacity budgets account for user traffic, retries, consumers, warm-up, and recovery jobs.
- [ ] Stop conditions and rollbacks tested.
- [ ] Goodput, latency, error rates, backlogs, and data integrity monitored.
- [ ] Timeline and evidence captured for every traffic stage.
- [ ] Recovery marked complete only after service, dependencies, and business invariants stabilize.

Gradual traffic restoration brings services back online in step with proven capacity. By verifying readiness and headroom before each step, bounding retries and backlog draining, warming caches carefully, and tracking both goodput and business data integrity, teams dramatically reduce the risk of triggering a secondary outage right after recovery.
