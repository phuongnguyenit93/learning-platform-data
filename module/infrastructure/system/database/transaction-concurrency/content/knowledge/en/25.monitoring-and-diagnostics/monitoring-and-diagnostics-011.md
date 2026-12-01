# Incident Response Workflow: From Evidence to Root Cause and Fix Verification

Concurrency incidents often surface with obvious symptoms while their causes sit deeper in how the application and database coordinate. Users may report orders randomly failing, API latency spiking, negative inventory, rolled-back transactions, or workers processing the same message multiple times. A single error log line is rarely enough to draw a conclusion.

A reliable investigation workflow moves from **observable evidence** to a **causal chain explaining the incident**, and then verifies the fix using a reproducible experiment and post-deployment telemetry. The goal is not merely making errors vanish for a few minutes. You must prove the change addresses the failure mechanism, preserves business invariants, and introduces no new issues along other execution paths.

This guide outlines a practical workflow for transaction incidents, lock contention, deadlocks, isolation anomalies, retry storms, and related concurrency failures.

## 1. Distinguishing Symptoms, Triggers, and Causes

An incident typically spans multiple layers:

- **Symptom:** what users or monitoring observe—such as request timeouts, error `1205`, or wrong inventory counts.
- **Trigger:** what happened immediately before the incident surfaced—such as a batch job starting or a sudden traffic spike.
- **Failure mechanism:** how the system reached the error state—such as two transactions cross-locking, two clients overwriting the same stale value, or retries amplifying load.
- **Proximate cause:** the immediate condition producing the error in that occurrence—such as transaction A holding a key lock on index X while waiting for a key lock on index Y.
- **Root cause:** the design, configuration, process, or missing control that allowed the failure mechanism to exist—such as two business flows acquiring locks in opposite orders with no concurrency test covering that schedule.
- **Contributing factor:** conditions making the incident worse—such as a transaction holding locks across an HTTP call or a missing index widening a scan.

Never label the final error message as the root cause. Error `1205` tells you SQL Server chose the transaction as a deadlock victim; it does not explain why the wait cycle formed. HTTP `504` tells you the caller missed its deadline; it does not prove the database was at fault. A slow query might be waiting on locks, waiting on I/O, or burning CPU.

### Example Causal Chain

~~~text
Reconciliation batch starts
        |
        v
Batch locks accounts in descending account_id order
        |
        +-------------------------------+
        |                               |
Transfer API locks accounts ascending   |
        |                               |
        v                               v
API holds account 10, waits for 20   Batch holds account 20, waits for 10
        |                               |
        +---------------+---------------+
                        |
                        v
                  Deadlock cycle
                        |
                        v
               DBMS picks a victim
                        |
                        v
          App retries without jitter
                        |
                        v
             Database load climbs
~~~

In this example, opposite lock ordering is the direct mechanism creating the deadlock. Synchronized retries are a contributing factor amplifying the outage. Raising deadlock timeouts or connection pools alone will not fix the cause.

## 2. Start with Blast Radius and Timeline

Before dissecting SQL, determine what the incident is actually affecting.

Initial questions:

- Which users, tenants, endpoints, or transaction types are impacted?
- When did it start and how long has it lasted?
- Are error rates rising across all requests or only a subset?
- Is the issue isolated to one database, node, partition, or deployment region?
- Is there data loss, data corruption, duplicate processing, or only higher latency?
- What changed near the start time—deployments, migrations, indexes, isolation settings, batch schedules, traffic, or infrastructure?
- Is the incident ongoing or did it clear on its own?

Distinguish blast radius from raw log volume. One service can emit thousands of retry errors for just a handful of business transactions; a rare invariant bug may occur only once yet cause severe impact.

### Building a Timeline

Record verifiable milestones:

| Time | Event | Evidence Source |
|---|---|---|
| T0 | Deployment or batch starts | Deployment log / scheduler |
| T1 | Request latency rises | Metrics / tracing |
| T2 | Lock waits or deadlocks climb | Database monitoring |
| T3 | Retry rate surges | Application metrics |
| T4 | Mitigation enabled or traffic throttled | Incident log |
| T5 | Fix deployed | Deployment record |
| T6 | Latency and errors return to baseline | Post-deployment metrics |

Timestamps from different sources may suffer clock skew. Note timezones, clock sources, and estimated skew across app hosts, databases, and brokers. Within a single process or trace, event ordering and parent-child spans are usually more reliable than comparing timestamps across unsynchronized machines.

Do not record only start and end times. Capture transaction begin, statement dispatch, wait start, commit/rollback, and retry milestones.

## 3. Capture Evidence Before Changing System State

During an active incident, actions such as restarting services, killing sessions, purging queues, rerunning batches, or changing isolation levels can destroy vital clues. When immediate mitigation is needed to protect data or restore service, capture minimal evidence beforehand wherever conditions allow.

