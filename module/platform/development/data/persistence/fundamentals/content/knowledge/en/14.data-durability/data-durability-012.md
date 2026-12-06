# Trade-offs Between Fast Acknowledgement and Durability Guarantees

## 1. When Returning “Success,” How Safe Is the Data?

A user pays for an order and sees **“Recorded.”** Immediately afterward, the storage server loses power. When the system restarts, is the order still there? If the primary server goes down and traffic shifts to a replica, does that replica hold the acknowledged transaction?

The answer depends on **what conditions the system must satisfy before replying success**, not merely on the application calling `COMMIT`. Some systems wait for the transaction log to sync to durable storage; some reply early while changes reside only in memory or OS buffers; some wait for one or more remote replicas.

In the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, we analyze the relationship between **acknowledgement latency** and **durability guarantees**. This underpins designing Java persistence boundaries, handling connection errors, backups, primary failover, and selecting data policies suited to each business workflow.

> **Design question:** Before reporting “success,” **how far** must changes be written, and **which failure types** must they survive?

## 2. Defining Milestones: Processed, Committed, Durably Stored, and Replicated

These milestones are frequently mentioned together, yet they are not the same:

| Milestone | What has occurred | What cannot be inferred automatically |
| --- | --- | --- |
| Application receives request | Request reached the API | That the database received or wrote any data |
| SQL execution finishes | Engine executed one statement | That the entire transaction committed |
| Transaction logically committed | Changes accepted per DBMS transaction mechanics | That all devices or replicas saved the change durably |
| WAL/redo log *written* | Record may sit solely in OS or storage buffers | That it *flushed* to durable media per guarantee |
| WAL/redo log *flushed/fsynced* | DBMS requested syncing the record per its I/O contract | Zero risk from faulty hardware, lying devices, or total node loss |
| Replica receives record | Another node received the data | That the replica flushed, applied, or can serve queries seeing it |
| Replica applied record | Replica applied the record to queryable state | That every other replica caught up or failover picks that exact replica |
| API returns HTTP 200/201 | Client received application acknowledgement | Durability levels beyond what API and infra truly guarantee |

**ACK** (*acknowledgement*) is confirmation at a specific communication boundary. TCP ACKs, inter-node ACKs, database `COMMIT` replies, and API HTTP 201s **do not mean the same thing**. Specify exactly which ACK is being measured or promised to users.

In the remainder of this lesson, "durability" means **an acknowledged change continues to exist across explicitly stated failure classes**. Promising "no data loss on DB process crash" is weaker than promising "no data loss when an entire host or deployment zone is destroyed."

## 3. The WAL Model: Why Can Systems Acknowledge Before Writing Data Pages?

Many transactional databases use **write-ahead logging (WAL)** or a **redo log** mechanism. Data changes are described in the log; during post-failure recovery, the engine replays durably saved logs to reconstruct committed changes. Thus, a database **does not necessarily have to sync every table data page to disk before acknowledging a transaction**.

Conceptual path:

```mermaid
flowchart TD
    A["Java sends INSERT/UPDATE"] --> B["DB modifies data page in memory"]
    B --> C["Create WAL/redo record and commit record"]
    C --> D["Write WAL to I/O layer"]
    D --> E["Flush WAL per durability guarantee"]
    E --> F["Transaction recoverable via WAL"]
    F --> G["Data pages written/checkpointed later"]
    C -.-> H["Early-ack policy may ACK before flush"]
    E --> I["Local-sync policy may ACK"]
    E --> J["If required, wait on replica per policy"]
    J --> K["ACK with stronger replication guarantee"]
```

In concrete implementations, exact order and wait points can differ from this diagram. What is central is that **writing data pages, writing logs, flushing logs, and acknowledging requests are distinct events**.

### Write Does Not Equal Flush

A `write` call may put bytes into OS buffers. Calling `fsync` or an equivalent sync asks the OS and device to push data to durable media per the promised interface. Actual results still depend on the storage stack, battery-backed caches, drivers, and whether hardware honors flush commands.

**Testing by merely killing the database process** can be insufficient for evaluating an "acknowledge before flush" configuration: OS buffers remain intact and restarting processes can still read the data. Testing guarantees against power loss or host loss requires scenarios matching those failure types.

### Group Commit

When multiple transactions commit close together, a DBMS can coalesce WAL records to share the cost of one flush. **Group commit** improves throughput and lowers average per-transaction cost, yet does not eliminate I/O latency and variance. Never assume "flush per commit" always equals "one dedicated physical I/O per request."

