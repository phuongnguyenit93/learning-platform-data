# Temporary Load Shedding, Evidence Collection, and Recovery Verification

## Lesson Objectives

When a database suddenly slows down, waiting requests pile up, or queries start timing out, operations must bring the system back under control. During an ongoing incident, continuing inbound traffic deepens queues, drains connection pools, triggers retries, and wastes database resources on work that can no longer finish on time. At the same time, hastily changing settings or killing sessions can destroy diagnostic evidence, deepen disruption, or make root-cause analysis harder.

In the **Troubleshooting** chapter of the **DATABASE_PERFORMANCE** module, this lesson covers temporary load shedding, evidence collection, and recovery verification. The **DATABASE_PERFORMANCE** module builds database performance tuning skills grounded in workload measurement, execution plans, statistics, and data access mechanics—covering index design, SQL tuning, transaction contention, I/O and memory bottlenecks, and post-change verification. Incident response must therefore rely on concrete data across workloads, execution plans, transactions, I/O, and resources while recording the impact of each load-shedding step.

After this lesson, you will be able to:

- Spot overload signs and separate symptoms from root causes.
- Stabilize service first with scoped, time-bounded load-shedding actions.
- Control concurrency, queues, retries, and non-essential workloads.
- Capture pre- and post-intervention snapshots of sessions, queries, locks, WAL, I/O, and system resources.
- Select the right evidence to distinguish CPU, I/O, memory, lock contention, and connection saturation.
- Restore traffic in controlled stages and verify system stability.
- Document the timeline, decisions, impacts, and preventive follow-ups after the incident.

## 1. Understand the Goal During an Active Incident

Performance incidents typically surface across multiple layers simultaneously. For instance, API timeouts cause connection pool waiters to build up; application retries raise request rates; the database receives more queries and slows down further. Watching only one metric such as CPU or connection count can lead operations to pick the wrong intervention.

**Temporary load shedding** means capping or deferring a slice of work so the database has sufficient resources to complete critical transactions. The immediate goal is to halt queue growth, bring latency and error rates back into controllable bounds, protect data correctness, and buy time to investigate.

Load shedding does not automatically fix the root cause. If a query has a bad plan, a transaction holds locks too long, or storage is failing, shedding excess requests only prevents total collapse while engineers diagnose and remediate.

### 1.1. Separate Symptoms from Root Causes

| Symptom | Possible causes | Evidence to collect |
|---|---|---|
| API p95/p99 rises, pool pending grows | Slow queries, long-held connections, undersized pool, or saturated DB | Pool metrics, query duration, active sessions, wait events |
| Database CPU near 100% | Heavy scans/joins, excess concurrency, plan regression, or background jobs | Per-process CPU, top queries, execution plans, concurrency |
| Low CPU while queries are slow | Storage latency, lock waits, network, or resource waits | Wait events, blocking chains, I/O latency, network metrics |
| Many sessions waiting on locks | Long transactions, hot rows, inconsistent lock ordering | `pg_stat_activity`, `pg_locks`, blocking PIDs, transaction age |
| Both read and write latency rise | Saturated storage, checkpoints, bulk loads, backups, or temp spills | IOPS, throughput, queue depth, checkpoint/WAL, temp usage |
| Connection count surges | Oversized pools, connection leaks, retry storms, or hung queries | Pool active/pending, connection sources, session states, retry rate |
| WAL or logs grow rapidly | Write bursts, index maintenance, lagging replication/archiving | WAL rate, slots, archive status, write workload |
| One endpoint errors rise after release | SQL, schema, index, config, or application behavior change | Release timeline, query fingerprints, pre/post plans |

### 1.2. Priorities in Order

In most database performance incidents, responders should aim to:

1. Protect critical business transactions and data consistency.
2. Stop queues, concurrency, and retries from growing past serving capacity.
3. Cut non-essential work consuming CPU, I/O, memory, or connections.
4. Capture enough evidence to pinpoint the bottleneck and evaluate each intervention.
5. Restore traffic under control, drain backlogs, and verify SLAs.
6. Convert findings into permanent fixes.

Not every incident strictly follows a linear sequence. If the database is about to exhaust WAL storage or cannot commit, protecting log writes becomes the immediate top priority. If the system is returning corrupted or inconsistent data, correctness outranks throughput.

## 2. Incident Response Workflow

