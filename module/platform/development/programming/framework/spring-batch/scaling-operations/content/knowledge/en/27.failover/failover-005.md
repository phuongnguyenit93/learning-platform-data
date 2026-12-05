# Database Failover in Spring Batch: Restoring Connectivity Without Losing Data Correctness

## 1. Problem and Objectives

A Spring Batch job reads 5 million transactions, split into 16 partitions running across 4 workers. While the job is writing data, the **primary database** loses power and the HA system fails over to a standby. Within tens of seconds, the application can connect again. However, nobody knows whether a worker's final transaction **committed on the old primary**, or whether `JobRepository` metadata still reflects the true processed state.

That is the challenge of **database failover** in distributed batch systems: it is not enough for the DB endpoint to come back online—you must also preserve **result correctness, restartability, and cross-resource consistency**.

This lesson belongs to the **Failover** chapter of module `SPRING_BATCH_SCALING_OPERATIONS`. The module focuses on scaling Spring Batch for large workloads using multi-threaded steps, parallel steps, partitioning, and distributed processing models, while measuring bottlenecks, ensuring thread safety, handling retry/restart, and selecting architectures within real resource budgets. In this context, failover is an architectural and operational problem spanning **the database, JDBC pools, `JobRepository`, workers, middleware, and schedulers**.

After this lesson, you will be able to:

1. Distinguish **database failover** from **failback**, **`JobInstance` restart**, **SQL retry**, and **worker failover**.
2. Identify failure windows when losing the primary, especially **commit outcome unknown**.
3. Design metadata and business DBs with explicit RPO/RTO, replication, leader fencing, and an endpoint routing writes strictly to a valid primary.
4. Configure PostgreSQL JDBC + HikariCP to recover via **new connections**, without expecting old transactions to continue.
5. Design Spring Batch restarts, reader checkpoints, idempotent writers, and post-incident reconciliation.
6. Build a runbook and failover test suite verifiable with concrete metrics.

> **Version scope:** examples target Spring Batch **5.2.x**, Spring Boot 3.x, Java 17+, PostgreSQL, and pgJDBC. Transaction and failover principles apply across many RDBMSs, though SQL statements, leader election, JDBC property names, and RPO/RTO depend on the specific product. PostgreSQL administrative snippets here are for illustration and observation only; **promote/fence** actions must be executed by an authorized HA mechanism.

## 2. Five Easily Confused Concepts

| Concept | What Happens | What Is Not Automatically Guaranteed |
| --- | --- | --- |
| **Database failover** | Old primary stops serving; an eligible standby is promoted to new primary | In-flight JDBC transactions migrate or commit outcomes become known |
| **Database failback** | Returning workload to the previous node after maintenance via an HA procedure | That the old node can safely resume primary role before syncing |
| **JDBC reconnect** | Connection pool/driver opens a **new** connection to an active endpoint | Old transactions continue, or session state/prepared cursors survive |
| **Spring Batch restart** | A new `JobExecution` resumes the same `JobInstance` from valid metadata state | That external non-metadata side effects are never repeated |
| **Business retry/reconciliation** | Verifying outcomes then retrying unconfirmed work | That the DB or broker automatically provides end-to-end exactly-once |

Two separate questions must be answered post-failover:

- **Availability:** can the application open new connections and write safely to a valid primary?
- **Correctness:** are business data and checkpoints consistent—especially for transactions disconnected right at `COMMIT`?

Never treat a passing DB health check as answering both.

## 3. Spring Batch Architecture Under Database Failover

```mermaid
flowchart TB
    S["Scheduler / JobLauncher"] --> M["Manager JVM / Spring Batch JobRepository client"]
    M --> W1["Worker A"]
    M --> W2["Worker B"]
    M --> W3["Worker C"]
    M --> W4["Worker D"]
    M --> CM["Batch metadata DataSource / pool"]
    W1 --> CB["Business DataSource / pool"]
    W2 --> CB
    W3 --> CB
    W4 --> CB
    CM --> EP1["Metadata DB writer endpoint"]
    CB --> EP2["Business DB writer endpoint"]
    EP1 --> P1[("Metadata primary")]
    P1 -. "WAL / replication" .-> R1[("Metadata standby")]
    EP2 --> P2[("Business primary")]
    P2 -. "WAL / replication" .-> R2[("Business standby")]
    H["HA controller: health, quorum, fencing, promotion"] -.-> P1
    H -.-> R1
    H -.-> P2
    H -.-> R2
```

This is a **logical diagram**; it does not require metadata and business DBs to live on separate clusters. In practice, three layouts exist:

| Layout | Advantages | Risks / Caveats |
| --- | --- | --- |
| **Metadata and business tables on the same DB/cluster** | Shared HA domain; can share a local transaction if using the same `DataSource` and truly participating in one TX | Metadata and write workload contend for resources; transaction boundaries still need verification |
| **Two separate DBs/clusters** | Isolates load, blast radius, and permissions; scales independently | Non-simultaneous failovers, differing RPOs; metadata and business commits are not atomic |
| **Shared metadata DB, multiple business DBs/shards** | Fits multi-tenant or partitioned workloads | Workers must resolve shard ownership; each DB has its own failover state; multi-source reconciliation |

In **remote partitioning**, workers own `StepExecution`s and access the shared logical `JobRepository` by design. In **remote chunking**, the manager typically holds Batch metadata and exchanges `ChunkRequest`/`ChunkResponse` with workers via a broker, while workers run their own business DB transactions. Metadata DB failover and business DB failover affect these two models differently.

### 3.1. Critical System Boundaries

```text
Manager:
    JobRepository TX     -> BATCH_JOB_EXECUTION / BATCH_STEP_EXECUTION
    ChunkRequest publish -> Broker request queue (if remote chunking)

Worker:
    Business DB TX       -> target tables / operation ledger
    Broker request ACK   -> confirms a delivery
    ChunkResponse publish-> Broker reply queue

No default local transaction spans all four steps.
```

Even when both connections share the bean name `dataSource`, transactions in worker processes and the manager process remain independent. `@Transactional` on the manager cannot roll back a `COMMIT` that already succeeded on a worker.

## 4. Failure Modes to Distinguish

| Failure | What the Client Sees | Appropriate Outcome |
| --- | --- | --- |
| Primary DB dies before receiving transaction | Connection error right at begin/query | Transaction never started; needs a new connection |
| Primary dies **mid-SQL execution** | `SQLException`, timeout, connection reset | Transaction likely rolls back; verify against actual boundaries |
| Primary dies **after processing COMMIT but before returning ACK** | Client hits socket error/timeout on `commit()` | **Commit outcome unknown**; do not assume rollback |
| Lagging replica gets promoted | New primary lacks some WAL committed on old primary | **Data loss within actual RPO** under async replication |
| Two nodes both accept writes | Divergent data histories, split-brain | Requires fencing and selecting one valid primary; never silently auto-merge |
| DB recovers while pool holds stale sockets | First query fails, connection validation fails | Evict/recreate connections, retry at a safe boundary |
| Metadata DB fails while business DB stays healthy | Workers may have written while `JobRepository` missed checkpoints | Audit, idempotency, and execution recovery |
| Business DB fails while metadata DB stays healthy | Step may fail/rollback while status still updates | Restart after verifying transaction and input state |

**Commit outcome unknown** cannot be resolved from exception types alone. Receiving `SQLTransientConnectionException` or `SQLRecoverableException` (depending on driver/context) does not reveal whether the old primary durably committed `COMMIT`. Only **business operation IDs + commit-state inspection** provide grounds to decide between replay and investigation.

## 5. RPO, RTO, and Replication: Choose Before Scaling

- **RPO (Recovery Point Objective):** maximum acceptable data loss after failover, governed by confirmed checkpoint/commit points and replication mode.
- **RTO (Recovery Time Objective):** target time until service safely resumes, including failure detection, promotion, routing switchover, reconnect, and job recovery.
- **Replication lag:** WAL/commits not yet replayed or confirmed by the standby at a given instant.