## 4. Three Execution Schedules for One Order-Creation Command

Suppose an API creates an order with unique `operation_id = K`. The transaction inserts an order record and produces a commit record.

### Schedule A — Early Acknowledgement, Before WAL Flush

```text
T0  Client sends create order K
T1  DB executes INSERT, generates WAL and commit record
T2  DB returns COMMIT success while WAL is not yet durably flushed
T3  API returns 201 "Order K created"
T4  Host loses power abruptly before next flush
T5  Restart: commit K may be gone
```

This creates an **acknowledged data-loss window**. Whether data is actually lost depends on whether WAL synced in time before the failure. Early-ack settings reduce commit latency at the expense of risking loss of recent transactions under covered failures.

### Schedule B — Waiting for Local WAL Flush

```text
T0  Client sends create order K
T1  DB executes INSERT, generates WAL and commit record
T2  DB flushes WAL durably on primary node per I/O guarantee
T3  DB returns COMMIT; API returns 201
T4  Process or OS crashes
T5  Restart with same storage: DB can replay WAL for K
```

This design targets recoverability when the node retains **reliable local storage**. If the device holding WAL is destroyed or its volume becomes unreachable, local WAL cannot save the data. Therefore, "durable locally" does not mean "durable across node loss."

### Schedule C — Primary Flushed Yet Replica Lags Behind

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Primary
    participant R as Replica
    C->>P: Create order K
    P->>P: Write and flush K's WAL
    P-->>C: COMMIT / 201 (waited locally only)
    Note over P,R: Replica has not received or flushed K yet
    P--xR: Primary completely lost
    Note over R: R promoted as new primary
    C->>R: Look up order K
    R-->>C: May not see K
```

Transaction K can be **durable on the old primary** and still be **lost from served state after failover** if the old primary cannot recover and the system promotes a replica lacking K. This is the gap between **node-level durability** and **preserving data across failover**.

## 5. Classifying Failures Before Claiming Durability Guarantees

| Failure type | Which data is at risk? | Protection typically needed |
| --- | --- | --- |
| DB process stops, OS and volume intact | Unprotected DB in-memory state | WAL/recovery, DB commit rules |
| OS crash or host power loss | WAL sitting solely in volatile buffers | Flush/`fsync` and contract-honoring storage |
| Disk failure or primary volume loss | Data copies residing solely on that volume | Replication, storage redundancy, tested backups and restores |
| Primary dies before replica catches up | Commits not yet on promoted replica | Synchronous replication policy and proper failover protocol |
| Entire zone/region loss | Copies sharing regional risk | Geographic distribution matching tolerated risk |
| Accidental delete, app bug, malicious tampering | Bad data can replicate to all replicas | Independent backups, PITR, access controls, recovery drills |

**Replication is not backup.** A wrong `DELETE` committed on the primary propagates to replicas very quickly. Reverting before the mistake requires backups and recovery logs; replication ACK levels never substitute for *point-in-time recovery* (PITR).

State storage-device assumptions explicitly. No `fsync` setting protects against hardware failures, lying acknowledgements, or operational errors outside the I/O contract.

## 6. Trade-Offs Across Acknowledgement Policies

| Policy | When can ACK typically occur? | Strengths | Risks or costs |
| --- | --- | --- | --- |
| Ack before local WAL flush | When commit record is accepted into buffers per DB mechanics | Lower latency, fewer I/O waits per commit | Can lose recently acknowledged commits on host/OS crash |
| Wait for primary WAL flush | Once commit WAL is synced locally | Recovers well while primary storage survives | I/O wait cost; does not protect failover to a lagging replica |
| Wait for replica write/receive WAL | Once one or more replicas report write/receive | Shrinks sync gap versus local-only | If replica hasn’t flushed, data can still be lost on node/OS crash |
| Wait for replica WAL flush | Once required replicas flushed per protocol | Strengthens protection against primary loss and single failures | Adds network + storage latency; commits wait if replicas are down |
| Wait for replica apply/readable | Once state is applied on chosen replica | Useful when reads must immediately hit that replica | Higher latency, replay dependent; does not mean all replicas synced |
| Quorum/consensus write protocol | Once majority or commit policy condition met | Maintains consistent log across failures per protocol assumptions | Coordination cost, latency and write-availability impact on lost quorum |

**Mode names alone are insufficient to conclude durability.** "Synchronous replication," "quorum write," "ack=all," or "committed" carry different semantics across PostgreSQL, NoSQL engines, distributed logs, and managed services. Read exact ACK conditions, whether quorums intersect, which nodes may promote, and which fault domains hold copies.

Waiting for replica apply lets reads on **that specific replica** observe the record after ACK. It **does not automatically provide read-your-writes on every replica**, as other replicas may lag or requests may route elsewhere.

## 7. PostgreSQL: Meaning of `synchronous_commit`

PostgreSQL provides `synchronous_commit` to choose how long commit waits before returning success, trading latency against guarantee strength.

| Value | How long does PostgreSQL wait? | Limitations to remember |
| --- | --- | --- |
| `off` | Need not wait for commit WAL local flush before reporting success | Some reported commits can be lost if DB/OS crashes before WAL flushes |
| `local` | Waits for commit WAL flush on primary | Does not wait for standby sync acknowledgements |
| `remote_write` | Waits for WAL written to OS on synchronous standby, beyond local obligations | Writing to standby OS does not mean durably flushed on standby |
| `on` | Waits for local WAL flush and, if synchronous standbys configured, flush on synchronous standby per policy | Without configured synchronous standbys, primarily guarantees local flush |
| `remote_apply` | Beyond required flush, waits for synchronous standby to apply commit so queries see results | Adds replay latency; excludes standbys outside wait criteria |

This summarizes PostgreSQL under standard WAL write paths. `synchronous_standby_names` and live synchronous standbys govern whether `remote_write`, `on`, and `remote_apply` actually wait on standbys. Without configured synchronous standbys, toggling mode names **does not create cross-node durability guarantees**.

### Per-Transaction Selection

Example writing temporary analytics accepting minor update loss on crash:

```sql
BEGIN;
SET LOCAL synchronous_commit = 'off';