A consistent workflow enables coordinated action without conflicting changes.

```text
Detect and confirm impact
          |
          v
Assign incident commander and record timeline
          |
          v
Capture low-overhead initial snapshots
          |
          v
Apply scoped, time-bounded load shedding
          |
          v
Classify bottleneck using metrics and logs
          |
          v
Apply one hypothesis-driven change
          |
          v
Monitor impact and decide keep/revert
          |
          v
Restore traffic in stages
          |
          v
Verify recovery and document lessons learned
```

### 2.1. Confirm Blast Radius

First determine:

- Which databases or clusters are affected.
- Which applications, endpoints, tenants, or user groups are impacted.
- Whether reads, writes, or both are slow.
- When the incident started and whether it coincides with releases, batch jobs, backups, migrations, or infrastructure events.
- Whether there are signs of data inconsistency, dropped connections, or ambiguous commit failures.
- Whether replicas, queues, or caches are absorbing shifted load.

Compare against a same-hour or comparable-day baseline when available. High CPU can be normal at peak hours; what matters is how it compares against known throughput, latency, and capacity headroom.

### 2.2. Establish Coordination and a Timeline

During extended incidents, designate one incident commander to sequence actions and maintain one shared timeline. Record for every entry:

- Detection timestamp and blast radius.
- Metrics or logs motivating the decision.
- Action taken, owner, and scope.
- Before/after configuration values if modified.
- Observed post-action outcome.
- Next decision: keep, adjust, or roll back.

A timeline distinguishes improvements caused by an action from natural traffic drops. Avoid making multiple sweeping changes simultaneously unless an emergency demands it, or you lose visibility into which change helped or caused side effects.

## 3. Collect Initial Evidence

While the system is still responsive, capture low-overhead snapshots that do not add meaningful load. Do not wait to gather every possible metric before shedding load if queues are spiraling upward. In emergencies, capture the minimal safe evidence first, then stabilize service.

### 3.1. Application-Layer Snapshots

Record:

- Request rate, success rate, timeout rate, and error rate per endpoint.
- p50/p95/p99 and wait durations across dependencies.
- Connection pool active, idle, pending counts, acquisition timeouts, and leaks.
- Retry counts, average attempts, and backoff durations.
- Queue depth, oldest message age, and consumer throughput.
- Canceled, rejected, or admission-control-queued requests.
- Application version, release timestamp, and active feature flags.

Looking only at total API duration hides whether requests waited on the pool or on SQL execution. Separate queue wait, pool acquisition, database execution, network transit, and result processing.

### 3.2. Session Snapshots in PostgreSQL

`pg_stat_activity` reports backend state, query/transaction start times, and wait events. Example:

```sql
SELECT
    pid,
    usename,
    application_name,
    client_addr,
    state,
    wait_event_type,
    wait_event,
    query_start,
    xact_start,
    clock_timestamp() - query_start AS query_age,
    clock_timestamp() - xact_start AS transaction_age,
    backend_xmin,
    left(query, 300) AS query_sample
FROM pg_stat_activity
WHERE pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST, query_start NULLS LAST;
```

Notes:

- `state = 'active'` means only that a backend is executing a query; it may still be waiting on locks or I/O.
- `wait_event_type` and `wait_event` indicate what event the backend is awaiting.
- `idle in transaction` can hold snapshots and locks even while running no query.
- `query_age` and `transaction_age` differ; a long transaction can consist of many brief SQL statements.
- Query text may contain sensitive literals. Restrict access and mask sensitive fields per policy when saving snapshots.

### 3.3. Identify Blocking Chains

In PostgreSQL, `pg_blocking_pids(pid)` returns PIDs blocking a given backend. Use this query to link blocked and blocking sessions:

```sql
SELECT
    blocked.pid AS blocked_pid,
    blocked.application_name AS blocked_app,
    blocked.wait_event_type,
    blocked.wait_event,
    clock_timestamp() - blocked.query_start AS blocked_query_age,
    blocker.pid AS blocker_pid,
    blocker.application_name AS blocker_app,
    blocker.state AS blocker_state,
    clock_timestamp() - blocker.xact_start AS blocker_xact_age,
    left(blocker.query, 250) AS blocker_query
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL unnest(pg_blocking_pids(blocked.pid)) AS b(blocker_pid)
JOIN pg_stat_activity AS blocker
  ON blocker.pid = b.blocker_pid
ORDER BY blocker.xact_start NULLS LAST;
```

