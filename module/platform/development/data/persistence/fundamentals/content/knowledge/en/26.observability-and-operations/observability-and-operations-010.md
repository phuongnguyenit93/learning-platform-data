# Managing Configuration Changes and Post-Deployment Verification

## Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish **desired configuration** (*desired state*) from **effective configuration** (*effective state*) across the Java application, connection pool, PostgreSQL, and infrastructure.
2. Assess how changing timeouts, pool sizes, isolation levels, replication, caching, schemas, privileges, and TLS affects correctness, performance, and recoverability.
3. Design a change management process with explicit owners, versioning, validation, approvals, progressive rollout, and rollback.
4. Structure the sequence **baseline → preflight → canary → post-deploy verification → rollout expansion → ongoing observation**.
5. Use SQL and metrics to verify DB configuration, transactions, connections, WAL, replicas, and query performance.
6. Distinguish "deployed", "config enabled", "SLO met", and "data invariants preserved".
7. Write safe Java startup validations and read-only JDBC smoke checks without mutating production data.
8. Define abort thresholds, rollback/forward-fix plans, and required audit evidence.

This lesson belongs to the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module explores durable persistence in Java: models, schemas, queries/indexes, transactions, isolation, concurrency, connection errors, schema evolution, security, backups, and performance. A persistence configuration change does more than alter speed: it can change **which transactions commit, which data is read, and which failures remain recoverable**.

## 1. A Successful Deployment Does Not Prove a Successful Change

Consider an order service built with Java, HikariCP, and PostgreSQL. The team raises pool size per instance from 10 to 40 to cut connection borrow waits. The pipeline reports:

```text
Build SUCCESS
Deployment SUCCESS
Container READY
GET /health -> HTTP 200
```

None of those prove:

- Every instance actually loaded `maximumPoolSize=40`, with no un-restarted processes running old settings.
- The app connects to the right primary, database, environment, role, and tenant.
- PostgreSQL still has enough connection slots if replicas autoscale upward.
- Connection wait dropped without raising lock contention, I/O, or p99 transaction duration.
- Transaction rollbacks, commits, and retries behave properly when connections drop.
- No unintended side effects hit RPO, replication, or backups.
- Cache/replica read paths do not serve stale data violating contracts.
- Security rules, RLS, and idempotency remain intact.

**Deployment success** only means the controller applied a release artifact. **Change success** requires proving the system runs the **intended configuration** and preserves **correct business behavior**.

### 1.1. Four Layers of Evidence

```text
Intent to change
      |
      v
Version-controlled configuration source
      |
      v
Effective configuration in each instance / session / DB
      |
      v
Observed behavior and data outcomes
```

| Layer | Question | Evidence |
| --- | --- | --- |
| Intent | Why make this change? | Change request, owner, hypothesis, risk scope |
| Desired config | What value is declared in source? | Git revision, deployment manifest, secret version |
| Effective config | What value is the runtime actually using? | Startup metadata, pool settings, `pg_settings`, runtime probes |
| Behavior | Did it improve things while staying correct? | SLIs/SLOs, write counts, query plans, transaction/replication metrics, invariant tests |

A YAML file in Git is merely **intent**—it does not guarantee every pod received the setting. A healthy pod is merely a **signal**—it does not prove business data remained consistent.

## 2. Classifying Configurations and Activation Lifecycles

| Layer | Examples | When changes take effect |
| --- | --- | --- |
| Java code | Retry logic, JPA mappings, SQL queries | When the new code artifact runs |
| Spring Boot | Datasource, HikariCP, transaction properties | Usually on bean/process/pool re-initialization, depending on property |
| Environment / secrets | JDBC URL, DB password, TLS config | After process or connection picks up new values |
| JDBC driver | `connectTimeout`, `socketTimeout`, `ApplicationName` | When new connections are opened with those properties |
| Pool | `maximumPoolSize`, `connectionTimeout`, `maxLifetime` | Via pool API or at startup, depending on implementation |
| PostgreSQL session/transaction | `statement_timeout`, `transaction_isolation`, `search_path` | Via `SET`, `SET LOCAL`, scoped to session or transaction |
| DB instance | `max_connections`, WAL/replication parameters | Some reload dynamically; others require DB restart |
| Schema | Tables, indexes, constraints, RLS policies | When migration/DDL executes and commits |
| Infrastructure | Firewalls, DNS, routing, proxies, autoscaling | Per controller state and propagation |
| Cache / bus | TTLs, key prefixes, topics, ACLs, consumer concurrency | Per client, worker, store, and rollout order |

Distinguish carefully:

- **Build time:** baked into code or artifacts; requires build and redeploy.
- **Startup time:** read on boot; updating env vars does not automatically change running processes.
- **Dynamic:** mutable at runtime via API, requiring verification across all instances.
- **Session/transaction-scoped:** changing session A does not change session B.
- **Reload/restart:** PostgreSQL applies parameters differently; editing config files does nothing until reloaded or restarted.
- **Migration/data state:** schema edits are not simple toggles and may not roll back via code redeploy.