Evidence bundle to gather:

- Request ID, correlation ID, trace ID, and sanitized tenant/resource IDs.
- Endpoint, operation, or message type.
- Application instance, worker ID, and database session ID.
- `SQLSTATE`, vendor error code, and exception cause chain.
- SQL statement or query fingerprint, plus safe parameter metadata.
- Transaction start time, duration, isolation level, and commit/rollback status.
- Blocking session, waiter, lock mode, and lock resource.
- Deadlock graph or deadlock report.
- Execution plans and query statistics where relevant.
- Database CPU, I/O, memory, connection pool, `tempdb`/version store, and queue depth.
- Recent deployments, schema migrations, index/stats updates, and config changes.

### Direct Evidence vs. Indirect Evidence

| Evidence | What It Can Prove | What It Cannot Prove Alone |
|---|---|---|
| Deadlock graph | Participating sessions, resources, and wait edges in the recorded deadlock | Why the application chose that access order |
| Blocking chain | Which session blocked which at sampling time | The complete cause if the blocker already finished |
| SQL error code | Error classification returned by the DBMS | Design flaw or final data outcome |
| Query plan | Access paths, operators, and estimated/actual rows depending on plan type | That the exact same plan ran on every failing request |
| Application trace | Call flow, timings, and involved operations | Exact lock state without DB correlation |
| CPU/I/O metrics | Resource load and trends | That one specific query caused load without correlation |
| Deployment diff | Changes near the incident onset | That the change caused the outage without mechanism proof |

Record the source, collection timestamp, environment, DBMS version, and exact query used to pull diagnostics. When screenshots exist, preserve raw or searchable exports alongside them whenever possible.

Do not capture unnecessary payloads, tokens, payment details, or personal data. Use query fingerprints, hashed/anonymized IDs, and minimal metadata sufficient for investigation.

## 4. Classify the Incident Type Before Forming Hypotheses

Concurrency failures can share similar surface symptoms while requiring very different remedies.

| Symptom | Problem Class | Evidence to Gather |
|---|---|---|
| A request waits on another session and then resumes | Lock blocking | Blocking chain, lock holder, transaction age |
| Two or more sessions form a wait cycle | Deadlock | Deadlock graph, lock modes, resource ordering |
| Transaction aborted due to serialization | Serialization conflict | `SQLSTATE`/error code, isolation level, snapshot history |
| `UPDATE` affects zero rows | Optimistic conflict or stale condition | Version token, `WHERE` predicate, row count |
| Slow query with no lock waits | CPU/I/O/plan issue | Actual plan, wait stats, reads, CPU |
| Connection pool exhausted | Pool starvation or long-held connections | Active/idle/pending connections, transaction duration |
| Retries growing exponentially | Retry storm or dependency outage | Attempt counts, delays, retry budget, dependency errors |
| Data applied twice | Duplicate delivery or non-idempotent op | Event ID, inbox/outbox, idempotency key, audit trail |

### Blocking Is Not a Deadlock

Blocking occurs when one session waits on a lock held by another. Once the blocker commits or rolls back, the waiter can proceed.

A deadlock is a wait cycle. The DBMS typically detects and breaks the cycle by aborting one transaction. Thus, a request hitting a deadlock error can fail fast, whereas a blocked request can hang for a very long time without ever deadlocking.

### A Lock Timeout Is Not a Deadlock

A lock timeout triggers when wait duration exceeds a configured limit. It does not imply a wait cycle. Raising the timeout merely lets requests wait longer and hold resources longer. Find the blocker, transaction age, and why the lock is held.

### Serialization Failures Do Not Require Blocking

A DBMS can abort a transaction because its read/write schedule cannot be serialized validly. A transaction can hit this error even without a long lock wait chain. Check error codes, isolation levels, and retry logic.

### Slow Queries Do Not Always Mean Lock Contention

If a query is burning CPU or waiting on I/O, raising lock timeouts or adding `UPDLOCK` will not help. Inspect execution plans, cardinality, indexes, logical reads, and wait categories.

## 5. Build the Blocking Chain and Wait-for Graph

When a request is waiting, determine:

1. Which session is the waiter?
2. Which session is blocking?
3. Which lock resource is contended?
4. Which SQL statement is the blocker running?
5. When did the blocker's transaction begin?
6. Is the blocker waiting on another resource or executing normally?
7. Does the chain terminate at a root blocker or form a cycle?

Blocking chain example:

~~~text
Session C waits on B
       |
       v
Session B waits on A
       |
       v
Session A holds X lock
       |
       v
Root blocker: transaction A
~~~

The root blocker is the head-of-chain session currently holding the resource stalling downstream sessions. It is not necessarily the incident's root cause. For instance, A might be a valid batch holding its transaction open across an external service call; the overly wide transaction boundary is the systemic root cause.