One blocker can stall many sessions and form a blocking chain. Focus on finding the root blocker, inspecting transaction age, owning application, and active work. Never terminate a backend merely because many sessions wait on it; assess rollback cost and business correctness first.

### 3.4. Query Statistics Snapshots

If `pg_stat_statements` is enabled, capture top time-consuming query fingerprints:

```sql
SELECT
    queryid,
    calls,
    total_exec_time,
    mean_exec_time,
    rows,
    shared_blks_hit,
    shared_blks_read,
    temp_blks_read,
    temp_blks_written,
    left(query, 250) AS query_sample
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 20;
```

Columns and field names depend on PostgreSQL and extension versions. Verify view schemas in your live environment. Counters are generally cumulative; capture pre/post snapshots or compute windowed deltas. Never reset statistics mid-incident just to make dashboards cleaner—doing so wipes comparative baseline context.

### 3.5. I/O, WAL, and Checkpoint Snapshots

Depending on PostgreSQL version, query:

```sql
-- PostgreSQL 16 and later provides pg_stat_io
SELECT * FROM pg_stat_io;

-- PostgreSQL 17 and later provides pg_stat_checkpointer
SELECT * FROM pg_stat_checkpointer;

-- Background writer statistics; checkpoint fields vary by version
SELECT * FROM pg_stat_bgwriter;

-- WAL statistics on supported versions
SELECT * FROM pg_stat_wal;
```

Do not assume every view or column exists across all versions. Capture metrics matching your running release, then correlate with OS or cloud storage metrics: read/write latency, IOPS, throughput, queue depth, and utilization.

### 3.6. Database and Background Process Snapshots

Capture database-level metrics:

```sql
SELECT
    datname,
    numbackends,
    xact_commit,
    xact_rollback,
    deadlocks,
    temp_files,
    temp_bytes,
    stats_reset
FROM pg_stat_database
ORDER BY datname;
```

Also inspect:

- Active autovacuum workers and tables with backlogs.
- Latest checkpoint, buffers written, and sync duration.
- Replication lag, WAL-retaining slots, and archive failures.
- Long-running transactions, prepared transactions, and `idle in transaction` sessions.
- Disk free space, inodes, quotas, and WAL/temp/data growth rates.

Every snapshot must include timestamps and units. For cumulative counters, note reset times and compute deltas; for gauges like active session counts, record instantaneous sample values.

## 4. Temporary Load Shedding at the Application Layer

The application layer is best positioned to stop new requests from piling on work when the database is overloaded. Mitigations should be clearly scoped, easy to toggle, and logged in the timeline.

### 4.1. Limit Concurrency

Capping concurrent queries keeps the database from juggling more work than it can finish efficiently. Options:

- Semaphores or bulkheads per endpoint group.
- Worker caps on batch jobs and queue consumers.
- Pool size caps.
- Bounded queues with short max wait times.
- Load- or latency-driven admission control.

If a pool already has deep queues, enlarging the pool pushes more concurrency onto the database and worsens overload. Before raising limits, verify what active sessions are doing, how many are waiting, and remaining CPU/I/O headroom.

### 4.2. Reject Requests Early When Remaining Time Is Insufficient

Requests that waited long in queues and nearly exhausted their deadlines lack time to run SQL, roll back, and return responses. Forwarding them to the database only burns wasted work.

Reject early with `429 Too Many Requests` when clients/tenants exceed quotas, or `503 Service Unavailable` when capacity is temporarily degraded. Include `Retry-After` where possible and instruct clients to use jittered backoff.

Never let clients retry immediately. If every client retries together after a fixed interval, the system gets slammed by a retry storm right after shedding load.

### 4.3. Pause or Throttle Non-Essential Workloads

Depending on impact, temporarily pause:

- Long reports or non-essential dashboards.
- Batch exports, imports, backfills, or historical syncs.
- Deferrable queue consumers.
- Aggregation jobs or materialized view refreshes.
- Non-urgent migrations or index builds.
- Ad-hoc queries outside critical business paths.

Before stopping jobs, verify checkpoints/offsets and idempotency so they can resume cleanly later. Pausing consumers grows queue backlogs; confirm queues have capacity and plan post-incident catch-up.

