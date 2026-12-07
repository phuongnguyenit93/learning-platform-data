# Investigating locks, waits, connections, and resource limits

An application can time out even while database CPU remains low. Connection counts can rise because a transaction holds a lock, preventing downstream requests from returning connections to the pool. An exhausted connection pool can also make requests wait before SQL is ever sent to the database.

Therefore, when a database is slow, the first question is not always "how much CPU should we add?" You must determine where activity is waiting, what holds the resource, and which limit is actually being hit.

This lesson belongs to the **Databases** section of the Datadog curriculum. You will combine Database Monitoring, integration metrics, infrastructure metrics, APM, and logs to investigate locks, waits, connections, and resource limits.

SQL examples use PostgreSQL 18 and only read state. For other engines, keep the investigation method while using the views, wait types, and Datadog capabilities supported for that engine.

## 1. Learning objectives

After this lesson, you can:

- Distinguish normally held locks from locks causing blocking.
- Read waits by type instead of treating every wait as the same problem.
- Distinguish open connections, sessions actively running SQL, and connections borrowed by an application.
- Identify waiters, immediate blockers, and the head of a blocking chain.
- Check the total connection budget when an application scales or rolls out.
- Cross-reference CPU, memory, storage, I/O, and effective configuration limits.
- Build a conclusion with timeline, scope, and evidence before choosing an action.

This lesson focuses on investigation. Changes such as terminating sessions, adjusting timeouts, or raising limits require an operational decision grounded in verified impact.

## 2. A request can wait at multiple layers

```mermaid
flowchart LR
    R[Request or job] --> Q[Wait on application thread or queue]
    Q --> P[Wait on connection pool]
    P --> N[Connect and transmit data]
    N --> D[Database receives command]
    D --> L[Lock, I/O, CPU, or internal activity]
    L --> O[Return results and finish transaction]
```

Different layers can produce similar symptoms:

| Wait point | Observable symptom |
|---|---|
| Application pool | Requests are slow yet the database has not received matching queries |
| Connection creation | Connect, auth, network, or connection-limit errors |
| Lock | Query exists yet must wait on another activity |
| I/O | Query waits on reads/writes or unresponsive storage |
| CPU | Concurrent activities contend for compute capacity |
| Client reading results | Database waits on client in a specific state |
| Unfinished transaction | Resources can remain held after a statement finishes |

Do not use a single overall latency metric to guess the wait layer. Gather evidence for each segment.

A database span in APM must also be interpreted per its instrumentation. Do not assume it covers all time spent waiting for a connection from the pool.

## 3. Lock scope before opening charts

Record a fixed set of details:

```text
Incident:
Environment:
Database engine/version:
Database instance:
Writer or replica:
Application and version:
Time range, time zone:
Symptom:
Changes near incident start:
```

Example:

> Production checkout began timing out from 10:12 to 10:18 on writer A after a rollout.

This scope prevents comparing replica B's CPU against queries waiting on writer A.

