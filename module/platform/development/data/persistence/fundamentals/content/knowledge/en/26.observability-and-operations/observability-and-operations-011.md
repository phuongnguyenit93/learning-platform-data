# Testing Recoverability Through Recovery Drills

A database with replicas, daily backups, and documented recovery steps **is not guaranteed to recover within business time limits**. During a real outage, teams may discover that backups lack required WAL segments, restore accounts lost permissions, Java connection pools keep hitting the old endpoint, or outbox workers replay already-processed events. These gaps only surface when you **run the recovery process end-to-end**, measure timings, and verify the resulting data.

A **recovery drill** is a planned exercise simulating a specific failure, executing defined response and recovery steps, and collecting concrete evidence of returning the service safely to operation. Drills can start as paper *tabletop* walkthroughs, progress to isolated backup restores and test primary–replica failovers, and—once risk controls mature—include scoped *game days*.

Within the **Observability and Operations** chapter of **DATA_PERSISTENCE_FUNDAMENTALS**, this lesson ties transactions, indexes, durability, connection errors, schema migrations, backups, security, and performance to real Java operational resilience. The goal is never checking a box labeled "drilled", but answering with evidence: **What was lost? How long did recovery take? Is the data right? Can we resume accepting transactions without duplicate side effects?**

## 1. How Automated Tests, Monitoring, and Drills Differ

Three complementary practices:

| Activity | Typical scope | What it proves | What it leaves unproven |
| --- | --- | --- | --- |
| **Integration / fault-injection tests** | Single transaction, JVM, connection, or test DB container | Rollback, retry, SQLSTATE, and idempotency logic for specific scenarios | Full runbooks, operator actions, restore permissions, cross-service dependencies |
| **Monitoring / alerting** | Live production system | Current metrics, lag, error rates, and latency | Whether backups can actually restore or services can actually recover |
| **Recovery drills** | People, processes, infrastructure, database, APIs, and dependencies | Detection, decision-making, restoration, reconciliation, and communication | Absolute guarantee future incidents match the exact simulated scenario |

A JUnit test mocking an SQL error helps verify code, yet cannot reveal who holds backup vault permissions at 03:00. Likewise, an app returning HTTP 200 after a restart does not prove the outbox won't double-charge customers. Drills integrate **infrastructure, data, application, and people** into one repeatable workflow.

### Distinct Drill Types

1. **Tabletop:** the team walks through a scenario and runbook on paper, verifying roles, escalation, approval permissions, and dependencies with zero system disruption.
2. **Restore drill:** restore a real backup into an isolated DB, verifying schemas, data, roles, decryption keys, WAL, and Java app connectivity.
3. **Failover drill:** shift write leadership to another node in a test cluster, checking fencing, client reconnects, pools, replication lag, and ACKed writes.
4. **Dependency outage drill:** simulate slow or broken brokers, DNS, secret managers, or DB networks; verify backoff, timeouts, and source-of-truth handling.
5. **Game day:** cross-functional teams execute a coordinated scenario measuring time-to-detect and time-to-recover in staging or a **strictly approved** production slice.

You never need to start with massive disruptive exercises. Progressing from isolated labs toward realistic workloads catches flaws safely before touching critical services.

## 2. Lock Down Recoverability Objectives Before Running

"We have backups and high availability" is too vague. Define **essential services, failure classes, RPO, RTO, invariants, and blast-radius limits** upfront.

| Objective | Operational meaning | How to verify |
| --- | --- | --- |
| **RPO** (*Recovery Point Objective*) | Maximum confirmed data allowed to be lost in an incident | Compare ACKed operation IDs/commit markers against recovered data; inspect WAL/replicas |
| **RTO** (*Recovery Time Objective*) | Target time until essential business service operates again | Measure from fault trigger until critical APIs and workflows pass acceptance criteria |
| **Data integrity** | No half-finished transactions look committed; invariants hold | Run SQL checks on constraints, receipts, ledgers, outboxes, and probe transactions |
| **Recoverable write path** | App can safely accept new writes post-failover/restore | Send idempotent probe writes on lab DB and verify commits |
| **Dependency recovery** | Pools, brokers, secrets, workers, and migrations align after recovery | Observe fresh connections, worker backlogs, and schema versions |
| **Operational repeatability** | Authorized on-call engineers can follow runbooks with audit trails | Rotate drill operators/shifts; time decisions and execution |