Wait-for graph with a cycle:

~~~text
A -> B -> C
^         |
|_________|
~~~

This is a deadlock. If there is no cycle, investigate blocking and transaction duration rather than calling it a deadlock.

### PostgreSQL Observation

This query shows sessions waiting on locks and their blocking PIDs:

~~~sql
SELECT
    a.pid AS waiting_pid,
    a.application_name AS waiting_app,
    a.state AS waiting_state,
    a.wait_event_type,
    a.wait_event,
    a.query AS waiting_query,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.xact_start AS waiting_xact_start
FROM pg_stat_activity AS a
WHERE a.wait_event_type = 'Lock';
~~~

For detailed lock info, join `pg_locks` with `pg_stat_activity`. Interpret lock entries carefully because locks can target relations, tuples, transaction IDs, or other resources. Do not assume every lock maps directly to one row ID.

### SQL Server Observation

Example querying requests, wait times, and blockers:

~~~sql
SELECT
    session_id,
    status,
    command,
    wait_type,
    wait_time,
    blocking_session_id,
    transaction_isolation_level
FROM sys.dm_exec_requests
WHERE session_id <> @@SPID;
~~~

Join with `sys.dm_tran_locks`, `sys.dm_exec_sessions`, and `sys.dm_exec_sql_text` for lock resources, login/application info, and SQL text. Deadlock graphs from Extended Events are usually far more informative than a single live blocking snapshot.

### MySQL InnoDB Observation

On versions supporting Performance Schema data lock tables, inspect waiters and blockers via `data_lock_waits`:

~~~sql
SELECT
    waiting.ENGINE_TRANSACTION_ID AS waiting_trx,
    waiting.THREAD_ID AS waiting_thread,
    waiting.OBJECT_SCHEMA,
    waiting.OBJECT_NAME,
    waiting.INDEX_NAME,
    waiting.LOCK_TYPE AS waiting_lock_type,
    waiting.LOCK_MODE AS waiting_lock_mode,
    blocking.ENGINE_TRANSACTION_ID AS blocking_trx,
    blocking.THREAD_ID AS blocking_thread,
    blocking.LOCK_MODE AS blocking_lock_mode
FROM performance_schema.data_lock_waits AS waits
JOIN performance_schema.data_locks AS waiting
  ON waits.REQUESTING_ENGINE_LOCK_ID = waiting.ENGINE_LOCK_ID
JOIN performance_schema.data_locks AS blocking
  ON waits.BLOCKING_ENGINE_LOCK_ID = blocking.ENGINE_LOCK_ID;
~~~

Column names and privileges depend on MySQL version. Supplement with `information_schema.innodb_trx` or `sys` schema views to tie transactions to threads and queries.

These queries are live diagnostic tools, not historical proof. If a blocker commits before the query runs, the live snapshot will no longer show it. Enable proper logging/sampling to preserve evidence if the issue recurs.

## 6. Read Deadlock Graphs Instead of Just Error Codes

A deadlock report typically contains:

- List of participating processes/sessions.
- Transactions and currently running statements.
- Contended resources.
- Held and requested lock modes.
- Wait-for relationships.
- Transaction selected as the victim.
- Execution context and index metadata.

How to read it:

1. Identify the victim and surviving transactions.
2. For each process, read the running statement and held resources.
3. Read the requested lock modes.
4. Trace wait edges to see the cycle.
5. Determine each transaction's resource acquisition order.
6. Check whether triggers, foreign keys, index maintenance, or stored procedures acquired indirect locks.
7. Map statements in the graph back to code paths and application traces.

Example:

~~~text
Transaction A:
  holds X on key Account(10)
  requests X on key Account(20)

Transaction B:
  holds X on key Account(20)
  requests X on key Account(10)
~~~

This supports the opposite-lock-order hypothesis. To confirm the root cause, locate the code paths for A and B and demonstrate they can run concurrently in that order.

A deadlock graph records one occurrence. If multiple graphs share the same resources and pattern, evidence for one recurring mechanism is strong. If graphs vary widely, multiple concurrent causes may exist.

## 7. Investigating Transactions Holding Locks Too Long

A transaction can be the root blocker even after its SQL statement finishes. For example, an application reads a row, updates a row, and makes an HTTP call before committing. The DBMS keeps the transaction and locks active while the application waits on the network.

Look for:

- Transaction start time and transaction age.
- Whether the session is active, sleeping, or `idle in transaction`.
- Most recent SQL and currently running SQL.
- Application name, worker ID, and request ID.
- Duration the connection has been checked out from the pool.
- HTTP/message/queue spans sitting between begin and commit.
- Caught exceptions that prevented the transaction from ending as expected.

Distinguish query duration from transaction duration. An `UPDATE` may take 10 ms while the transaction holds locks for 15 seconds because the application performs additional work afterward.