Never disable autovacuum globally as a default load-shedding measure. Autovacuum maintains tuple reuse and transaction-ID freezing; disabling it for long stretches accelerates bloat and transaction-ID wraparound risk. If one specific vacuum job is causing severe contention, inspect the target relation, progress, and XID age before making a controlled decision.

### 4.4. Reduce Request Cost

Temporary toggles include:

- Reducing page sizes or row limits on heavy endpoints if semantics permit.
- Temporarily disabling non-essential search or reporting features.
- Caching data where bounded staleness is explicitly acceptable.
- Batching repeated queries or hotfixing an N+1 flow in one code path.
- Lowering dashboard auto-refresh frequency.
- Deferring background work into micro-batches once stability returns.

Never silently truncate results when callers require complete data. Any degraded mode must have explicit semantics and clear signaling.

### 4.5. Curb Retry and Timeout Amplification

Audit retries across gateways, services, drivers, and job workers. When multiple layers retry independently, one request multiplies into many database executions.

During an incident:

- Disable automatic retries on non-retry-safe errors.
- Cap attempts and overall retry budgets.
- Enforce exponential backoff and jitter.
- Stop retrying requests past their deadlines.
- Enforce idempotency keys on operations with side effects.
- Separate pre-commit errors from ambiguous commit outcomes caused by dropped connections.

Do not raise timeouts across the board just to make error graphs drop. Longer timeouts pin connections longer and grow queues faster. Tune timeouts per waiting stage and SLA.

## 5. Load Shedding at the Database Layer

Some controls operate directly inside the database, provided you understand their scope and side effects.

### 5.1. Targeted Query Cancellation

In PostgreSQL:

- `pg_cancel_backend(pid)` requests canceling the backend's active statement.
- `pg_terminate_backend(pid)` terminates the backend session and rolls back any uncommitted transaction.

Example canceling an identified query:

```sql
SELECT pg_cancel_backend(12345);
```

Target a PID only after verifying the application, user, query, transaction age, and impact. Prefer statement cancellation over session termination when stopping a single query is sufficient. Terminating a session can release locks, yet rolling back a large transaction consumes heavy I/O and recovery time.

### 5.2. Be Careful with Long but Legitimate Queries

A reporting query running for minutes may not be the overload culprit if it uses minimal resources within expected windows. Conversely, a tiny query running thousands of times per second may dominate CPU.

Never cancel purely based on largest `query_age`. Check total time, CPU, I/O, wait events, call frequency, and workload criticality.

### 5.3. Targeted Statement and Lock Timeouts

Apply `statement_timeout` or `lock_timeout` to specific roles, databases, or transactions to stop one query group from waiting excessively. In PostgreSQL, `SET LOCAL` limits scope to a single transaction:

```sql
BEGIN;
SET LOCAL lock_timeout = '300ms';
SET LOCAL statement_timeout = '3s';

-- Execute targeted business operation

COMMIT;
```

These values are illustrative only. Overly short timeouts abort valid transactions; overly long timeouts pin connections and locks. If a statement is canceled inside an explicit transaction, the application must roll back before returning the connection to the pool.

### 5.4. Avoid Broad Config Changes Without a Hypothesis

Mid-incident, changing `work_mem`, `max_connections`, parallelism, checkpoints, and autovacuum simultaneously introduces chaotic variables. Many settings apply per session or per operator; raising them multiplies resource usage across concurrency.

Before changing any setting:

1. Record the current value and configuration source.
2. Identify which metric links that setting to the bottleneck.
3. Pick the narrowest possible scope: query, role, database, or instance.
4. Record the new value and exact timestamp applied.
5. Watch both target metrics and guardrail metrics.
6. Revert if impact contradicts the hypothesis or harms other metrics.

## 6. Match Load Shedding to Bottleneck Type

Load shedding must target the saturated resource.

### 6.1. CPU-Bound

Common signs:

- Sustained high database CPU and growing run queues.
- Query latency rising with queries/second.
- Wait events do not show most sessions waiting on storage or locks.
- A few fingerprints account for high total CPU time.

Temporary mitigations:

- Pause CPU-intensive reports, exports, or batches.
- Cap concurrency of heavy queries.
- Lower refresh rates or process in smaller chunks.
- Cancel verified queries running with runaway plans and high impact.
- Temporarily throttle traffic to non-essential endpoints.