**RPO is an objective, not an observed guarantee.** One failover losing zero transactions does not prove async replication always achieves RPO = 0. Under async primary–replica topologies, primary-ACKed writes may not yet have reached the replica. State durability policies and failure limits honestly before promising guarantees.

**RTO does not end when the DB opens its TCP port.** If PostgreSQL boots in 90 seconds yet the Java API takes 5 minutes to fetch secrets, validate migrations, and pass business transactions, service RTO is closer to 5 minutes. Record **time to detect (TTD), decision time, DB recovery, app recovery, and verification** separately to spot bottlenecks.

### Example Pass Criteria — Illustrative Numbers Only

```text
Scenario: primary PostgreSQL unreachable, fail over to standby
Scope: test cluster with synthetic data, isolated from real payments/email

PASS criteria:
  - single new leader elected, old primary fenced
  - essential GET/POST APIs pass within 5-minute RTO target
  - any lost commits stay within approved RPO target
  - zero double charges, duplicate bookings, or ledger violations
  - connection pools open fresh connections to the new leader
  - outbox resumes publishing while consumers deduplicate safely
  - all alerts and timestamps carry monitoring evidence
```

Do not treat example numbers as universal standards. Payment platforms and reporting tools carry vastly different requirements and budgets. Set pass criteria **before the drill**, never tuning thresholds afterward just to report a pass.

## 3. Define System Boundaries and "Recoverable Points"

A Java service relies on more than one database:

```text
Client / API gateway
          |
          v
 Java service + connection pool ------> Secret / identity provider
          |
          v
  DB primary <---- replication ---- DB standby
     |                                 |
     +-- WAL/archive --> Backup store -+
     |
     +-- orders + transactional outbox
                     |
                     v
                 Publisher ---> Broker ---> Consumer / payment ledger
                                             |
                                             v
                                        External side effect
```

For every component, determine:

- **Source of truth:** Which data does this DB own vs. brokers, object stores, or external services?
- **Failure domains:** Process crash, host failure, network partition, region outage, or logical deletion?
- **Recovery mechanism:** WAL crash recovery, replica failover, backup + PITR, projection rebuilds, event replay, or business compensation?
- **Post-recovery consistency:** Do systems recover to the exact same point? If not, which IDs reconcile them?
- **Safety stops:** When must writers, schedulers, or workers halt to stop propagating bad state?

**Replication does not replace backups:** an accidental `DELETE` or destructive schema migration replicates immediately to standbys. Conversely, old backups do not beat replicas on fresh RPO. Rehearse **both infrastructure and logical-corruption scenarios** where risk warrants.

## 4. Preparing the Drill: Safety Guards and Clear Roles

Before touching systems, draft an **exercise charter** defining scope, owners, and stop conditions.

| Element | Pre-drill questions |
| --- | --- |
| **Environment** | Isolated test/staging, or an explicitly approved production scope? |
| **Data** | Purely synthetic/anonymized data; can fixtures be cleaned and reset? |
| **Access** | Who executes failovers, restores, DNS flips, credential locks, and traffic reopening? |
| **Blast radius** | Bounded by tenant, shard, region, and instance count to contain impact? |
| **Dependency isolation** | Are real email, payment, broker, and cron targets disabled or sandboxed? |
| **Stop conditions** | Who can abort if errors spike, data drifts, comms fail, or disk fills? |
| **Fallback** | Can original workload resume cleanly or the test lab rebuild from known baselines? |
| **Evidence** | Where are logs, metrics, traces, timestamps, and test IDs stored, and who has access? |

Assign clear roles: **Incident Commander** coordinates and decides stops; **Database Operator** handles DB/failover/restore; **Application Operator** manages pools, retries, workers, and routing; **Observer** records timestamps and validates checks; **Business Owner** confirms domain rules. Small teams may combine hats, but authority and responsibilities must remain explicit.

**Never execute destructive commands on production merely as a learning exercise.** Terminating backends, promoting standbys, deleting volumes, revoking credentials, or severing networks belong only in approved environments with verified resource IDs and fallback plans.

### Test Databases Must Be Realistic

An empty database proves only that the engine boots. Seed realistic relational datasets and **stable operation markers**:

- Orders across lifecycle states, line items, inventory, ledgers, and concurrent update contention.
- Outbox rows waiting to publish, already sent, and pending retry, plus consumer inbox/deduplication tables.
- Dataset volume large enough that restore, WAL replay, index rebuilds, and cache warmup take meaningful time.
- A manifest of commands that received **commit ACK**, stored **independently** from the faulted DB to measure real loss.
- An intentionally uncommitted in-flight transaction during fault injection to confirm crash recovery never commits partial work.

Never build test fixtures by copying raw production customer PII, passwords, or payment details. Match production scale and skew while keeping data safe.

## 5. Drills by Progression Level

### 5.1. Tabletop: Catch Gaps Before Touching Systems

A facilitator poses a scenario: "At 02:15, primary stops responding, the replica is lagging, and last night's backup flagged WAL archive errors." The team walks through:

1. Who gets paged first, and how do they tell a dead DB from an exhausted connection pool?
2. How do they prove the primary stopped writing, and how does **fencing** prevent split-brain?
3. If the replica lacks WAL, what is the estimated RPO, and is promotion permitted?
4. If restore is required, where are backups, encryption keys, vault access, and docs stored?
5. How do Java apps switch endpoints—do pools drain or recreate automatically?
6. When is it safe to re-enable outbox relays, schedulers, and external integrations?
7. Who holds authority to declare business recovery and notify customers?

Tabletops do not prove technical recovery works, yet they uncover **missing permissions, stale runbooks, unclear ownership, broken contacts, and false assumptions** with zero downtime.

### 5.2. Restore Drill: Use Real Backups, Not Just File Checks

Workflow in an **isolated restore lab**:

1. Pick an **actual retained backup** from the live retention repository, not a fresh one-off dump made just for the test.
2. Confirm logical vs. physical type, DB version, schema version, roles, extensions, tablespaces, encryption keys, and required WAL.
3. Provision an independent target DB isolated from production email, brokers, and payment gateways.
4. Restore using approved DB tooling; for PITR, specify the target and ensure complete WAL coverage.
5. Validate manifests/checksums per tool capabilities, then **boot the DB** and inspect objects and business queries.
6. Run smoke checks from the matching Java app version, verifying reads and writes **exclusively against a dedicated lab probe table**.
7. Reconcile committed IDs up to the backup point alongside outbox, ledgers, and external records; explain any gaps.
8. Time every phase: backup fetch, decryption, restore, WAL replay, secret setup, migrations, and API readiness.

**What this proves:** that backup can boot an isolated environment and serve application logic. **What it does not prove:** that every backup is intact, or that production will recover identically if data size, load, or infrastructure differs sharply.

### 5.3. Failover Drill: Test Leaders, Routers, and Clients

On a test primary–replica cluster, write marker transactions and record ACKs; then simulate primary loss via test-cluster mechanisms.

```text
T0: verify current primary and replay position
T1: write markers E1...En, store ACKs independently
T2: inject primary outage in TEST cluster
T3: detect outage, fence old leader against writes
T4: elect/promote new leader, update proxy/endpoint
T5: Java pools establish fresh connections, API resumes
T6: compare ACKed markers with recovered DB, measure RPO/RTO
T7: verify outbox, workers, and invariants
```

Under async replication, some ACKed markers may be missing. Record this against your **designed RPO commitment**, rather than blindly labeling expected async behavior a bug—unless the system promised zero data loss, in which case losing any ACKed marker is a **FAIL**.

When the old primary returns, verify it **cannot accept writes**. Failover drills checking only "API responds again" while skipping split-brain checks miss severe divergence risks.

### 5.4. Dependency Outages: Testing Partial Recovery

Additional sandbox failure modes to rehearse:

| Simulated fault | What to observe | Safe conclusion |
| --- | --- | --- |
| DB disconnect mid-request | Pool/driver timeouts, retries, unknown transaction results | Reconnect; reconcile request IDs before retrying side effects |
| Broker refuses publishes | Outbox pending rises, worker backoff, DB transactions stay short | Broker recovers; retry with same event ID and consumer dedupe |
| Lagging replica | Stale reads, read-your-writes checks, lag alerts | Route freshness-critical reads to primary when needed |
| Transient secret manager failure | Startup/readiness, credential cache, new connection failures | Restore secret source or fallback version per policy |
| WAL archive failure | Archive backlog, PITR/RPO warnings | Restore archiving, verify WAL chain and disk |
| Connection pool exhaustion | Pool pending/acquire times, API p99, timeouts | Release connections, shed load, fix transaction boundaries |
| Conflicting DDL migration | Lock waits, schema readiness, rollback runbook | Abort/fix migration, verify schema version before opening traffic |