Suppose a job writes 2,000 rows/second into the business DB. If effective RPO during an async standby promotion is 8 seconds, **roughly 16,000 recent records could be lost** at that rate—merely a risk estimate, not a deterministic figure. In reality, transaction size, commit batching, WAL position, and replication lag determine exact loss.

### 5.1. Asynchronous PostgreSQL Streaming Replication

PostgreSQL streaming replication defaults to **asynchronous** unless synchronous standbys are configured. The primary can acknowledge `COMMIT` before standbys receive or replay WAL; upon an abrupt failover, client-acknowledged transactions may be absent from the new primary.

Thus, never assume "once the new primary is up, all prior `COMMIT`s are intact." On the metadata DB, losing recent checkpoints can roll `JobRepository` backward; on the business DB, changes already observed downstream can disappear.

### 5.2. Synchronous Replication

Synchronous mode can require commits to wait until one or more standbys acknowledge WAL per `synchronous_standby_names`/`synchronous_commit`. Levels like `remote_write` and `remote_apply` carry different guarantees; never assume unconditional RPO=0 just because a "sync" flag is turned on.

Trade-off: higher commit latency and dependence on standby availability. If no eligible synchronous standby is available, write transactions can block per configuration—sometimes systems intentionally prioritize **correctness and durability** over always accepting writes.

### 5.3. Split-Brain Is a Data Corruption Bug, Not Just an Uptime Issue

When promoting a standby, you must **fence the old primary** (revoke write access, isolate network/storage, or enforce administrative isolation) so two primaries never accept writes concurrently. If the old primary resumes serving, two WAL histories diverge. DNS updates or JDBC timeouts alone do not prevent split-brain.

An HA setup typically relies on a controller/consensus/quorum or managed service to handle leader election and fencing. Spring Batch **does not perform leader election or PostgreSQL promotion** on behalf of database infrastructure.

## 6. Designing Safe DB Endpoints for Manager and Workers

A sound HA model avoids hardcoding "which node is primary" in manually edited configs. Options include:

- **A single write endpoint** managed by an HA proxy/service, routing strictly to the valid primary post-fencing.
- **Multi-host pgJDBC URL** with `targetServerType=primary` so the driver selects the writable host when opening new connections.
- **A cluster manager** (such as an organization-approved PostgreSQL HA solution) controlling promotion, leader leases, fencing, and endpoint updates.

Whenever an application writes metadata or business data, **never let it connect arbitrarily to a read-only standby**. Never point `JobRepository` at a read-only replica just because the replica is reachable: the repository requires `INSERT/UPDATE` access for `JobExecution`, `StepExecution`, `ExecutionContext`, and sequences.

### 6.1. Multi-Host pgJDBC URL

Example URL for a two-node PostgreSQL cluster:

```text
jdbc:postgresql://pg-a.internal:5432,pg-b.internal:5432/batchdb?targetServerType=primary&connectTimeout=5&socketTimeout=60&hostRecheckSeconds=5
```

Parameter breakdown:

| Component | Meaning / Limitation |
| --- | --- |
| `pg-a,pg-b` | Driver tries listed endpoints when opening **new connections** |
| `targetServerType=primary` | Selects only a host verified writable by the driver; **never falls back** to read-only standby |
| `connectTimeout=5` | Timeout for establishing connection (in seconds, per pgJDBC), not full job recovery time |
| `socketTimeout=60` | Socket operation timeout (seconds); can abort long queries—tune to workload |
| `hostRecheckSeconds=5` | Duration the driver caches host role before rechecking; does not mean failover finishes in 5 seconds |

In pgJDBC, unless `loadBalanceHosts` is enabled, hosts are generally tried in URL order. The driver verifies primary/secondary status for new connections. **An already-active connection is never "migrated" to the new primary** when it drops; its JDBC transaction, cursors, and session state are lost and a new connection must be opened.

Driver-side host selection **does not replace fencing**. If an old primary still accepts writes during split-brain, clients on another network segment might connect to the wrong primary. Resume Batch only after the HA controller confirms **one single write primary**.

### 6.2. Spring Boot 3.x + HikariCP: Reference Configuration

```yaml
spring:
  datasource:
    url: jdbc:postgresql://pg-a.internal:5432,pg-b.internal:5432/batchdb?targetServerType=primary&connectTimeout=5&socketTimeout=60&hostRecheckSeconds=5
    username: ${DB_BATCH_USER}
    password: ${DB_BATCH_PASSWORD}
    hikari:
      pool-name: batch-metadata-pool
      maximum-pool-size: 12
      minimum-idle: 2
      connection-timeout: 10000
      validation-timeout: 3000
      max-lifetime: 1200000
      keepalive-time: 120000
      initialization-fail-timeout: 1
  batch:
    jdbc:
      initialize-schema: never
```

This illustrates a **single `DataSource`**, appropriate when metadata uses `spring.datasource`. If the application uses **two `DataSource`s** (metadata and business), configure separate pools, wire `@BatchDataSource` or `JobRepository` explicitly, and bind the right transaction manager to each. Do not copy the block above and assume both databases are protected.

HikariCP parameter notes:

- `connection-timeout`: time to wait for a connection from the pool, in **milliseconds**. This is not the JDBC connect timeout.
- `validation-timeout`: timeout for connection liveness validation; must be shorter than `connection-timeout`.
- `max-lifetime`: maximum lifetime of a pooled connection; **in-use** connections are not yanked out of active transactions solely upon aging out.
- `keepalive-time`: probes **idle connections** to keep them alive; does not substitute for reconnecting after DB failover.
- `initialization-fail-timeout`: governs pool behavior at startup. This value is illustrative; if Batch **cannot operate without the metadata DB**, most systems prefer failing startup/readiness rather than running in a fake "degraded" mode.
- `maximum-pool-size`: must fit within PostgreSQL's connection limit across **all apps and workers**—do not simply maximize it.

**These values are not a "universal HA preset."** For example, `socketTimeout=60` aborts SQL statements running longer than 60 seconds; workloads running `COPY` or long cursors need appropriate tuning. Align timeouts with your RTO/latency budget while avoiding premature aborts of valid transactions.

In multi-node deployments, `spring.batch.jdbc.initialize-schema=never` prevents multiple nodes from racing DDL at startup. Deploy metadata schemas via versioned migrations; `DB availability` does not mean schema compatibility.

### 6.3. When Should the Pool Be Refreshed?

After the HA controller promotes and routes to a valid primary:

1. Stale connections pointing to the dead primary may error immediately upon use.
2. HikariCP normally validates and evicts broken connections, creating fresh ones via pgJDBC/endpoint.
3. The system may require **soft eviction / pool refresh** if routing infrastructure holds stale sessions or flips roles mid-session (executed through controlled operational tooling).
4. Never forcibly purge active sessions/connections before confirming the old primary is fenced; doing so increases `commit outcome UNKNOWN` transactions.

After reconnecting, verify **actual read-write capability** using a probe query over the same connection path and a controlled permission-appropriate write—not merely an open TCP port.

### 6.4. Health Checks Are Not Business Outcomes

Verification levels:

| Check | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| TCP connect to DB endpoint | Something listens on that port | That it is the right primary or writable |
| `SELECT 1` | A read query can execute | That the metadata schema is writable or prior TX outcomes are known |
| `SELECT pg_is_in_recovery()` | Whether the PostgreSQL node is in standby/recovery vs. primary at query time | That no split-brain exists elsewhere |
| Write privilege + schema + sequence check | App can perform fresh metadata writes | That prior business operations weren't lost or duplicated |
| Reconciling operation ledger + `JobRepository` | Evidence of durable commits and checkpoints | That systems outside the DB are consistent |

Because failover includes transitional role changes, enable manager readiness only once **a valid primary, accessible metadata schema, and minimum dependencies are ready**. Never let a scheduler launch new jobs purely because a brief probe succeeded with `SELECT 1`.