INSERT INTO view_counters(event_id, page_id, viewed_at)
VALUES (:event_id, :page_id, CURRENT_TIMESTAMP);

COMMIT;
```

When `COMMIT` returns, the record may **not yet be durably flushed**. This is suitable only if the business explicitly tolerates losing recent updates within the defined failure scope. `SET LOCAL` scopes to the current transaction and avoids leaking weak settings to subsequent pooled requests.

Example writing a financial ledger targeting local flush:

```sql
BEGIN;
SET LOCAL synchronous_commit = 'local';

INSERT INTO ledger_entries(entry_id, account_id, amount)
VALUES (:entry_id, :account_id, :amount);

COMMIT;
```

This achieves **local flush**, insufficient to guarantee survival if the primary dies completely and fails over to a lagging replica. If business requirements demand preserving acknowledged commits across failover, design **synchronous standbys** and promotion/fencing rules aligned with that commitment.

In a cluster with healthy synchronous standbys configured, choose:

```sql
BEGIN;
SET LOCAL synchronous_commit = 'on';
-- Business modifications in the transaction.
COMMIT;
```

Here `on` can wait for WAL flushed on configured synchronous standbys; if no eligible standby responds, commits wait. However, **synchronous replication settings are not an automatic guarantee across every PostgreSQL deployment**. Failover workflows must still avoid promoting nodes missing acknowledged commits and prevent split-brain when an old primary returns.

### Do Not Blindly Change Defaults

- Do not set `off` system-wide just because one benchmark query looks faster; assess acceptable data loss per business flow.
- Do not assume `remote_write` equals durable on the standby’s disk.
- Do not assume `remote_apply` means every replica serves the newest data.
- Inspect primary settings, `synchronous_standby_names`, standby health, network, failover manager, and storage layer together.
- When using connection pools, be careful with session-level `SET`; `SET LOCAL` inside a transaction gives clearer scoping here.

## 8. MySQL/InnoDB: Same Trade-Off Under Different Parameter Names

In MySQL InnoDB, `innodb_flush_log_at_trx_commit` adjusts how the redo log is written and synced:

| Common value | Typical behavior | Key risk |
| --- | --- | --- |
| `1` | Redo log written and flushed at commit per InnoDB policy | Strong for local crash recovery if OS/hardware honor flushes; incurs sync cost |
| `2` | Writes redo log to OS buffers at commit, flushes periodically | Power loss/OS crash can lose recent data even if single-process crash preserves OS buffers |
| `0` | Redo log write/flush relies on background periodic schedule | Can lose more recent commits under covered failures |

Intervals are often described as roughly one second, yet **must not be treated as a hard RPO bound**: schedulers, I/O, load, and real incidents can alter actual loss windows. Check documentation for your exact MySQL version, real config, and binlog policy.

If using the binary log for recovery or replication, configuring redo log alone is **insufficient** to describe system-wide guarantees. `sync_binlog`, commit coordination between InnoDB and the binary log, replica ACKs, and failover procedures all affect survival of acknowledged transactions.

This shows **two DBMSs solve the same trade-off with different parameters and ACK conditions**; never copy configuration numbers blindly across engines.

## 9. Reading the Trade-Off Table via RPO, RTO, and Recovery Paths

Two recovery objectives must be stated independently:

- **RPO (Recovery Point Objective):** maximum data loss accepted by the business upon recovery, typically expressed in time or transactions.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service after an incident.

RPO can be **0 for acknowledged transactions** if the architecture and failure scope can support it. Yet "RPO = 0" is a **target to prove**, not an automatic deduction from flipping a sync flag.

| Business workload | Is losing ACKed data acceptable? | Wait points to consider | Recovery needed |
| --- | --- | --- | --- |
| Page views or non-critical metrics | Partial loss may be acceptable | Controlled async write/flush | Re-aggregation, compensating stats |
| Document drafts | Typically minimal loss or zero loss of confirmed saves | At least local durable commit per UX promise | Backups/PITR, version history |
| Confirmed order placements | Rarely acceptable to lose confirmed orders | Durable commit and clear failover policy | Idempotency, outbox, recovery by operation ID |
| Financial ledger entries | Losing confirmed entries normally unacceptable | Durable writes matching fault domains and concurrency control | Reconciliation, independent backups, immutable logs, restore drills |
| Search/analytics replication | Can lag within published bounds | Pipeline-dependent; rarely needs apply before API ACK | Event replay, projection rebuilds |

These suggestions are **architectural example choices**, not universal standards. Every product must weigh business obligations, legal rules, downtime cost, fault-domain boundaries, and actual recoverability.

### Target RPO Differs from Measured RPO

A system can configure the primary for local flush and call the goal "zero data loss," yet if automatic failover picks a replica missing just-committed transactions, RPO measured at the new endpoint **is not zero**. Measuring RPO requires controlled fault injection, running the actual failover runbook, and comparing ACKed transactions against readable post-recovery records.

## 10. Fast Acknowledgement vs. Availability Under Tight Sync

Adding ACK conditions adds conditions the system must wait on:

```mermaid
flowchart LR
    A["Client"] --> B["Primary executes transaction"]
    B --> C["Flush local WAL"]
    C --> D{"Need standby ACK?"}
    D -->|No| E["Return COMMIT"]
    D -->|Yes| F["Wait for WAL transfer / write / flush / apply"]
    F --> G{"ACK condition met?"}
    G -->|Yes| E
    G -->|Not yet| H["Keep waiting or fail per system policy"]