Never add `LIMIT` or truncate rows if doing so alters business correctness. Once stable, inspect execution plans, joins, sorts, aggregates, functions/UDFs, and parallelism.

### 6.2. I/O-Bound

Signs:

- Rising read/write latency, high queue depth, or storage near saturation.
- High buffer reads or rising temp reads/writes.
- CPU may stay low while backends wait on I/O.
- Checkpoints, backups, bulk loads, or index builds overlap.

Temporary mitigations:

- Pause non-urgent backups, exports, bulk loads, or index builds if safe.
- Cap concurrency of large scanning reports.
- Cut repeated reads via caching or bounded-staleness summaries.
- Avoid running multiple maintenance jobs on the same volume simultaneously.
- Check free space and storage device health.

Never delete WAL or database files manually to free space. If hardware faults or volume exhaustion occur, escalate immediately to infrastructure/DBA recovery procedures.

### 6.3. Lock Contention

Signs:

- Many backends showing `wait_event_type = 'Lock'`.
- One or a few PIDs appearing across many blocking chains.
- High blocker transaction age.
- High query durations while waiting backends burn little CPU.

Temporary mitigations:

- Cap concurrency on endpoints writing to the same hot resource.
- Pause contending producers or batches if safely resumable later.
- Cancel blockers only after confirming owners and rollback impact.
- Never add extra workers "to go faster" when everyone is waiting on the same lock.

Post-incident, fix long transactions, lock ordering, hot rows, indexing on update predicates, and batching strategies.

### 6.4. Memory Pressure and Temp Spills

Signs:

- Rising swap usage or memory pressure.
- Rising sort/hash spills and temp bytes.
- Multiple reporting queries allocating heavy memory concurrently.
- OS memory reclamation spikes or OOM kills.

Temporary mitigations:

- Cap concurrent large sort/hash queries.
- Defer non-urgent reports.
- Shrink batch sizes or result limits where semantics allow.
- Move workloads to off-peak hours or isolated analytical environments.
- Watch temp volume utilization and free space.

Never increase `work_mem` instance-wide just because one query spills. In PostgreSQL, `work_mem` applies per operation and per concurrent worker/session; raising it broadly worsens memory pressure.

### 6.5. Connection Saturation

Signs:

- Rising pool pending counts and acquisition timeouts.
- Many idle or `idle in transaction` backends.
- Rising query duration and transaction age.
- Connections near limits while throughput fails to rise.

Temporary mitigations:

- Cap new requests and concurrency per endpoint.
- Fix connection leaks and long-held transactions.
- Temporarily shrink batch workers or client pool sizes.
- Never raise `max_connections` without evaluating memory and backend overhead.
- Reserve connections for health checks, administration, and essential tasks.

## 7. Gather Evidence from the OS and Infrastructure

Database views expose internal engine state, yet never replace storage, host, and network metrics.

### 7.1. CPU and Memory

Collect per-process CPU utilization, run queues, load averages, RSS, page cache, swap, major page faults, and OOM events. Determine whether high CPU sits in database backends, background jobs, or co-located apps.

If the database runs in containers, inspect container CPU/memory limits, quota throttling, and host node health. Low host CPU utilization does not rule out container CPU quota throttling.

### 7.2. Storage

Collect per volume:

- Read/write latency.
- IOPS and throughput.
- Queue depth or outstanding I/O.
- Utilization and burst/credit balances on cloud storage.
- Free bytes, inodes, quotas, and thin-provisioned pool capacity.
- Device errors, retries, or degraded RAID/volume states.

Inspect data, WAL, temp, backup, and archive volumes separately when mounted apart. One full or slow volume can stall the entire database even while other volumes look healthy.

### 7.3. Network

Measure latency, packet loss, retransmissions, throughput, and connection resets across applications, proxies, databases, and replicas. Slow networks keep client connections checked out longer even after the server completes work.

For replication, measure sender/receiver lag and replay times. For clients, check DNS, TLS handshakes, load balancers, and pool behavior.

### 7.4. Logs and System Events

Correlate timestamps across:

- PostgreSQL logs: statement timeouts, deadlocks, checkpoints, autovacuum, connections, and recovery.
- Application logs: request IDs, endpoints, query fingerprints, timeouts, and retry attempts.
- Storage/OS logs: I/O errors, filesystem warnings, OOM events, and volume resizes.
- Deployment logs: releases, migrations, config updates, and feature flags.
- Schedulers: backups, ETL, reports, maintenance, and batch jobs.

Synchronized clocks across machines enable accurate timelines. Skewed clocks misalign database events with application requests.

## 8. Preserve Evidence While Shedding Load

The stronger the intervention, the more critical it is to capture before-and-after state. Some stats live only as cumulative counters or rotating logs; failing to save them loses root-cause evidence permanently.

### 8.1. Capture Pre-Intervention Snapshots When Safe

Save at minimum:

- Incident timestamp and blast radius.
- Request rate, p95/p99, error rate, and queue depth.
- Pool active/pending counts and database connection counts.
- `pg_stat_activity` and blocking chains.
- Top query fingerprints and I/O/WAL statistics.
- CPU, memory, storage latency, and free space.
- Logs around incident onset.
- Recent configuration changes and deployments.

If the system is in critical danger, never delay protective mitigations just to assemble a pristine snapshot set. Grab what is safe quickly, then shed load.

### 8.2. Never Reset Statistics Carelessly

Never run `pg_stat_reset()` or reset extension counters mid-incident without saving snapshots first and understanding side effects. Resetting erases cumulative baselines, breaks before/after comparisons, and disrupts other dashboards.

Instead, take two timestamped snapshots and compute deltas. For logs, archive relevant segments before rotation or retention deletes them.

### 8.3. Protect Sensitive Data

Query texts, bind parameters, logs, and traces can expose emails, tokens, customer details, or transaction data. Restrict read access, mask literals in reports, and follow organizational retention rules. Avoid pasting raw sensitive payloads into incident channels when query fingerprints and correlation IDs suffice.

### 8.4. Record Every Change

For each load-shedding action, record:

| Field | Example |
|---|---|
| Timestamp | 14:05:20 UTC+7 |
| Reason | Pool pending rising and report scan saturating I/O |
| Change | Reduced report workers from 12 down to 3 |
| Scope | Reporting job group |
| Duration | Temporary for 30 minutes, then re-evaluate |
| Outcome | Storage queue dropped, API p95 returned to target |
| Rollback | Ramp workers back up in steps once backlog drains |

Values above are illustrative. Also log actions that had no effect or worsened metrics so teams do not repeat them.

## 9. Restore Traffic in Stages

When metrics improve, do not immediately restore 100% concurrency or restart every batch job. Queues may still hold backlogs, caches may be cold, replicas may still lag, and vacuum may still be catching up.

### 9.1. Preconditions to Start Recovery

Before ramping load back up, confirm:

- Latency and error rates remained stable over an adequate observation window.
- CPU, memory, and I/O show clear headroom at current load.
- Connection pool queues are no longer growing.
- Lock waits and blocking chains have cleared.
- WAL, archive, and replication backlogs are no longer growing out of control.
- Free disk space supports normal load plus upcoming background jobs.
- No ambiguous transactions or broken connections remain in pools.
- Paused jobs have clean checkpoints/offsets and can resume safely.

### 9.2. Ramp Load in Steps

Use staged steps such as 10%, 25%, 50%, 75%, then 100% of target concurrency—tuned to your system. Observe long enough at each step to track p95/p99, queues, I/O, and backlogs.

At each step:

1. Increase one traffic slice or worker group.
2. Wait for the system to reach steady state.
3. Compare metrics against predefined thresholds.
4. Inspect query mix and error counts.
5. Advance if healthy; dial back if latency, queues, or errors climb abnormally.

Never ramp traffic solely because CPU looks low. I/O, locks, or connection pools can still bottleneck the system at modest CPU.

### 9.3. Drain Backlogs Safely

Once interactive traffic recovers, drain queued backlogs at a rate the database can sustain:

- Measure backlog arrival rate vs. drain rate.
- Prioritize items by SLA and message age.
- Cap consumer concurrency to avoid triggering a fresh burst.
- Rely on idempotency and checkpoints for safe reprocessing.
- Watch WAL, replication lag, temp usage, and I/O during catch-up.
- Avoid launching all deferred jobs simultaneously if they write to the same table or volume.

If drain rate trails arrival rate, backlogs will keep growing. Adjust admission control, processing efficiency, or schedules rather than scaling workers unboundedly.

