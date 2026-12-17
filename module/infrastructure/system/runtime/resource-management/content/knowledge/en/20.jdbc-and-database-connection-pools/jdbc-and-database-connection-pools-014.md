# Allocating Connection Budgets Across Multiple Application Instances

## Objectives

A JDBC connection pool normally lives inside each application process. When a service runs multiple instances, each instance can open its own connections to the database. Consequently, a pool configuration safe on one machine can overload the database when multiplied by replica count, rolling deployments, autoscaling, or failover.

Connection budgets must be designed at the database and fleet level first, and then partitioned across services, workloads, and instances. Each pool needs local bounds such that the total connections openable under the worst-case scenario remain within the allocated budget.

After this lesson, learners will be able to:

- Calculate a database-wide connection budget and the share available to applications.
- Allocate quotas across multiple services, pools, and instances.
- Account for max replicas, deployment surges, and blue/green overlaps.
- Compare static pool sizing by max replicas against dynamic allocation.
- Distinguish client connections to a proxy from backend connections to the database.
- Design fairness across primary requests, batches, reporting, and tenants.
- Budget separately for failover, multi-region traffic, and reconnect storms.
- Control pool warmup, minimum idle, and startup ramps.
- Monitor fleet-wide connection totals and detect budget overruns.

Examples use JDBC and HikariCP-style pools. Numbers are hypothetical to illustrate methodology; verify limits, proxy behavior, and load capacity on your deployed database.

## 1. Why must connections be budgeted fleet-wide?

Each application instance sees only its local pool. The database sees the sum of all sessions arriving from:

- All replicas of a single service.
- Other services sharing the same database.
- Background workers, schedulers, and batch jobs.
- Reporting, migrations, backups, and monitoring.
- Administrative tools or emergency tasks.
- Old and new instances coexisting during deployments.
- Connections from another region during failover.

For example, a service has 8 replicas, each with `maximumPoolSize` of 15. Each individual pool allows only 15 connections, yet the database can receive up to:

\[
C_{\text{service}} = 8 \times 15 = 120
\]

If 3 other services also use the same database, potential total connections are the sum of all service pools plus operational connections. The database has no awareness that each pool was configured "small."

**Principle:** every local pool cap must be summed at the exact database endpoint or backend pool it consumes.

## 2. Determining the connection budget at the database

First, establish two limits:

- **Hard connection limit**: the configured limit or quota of the database, proxy, or user/role.
- **Safe operating concurrency**: the concurrent connection level proven via load testing where the database maintains throughput and latency within SLAs.

Safe concurrency is usually lower than the hard limit. Once the database saturates CPU, memory, locks, or I/O, adding connections merely adds competing work.

Let:

- \(C_{\text{hard}}\): hard connection limit.
- \(C_{\text{safe}}\): safe operating concurrency.
- \(R_{\text{admin}}\): reservation for administration and emergency access.
- \(R_{\text{ops}}\): monitoring, backups, migrations, and health checks.
- \(R_{\text{other}}\): services or workloads outside this allocation scope.
- \(R_{\text{batch}}\): batch/reporting with a separate budget.
- \(R_{\text{headroom}}\): buffer for variance and incidents.

Allocatable budget for the application group under consideration:

\[
B_{\text{apps}} =
\min(C_{\text{hard}}, C_{\text{safe}})
- R_{\text{admin}}
- R_{\text{ops}}
- R_{\text{other}}
- R_{\text{batch}}
- R_{\text{headroom}}
\]

If the database enforces per-user, per-role, per-database, or proxy limits, apply the strictest limit along the actual connection path. With multiple independent endpoints, budget each endpoint separately; if traffic can fail over onto the same endpoint, budget for the consolidated load scenario.

### Database-wide budget example

Suppose:

| Item | Connections |
| --- | ---: |
| Hard limit | 300 |
| Safe operating concurrency from load test | 240 |
| Admin and emergency access | 10 |
| Monitoring, backups, migrations | 10 |
| Other workloads | 50 |
| Separately managed batch/reporting | 20 |
| Operational headroom | 30 |