```

If standbys or networks slow down, **p95/p99 commit latency** rises even while primary CPU and disks sit idle. If a quorum-based cluster loses quorum, it may halt accepting new writes to uphold protocol consistency/durability promises. This is a trade-off among **latency**, **fault tolerance**, and **write availability**.

Not all consensus algorithms share identical properties; verify how many copies exist, how many ACKs are required, onto which durable media ACKs land, and how new leaders are elected. Replica count alone does not replace properly engineered write and failover protocols.

### Conceptual Latency Breakdown, Not an Exact Formula

A request’s latency budget can be broken down conceptually:

```text
latency_api =
    latency_validate
  + latency_db_execute
  + latency_commit_ack
  + latency_response_network

latency_commit_ack depends on:
  local WAL flush
  + wait time for replication conditions if any
  + queueing / contention / scheduler
```

Database steps **can overlap**, batch, or run in parallel; this expression is a **conceptual decomposition**, not a formula for mechanically summing network latencies as if strictly sequential. When comparing modes, measure commit latency directly with percentiles under realistic load.

## 11. Java/JDBC: Report Success Only After Reaching the Chosen ACK Level

A Java method typically calls `Connection.commit()` and returns success if no error occurs. Still, what commit guarantees is decided by **database and infrastructure configuration**, not the Java method name.

Simple PostgreSQL example using an orders table with unique `operation_id`:

```sql
CREATE TABLE durable_orders (
    operation_id UUID PRIMARY KEY,
    payload_fingerprint CHAR(64) NOT NULL,
    order_id UUID NOT NULL UNIQUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class DurableOrderRepository {
    private final DataSource dataSource;

    public DurableOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID createOnce(UUID operationId, String fingerprint)
            throws SQLException {
        UUID candidateOrderId = UUID.randomUUID();
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                // Uses the commit policy configured for the transaction.
                // Example: SET LOCAL synchronous_commit = 'local' (PostgreSQL).
                int inserted;
                try (PreparedStatement insert = connection.prepareStatement("""
                        INSERT INTO durable_orders
                            (operation_id, payload_fingerprint, order_id)
                        VALUES (?, ?, ?)
                        ON CONFLICT (operation_id) DO NOTHING
                        """)) {
                    insert.setObject(1, operationId);
                    insert.setString(2, fingerprint);
                    insert.setObject(3, candidateOrderId);
                    inserted = insert.executeUpdate();
                }

                UUID effectiveOrderId;
                if (inserted == 1) {
                    effectiveOrderId = candidateOrderId;
                } else {
                    // Fresh SELECT under PostgreSQL READ COMMITTED.
                    try (PreparedStatement select = connection.prepareStatement("""
                            SELECT payload_fingerprint, order_id
                            FROM durable_orders WHERE operation_id = ?
                            """)) {
                        select.setObject(1, operationId);
                        try (ResultSet rows = select.executeQuery()) {
                            if (!rows.next()) {
                                throw new SQLException("Retryable missing outcome");
                            }
                            if (!fingerprint.equals(
                                    rows.getString("payload_fingerprint"))) {
                                throw new IllegalArgumentException(
                                        "Operation ID reused with different payload");
                            }
                            effectiveOrderId = (UUID) rows.getObject("order_id");
                        }
                    }
                }

                connection.commit();
                // Return success only after commit returns normally.
                return effectiveOrderId;
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    failure.addSuppressed(rollbackError);
                }
                throw failure;
            }
        }
    }
}
```

This example assumes PostgreSQL at `READ COMMITTED` and `fingerprint` as a hex SHA-256 generated from a canonicalized payload. Before production use, validate `operationId` and `fingerprint`, add tenant scoping if multi-tenant, handle `SQLSTATE`s, and test concurrency. The code focuses on the **commit point** and **re-querying the same operation**, not a full ordering API.

### If `commit()` Throws, Never Always Assume “Unwritten”

Consider this timeline:

```text
T0  Java sends COMMIT to PostgreSQL
T1  PostgreSQL commits per configured policy
T2  Network connection breaks before COMMIT reply reaches Java
T3  JDBC throws SQLException / timeout
T4  Client does not know whether the operation committed
```

At T3, **calling `rollback` in code cannot guarantee reverting a commit that already happened**. Applications must separate clear DB errors (e.g., transaction rejected pre-commit) from **ambiguous commit outcomes** caused by broken connections/timeouts. Never mint a fresh `operation_id` and blindly resend the effect.

Recovery strategy: client or server reuses the **same stable `operation_id`** to look up and/or retry idempotently against the authoritative database. If the outcome exists with a matching fingerprint, return the same `order_id`; if absent, follow retry and subsequent verification policies. During failover or replica lag, **a "not found" result from a lagging replica does not prove the operation never committed**.

If configured guarantees allow **losing ACKed commits on crash**, an idempotency key cannot resurrect a lost transaction merely by "reading again." It identifies intent and safely retries against surviving authoritative sources, while real durability must still come from the storage layer itself.

## 12. Distinguishing DB Commit, HTTP ACK, and External Effects

A completed database transaction does not mean emails were sent or payment gateways finished. Conversely, a payment command may succeed at an external provider even if the local database rolls back.

Commonly applied pattern:

1. Execute business command inside DB transaction: update data, record status, and **insert an outbox event**.
2. Return HTTP "recorded" only once DB commit satisfies the chosen durability policy.
3. A publisher dispatches events from the outbox to external systems post-commit, retrying on failure.
4. Consumers or external providers handle requests **idempotently** using a stable operation/event ID.
5. Separate **"request recorded"** from **"all downstream effects finished"** in asynchronous workflows.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as Database
    participant O as Outbox worker
    participant E as External service
    C->>A: POST operation K
    A->>D: BEGIN, write business data and outbox(K)
    D->>D: COMMIT per durability policy
    D-->>A: COMMIT ACK
    A-->>C: K recorded
    O->>D: Read outbox after commit
    O->>E: Send event K (retryable)
    E-->>O: Processing ACK
```