In Datadog, start from the specific database instance and inspect related data tabs. The Database Hosts page offers views such as metrics, active connections, blocking queries, and calling services depending on supported engine and configuration. [Exploring Database Hosts](https://docs.datadoghq.com/database_monitoring/database_hosts/).

Not every tab or field exists on every engine. If absent, confirm capabilities and configuration before treating its absence as proof of "no blocking."

## 4. Locks are normal; prolonged blocking needs context

Databases use locks to coordinate concurrent access. Having many locks does not by itself prove the system is blocked.

In PostgreSQL, lock modes follow conflict rules. Compatible locks can coexist; conflicting requests must wait. A deadlock is a cycle of waiting dependencies, distinct from a linear wait chain with no cycle. [PostgreSQL: Explicit Locking](https://www.postgresql.org/docs/18/explicit-locking.html).

### 4.1. Distinguish three questions

| Question | Meaning |
|---|---|
| How many locks are currently held? | Scale of current locking activity |
| How many lock requests have not been granted? | Sign of active waiting |
| Who is blocking whom and for how long? | Direct evidence for investigating impact |

A rising total locks chart can simply reflect higher workload. Inspect granted/waiting status, lock type, transaction, and the resource involved.

In `pg_locks`, `granted=true` means an already-held lock; `false` means a waiting request. This view can have multiple rows per object or process, so row counts do not equal the count of blocked business queries. [PostgreSQL: pg_locks](https://www.postgresql.org/docs/18/view-pg-locks.html).

### 4.2. The slowest waiter may be the victim

Suppose:

```text
Transaction A holds resource
  ↓
Query B waits on A
  ↓
Request continues holding a pool connection
  ↓
Request C waits to borrow a connection
```

C can time out without ever sending SQL. B has high duration, yet is not the initial holder of the resource.

If you only pick the slowest query and act on it, you may disrupt a waiter while the blocker remains intact.

### 4.3. A blocker does not have to be using CPU

Transaction A can perform a change and then wait for the application's next step while the transaction stays open.

In that state, low CPU does not rule out A's impact. Inspect transaction age, session state, and blocking relationships, not just top queries by execution time.

## 5. Waits: know what is being waited on

In PostgreSQL, `state` and `wait_event` are two independent pieces of information. An `active` backend can still be waiting. A non-active session's `query_start` may be when its previous query started, not a query still running. [PostgreSQL: pg_stat_activity](https://www.postgresql.org/docs/18/monitoring-stats.html#MONITORING-PG-STAT-ACTIVITY-VIEW).

Quick-reading table:

| State or signal | How to frame the question |
|---|---|
| Active with a wait event | Where is the query waiting? |
| Active with no reported wait | Cross-check CPU and activity; not enough alone to conclude continuous CPU execution |
| Idle | Connection waiting for a new command from the client |
| Idle in transaction | Transaction still open despite no active statement running |
| Lock wait type | Lock request needing blocker identification |
| I/O wait type | Read/write operation and storage resource to inspect |
| Client-related wait | Check session state and client behavior |

Wait type names and semantics vary by engine. Do not translate a PostgreSQL wait name into a SQL Server wait name merely because words look alike.

### 5.1. Not every wait is abnormal

A background process waiting for work can be normal. An idle connection waiting for a command is not the same as a blocked query.

Evaluate:

- What kind of session or process owns the wait?
- Was there workload expected to complete during that period?
- How long does the wait last and how does it affect latency or throughput?
- How does this level compare with baseline?

Grouping all waits together without checking state can turn normal idleness into false alarms.

### 5.2. A wait can be a symptom of another limit

For example, I/O waits can relate to bytes read, storage latency, throughput, or competing write work. Wait type is the starting point for classification, not the entire root cause.

Similarly, many queries waiting on locks can originate from an application holding a transaction open, rather than a database unable to grant connections.

## 6. Read Datadog data across three layers

### 6.1. Database activity and blocking layer

On the target instance:

1. Select the exact time range.
2. Inspect activity and group connections by available dimensions.
3. Open blocking queries if supported.
4. Pick the relevant waiter or blocker to view context.
5. Keep instance, database, and time filters when navigating to samples or query details.

Record query identifiers, states, and timestamps; do not rely solely on an unfiltered table screenshot.

### 6.2. Integration metrics layer

For PostgreSQL, useful metrics can include `postgresql.connections`, `postgresql.active_waiting_queries`, `postgresql.activity.xact_start_age`, and `postgresql.max_connections`. Some require corresponding activity collection options. `postgresql.percent_usage_connections` is documented as a fraction, so check display units before setting percentage thresholds. [Postgres Data Collected](https://docs.datadoghq.com/integrations/postgres/#data-collected).

For instance, 0.8 as a fraction represents 80% when converted. If a widget already converts to percent, do not multiply again.

Do not sum `max_connections` repeatedly across logical databases and call that the total server limit.

### 6.3. Application and platform layer

Align on the same timeline:

- Request latency, errors, and throughput.
- Pool active/idle/pending metrics or equivalents.
- Application replica count.
- CPU, memory, I/O, and storage of the exact database.
- Deployments, batch jobs, or configuration changes.

The goal is finding a before/after causal sequence, not merely two lines rising together.

A hypothesis chain:

```text
Long-running transaction
  -> blocking rises
  -> connection hold duration rises
  -> pool pending rises
  -> request timeouts
```

To conclude this happened, gather evidence at each key arrow.

## 7. Inspect PostgreSQL with read-only queries

The following queries assume appropriate monitoring privileges. Some fields may be restricted by permissions. Results are current snapshots, not substitutes for DBM history.

### 7.1. View connection totals by state and client

```sql
SELECT datname,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       count(*) AS sessions
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND pid <> pg_backend_pid()
GROUP BY datname,
         usename,
         application_name,
         state,
         wait_event_type,
         wait_event
ORDER BY sessions DESC;
```

Filters focus on client backends and exclude the diagnostic session itself. Do not treat this total as all server processes.

Results prompt questions:

- Does one application hold many idle connections?
- Is there a notable `idle in transaction` group?
- What wait types are active sessions experiencing?
- Which client shifted sharply from normal?

A single snapshot does not prove a leak. To hypothesize a leak, check trends and connection lifecycle context.

### 7.2. Distinguish transaction age from active statement age

```sql
SELECT pid,
       datname,
       usename,
       application_name,
       state,
       wait_event_type,
       wait_event,
       backend_start,
       xact_start,
       CASE
         WHEN xact_start IS NOT NULL
         THEN clock_timestamp() - xact_start
       END AS transaction_age,
       CASE
         WHEN state = 'active'
         THEN clock_timestamp() - query_start
       END AS active_query_age
FROM pg_stat_activity
WHERE backend_type = 'client backend'
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST;
```

`active_query_age` is calculated only for active sessions to avoid calling an old query's age "a currently running query."

High transaction age is a signal worth checking, not automatic proof that the transaction blocks others. Combine it with blocking relationships and job purpose.

You do not need SQL text in every report. When specific statements are needed, follow organizational scope and sharing rules.

### 7.3. Find direct blocking relationships

```sql
SELECT blocked.pid AS waiting_pid,
       blocked.datname,
       blocked.application_name AS waiting_app,
       blocked.wait_event_type,
       blocked.wait_event,
       blockers.blocker_pid,
       blocker.application_name AS blocking_app,
       blocker.state AS blocking_state,
       blocker.xact_start AS blocking_transaction_start
FROM pg_stat_activity AS blocked
CROSS JOIN LATERAL
     unnest(pg_blocking_pids(blocked.pid))
     AS blockers(blocker_pid)
LEFT JOIN pg_stat_activity AS blocker
       ON blocker.pid = blockers.blocker_pid
WHERE blocked.wait_event_type = 'Lock'
ORDER BY blocked.pid, blockers.blocker_pid;
```

`pg_blocking_pids` returns PIDs blocking lock acquisition, including lock-queue ordering effects. Special cases exist, such as prepared transactions shown as PID 0 or parallel query interactions. Do not treat this join as a full lock-manager analyzer. [PostgreSQL: pg_blocking_pids](https://www.postgresql.org/docs/18/functions-info.html).

Each row shows a direct relationship at read time. If a blocker is itself waiting, continue checking that blocker to trace the dependency chain.

Do not run diagnostic queries at extreme frequencies across every session. Observation must fit system load as well.

## 8. Read blocking chains and identify the point of impact

Suppose a snapshot shows:

```text
Session 301 blocks session 402
Session 402 blocks session 503
Session 402 blocks session 504
```

You need to inspect both 301 and 402:

- Is 301 the head currently holding the resource?
- What is 402 waiting on and what does it simultaneously hold?
- Which applications own the affected sessions?
- When did the transaction start?
- Is there an associated change or job?

A dependency graph alone does not reveal business intent. A long transaction might be a designed batch job, or a bug holding a transaction across an external call.

### 8.1. Interpret "idle in transaction" accurately

An open but idle transaction can retain locks or extend transaction-lifecycle effects. Looking only at the current query may miss earlier statements that acquired locks.

PostgreSQL provides `idle_in_transaction_session_timeout` to bound this state; it differs from `idle_session_timeout` for idle sessions outside transactions. Documentation also notes the impact of open transactions on reclaiming old tuples. [Client Connection Defaults](https://www.postgresql.org/docs/18/runtime-config-client.html).

When investigating, ask the application team:

- Where are the transaction boundaries?
- Are HTTP calls or user waits occurring inside a transaction?
- Do exception paths close or roll back transactions properly?
- In what state are connections returned to the pool?
- Can a job hang between statements?

These are hypotheses to test, not automatic conclusions from seeing `idle in transaction`.

### 8.2. Deadlocks differ from prolonged blocking

A deadlock involves a wait cycle. A long chain where B waits on A is not enough to be called a deadlock.

When deadlock errors occur:

- Capture the error details and involved transactions.
- Identify resource acquisition order.
- Check application retry behavior.
- Evaluate whether failed attempts add extra workload.

A snapshot taken after the database resolves a deadlock will no longer show the cycle. Thus, logs and historical data are essential.

## 9. Application-active connections differ from database-active sessions

A pool can mark a connection as active because application code borrowed it, while the database sees that session as idle between two statements.

Conversely, a database-active session may be waiting on a lock. "Active" in the two layers does not measure the same thing.

| Layer | What "active" typically describes |
|---|---|
| Connection pool | Connection checked out to application code |
| Database activity | Session processing a query per engine semantics |
| Application request | Request not yet completed |

When reporting, always include the source and definition instead of simply writing "active increased."

### 9.1. An exhausted pool does not always mean the database is out of connections

If a replica's pool has a small limit and connections are held for a long time, new threads can queue in the pool even though the database still has plenty of slots.

Investigation steps:

1. Which pool and which replica show pending threads?
2. How long are connections being held?
3. Are there matching slow queries or blocking?
4. Is code holding connections while doing non-DB work?
5. Are timeouts occurring while opening new connections or only waiting to borrow?
6. Do other replicas show the same symptom?

The HikariCP integration offers metrics for active, idle, max, pending, and timeouts depending on what the source exports. Use the integration or metric mapping for your deployed application; do not assume every Micrometer/JMX setup uses identical names. [HikariCP integration](https://docs.datadoghq.com/integrations/hikaricp/).

### 9.2. Do not immediately enlarge the pool when pending appears

A bigger pool allows more concurrent SQL. If the bottleneck is locks or I/O, that can increase waiters without raising throughput.

Before increasing pool size, verify:

- Can the workload benefit from higher concurrency?
- Does the database have headroom in the relevant resources?
- Does the total connection budget allow it?
- Are timeouts and retries configured appropriately?
- Can connection hold times or call counts be reduced instead?

Pick changes based on the identified wait point.

## 10. Connection budgets must account for scaling and rollouts

In PostgreSQL, `max_connections` is the server-wide concurrency cap; reserved slots and per-role/per-database limits must also be factored in by version and config. Do not treat all nominal slots as available to applications. [PostgreSQL Connection Settings](https://www.postgresql.org/docs/18/runtime-config-connection.html).

A planning example, not a default configuration:

```text
Hypothetical server limit:               200
Reserved per ops team design:             20
Application client budget considered:    180
```

Suppose:

| Component | App instances | Max pool per instance | Potential connections |
|---|---:|---:|---:|
| Normal checkout | 8 | 20 | 160 |
| Jobs and other tools | By design | Combined | 15 |
| Normal total | | | 175 |
| Checkout during scale or overlapping rollout | 12 | 20 | 240 |
| Expanded total, including other groups | | | 255 |

255 exceeds the hypothetical 180 budget.

Pool max is the upper bound, not a claim every connection is always open. Yet for capacity planning, you must know what happens if multiple pools scale toward their maxima simultaneously.

### 10.1. Commonly forgotten consumers

- Multiple data sources inside the same process.
- Separate writer and reader pools.
- Old and new replicas coexisting during rollouts.
- Jobs, migrations, analytics tools, and ops utilities.
- Monitoring and administration.
- Intermediate proxies or poolers with their own limits.
- Multiple services sharing one database instance.

A "replicas × pool max" calculation is accurate only for the exact set of pools you actually listed.

### 10.2. Connection creation failures can make things worse

If many clients retry immediately upon rejection, connection attempts can spike even when successful connections do not rise.

Inspect application logs and metrics to distinguish:

- Out of slots.
- Invalid credentials.
- DNS or network errors.
- TLS mismatch.
- Pool timeout.
- Temporary database unavailability.

Do not lump every error under "database max connections."

## 11. Verify which configuration limits are actually in effect

A desired configuration file does not guarantee the server applied the change. Some parameters require a restart or have session-specific scopes.

Example read query:

```sql
SELECT name,
       setting,
       unit,
       pending_restart
FROM pg_settings
WHERE name IN (
  'max_connections',
  'reserved_connections',
  'superuser_reserved_connections',
  'work_mem',
  'shared_buffers',
  'statement_timeout',
  'lock_timeout',
  'idle_in_transaction_session_timeout'
)
ORDER BY name;
```

Adjust the parameter list for your version. Visible values must also be interpreted per the scope and privileges of the checking session.

`pg_settings` exposes runtime parameters along with details such as units and pending-restart flags. Do not read a unitless setting number and guess it means MB or seconds. [PostgreSQL: pg_settings](https://www.postgresql.org/docs/18/view-pg-settings.html).

If Datadog collects instance settings, use them for cross-checking. Always confirm refresh timestamp and target server.

### 11.1. Timeouts are distinct boundaries

| Type | Purpose to distinguish |
|---|---|
| Pool acquisition timeout | Limit waiting to borrow a connection on the app side |
| Connect timeout | Limit on connection establishment per client |
| Statement timeout | Limit on statement execution time per engine/config |
| Lock timeout | Limit waiting to acquire a lock |
| Idle in transaction timeout | Limit for idle sessions inside open transactions |

Do not set every timeout to the same number and assume uniform protection.

Know what happens when a timeout triggers:

- What state is the request or transaction left in?
- Does the application roll back or close resources cleanly?
- Are there retries, and are retries business-safe?
- Which logs record the timeout?
- Does overall processing still meet user latency targets?

A timeout caps one form of waiting, yet does not fix the underlying cause.

## 12. CPU, memory, and I/O: find limits with evidence

### 12.1. CPU

Compare CPU with throughput, query activity, and waits.

Patterns to distinguish:

| Observed pattern | Investigation direction |
|---|---|
| High CPU, throughput still rising | Workload may be using resources productively; assess targets and headroom |
| High CPU, rising latency, flat throughput | Possible saturation or inefficient work |
| Low CPU, high lock waits | Prioritize blocking relationships |
| Low CPU, high I/O waits | Prioritize storage path and I/O workload |
| Moderate average CPU | Check resolution and distribution; some operations can still be bottlenecked |

Do not apply a single fixed CPU threshold across all engines and workloads. Do not treat low CPU as proof of a healthy database while users are timing out either.

### 12.2. Memory

Databases use memory for many purposes: buffers, OS page cache, sessions, and query operators. A high "used" figure alone does not prove a leak.

In PostgreSQL, `work_mem` is not a simple cap for the whole server or per connection. One query can run multiple sort/hash nodes, and multiple sessions can run them concurrently. [PostgreSQL Resource Consumption](https://www.postgresql.org/docs/18/runtime-config-resource.html).

Therefore, do not calculate:

```text
Server memory always equals:
  max_connections × work_mem
```

That is not an accurate formula for total consumption. Factor in workload, parallelism, other memory pools, and actual bounds.

When suspecting memory pressure, inspect available memory, swap, errors, restarts/OOMs where available, alongside query activity and background tasks.

Raising `work_mem` to reduce spills can raise total pressure under high concurrency. Evaluate both sides before changing it.

### 12.3. I/O and storage

Separate at least:

- IOPS.
- Throughput.
- Read/write latency.
- Queue depth or waiting requests.
- Free space.
- Burst credits or caps applicable to the resource tier.

For example, RDS provides metrics like `CPUUtilization`, `ReadLatency`, `WriteLatency`, `DiskQueueDepth`, and `FreeableMemory` within supported scope; cloud console and CloudWatch units must be checked too. Do not assume every instance type shares the same credits or storage behavior. [Amazon RDS CloudWatch Metrics](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-metrics.html).

High IOPS alone does not prove disk saturation. Compare against the configuration's actual limits and inspect latency/queue alongside workload.

Conversely, high latency with low IOPS still warrants checking the storage path or operation patterns; do not rule it out just because one chart is below its ceiling.

### 12.4. Right host and right resource type

For managed databases, the Agent typically connects remotely while system metrics require the corresponding cloud source. CPU of the Agent host does not substitute for CPU of the database server. [DBM Setup Architectures](https://docs.datadoghq.com/database_monitoring/architecture/).

For containerized databases, distinguish host usage, container usage, and container limits. Free resources on the host do not guarantee the container has not hit its allocated limit.

## 13. Evidence-based investigation runbook

### Step 1: Confirm impact

Record error rate, latency, throughput, and affected requests/jobs. Determine whether this is a user-facing issue, background work, or metric noise.

### Step 2: Lock instance and timeline

Pick the target database, writer/replica, time window, and application version. Verify observability pipelines still deliver fresh data.

### Step 3: Classify the wait point

- Pending in pool?
- Connection creation errors?
- Query reached database and waiting?
- Blocking chain present?
- Signs of resource limits?

One incident can span multiple layers; record the order in which they emerged.

### Step 4: Identify concrete objects

Capture session/PID, query signature, application/client, and involved transaction from available data.

PIDs can change or be reused over time. When reporting, include both instance and timestamp; never use a standalone PID as a long-term identifier.

### Step 5: Correlate with other sources

When appropriate correlation is configured, Datadog can link database activity to APM services and traces. Finding a specific trace still depends on collected trace data. [Correlate DBM and Traces](https://docs.datadoghq.com/database_monitoring/connect_dbm_and_apm/).

Use logs to verify errors, timeouts, retries, or change details. Do not assume database query samples record every operation; collection uses its own selection and sampling rules. [DBM Data Collected](https://docs.datadoghq.com/database_monitoring/data_collected/).

### Step 6: Choose targeted action

| Evidence | Remediation direction to evaluate |
|---|---|
| Open transaction causing blocking | Coordinate with owner to complete transaction or follow runbook |
| Pool holding connections too long | Inspect transaction boundaries and code holding resources |
| Connection budget exceeds design | Adjust concurrency, pool, or topology planning |
| Unexpected surge in query workload | Investigate callers, calls/request, or batching |
| Clear I/O pressure | Inspect workload, plans, and storage limits |
| True CPU/memory saturation | Evaluate workload optimization and appropriate sizing |

Do not apply one action as a cure-all.

### Step 7: Verify recovery

After any change, check all of:

- Blocking and waits.
- Pool pending and connection checkout duration.
- Errors, latency, and throughput.
- Database resources.
- Backlogged work or retries.
- Correctness of business outcomes.

Connections dropping because all clients lost connectivity is not successful recovery.

## 14. When session intervention is needed

Canceling a statement, terminating a session, and completing a transaction are different actions. PostgreSQL has separate functions to cancel a query versus terminate a session; privileges and semantics must be checked before use. [PostgreSQL Server Signaling Functions](https://www.postgresql.org/docs/18/functions-admin.html).

Before intervening, notes should include:

- Exact current instance, session, and timestamp.
- Confirmed blocking relationship.
- Owner and purpose of the activity.
- Potential business impact.
- Expected rollback/retry behavior.
- Evidence to preserve and recovery criteria.

An `idle in transaction` session has no active statement running for statement cancellation to close the transaction. Pick the action matching the actual state.

Merely raising connection limits may let more waiters pile up. Merely restarting the application may briefly clear symptoms while leaving the transaction-management bug intact.

The goal is restoring service and resolving root cause, not merely making one chart go down.

## 15. Alerts and dashboards for each layer

An investigation dashboard can organize four groups:

| Group | Content |
|---|---|
| Application impact | Latency, errors, throughput, pool pending |
| Database activity | Connections by state, active waits, transaction age |
| Blocking | Waiter counts, involved blockers, and duration |
| Resources | CPU, memory, I/O latency/queue, capacity, and limits |

Keep instance, environment, and time variables consistent.

### 15.1. Tie thresholds to impact

High yet steady connection utilization means something different from a rapid spike accompanied by errors.

Consider:

- Usage relative to actual budget.
- Rate of growth.
- Sustained duration.
- Scheduled workloads or time of day.
- Related latency, pending counts, and errors.
- Lead time before hitting the ceiling.

Do not copy thresholds from one example blindly across every database.

### 15.2. Which data type is the monitor counting?

DBM monitors include conditions like Waiting Queries or Long Running Queries based on selected data sources. Know whether the monitor evaluates samples/events or metrics instead of treating every count as unique transactions. [Database Monitoring Monitor](https://docs.datadoghq.com/monitors/types/database_monitoring/).

Absence of a wait sample can be normal. Separate performance alerting from detecting silent collection failures.

Notifications should list instance, environment, time window, condition, link to investigation context, and responsible team.

## 16. Scenario: low CPU yet checkout timeouts

### 16.1. Initial observations

During a hypothetical window:

- Request latency rises.
- Pool pending rises.
- Connections rise.
- Database CPU stays near normal levels.
- Many sessions wait on locks.

The team does not immediately scale CPU. They inspect blocking activity on the exact writer.

### 16.2. Tracing the causal chain

The team finds a reconciliation job's transaction holding a resource. After a write operation, the application waits on an external call while the transaction remains open.

Checkout queries needing that resource are blocked. Connections stay checked out, exhausting the pool's capacity to serve new requests.

Constructed timeline:

| Time | Evidence |
|---|---|
| 10:10 | Reconciliation job transaction begins |
| 10:11 | Checkout queries start showing lock waits |
| 10:12 | Pool pending rises |
| 10:13 | Request timeouts and retries rise |
| After transaction resolved | Waits drop, pool recovers, requests resume completing |

Timestamps here are illustrative; real conclusions must rely on collected timestamps.

### 16.3. Why adding connections does not solve it

Adding connections does not release the resource held by the transaction. It simply allows more queries to wait together.

A lasting fix reviews transaction boundaries and external calls alongside proper timeouts/retries, then verifies both correctness and performance under equivalent load.

### 16.4. Another scenario with identical symptoms

If pool pending rises while the database shows no lock waits, connections stay within budget, and query duration is normal, investigation points toward the pool or code holding connections.

If I/O latency and queue depth rise before connections pile up, storage limits or I/O workload is the stronger hypothesis.

Identical symptoms do not imply identical root causes.

## 17. Lab exercise and completion criteria

### Task

In an environment with observation access, pick an activity window or sample incident dataset.

1. Record instance, engine, and timeline.
2. Verify status of observation sources.
3. Read connections by state and application.
4. Locate waits and classify them using available data.
5. If blocking exists, list direct waiter/blocker pairs.
6. Check transaction age and blocker activity.
7. Cross-check application pools and replicas.
8. Calculate a hypothetical or verified actual connection budget.
9. Check CPU, memory, I/O, and corresponding limits.
10. State at least two hypotheses and identify the evidence distinguishing them.
11. Propose a targeted action and recovery criteria.
12. Record gaps where data is insufficient.

Do not create deadlocks or exhaust production connections to practice. If no environment is available, use a synthetic scenario and mark unverified items accordingly.

### Report template

```text
Symptoms and impact:
Instance / engine / environment:
Time range and time zone:
Connections and budget:
Pool active / idle / pending:
Session states:
Wait type/event:
Waiter:
Direct blocker:
Head of chain if identifiable:
Transaction age:
Query signature or activity info:
CPU/memory/I/O:
Effective configuration limits:
Related APM/logs:
Hypothesis:
Supporting evidence:
Missing evidence:
Proposed action:
Recovery criteria:
Owner:
```

### Completion criteria

The lab passes when:

- Lock counts are not confused with blocked query counts.
- Waiters and blockers are distinguished by concrete relationships.
- Active sessions are not assumed to always burn CPU.
- Stale query ages on idle sessions are not treated as currently running query times.
- Pool active is distinguished from database active.
- Connection budgets account for multiple services, scaling, and rollouts.
- Resource limits cite clear sources, units, and scopes.
- Remediation actions tie to evidence and business impact.
- Recovery is verified by successful system operations.

The outcome of an investigation is a verifiable explanatory chain: which activity waited, what it waited on, who or what limit held it back, and which change restores normal completion of work.