### 2.1. Configuration Drift

```text
Git desired:
  DB_POOL_MAX_SIZE = 20

Pod A -> Hikari max = 20
Pod B -> Hikari max = 10 (not restarted)
Pod C -> Hikari max = 20
Pod D -> crash-loop due to wrong secret

PostgreSQL:
  max_connections = 200
```

An aggregated dashboard can mask drift. Attach non-sensitive metadata such as `app_version`, `config_revision`, `region`, `instance`, and `deployment_id` to separate cohorts—**never attach passwords, tokens, request keys, or PII as labels**.

## 3. Start from Goals and Risks, Not from a New Number

A change record should capture:

```text
CHANGE: PERSIST-042
Owner: Persistence/platform
Scope: order-service production region A
Reason: pool acquisition p99 rising at peak
Old value: pool max 10
Proposed value: pool max 20
Hypothesis: cuts pending waits without saturating DB
Invariants: stock >= 0, one request key yields one outcome,
            no cross-tenant data leak
SLOs: checkout success rate / p95 / p99 remain within budget
Rollout path: staging -> 1 canary -> 25% -> 100%
Abort conditions: errors, latency, saturation, or data anomalies
Rollback: revert to prior image/config revision
Evidence: effective config, metrics, SQL checks, smoke tests
```

Values are illustrative; real limits must derive from approved baselines and SLOs.

### 3.1. Risk Assessment Matrix

| Config change | Expected benefit | Risks to monitor |
| --- | --- | --- |
| Increase Hikari pool | Fewer connection borrow waits | Exceeding `max_connections`, higher lock/I/O contention |
| Lower pool acquisition timeout | Fail fast | More errors under burst, retry storms |
| Raise socket timeout | Tolerates slow network | Holds resources longer, uncertain commit outcomes |
| Lower `statement_timeout` | Kills runaway queries | Aborts valid slow transactions, more `57014` errors |
| Change isolation level | Controls read skew / lost updates | More `40001` retries, altered visibility |
| Relax `synchronous_commit` | Faster commits | Higher risk of losing acknowledged commits on crash |
| Route reads to replica | Offloads primary | Replica lag, read-your-writes violations |
| Increase cache TTL | Cuts DB load | Stale reads and invalidation races |
| Modify RLS / tenant context | Access isolation / performance | Data leaks or broken authorized reads |
| Enable ORM auto-DDL sync | Fewer manual migrations | Surprise DDL/locks, multi-version incompatibility |
| Increase retries | Masks transient blips | Duplicate writes, amplified DB/connection pressure |
| Change backup / replication | Shifts availability / durability | RPO/RTO impact, broken restorability |
| Raise `max_connections` | More concurrent connections | Per-backend RAM overhead; requires restart |

Changes affecting **safety** (data correctness) demand stricter review and testing than cosmetic UI changes.

## 4. Versioned Configuration and Change Permissions

An auditable process requires:

1. A **source of truth** for non-sensitive configs, typically Git or an approved config store.
2. A dedicated secret manager for passwords, tokens, TLS private keys, and encryption keys.
3. Every deployment tagged with code artifact, config revision, schema/migration revision, and timestamp.
4. Clear old/new **diffs** and risk-appropriate reviewers.
5. Role separation across dev, staging, and production; pipelines must not share broad privileged credentials.
6. Zero silent fallbacks from staging/dev to production when environment variables are missing.
7. Auditing and back-porting emergency config changes into the source of truth after incidents.
8. Explicit rollback plans highlighting effects that **cannot be undone** by reverting config.

### 4.1. Spring Boot Example

```yaml
spring:
  datasource:
    url: ${DB_JDBC_URL}
    username: ${DB_USER}
    password: ${DB_PASSWORD}
    hikari:
      pool-name: orders-primary
      maximum-pool-size: ${DB_POOL_MAX:10}
      minimum-idle: ${DB_POOL_MIN_IDLE:2}
      connection-timeout: ${DB_POOL_WAIT_MS:2000}
      validation-timeout: ${DB_VALIDATION_MS:1000}
      max-lifetime: ${DB_MAX_LIFETIME_MS:1800000}
  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
```

This illustrates compatible Spring Boot/HikariCP keys, not universal defaults. Default values serve explanation only; tune them to your workload and framework version.

- `url` must point to the exact intended DB/environment using appropriate TLS.
- `maximum-pool-size` limits **one pool**; multiply across all instances.
- `connection-timeout` bounds waiting **for the pool to grant a connection**, not socket or HTTP timeouts.
- `max-lifetime` must align with proxy/DB/network connection timeouts to avoid sudden dead connections; never hardcode one value for every topology.
- `ddl-auto: validate` checks provider entity mappings, **not replacing schema migrations** and not proving every native SQL query is valid.

**Never commit raw passwords in YAML files.** To verify secret rotation, log non-sensitive version identifiers rather than revealing secret values.

## 5. Sizing Connection Pools with Autoscaling in Mind