A transactional outbox improves event emission reliability from the source DB **provided the commit and outbox record survive**. It cannot compensate for a weak durability setting that loses both transaction and outbox record on crash, nor replace reconciliation with external systems.

## 13. Measuring Performance and Safety Under the Same Scenario

A benchmark reporting only requests/second fails to answer "how much acknowledged data was lost after failure." Measure **both metric groups side by side**.

| Group | Metric | Question answered |
| --- | --- | --- |
| Performance | p50, p95, p99 `COMMIT` latency | How long must users wait in each mode? |
| Performance | Committed transactions/sec | How many committed commands does the system handle? |
| Bottlenecks | WAL flush wait, I/O latency, commit queues | Where does latency originate? |
| Replication | Lag in bytes, time, flush/apply positions | How much data or time is the replica behind? |
| Durability | Count of ACKed `operation_id`s missing after recovery | Were acknowledged transactions lost? |
| Recovery | Observed RPO, actual RTO | How much data was lost and how long to restore service? |
| Correctness | Duplicate/missing effects, failed reconciliations | Did retries and failover add or drop business effects? |

### Experiment A: Local Synchronous Commit vs. Asynchronous Commit

1. In a **dedicated test environment**, run batches of write transactions with a unique `operation_id` per command; log **outside the tested node** every ID reported successful by the API.
2. Run under PostgreSQL `synchronous_commit = on` on a single primary without synchronous standbys; record latency, throughput, and WAL flush wait.
3. Repeat with the same workload, initial dataset, and load under `synchronous_commit = off`; measure again.
4. Across independent repeated runs, inject failures at different moments. **Killing a process** and **losing the OS/host** are distinct failure types; never cite results of one to prove the other.
5. Recover the database and reconcile ACKed `operation_id`s against surviving rows. Document the failure type, injection method, lost transactions, and recovery duration.