## 7. `JobRepository` When the Primary Database Disconnects

Spring Batch stores `JobInstance`, `JobExecution`, `StepExecution`, and `ExecutionContext` in the JDBC `JobRepository`. This is **restart metadata**, not an expendable cache to wipe during a DB outage.

Key commit points to note:

1. The repository creates a `JobExecution` on job launch.
2. Steps are created and update `STATUS`, counters, and contexts at lifecycle and chunk boundaries.
3. The repository uses transactions and optimistic locking via `VERSION` to detect concurrent updates.
4. When a manager or worker process dies abruptly, a `JobExecution` or `StepExecution` may remain `STARTED` because nothing updated its terminal status.

If the metadata DB fails over **asynchronously with WAL loss**, a previously reported checkpoint may not exist on the new primary. On job restart, readers may resume from an earlier offset; if writers aren't idempotent, side effects can run twice.

### 7.1. Tables to Inspect

| Table | Why Inspect After Failover |
| --- | --- |
| `BATCH_JOB_INSTANCE` | Identify logical job via identifying `JobParameters` |
| `BATCH_JOB_EXECUTION` | See whether prior attempt ended `FAILED`, `STARTED`, `STOPPED`, or `COMPLETED` |
| `BATCH_STEP_EXECUTION` | Read/write/commit/rollback counts and per-step/partition status |
| `BATCH_JOB_EXECUTION_PARAMS` | Avoid restarting the wrong `JobInstance` due to changed identifying params |
| `BATCH_JOB_EXECUTION_CONTEXT` | Inspect job-level state such as manifest/watermarks |
| `BATCH_STEP_EXECUTION_CONTEXT` | Inspect reader checkpoints, partition bounds, and step state |

**There is no built-in `BATCH_CHUNK` table** tracking every chunk. Metadata alone never proves a payment was debited strictly once, and `READ_COUNT/WRITE_COUNT` may diverge from real business mutations after replays.

### 7.2. Leftover `STARTED` After Crash: Never Blind-Restart

Spring Batch **5.2** documents that when a process is killed or a machine crashes, the repository may not know the job terminated and leave `STATUS=STARTED`; such an execution cannot simply restart like a `FAILED` execution. Your recovery runbook must:

- Confirm the old process/controller is **definitely no longer running**; fence old schedulers/managers if needed.
- Verify how far the business DB committed and which requests/replies remain in flight.
- Confirm `ExecutionContext` remains valid and the read source still matches the original snapshot/manifest.
- With proper authorization and evidence, **select the recovery policy for the stale execution** using Spring Batch 5.2 tooling/procedures; the 5.2 docs note that marking `FAILED` or `ABANDONED` is an operational/business decision, not something to automate recklessly.
- Restart **the same `JobInstance`** only once restartability data is verified; otherwise run a dedicated rerun/compensation workflow instead of creating a new `JobInstance` to "bypass the error."

**Never arbitrarily edit `STATUS`, `VERSION`, `WRITE_COUNT`, or serialized context in SQL to force a rerun.** If metadata adjustment is ever required by an approved runbook, inspect job and step states together, archive originals, confirm zero live writers exist, and keep execution under accountable operational control.

### 7.3. `JobParameters` Are Part of the Restart Decision

Suppose job `settleOrders` has identifying parameters:

```text
businessDate=2026-11-26
tenantId=7
snapshotId=manifest-v3
```

Restart with the **exact same** three identifying values if they were configured as identifying `JobParameters`. If a scheduler generates a fresh identifying `runId=UUID` on every launch, Spring Batch creates a brand-new `JobInstance` and **ignores old checkpoints**. The new job may reprocess every record even though the prior run already committed part of them.

When business truly requires rerunning a `COMPLETED` workload, treat it explicitly as a new rerun/version or reconciliation/compensation—never misuse random parameter changes as a failover mechanism.

### 7.4. Two Parallel Launches After Failover

If schedulers A and B both notice the DB recover and launch `settleOrders` with identical identifying parameters, `JobInstance`/`JobExecution` contention can occur. `JobRepository` uses transactions and isolation during metadata creation; however, **two schedulers must still be prevented from causing duplicate business effects**, especially if an old process hasn't fully stopped.

Do not rely solely on an in-RAM mutex per JVM. Use scheduler/leader election infrastructure with fencing or single-owner launch semantics, backed by writer-level idempotency.

## 8. The Hardest Window: `COMMIT` Status Unknown

Suppose a worker executes SQL updates and calls `Connection.commit()`:

```text
Worker                          PostgreSQL primary
   |  BEGIN                          |
   |-------------------------------->|
   |  UPDATE/INSERT...               |
   |-------------------------------->|
   |  COMMIT                         |
   |-------------------------------->|
   |                          WAL flush / commit
   |                             X  primary / network failure
   |  Socket timeout / connection reset
   |<--------------------------------|
   |
   |  Worker never receives COMMIT ACK
   |  => Unknown whether transaction committed or rolled back.
```

At this moment, at least three possibilities exist:

1. Primary died **before** committing durably; no business write occurred.
2. Primary committed, yet the response was lost; if that WAL reached a standby per HA guarantees, the new primary holds the change.
3. Primary committed, yet data **had not replicated**; under async failover, the new primary may lack the transaction even if the old primary confirmed commit to a client.

You cannot determine the truth from exception class or worker log timestamps. Retrying a raw `UPDATE balance = balance + 100` risks double-crediting; skipping retry risks dropping a posting.

### 8.1. Three-State Outcome Contract

For each business operation, distinguish:

| State | Meaning | Action |
| --- | --- | --- |
| **CONFIRMED_COMMITTED** | Durable proof exists that the operation committed on the currently recognized data store | Do not reapply the side effect |
| **CONFIRMED_NOT_APPLIED** | Per verified business rules and authoritative source, the operation definitely has not been applied | Safe to execute initially / proceed |
| **UNKNOWN** | Unverifiable due to failover, replication gap, or external side effect | Halt blind replay; reconcile, quarantine, or escalate for business decision |

**A simple `SELECT COUNT(*)` is not always sufficient.** If the old transaction wrote to a lost primary and also called an external banking API, the absence of a ledger row on the new primary **does not prove the API wasn't called**. Query the external system by idempotency key or consult an independent audit log.

### 8.2. Idempotent Writer and Ledger in the Same Transaction

For DB-only logic, a strong design persists **an operation marker and the side effect inside the same database transaction**. When replayed on the active primary, the unique key blocks re-applying the mutation if the earlier transaction persisted.

Suppose business logic adds/subtracts `delta` on an account balance in PostgreSQL:

```sql
CREATE TABLE account_balance (
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    balance NUMERIC(20,2) NOT NULL,
    PRIMARY KEY (tenant_id, account_id)
);

CREATE TABLE applied_delta (
    operation_id VARCHAR(100) PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    account_id BIGINT NOT NULL,
    delta NUMERIC(20,2) NOT NULL
);
```

`operation_id` is a **stable logical business ID** assigned by the application (such as a fixed source event ID)—not `STEP_EXECUTION_ID` or `JMSMessageID`. An event with the same business meaning must preserve the same operation ID across retries, restarts, and failovers. Reusing an operation ID with a different amount or account is a **contract violation**, never silently treated as a valid duplicate.

### 8.3. Spring Batch Worker Writer Using `TransactionTemplate`

The example below uses Spring Batch 5.2, Spring JDBC, and Java 17. `businessJdbcTemplate` and `businessTransactionManager` must share **the same PostgreSQL `DataSource`**. The processor in this example must **produce zero side effects**; the transaction encompasses all data mutations inside the writer.