A high-level budget check:

```text
Max potential application connections
  = sum(maximumPoolSize of each pool
        × maximum concurrent replica instances)
```

Example:

```text
12 replicas × pool max 10 = 120 potential connections
12 replicas × pool max 40 = 480 potential connections

PostgreSQL max_connections = 300
=> New limit far exceeds database capacity.
```

This represents a **configuration ceiling**, not immediate open connections—Hikari may not open every connection immediately. Yet when autoscaling or rolling deploys spin up extra instances under spike load, the cluster can hit that ceiling abruptly.

Also budget for:

- Other services sharing the database.
- Separate read/write pools and background jobs.
- Admin, migrations, monitoring, replication, and maintenance slots.
- Rolling rollout **surge instances** and overlapping jobs.
- Connection proxies like PgBouncer (distinguish app→proxy from proxy→PostgreSQL).
- Headroom for incident troubleshooting.

### 5.1. Oversized Pools Can Slow the Database Down

A larger pool does not eliminate:

- Missing or poorly chosen SQL indexes.
- ORM N+1 query patterns.
- Long row-lock holds in transactions.
- CPU and I/O saturation.
- WAL flush or synchronous standby latency.
- Requests holding connections across external API calls.

If opening more connections drives more queries onto the same hot row, `pool pending` may drop while `lock wait` and p99 climb. Measure **both the application and DB**, not just pool sizes.

## 6. Separating Timeouts Along the Write Path

```text
HTTP deadline
   |
   +-- Wait for pool to grant connection
   +-- TCP connect / auth (if opening new connection)
   +-- Begin transaction
   +-- Wait for locks
   +-- Execute SQL
   +-- COMMIT and wait for ACK
   +-- Return HTTP response
```

| Timeout | What it bounds | Caveat |
| --- | --- | --- |
| HTTP / gRPC deadline | Caller's total wait | Server may keep executing after caller disconnects |
| Pool acquisition | Borrowing a connection | Not a DB statement timeout |
| TCP connect | Establishing connection | Does not bound queries once connected |
| Socket read | Waiting for DB response | Timing out on `COMMIT` creates an unknown outcome |
| PostgreSQL `lock_timeout` | Waiting for locks | Statement fails; app must handle aborted transaction |
| PostgreSQL `statement_timeout` | Statement runtime | Cancels statement; does not manage request deadline |
| `idle_in_transaction_session_timeout` | Idle session inside open transaction | Server terminates session and rolls back |
| Transaction manager timeout | Framework-managed transaction | Rollback/cancel semantics depend on framework |
| Hikari `maxLifetime` | Pooled connection lifetime | Not a query timeout |

A common mistake is retrying every timeout. `23514` is a data/constraint error and must not be retried. `40001`/`40P01` normally require **retrying the whole transaction**. Lost responses at `COMMIT` must be treated as **unknown outcomes**, checked via idempotency keys and reconciliation rather than blindly re-writing.

### 6.1. Changing Timeouts Can Affect Durability

Shortening socket timeouts makes clients bail out earlier even when the DB already received `COMMIT`. If callers generate a fresh request key per retry, actions can duplicate. Post-deployment gates must therefore inspect **unique business outcomes**, not just HTTP error rates.

Likewise, enabling `idle_in_transaction_session_timeout` catches abandoned transactions—yet if existing code holds transactions across slow external HTTP calls, enabling it exposes that flaw immediately. Inspect `transaction age` before and after applying.

## 7. PostgreSQL: Verifying Effective Parameters

### 7.1. Query Only Needed Configuration Metadata

```sql
SELECT name,
       setting,
       unit,
       context,
       source,
       pending_restart
FROM pg_settings
WHERE name IN (
    'max_connections',
    'statement_timeout',
    'lock_timeout',
    'idle_in_transaction_session_timeout',
    'synchronous_commit',
    'wal_level',
    'archive_mode'
)
ORDER BY name;
```

Columns:

- `setting`: effective value in the current session's view.
- `unit`: measurement unit (verify before comparing timeout numbers).
- `context`: level at which PostgreSQL allows changes.
- `source`: where the current effective value originated.
- `pending_restart`: flag indicating a change awaits server restart.

Never assume `pending_restart = false` on one instance means the **whole cluster** shares identical settings. Primary vs. standbys, role defaults, and individual sessions can diverge.

### 7.2. Verify Using the Application's Actual Session

```sql
SELECT current_database() AS db_name,
       current_user AS db_role,
       current_setting('transaction_isolation') AS isolation,
       current_setting('synchronous_commit') AS sync_commit,
       current_setting('TimeZone') AS timezone,
       pg_backend_pid() AS backend_pid;
```

Run this through the **exact datasource serving the endpoint**, not only a DBA console, to expose role, database, or session-level overrides.

Distinguish:

- `default_transaction_isolation` vs. the current transaction's isolation.
- `synchronous_commit=on` vs. actually having **properly configured synchronous standbys**.
- Session `TimeZone` vs. UTC instants stored in `TIMESTAMPTZ`.
- Values scoped via `SET LOCAL` in one transaction vs. subsequent transactions on the reused connection.

### 7.3. Reloads, Restarts, and Out-of-Band Drift

Some PostgreSQL settings change via session `SET`, some via config reload, and some require restart. Editing `postgresql.conf` or running `ALTER SYSTEM` does not always apply immediately, and `ALTER SYSTEM` can drift away from IaC sources.

When verifying, record **which node, which session, when, which revision, and which value**. Avoid dumping all of `pg_settings` into unrestricted logs; collect only an approved non-sensitive allowlist.

## 8. Observing Connections and Transactions in the DB

### 8.1. Session Distribution

```sql
SELECT application_name,
       state,
       wait_event_type,
       count(*) AS sessions
FROM pg_stat_activity
WHERE datname = current_database()
GROUP BY application_name, state, wait_event_type
ORDER BY sessions DESC;
```

Total connection count alone is insufficient. Watch **active**, **idle**, and **idle in transaction** counts alongside lock/I/O waits.

### 8.2. Long-Running Transactions

```sql
SELECT pid,
       application_name,
       state,
       wait_event_type,
       now() - xact_start AS transaction_age
FROM pg_stat_activity
WHERE datname = current_database()
  AND xact_start IS NOT NULL
ORDER BY xact_start
LIMIT 30;
```

- `xact_start` is when the current transaction started, not when the connection opened.
- `wait_event_type` identifies the wait class, not automatically the root cause.
- Runtime roles may lack visibility into other sessions; use an appropriately privileged monitoring role.
- Never log raw `query` strings indiscriminately, as they may hold sensitive literals.

### 8.3. Commits, Rollbacks, and Deadlocks

```sql
SELECT datname,
       xact_commit,
       xact_rollback,
       deadlocks,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

These are database-wide counters, not per-service metrics. Handle `stats_reset` before computing rates. Rising rollback counts may simply track higher traffic; compare against throughput and business error rates.

### 8.4. Query Plans

After index, query, or ORM changes, validate real query shapes:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, status
FROM orders
WHERE tenant_id = 42
ORDER BY created_at DESC, order_id DESC
LIMIT 20;
```

This assumes matching columns. **`EXPLAIN ANALYZE` executes the SQL**; avoid running it carelessly on DML (`UPDATE`/`DELETE`) in production. Evaluate actual rows, loops, sorts, buffer reads, and timing—not just whether an expected index name appeared.

## 9. Replication, WAL, and Data Protection After Changes

### 9.1. Inspecting Replicas from Primary

```sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication;
```

Never equate **sent WAL**, **written WAL**, **flushed WAL**, and **replayed WAL**. Lag columns may be NULL and do not directly equal "exact seconds lost on immediate failover".

With async replication, primary ACKs commits before standbys confirm receipt. With properly configured synchronous replication, primary waits for standby ACKs per `synchronous_commit` and topology—raising commit latency and blocking writes if required standbys vanish.

**Setting `synchronous_commit=on` alone does not guarantee zero data loss in every disaster.** Verify `synchronous_standby_names`, flush/apply levels, promote/fencing rules, and approved RPO.

### 9.2. WAL Archives and Restorability

```sql
SELECT archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time
FROM pg_stat_archiver;
```

A healthy archiver is a signal, **not a substitute for restore drills**: you still need valid base backups, continuous WAL, access permissions, decryption keys, and proven recovery to target.

If a config change weakened durability, reverting the setting **does not bring back already-lost commits**. That is an RPO policy change, not a simple latency tweak.

## 10. Java 17: Startup Configuration Validation

Catch misconfigurations at startup instead of failing in production. Example using a Java record:

```java
import java.time.Duration;

public record PersistenceSettings(
        int maxReplicas,
        int maxPoolPerReplica,
        int appConnectionBudget,
        Duration poolWait,
        Duration requestDeadline) {

    public PersistenceSettings {
        if (maxReplicas <= 0 || maxPoolPerReplica <= 0
                || appConnectionBudget <= 0) {
            throw new IllegalArgumentException(
                    "Connection capacity configuration must be positive");
        }
        if (poolWait == null || requestDeadline == null
                || poolWait.isZero() || poolWait.isNegative()
                || requestDeadline.isZero()
                || requestDeadline.isNegative()) {
            throw new IllegalArgumentException(
                    "Timeouts must be positive");
        }
        if (poolWait.compareTo(requestDeadline) >= 0) {
            throw new IllegalArgumentException(
                    "Pool wait must leave time for SQL and response");
        }

        long potential = (long) maxReplicas * maxPoolPerReplica;
        if (potential > appConnectionBudget) {
            throw new IllegalArgumentException(
                    "Potential pool capacity exceeds approved DB budget");
        }
    }
}
```

This guards **capacity assumptions**:

- `maxReplicas` must account for autoscaling max and rollout surges, not just current pod count.
- `appConnectionBudget` must exclude slots reserved for other services, admin, monitoring, and headroom.
- Sum across all datasources/pools if the application defines multiple.
- Validate socket, statement, and transaction timeouts and retry budgets beyond this single check.
- Never put passwords/tokens in the record or log it whole if sensitive data could appear.

Services should **fail closed** when mandatory credentials or DB endpoints are missing—never fall back to production if a dev profile lacks configuration.

### 10.1. Readiness and Liveness

- **Liveness:** Is the process alive or deadlocked requiring restart? Do not let transient DB outages trigger crash-restart loops that hammer the DB further.
- **Readiness:** Is the instance fit to serve contract traffic? Fail readiness if mandatory DB schemas are incompatible.
- **Startup:** Avoid killing instances prematurely during legitimate startup/warmup.

`SELECT 1` proves only that a trivial query ran right then; it does not prove writes commit, migrations match, RLS works, or replicas are fresh.

## 11. Safe Read-Only JDBC Smoke Checks

Post-deployment verification should start on a **read-only** path through the service's real datasource:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DatabaseSmokeCheck {
    public static void verify(DataSource dataSource)
            throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement readOnly =
                             connection.prepareStatement(
                                     "SET TRANSACTION READ ONLY")) {
                    readOnly.execute();
                }

                try (PreparedStatement statement =
                             connection.prepareStatement("""
                                SELECT current_database(),
                                       current_user,
                                       current_setting('transaction_isolation')
                                """);
                     ResultSet rows = statement.executeQuery()) {
                    if (!rows.next()) {
                        throw new SQLException(
                                "Database did not return metadata");
                    }
                    if (rows.getString(1) == null
                            || rows.getString(2) == null) {
                        throw new SQLException(
                                "Database identity missing");
                    }
                }

                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
```

This verifies identity and metadata, **not write paths**. In real deployments:

- Compare `current_database()` and `current_user` against an environment-specific allowlist.
- Never log credentials or customer data.
- Verify schema revision and core read paths through the actual app role.
- When Spring manages transactions, avoid conflicting manual JDBC transactions inside the same flow.

For **write-path** smoke checks, use staging or an approved synthetic tenant: pass a dedicated idempotency key, verify commit on a fresh connection, and clean up without triggering real side effects. Never insert fake customer orders, payments, or stock changes in production just to test.

## 12. Gated Deployment Sequence

### 12.1. Pre-Deployment Phase

1. Document purpose, expected outcomes, owner, and service/region/tenant scope.
2. Capture SLO baselines: read/write/commit p95/p99, error rates, pool waits, connections/locks/I/O, and business success.
3. Assess risks to transactions, isolation, durability/RPO, RLS, and schemas.
4. Review config diffs, precedence rules, activation method (restart/reload/session), and units.
5. Check connection budgets at peak autoscaling and rollout surge.
6. Run integration, concurrency, and fault tests in staging; verify code/schema compatibility.
7. Confirm backup/WAL/restore health for high-risk changes.
8. Prepare conditional rollback or forward-fix plans and runbooks.
9. Define canary scope, bake time, and **concrete abort thresholds**.
10. Verify production deployment privileges, secret handling, and audit logging.

### 12.2. Canary and Progressive Rollout

```text
100% instances on revision R1
            |
            v
Deploy 1 canary on revision R2
            |
   +--------+---------+
   |                  |
Effective OK?       FAIL -> PAUSE/ROLLBACK
   |
Smoke & invariants OK?
   |
SLOs vs. baseline/control OK?
   |
25% -> 50% -> 100%
  (gated at each step)