Never pull power plugs or run destructive commands on live systems. If test tooling only simulates process crashes, document that limit explicitly: it may fail to capture loss of OS buffers.

### Experiment B: Local Commit vs. Synchronous Standby Across Failover

1. Build a test cluster with primary and replica; inspect **WAL flush/applied positions** and synchronous standby settings.
2. Have the primary write unique IDs, clearly marking which IDs received API ACKs.
3. Test local-only commit with asynchronous replication; induce primary failure and promote the replica per runbook.
4. Repeat with an appropriate standby-wait policy; verify the failover manager only promotes nodes meeting the guarantee and prevents the old primary from writing after losing leadership (fencing).
5. Reconcile post-failover IDs, pre-failure commit latency, and service interruption duration. If simulating network partitions, record whether the system stalls writes, waits, or keeps serving.

One test run losing zero data **does not prove** zero loss across every failure. Combine protocol specs, failure assumptions, failover runbooks, and repeated test runs.

## 14. Decision Guide for Java Persistence Design

Before choosing "fast ack" or "wait for sync," answer in order:

1. **What effect is being ACKed?** DB write, command intake, or full workflow completion? API wording must match reality.
2. **Which data cannot be regenerated?** A recomputable view count differs from a financial ledger entry or confirmed payment.
3. **Which fault domain must be survived?** Process crash, OS, disk, node, region, or operator accidental deletion?
4. **What is maximum acceptable data loss?** Choose RPO from business needs; an RPO=0 target for ACKed data requires matching confirmation and failover design.
5. **How long can users wait?** Set API p95/p99 budgets and gauge how much can go toward local `fsync` or replica ACKs.
6. **What happens if a failure hits mid-commit?** Are timeouts, operation-ID retries, ambiguous-outcome reporting, and reconciliation in place?
7. **Does a new node preserve prior ACKs?** Audit replication algorithms, leader-election criteria, and fencing.
8. **Can replicated mistakes be recovered?** Independent/immutable backups, PITR, backup verification, and regular restore drills.
9. **Can chosen guarantees be observed?** Monitor WAL flushes, replica lag, pending ACKs, failover outcomes, RPO/RTO, and data reconciliation.