Budget available for the allocated service group:

\[
B_{\text{apps}} = 240 - 10 - 10 - 50 - 20 - 30 = 120
\]

The hard limit is 300, yet this service group is allowed at most 120 connections under this plan. The gap between the hard limit and safe concurrency is not spare capacity to consume freely.

## 3. Dividing budget by service before dividing by instance

Do not let each service pick its pool size independently. Assign an explicit quota to each workload:

| Service/workload | Illustrative budget |
| --- | ---: |
| Core transactional API | 72 |
| Reporting | 18 |
| Async workers | 20 |
| Unallocated shared reserve | 10 |
| **Total** | **120** |

A service's quota is its total maximum across all instances and all pools targeting the same database. If a service has a primary pool, a read-replica pool, and a batch pool, document the endpoint and quota for each pool.

Budgeting by service helps:

- Prevent a batch workload from starving transactional APIs.
- Identify the owner when one service's connections spike unexpectedly.
- Adjust pool sizes while preserving the overall budget.
- Alert against quotas rather than waiting for database-wide limits.

Never allocate the same reserve slice to multiple services simultaneously. Any shared reserve must have an owner or allocation mechanism; otherwise, multiple services may assume that slice belongs to them.

## 4. Calculating pool size from maximum instance count

Pools are usually bounded per process. For a service with quota \(B_s\), maximum instances \(N_{\max}\), and other pools per instance \(P_{\text{other}}\), the main pool cap can be computed as:

\[
P_{\text{instance}} \leq
\left\lfloor \frac{B_s}{N_{\max}} \right\rfloor
- P_{\text{other}}
\]

`N_max` must reflect the maximum number of instances that can connect simultaneously in the worst case, not just steady-state replicas.

Include:

- Max replicas from autoscaling.
- Rolling deployment `maxSurge`.
- Blue/green deployments if both fleets serve concurrently.
- Old replicas draining while not yet having closed pools.
- Restarting instances overlapping with newly started instances.
- Other regions or zones able to fail traffic over to the same database.

### API service example

The API service has a 72-connection budget. At most 6 instances coexist, where 6 already includes deployment surge:

\[
P_{\text{instance}} = \left\lfloor \frac{72}{6} \right\rfloor = 12
\]

Each instance is configured for at most 12 connections. Potential total connections for the service:

\[
6 \times 12 = 72
\]

If blue/green deployment actually runs 8 instances simultaneously, a pool of 12 yields 96 potential connections and breaches the quota. Either raise `N_max` in the formula, shrink per-instance pools, or change deployment policy.

## 5. Sum all pools inside an instance

One instance may open multiple `DataSource`s. An instance's connection total is the sum of maximums across all pools targeting the same endpoint:

\[
C_{\text{instance}} =
\sum_{j=1}^{m} P_j
\]

Where \(P_j\) is the maximum size of pool `j`. For distinct endpoints, sum per endpoint and include failover scenarios if traffic can redirect.

For instance, one instance has:

- Transactional pool: 8.
- Reporting pool: 2.
- Background job pool: 2.

Instance potential total is 12, not 8. Across 6 instances, the database can receive 72 connections from this service.

Do not overlook pools created by libraries, schedulers, or auxiliary modules. The connection inventory must cover every `DataSource` and every client opening JDBC connections directly.

## 6. Counting instances accurately during deployments

Steady-state replica counts are rarely sufficient for budgeting.

### Rolling deployments

If a deployment wants 4 replicas with `maxSurge` 1, 5 pods can coexist during rollout. With a pool of 10 per pod, total potential reaches 50.

### Blue/green deployments

If blue and green each run 4 instances and both keep pools open during traffic cutover, 8 instances exist simultaneously. With a pool of 10, potential connections reach 80.

### Autoscaling

HPA may scale replicas up faster than scale-down releases connections. Old instances' pools can stay open while draining.

### Restart storms

When nodes or the database recover, many instances can restart concurrently and open connections almost simultaneously. Factor in pool warmup and incomplete shutdowns.