```

Not every DB change can canary per pod: instance-level settings, DB restarts, and replication topology changes affect the whole cluster. Validate those in shadow/lab setups, standbys, or structured maintenance windows.

Canaries must see representative workload. A nightly batch job is not verified simply because a 10-minute daytime canary saw zero errors.

### 12.3. After Every Rollout Step

- Verify version and effective config on **each instance cohort**.
- Verify DB role, environment, schema revision, and session isolation/timeouts.
- Watch p95/p99, error classes, pool active/idle/pending, lock waits, and transaction age.
- Compare query counts, plans, and DB CPU/I/O/WAL against baseline.
- Verify read/write correctness: idempotency, inventory invariants, tenant isolation, and commit outcomes.
- Check replica lag and archiver status if durability or read routing changed.
- Decide **PROMOTE**, **PAUSE**, or **ROLLBACK** per defined gates.
- Archive evidence and continue monitoring through meaningful peak and batch cycles.

A "green" dashboard never substitutes for **verified data correctness**.

## 13. Metrics to Collect and How to Read Them

### 13.1. Java / JDBC Application

| Signal | Meaning |
| --- | --- |
| Error/success rate by endpoint and revision | Are new errors concentrated on the canary? |
| p50/p95/p99 API and commit latency | Did tail latency jump even if the mean fell? |
| Pool active, idle, pending, max | Signs of saturation, queueing, or leaks? |
| Connection acquire time | Did the pool change achieve its goal? |
| Queries per request | Did N+1 queries or new query paths appear? |
| Transaction duration / rollbacks | Are transactions running longer or aborting? |
| SQLSTATE classes `08`, `23`, `40`, `57` | Connectivity, constraints, concurrency, cancellations |
| Retry attempts and unknown `COMMIT`s | Retry storms or duplicate-write risks? |
| Idempotency conflicts and duplicate side effects | Write-path safety |
| Read-after-write mismatches | Cache or replica consistency regressions |
| Tenant auth / RLS failures | Wrong scope, role, or leaked session context |

### 13.2. PostgreSQL / Infrastructure

- Sessions by state, backend wait events, locks, and deadlocks.
- Query duration, buffer reads/hits, sort spills, and I/O latency.
- WAL generation/flush/archive rates; replication send/write/flush/replay.
- CPU, memory, disk space, and network errors.
- Long transactions, idle-in-transaction, autovacuum, and DDL locks.
- Failovers, switchovers, and timeline/leader changes in HA setups.

Never compare aggregate numbers across different traffic periods and infer causality. Compare the canary cohort against a concurrent control cohort segmented by operation and region.

### 13.3. Protecting Telemetry

Never put `request_key`, user IDs, emails, raw SQL with literals, or secrets into high-cardinality metric labels. Use low-churn dimensions: service, region, environment, revision, operation type. Detailed traces/logs require access control, retention, redaction, and appropriate sampling.

High cache hit ratios can coexist with stale data; HTTP 200 can mean accepted rather than committed. **Metrics must reflect real business contracts.**

## 14. End-to-End Example: Changing Pool Settings to Fix Latency

Assumptions:

- 12 replicas of `order-service`.
- Old pool max 10; new pool max 20.
- Connection acquire p99 is ~900 ms.
- Team also wants to cut `connectionTimeout` from 2,000 ms to 1,000 ms.
- Goal: lower wait without raising checkout errors or latency.

### 14.1. Preflight

```text
Connection ceiling before = 12 × 10 = 120
Connection ceiling after  = 12 × 20 = 240

Check:
  DB connection budget after subtracting headroom
  secondary pools, migrations, monitoring, autoscaling surge
  Are SQL/locks/I/O the true root cause?
  Do transactions hold connections across external calls?
  Could shorter timeouts/retries cause unknown COMMITs and duplicates?
```

### 14.2. Expectations at Canary

```text
Connection wait p95/p99: drops meaningfully
Pool pending: does not grow
DB lock waits: stay within threshold
SQLSTATE 08xxx / 40xxx: no abnormal spike
Checkout p99: within SLO
Duplicate request effects: zero increase
DB sessions: within budget
Replication/backups: unharmed
```

If pool pending drops while DB lock waits and checkout p99 rise, **pause or roll back** even though pool metrics look cleaner. You may need SQL tuning, shorter transactions, or concurrency throttling rather than more connections.

### 14.3. Post-Rollout Sign-Off

Close the change record only after all instances run the target revision, gates pass, smoke checks confirm zero invariant violations, and full load cycles have been observed. If nightly batches or rare paths haven't run yet, document **residual risks and next verification time** rather than claiming complete coverage.

## 15. Rollback Does Not Always Restore Affected Data

| Change | Is reverting old config enough? | Additional requirements |
| --- | --- | --- |
| Pool size | Usually yes | Verify pools actually apply old limit and DB clears saturation |
| Statement timeout | Usually yes | Already-aborted in-flight queries/transactions still need handling |
| Isolation level | Does not undo committed transactions | Check correctness and concurrency anomalies |
| Read routing to replica | Does not clear stale caches | Reconcile read-your-writes, cache invalidation, versions |
| Weakening `synchronous_commit` | **Does not** recreate lost commits | Assess RPO, reconcile, verify restore evidence |
| Schema `DROP COLUMN` | **Does not** restore dropped columns/data | Forward migration or controlled restore |
| Broken RLS policy | Does not recall leaked data | Security incident response and audit |
| Key rotation | May need overlap transition window | Ensure right keys, certs, permissions, and re-encryption |
| Failover / primary promotion | Switching hostname back isn't enough | Fencing, WAL timeline checks, rejoin/rebuild |

**Code rollback ≠ config rollback ≠ schema rollback ≠ data rollback.** Committed transactions and emitted external events do not rewind automatically when you redeploy an older image.

For schemas shared across rolling application versions, follow **expand–contract**. Drop old columns or tables only after no code/consumer depends on them, the rollback window has closed, and data is verified.

## 16. Security and Tenant Isolation During Config Changes

A deployment can pass every performance chart while breaking security. Verify:

1. **Environments:** staging never connects to or emits events into production outside strict exceptions.
2. **Identity:** app uses least-privilege DB roles—never superuser or `BYPASSRLS`.
3. **Tenant scope:** tenant ID comes from authenticated/authorized context; SQL, JOINs, cache keys, and events all enforce scope.
4. **Pool reuse:** transaction-local tenant settings reset on commit/rollback so request B never inherits request A's tenant.
5. **TLS:** never disable server certificate verification as a quick fix for connection errors.
6. **Secrets:** secret versions roll out cleanly without logging passwords, tokens, or private keys.
7. **Auditing:** RLS, role, and credential changes track owner, timestamp, change ID, and reviewer.

### 16.1. Rotating Passwords Is More Than Updating One Variable

A safe rotation sequence:

```text
Create new credential with least privilege
     |