Differentiate policies by **data class** where the DBMS and design permit. An app may accept early ack for regenerable telemetry while requiring durable sync ack for orders, payments, and ledgers. When mixing policies in one app, ensure a transaction never accidentally inherits a weaker policy from a prior pooled connection.

## 15. Common Confusions

- **“API returning HTTP 201 means data flushed across every node.”** HTTP statuses say nothing about WAL positions or replication modes.
- **“Committed means zero data loss under any failure.”** Commit durability depends on settings and fault domains.
- **“WAL write and WAL `fsync` are identical.”** Writes may linger in volatile buffers prior to power loss.
- **“Every commit must flush the whole table.”** Many DBMSs recover via WAL, writing data pages later.
- **“Having two replicas protects against losing the primary.”** Promoted replicas may miss recent commits; configuration and failover rules decide.
- **“Remote write means durable on the standby’s drive.”** Remote write may reach only OS buffers.
- **“An ACK from one replica means all replicas caught up.”** Specify count and ACK conditions, plus exact write/flush/apply states.
- **“Synchronous commit replaces backups.”** Accidental deletes and corrupted writes replicate synchronously too.
- **“Sleeping longer after commit ensures durability.”** Arbitrary delays do not substitute for flush or replicated ACK conditions.
- **“If JDBC throws a timeout, it definitely didn’t commit.”** Errors on the reply path leave commit outcomes ambiguous client-side.
- **“Idempotency keys recover lost data.”** Keys handle duplicates and retries, not replacing durable storage or recovery.
- **“Measuring TPS alone suffices to pick the fastest mode.”** Compare latency, data-loss exposure, RPO/RTO, and node-failure behavior.

## 16. Self-Check Exercises

**Scenario 1.** An application enables early ack before flush. A transaction receives HTTP 201 and the host loses power before WAL syncs. After restart, the record is gone. What trade-off occurred, and why can't HTTP 201 be treated as a power-loss promise unless the API contract specifies it?

**Scenario 2.** The database flushed WAL locally and ACKed the client. The primary is permanently lost, and a lagging replica lacking full WAL is promoted. Post-failover, the order is missing. Did local durability guarantee the data would appear on the promoted replica?

**Scenario 3.** A team enables `synchronous_commit = remote_write` in PostgreSQL and assumes an ACK means the standby `fsync`ed the WAL. Is this understanding accurate?

**Scenario 4.** A workflow sends an email only after DB commit. Commit returns, yet immediately afterward the primary crashes and loses the transaction under weak durability settings. Does an outbox guarantee once-only email delivery and recover the transaction?

**Scenario 5.** Java calls `commit()`; the server writes successfully yet the network breaks before the reply returns. Should the client mint a new `operation_id` to retry or reuse the original identifier? When checking against a replica, what must be watched?

**Scenario 6.** An application wants RPO=0 for ACKed transactions upon total single-node loss while keeping p99 commit latency very low. Which factors must be discussed and measured before choosing an architecture?

**Suggested Answers:**

1. That is the risk of **asynchronous/early commit acknowledgement**: speed traded against losing recent pre-flush commits. HTTP 201 carries only the guarantees engineered and published by the system.
2. **No.** Local flush protects within the local storage domain; matching sync conditions and proper failover are needed to preserve commits across primary loss.
3. **No.** `remote_write` does not equal `remote_flush`; inspect OS writes vs. flushes on the standby.
4. **No.** An outbox is only as durable as the transaction holding it; external sending still needs idempotency and reconciliation.
5. Reuse the **same operation ID**, look up/retry per idempotency contract. A lagging replica returning "not found" does not prove the primary never committed.
6. Define fault domains and RPO/RTO, quorum/synchronous ACK rules, network distance, p95/p99 budgets, storage `fsync`, cost, and write availability impact when replicas/quorum are missing; verify via real failover tests.

## Conclusion

**Fast acknowledgement** shortens user wait times by skipping or relaxing synchronization conditions, yet can widen **the window of acknowledged data lost** upon failure. **Stronger durable acknowledgement** requires waiting for WAL flushes, replica flushes/applies, or distributed commit protocols matching the tolerated failure scope, incurring costs in I/O, network, latency, and sometimes availability.

When designing persistence in Java, never choose a policy solely by how fast `commit()` runs. Specify exact ACK meanings, tolerated failure classes, RPO/RTO, post-failover data sources, retry strategies using operation identifiers, and backup restorability. Only guarantees that can be **measured and verified after failures** allow making sound trade-offs for the business.
