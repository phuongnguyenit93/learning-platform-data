# Testing Database Restarts and Connection Pool Recovery

A database restart is an incident that can simultaneously invalidate many connections held by an application's connection pool. When a database stops, restarts, or returns to accepting connections, old connections may have been closed, timed out, or become stale. If multiple application instances detect errors simultaneously and open new connections within a short window, the newly started database can be overwhelmed by a connection storm. Conversely, if the pool retains broken connections too long or the application fails to retry properly, the service remains broken even after the database is operational.

Testing must evaluate the entire chain: the database stops accepting connections, in-flight requests are affected, the pool evicts unusable connections, the application opens new connections within limits, workload recovers, and data remains accurate. A database process transitioning to `ready` does not prove user journeys have recovered; connection pools may not have refreshed, in-flight transactions may remain unreconciled, and queues may still hold backlogs.

This lesson belongs to the `VALIDATION_TESTING_TYPE_RELIABILITY_TEST` module, focusing on SLIs/SLOs, soak testing, fault injection, failover, and incident recovery. Within the Comprehensive Practice chapter, it guides how to test database restarts alongside connection pool recovery, determine pre/post-restart connection states, handle stale connections and unknown-outcome transactions, bound reconnects/retries, measure RTO/RPO, and collect evidence from both user and database perspectives.

## 1. Test Objectives and Scope

A connection pool holds and reuses database connections to avoid connection-setup costs on every request. Pools typically manage minimum/maximum connection counts, acquire wait times, connection lifetimes, validity checks, and creating new connections on demand.

When a database restarts, connections held by the pool can enter one of several states:

- The connection was closed by the database, but the pool does not know yet.
- The TCP socket still exists on the client side, but the path or server session is gone.
- An active query on the connection was reset or timed out.
- The transaction committed, but the response was lost, leaving the application unaware of the outcome.
- A connection was returned to the pool after an error without being evicted.
- New connections were opened before the database was ready for normal workload.

Test objectives are to verify:

1. The application detects and handles connection errors per contract.
2. The pool evicts broken connections and stops handing out stale connections.
3. Reconnects are bounded with backoff/jitter and do not trigger a connection storm.
4. New requests recover within defined SLI/SLO and RTO targets.
5. In-flight transactions are classified accurately; retries do not create duplicate side effects.
6. Database and pool reach a stable post-restart state without backlogs or connection leaks.
7. Data acknowledged before the incident is preserved per RPO targets.

### 1.1. Distinguishing Database Restart, Database Failover, and Connection Pool Restart

These scenarios carry different impacts:

| Scenario | What Changes | Primary Risk |
|---|---|---|
| Database process restart | Database process/server stops and restarts | Old sessions closed, recovery log replay, startup time |
| Database host restart | Host/VM/container reboots | Network reset, storage attach, DNS/IP changes, readiness time |
| Database failover | Primary role moves to another node | Role transition, replication lag, fencing, read/write routing |
| Connection pool restart | Application or pool reinitializes | Reconnect burst, cold pool, warm-up latency spike |
| Network interruption | Path between app and database disrupted | Stale sockets, timeouts, inconsistent connection states |

A database restart test may share some effects with failover, but not every restart should be called failover. If the database stays on the same node and only restarts its process, no primary promotion occurs. If primary moves to a replica, additional checks for quorum, fencing, replication, and consistency are required.

### 1.2. Scope to Document Before Running

Record database engine/version, topology, primary/replica setup, connection pool implementation, driver version, application instance count, pool size, transaction mode, TLS/proxy path, and workload mix. These details dictate how stale connections are detected and how pools create new connections.

Do not assume all drivers share identical semantics. Some pools validate on borrow, some rely on keepalives or validation queries; some drivers auto-reconnect at the protocol layer but cannot recover lost transactions. Tests must reflect actual configuration.

## 2. Connection Lifecycle in a Pool

A pool typically manages states such as:

- **Idle:** connection sits in the pool, unused by any request.
- **Borrowed/In use:** connection is leased to a request or transaction.
- **Creating:** pool is opening a new connection.
- **Validating:** pool checks connection health before leasing or upon return.
- **Evicting/Closing:** connection is removed from the pool and closed.
- **Broken:** connection encountered an error and must not be reused.

Normal flow:

1. Request asks for a connection.
2. Pool provides a valid idle connection or creates a new one within capacity.
3. Application runs queries/transactions.
4. Application commits or rolls back depending on outcome.
5. Connection returns to the pool if healthy; if broken, it must be evicted.

When the database restarts, the state tracked by the pool may diverge from actual server state. The pool may still mark a connection idle while the server has already closed the session. The error surfaces only when the next request uses that connection.

### 2.1. Connection Validation

Validation helps detect unusable connections before handing them to requests. Mechanisms include:

- Driver-level `isValid` or lightweight ping.
- Pool-executed validation query.
- TCP keepalive or protocol heartbeat.
- Checking connection age and idle duration.
- Checking error flags marked by the driver after prior use.

Validation does not guarantee the connection stays healthy for the next query. The database may restart right after validation succeeds. Applications must still handle errors on every operation rather than treating validation as a substitute for error handling.

Validation queries also carry overhead. Sending a check query on every request can noticeably add database load. Choose mechanisms and frequencies based on driver/pool behavior, measure overhead, and verify post-restart behavior.

### 2.2. Idle Timeout and Maximum Lifetime

Pools typically configure limits on idle duration and total connection age. These caps remove aging connections before proxies, firewalls, or the database close them. If connection lifetime exceeds network-layer timeouts, the pool may lease a socket already dropped by a middlebox.

Improper lifetime settings can cause churn: many connections expire nearly simultaneously, forcing the pool to reopen a large burst. Use lifetime jitter if supported by the pool or stagger connection creation times. Thresholds must align with the database, proxies, and infrastructure policies.

### 2.3. Pool Size and Wait Queues

An overly large `max_size` can exhaust database workers/sessions when many instances open pools simultaneously. An overly small pool creates long wait queues and raises latency. After a restart, if every instance tries to fill back up to max size immediately, the database can be overloaded right as it becomes available.

Compute potential total connections:

\[
Connections_{potential} = Instances \times PoolMaxPerInstance + OtherClients
\]

This is a capacity estimate; include migrations, monitoring, admin tools, workers, and other services sharing the database. Do not look solely at one instance's max pool size.

## 3. Common Connection Errors During Database Restart

Errors depend on restart timing, driver, protocol, transactions, and network layers.

| Observed Error | Possible Cause | Application Behavior to Verify |
|---|---|---|
| Connection reset/refused | Server closed socket or not yet listening | Pool evicts connection and retries within budget |
| Connection timeout | Database not ready, network drop, or backlog | Bounded timeout; threads do not hang indefinitely |
| Broken pipe/socket closed | Client wrote to a closed connection | Broken connection is not reused |
| Authentication/handshake error | Credentials, TLS, or service not ready | Distinguish config errors from transient failures |
| Too many connections | Reconnect burst or excessive pool capacity | Backpressure, pool sizing, and retry controls |
| Query cancelled/interrupted | Database restart aborted query | Transaction state resolved or marked unresolved |
| Serialization/deadlock error | Contending transactions or post-recovery retry | Retry only per error type and transaction semantics |
| Read-only/role error | Connected to non-primary or stale role node | Routing/role validation before writes |

A connection error does not guarantee the transaction rolled back. If the server committed but the response was lost, the client may see a timeout even though data was persisted. That is why write operations cannot be retried blindly.

## 4. Transaction State When Connection Drops

When the database restarts mid-transaction, the client may not know whether the transaction committed. Distinguish these stages:

- Query sent, not yet processed by server.
- Server partially executed, not yet committed.
- Commit durably persisted by database, ACK not yet delivered to client.
- Client received commit ACK and returned response to user.
- Transaction replicated per durability contract.

If connection drops before receiving the commit result, the operation may be in `UNKNOWN` state. Retrying the same business action can cause duplicates if not idempotent.

### 4.1. Idempotency and Transaction Markers

For retryable writes, use a unique idempotency key or operation ID. The database can store the key and outcome in the same transaction so retries return the prior result instead of repeating the side effect.

A test should maintain an external manifest containing:

- Operation ID and idempotency key.
- Expected payload/values or checksum.
- Send timestamp, ACK state, and transaction marker.
- Outcome observed at the client.

After restart, query the database and reconcile against the manifest to classify operations as committed, missing, duplicate, or unresolved. Never treat client logs as the sole source of truth for whether a transaction committed.