```java
import java.io.Serializable;
import java.math.BigDecimal;
import org.springframework.batch.item.ItemWriter;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;

record AccountDelta(
        String operationId,
        long tenantId,
        long accountId,
        BigDecimal delta
) implements Serializable {}

@Configuration
public class SafeBusinessWriterConfig {

    record StoredOperation(
            long tenantId, long accountId, BigDecimal delta) {}

    @Bean
    public ItemWriter<AccountDelta> accountDeltaWriter(
            @Qualifier("businessJdbcTemplate") JdbcTemplate jdbc,
            @Qualifier("businessTransactionManager")
            PlatformTransactionManager businessTx) {

        TransactionTemplate tx = new TransactionTemplate(businessTx);
        return chunk -> tx.executeWithoutResult(status -> {
            for (AccountDelta item : chunk.getItems()) {
                if (item.operationId() == null ||
                    item.operationId().isBlank() ||
                    item.tenantId() <= 0 || item.accountId() <= 0 ||
                    item.delta() == null) {
                    throw new IllegalArgumentException("Invalid operation");
                }

                int claimed = jdbc.update("""
                    INSERT INTO applied_delta
                      (operation_id, tenant_id, account_id, delta)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (operation_id) DO NOTHING
                    """, item.operationId(), item.tenantId(),
                    item.accountId(), item.delta());

                if (claimed == 1) {
                    int updated = jdbc.update("""
                        UPDATE account_balance
                        SET balance = balance + ?
                        WHERE tenant_id = ? AND account_id = ?
                        """, item.delta(), item.tenantId(),
                        item.accountId());
                    if (updated != 1) {
                        throw new IllegalStateException(
                            "Account not found or invalid owner");
                    }
                } else {
                    StoredOperation old = jdbc.queryForObject("""
                        SELECT tenant_id, account_id, delta
                        FROM applied_delta
                        WHERE operation_id = ?
                        """,
                        (rs, rowNum) -> new StoredOperation(
                            rs.getLong("tenant_id"),
                            rs.getLong("account_id"),
                            rs.getBigDecimal("delta")),
                        item.operationId());

                    if (old == null ||
                        old.tenantId() != item.tenantId() ||
                        old.accountId() != item.accountId() ||
                        old.delta().compareTo(item.delta()) != 0) {
                        throw new IllegalStateException(
                            "Same operation ID with different payload");
                    }
                    // Valid duplicate: skip updating balance again.
                }
            }
        });
    }
}
```

**Why does this pattern tolerate replay?**

- `applied_delta.operation_id` has a unique constraint, so concurrent workers cannot commit two markers for the same operation.
- Every new transaction attempts to insert the marker first. If already committed, the code verifies the original payload and **skips updating `account_balance`**.
- If the marker inserts yet the balance update fails, **the whole transaction rolls back**, leaving no "done" marker for unfinished work.
- If connectivity drops **after DB commit but before JDBC receives ACK**, the worker doesn't know the outcome. On reconnect and replay, the unique marker (if present on the active primary) prevents double-applying the delta.
- If async failover **lost both the marker and the account update** in that database, replay cleanly recovers the operation on the new primary; however, for **external side effects that already ran**, this pattern **is insufficient**—reconcile the external system.

This is a transaction-focused teaching snippet rather than a complete `Job`/`Step` setup. Define business datasource/transaction manager beans accurately in your app. When running inside a chunk-oriented `Step` that already opens a transaction on **the same resource**, `TransactionTemplate` with default `REQUIRED` joins the existing transaction rather than opening an isolated one; understand propagation and do not carelessly add `REQUIRES_NEW`.

In this snippet, `AccountDelta` is a package-private record alongside the configuration class for illustration. When managers and workers share DTOs across modules/packages, place the record in a **`public` `AccountDelta.java` file** and keep payload/serializer versions compatible.

### 8.4. Never Retry `COMMIT` on a Broken Connection

A broken connection no longer holds a valid transaction context. Never call `commit()` again on that socket or guess the outcome. Handle it as follows:

1. Mark the operation outcome **UNKNOWN** if failure occurs near commit time.
2. Let the pool evict the broken connection; open new connections strictly to the primary confirmed by the HA controller.
3. Look up the operation marker and business data under a consistent snapshot on the new primary.
4. **Retry the entire logical operation** through the idempotent writer only when policy guarantees safety.
5. If external side effects or unverified replication loss exist, route to manual inspection/compensation rather than guessing.

**Never enable blind infinite retries on all `SQLException`s.** Some errors are permanent syntax/constraint/data-quality failures; some are transient network/lock timeouts; commit-outcome-unknown requires a **decision protocol**, not backoff alone.

## 9. Failover and Reader/Checkpoint Correctness

Beyond writers, readers are affected too:

- `JdbcCursorItemReader` holds an open cursor/connection while reading. DB failover breaks the cursor and fails the step; **no standard mechanism keeps a JDBC cursor alive across primary promotion**.
- `JdbcPagingItemReader` can reopen queries, yet if the dataset mutates or ordering isn't deterministic, old checkpoints can point to wrong keys/offsets.
- File-based readers may not query the business DB, yet their checkpoints in `JobRepository` can still roll back or disappear on metadata failover.

### 9.1. Inputs Must Be Stable for Restart

Anti-pattern:

```sql
SELECT id
FROM orders
WHERE processed = FALSE
ORDER BY id;
```

If workers already marked rows `processed=TRUE`, the reader's source set shifts after failover. Restoring checkpoint `currentItemCount=1000` and skipping the first 1,000 rows of **the new result set** skips thousands of records.

Switching to a fixed boundary makes reasoning deterministic:

```sql
SELECT id
FROM orders
WHERE tenant_id = :tenantId
  AND snapshot_id = :snapshotId
  AND id >= :startInclusive
  AND id < :endExclusive
ORDER BY id;
```

Here `snapshot_id` must represent an **actually created and managed snapshot/manifest**, not a nominal label. If rows inside the snapshot can still be edited or deleted, immutability is broken. For keyset paging, checkpointing by the last seen key works well, though rules are still needed if new IDs can be inserted inside the window.

### 9.2. Metadata Checkpoint Lost While Business Data Survives

If `JobRepository` and business DB run on **two separate clusters**:

```text
T1 Business DB COMMITs items 1..1000.
T2 Metadata DB writes checkpoint = 1000.
T3 Metadata primary dies; async standby missed checkpoint T2.
T4 Manager restarts; checkpoint on new metadata primary is only 900.
T5 Worker may reprocess items 901..1000.
```

This is why **idempotent writers** are mandatory even when readers/steps are configured cleanly for restart. Do not conclude metadata is "corrupt" merely because it lags behind the business DB; differing RPOs cause divergence. Reconcile before restart and permit controlled replay.

### 9.3. Business Data Lost While Metadata Keeps the Newer Checkpoint

The reverse direction is far more severe:

```text
T1 Business DB COMMITs items 1..1000 on old primary.
T2 Metadata checkpoint = 1000 persists durably on another cluster.
T3 Business primary dies; async standby holds data only through item 900.
T4 Manager restarts from checkpoint 1000.
T5 Items 901..1000 may be silently skipped altogether.
```

**Idempotency cannot fix this gap**, because items 901..1000 are never replayed. You need **independent reconciliation** between the source manifest and the data/operation ledger on the new primary, plus a repair/backfill job for missing items. If business RPO cannot tolerate this risk, strengthen durability/synchronous commit guarantees or adopt versioned dataset publishing.

## 10. Impact Across Spring Batch Scaling Models

### 10.1. Single-JVM Multi-Threaded Step

Multiple threads share one pool and one logical `StepExecution`. During DB failover, threads fail concurrently: some committed earlier chunks, some are rolling back, and some drop mid-commit.

- Never let individual threads launch **new `JobInstance`s** to continue, as that fragments checkpoints and chunk ownership.
- Readers, processors, and writers must be thread-safe when shared; stateful readers can lose restart correctness when concurrent threads mutate read positions.
- Pool exhaustion during HA role switchover can trigger simultaneous thread timeouts; retries need backoff/jitter and concurrency caps to avoid a **reconnect storm**.

### 10.2. Parallel Steps

