# Building a Runbook for Stale Cache, Connection Exhaustion, and Timeouts

Three incidents easily confused in MyBatis applications are returning stale data, failing to acquire a connection, and query timeouts. They can also cascade into a chain: clearing caches broadly sends extra load to the database, connections stay held longer, and requests begin timing out.

An operational runbook must help responders pinpoint the failing stage, gather sufficient evidence, take a clearly scoped action, and verify that both data and resources have recovered. "Restarted and errors went away" neither explains the root cause nor proves the issue will not return.

This lesson belongs to the **Operations** chapter of **MYBATIS**, building a runbook for all three incident branches while accounting for `SqlSession` lifecycles, caching, transactions, pools, JDBC drivers, and Spring Boot integration.

## 1. Prepare Baseline Information Before an Incident Occurs

A runbook should capture pre-defined details:

| Information | What to Record |
|---|---|
| Application scope | Service, environment, instances, and release |
| Data path | Datasource, factory, database, schema, primary/replica if any |
| Operational thresholds | Target latency, timeouts, normal load, and connection budget |
| Cache policy | L1/L2, provider, write sources, acceptable staleness |
| Diagnostic paths | Dashboards, traces, statement loggers, and driver version details |
| Available mitigations | Load shedding, controlled cache bypass, pool/timeout config, query handling |
| Exit criteria | Accurate data, stable resources, and error rates back within acceptable bounds |

This information avoids having to guess during an incident which factory a mapper uses or whether caches are shared across instances.

Every operational change must log its timestamp, scope, before/after values, and observed outcome. Changing multiple parameters at once destroys the ability to tell which factor worked.

## 2. Triage by Stage, Not Only by the Word "Timeout"

```mermaid
flowchart TD
    A[Stale result or request failure detected] --> B{Result freshness wrong?}
    B -->|Yes| C[Compare data versions and read path]
    B -->|No| D{Connection acquired?}
    D -->|No| E[Investigate pool, connection opening, and datasource]
    D -->|Yes| F{Waiting on execute, lock, network, or result reading?}
    F --> G[Investigate timeout at exact stage]
    C --> H[Check cache, transaction, and replica]
    E --> I[Reduce pressure and locate where connections are held]
    G --> J[Identify statement and transaction outcome]
```

An outermost exception can wrap multiple causes. Read the cause chain, SQLState, driver error codes, and pool details if available.

### Critical Distinctions

| Symptom | Do Not Automatically Conclude |
|---|---|
| Failed to borrow connection within configured wait | Insufficient to blame a broken driver or demand a larger pool |
| Request timed out | Does not prove SQL was canceled or the transaction rolled back |
| Database holds new value while API returns old value | Does not prove MyBatis cache caused it; could be transaction, replica, or another cache |
| Parameters log present | Does not prove batch flushed or transaction committed |
| No new SQL logs | Could be a cache hit, wrong logger, or execution never reached JDBC |

## 3. Minimum Evidence Pack for Every Branch

Collect within the necessary scope:

- Onset time and impacted time window.
- Trace or diagnostic ID, handling instance, and release.
- Statement ID and actual datasource/factory.
- Operation type: read, write, batch, or cursor.
- Root exception, SQLState, and vendor code where available.
- Concurrent load, error rate, latency, and pool state.
- Recent changes: releases, migrations, caches, drivers, pools, or traffic sources.

For stale data, add record version or comparison values sufficient to confirm freshness. For write failures, add business keys or job IDs used to inspect post-failure state.

Do not enable TRACE across all mappers by default. SQL logs can contain parameters and result data; if needed, enable only the targeted statement and restore once evidence is captured.

## 4. Runbook A: Application Returns Stale Data

### A1. Confirm It Is Truly the Same Data

Compare IDs, tenant, filters, data source, and read permissions. Before calling it stale, rule out requests reading the wrong tenant, wrong schema, or a different record with a similar display code.

If the system versions records, compare reliable versions rather than relying solely on timestamps across machines. Clocks and update semantics can differ.

Example verification read:

```sql
SELECT id, tenant_id, display_name, version
FROM customer
WHERE tenant_id = ?
  AND id = ?;
```

The verification path must read the authoritative source per architecture. Reading from another replica is insufficient to prove primary and API disagree.

### A2. Verify How Far the Write Progressed

Check whether the transaction committed normally, or only flushed, returned from the mapper, or rolled back afterward.

If connection errors occurred near commit, do not assume data was definitely not written. Cross-check state via job key or business key before retrying writes.

### A3. Identify Which Layer May Return Stale Values