### 9.4. Revert Temporary Controls

Every temporary control needs an owner and exit criteria. Once stable:

- Re-enable feature flags in controlled groups.
- Reopen reports and batch jobs on controlled schedules.
- Restore concurrency and pool limits to validated values.
- Remove temporary timeouts if no longer appropriate.
- Confirm no clients retain old incident retry configurations.
- Preserve metrics and timelines for post-incident review.

Never revert back to an old setting if that setting itself was proven to be the root cause. Replace it with a validated target configuration and document the decision.

## 10. Verify Recovery

A system is not recovered simply because dashboards turn green or one test query runs fast. Verify user experience, database health, backlog drain, and data correctness.

### 10.1. Application-Layer Verification

- Request rates returned to expected levels.
- p50/p95/p99 remain inside SLAs or acceptable baseline bands.
- Error, timeout, and retry rates returned to normal baselines.
- Pool pending sits near zero under steady load.
- Queue backlogs are draining at expected rates.
- No endpoints remain unexpectedly degraded.

### 10.2. Database-Layer Verification

- Active sessions and connection counts align with throughput.
- No abnormal blocking chains or long-running transactions remain.
- Top queries returned to expected durations and call frequencies.
- Buffer reads, temp spills, CPU, and I/O show no abnormal creep.
- WAL generation, checkpoints, and commit latency are stable.
- Autovacuum is caught up and XID age stays within safe bounds.
- Replication lag and archive backlogs are shrinking or within targets.

### 10.3. Verify Data Correctness

Reconcile affected business workflows:

- Successful request counts vs. committed transactions.
- Created/updated records vs. processed messages.
- Duplicate records or double-processed events.
- Transactions with ambiguous commit outcomes from timeouts or disconnects.
- Business totals, quantities, and critical aggregates.
- Consistency across primary, replicas, and read models.

If a client timed out during commit, never assume the transaction failed. Query by idempotency key, business transaction ID, or outcome table before re-sending side-effecting operations.

### 10.4. Observe Long Enough

Some regressions reappear only when checkpoints, autovacuum, backups, or batch jobs run again. Maintain observation after traffic restoration across at least one full cycle of relevant background tasks. Document the exact observation window and any jobs that have not yet run again.

## 11. Incident Walkthrough: Order-Write API Slowdown from Locks and Retries

Suppose an order-status update API sees p99 jump from 180 ms to 4 seconds. Pool pending climbs, many sessions wait on locks, and retry rates surge right after a release.

### Step 1 — Confirm Impact

Traces show requests stalling at the database. `pg_stat_activity` reveals many backends with `wait_event_type = 'Lock'`; one backend has a 3-minute transaction age holding a lock on the order status table. Application logs show clients retrying on timeouts.

### Step 2 — Gather Evidence

Save snapshots of activity, blocking chains, query fingerprints, transaction age, pool pending counts, retry rates, and release timestamps. Identify the application owning the blocker and the statements run inside that transaction.

### Step 3 — Shed Load

- Cap concurrency on the status-update endpoint.
- Pause non-essential status-sync batch jobs.
- Disable automatic retries on timeouts with unknown commit outcomes.
- Reject new requests early when insufficient deadline budget remains.

Once the blocker is confirmed, the incident commander coordinates with the application owner to cancel or terminate the session—evaluating rollback time and I/O impact beforehand if the transaction performed heavy writes.

### Step 4 — Monitor Post-Intervention

After terminating the blocker, track lock waits, rollback progress, pool pending counts, p99, and throughput. Do not immediately restore full concurrency while large queues remain.

### Step 5 — Restore Traffic and Audit Data

Ramp traffic in stages. Reconcile ambiguous-commit requests via idempotency keys, check for duplicates, and verify updated order status counts. Resume batch jobs only after confirming checkpoints and deduplication behavior.

### Step 6 — Permanent Fix

Investigate the long transaction introduced in the release, shorten lock hold times, standardize update ordering, fix retry policies, and add alerts for transaction age, blocking chains, and pool pending counts. Run load tests on the same workload to verify the regression is resolved.

## 12. Common Incident Response Mistakes

