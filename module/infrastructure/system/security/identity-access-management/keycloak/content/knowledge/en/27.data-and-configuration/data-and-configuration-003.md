# Connections, Pools, Timeouts, and Resource Limits

A login or token issuance request can consume multiple resources: HTTP processing capacity, database connections, CPU for credential verification, session/cache memory, and connections to LDAP or external identity providers. When a resource is held too long, new requests must wait; when queues grow unboundedly, one slow dependency can render the entire identity system unavailable.

In the **Data and Configuration** chapter, this lesson covers designing connections, pools, timeouts, and resource limits for Keycloak. The focus is the relationship between per-instance configuration, cluster-wide budgets, and infrastructure load capacity. The content applies to centralized identity management platforms in general, without delving into Java or Spring programming.

## 1. Learning Objectives

After this lesson, learners can:

- Distinguish open connections, active/in-use connections, and requests waiting on a pool.
- Calculate database connection budgets during scaling, rollouts, or auxiliary tasks.
- Distinguish connect timeout, pool wait, socket/read timeout, and overall operation deadlines.
- Configure pools and queues according to actual processing capacity.
- Read bottleneck signals to choose the right adjustment.
- Test load, failover, and recovery without measuring only a single login flow.

Option names, default values, and behavior depend on the Keycloak version, database, and HTTP client in use. Numbers in examples are illustrative data for reasoning, not default optimal configurations for every system.

## 2. Resource Map of a Request

```text
Request arrives at proxy
    → HTTP queue / processing at Keycloak
        ├─ CPU and memory
        ├─ database connection pool → database
        ├─ cache / cluster communication
        ├─ HTTP client pool → IdP / JWKS / external endpoints
        └─ LDAP, SMTP, or other integration connections when needed by the flow
```

Not every request traverses every branch. An API that verifies access tokens locally does not necessarily call Keycloak on every request; a system using frequent introspection creates a different direct load. Usage patterns dictate resource demand.

| Flow | Resources Requiring Close Observation |
|---|---|
| Password login | CPU for credential verification, database, thread processing capacity |
| Token refresh | Session state read/write, database/cache depending on architecture |
| External IdP login | HTTP pool, DNS, TLS, and IdP latency |
| LDAP federation | LDAP connections, queries, timeouts, and synchronization |
| Bulk admin / import / sync | Database, transactions, CPU, and contention with user traffic |
| JWKS fetch or backchannel | HTTP pool, key caching, and reload limits |

Therefore, "requests per second" alone is insufficient for sizing pools. You must know the mix of flows, resource hold times, and concurrent load bursts.

## 3. How Does a Database Connection Pool Work?

A pool retains a set of connections for reuse, avoiding establishing a connection and re-authenticating on every operation. When database work is needed, an operation borrows a connection from the pool; when that work finishes, the connection is returned for another operation to use.

States to distinguish:

| State | Meaning |
|---|---|
| Open/total | Total connections currently held by the pool |
| Active/in use | Connections currently borrowed by operations |
| Idle/available | Open connections ready to be borrowed |
| Pending/waiting | Operations waiting to acquire a connection |
| Creation/validation/removal | Activities opening, checking, or replacing connections |

High total connections alone does not prove the database is busy. Conversely, a small pool where all connections are held for a long time can create a large queue.