### 4.2. Do Not Automatically Retry Every Error

Retrying can suit transient connection errors when operations are idempotent. However, retrying a transaction with an unknown commit outcome can cause duplicates. For non-retryable errors, return an explicit error and provide a way to look up operation status.

Retry policy must specify:

- Which errors are retryable vs. fail-fast.
- Maximum attempts and total deadline.
- Backoff and jitter.
- Idempotency requirements.
- How unknown-outcome operations are handled.
- When circuit breakers open or workload backpressure applies.

## 5. Database Readiness and Pool Recovery

A running database process does not mean the database is ready for workload. Startup can involve log recovery, crash recovery, journal replay, storage mounting, configuration application, cache warming, replication initialization, and opening listeners.

A readiness check should reflect capability to serve the right traffic type. For write-capable apps, verify the database holds a writable role and can complete an appropriate check. Never rely on a TCP port check alone if the database is not yet ready for transactions.

### 5.1. Readiness, Liveness, and Startup Probes

- **Liveness:** is the process alive and able to continue running?
- **Readiness:** is the instance eligible to accept new traffic or connections?
- **Startup probe:** did the process finish booting within the allowed window?

These three signals serve different purposes. If a liveness probe is too aggressive, the orchestrator may repeatedly restart the database during crash recovery. If readiness flips too early, applications may open connections before recovery finishes.

### 5.2. Connection Pools Should Not Warm Up Simultaneously Without Bounds

Once the database becomes ready, application instances may open new connections concurrently. If 50 instances each open 30 connections immediately, the database faces 1,500 concurrent handshakes and authentications on top of recovery workload.

Control measures:

- Limit concurrent connection creation per pool.
- Use exponential backoff with jitter when connection creation fails.
- Warm up gradually based on load and database capacity.
- Avoid creating min-idle connections across all instances at the exact same instant if unnecessary.
- Bound the connection wait queue and return controlled errors under overload.
- Use circuit breakers/backpressure to protect the database during startup.

### 5.3. Pool Validation After Restart

Pools must discard stale connections when drivers report errors. Some pools validate on borrow; others close idle connections when detecting errors or receiving driver events. Verify in practice:

1. Are pre-restart idle connections detected as stale?
2. Are borrowed connections marked broken after errors?
3. Are broken connections discarded rather than returned to the pool?
4. Do subsequent requests obtain fresh connections?
5. Does the pool stay within max size and concurrency budgets when opening connections?
6. While the database is not ready, does the pool back off rather than spin infinitely?

Do not inspect only final pool size. Measure active/idle/creating/pending connections and acquire failure rates over time.

## 6. Connection Storms and Retry Storms

A connection storm occurs when many clients open new connections simultaneously, typically after a restart or network recovery. A retry storm occurs when many failing requests retry concurrently, piling load onto the database or application.

These two phenomena amplify each other:

1. Database restart breaks old connections.
2. Many requests fail simultaneously.
3. Pools create new connections while the database is still recovering.
4. Connections fail; requests retry immediately.
5. Each retry triggers another connection acquire or query.
6. The newly ready database is overwhelmed by handshakes, authentication, and query bursts.
7. Readiness/latency degrades, causing further timeouts and retries.

### 6.1. Exponential Backoff and Jitter

Exponential backoff increases wait intervals between retries. Jitter introduces variance so clients do not retry in lockstep.

Illustrative example:

```text
base_delay = 200 ms
max_delay = 5 s
attempt = 0

while attempt < max_attempts and before_deadline():
    try:
        return acquire_connection_and_execute()
    catch retryable_connection_error:
        delay = min(max_delay, base_delay * 2^attempt)
        wait(random_between(0, delay))
        attempt += 1

fail_with_controlled_error()
```

This is pseudocode, not a recommended configuration for every driver. Retry duration must stay within the request/session deadline; backoff must not exceed acceptable user wait times.

### 6.2. Bounding Total Concurrency

Per-instance pool limits may not suffice when instance counts are large. Compute total cluster connection budget and reserve headroom for admin, migrations, monitoring, replication, and background jobs.

Mechanisms include:

- Per-instance max pool size.
- Connection creation concurrency limits.
- Bounded queues and acquire timeouts.
- Global rate limits for reconnects or warm-up.
- Bulkheads separating read/write or background workloads.
- Circuit breakers when the database is not ready or error rates exceed thresholds.