Record these in a topology table:

| Scenario | Simultaneously connectable instances |
| --- | ---: |
| Steady state | 4 |
| Rolling surge | 5 |
| Blue/green overlap | 8 |
| Full regional failover | 8 |

Size for the largest scenario that can realistically occur for that endpoint, or design scenarios with separate quotas and explicit admission control.

## 7. Static allocation: fixed pool sized for max replicas

Static allocation divides the quota using maximum instance count to fix pool size. For example, budget 72 with max 6 instances gives max pool 12 per instance.

Advantages:

- Simple to compute and audit.
- Requires no coordination among instances.
- Guarantees total potential stays within quota if `N_max` is accurate.
- Works seamlessly as autoscalers vary replicas within planned bounds.

Disadvantages:

- With only 2 instances running, each still opens at most 12; total potential is 24 even when the database has idle capacity.
- A hot instance cannot borrow idle quota from another instance.
- Setting `N_max` overly large can make per-instance pools small and raise acquire waits.

Static allocation fits when hard bounds are needed, topologies are predictable, and database safety outweighs squeezing out every spare slot.

## 8. Dynamic allocation: splitting quota by active instances

Dynamic allocation adjusts pool quotas based on active instance count or load. For example, with budget 72:

| Active instances | Theoretical per-instance budget |
| ---: | ---: |
| 2 | 36 |
| 3 | 24 |
| 4 | 18 |
| 6 | 12 |

This division is safe only if every instance obeys a consistent global allocator. If each instance queries replica count itself and raises its pool, data can be stale and all instances can scale up simultaneously.

Dynamic allocation requires:

- A coordinator or control plane with consistent state.
- Leases/quotas with owners, expirations, and revocation.
- Fleet-wide global caps, not just local caps.
- Handling disconnected or crashed instances whose leases are not yet released.
- Controlled pool resizing without inducing connection churn.
- Safe fallback when the coordinator is unavailable.

Never build naive distributed quotas by having each pod read replica counts from an orchestration API and compute locally. Two pods can observe different topologies and jointly exceed the budget.

### When is dynamic allocation useful?

- Instance count fluctuates widely.
- Workload across instances is uneven.
- Database capacity changes over time.
- A reliable control plane exists to issue quotas.
- Utilizing shared reserves yields substantial benefit.

Without a reliable coordination mechanism, static capping by max replicas is usually easier to govern safely.

## 9. Never use local semaphores to simulate cluster-wide quotas

A `Semaphore` with 10 permits per process only bounds 10 connection leases inside that process. Across 6 processes, total concurrency can still reach 60.

Local semaphores are useful to:

- Limit concurrency inside one instance.
- Protect a pool from one endpoint or request group.
- Enforce fairness between foreground and background work inside the same process.

They do not create a global budget. Cluster-wide bounds require static per-instance quotas or a distributed allocator with explicit consistency and lifecycles.

## 10. Weighted and priority-based allocation

When services carry unequal loads, split the budget by weights:

\[
B_i = B_{\text{apps}} \times
\frac{w_i}{\sum_j w_j}
\]

Where \(w_i\) is service `i`'s weight. Then divide each service's quota by its maximum instance count.

Weights can reflect:

- Target throughput.
- Business priority.
- Hold time and query mix.
- Latency SLAs.
- Criticality during failover.

Weights are only a starting point. Do not allocate solely by request rate when services have vastly different hold times or query costs.

### Service budget split example

With 110 connections allocatable across three workloads at weights API:reporting:async = 6:2:3:

\[
B_{\text{API}} = 110 \times \frac{6}{11} = 60
\]

\[
B_{\text{reporting}} = 110 \times \frac{2}{11} = 20
\]

\[
B_{\text{async}} = 110 \times \frac{3}{11} = 30
\]

The sum is 110. Each service then divides its budget by its max instances and deployment surge. Rounding must ensure the total never exceeds the budget; keep rounding remainders in the shared reserve.

## 11. Fairness between foreground and background