| Layer | Symptoms and Scoping |
|---|---|
| `SqlSession` local cache | Repeated calls inside the same session/transaction issue no new JDBC query |
| MyBatis second-level cache | Fresh sessions still serve cached namespace results |
| Application or HTTP cache | The mapper may not even be invoked for the observed request |
| Database replica | SQL actually executes, but the read source has not yet seen the writer's commit |
| Snapshot transaction | The same transaction may continue seeing a snapshot per isolation level |
| Wrong routing/key | Identical-looking query, yet different datasource or context |

Do not use disabling one cache as proof that all remaining cache layers were bypassed.

### A4. Inspect Local Cache and L2 Properly

Key points to remember:

```text
SqlSession.clearCache(): clears local cache of that session.
useCache=false: controls use of second-level cache for the statement.
localCacheScope=STATEMENT: limits local cache reuse to statement scope.
```

`useCache=false` does not disable the local cache by itself. A read path needing freshness verification should be designed with an appropriate session and transaction; do not open an extra session inside an active transaction and treat it as the same read context.

For L2, check:

- Do writers and readers share the same cache scope?
- Does another namespace write to the table being queried?
- Are there writers using direct JDBC, background jobs, or other applications?
- Do multiple instances maintain separate in-memory caches?
- Do cache keys reflect tenant or data context?
- Can an older reader repopulate stale data after invalidation?

MyBatis does not automatically build a table dependency graph across all namespaces and all applications.

### A5. Select a Clearly Scoped Temporary Mitigation

Depending on implemented mechanisms, you may:

- Bypass cache for the specific read path within verification scope.
- Invalidate the specific entry if the provider supports targeted key operations.
- Invalidate the relevant namespace cache if that is a controllable scope.
- Route a read path to the authoritative source when architecture supports and allows it.
- Throttle or pause the diverging write source while fixing the sync mechanism as designed.

Before clearing a namespace or multiple instances, estimate the cache-miss load hitting the database. A broad clear can trigger a new pool and timeout incident.

Clearing caches only addresses current state. If external writers still omit invalidation, stale data will reappear.

### A6. Verify Recovery

Use a controlled test update or an actual update with known state to verify:

1. Commit is confirmed at the write source.
2. Readers serving traffic receive the right version per contract.
3. All involved instances behave consistently.
4. Writing and rolling back does not publish uncommitted data.
5. No sustained cache-miss spike overloads the database.

If relying on expiration intervals, measure time from update until the new value becomes visible. Do not treat MyBatis `flushInterval` as an automatic guarantee of system-wide maximum staleness.

## 5. Runbook B: Connection Exhaustion or Long Pool Waits

### B1. Distinguish Waiting on Pool from Opening Connections

Two distinct failures:

```text
Unable to borrow an available connection within the pool wait timeout.
```

and:

```text
Pool or driver cannot open a new connection to the database.
```

The second branch can involve network, authentication, TLS, server health, or connection limits. The first can stem from all connections being held long, load spikes, or connections not being returned.

### B2. Observe Concurrent Metrics

| Metric | Interpretation |
|---|---|
| Active/leased connections | Connections currently borrowed; does not mean all are running SQL |
| Idle connections | Connections available to borrow in the pool |
| Pending/waiting | Threads or requests waiting to borrow |
| Acquisition time | Wait time to borrow a connection |
| Usage/hold time | How long a connection is held before return |
| Connection creation failures | Problems opening additional connections |
| Database session/lock state | Server busy on SQL, waiting on locks, or idle in transaction |

The pattern `active` at ceiling, `idle=0`, `pending` rising signals saturation, not yet the root cause.

### B3. Find Who Is Holding Connections

Correlate traces, threads, and database sessions if supported. Common causes to check:

- Slow queries or queries blocked on locks.
- Overly long transactions.
- Large batches or slow commits.
- Cursors/streams still being consumed.
- Manual session/resource management failing to close on proper lifecycle paths.
- Services waiting on external APIs inside a transaction after acquiring a connection.

Configured leak detection can flag long-held connections. Such a warning does not automatically prove a permanent leak; a legitimate but overly long transaction can trigger it too.

### B4. Estimate Demand from Connection Hold Time

An average estimate using queueing relationships:

```text
Average connections held
≈ connection acquisitions per second × average hold time per use
```

Hypothetical example:

```text
100 acquisitions/sec × 0.08 s = ~8 connections on average.
100 acquisitions/sec × 0.80 s = ~80 connections on average.
```

This is not a formula to size pools by averages alone; variance, concurrency, and database capacity still apply. It shows how a slower transaction can exhaust the pool without any traffic increase.

Use connection hold time in this calculation, not total request duration if requests spend significant phases outside database usage.

### B5. Relieve Pressure Before Expanding the Pool