### 6.3. Avoiding Nested Retries

Drivers, pools, service clients, and job runners may each retry independently. If each layer allows 3 attempts, a single operation can generate far more calls than intended. Understand retries at every layer and enforce a shared deadline/budget.

## 7. Planning SLI/SLO, RTO, and RPO Measurements

Database restart tests must measure from the application and user perspective, not merely process restart duration.

Useful SLIs:

- Database connection acquisition success rate.
- Business request completion rate within deadline.
- Connection acquire latency p50/p95/p99.
- Query latency and transaction latency.
- Count of failed connections, stale connections, and reconnects.
- Retry, timeout, and unresolved operation counts.
- Time from database restart to readiness.
- Time from first user impact to user-facing recovery.
- Post-recovery queue/backlog and replication lag.

### 7.1. Defining Actual RTO

Actual RTO should be measured from when user-facing impact begins until critical capability recovers per defined criteria.

\[
RTO_{actual} = t_{user\_recovered} - t_{first\_impact}
\]

`user_recovered` is not when the database process reports ready. It must require that the connection pool can issue new connections, business requests succeed accurately, and required recovery conditions meet thresholds.

Can be decomposed into:

| Phase | Observable Milestone |
|---|---|
| Database stop/start | Process stop and start events |
| Crash recovery | Database completes log recovery |
| Database readiness | Readiness probe passes with proper role |
| Pool detection | Pool recognizes old connections are broken |
| Pool rebuild | New connections created and validated |
| First success | First business request completes accurately |
| Stable recovery | SLIs meet thresholds continuously; backlog/lag drained |

Phases may overlap. Use actual timestamps; do not sum overlapping durations as if sequential.

### 7.2. Defining RPO and Data Loss

Actual RPO is the window of potentially lost data between the incident and the latest consistently recoverable point. For a simple database restart on the same storage, RPO can be 0 if the durability contract holds, but must be verified via transaction markers. If restart triggers replica failover or backup restore, RPO may differ.

After recovery, reconcile:

- Transactions ACKed prior to restart.
- Transactions committed whose client never received an ACK.
- Operations in-flight or timed out.
- Presence of the final transaction marker and sequence.
- Duplicates or side effects re-created by retries.

Do not infer RPO from pre-restart replication lag alone. Read data after recovery and reconcile against an independent manifest.

## 8. Designing Safe Fault Injection

Choose a restart mechanism appropriate for the test environment. You can stop the database process/container, restart the instance via orchestration, or simulate a network interruption between application and database. Each probes a different failure mode.

Before injecting the fault:

- Confirm the target is the test database matching the run ID.
- Verify a backup/restore path or reproducible test data exists.
- Record role, topology, replica lag, and health baseline.
- Generate transaction markers and an external manifest outside the database.
- Record pool stats, connection IDs if supported by the driver, and workload baseline.
- Lock fault duration, kill switch, and stop criteria.
- Ensure a person/automation owns cleanup and recovery verification.

Never restart shared or production databases simply to run automated regression suites. If a test requires higher blast radius, use a dedicated environment under operational procedures.

### 8.1. Fault Profiles

| Profile | How Created | Objective |
|---|---|---|
| Clean restart | Controlled restart | Pool evicts old connections and recovers properly |
| Abrupt stop | Sudden process/container kill | Connection error detection and log recovery |
| Extended startup | Delay database readiness | Backoff, readiness, and acquire timeouts |
| Network cut | Block app-to-database path for set window | Stale sockets, timeouts, and reconnects |
| Restart under load | Restart while workload runs | Request impact, transaction state, and RTO |
| Repeated restarts | Scheduled multiple restarts | Pool leaks, resource leaks, and repeatable recovery |
| Restart with long transactions | Open transactions present | Rollback/unknown states and data integrity |
| Restart with many app instances | Multiple pools reconnect together | Connection storm and capacity |

Start each run with one primary profile for clear attribution. Only after understanding individual outcomes should you combine restarts with packet loss, overload, or replica failover.

## 9. Step-by-Step Practical Scenario

### 9.1. Establishing the Baseline