Keycloak provides the options `db-pool-initial-size`, `db-pool-min-size`, and `db-pool-max-size`. They describe the initial size, minimum level, and ceiling of the pool, respectively. [Keycloak — Database configuration options](https://www.keycloak.org/server/all-config#category-database).

### A Pool Does Not Make the Database Stronger

Increasing a pool allows more concurrent operations, but the database still has limits on CPU, I/O, memory, locks, and transaction throughput. Exceeding the sweet spot can make queries slower, hold connections longer, and increase queued requests.

Pool exhaustion may result from too small a pool, but can also stem from slow queries, long transactions, lock contention, network errors, or an overloaded database. Identify the root cause before raising the ceiling.

## 4. Calculating Cluster-Wide Connection Budgets

Pools are typically configured per instance. The database must sustain the sum across all instances plus other applications and tasks.

A planning inequality:

```text
N_peak × P_max + C_jobs + C_other + C_reserved ≤ C_database_limit
```

Where:

- `N_peak`: maximum number of Keycloak instances that can connect simultaneously.
- `P_max`: max pool per instance when instances share the same configuration.
- `C_jobs`: budget for tasks such as imports, migrations, or tools using separate connections.
- `C_other`: connections from other applications or services on the same database server.
- `C_reserved`: reserve for operations, recovery, and fluctuations.
- `C_database_limit`: actual connection limit enforced by the server, account, managed service, or database proxy layer.

If there are multiple pools/datasources or heterogeneous instances, sum each pool individually rather than using simple multiplication.

### Rollout Calculation Example

Suppose the database permits 300 connections with the following budget:

| Group | Planned Connections |
|---|---:|
| Operational reserve | 30 |
| Other applications | 50 |
| Auxiliary tasks | 20 |
| Remaining for Keycloak instances | 200 |

Normally there are 4 instances, but during a rollout 6 instances may coexist simultaneously. If each pool max is 30:

```text
6 × 30 + 20 + 50 + 30 = 280 ≤ 300
```

20 connections remain beyond the accounted reserve. This is only a connection-limit check; it does not prove the database handles 180 concurrent operations well.

If sized only for 4 instances with a pool of 50 each, steady state may fit the budget, yet rollouts or autoscaling will exceed the limit. Maximum replica limits must be tied to the database budget rather than set independently.

### Do Not Overlook Special Events

Account for rolling surges, supported canaries, nodes not yet closing connections, maintenance tasks, and temporary administrative processes. During database failover, the new server's connection capacity must also be suitable; do not calculate solely on the normal primary.

## 5. Fixed Pools, Elastic Pools, and Connection Hold Time

Keycloak's HA guide notes that setting initial, minimum, and maximum pool sizes equal can avoid the overhead of creating connections right when requests arrive, while reducing connection-creation bursts. This must fit within the calculated total budget. [Keycloak — Concepts for database connection pools](https://www.keycloak.org/high-availability/concepts-database-connections).

Fixed pools offer stability advantages but hold connections even during low load. With many deployments or low-usage tenants, evaluate that cost rather than multiplying a large pool everywhere.

Elastic pools can reduce idle connections, though traffic spikes and simultaneous startups can open many new connections at once. If choosing this approach, test connection establishment rates, warm-up time, and database limits.

### Estimating Average Busy Connections

A simple steady-state estimate:

```text
Average busy connections
    ≈ connection borrows per second × average hold time
```

For example, an instance with 400 connection uses per second and an average hold time of 25 ms:

```text
400 × 0.025 = 10 average busy connections
```

Do not immediately use 10 as the pool size. This is an average, excluding bursts, latency distributions, long-held operations, and safe database concurrency limits. One request may also borrow a connection multiple times; measure the true unit rather than assuming every request equals one transaction.

Reducing connection hold time often has a major effect. If hold time rises from 25 ms to 100 ms at the same rate, average demand in the example quadruples with unchanged traffic.

## 6. Distinguishing Timeout Types

| Timeout or Time Limit | Phase Being Bounded | Should Not Be Confused With |
|---|---|---|
| Pool acquisition wait | Pool has no free connection | Time to open a new network connection |
| Database connect/login timeout | Establishing and authenticating connection per driver | Full query execution duration |
| Statement/query timeout | A query per database/driver-supported mechanism | Total login request deadline |
| Transaction timeout | Transaction duration per corresponding mechanism | Connection lifetime |
| HTTP pool wait | Waiting for a slot/connection for an outgoing HTTP request | Connect timeout to IdP |
| HTTP connect timeout | Establishing an outbound connection | Time to read the full response |
| Socket/read inactivity timeout | Data wait interval per HTTP client semantics | Overall deadline if peer keeps sending small chunks |
| Operation deadline | Total budget for a defined flow | Each individual timeout |
| Proxy/client timeout | How long the caller is still waiting | Proof that the server has stopped processing |

Not every row in the table has a identically named Keycloak option. Identify the enforcement layer and options supported on the current version; do not invent a configuration variable just because the name sounds plausible.

Keycloak provides `db-connect-timeout` to configure the database driver's connect/login timeout within documented scope. It is not a parameter limiting all queries or pool wait time. [Keycloak — Database connection and login timeout](https://www.keycloak.org/server/db).

### Caller Timeout Does Not Guarantee Internal Work Has Stopped

A proxy can return a timeout while Keycloak or the database is still processing. If the client retries immediately, two operations may coexist. For one-time code exchanges, refresh tokens, or write operations, retry outcomes also depend on protocol semantics and committed state.

Therefore, know at which layer requests can be canceled, how transactions roll back, and which errors may be retried. Do not use infinite retries to mask an inconsistent time budget.

## 7. Time Budgeting for a Specific Flow

Consider a flow with required sequential steps. A design document might write:

```text
Caller deadline
    > proxy budget
        > service processing budget
            comprising wait + connect + processing + response + reserve
```

This is a coordination principle, not a formula replacing every timeout type. Some proxies use inactivity timeouts; some steps run in parallel; browser-based user actions comprise multiple distinct requests. Model the exact segment being bounded.

Example **design budget** for an automated request with a 10-second deadline:

| Item | Illustrative Budget |
|---|---:|
| Processing wait and resource acquisition | 0.5 seconds |
| Expected database processing | 1.0 second |
| One IdP call if flow requires | 2.0 seconds |
| Remaining processing and response transmission | 1.0 second |
| Reserve for jitter and coordination | Remaining time within agreed limit |

These numbers are not ready to copy into every flag. Connect timeout only applies when opening a new connection; an already-pooled connection behaves differently. If retries are allowed, the budget must cover all attempts and backoff intervals, not just a single call.

Do not sum percentiles across multiple metrics and treat the result as an accurate end-to-end percentile. Use tracing or end-to-end measurements to confirm actual total latency.

## 8. Connection Lifetime and Intermediate Devices

Databases, firewalls, NATs, or database proxies may close connections based on idle limits or absolute age limits. If the pool retains a connection closed by the other side, subsequent use may fail and require recreation.

Keycloak provides `db-pool-max-lifetime`: the maximum age limit of a connection in the pool; upon expiration, the connection is closed upon return and replaced as needed. It does not mean an in-flight query is cut off the exact moment the connection age reaches the limit. [Keycloak — Pool lifetime option](https://www.keycloak.org/server/all-config#category-database).

Cross-check:

- Database server age/idle limits.
- Limits of database proxies or managed database services.
- NAT/firewall behavior along the network path.
- Pool validation, connection replacement, and recovery capabilities.
- How DNS/failover is detected when creating new connections.

Do not set lifetime overly short just to avoid stale connection errors. Constant reopening incurs TLS/authentication overhead and reduces reuse effectiveness. Conversely, do not keep connections indefinitely when intermediate devices enforce incompatible limits.

An absolute age limit and an idle timeout are two distinct conditions. Choose lifetime per database and infrastructure documentation, then test both busy connections and sufficiently long-idle connections.

## 9. Example Budgeted Database Pool Configuration

Suppose the example budget allows a maximum pool of 30 per instance and the team selects a fixed pool:

```properties
# Illustrative keycloak.conf snippet
db=postgres
db-url-host=database.internal.example.net
db-url-port=5432
db-url-database=keycloak
db-username=keycloak_service
db-password=${KEYCLOAK_DATABASE_PASSWORD}

db-pool-initial-size=30
db-pool-min-size=30
db-pool-max-size=30
db-connect-timeout=5s
```

The password must be supplied from a managed source. Database TLS, CAs, and failover configuration must be set separately per engine and version; this snippet does not fully specify those requirements.

The 5-second connect timeout illustrates connection-opening time, not a promise that requests finish within 5 seconds. Initial/min/max equal to 30 also does not mean the database will always handle 30 concurrent queries at good performance.

A generic `db-pool-max-lifetime` value is omitted from the example because database and intermediate device limits must be known first. Similarly, acquisition wait or query timeouts must be configured at the actually supported layer and mechanism after defining desired behavior.

## 10. Outbound HTTP Pools Need a Separate Budget

Keycloak calls IdPs, JWKS, backchannel logout, and other services using functional HTTP clients. This HTTP pool is not the database pool.

Documented options include total pool size, per-route limit, connection request wait timeout, connect timeout, and socket timeout. [Keycloak — Outgoing HTTP requests](https://www.keycloak.org/server/outgoinghttp).

Example:

```bash
bin/kc.sh start \
  --spi-connections-http-client--default--connection-pool-size=64 \
  --spi-connections-http-client--default--max-pooled-per-route=16 \
  --spi-connections-http-client--default--connection-request-timeout-millis=1000 \
  --spi-connections-http-client--default--establish-connection-timeout-millis=3000 \
  --spi-connections-http-client--default--socket-timeout-millis=5000
```

These are illustrative values, not a default suitable configuration. Account for instance counts because a limit of 16 connections per route per instance can generate many total connections to the same IdP.

### Prevent One Slow Dependency from Exhausting Resources

Per-route limits help control concurrency toward a destination, though they do not automatically isolate every tenant or flow. If multiple features share a pool, a slow destination group can still increase contention for shared resources.

Increasing total pool size cannot substitute for a vendor's rate limit, bandwidth, or IdP capacity. Monitor pool wait, connection times, and errors by normalized destination, while maintaining URL/egress policies and TLS verification.

If retries are configured, total retry time must remain within the caller's wait window and fit method/business semantics. Simultaneous retries when an IdP recovers can trigger a new load wave; use finite attempt counts, backoff, and jitter as supported.

## 11. HTTP Workers and Queues Must Match the Pool

More requests can be processed concurrently than the number of database connections, since not every request uses the database for its entire duration. However, increasing worker counts excessively may simply create more requests waiting on the pool, consume more memory, and lengthen latency.

Keycloak provides `http-pool-max-threads` to bound the processing thread pool according to the server's model. Tuning must align with CPU and dependent resources rather than copying a large thread count from another system. [Keycloak — Thread pool concepts](https://www.keycloak.org/high-availability/single-cluster/concepts-threads).

### Queue Limits and Load Shedding

Queues help absorb short bursts, but do not increase steady-state throughput capacity. If incoming traffic exceeds completion capacity for an extended period, an unbounded queue will keep growing.

Keycloak has `http-max-queued-requests`; requests exceeding the limit are rejected with `503` via load shedding. Overload controls are also needed at proxies/load balancers. [Keycloak — Limit queued requests](https://www.keycloak.org/server/configuration-production#_limit_the_number_of_queued_requests).

Example configuration snippet to test:

```properties
http-pool-max-threads=60
http-max-queued-requests=200
```

These two values are not automatically derived from the database pool of 30 above. They must be based on request mix, CPU, wait times, and actual capacity.

An intuitive estimate: if the system genuinely completes around 400 requests/second in the segment under consideration, 200 queued requests represent roughly 0.5 seconds of work at that rate. This is not a guaranteed wait cap; when the database slows down, completion rate drops and the same queue can take much longer to drain.

Infrastructure or overload errors should not be interpreted as users entering wrong passwords. Distinguish `503`, dependency errors, and credential errors in observability and client handling.

## 12. CPU, Memory, and Operating System Resource Limits

| Resource | Consequence When Exhausted | What to Measure |
|---|---|---|
| CPU | Increased auth/processing time, timeouts, and queuing | Utilization, throttling, per-flow latency |
| Process-wide memory | Memory pressure, OOM kill, or restarts | Working set, peak, cache and queue sizes |
| File descriptors/sockets | Failures opening connections or network resources | Open count, ceiling, and churn rate |
| Bandwidth/TLS | Increased transfer and connection times | Throughput, handshake errors, request/response sizes |
| Disk/logs | Logging or local tasks slow down | Capacity, I/O, and growth rate |
| Database CPU/I/O/locks | Connections held long, pool full | Query latency, lock waits, long transactions |

Do not allocate the entire RAM limit to a single data region. The process also needs memory for other processing areas, connections, buffers, caches, and queued work. Increasing queues or worker counts also consumes additional memory.

In Kubernetes, `requests` affect scheduling, while `limits` bound usage via the corresponding resource mechanisms. Tightly capped CPU can slow requests even when the host node overall has spare CPU. When increasing replicas, also ensure nodes, the database, and integrated systems have remaining capacity.

Do not weaken password hashing strength or skip security checks just to achieve attractive throughput numbers. If an authentication flow carries significant CPU cost, size demand accurately and allocate appropriate resources or load coordination.

### Autoscaling Needs Dependency Bounds

Scaling from 4 to 12 Pods does not triple database capacity. It multiplies pools, cluster connections, and concurrent load on IdPs. `maxReplicas` must fit within the overall budget and failover/rollout scenarios.

If fixed pools warm up at startup, many Pods starting simultaneously create a connection storm. Test scaling and cluster-wide recovery, not just adding one Pod while the database is idle.

## 13. Observing Where Bottlenecks Occur

Correlate signals by instance, flow type, and dependency, avoiding high-cardinality labels like usernames, tokens, or arbitrary URLs.

| Combined Signals | Hypothesis to Test |
|---|---|
| Active pool hits max, pending rises, database still has headroom | Pool may be too small or connections are held improperly |
| Pool full, query latency/lock wait rises, database busy | Database or transactions are the bottleneck; increasing pool may worsen it |
| High CPU throttling, DB active not high | Instance processing capacity or CPU limits |
| HTTP pool wait rises only during brokered login | IdP or HTTP route/pool may be slow |
| Total connections spike during rollout | Budget omitted concurrent instances or startup opens in bursts |
| Errors after long idle periods | Connections closed by database/network without proper replacement |
| Proxy times out while server still processes long | Time budgets and cancellation mechanisms are misaligned |
| Memory rises with queue, throughput flat | Holding queued work rather than processing more |

Essential metrics include active/idle/pending connections, acquisition wait, hold duration, timeouts, connection creation/closure, database and HTTP latency, queues, CPU, and memory. Exact metric names must match the version and enabled checks.

Readiness health probes can reflect database issues, but do not replace diagnostic metrics. Liveness should also not be turned into an aggregate check of all dependencies that restarts the process whenever the database slows down.

Slow query logs and tracing can be useful, but require controlling overhead and sensitive data. Never put passwords, tokens, or personal data into logs just to investigate latency.

## 14. Load and Failure-State Testing

A verification plan in a representative environment should include:

1. **Baseline:** measure valid flows with a realistic request mix, both warm-cache and initial stages.
2. **Ramp:** gradually increase load to pinpoint where queues, pool waits, and latency begin rising sharply.
3. **Burst:** send short load spikes, observe queue limits and return to normal.
4. **Soak/long load:** check memory, connection churn, long transactions, and errors emerging over time.
5. **Slow dependency:** slow down the database or IdP in the lab; confirm finite timeouts and resource release.
6. **Failover:** switch primary or inject controlled network disruption; measure time to drop bad connections and reconnect.
7. **Scale/rollout:** confirm total connections remain within budget when multiple instances coexist.
8. **Recovery:** after load drops or dependencies recover, the system must drain queues without unscheduled cluster-wide restarts.

Verify protocol correctness as well, not just throughput. A token endpoint returning errors quickly for most requests is not a performance improvement if previously valid flows break.

Change only one clearly related parameter group at a time, recording hypothesis, outcome, and rollback conditions. When changing pools, CPU, timeouts, and query behavior together, it is hard to tell which change helped or caused failures.

## 15. Configuration Record to Store with the Deployment

To keep the configuration operable and upgradeable, document:

- Keycloak version, database, and relevant intermediate components.
- Maximum concurrent instances, including rollouts and failover.
- Cluster-wide connection budget, reserve margin, and database owner.
- Initial/min/max pool sizes and rationale.
- Timeouts, units, enforcement layers, and actual semantics.
- Lifetime/idle policies and database/network limits.
- HTTP pool, worker, queue, and process resource limits.
- Load mix, baseline, failure test results, and alert thresholds.
- Conditions requiring recalculation: adding tenants, changing IdPs, changing databases, increasing replicas, or upgrading versions.

Good connection and resource design keeps concurrency within the capacity of the entire dependency chain, bounds wait times, and sheds excess load observably. When pools, timeouts, and resource limits are tuned as a system, Keycloak can serve reliably and recover cleanly when databases or external providers experience issues.