Batches, exports, and reporting can hold connections far longer than transactional requests. Sharing one unbounded pool allows background jobs to consume all connections while running concurrently.

Ways to isolate:

- Use a separate pool with a small quota for batch/reporting.
- Limit concurrent jobs with semaphores or bounded executors.
- Prioritize transactional requests at the admission control layer.
- Schedule batches during off-peak windows.
- Set separate query timeouts and transaction timeouts for background jobs.

Separate pools do not increase database capacity. The sum of pool maximums must still fit within the endpoint's budget.

Do not size a reporting pool large merely because queries run infrequently. One long report can hold connections long and starve primary workloads of resources.

## 12. Fairness across tenants

A high-traffic tenant can monopolize connections in a multi-tenant service. If isolation is needed, bound per-tenant concurrency before acquiring connections.

Example:

~~~text
Incoming requests
       |
       v
Per-tenant concurrency limits
       |
       v
Service-wide admission limit
       |
       v
JDBC connection pool
       |
       v
Database
~~~

A per-tenant semaphore inside one instance enforces only a local limit. If a tenant's requests fan out across many instances, cluster-wide tenant quotas must be coordinated or per-instance limits accepted.

Never create a separate connection pool per tenant if tenant count can grow unboundedly. That can spawn thousands of pools and connections. Prefer a small bounded set of pools with request-layer admission control unless tenants require isolated databases/security boundaries.

## 13. Connection budgets through a database proxy

Some architectures place a proxy or pooler between the application and the database:

~~~text
Application instances
   |       |       |
   v       v       v
Client connections to proxy
           |
           v
      Proxy / pooler
           |
           v
   Backend DB connections
           |
           v
        Database
~~~

Here there are at least two budgets:

- Client connections from instances to the proxy.
- Backend connections from the proxy to the database.

Client connections can exceed backend connections if the proxy multiplexes sessions by transaction or statement. However, behavior depends on pooling mode.

With session pooling, a backend connection normally stays pinned to a client session for the entire session. With transaction pooling, the backend can return to the pool after each transaction; session-level state such as temporary tables, session variables, or advisory locks may not work as with a pinned session.

Never treat application-side connection counts as equal to backend database sessions when a proxy is present. Monitor frontend/client counts, backend counts, waiting clients, and transaction durations at the proxy.

## 14. Budgets during failover or regional shift

When a primary database fails, multiple services may fail over to a standby or new endpoint. If the target endpoint absorbs pools from multiple regions, total connections can breach the budget even though each region was compliant individually.

Account for:

- Total instances across all regions able to shift traffic.
- Old pools lingering while DNS or connection failover occurs.
- Concurrent retries and reconnects.
- Pool warmup/`minimumIdle` of new instances.
- Monitoring and operator connections during incidents.
- Target database backend capacity post-failover.

A safe strategy:

1. Reserve failover headroom in the target endpoint's budget.
2. Bound concurrency during traffic shifts.
3. Use exponential backoff and jitter on reconnects.
4. Ramp pools gradually against confirmed capacity.
5. Pause batch/reporting if the target database lacks headroom.
6. Monitor rejected connections, active sessions, and latency.

Never let all instances reconnect simultaneously at full speed. A connection storm can push a newly recovered database right back into overload.

## 15. Pool warmup and minimum idle

Pools may create connections at startup or grow lazily on demand. When many instances start together, `minimumIdle` can trigger a connection burst.

Suppose 10 instances each maintain `minimumIdle` of 8. When all start and pools try to reach that idle floor, they can open up to 80 idle connections before serving any requests.

Warmup budget:

\[
C_{\text{warmup}} \leq
N_{\text{starting}} \times
P_{\text{minimum idle}}
\]

Actual counts depend on how the pool initializes and creates connections; measure behavior for your deployed version.

Mitigations:

- Set `minimumIdle` based on real need.
- Stagger startups or warm up in waves.
- Avoid starting all replicas simultaneously if the database cannot handle the burst.
- Use readiness probes so instances do not take traffic prematurely, while avoiding filling pools completely before readiness.
- Rate-limit connection creation right after database recovery.