1. Start the database and application in a healthy state.
2. Verify database role, readiness, connection limits, and pool configuration.
3. Generate a set of uniquely identified operations; record an independent manifest.
4. Run a representative workload covering reads, writes, and multi-step transactions.
5. Record request success, latency, active/idle/pending pool counts, and database sessions.
6. Verify marker data committed and is readable.

The baseline must stabilize before restarting. If the pool already hits acquire timeouts or the database nears connection limits, fault results will not isolate the restart's impact.

### 9.2. Triggering Restart Under Load

1. Record timestamp and fault ID.
2. Restart the database per selected profile.
3. Continue generating workload requests; do not exceed the profile load.
4. Capture acquire errors, resets, timeouts, query failures, and transaction states.
5. Record pending/unresolved operation counts.
6. Observe database startup and readiness.
7. Once ready, monitor the rate at which pools create new connections.
8. Measure first successful request and time to SLI stabilization.

Do not halt workload immediately when the database stops if the goal is measuring user impact. However, enforce load caps and a kill switch to prevent prolonged overload.

### 9.3. Verifying the Pool Evicts Broken Connections

After restart, issue requests hitting both connections that were idle and connections that were active before the incident. Confirm stale connections are evicted or errors are handled without returning unhealthy connections to the pool.

Compare pool metrics with the database session list. If the pool reports idle connections with no corresponding database session, investigate validation and eviction behavior. If errors appear only on the first post-restart query, record stale connection detection latency.

### 9.4. Verifying Reconnects and Warm-Up

Monitor connection creation rates over time and per instance. The database should not receive the entire max pool burst at once if capacity is lacking. Verify backoff/jitter distributes reconnects and pool acquire timeouts prevent request threads from blocking indefinitely.

### 9.5. Reconciling Transactions and Data

Read the independent manifest and verify operation IDs, commit states, duplicates, and invariants. Operations with unknown outcomes must be queried via idempotency key or an operation status endpoint. Never retry data creation before resolving the prior operation's state.

### 9.6. Verifying Stability and Cleanup

Continue measuring across the defined stable window. Confirm the connection pool stops fluctuating abnormally, database session counts stay within budget, queues drain, replication lag meets thresholds, and request latency returns to baseline. Clean up test data, release locks, and archive evidence before closing the run.

## 10. Test Matrix for Database Restarts and Pool Recovery

| Scenario | What to Check | Passing Evidence |
|---|---|---|
| Restart with idle pool connections | Pool detects and evicts stale connections | Idle/evicted counts, validation results, request outcomes |
| Restart with active connections | Failed requests classified; broken sockets not reused | Driver errors, broken connection count, pool state |
| Restart mid-transaction | Rollback/commit/unknown handled accurately | Operation IDs, commit markers, manifest reconciliation |
| Slow database startup | Pool does not spin infinitely or trigger a storm | Connection creation rate, retry delays, acquire timeouts |
| Multi-instance simultaneous reconnect | Total connection burst stays within capacity | Sessions, handshake rate, pool creating/pending |
| Repeated restarts | No connection, thread, or permit leaks | Pool size, open files/sockets, thread count, resource trends |
| Database ready but read-only role | Writes do not hit wrong node | Role checks, routing, write errors, recovery |
| Freshly started connection pool | Bounded warm-up without blocking service | First success, pool fill rate, request latency |
| Client timeout after commit | Retries create no duplicates | Idempotency keys, transaction markers, duplicate count |
| Network partition then recovery | Stale sockets replaced and pool converges | TCP errors, reconnects, pool state, SLIs |
| Connection limit reached | Backpressure/fail-fast instead of resource exhaustion | Rejections/acquire timeouts, DB session count |
| Cleanup after aborted test | Faults and fixtures cleaned | Run manifest, janitor results, zero residual sessions |

## 11. Metrics and Telemetry to Collect

Measure across the application pool, database, network, and user-facing requests. A single layer cannot explain full recovery.

| Layer | Metric/Event | Meaning |
|---|---|---|
| Application | Request success/error, timeouts, p95/p99 latency | Do users complete functions? |
| Pool | Active, idle, pending, max, acquire latency, acquire timeouts | Does the pool have enough connections and allocate properly? |
| Pool lifecycle | Created, closed, evicted, validation failed, broken | Are old connections detected and replaced? |
| Reconnect | Connection creation rate, retry count, backoff duration | Is there a connection or retry storm? |
| Database | Sessions, max connections, accept rate, startup/readiness | Is the database ready with sufficient capacity? |
| Database workload | Query latency, transaction rate, lock waits, CPU/I/O | Does recovery workload overload the database? |
| Network | Resets, retransmits, connect latency, DNS/TLS errors | Is the network path stable? |
| Data | Commit markers, missing/duplicate, unresolved operations | Is data preserved? |
| Recovery | First success, stable recovery, queue drain, RTO/RPO | When did the service actually recover? |