Cause-matched actions may include:

- Limiting concurrency of background jobs or writers.
- Temporarily shedding non-essential traffic via existing operational controls.
- Splitting transaction or batch scopes where business contracts allow.
- Terminating blocking queries per database administration procedures and understanding transaction impact.
- Fixing connection retention during non-database work.
- Fixing improper cursor, session, or resource lifecycles.

Do not automatically raise pool limits across all replicas just because pending appears. Total budget must account for all instances, jobs, and operational needs:

```text
Sum of pool limits across instances
+ connections from jobs and other services
+ operational reserve
must fit within the connection budget supported by the database for the workload.
```

That budget is also constrained by CPU, I/O, and query-serving capacity, not just the server's max-connections setting.

Application autoscaling also increases potential total connections when each instance holds its own pool.

### B6. Verify Recovery

Observe over a representative load window:

- Pending and acquisition latency return to target levels.
- Connections return after transactions or cursor consumption.
- Connection hold times stop climbing.
- Database is not pushed into worse overload.
- Timeout rate drops without simply rejecting requests at another layer.

If a restart clears connections while the long-hold pattern persists, the incident has not been resolved at its root.

## 6. Runbook C: Timeouts

### C1. Identify Timeout Type

| Timeout Type | Related Stage | What Remains Unconfirmed When Triggered |
|---|---|---|
| Pool connection wait | Borrowing resources | Cannot tell if earlier operations in the request were reverted |
| Connection open/login | Connecting and authenticating | Not yet proof of a mapper SQL bug |
| Statement/query | JDBC execution per driver support | Does not guarantee server work stopped immediately |
| Lock timeout | Waiting for locks on database | Must check transaction state and other work inside it |
| Socket/read timeout | Communication or data reading | May not know how far server writes progressed |
| Transaction timeout | Transaction budget per integration | Not always immediate interruption of all Java code |
| Request/job deadline | Overall operation at caller layer | JDBC and transactions do not cancel automatically just because caller stopped waiting |

Configuration units also differ across components. Do not compare two numbers without knowing whether they are seconds or milliseconds.

### C2. Build a Timeline Instead of Looking Only at Total Time

A request may traverse:

```text
Queue wait -> connection wait -> prepare/bind -> execute/lock wait
-> result read -> mapping -> non-database work -> return response
```

If most time goes to connection wait, raising statement timeout will not resolve that bottleneck. If the query executes fast yet reading a large result set takes long, inspecting only query startup plans misses fetch and mapping.

Link milestones by the same trace, instance, and statement. Avoid stitching log lines from different requests into a false timeline.

### C3. Check MyBatis Timeouts at the Right Scope

Spring Boot configuration example:

```yaml
mybatis:
  configuration:
    default-statement-timeout: 5

spring:
  datasource:
    hikari:
      connection-timeout: 2000
```

In this example:

- MyBatis `default-statement-timeout` is in seconds for statement timeouts via JDBC.
- Hikari `connection-timeout` is connection borrow wait in milliseconds.

Values illustrate differences in scope and units only, not recommended defaults for every application.

A statement can declare its own setting:

```xml
<select id="findRecentOrders"
        resultType="example.api.OrderSummary"
        timeout="3">
    SELECT id, created_at, total_amount
    FROM sales_order
    WHERE tenant_id = #{tenantId,jdbcType=BIGINT}
    ORDER BY created_at DESC, id DESC
    LIMIT #{pageSize,jdbcType=INTEGER}
</select>
```

SQL using `LIMIT` is an example for dialects supporting it. `timeout="3"` is a statement timeout in seconds, not a three-second cap on the entire endpoint.

Transactions may also apply remaining time onto statements via the integration mechanism. The driver governs how `Statement.setQueryTimeout` behaves; verify cancellation and result-reading behavior with the running driver.

### C4. Distinguish Slow Queries from Blocked Queries

Check:

- Is the query consuming CPU/I/O or waiting on locks?
- Is another transaction holding locks for long?
- Does the execution plan perform large scans, sorts, or joins?
- Are more rows and columns fetched than needed?
- Do batches or generated keys lengthen single executions?
- Were there recent data, statistics, or index changes around onset?

For lock waits, optimizing the waiting select alone may not address the lock-holding transaction. Identify both blocker and blocked sides.

### C5. Budget Timeouts Along the Call Path

If an endpoint has a short deadline, it makes no sense for each of several sequential queries to wait nearly the entire deadline.

Budgeting must leave time for:

- Acceptable connection wait.
- Actual statements needing execution.
- Reading and mapping data.
- Rollback, resource closure, and returning responses.
- Related non-database work.