### Signs of an Overly Broad Transaction

~~~text
BEGIN
  SELECT/UPDATE data
  Call payment provider (3 seconds)
  Wait on message broker (2 seconds)
  Insert audit record
COMMIT
~~~

Network operations do not belong inside database transactions. They keep connections and locks pinned. Offloading external side effects via an outbox/worker typically slashes lock hold times.

## 8. Investigating Query Plans and Indexes When Lock Scope Is Large

A query meant to update a few rows can scan vast numbers of keys or rows if an index is missing or cardinality estimates are off.

Collect:

- Actual execution plan when safe.
- Estimated vs. actual rows.
- Seek/scan operators, join algorithms, sorts, and lookups.
- Logical reads, CPU time, and elapsed time.
- Sanitized parameter values.
- Index definitions and statistics timestamps near the incident.
- Actual row count modified.
- Lock resources from deadlock/blocking evidence.

A large scan increases both transaction duration and the set of touched resources. An appropriate index narrows access scope and shortens lock hold times. However, adding an index also increases write overhead and introduces extra index-record locks during updates.

Do not declare "missing index" just because you see a scan. A scan can be optimal when a query needs most of a table. Compare actual rows, selectivity, I/O, and plans against real workload patterns.

### When Is a Plan Strong Evidence?

A plan must be tied to the exact statement, parameters, timestamp, and database state. A plan captured today can differ from the incident plan due to statistics updates, parameter sniffing, schema changes, or plan cache evictions. Capture plan hashes, query IDs, and actual plans whenever feasible.

## 9. Analyze Business Data, Not Just Infrastructure

Significant concurrency incidents often break a business invariant or apply an operation the wrong number of times.

Examples:

- Inventory must never go negative.
- Reservations must not exceed capacity.
- Fund transfers must preserve total balance.
- One payment idempotency key creates at most one payment.
- One message event increments a projection exactly once.
- Order status must not revert from `CANCELLED` to `CONFIRMED` due to a stale retry.
- Document numbers must remain unique per tenant/period.

Identify the invariant before choosing a fix. Reducing deadlocks while permitting overselling is not a successful fix.

### Business Evidence to Reconcile

- Data state before and after the incident.
- Audit and event logs.
- Idempotency keys and event IDs.
- Request/message send and processing counts.
- Affected row counts of `UPDATE` statements.
- Constraint violations.
- Duplicate or missing records.
- Commit timestamps and responses returned to callers.

If data was corrupted, scope affected records and follow a dedicated reconciliation plan. Never run ad-hoc `UPDATE` fixes in production without establishing the authoritative source of truth and obtaining formal approval.

## 10. Formulate Hypotheses and Test Each One

After gathering evidence, list falsifiable hypotheses. Each hypothesis must state:

- Expected mechanism.
- Supporting evidence.
- Contradicting or missing evidence.
- Discriminating test.
- What result would falsify the hypothesis.

Example:

| Hypothesis | Supporting Evidence | Discriminating Test |
|---|---|---|
| Two flows lock in opposite orders | Graph shows A holds key 1 waiting for 2; B holds 2 waiting for 1 | Run two sessions in that order; switch both to unified lock order |
| Transaction holds locks across network call | Transaction age exceeds query duration; trace shows HTTP span pre-commit | Move HTTP call outside transaction and compare lock durations |
| Wide scan expands lock footprint | Actual plan scans many rows; lock waits climb with batch | Test appropriate index/plan against representative data |
| Retry storm overloads DB | Attempt rate spikes post-timeout; clients retry in lockstep | Add jitter/budget in load test and compare retry bursts |
| Snapshot conflict mishandled | Matching `SQLSTATE`/error code; app retries only final statement | Retry full transaction on fresh snapshot and verify invariant |
| Duplicate messages create duplicate effects | Same event ID appears multiple times; no inbox unique key | Re-deliver same event ID concurrently and verify single business effect |

Never pick a hypothesis just because it looks easy to patch. Test against the exact DBMS, isolation level, query shape, and data distribution.

### Use Evidence to Falsify

If you suspect a missing index yet the actual plan shows a single-row index seek with tiny query duration, that hypothesis is weak. If you suspect a deadlock yet there is no deadlock graph and requests are waiting on one single blocker, investigate blocking instead of immediately rewriting lock order.

An unsupported hypothesis must be marked unconfirmed or refuted. Never present speculation as fact in an incident report.

## 11. Build the Causal Chain and Identify Root Cause

Once evidence is gathered, connect it into an explanatory chain:

1. Pre-incident system conditions.
2. Trigger that activated the affected path.
3. Specific transaction operations.
4. Contended resource or condition.
5. How the DBMS or application reacted.
6. User-visible symptoms.
7. Contributing factors that widened blast radius or severity.
8. Why existing controls failed to detect or prevent it.

Example:

~~~text
Batch and API execute concurrently
        |
        v
Two code paths lock accounts in opposite orders
        |
        v
Deadlock cycle across two keys
        |
        v
DBMS aborts one transaction
        |
        v
App retries immediately, multiple instances in sync
        |
        v
Request rate and lock contention climb
        |
        v
p99 latency exceeds deadline, API returns errors
~~~

The root cause may be the lack of a global lock-ordering convention. The trigger is the batch starting during peak traffic. The contributing factor is jitter-free retries. The symptom is API timeouts.

### "Why" Questions Must Stop at an Actionable Mechanism

Asking "why" repeatedly works when every answer is backed by evidence. Never stop at vague answers like "the database was overloaded," "the code had a race condition," or "users sent too many requests."

A strong root cause points to something actionable: lock ordering, transaction boundaries, unprotected invariants, retry policies, indexes/access paths, concurrency caps, or missing observability.

## 12. Choose Mitigations and Long-Term Fixes

During an ongoing incident, you may need mitigation before the permanent fix is ready. Keep the two clearly separated.

### Short-Term Mitigations

Goal: reduce impact while protecting data integrity:

- Throttle or pause contention-inducing batches if safe.
- Cap worker concurrency.
- Temporarily disable non-essential features per operational runbooks.
- Shrink batch sizes to reduce lock footprint.
- Shift traffic to healthy instances/databases if architecture supports it.
- Enforce retry budgets and backoff to halt retry storms.
- Scale capacity only when evidence shows resource exhaustion is a primary driver.

Mitigations may reduce throughput or delay jobs. Document side effects, start/stop times, and exit criteria.

Never kill sessions, purge messages, or alter isolation levels recklessly. Rolling back a transaction can discard in-flight work and trigger retries; killing sessions can cause long rollbacks; changing isolation/config affects the entire workload. Follow approved runbooks and permissions.

### Long-Term Fixes

Select changes targeting the exact mechanism:

| Cause | Potentially Appropriate Fix |
|---|---|
| Inconsistent lock order | Define global resource ordering and enforce across all code paths |
| Lost update | Atomic `UPDATE`, optimistic version check, or appropriate lock |
| Write skew | `SERIALIZABLE`, guard rows, constraints, or redesigned data model |
| Transaction holding locks too long | Extract network calls, shorten transactions, use outbox |
| Overly wide scan | Proper indexes, query rewrites, business-scoped batching |
| Retry storm | Exponential backoff, jitter, deadlines, retry budgets |
| Duplicate delivery | Inbox/deduplication, idempotency keys, and ACK post-commit |
| Hot row | Partitioned counters, striped aggregates, or queuing if invariants allow |
| Lock escalation | Shrink batch/transaction scope, improve access paths, partition appropriately |

Never pick hints like `UPDLOCK`, `ROWLOCK`, `NOLOCK`, or raise lock timeouts just because the names sound helpful. Every hint alters semantics and carries trade-offs. Know which resource is contended and which invariant must hold.

## 13. Define Success Criteria Before Deployment

A fix must not be judged by "the test went green once" or "logs look quieter" in a single run.

Define criteria upfront:

- Business invariants hold across all defined test scenarios.
- The concurrency schedule that previously failed now produces valid results or rejects/retries per contract.
- Zero duplicate side effects occur.
- Deadlock/serialization retries leave zero half-written state.
- Lock wait duration and transaction duration stay within target bounds.
- p95/p99 latency and throughput do not regress past acceptable limits.
- Retry rates, connection pool usage, and database CPU show no abnormal spikes.
- No regressions appear on other code paths sharing the same tables/resources.
- A rollback plan exists if post-deploy metrics degrade.

Criteria must be measurable and grounded in realistic workloads. For rare bugs, test multiple schedules or run seeded stress tests with explicit reproduction conditions.

## 14. Reproduce the Incident via Controlled Experiments

Use two or more independent sessions to reproduce the discovered schedule. Never rely on fixed `sleep` calls hoping the scheduler hits the desired interleaving.

Workflow:

1. Create a fixture with deterministic initial data.
2. Open two separate connections and record their session IDs.
3. Set the same isolation level as the incident environment.
4. Synchronize reads, writes, lock holds, and commits using latches/barriers or manual stepping.
5. Record SQL, lock resources, and outcome per transaction.
6. Confirm the failing schedule reproduces pre-fix.
7. Apply the fix in the test environment.
8. Rerun the exact same schedule.
9. Read final data from a fresh connection and assert invariants.

### Example: Reproducing a Lock-Order Deadlock

Before fix:

~~~text
Session A:
  BEGIN
  UPDATE account 10
  holds lock
  waits for account 20

Session B:
  BEGIN
  UPDATE account 20
  holds lock
  waits for account 10

DBMS:
  detects cycle
  chooses deadlock victim
~~~