Test **one primary fault per drill**, noting secondary effects. Breaking DB, broker, DNS, and secret managers simultaneously makes it impossible to isolate root causes or prove specific recovery mechanisms.

## 6. Measuring RPO with ACKed Transaction Evidence

Checking `COUNT(*)` before and after a fault is insufficient: one ID can vanish while another inserts, keeping total counts identical. Verify durability using unique markers:

```sql
-- Create ONLY in drill databases, never as a real business table.
CREATE TABLE drill_commit_markers (
    marker_id UUID PRIMARY KEY,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    note VARCHAR(80) NOT NULL
);
```

Before fault injection, the load generator inserts markers transactionally and logs **ACKED** in an external manifest only after `commit()` returns cleanly:

```text
Run manifest (stored outside the faulted database):
  run_id = recovery-drill-007
  marker A: COMMIT_ACKED at 10:00:00.100
  marker B: COMMIT_ACKED at 10:00:00.310
  marker C: SENT, COMMIT_RESULT_UNKNOWN
  marker D: COMMIT_ACKED at 10:00:00.820
  fault injected at 10:00:01.000
```

After failover or restore, query which markers survived:

```sql
SELECT marker_id, created_at
FROM drill_commit_markers
WHERE marker_id IN (
    '00000000-0000-4000-8000-00000000000a',
    '00000000-0000-4000-8000-00000000000b',
    '00000000-0000-4000-8000-00000000000d'
);
```

These UUIDs are **illustrative**, not real run output. For large marker sets, store the manifest in a **separate system** and run set diffs instead of stuffing millions of UUIDs into one `IN` clause.

Rules:

- Record a marker as **ACKED** only after receiving a valid commit acknowledgment. Markers failing during commit are **unknown**—never assume committed or rolled back.
- Probe markers do not substitute for business transactions; when testing real business durability, attach **operation IDs/receipts** inside the actual business transactions.
- For PITR targeting an earlier timestamp, ACKed writes after the target are intentionally excluded; report clearly which transactions sit outside the chosen recovery point.
- Time gaps between fault injection and latest recovered commit timestamp are approximate due to clock skew, uneven traffic, and backup targets. **ID set diffs** provide far stronger transaction-level proof.

## 7. Java/JDBC Verification After DB Recovery

Once the DB reports healthy, Java code must prove the **persistence path genuinely works**: borrowing a pooled connection, querying expected tables, reading within a consistent snapshot, and releasing cleanly. `SELECT 1` never verifies migrations, table privileges, indexes, or recovered rows.

This Java 17+ example connects `DataSource` to the **restored lab database**, assuming lab tables `drill_commit_markers`, `outbox_events(event_id, order_id, status)`, and `orders(order_id, status)` exist from schema migrations:

```java
import javax.sql.DataSource;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;

public final class RecoverySmokeCheck {
    public record Report(
            boolean ackedMarkerFound,
            long orphanOutboxRows,
            long pendingOutboxRows) {
        public boolean dataChecksPass() {
            return ackedMarkerFound && orphanOutboxRows == 0;
        }
    }

    private final DataSource dataSource;

    public RecoverySmokeCheck(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public Report verify(UUID ackedMarkerId) throws SQLException {
        try (Connection c = dataSource.getConnection()) {
            c.setReadOnly(true);
            c.setTransactionIsolation(
                    Connection.TRANSACTION_REPEATABLE_READ);
            c.setAutoCommit(false);
            try {
                boolean found = hasMarker(c, ackedMarkerId);
                long orphanRows = count(c, """
                    SELECT COUNT(*)
                    FROM outbox_events e
                    LEFT JOIN orders o ON o.order_id = e.order_id
                    WHERE o.order_id IS NULL
                    """);
                long pendingRows = count(c, """
                    SELECT COUNT(*)
                    FROM outbox_events
                    WHERE status IN ('PENDING', 'IN_PROGRESS')
                    """);
                c.commit();
                return new Report(found, orphanRows, pendingRows);
            } catch (SQLException | RuntimeException failure) {
                try {
                    c.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }

    private static boolean hasMarker(Connection c, UUID marker)
            throws SQLException {
        String sql = """
            SELECT EXISTS(
                SELECT 1 FROM drill_commit_markers WHERE marker_id = ?)
            """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, marker);
            ps.setQueryTimeout(5);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("Missing result");
                return rs.getBoolean(1);
            }
        }
    }

    private static long count(Connection c, String sql)
            throws SQLException {
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setQueryTimeout(5);
            try (ResultSet rs = ps.executeQuery()) {
                if (!rs.next()) throw new SQLException("Missing result");
                return rs.getLong(1);
            }
        }
    }
}
```