Do not raise all timeouts merely to make error rates look lower. Requests can hold connections and locks longer, forcing other requests to wait even more.

### C6. Verify Whether Work Stopped or Completed

When a caller times out, check whether the query is still running on the database and how the transaction concluded. Cancellation depends on driver and database engine; closing a connection or terminating a session also carries transactional effects that must be understood.

Especially for writes, if commit status is unknown, reconcile state by business key or job ID before replaying.

## 7. Retry Rules Across All Three Branches

| Situation | How to Think About Retries |
|---|---|
| Cache returns stale data | Retrying the same cached path can keep returning stale data; fix read path or invalidation |
| Pool exhausted | Immediate retries worsen queues; use concurrency limits and bounded backoff if designed |
| Deadlock or transaction rolled back by DB mechanism | Can design full-transaction-unit retries when all side effects allow |
| Timeout or connection drop near a write | Outcome may be undetermined; reconcile state and ensure idempotency |
| SQL, mapping, or invalid-data errors | Retries will not fix the cause |

A retry policy needs max attempts, total time cap, and proper pacing. Do not retry indefinitely after the caller's deadline has expired.

With batches, an update count or mid-group error does not explain overall durability. Account for which transactions committed and which checkpoints were recorded.

If transactions trigger effects outside the database, do not assume re-running the transaction avoids repeating those effects. Idempotency and side-effect coordination belong in retry design, not as a MyBatis-only toggle.

## 8. Prevent Mitigations from Amplifying Incidents

A common cascade:

```mermaid
flowchart LR
    A[Broad cache clear] --> B[Cache misses surge]
    B --> C[Database receives more queries]
    C --> D[Connections held long and pool exhausts]
    D --> E[Timeouts rise]
    E --> F[Synchronized retries]
    F --> C
```

To break the chain, shed traffic or cap concurrency before performing large invalidations. If pre-warming caches, rate-limit to database capacity rather than triggering a fresh burst of concurrent queries.

Similarly, expanding pools while the database is already overloaded pushes more queries onto a slow system. Raising timeouts while pools are exhausted keeps threads waiting longer. Every action must match the observed bottleneck.

## 9. Record Incidents with a Concise Template

A template usable directly in operational records:

```text
Scope:
- Environment / instance / release:
- Datasource / factory / database:
- Statement or operation group:

Symptoms:
- First observed:
- Stale data, connection exhaustion, or timeout at which stage:
- Load and impact level:

Evidence:
- Trace or diagnostic ID:
- Root exception / SQLState / vendor code:
- Comparison data version, if applicable:
- Pool active / idle / pending / hold time:
- Query, lock, and transaction state:

Actions:
- Timestamp and scope:
- Values or state before / after:
- Observed outcome:
- How temporary settings will be restored:

Verification:
- Data and transactions:
- Resources, latency, and error rates:
- Write jobs requiring reconciliation or resumption:
- Long-term cause to fix:
```

This template keeps evidence and actions separate. Hypotheses like "possible leak" should not be recorded as confirmed causes if you have only observed a full pool.

## 10. Prepare Drills Before Using Runbooks on Live Traffic

In an appropriate test environment, rehearse:

### Stale Cache

Read to populate cache, write within scope, write from an out-of-scope source, then verify readers per contract. Confirm `clearCache`, L2 bypass, and transaction completion have distinct effects.

### Pool Exhaustion

Hold several connections in a controlled test task, generate waiting requests, and confirm acquisition timeouts and metrics. After releasing, confirm pool recovery and proper resource closure.

### Timeouts

Create a slow query or lock wait in a test environment; verify exceptions, cancellation, and transaction outcome. For writes, verify state reconciliation and that retries do not create duplicate data.

Do not rely on very short sleep intervals as sole proof of concurrent schedules. Use synchronization points or test controls to know the exact state of connections, locks, or readers.

Tests against the target database and driver are especially vital for cancellation, socket timeouts, batches, and generated keys. Mock mappers cannot test those behaviors.

## 11. Incident Closure Criteria

Close only once evidence aligns with the incident branch:

- Returned data meets freshness contracts and write operations leave no undetermined states needing handling.
- The pool grants and reclaims connections stably under representative load.
- Timeouts and latency return to defined operational thresholds.
- No orphaned queries or transactions remain holding resources.
- Temporary log levels, feature flags, or configurations are restored or converted into intentional changes.
- Root cause is confirmed, or remaining unknowns are explicitly recorded with follow-up tasks.

A good runbook never pre-selects "clear cache," "increase pool," or "raise timeout" as the default answer. It helps locate which layer serves stale data, where connections are held, and which stage consumes time, then applies an action backed by that evidence.