After the fix, both paths lock accounts in ascending ID order:

~~~text
Session A: lock account 10 -> account 20 -> COMMIT
Session B: waits on account 10 -> lock account 20 -> COMMIT
~~~

The expected outcome is one transaction waiting before acquiring its second lock, eliminating cycles caused by reversed account order. Expand tests to other resources transactions touch, such as ledgers, reservations, foreign keys, or triggers.

### Test Failure Paths Too

Do not test only the happy path. Test:

- Transaction chosen as deadlock victim.
- Serialization failure.
- Connection loss before and during `COMMIT`.
- Retry budget exhaustion.
- Request cancellation.
- A business step failing after updating several rows.
- Duplicate message delivery.
- Worker crashing after claiming work but before completing.
- Two requests concurrently updating the same hot resource.

The goal is proving the fix preserves invariants across both success and failure paths.

## 15. Multi-Layer Regression Testing

### Unit Tests

Verify pure logic such as:

- Sorting lock acquisition order across a resource set.
- Computing backoff and jitter.
- Classifying error codes.
- Making retry decisions against deadlines and budgets.
- Handling version tokens or idempotency keys.

Unit tests do not prove real DBMS locking behavior.

### Integration Tests Against a Real DBMS

Use the target engine and a version close to production:

- Two independent connections.
- Matching isolation levels and database options.
- Real schemas, indexes, constraints, triggers, and foreign keys.
- Explicit commit/rollback checks.
- Verification of expected lock waits, deadlocks, or serialization failures.

In-memory mock databases rarely replicate the locking and versioning semantics of SQL Server, PostgreSQL, or InnoDB.

### Load/Stress Tests

Use realistic data and traffic distributions:

- Hot keys and long-tail distributions.
- Concurrent workers/clients.
- Batch sizes.
- Read/write ratios.
- Transaction durations.
- Retry and timeout policies.
- Connection pool and database capacities.

Measure throughput, p50/p95/p99, lock waits, deadlocks, retry rates, CPU/I/O, and invariants after the test completes.

### Soak and Recovery Tests

If failures appear periodically or under large queue backlogs, run soak tests long enough to exercise:

- Cleanup and version stores.
- Periodic batch jobs.
- Post-outage retry bursts.
- Worker restarts.
- Connection pool recovery.
- Failover or reconnection if within system scope.

## 16. Compare Before and After the Fix

Compare using the same workload, dataset, critical settings, and metric collection method.

| Metric | Before Fix | After Fix | Interpretation |
|---|---|---|---|
| Deadlocks/minute | Baseline | Post-deploy | Must drop for the targeted deadlock mechanism |
| Lock wait p95 | Baseline | Post-deploy | Shows remaining contention |
| Transaction duration p95 | Baseline | Post-deploy | Spots long lock-holding transactions |
| API latency p99 | Baseline | Post-deploy | Measures caller experience |
| Retry attempts/request | Baseline | Post-deploy | Detects retry amplification |
| Throughput | Baseline | Post-deploy | Confirms fewer errors did not sacrifice capacity |
| Invariant violations | Baseline | Post-deploy | Target is zero violations |
| Connection pool wait | Baseline | Post-deploy | Detects connection starvation |
| Database CPU/I/O | Baseline | Post-deploy | Detects load shifting to another resource |

Do not compare two periods with completely different traffic or data without normalization. If multiple changes ship at once, isolating which change produced the effect becomes hard. Where possible, change one factor at a time or use canary/controlled rollouts.

One metric dropping does not guarantee a good fix: deadlocks may fall while transaction timeouts rise; retries may drop while request rejections rise; lock waits may drop while CPU spikes from full scans. Evaluate both correctness and performance.

## 17. Controlled Rollout and Rollback Plan

Before deploying:

- Confirm the reproducer test passes with the fix.
- Verify related migrations, indexes, and configuration changes.
- Define exact rollout scope by service, database, tenant, or traffic slice.
- Set stop-rollout metrics and thresholds.
- Assign an owner to actively monitor rollout.
- Prepare rollback steps for both code and configuration.
- Determine whether existing corrupted data needs remediation.

During rollout:

1. Deploy a canary or small slice if architecture supports it.
2. Monitor error rates, deadlocks, lock waits, latency, retries, and invariants.
3. Expand gradually while metrics hold steady.
4. Halt rollout on any sign of regression.
5. Log version and timestamp at every step.

After deploying:

- Inspect new requests and transactions.
- Check queue/outbox backlogs.
- Check for duplicates or missing records.
- Compare metrics against baseline.
- Observe through at least one relevant workload cycle.

Rolling back code does not automatically undo already-committed data. If the fix includes schema, index, or data changes, prepare matching rollback steps. For irreversible migrations, prepare a forward-fix or compatibility window.

## 18. Data Verification and Post-Incident Reconciliation