`minimumIdle` is the pool's idle target; it does not replace `maximumPoolSize` and is not a cluster-wide quota.

## 16. Connection budgets during deploy and shutdown

A new instance may open connections before an old instance finishes closing its pool. Thus, traffic draining and shutdown must be part of the budget plan.

Recommended sequence:

1. Old instance stops accepting new requests.
2. Complete or cancel in-flight requests within a grace period.
3. Ensure connection leases are returned.
4. Close `DataSource`/pool to release physical connections.
5. New instance ramps load per rollout policy.

If an old pod receives SIGTERM and the application fails to drain requests or close the pool, connections can linger until the process is killed. Actual instances holding connections then exceed the ready replica count shown by the orchestrator.

Do not shut down the pool before in-flight requests finish if they still need connections. Conversely, do not wait forever; enforce a grace period, deadline, and clear cancellation policy.

## 17. Choosing pool size with autoscaling

Autoscaling changes instance count with load, yet the database's connection budget does not automatically scale alongside.

Three common patterns:

### Approach A: fixed pool sized for max replicas

Divide budget by maximum instance count. Easy to guarantee total stays below cap, though capacity may be underutilized at low replica counts.

### Approach B: cap max replicas by budget

Keep pool size tuned to the workload and set an autoscaling ceiling so total pools never exceed budget. When scaling out, the orchestrator must not cross the calculated ceiling.

### Approach C: dynamic quota with a coordinator

A coordinator assigns quotas per instance based on active replicas and load. Flexible, yet requires consistency, lease expiration, partition handling, and safe fallback.

Never let an autoscaler scale replicas unboundedly while every replica keeps a fixed pool maximum. Treat `maxReplicas` and pool maximum as a paired configuration reviewed together.

## 18. Fleet-wide budget formula across services and instances

For service `i` with \(N_i\) maximum instances and pool `j` per instance capped at \(P_{i,j}\), total potential connections:

\[
C_{\text{potential}} =
\sum_{i=1}^{S}
N_i \times
\left(\sum_{j=1}^{M_i} P_{i,j}\right)
+ C_{\text{external}}
\]

Where \(C_{\text{external}}\) covers admin, monitoring, migrations, batches outside listed pools, and direct-connecting clients.

Budget condition:

\[
C_{\text{potential}} \leq B_{\text{target}}
\]

If pools connect to multiple endpoints or support failover, compute sums separately per endpoint per scenario. Do not sum independent endpoints that cannot coexist concurrently; equally, never ignore scenarios where they converge onto one endpoint after failover.

### Inventory table to maintain

| Service | Endpoint | Max instances incl. surge | Pools/instance | Max per instance | Total potential |
| --- | --- | ---: | ---: | ---: | ---: |
| API | primary | 6 | 1 | 12 | 72 |
| Reporting | primary | 3 | 1 | 6 | 18 |
| Async | primary | 4 | 1 | 5 | 20 |
| **Total** | | | | | **110** |

With a budget of 120, 10 connections remain in the shared reserve. The inventory table should record owner, environment, review date, and the surge scenario assumed.

## 19. Complete example: cluster budget allocation

Suppose safe budget for applications is 120 connections. Allocation:

| Workload | Budget | Max instances incl. surge | Pool max/instance | Potential |
| --- | ---: | ---: | ---: | ---: |
| Transactional API | 72 | 6 | 12 | 72 |
| Reporting | 18 | 3 | 6 | 18 |
| Async workers | 20 | 4 | 5 | 20 |
| Shared reserve | 10 | - | - | 0 until allocated |
| **Total** | **120** | | | **110** |

Currently, 110 connections are allocated to pools and 10 remain unallocated. Shared reserve does not count as an active running pool.

If API needs 4 more connections:

- Check whether the database still has safe headroom.
- Check whether reporting/async can yield quota.
- Confirm the maximum runnable API instances.
- If drawing from reserve, update the inventory and owner.
- Verify the new potential total does not exceed 120.