Break down metrics by service instance, pool name, database role, region, and workload class. Avoid high-cardinality labels like connection ID or user ID; keep details in controlled logs/traces.

### 11.1. Computing Connection Pool Recovery Time

Useful milestones:

\[
T_{pool\_first\_valid} = t_{first\_valid\_connection} - t_{database\_ready}
\]

\[
T_{pool\_capacity} = t_{pool\_target\_capacity} - t_{database\_ready}
\]

\[
T_{user\_recovery} = t_{stable\_user\_success} - t_{first\_impact}
\]

`T_pool_first_valid` measures when the pool obtains its first healthy connection. `T_pool_capacity` measures when the pool reaches target capacity if needed. `T_user_recovery` reflects steady service restoration from the user's perspective.

### 11.2. Connection Churn

Count connections created/closed over time. High churn right after a restart can be normal during warm-up, but prolonged churn may indicate overly aggressive validation, too-short max lifetimes, mismatched network idle timeouts, or the database repeatedly resetting sessions.

## 12. Calculation Example and Pass/Fail Criteria

Suppose an application has 8 instances, each with `maxPoolSize=20`. Theoretical max pool size is 160 connections, excluding workers, migrations, and monitoring. The database has a 250-session limit; the team reserves 40 sessions for admin/replication and 30 for other services. Remaining budget for the app under test is 180, so 160 fits projected capacity—though it still needs empirical testing.

During the test, the database stops serving at 14:00:00. The first probe observes a business error at 14:00:02. Database readiness returns at 14:00:18. The pool creates its first valid connection at 14:00:21. The first business request succeeds at 14:00:25. SLIs stabilize and queues drain at 14:00:50.

By the user recovery definition:

\[
RTO_{actual} = 14{:}00{:}50 - 14{:}00{:}02 = 48\ seconds
\]

The pool acquired its first valid connection 3 seconds after database readiness, but the service achieved stable recovery only 48 seconds after first impact.

Suppose the manifest recorded 10,000 ACKed operations prior to restart. Post-recovery, all 10,000 operations exist exactly once and checksums/invariants pass. Zero unresolved operations and zero duplicate side effects exist. Within the tested data scope, the test observed no data loss; the report must still record the recovery point and oracle limitations.

Pass/fail criteria must be defined upfront:

- Zero loss of ACKed transactions per durability contract.
- Zero duplicate side effects from retries.
- Actual RTO does not exceed target.
- Connection creation rate and total sessions stay within budget.
- Pool issues no stale connections after detecting the restart.
- Acquire timeouts and request error rates remain within SLO.
- Stable window holds for full duration and queues/replication lag stay within bounds.

## 13. Common Design and Testing Pitfalls

- **Waiting only for the database port to open:** the process may listen before it is ready to serve workloads.
- **Equating database ready with service recovered:** pools may still hold stale connections and requests may still fail.
- **Retaining stale connections in the pool:** requests keep receiving server-closed sockets.
- **Creating the entire pool simultaneously:** reconnect bursts overload the newly restarted database.
- **Retrying without backoff/jitter:** instances retry in lockstep.
- **Retrying every transaction:** committed operations whose ACKs were lost can duplicate.
- **Omitting acquire timeouts:** request threads wait indefinitely on the pool and exhaust workers.
- **Excessive pool max size:** combined sessions across instances exceed database capacity.
- **Overly frequent validation:** validation itself adds significant load and latency.
- **Ignoring active connections:** validating only idle connections misses interrupted transactions.
- **Skipping role checks after failover:** writes may hit a read-only replica or old node.
- **Skipping data reconciliation:** HTTP success is treated as sufficient even if transaction markers are missing.
- **Running only a single restart:** misses cumulative leaks or churn over multiple cycles.
- **Not verifying cleanup:** leftover fault rules, workers, or test data corrupt subsequent runs.