If the incident may have corrupted data, fixing code does not automatically repair previously damaged rows.

Reconciliation workflow:

1. Define the time window and operation subset potentially affected.
2. Use audit logs, event logs, request IDs, and database history to build the list of records to audit.
3. Identify the authoritative source of truth.
4. Recompute invariants or aggregates from that authoritative source.
5. Classify records as valid, missing, duplicate, or indeterminate.
6. Draft a data repair plan with peer review and backups.
7. Execute repairs in checkpointed batches if the scope is large.
8. Re-verify using independent queries.
9. Document affected record counts and reconciliation outcomes.

For example, with inventory, compare stored quantities against summed reservations and order lines grouped by business status. Never blindly reset quantities from a secondary table if that table contains duplicates or miscounted cancellations.

For outbox/inbox patterns, reconcile event IDs, consumer processed records, and business effects. For payments, reconcile against provider transaction IDs and provider-side state; an internal database may not know whether a timed-out request succeeded at the provider.

## 19. Writing an Evidence-Based Incident Report

A strong incident report helps readers understand what happened, why conclusions are trustworthy, and how the fix was verified.

Sections to include:

### Impact

- Start and end timestamps.
- Affected users, tenants, and operations.
- Error rates, latency impact, or affected record counts.
- Impact on data integrity and business processes.

### Timeline

- Trigger.
- Symptoms and detection timestamps.
- Mitigations.
- Fix and rollout.
- Confirmed recovery timestamp.

### Evidence

- Error codes and trace IDs.
- Deadlock graphs / blocking chains.
- Transaction ages and lock resources.
- Query plans / metrics where relevant.
- Deployment / configuration diffs.
- Reproducer test results.

### Root Cause

- Direct mechanism.
- Actionable root cause.
- Contributing factors.
- Hypotheses ruled out or still unconfirmed.

### Fix and Verification

- Concrete changes made.
- Pre- and post-fix tests.
- Invariants verified.
- Before/after metrics.
- Rollout outcomes and rollback criteria.

### Follow-Up Actions

- Owner.
- Action item.
- Priority.
- Due date.
- Completion verification criteria.

Do not write "caused by database overload" when evidence shows transactions held locks across HTTP calls. Do not write "deadlocks eliminated" merely because zero errors appeared during a few quiet minutes. Record exact observation windows and metrics used.

## 20. Complete Investigation Example: Inventory Reservation API Timeouts

Suppose an order API intermittently times out during peak hours. Some requests fail with deadlocks; worker retry counts spike. Users report failed orders where inventory still decreased.

### Step 1: Scope and Timeline

Metrics show p99 jumped from 300 ms to 4 seconds right when an inventory sync batch started. Deadlock logs spiked simultaneously. Retry rates surged after the API began returning errors.

### Step 2: Gather Evidence

- API traces show the order service called the inventory repository and then called another service before committing.
- Deadlock graphs show the API holding a key on inventory item A and waiting on item B.
- The batch held item B and waited on item A.
- API transaction duration far exceeded SQL execution time.
- Some retried requests re-ran the same operation without a stable idempotency key.

### Step 3: Hypotheses

Primary hypothesis: the API and batch lock item lists in opposite orders. Graph evidence shows the exact two resources and opposite wait edges.

Contributing factor: the API transaction holds locks across an external call and retries without jitter.

### Step 4: Reproduce

Using two sessions:

~~~text
A: lock item 10
B: lock item 20
A: request item 20 -> waits
B: request item 10 -> deadlock
~~~

Rerun after both paths lock items in ascending ID order. One session waits on the first item; cycles from reversed ordering vanish.

### Step 5: Fix

- Standardize item locking in ascending ID order across both API and batch.
- Scope the transaction strictly around inventory reservation and outbox insertion.
- Move the external call to a post-commit worker.
- Enforce a stable idempotency key for the order placement operation.
- Retry deadlocks across the full transaction with attempt caps and jitter.

### Step 6: Verify

- Two-session integration test reproducing the old schedule.
- Stress test with multi-item orders and concurrent batches.
- Assert quantities never go negative and reservations never exceed stock.
- Compare deadlocks/minute, lock wait p95, transaction duration, retry rate, and API p99 before and after.
- Canary rollout followed by gradual expansion once metrics stabilize.

Base conclusions on deadlock graphs, traces, reproducible schedules, and post-fix test results—not solely on timeouts disappearing during one deployment.

## 21. Investigation Habits That Lead to Wrong Conclusions

### Looking Only at the Final Error Log

Error codes describe how a request ended, not always what started the failure. Connect logs to transactions, locks, and code paths.

### Looking Only at One Live Snapshot

Blocking may clear before an investigator opens a dashboard. Use deadlock capture, periodic sampling, and traces with proper retention.

### Killing Blockers Immediately