Deploy canary using new secret version
     |
Verify new connections, TLS, and role behavior
     |
Roll out across all services and workers
     |
Wait for / drain old connections per policy
     |
Revoke old credential
     |
Audit and confirm zero clients still use old secret
```

Never revoke the old credential the instant the secret manager updates while live processes or pools still hold old connections; equally, never leave dual credentials active past the approved rotation window.

## 17. Risk-Based Post-Deployment Testing

### 17.1. Read-Only Smoke Checks

Using the real runtime datasource/role, verify:

- Connection reaches the right database and environment.
- Schema migration revision matches expected state.
- Minimal read queries succeed within deadlines.
- Session isolation and timeouts match configuration.
- Access to authorized aggregate/fixture data works.

A passing `SELECT 1` **does not prove** writes, transactions, or RLS work properly.

### 17.2. Write-Path Smoke Checks

In staging or an approved synthetic tenant:

1. Generate a dedicated test idempotency key.
2. Execute one synthetic write through a real transaction respecting all constraints.
3. Open a fresh connection to confirm commit persistence.
4. Retry with the same key and verify no duplicate write occurs.
5. Test rollback via approved failure injection if applicable.
6. Clean up fixtures and reconcile outbox/events with zero real external side effects.

Never insert fake customer orders, payments, or inventory mutations in live production customer data just to test.

### 17.3. Concurrency and Fault Tests

High-risk scenarios to cover in staging/labs:

- Concurrent requests competing for inventory → stock never goes negative.
- Retry after lost `COMMIT` ACK → zero duplicate orders or charges.
- Deadlock or `40001` → bounded full-transaction rollback and retry.
- Pool exhausted → graceful failure without retry storms.
- Replica lag → read-your-writes endpoints do not read stale state.
- Pooled connection reuse across tenants → zero cross-tenant leakage.
- Failover → zero split-brain; RPO matches fault model.

Destructive DB kills and network cuts belong in authorized labs/staging, never run unapproved on production.

## 18. Decision Gates: Promote, Pause, or Roll Back?

| Gate | Promote when | Pause / roll back when |
| --- | --- | --- |
| Effective config | Canary and rollout cohorts run intended revision | Config drift or wrong DB target |
| Error rate | Within defined SLO threshold | Pool, SQL, or HTTP errors spike past threshold |
| Latency | Operation p95/p99 stays within budget | Tail latency climbs significantly |
| Pool / DB capacity | Within connection, CPU, and lock budgets | Saturation or stuck transactions appear |
| Data correctness | Constraint, idempotency, and tenant tests pass | Duplicates, negative stock, or cross-tenant leaks |
| Recoverability | WAL, backups, and replication stay on target | Commit durability degrades |
| Schema | Code and schema align cleanly | Missing columns or uncontrolled DDL locks |
| Security | Roles, TLS, RLS, and secret scopes are valid | Over-privileged roles or data exposure |

Quantify thresholds and assign decision owners before deployment. If monitoring breaks, samples are too sparse, or the canary sees unrepresentative traffic, **never treat silence as success**—pause and investigate until evidence suffices.

An overall SLO average can hide a broken enterprise tenant or critical endpoint. Slice metrics by service version, operation, region, and tenant cohort where appropriate.

## 19. Runbook When a Change Fails Its Gate

```text
Gate breached
      |
      v
HALT rollout, keep blast radius small
      |
      v
Save config revision, timestamp, and evidence
      |
      v
Risk of wrong, leaked, or lost data?
    /                          \
  Yes                           No
   |                             |
   v                             v
Block unsafe writes,          Roll back config/code
reconcile, run incident       per plan
   |                             |
   +--------------+--------------+
                  |
                  v
       Verify new effective state
                  |
                  v
       Smoke + metrics + data invariants
                  |
                  v
       Record conclusion and lessons