Parallel steps run independent transactions and state. If Step A reached `COMPLETED` while Step B failed during DB role switchover, retrying the job does not automatically roll back Step A. Spring Batch restart flows skip completed steps per valid metadata, yet already-committed side effects require reconciliation if metadata and business DB RPOs differ.

### 10.3. Local/Remote Partitioning

The manager slices `ExecutionContext` into stable partitions (ID ranges, files, tenants). Worker steps maintain their own transaction/chunk checkpoints in `JobRepository`.

During failover:

1. Active workers can lose connections and fail chunks.
2. `StepExecution` may remain `STARTED` if a worker dies before persisting failure status.
3. No other worker or manager may rerun **the same partition** until the previous owner is confirmed stopped/fenced.
4. On restart, keep the exact `partitionName → scope` mapping and source snapshot. **Never recompute `MIN/MAX` or change `gridSize` arbitrarily** to compensate for a failed node.
5. If a worker commits to the business DB and loses its checkpoint, replay can happen; idempotent writers are mandatory for sensitive side effects.

With remote partitioning, the metadata repository must be **consistently visible** to all components per framework design. Each worker using its own private in-memory H2 is not a durable distributed `JobRepository`.

### 10.4. Remote Chunking

The manager dispatches `ChunkRequest<T>` over a request queue; workers write to the DB and return `ChunkResponse`. This introduces additional checkpoints: **broker delivery ACK**, **DB commit**, **reply publish**, and **manager reply ACK**. Worker-side DB failover can cause:

```text
Broker -> Worker A: ChunkRequest(seq=17)
Worker A -> Business DB: COMMIT (outcome unclear due to failover)
Worker A -> Broker: unACKed / reply not yet sent
Broker -> Worker B: redelivers seq=17
Worker B -> New Business DB: checks idempotency then handles
Worker B -> Manager: ChunkResponse(seq=17)
```

A request can be redelivered **even though Worker A committed**. If `ChunkResponse` is lost or lands in an in-memory `QueueChannel` before the manager crashes, `JobRepository` misses the outcome too. Design for durable replies/recovery, accurate job/run correlation, idempotent writers, and stale request/reply filtering post-failover.

**Never let two managers compete on one shared reply queue** without selectors/routers ensuring responses reach the owning job. `JMSCorrelationID` or a `correlationId` header does not automatically target the right consumer when middleware runs competing consumers.

### 10.5. Remote Chunking Does Not Automatically Survive RPO Mismatch

If request/reply queues persist durably on a separate broker while **a business DB failover loses some commits**, the manager may have already received `ChunkResponse(success=true)` for data no longer present on the new primary. In this case, **replaying only requests without responses is insufficient**. Post-failover source-to-target reconciliation is mandatory whenever the business DB's RPO allows data loss.

## 11. Designing Restarts Around Three Data Truths

At recovery time, consult three sources of truth:

1. **Source manifest/snapshot:** logical operations that *should* exist.
2. **Business DB/operation ledger:** logical operations currently *committed* on the valid primary.
3. **JobRepository/broker:** what the framework and messaging layer *believe* is finished or pending.

Example reconciliation table:

| Source Manifest | Ledger on New Primary | Batch Metadata | Recommended Decision |
| --- | --- | --- | --- |
| Has op-001 | Has op-001, payload matches | `COMPLETED` | Do nothing |
| Has op-002 | Has op-002, payload matches | `FAILED` / older checkpoint | Allow **idempotent** replay to catch up metadata |
| Has op-003 | Missing op-003 | `FAILED` / uncheckpointed | Safe to rerun if no unreconciled external side effects exist |
| Has op-004 | Missing op-004 | `COMPLETED` / checkpoint passed | **Gap detected**; run repair/reconciliation job rather than checkpoint restart alone |
| Lacks op-005 | Has op-005 | Any | Possibly out-of-scope op or stale manifest; investigate ownership |
| Has op-006 | Uncertain due to external API timeout | Any | `UNKNOWN`; reconcile against external system via operation key |

**Never draw conclusions from just one of the three sources.** After an RPO mismatch, metadata can lead or lag behind business data. Sound designs store stable logical operation IDs, support comparing manifests against ledgers, and run controlled repairs.

### 11.1. Illustrative Reconciliation SQL (PostgreSQL)

Assume `batch_manifest(batch_key, operation_id)` and `applied_delta(operation_id,...)`. These are **custom business tables**, not built-in Spring Batch tables:

```sql
-- Operations required by manifest but missing markers on the
-- current primary business DB. Not sufficient alone to prove
-- external systems (e.g. banking APIs) never received side effects.
SELECT m.operation_id
FROM batch_manifest m
LEFT JOIN applied_delta a
  ON a.operation_id = m.operation_id
WHERE m.batch_key = :batchKey
  AND a.operation_id IS NULL
ORDER BY m.operation_id;
```

If manifest and ledger live in **two separate databases**, a direct SQL JOIN no longer spans the infrastructure; export snapshots or reconcile via a service/data store with explicit consistency rules. Never imply cross-database transactions simply by writing a JOIN.

### 11.2. Staging + Publish When Partial Data Cannot Be Exposed

One design writes worker outputs into a **staging dataset tagged with `batchRunId`**, verifies completeness and uniqueness once all workers finish, and flips a "current published version" pointer via **an appropriately atomic/transactional publish step**.

If failover occurs mid-job, staging data may be partial while consumers never see the incomplete version. Restart/reconcile staging before publishing. This does not eliminate DB failover or idempotency requirements, yet **greatly lowers the risk of exposing partial datasets**.

## 12. Database Failover Runbook for Batch Operations

A good runbook separates **immediate incident containment** from **relaunching jobs after data verification**. The steps below provide a reference framework—adapt them to your RPO/RTO and HA architecture.

### Phase A — Detect and Limit Blast Radius

1. Alert when DB writer endpoints stop accepting writes, connection errors surge, replication lag spikes, or `JobRepository` transactions fail.
2. Temporarily **close the new-job launch gate** (scheduler gate). Never let multiple schedulers start/restart a `JobInstance` concurrently while HA transitions roles.
3. Record timestamps, running jobs/partitions, `jobExecutionId`s, active containers/nodes, and pending chunks/requests.
4. Never blindly kill the entire cluster before the runbook scopes the boundary—indiscriminate kills create more `commit outcome UNKNOWN` transactions.
5. Classify: metadata DB failure, business DB failure, both, or an application-side network partition.

### Phase B — DB HA Controller Restores Write Authority

1. DBA/HA controller confirms the old primary can no longer accept writes (**fencing**).
2. Evaluate candidate replicas, WAL/replication positions, and maximum possible data loss.
3. Promote candidate via approved procedures; **never run `pg_promote()` manually just because an app timed out**.
4. Switch write endpoints/routes to the new primary. Verify zero split-brain.
5. Verify metadata schemas, sequences, migrations, and app privileges remain intact.
6. Restore backups/WAL archiving and provision a new standby; a single failover often leaves **a lone primary with no redundancy**.

### Phase C — Stabilize Connectivity Before Reopening Batch

1. Verify JDBC opens new connections from actual manager and worker networks/containers.
2. Confirm the serving node is primary; never allow repository writes against a replica.
3. Wait for HikariCP to evict stale connections or trigger a controlled pool refresh.
4. Monitor error rates, pool waiting threads, DB locks, CPU, WAL, and replication state.
5. Re-enable minimal verification traffic first; do not unleash full worker concurrency while the new DB warms caches/indexes or lacks a standby.

### Phase D — Reconcile and Decide on Restart

1. List affected `JobInstance`/`JobExecution`/`StepExecution` records and current metadata statuses.
2. Confirm **old executions truly stopped**; enforce leader/scheduler/worker ownership before restarting.
3. Inspect stale `STARTED` records and apply Spring Batch 5.2 metadata recovery procedures—never flip `STATUS` ad-hoc.
4. Compare source manifest against operation ledger and target data. Label items committed/not-applied/unknown.
5. Classify old broker requests/replies, redeliveries, and DLQs if using remote chunking.
6. If checkpoints are valid and writers are idempotent, restart **the exact `JobInstance`**; if the ledger lacks operations past the checkpoint, run dedicated repair/reconciliation.
7. Never auto-replay **UNKNOWN** operations if doing so risks duplicate external non-DB side effects.