Killing may free waiters while triggering massive rollbacks, rollback I/O load, and lost evidence. Verify owner, impact, and runbook before intervening.

### Raising Timeouts to Make Errors Disappear

Longer timeouts make requests wait longer, pin connections longer, and hide blockers. They fix neither deadlock cycles nor broken invariants.

### Adding Indexes or Hints Without Measuring

Indexes carry write costs; hints alter lock behavior and plans. Base changes on plan and resource evidence.

### Running Only Sequential Tests

Sequential tests cannot prove concurrent two-transaction behavior. Use independent connections and synchronization barriers.

### Checking Only Throughput

High throughput does not mean data is correct. Always verify invariants, duplicates, missing records, and post-rollback state.

### Skipping Post-Deploy Observation

A fix may reduce errors off-peak while causing heavy contention at peak. Monitor across full relevant traffic cycles.

## 22. Incident Workflow from Evidence to Verification

1. **Scope impact:** identify affected operations, tenants, data, and time window.
2. **Build timeline:** align deploys, traffic, batches, errors, lock waits, and mitigations.
3. **Preserve evidence:** traces, SQL/error codes, sessions, deadlock graphs, plans, and metrics.
4. **Classify mechanism:** blocking, deadlock, timeout, serialization conflict, lost update, duplicate, or query performance.
5. **Trace causality:** identify waiters, blockers, resources, transaction boundaries, and code paths.
6. **Form falsifiable hypotheses:** list supporting evidence, missing evidence, and discriminating tests.
7. **Pinpoint root cause:** locate the design/process gap enabling the failure mechanism.
8. **Mitigate safely:** reduce impact and document trade-offs while protecting data.
9. **Reproduce:** build a concurrent schedule on the target DBMS matching isolation and workload.
10. **Fix the mechanism:** adjust lock order, transaction scope, constraints, retries, indexes, or idempotency based on evidence.
11. **Regression test:** unit, integration, concurrency, load, and failure-path tests.
12. **Define success criteria:** invariants, error rates, lock waits, latency, throughput, and retries.
13. **Controlled rollout:** canary, monitoring, stop thresholds, and rollback plan.
14. **Reconcile data:** repair damaged records against the authoritative source.
15. **Write incident report:** evidence, causal chain, fix, validation, and follow-up actions.

## 23. Investigation Record Template

Use this template to keep conclusions anchored to evidence:

~~~text
INCIDENT:
- ID:
- Time:
- Environment / DBMS / Version:
- Affected operation:

IMPACT:
- Users / tenants:
- Failing requests / latency:
- Potentially affected data:
- Relevant invariants:

TIMELINE:
- T0:
- T1:
- T2:
- Mitigation:
- Recovery:

EVIDENCE:
- Trace / correlation IDs:
- SQLSTATE / vendor error:
- Session / transaction IDs:
- Blocking chain / deadlock graph:
- Lock resource / mode:
- Query plan / query fingerprint:
- Metrics / deployment diff:

HYPOTHESES:
- H1:
  Evidence for:
  Evidence against / missing:
  Discriminating test:
  Result:
- H2:

ROOT CAUSE:
- Failure mechanism:
- Direct cause:
- Contributing factors:
- Why existing controls missed it:

FIX:
- Code / schema / configuration:
- Mitigation removed:
- Rollback plan:

VALIDATION:
- Reproduction before fix:
- Reproduction after fix:
- Invariants checked:
- Regression / load tests:
- Before/after metrics:
- Rollout observation window:

FOLLOW-UP:
- Action:
- Owner:
- Due date:
- Completion evidence:
~~~

## 24. Fix Verification Checklist

- [ ] Incident classified using error codes and DBMS evidence.
- [ ] Timeline aligns app traces, database sessions, and deployments.
- [ ] Deadlock/blocking graph or equivalent evidence preserved if applicable.
- [ ] Root cause explains the causal chain rather than restating symptoms.
- [ ] Primary hypothesis verified with a discriminating experiment.
- [ ] Pre-fix reproducer and post-fix verification results exist.
- [ ] Tests match production DBMS, isolation level, schema, and key indexes.
- [ ] Business invariants verified across commit, rollback, and retry paths.
- [ ] Duplicates, ambiguous commits, and external side effects handled safely.
- [ ] Performance compared using equivalent workloads.
- [ ] Canary/rollout criteria and rollback plan defined.
- [ ] Impacted data audited and reconciled.
- [ ] Metrics/alerts configured to detect recurrence.
- [ ] Incident report clearly separates facts, inferences, and unconfirmed items.

A sound incident workflow starts with clear scope and verifiable evidence, classifies the concurrency mechanism accurately, and builds a causal chain. The root cause must explain why transactions, queries, or workers reached the error state, and the fix must change that exact mechanism. Declare success only after reproducible experiments pass, invariants hold, before/after metrics meet targets, and the system has been observed across relevant production workloads.