This snippet **does not run restores, create databases, or mutate rows**. `dataChecksPass()` checks only a minimal condition set—one ACKed marker, one referential check, and outbox counts—**not** full backup certification. Real drills verify the **full ACKed marker set** and domain invariants.

Key details:

1. Use **one `REPEATABLE READ` connection/transaction** so verification queries read a consistent snapshot rather than mixing points in time if workers are running. Keep publishers/workers paused during fixed-point reconciliation where required.
2. `setReadOnly(true)` and `setQueryTimeout(5)` do not replace DB role privileges, pool borrow timeouts, or overall drill timeouts; configure network/driver/pool timeouts and retry policies too.
3. High `pendingOutboxRows` right after recovery **is not automatically a failure**; track event age, drain rate, and catch-up time once workers start.
4. Connection pools must reset read-only, isolation, and auto-commit flags on return. Never spin up a brand-new pool per probe.
5. When verifying **writability**, execute an idempotent write against a dedicated lab probe table—never send real payments or customer bookings.

### Proving Write Path Recovery with a Lab-Only Probe

```sql
-- Run ONLY on LAB DB after restore/failover, never in production.
INSERT INTO drill_commit_markers(marker_id, note)
VALUES ('00000000-0000-4000-8000-000000000099',
        'post-recovery-write-check')
ON CONFLICT (marker_id) DO NOTHING;

SELECT COUNT(*) AS marker_count
FROM drill_commit_markers
WHERE marker_id = '00000000-0000-4000-8000-000000000099';
```

Run probes only after verifying you are connected to the **lab**, and clearly separate pre-fault ACKed markers from post-recovery write markers so RPO calculations never mix them. A write probe also confirms the node isn't stuck as a read-only standby instead of a promoted leader.

## 8. Observing PostgreSQL and Java During Drills

Operational evidence must carry aligned **timestamps, run IDs, and topology scope**. Useful read-only SQL checks where stats privileges exist:

```sql
-- Is this node currently in recovery/standby mode?
SELECT pg_is_in_recovery();

-- On primary: connected replicas and reported WAL positions.
SELECT application_name, state, sync_state,
       sent_lsn, write_lsn, flush_lsn, replay_lsn
FROM pg_stat_replication;

-- On standby: WAL replay position and last replayed transaction timestamp.
SELECT pg_last_wal_replay_lsn(),
       pg_last_xact_replay_timestamp();

-- Local WAL archiver status (if archiving is used).
SELECT archived_count, failed_count,
       last_archived_time, last_failed_time
FROM pg_stat_archiver;
```

**Never declare availability from a single stat:**

- `pg_is_in_recovery() = false` confirms the node is not in recovery mode; it **does not prove** fencing worked and no duplicate primary exists.
- `pg_stat_replication` on primary shows connected standbys from primary's view; an empty result does not automatically prove failover is needed.
- `pg_last_xact_replay_timestamp()` can sit far behind wall time when the standby has **no new primary transactions to replay**; pair it with LSNs, primary write rates, and receiver state.
- `pg_stat_archiver` tracks local archiver execution; it never substitutes for verifying the **complete WAL chain** exists inside the backup store up to target.

### Java Application Signals