```

If tenant data leaked or commits were lost due to replication settings, rollback **is not enough** to close the incident. Investigate full scope, audit access, reconcile records, and execute recovery runbooks.

### 19.1. Post-Change Evidence Package

A post-deployment report should capture:

- Change ID, owner, reviewer, deployment timestamps, and final decision.
- Artifact/code revision, config revision, and non-sensitive secret version ID.
- Scope: instances, regions, databases, roles, and migration versions.
- Timestamped desired vs. effective configuration comparison.
- Baseline vs. post-change SLIs/SLOs under comparable workloads.
- Relevant SQL/DB metrics and WAL/replica/backup status where impacted.
- Smoke and data-integrity test results, explicitly noting untested areas.
- Promote/pause/rollback actions and resulting system state.
- Residual risks, follow-up action items, and owners.

Never include passwords, SQL with PII, tokens, or raw request payloads in shared reports.

## 20. Common Misconceptions

**"The YAML PR merged, so production uses the new value."** Un-restarted processes or session overrides may still run old settings.

**"Pod is Ready, so persistence is healthy."** Health probes do not prove transactions, RLS, data accuracy, or durability.

**"Enlarging Hikari pool always boosts throughput."** The DB may be bottlenecked on locks, CPU, I/O, or query plans.

**"`max_connections` can scale indefinitely."** Every backend consumes RAM/resources and faces operational limits.

**"Pool timeout bounds the whole query."** Pool, connect, socket, statement, lock, and transaction timeouts guard different layers.

**"`SQLException` on `COMMIT` proves rollback."** Dropped ACKs yield unknown outcomes requiring idempotency and reconciliation.

**"Querying `pg_settings` in one session shows the whole cluster."** Nodes, roles, and sessions can differ.

**"Near-zero replication lag guarantees RPO=0."** Verify WAL durability, promoted standbys, and exact fault models.

**"`EXPLAIN ANALYZE` is harmless on any SQL."** It executes the statement, including DML mutations.

**"Green canary for 5 minutes proves nightly batches are safe."** No workload means no evidence.

**"Rolling back code reverts data too."** Schemas, committed rows, events, and external side effects follow independent lifecycles.

**"RLS is enabled, so tenant context doesn't need checking."** Wrong roles, sessions, or pooled connection reuse still leak data.

**"HTTP 200 and high cache hit rate mean fresh data."** Caches may be stale; 200 may only mean accepted.

**"Only check CPU and latency post-deploy."** Verify business invariants, permissions, transactions, and recoverability too.

## 21. Applied Exercises

**Exercise 1 — Desired vs. effective.** Git sets `pool=20`, yet Pod A runs `20`, Pod B runs `10`, and Pod C crash-loops. Propose how to inspect every instance and decide whether to promote.

**Exercise 2 — Connection budget.** A cluster autoscales up to 18 instances, each with a read pool of 12 and write pool of 8. Compute the total connection ceiling, propose headroom for a chosen DB limit, and account for rolling deploy surges.

**Exercise 3 — Timeouts.** HTTP deadline is 3s, pool wait 2.5s, statement timeout 5s, and socket timeout 30s. Explain why callers time out before the DB finishes and specify retry/unknown-`COMMIT` controls.

**Exercise 4 — PostgreSQL config.** On a lab PostgreSQL, alter `statement_timeout` in session A and open session B; use `pg_settings` and `current_setting` to explain why the two connections differ.

**Exercise 5 — Pool canary.** Raising pool size cuts pending by 80%, yet lock waits and checkout p99 rise. Decide pause/rollback/promote and list diagnostic queries.

**Exercise 6 — Durability.** Changing `synchronous_commit` improves latency while weakening primary-loss protection. Define RPO review gates, WAL/replica metrics, and fault-injection tests.

**Exercise 7 — Secret rotation.** Design a PostgreSQL password rotation across 20 instances, pooled connections, and a rollback window. How do you prove instances picked up the new credential without logging passwords?

**Exercise 8 — RLS.** Post-deploy, tenant B gets empty lists while tenant A works normally. Inspect transaction-local settings, roles, pools, RLS policies, and authorization without disabling RLS.

**Exercise 9 — Migration.** New code reads column `shipping_note` while old code writes `delivery_note`. Use expand–contract to design a zero-downtime rolling deploy and mark the point of no safe code rollback.

**Exercise 10 — Runbook.** Draft a change record for lowering `lock_timeout`, covering goal, baseline, expected SQLSTATE, canary, abort rules, effective config check, and post-deploy verification.

**Exercise 11 — Data incident.** A misconfiguration caused writes into the wrong tenant for 5 minutes with zero rise in HTTP error rate. Outline containment, reconciliation, recovery, and audit steps.

**Exercise 12 — Evidence.** Design a post-deployment report covering desired/effective config, artifact/schema versions, metrics, test outputs, RPO/backup status, and final sign-off; flag fields requiring redaction.

## Key Takeaways

**Managing persistence configuration means managing system-wide behavior, not merely editing a file.** Desired settings diverge from effective runtime settings due to restarts, session overrides, secrets, drift, or uneven rollouts. Tuning pools, timeouts, isolation, replicas, caches, schemas, or RLS impacts speed, data correctness, and recoverability alike.

Reliable changes follow **clear goals, baselines, risk analysis, progressive rollout, effective-state verification, invariant checks, and explicit abort gates**. Afterward, archive evidence across versions, configs, SQL/metrics, SLOs, security, and RPO; roll back where safe, or forward-fix and reconcile when data already changed. Declare completion only when **real runtime behavior and business commitments are verified**, not merely when the deployment pipeline turns green.