Never raise per-instance pools individually and hope the fleet total stays within limits.

## 20. Capacity guardrails and admission control

A budget is only effective if mechanisms prevent configurations from exceeding it.

Guardrails can include:

- Config repository checks multiplying `maximumPoolSize` by `maxInstances`.
- Deployment policies capping max replicas and surge.
- CI validation against the connection inventory.
- Database role quotas or proxy caps as a final safety net.
- Admission control bounding service concurrency.
- Alerts when actual connections approach allocated budgets.
- Mandatory review when adding a `DataSource` or changing pool settings.

Pre-deploy config check example:

~~~text
for each database endpoint:
    potential = sum(max_instances(service)
                    * sum(pool_max(service, instance)))
                + external_connections

    if potential > allocated_budget:
        reject deployment
~~~

This is inventory-checking pseudocode, not a runnable script. Ensure inventory data reflects every service and deployment scenario.

Database-level quotas or proxy caps catch misconfigurations, yet do not replace proper allocation. If multiple services contend under a single shared cap, critical services can still suffer starvation.

## 21. Backpressure when a service exhausts its quota

When a service hits its allocated budget, new requests should be throttled at the application layer:

- Wait for a connection within a finite acquisition timeout.
- Cap concurrent requests hitting the database.
- Use bounded queues for background jobs.
- Prioritize critical workloads per policy.
- Shed load or return controlled retryable errors.
- Never spin up extra pools or connections outside the inventory.

Never leave an unbounded queue in front of the pool. A queue simply shifts pressure from the database to heap, threads, and request state.

If a service shares one pool across mixed work types, one request group can monopolize slots. Use admission limits or separate quota-bounded pools to protect foreground traffic.

## 22. Fleet-wide budget observability

Per-instance pool metrics cannot confirm fleet-wide budget compliance. Aggregate by database endpoint and service.

### Pool metrics

- Active/leased connections.
- Idle connections.
- Total connections.
- Maximum pool size.
- Pending threads.
- Acquire latency and timeout counts.
- Hold time.
- Connection creation and eviction rates.

### Database/proxy metrics

- Total sessions and active sessions.
- Connections by user, role, database, or application name.
- Rejected connections.
- CPU, memory, lock waits, and I/O.
- Backend connections and client connections at the proxy.
- Waiting clients, transaction durations, and pool saturation at the proxy.

### Budget metrics

- Allocated budget per service.
- Potential connections per inventory.
- Current actual connections.
- Remaining headroom.
- Running and terminating instance counts.
- Connections open during rolling/blue-green overlap.
- Time from SIGTERM until the pool releases all connections.

Track both actual and potential. Low actual usage right now does not prove a configuration safe if autoscaling or a deployment can drive potential above budget.

## 23. Alerts and operational thresholds

Example alert conditions:

| Level | Illustrative condition | Action |
| --- | --- | --- |
| Warning | Actual connections exceed 80% of allocated budget persistently | Inspect hold time, traffic, and pool utilization |
| Critical | Actual connections exceed allocated budget or DB rejects connections | Shed load, check inventory and quotas |
| Capacity risk | Potential connections exceed budget after config/deploy change | Block rollout or shrink pools/replicas |
| Pool pressure | Pending acquires and timeouts rise | Identify long leases, DB saturation, and queues |
| Startup burst | Connection creation rate spikes sharply | Stagger startups and lower warmup concurrency |
| Failover risk | Multiple regions pointing to one endpoint | Activate failover allocation and load shedding |

Percentages are illustrative only. Pick thresholds based on SLAs, response time, and workload volatility. Check potential-budget alerts before deployment; do not wait for the database to actually run out of connections.

## 24. Runbook when total connections exceed budget

When the database sees too many connections:

1. Identify the affected database endpoint or proxy.
2. Query session totals by service, user/role, and application name.
3. Compare actuals against inventory potential and allocated budgets.
4. Check for new instances, terminating pods, rolling surge, or blue/green overlap.
5. Identify any pool with unusually high maximum or minimum idle.
6. Search for long connection leases, leak warnings, and long-open transactions.
7. Pause batch/reporting or throttle concurrency by priority.
8. Prevent the autoscaler/deployment from adding unplanned instances.
9. Close pools on drained instances per lifecycle owner.
10. Update the inventory and confirm headroom has recovered.

Never randomly kill running sessions. Doing so can roll back transactions or cause business errors. If session termination is required, follow database runbooks in coordination with workload owners.

## 25. Runbook for database recovery or failover

After an outage, many instances may reconnect together:

1. Confirm the target endpoint and safe connection budget post-failover.
2. Temporarily throttle traffic and background jobs.
3. Check how many instances are reconnecting and warming up pools.
4. Apply backoff/jitter and stagger startups.
5. Open connections in waves; do not warm up all pools simultaneously.
6. Monitor rejected connections, DB CPU, memory, and query latency.
7. Ramp concurrency gradually as the database stabilizes.
8. Resume batch/reporting after primary requests.

Do not check merely whether the database accepts connections. Confirm query latency and throughput have returned to steady ranges before opening full traffic.

## 26. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sizing pools for a single instance | Fleet total breaches DB limit | Multiply by max instances incl. surge |
| Counting only steady-state replicas | Budget breach during deploy | Include rolling/blue-green overlap |
| Letting each service choose its own pool max | No global allocation | Allocate quotas at the database level |
| Ignoring auxiliary pools | Total potential underestimated | Inventory every `DataSource` |
| Treating a local semaphore as a global quota | Cluster total still exceeds limit | Static allocation or global coordinator |
| Scaling pool by replica count without coordination | Multiple instances scale up together past budget | Consistent global lease/quota |
| Setting high `minimumIdle` on all instances | Startup connection burst | Budget warmup and stagger startups |
| Ignoring multi-region failover | Target endpoint suffers a connection storm | Reserve failover budget and admission control |
| Assigning shared reserve to multiple services | Over-allocation | Assign an owner and quota issuance process |
| Monitoring only actual connections | Misses potential breach on scale/deploy | Track inventory potential as well |
| Using a proxy while counting only client connections | Misstated DB backend budget | Monitor frontend and backend pools separately |
| Enlarging pools when DB is saturated | Competing queries and rising latency | Lower concurrency, optimize DB |

## 27. Connection budget allocation checklist

- [ ] Hard limit and safe concurrency determined for each database endpoint.
- [ ] Reservations subtracted for admin, monitoring, migrations, batches, and headroom.
- [ ] Dedicated quotas allocated per service/workload.
- [ ] All `DataSource`s and auxiliary pools inventoried.
- [ ] Maximum pool size multiplied by maximum instance count.
- [ ] Rolling surge, blue/green overlap, and terminating pods included.
- [ ] Autoscaling `maxReplicas` aligned with the budget.
- [ ] Static allocation or consistent dynamic coordinator chosen.
- [ ] Local semaphores are not relied on for cluster-wide limits.
- [ ] Fairness defined across foreground, batches, and tenants.
- [ ] Client connections and backend connections separated when a proxy is used.
- [ ] Failover and multi-region connection surges accounted for.
- [ ] `minimumIdle` and pool warmup controlled.
- [ ] Pools drained and shut down properly per lifecycle.
- [ ] Admission control, bounded queues, and acquisition timeouts configured.
- [ ] Actual connections, potential connections, and allocated budgets monitored.
- [ ] Pre-deploy validation exists when pools or replicas change.
- [ ] Runbooks exist for over-budget, reconnect storms, and failover.

Allocating connection budgets is a fleet-wide problem: determine sustainable database capacity, reserve slices for operations and other workloads, and divide quotas by service and maximum coexisting instances. Total pool capacity must account for deployment surges, autoscaling, proxies, and failover. Static allocation provides auditable hard bounds; dynamic allocation is safe only with a consistent global coordinator. Combining inventories, admission control, bounded warmup, and actual/potential metrics enables many instances to share a database without triggering connection storms or exceeding processing capacity.