| Signal | Why it matters during recovery |
| --- | --- |
| **Pool active/idle/pending, acquire time** | Stale endpoints or unready DBs spike borrow queues |
| **JDBC connection failures, SQLSTATE** | Distinguishes auth/TLS, network, deadlocks, serialization, and timeouts |
| **API success/error, p95/p99 latency** | DB may be up while APIs still time out or fail business rules |
| **Transaction commit success/unknown, retries** | Never assume exceptions mean commits rolled back |
| **Outbox pending/age, retries, dedupe rate** | Tracks backlog drain and safe redelivery deduplication |
| **Schema version and migration status** | Restored DBs at older versions may clash with newer code |
| **CPU, IOPS, disk free, WAL/archive backlog** | Restores and WAL replay can saturate hardware despite healthy networks |

Propagate **non-secret trace/correlation IDs** across requests, transactions, and events without logging passwords, tokens, payment data, or PII bind parameters. Dashboards need explicit event annotations—`fault_injected`, `leader_promoted`, `api_verified`—to measure RTO accurately.

## 9. Post-Recovery Reconciliation: Business Verification Is Mandatory

This separates "infrastructure is up" from "safe to reopen traffic". Reconcile using **durable identifiers and controlled snapshot boundaries**.

Suppose order confirmation writes **both the order and an outbox event in one transaction**. After restore:

```sql
-- Contract check: every source event must reference a valid order.
SELECT e.event_id, e.order_id
FROM outbox_events e
LEFT JOIN orders o ON o.order_id = e.order_id
WHERE o.order_id IS NULL;

-- Backlog visibility; do not use COUNT alone to claim delivery succeeded.
SELECT status, COUNT(*) AS events
FROM outbox_events
GROUP BY status
ORDER BY status;
```

Orphan events require investigating schema boundaries, transaction boundaries, snapshot consistency during backup, or pre-existing corruption—never delete records blindly to make dashboards turn green.

Cross-service reconciliation compares:

1. **Request/operation IDs** persisted in the source DB up to the recovery watermark.
2. Event IDs emitted to brokers (accounting for potential redeliveries).
3. Consumer *inbox markers* persisted atomically alongside local changes.
4. External payment/ledger operation IDs, statuses, and amounts.
5. Discrepancies classified as `missing`, `duplicate`, `out-of-order`, `still-in-flight`, or `expected-loss-within-RPO`.

**Matching row counts do not guarantee identical data.** One side can lose ID X while gaining ID Y, leaving `COUNT(*)` unchanged. Compare IDs, versions, watermarks, and invariants like "each payment is recorded exactly once".

### Outbox Recovery Does Not Give Magic Exactly-Once Delivery

If a DB restores to before an outbox row was marked `SENT`, the worker replays that already-published event—expected **at-least-once** behavior. Consumers enforce idempotency via `event_id` and inbox markers; external actions like billing require provider idempotency keys or explicit reconciliation. Note that if the consumer DB also restored to an older snapshot losing its inbox markers, local markers alone won't block repeating external side effects.

**Never immediately unpause workers, crons, and live payment connectors right after a lab restore.** Verify isolation, environment targets, callback URLs, permissions, and pending event queues first, then reopen in controlled phases with abort triggers.

## 10. Phased Drill Runbook with Stop Conditions

| Phase | Lead | Activities & exit signals |
| --- | --- | --- |
| **0. Approval** | Incident Commander / Business Owner | Agree on objectives, RPO/RTO, environment, notifications, blast radius, schedule, rollback |
| **1. Baseline** | Observer / DB Operator | Record topology, backup ID, WAL/LSN, ACKed IDs, p95/p99, schema version, worker states |
| **2. Guardrails** | App / DB Operators | Isolate external side effects, check credentials, permissions, storage, confirm abort owners |
| **3. Inject fault** | Designated operator | Trigger exact fault; log timestamp and proof the fault took effect |
| **4. Detect / assess** | On-call / Incident Commander | Verify alerts fire accurately, classify fault, choose failover vs. restore per runbook |
| **5. Recovery** | DB / App Operators | Recover node or restore; confirm fencing, endpoints, pools, secrets, schema, WAL |
| **6. Verification** | Observer / App Owner | Run lab read/write smoke checks, marker diffs, constraints, outbox/ledger, essential APIs |
| **7. Controlled reopen** | Incident Commander | Re-enable workers/traffic gradually; backlog drains with zero unintended duplicates |
| **8. Report / remediate** | All owners | Record measured RPO/RTO, defects found, action items, owners, and re-test schedule |