## 14. Procedure for Executing the Test

1. **Define topology and goals:** database engine/version, role, pool/driver, instance count, capacity, and SLIs/SLOs.
2. **Lock RTO/RPO:** define first impact, user recovery, transaction ACK, and recovery point.
3. **Prepare fixtures:** run ID, namespace/schema, operation manifest, and independent transaction markers.
4. **Measure baseline:** database readiness, sessions, pool active/idle/pending, latency, error rate, and queues.
5. **Choose restart profile:** clean restart, abrupt stop, slow startup, restart under load, or network cut.
6. **Inject fault:** record fault ID and actual timestamps; keep workload within profile limits.
7. **Monitor connections:** stale detection, broken/evicted connections, creation rate, acquire wait, and retries.
8. **Monitor user journey:** request success, latency, timeouts, first success, and stable recovery.
9. **Reconcile data:** transaction ACKs, unresolved operations, missing/duplicates, and invariants.
10. **Evaluate capacity:** total sessions, pool churn, database CPU/I/O, lock waits, and backlog.
11. **Cleanup and verify:** stop workload, remove fault, clean fixtures, release locks, and verify baseline environment.
12. **Report:** compute RTO/RPO, error rates, pool recovery, and attach evidence.

Overall flow:

```mermaid
flowchart TD
    A[Topology, SLIs/SLOs, and RTO/RPO] --> B[Fixtures and transaction manifest]
    B --> C[Database and pool baseline]
    C --> D[Controlled database restart]
    D --> E[Measure request and connection errors]
    E --> F[Database readiness]
    F --> G[Pool evicts stale and reconnects with bounds]
    G --> H[User journey recovers]
    H --> I[Transaction reconciliation and stable window]
    I --> J[Cleanup and reporting]
```

## 15. Result Reporting and Evidence

An auditable report needs:

- Database engine/version, topology, role, and restart profile.
- Application build, driver/pool version, pool configuration, and instance count.
- Cluster-wide connection budget, database session limit, and remaining headroom.
- Baseline pool stats, database health, workload, and SLIs.
- Fault ID, restart timestamp, database ready timestamp, and any role transitions.
- Count of failed old connections, failed validations, evictions, and newly created connections.
- Connection creation rate, acquire latency, pending waiters, and acquire timeouts.
- Request/attempt/operation results, retry counts, timeouts, and user-facing latency.
- Transaction manifest, markers, missing/duplicate/unresolved counts, and data integrity results.
- Actual RTO, pool recovery time, stable window, queue drain, and actual RPO.
- Logs, metrics, traces, database events, and cleanup report.
- Timestamp skew, telemetry limits, and unverified assumptions.

Distinguish `observed`, `derived`, and `estimated`. For instance, the database readiness event is observed; RTO computed from first impact to stable recovery is derived; transaction commit time may be estimated if the engine lacks reliable markers. State the source of each milestone clearly.

## 16. Completion Criteria

The test passes when predefined conditions are proven with evidence:

- Database restart/recovery completes and readiness accurately reflects serving capability.
- Pool detects and evicts stale/broken connections.
- New connections are created within concurrency/rate budgets.
- Acquire requests have bounded timeouts and never hold threads indefinitely.
- Retries use backoff/jitter, deadlines, and appropriate idempotency.
- ACKed transactions are preserved; unknown-outcome operations are reconciled.
- Zero duplicate side effects or data invariant violations occur.
- User-facing SLIs recover within target RTO and hold across the stable window.
- RPO is proven via recovery points and transaction markers rather than replication lag alone.
- Pool/database show no ongoing churn, connection leaks, abnormal queue backlogs, or orphaned resources.
- Faults and fixtures are cleaned up; environment returns to baseline.

If the database process is running yet the pool still issues stale connections, the test fails. If the first request succeeds yet queues remain backed up or latency violates SLO, stable recovery is not yet achieved. If a client times out when the transaction might have committed, hold it as unresolved until reconciled; never retry blindly or immediately treat the data as lost.

Testing database restarts alongside connection pool recovery proves both the database and application can recover after losing sessions. Combining clear preconditions, bounded fault injection, pool validation, backoff reconnects, idempotency, transaction reconciliation, and user-facing measurement enables teams to determine real recovery times, protect data, and avoid turning a restart into a secondary connection storm.