- **Only enlarging the connection pool:** pushes extra concurrency into an already saturated database and worsens overload.
- **Raising `max_connections` immediately:** spawns more backends, raising memory and scheduler pressure.
- **Raising timeouts globally:** pins connections longer and accelerates queue buildup.
- **Retrying immediately on timeout:** ignites retry storms and risks duplicate business writes if commits succeeded.
- **Killing the longest-running session without checking blockers:** long sessions may be valid work, and termination triggers heavy rollbacks.
- **Resetting statistics before taking snapshots:** destroys baseline comparisons and incident context.
- **Running `EXPLAIN ANALYZE` indiscriminately on production:** executes statements, adding load and risking data mutation.
- **Disabling autovacuum globally:** trades temporary relief for severe bloat and XID wraparound risk.
- **Running multiple maintenance jobs together:** backups, reindexing, vacuum, and batches fight over the same storage.
- **Restoring 100% traffic the moment CPU drops:** backlogs, locks, I/O, or replication lag may still be recovering.
- **Trusting green dashboards alone:** does not verify data correctness or backlog drain.
- **Skipping the timeline:** makes it impossible to tell which action helped or caused harm.
- **Forgetting to revert temporary caps:** emergency throttling accidentally becomes a permanent capacity cap.

## 13. Load Shedding, Evidence Collection, and Recovery Checklist

- [ ] Confirmed blast radius, onset time, and impacted workloads.
- [ ] Assigned incident commander and started an action timeline.
- [ ] Captured safe snapshots of request rates, p95/p99, errors, pools, and queues.
- [ ] Saved `pg_stat_activity`, wait events, and transaction ages.
- [ ] Identified blocking chains and root blockers if lock contention exists.
- [ ] Saved top query fingerprints and cumulative stats before resetting any counters.
- [ ] Correlated CPU, memory, I/O, WAL, checkpoints, temp usage, and free disk space.
- [ ] Matched load-shedding actions to the bottleneck and workload criticality.
- [ ] Documented scope, owner, expiration, and rollback for every temporary cap.
- [ ] Configured bounded retries, backoff, jitter, and proper idempotency handling.
- [ ] Verified transaction state and rollback impact for canceled queries or terminated sessions.
- [ ] Ramped traffic back in stages with observation intervals.
- [ ] Drained or scheduled queue backlogs, WAL/archive queues, and replication lag.
- [ ] Reconciled committed transactions, duplicates, and business outputs.
- [ ] Verified p95/p99, throughput, error rate, and resource stability across relevant background cycles.
- [ ] Documented root cause, contributing factors, permanent fixes, and operational lessons.

## 14. Incident Report Template

Use this structure to keep reports concise yet actionable for investigation:

| Field | Contents |
|---|---|
| Incident ID | Operational tracking identifier |
| Timeline | Detection, impact start, stabilization, and resolution timestamps |
| Scope | Affected databases, endpoints, tenants, read/write paths, and users |
| Symptoms | p95/p99, error rate, throughput, pool, and queue behavior |
| Evidence | Query fingerprints, plans, wait events, blocking chains, I/O, WAL |
| Hypothesis | Suspected bottleneck and supporting metrics |
| Load shedding | Action, scope, before/after settings, and time limit |
| Outcome | Metric changes observed after each action |
| Recovery | Traffic ramp steps, backlog drain, and consistency checks |
| Root cause | Confirmed root cause and contributing factors |
| Follow-ups | Owner, due date, new metrics/alerts, and tests to add |

Clearly separate **confirmed causes**, **open hypotheses**, and **remaining unknowns**. Never record a mere timing correlation as a confirmed root cause without supporting evidence.

## Conclusion

Temporary load shedding pulls a database back from runaway queues and unsustainable concurrency. Match mitigations to the active bottleneck: cap requests and workers, pause non-essential workloads, curb retries, cancel targeted queries, or isolate heavy query groups. Before and after every intervention, capture evidence across application metrics, `pg_stat_activity`, query statistics, locks, WAL, I/O, and OS metrics—recording exact timestamps, scopes, and impacts.

As the system stabilizes, restore traffic in measured stages, drain backlogs safely, and verify latency, throughput, resources, and data correctness. Declare recovery complete only when critical requests meet SLAs, queues stop growing, replication and background processes stay within bounds, transaction outcomes are clear, and temporary limits are reverted or replaced with validated target settings. Collected evidence and timelines form the foundation for fixing root causes and preventing recurrence.