**Emergency stop conditions** include: unexpected production impact, traffic reaching live payment gateways, two active primary writers, unreconcilable drift, imminent disk/WAL exhaustion, or loss of observability. Whenever a stop condition hits, halt fault injection immediately, contain blast radius, and switch to **real incident response**—never push forward just to finish a checklist.

Never "roll back" a failover merely by turning the old primary back on if it exited quorum and needs fencing/resync. **Failback** is its own administrative operation requiring data checks and leadership validation, never an instant undo of failover.

### Illustrative Timeline Scenario

```text
14:00:00  Baseline OK, manifest saved outside lab DB
14:03:00  Inject failover fault (T_fault)
14:03:10  Alert fires, on-call acknowledges
14:03:35  Leader switch decision made
14:04:20  New leader writable, fencing verified
14:04:45  Java pool opens fresh connections
14:05:15  Critical API read/write checks PASS (T_service_recovered)
14:06:30  Reconciliation & outbox backlog checks complete

Observed Service RTO: 2 minutes 15 seconds
Business reconciliation complete: 3 minutes 30 seconds
Observed RPO: computed separately from ACKed marker set / WAL positions
```

All timestamps and timings are **examples**, not real drill data. Define clearly whether "service recovered" requires read-only availability or full verified writes and core business workflows—that choice defines valid RTO.

## 11. Scoring Results: PASS, FAIL, or INCONCLUSIVE?

Never auto-pass a drill simply because everyone followed all steps. **Score every initial criterion against concrete evidence**:

| Criterion | Minimum evidence | Example grade |
| --- | --- | --- |
| Accurate incident detection | Alert/trace, detection time, root-cause classification | PASS / FAIL |
| Recovered within RTO | Fault timestamp and verified business API readiness | PASS / FAIL |
| Data loss within RPO | ACKed operation ID list, recovered set, logs/LSNs | PASS / FAIL |
| No split-brain writers | Topology/fencing logs and controlled write checks | PASS / FAIL |
| Invariants preserved | SQL checks, ledger reconciliation, unique/idempotency tests | PASS / FAIL |
| Replay-safe workers | Event IDs, inbox markers, sandbox redelivery checks | PASS / FAIL |
| Runbook usability | Responder execution logs and verified permissions | PASS / FAIL |

When you cannot confirm the fault hit the **intended boundary**, timestamps are missing, or markers weren't persisted cleanly, grade **`INCONCLUSIVE`**—never force a `PASS`. For instance, a proxy dropping connections before `COMMIT` is sent never proves *commit-result-unknown* handling; it only tests pre-commit errors.

Classify findings in the report:

- **Data correctness defect:** broken invariants, duplicate side effects, or wrong restore target.
- **Availability / recovery defect:** missed RTO, retry loops exhausting pools, missing failover fencing.
- **Operational gap:** missing permissions, stale runbooks, unclear decision ownership.
- **Observability gap:** missing metrics/traces preventing RPO/RTO verification.
- **Test design gap:** fault missed target, unrealistic data, or unisolated environment.

Finding a real defect in a lab drill is a **valuable outcome**. Assign remediation owners, target dates, and **re-run the exact same scenario** after fixing.

## 12. Scheduling Regular Drills and Raising Complexity Safely

Recoverability decays over time as schemas, DB versions, networks, secrets, Java images, backup tools, replicas, tenant counts, and team rosters evolve. One past pass is never permanent certification.

An illustrative recurring cadence:

| Level | Cadence | Purpose |
| --- | --- | --- |
| **Automated on every build** | CI with test DB / containers | Rollbacks, idempotency, SQL invariants, retry logic |
| **Scheduled restore drills** | Cadence aligned to risk/retention | Confirm real backups boot cleanly with intact roles, schemas, WAL |
| **Tabletops after major changes** | New cluster, cloud, on-call, or architecture | Validate roles, permissions, and assumptions |
| **Periodic failover / game days** | Staging or approved narrow scope | Measure RTO, pool reconnection, replication, and team coordination |
| **Re-drills after incidents / fixes** | After closing action items | Prove prior failure modes no longer recur |

Exact cadence depends on compliance, RPO/RTO, change velocity, and potential loss. Avoid mechanical schedules that overwhelm teams before findings can be analyzed. Escalate complexity gradually—from single-node restarts to WAL restores, failovers, and cross-service reconciliation—always enforcing **stop conditions and approvals**.