### Phase E — Reopen Workload and Close Incident

1. Ramp worker concurrency gradually from low to target; monitor pools, lock waits, WAL, and broker backlogs.
2. Confirm job completion in metadata and **reconcile unique logical operation counts**.
3. Record actual RTO, observed RPO, recovered/unknown operation counts, and worker retry counts.
4. Rebuild standby capacity, run backup checks, and write the postmortem: root cause, fencing gaps, timeouts, and runbook updates.

**Decision gate:** "DB healthy" concludes Phase C; it **never replaces Phase D**. Relaunching jobs before knowing business commit state can cause harder-to-fix corruption than the original outage.

## 13. PostgreSQL and Spring Batch Monitoring SQL Post-Failover

The queries below are strictly for **observation**, not executing failover. On production DBs, run queries under appropriately scoped roles, and ensure monitoring tools know whether they are querying a primary or standby.

### 13.1. Check Node Role

```sql
SELECT pg_is_in_recovery() AS is_standby,
       current_setting('transaction_read_only') AS tx_read_only,
       current_database() AS database_name,
       inet_server_addr() AS server_ip,
       inet_server_port() AS server_port;
```

`pg_is_in_recovery() = true` normally indicates a standby/recovery node. `false` means the node **is not in recovery at query time**, yet does not alone prove it is the **sole valid cluster-wide primary**: fencing/quorum belong to the HA layer. A node reporting `transaction_read_only=off` inside a network partition may still be an isolated old primary forbidden from taking writes.

### 13.2. Inspect Standbys from Primary

```sql
SELECT application_name,
       client_addr,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn,
       write_lag,
       flush_lag,
       replay_lag
FROM pg_stat_replication
ORDER BY application_name;
```

`pg_stat_replication` is typically queried on the **primary** to inspect replication connections. `*_lag` columns can be `NULL` and not every connection reports full timing metrics; never interpret `NULL` as "zero lag." Right after promotion before a new standby connects, the query may return **zero rows**.

### 13.3. Inspect WAL Receive/Replay on Standby

```sql
SELECT pg_is_in_recovery() AS is_standby,
       pg_last_wal_receive_lsn() AS receive_lsn,
       pg_last_wal_replay_lsn() AS replay_lsn,
       pg_last_xact_replay_timestamp() AS last_replayed_commit_at;
```

`pg_last_xact_replay_timestamp()` can be `NULL` or look "very old" when **no new transactions have replayed recently**, even though the standby is fully caught up. Combine WAL LSNs, replication state, actual traffic, and HA controller signals to measure lag; never alert on timestamp alone.

Never invoke `pg_promote()` or manually edit `synchronous_standby_names` from an ordinary Batch dashboard. Those are cluster-wide actions belonging strictly inside authorized DBA/HA procedures.

### 13.4. Find `JobExecution`s Still `STARTED`

```sql
SELECT ji.JOB_NAME,
       je.JOB_INSTANCE_ID,
       je.JOB_EXECUTION_ID,
       je.STATUS,
       je.START_TIME,
       je.LAST_UPDATED,
       je.END_TIME
FROM BATCH_JOB_EXECUTION je
JOIN BATCH_JOB_INSTANCE ji
  ON ji.JOB_INSTANCE_ID = je.JOB_INSTANCE_ID
WHERE je.STATUS IN ('STARTING', 'STARTED', 'STOPPING')
ORDER BY je.LAST_UPDATED, je.JOB_EXECUTION_ID;
```

This is an **investigation list**, not a list of runs automatically cleared for restart. A job may still be alive with unchanged `LAST_UPDATED` during a long tasklet. Check actual processes, node owners, schedulers, and brokers before treating an execution as stale.

### 13.5. Inspect Affected Steps/Partitions

```sql
SELECT STEP_EXECUTION_ID,
       STEP_NAME,
       STATUS,
       READ_COUNT,
       WRITE_COUNT,
       COMMIT_COUNT,
       ROLLBACK_COUNT,
       LAST_UPDATED,
       EXIT_CODE
FROM BATCH_STEP_EXECUTION
WHERE JOB_EXECUTION_ID = :jobExecutionId
ORDER BY STEP_NAME, STEP_EXECUTION_ID;
```

In remote partitioning, `STEP_NAME` includes entries like `workerStep:partition0003`. In remote chunking, the manager aggregates counts from `ChunkResponse`s—do not expect a separate `StepExecution` per chunk request.

### 13.6. Dashboard Metrics to Track

| Group | Metrics | Warning Signs |
| --- | --- | --- |
| DB HA | Primary role, leader epoch, replication lag, standby count, WAL/disk | Zero standbys, lag/RPO over threshold, role mismatch |
| JDBC pool | Active/idle/pending connections, timeouts, validation failures | Reconnect storms, pool exhaustion post-promotion |
| Batch repository | Long-`STARTED` jobs/steps, update latency, optimistic lock failures | Hung metadata or competing execution owners |
| Business DB | Commits/rollbacks, deadlocks, lock waits, connection waits | Worker scale exceeding new primary capacity |
| Messaging | Request/reply ready/unacked, redeliveries, DLQ, reply timeouts | Remote chunking dropping responses or workers retrying endlessly |
| Correctness | Unique operation count, duplicate suppressions, missing manifest keys, unknown outcomes | Gaps or duplicate side effects post-failover |
| Recovery | Time to detect, fence, promote, reconnect, reconcile, resume | Distinguishing technical DB RTO from safe Batch RTO |

A successful DB role switchover does not mean all metrics instantly normalize: the new primary may start with **cold caches**, unstabilized index maintenance, missing standbys, and tighter connection limits.

## 14. Retry Rules for Connection and Transaction Errors

### 14.1. Classify Errors Before Retrying

| Error Class | Example | Policy |
| --- | --- | --- |
| **Pre-transaction** | Cannot open a new connection | Retry connection with bounded backoff/jitter |
| **Confirmed rollback** | Constraint/deadlock/serialization failure rolled back by DB | Retry **the full transaction** when transient and allowed by policy |
| **Commit outcome UNKNOWN** | Socket dropped during `commit()` | Reconcile logical operation; never blind-retry SQL |
| **Permanent data error** | Bad key, schema mismatch, invalid payload | Fail/skip per policy; never retry indefinitely |
| **No valid write primary** | Unfenced split-brain or unpromoted standby | Stop writing; never auto-fallback to replica |
| **Unrestartable metadata state** | Old `JobExecution` still `STARTED` | Operator recovery and state check before restart |

Never rely solely on SQLState class `08` (connection exception) to deem a retry safe; connection drops right at the **commit boundary** still leave uncertain outcomes.

### 14.2. Backoff and Avoiding Reconnect Storms

When a primary fails, 100 workers running 20 threads each can fire thousands of connection attempts within seconds, overwhelming the newly promoted primary.

Reference policy:

- Exponential backoff with **jitter** and bounded attempt limits.
- Circuit breaker / readiness gate halting new chunks whenever no valid primary exists.
- Route in-flight operations with unknown commit outcomes to **needs reconciliation**.
- Ramp worker concurrency gradually while monitoring DB `max_connections` and pool queues.
- Separate **connection retry** from **business operation retry**: reconnecting to the DB must not implicitly replay a monetary debit.

When using Spring Retry or Spring Batch retry, place policies at the right boundary. A `@Retryable` wrapping "DB write + send email" is unsafe if the email sends and then the DB errors. Keep external effects idempotent or behind an outbox.

### 14.3. Why `JobOperator` Restart Is Not SQL Retry

`JobOperator.restart(executionId)` (on eligible statuses) instructs Spring Batch to create a new execution for an **existing `JobInstance`** from metadata. It does not replay a failed SQL statement inside the old JDBC transaction. If metadata missed a final commit due to failover, restarting the job may reprocess items.

Safe restarts require:

1. Prior execution has a framework-eligible status or was recovered per runbook.
2. Reader checkpoints and input contexts remain valid.
3. Writers are idempotent, especially when transaction outcomes are uncertain.
4. Pending broker requests/replies are reconciled if using remote chunking.
5. Operations missing due to RPO mismatch are repaired; never treat restart alone as complete.

## 15. Controlled Database Failover Testing

Do not test only **stop/start database**. Tests must inject faults at exact **transaction instants** and compare data post-failover.

### 15.1. Test Setup

Staging environment includes:

- Two PostgreSQL nodes with an HA controller/replication approximating production behavior.
- A JDBC metadata `JobRepository`, a business DB, and realistic network/connection pool settings.
- A job processing **1,000 logical operations** from an immutable manifest, divided into 10 chunks or partitions per contract.
- A writer using unique `operationId`s and a transactional ledger table as in Section 8.
- Logging/tracing linking `JobInstanceId`, `JobExecutionId`, `chunkSequence` or `partitionName` to `operationId` and transaction milestones.

Never run failure injection on a production business DB. Verify backups/restores, synthetic datasets, and controllable replication/promotion beforehand.

### 15.2. Mandatory Fault Matrix

| Test Case | Simulated Fault | Mandatory Verification |
| --- | --- | --- |
| **A. Fail before BEGIN** | Cut primary before worker opens connection | Bounded connection retry occurs; no operation marker written |
| **B. Fail mid-SQL before COMMIT** | Drop connection halfway through chunk writes | Transaction rolls back or is classified UNKNOWN per evidence; no partial chunk violates contract |
| **C. Fail after COMMIT, before response** | Block commit ACK or cut network at that exact instant | Replay never applies the operation twice |
| **D. Metadata DB failover** | Keep business DB alive, lose final checkpoint | Restart/idempotency creates zero duplicates; metadata lag detected |
| **E. Business DB RPO lag** | Promote async standby before full WAL arrives | Manifest vs. ledger check detects missing ops even if Batch reports `COMPLETED` |
| **F. Hikari holds stale connections** | Switch primary while pool holds idle/active sessions | New connections hit right primary; stale ones evicted; no assumption old TX continues |
| **G. Simultaneous manager crash** | Kill manager while awaiting replies | Stale execution/replies detected without miscorrelating messages |
| **H. Worker crash while request unacked** | Stop worker after DB commit, before JMS ACK | Redelivery is idempotent; correlation and reply succeed |
| **I. Two schedulers resume together** | Both launch identical identifying parameters | No two managers run the same logical job improperly; zero duplicate effects |
| **J. Synchronous standby unavailable** | Lose synchronous replica | System preserves durability policy instead of silently degrading RPO |
| **K. Unfenced old primary** | Simulate network partition in test cluster | HA controller blocks dual write leaders; never test split-brain on real data |
| **L. Resume onto cold-cache new primary** | Ramp workers 2→4→8 | Latency and DB pool stay within limits; throughput stabilizes |

### 15.3. Verification After Every Run

Minimum checks:

1. **Count:** committed logical operations equal valid manifest items minus approved skips.
2. **Uniqueness:** zero duplicate committed side effects per `operationId`.
3. **Payload:** identical `operationId` always has identical tenant/account/amount, or mismatches are quarantined.
4. **Coverage:** zero lost operations even when metadata says step `COMPLETED`.
5. **Metadata:** `JobInstance`/`JobExecution`/`StepExecution`, contexts, and restart status match observed reality.
6. **Broker:** zero unowned or unassessed leftover requests/replies/DLQs.
7. **RPO/RTO:** measure actual operations lost/needing recovery and time from detection to **safe** resume—not just promotion time.

A test passing merely because `spring.datasource.hikari.connection-timeout` stops throwing exceptions **is insufficient**. True success is **data correctness after failover**.

### 15.4. Example Failover-Independent Idempotency Test

Before faulting the cluster, verify transactional replay safety of the writer:

```java
// Pseudocode test against staging PostgreSQL and a Spring context
// configured with accountDeltaWriter + businessJdbcTemplate.
AccountDelta operation =
    new AccountDelta("payment-event-123", 7L, 9001L,
                     new BigDecimal("10.00"));

writer.write(Chunk.of(operation));
writer.write(Chunk.of(operation)); // Simulate a replay.

// assert balance increased by 10.00 only, not 20.00
// assert COUNT(*) applied_delta WHERE operation_id = ... == 1
// assert same ID with different amount throws IllegalStateException
```

In real tests, use proper JUnit assertions, explicit transaction/fixture management, and **two concurrent connections/workers** to verify the unique constraint under race conditions. Never wrap the entire test in an auto-rolling-back test transaction and assume you verified writer commits/reconnects.

## 16. Performance and Connection Limits During Failover

Suppose 4 worker JVMs each run a Hikari pool of max 15 connections, manager pool takes 10, and dashboards/other services take up to 20:

\[
\text{Maximum planned connections}
=4 \times 15+10+20=90
\]

If the new primary allows only 80 application connections after reserving slots for superusers, HA, and maintenance, **the system hits the ceiling immediately on resume**. Multiple pools ramping to max connections simultaneously can overload the DB before a single chunk finishes.

### 16.1. Practical Sizing Rules

- Do not size `maximumPoolSize` by CPU count alone; balance against DB `max_connections`, reserved slots, concurrency, and transaction hold time.
- Overly long transactions hold locks/connections across DB role switchovers, inflating rollback and retry costs.
- Overly large chunks widen the `COMMIT UNKNOWN` window and reconciliation burden; overly tiny chunks increase metadata and commit/WAL overhead.
- Under synchronous replication, chunk commit latency rises with RTT and standby I/O. Measure both throughput and **durability targets**—never switch to async merely to chase pretty benchmarks.
- Ramp workers gradually while tracking p95 DB commit latency, lock waits, pool acquire waits, replication lag, and WAL disk usage.

### 16.2. Technical RTO Differs from Batch RTO

```text
T_detect    : detect primary failure
T_fence     : fence old primary writes
T_promote   : promote standby to primary
T_route     : update endpoint/routing
T_reconnect : driver/pool establishes valid connections
T_reconcile : inspect commits/metadata/broker
T_resume    : restart and scale workers back to target capacity
```

Estimate:

\[
RTO_{\mathrm{safeBatch}}
\approx T_{\mathrm{detect}}+T_{\mathrm{fence}}+
T_{\mathrm{promote}}+T_{\mathrm{route}}+
T_{\mathrm{reconnect}}+T_{\mathrm{reconcile}}+
T_{\mathrm{resume}}
\]

Steps may overlap, making this a **budgeting formula** rather than a strict additive guarantee. Measure **RTO until the job can safely resume**, not merely until the proxy reports the new primary healthy.

## 17. Anti-Patterns to Avoid

### 17.1. Auto-Replaying Every SQL Statement on Connection Failure

`SocketTimeoutException`/`SQLException` during `COMMIT` does not prove the transaction rolled back. Replaying a balance increment can corrupt balances. Replace with **logical operation ID + idempotent writer + reconciliation**.

### 17.2. Using `targetServerType=preferPrimary` on Writers and Falling Back to Standby

`preferPrimary` allows the driver to connect to a secondary when no primary is reachable; useful for certain read workloads, yet **wrong for paths that must write metadata and business data**. Writers generally require strict `targetServerType=primary` or a write endpoint routing strictly to the authorized leader.

### 17.3. Promoting a Standby Without Fencing the Old Primary

This invites split-brain. Two primaries can accept divergent transactions, and no generic SQL merge heals divergent business history. Require an approved HA workflow with fencing and leader verification.

### 17.4. Assuming DB Connectivity Means the Job Can Rerun

A pool opening connections and running `SELECT 1` does not prove checkpoints are valid, replication suffered zero data loss, or how far external APIs progressed. Use **multi-layer readiness** and a reconciliation runbook.