Compare repeated runs across **equivalent scope and data scale**. Restoring a 1 GB test DB in 30 seconds proves nothing about a 4 TB production database meeting a multi-minute RTO. Document dataset size, WAL backlog, lab specs, and differences from production in every report.

## 13. Practical Exercises

### Exercise 1: DB Healthy While API Still Fails

After failover, PostgreSQL accepts connections, yet 70% of Java requests time out because pools hold stale endpoints. Operators measure RTO until DB TCP port readiness and declare success. Is that valid?

**Answer:** No, if RTO measures business service recovery. Measure until core APIs read/write successfully and pools connect to the new leader. Record DB-healthy and app-recovered timestamps separately to pinpoint delays.

### Exercise 2: RPO and Async Replicas

Primary ACKed 100 operation IDs; after it crashes, the promoted replica holds only 98 IDs. Did replication definitely break?

**Answer:** Not necessarily from those numbers alone. Async replication can lose recent commits on sudden primary loss; evaluate against committed RPO, identify the 2 missing IDs and WAL positions, and run business reconciliation. If zero data loss was promised, the drill fails.

### Exercise 3: Complete Backup Files, Missing Roles

Backup files and checksums pass, and the restored DB starts, yet the Java app fails to boot due to missing DB roles and migration privileges. Did the drill succeed?

**Answer:** No—end-to-end recoverability failed. Runbooks must cover global objects/roles, schema versions, extensions, secrets/TLS, and app smoke checks. Verifying files alone never proves business recovery.

### Exercise 4: Outbox Re-Publishes After Restore

After restore, event E reverts to `PENDING` even though the broker delivered E before the outage, so the worker publishes E again. Must the drill automatically fail because E published twice?

**Answer:** Not necessarily. Transactional outbox typically guarantees at-least-once delivery, making redelivery valid. What must pass is that **business effects** in consumers and external providers are never duplicated, enforced via stable IDs, deduplication, and reconciliation.

### Exercise 5: Tabletop Catches Missing Permissions

During a tabletop walkthrough, the team discovers no on-call responder holds access to backup decryption keys, without running an actual restore. Was the exercise worthwhile?

**Answer:** Yes. It uncovered a critical **operational gap** that would blow RTO during a real outage. Fix least-privilege access, establish audited emergency access procedures, and follow up with a live restore drill.

### Exercise 6: Scoring with Missing Evidence

A failover drill claims "zero data loss", yet the load generator never saved ACKed operation IDs externally—it only compared row counts before and after. Should you grade `PASS` or `INCONCLUSIVE`?

**Answer:** **`INCONCLUSIVE`** for RPO and transaction completeness. Matching row counts do not prove identical committed sets. Persist an external list of ACKed IDs/markers and diff them post-recovery.

### Pre-Closure Drill Checklist

- Did you define **failure class, system boundaries, RPO/RTO, invariants, and blast radius** upfront?
- Was the test environment isolated from production—especially live brokers, payments, emails, and real secrets?
- Did you capture baselines including topology, schemas, backups/WAL, and **ACKed operation IDs** outside the faulted component?
- Did the fault inject at the intended time/place with evidence and clear emergency stop rules?
- Did you verify fencing/leadership, fresh connections, pools, DB privileges, and Java read/write paths post-recovery?
- Did you reconcile data by ID, version, ledger, and outbox rather than relying on health checks or row counts?
- Did you measure RTO until **essential business operation** and RPO to **verified commit markers**, recording every timestamp?
- Do workers, inboxes, and outboxes replay safely without triggering unintended external side effects?
- Does the report distinguish `PASS`/`FAIL`/`INCONCLUSIVE`, root causes, owners, and re-test dates?
- Were runbooks, permissions, and monitoring docs updated from drill findings?

**Conclusion:** Recoverability cannot be proven merely by having backups, replicas, or green dashboards. It must be **verified through controlled drills**—from fault detection, decision-making, database and Java recovery, to data verification and external side-effect reconciliation. Strong drills combine clear RPO/RTO targets, isolated labs, independent transaction/operation ID evidence, usable runbooks, and owned remediation follow-ups. Repeating these drills after major system changes gives teams real, evidence-backed confidence that persistence can recover **with accurate data, tested procedures, and within required timeframes**.