### 17.5. Manually Changing `JobExecution.STATUS='FAILED'` to Bypass Errors

An old `STARTED` record may belong to a still-running or mid-update process. Editing metadata while the old job runs lets two processes double-write. Transition recovery state only after **confirming the owner is dead/fenced**, reconciling, and following Spring Batch 5.2 procedures.

### 17.6. Restarting with New Identifying Parameters to "Avoid Conflicts"

Changing an identifying `runId` creates a brand-new `JobInstance` that reprocesses from scratch, ignoring old checkpoints. Keep the exact `JobInstance` for valid restarts; requesting a full rerun is a **separate business decision** requiring versioning and idempotency.

### 17.7. Splitting Business DB and Metadata DB Without Reconciliation

Independent failovers across two clusters let metadata lead or lag business data. Without a manifest/operation ledger, jobs can silently **drop** or **duplicate** batches of records. Add an independent verification source and repair plan instead of trusting `COMPLETED` blindly.

### 17.8. Letting Multiple Workers/Managers Auto-"Heal" Jobs Simultaneously on DB Recovery

All nodes connecting, querying, resetting statuses, and launching jobs at once cause **connection storms**, duplicate managers, and `JobRepository` contention. Gate launches at the scheduler, enforce a single recovery owner, and ramp load gradually.

### 17.9. Enabling Infinite Retries for Poison Data

Constraint/serialization mismatches and permanent data defects are never fixed by another failover. Classify exceptions, cap retries, route clearly to DLQ/quarantine, and alert.

### 17.10. Treating Hikari Keepalive as Proof Connections Never Die

`keepaliveTime` only probes idle connections. It does not make active transactions durable or migrate them to a new node. When the DB fails, accept that active transactions fail and recover at the **business operation/job level**.

### 17.11. Hand-Editing `ExecutionContext` or `WRITE_COUNT` to Match Target Rows

Counters and serialized checkpoints are Spring Batch internal state. Tweaking one field can break `ID`/`VERSION`/reader state consistency. Verify business state and use managed recovery/migration procedures instead of ad-hoc `UPDATE BATCH_STEP_EXECUTION`.

### 17.12. Promising RPO=0 on Slides While Running Async Replication Without Reconciliation

If the primary confirms commits before standbys receive WAL, failover can still lose commits. Engineer durability to match committed RPO and **rehearse data-loss scenarios**. Last night's backup never replaces synchronous replication or PITR/recovery policies.

## 18. Pre-Production Database Failover Checklist

- [ ] Clearly separated metadata DB, business DB, broker, and external services, with HA design per component.
- [ ] RPO/RTO defined in terms of **batch business correctness**, not PostgreSQL endpoint uptime alone.
- [ ] Async/sync replication mode and `synchronous_commit` matched to durability targets and validated on staging.
- [ ] HA controller enforces leader election/fencing; **two write primaries cannot coexist**.
- [ ] Write endpoint or strict pgJDBC `targetServerType=primary`; zero fallback to read-only standby for `JobRepository`.
- [ ] HikariCP/JDBC timeouts calibrated to transaction/query latency; zero expectation that transactions survive failover.
- [ ] All managers and workers share the exact `JobRepository` schema/version; database and sequences are durable and backed up.
- [ ] `JobInstance`/`JobExecution`/`StepExecution` and `ExecutionContext` remain readable after promotion/restore.
- [ ] Schedulers enforce gating/ownership on failover so two managers never restart the same logical job.
- [ ] Approved procedure exists for stale `STARTED` executions; metadata is never edited before confirming old processes stopped.
- [ ] Identifying `JobParameters` and source snapshots/manifests stay stable across restarts.
- [ ] Worker writers use explicit transactions, unique logical operation keys, and duplicate-payload validation.
- [ ] **Non-idempotent** writes are never retried when commit outcomes are UNKNOWN.
- [ ] External side effects use idempotency keys/outboxes/reconciliation rather than relying on a local DB ledger alone.
- [ ] Detection covers both **duplicates** and **missing operations** when metadata and business DBs have different RPOs.
- [ ] For remote partitioning, workers preserve partition scopes and repository consistency; bounds never widen on restart.
- [ ] For remote chunking, request/reply/broker ACKs are separated from DB commits, with durable replies and stale-message rules.
- [ ] Combined pools/worker counts fit within the new primary's connection budget, with ramp-up and reconnect jitter.
- [ ] Dashboards cover primary role, replication lag, JDBC pools, `JobRepository` state, broker queues, and business ledgers.
- [ ] Tested faults before/during/after `COMMIT`, metadata-only failover, business-only failover, and manager/worker crashes.
- [ ] Tested schema/serializer mismatches, connection timeouts, pool eviction, and dual-scheduler launch races.
- [ ] Runbook Phases A–E (detect → fence/promote → reconnect → reconcile → resume) rehearsed regularly.
- [ ] Postmortem templates separate DB RTO, Batch resume RTO, recovered operations, and UNKNOWN outcomes.

## 19. Conclusion

**Database failover** in Spring Batch does not finish when PostgreSQL elects a new primary or HikariCP opens a socket. For parallel and distributed workloads, the decisive questions are: **did the last transaction commit, are metadata checkpoints still accurate, and were external side effects written that the new DB doesn't know about?**

Architect across four layers:

1. **Sound DB HA:** RPO-aligned replication, fencing, promotion, and routing strictly to one valid primary.
2. **Bounded connectivity:** pgJDBC/HikariCP recovering via **new connections**, preventing reconnect storms, never assuming old transactions survive.
3. **Correct Spring Batch restarts:** durable `JobRepository`, stable `JobInstance`/input snapshots, controlled handling of stale executions and partition ownership.
4. **Business correctness:** operation IDs, idempotent writers, ledgers/outboxes, and manifest–business DB–metadata reconciliation catching both duplicates and gaps.

Only after validating all four layers with failure injection **before, during, and after `COMMIT`** does adding threads, workers, or partitions truly boost throughput without turning a database incident into lingering data corruption.

### Official References

- [Spring Batch 5.2 — Configuring a JobRepository](https://docs.spring.io/spring-batch/reference/5.2/job/configuring-repository.html) — repository transactions, isolation, metadata.
- [Spring Batch 5.2 — Advanced Metadata Usage](https://docs.spring.io/spring-batch/reference/5.2/job/advanced-meta-data.html) — `JobOperator`, restarts, stale executions, and `ABANDONED` status.
- [Spring Batch 5.2 — Configuring a Job: Restartability](https://docs.spring.io/spring-batch/reference/5.2/job/configuring.html) — restarting within the same `JobInstance` and `preventRestart`.
- [Spring Batch 5.2 — The Domain Language of Batch](https://docs.spring.io/spring-batch/reference/5.2/domain.html) — `JobInstance`, `JobExecution`, `StepExecution`, `ExecutionContext`.
- [Spring Batch 5.2 — Scaling and Parallel Processing](https://docs.spring.io/spring-batch/reference/5.2/scalability.html) — remote chunking and partitioning.
- [PostgreSQL — Log-Shipping Standby Servers](https://www.postgresql.org/docs/current/warm-standby.html) — streaming/synchronous replication, WAL, and durability.
- [PostgreSQL — Failover](https://www.postgresql.org/docs/current/warm-standby-failover.html) — promote/fencing and split-brain prevention.
- [pgJDBC — Connection Fail-over and Connection Parameters](https://jdbc.postgresql.org/documentation/use/) — multi-host URLs, `targetServerType`, and connection timeouts.
- [HikariCP — Configuration Options](https://github.com/brettwooldridge/HikariCP) — pool sizing, `connectionTimeout`, `validationTimeout`, `maxLifetime`, and `keepaliveTime`.
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html) — `TransactionTemplate` and transaction scope.
- [PostgreSQL — INSERT / ON CONFLICT](https://www.postgresql.org/docs/current/sql-insert.html) — unique keys and idempotent inserts.
