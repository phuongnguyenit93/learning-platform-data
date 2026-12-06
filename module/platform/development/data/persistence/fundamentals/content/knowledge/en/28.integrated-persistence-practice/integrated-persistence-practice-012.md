# Finalizing Technology Selection Criteria, Test Suites, and Operational Runbooks

## Learning Objectives

After this lesson, learners can:

- Turn functional and non-functional requirements into **verifiable technology selection criteria**, rather than picking databases, frameworks, or caches out of familiarity.
- Evaluate separately the **authoritative data store**, **Java persistence access layer**, and **auxiliary components** such as caches, search, and brokers; build a weighted scoring matrix with risks and assumptions.
- Finalize a persistence design complete with schemas, invariants, transactions, concurrency, idempotency, application boundaries, security, and schema evolution plans.
- Assemble an **acceptance test suite** spanning unit tests, real PostgreSQL integration tests, concurrency tests, migrations, connection failures, performance benchmarks, and data recovery.
- Write an **operational runbook** detailing observability, alert thresholds, diagnostics, recovery steps, traffic-opening gates, and stop conditions.
- Package decision evidence into a **handoff dossier with owners, SLOs, RPO/RTO, open risks, and test results**, ready for production-readiness review.

## 1. Practice Context: Inventory Reservation System for Purchase Orders

Suppose a Java team is building an **inventory reservation** service for a multi-tenant e-commerce platform. The service receives requests to reserve product quantities for orders, returns a reservation ID, and emits events to the order system.

Illustrative business constraints:

1. Each `tenant_id` owns its inventory and reservations; cross-tenant reads or writes are forbidden.
2. For every product, `available >= 0` and `reserved >= 0` after every committed transaction.
3. Two concurrent requests must never reserve the same final unit of stock.
4. Retrying with the same `request_key` and **same payload** never creates two reservations or deducts stock twice.
5. An accepted reservation and its stock deduction must commit **atomically** in PostgreSQL.
6. The `StockReserved` event may publish to a broker post-commit, never as a side effect lacking a matching source record.
7. The API must never call payment services inside a transaction holding inventory locks.

**Hypothetical** non-functional targets for design practice:

| Target | Illustrative Value | How It Is Measured |
| --- | --- | --- |
| Normal / peak load | 100 / 300 reservation requests/sec | Completed req/s, offered load, peak profile |
| API latency | p95 under 250 ms at target load | End-to-end histogram, reporting errors/timeouts separately |
| Infrastructure error rate | Under 0.1% within defined SLO window | Outcome counters excluding contract business rejections |
| Consistency | Zero overselling and zero duplicates | SQL invariants, concurrency tests, idempotency checks |
| Durability | Confirmed reservations honor DB commit settings | WAL/commit and crash/failover drills, not just HTTP 200 |
| RPO on environment loss | 5 minutes | Verified recoverable data point |
| Write API RTO | 60 minutes | From declared outage until **safe writes** reopen |
| Security | Tenant isolation; no tokens or raw PII in logs | Authorization tests, log/trace canary checks |
| Evolution | Rolling deploy keeps two app versions running | Compatibility matrix and migration tests |

These numbers are **practice assumptions**, not universal defaults. In real systems, product owners, operations, and data-security teams must sign off. A 5-minute RPO is not met simply by scheduling 5-minute backups—you must prove **data restores to that point** through drills.

### Scope of the Design Package

This is an **Integrated Persistence Practice** lesson in `DATA_PERSISTENCE_FUNDAMENTALS`. Learners integrate data modeling, schemas/indexes, JDBC/JPA, transactions/isolation, locking, error handling, security, performance observability, and backup/recovery. The goal is not cramming every technology into the stack, but **choosing the simplest architecture that satisfies all declared invariants**.

## 2. Final Deliverable: A Decision, Test, and Runbook Dossier

Teams do not hand over source code alone. The complete dossier includes:

| Component | Minimum Contents | Approval Criterion |
| --- | --- | --- |
| **Requirements & invariants** | Use cases, data, permissions, load, SLA/SLO, RPO/RTO | Every requirement links to a test or evidence source |
| **Technology decision record** | Candidates, scoring, benchmarks, assumptions, rejected options, risks | Assigned owner, timestamp, and revisit triggers |
| **Architecture & data** | Diagrams, schema, locks, indexes, repository ports, transaction boundaries | Zero invalid business states across analyzed concurrency schedules |
| **Test suite** | Unit, DB integration, concurrency, migration, security, perf, recovery | Automated tests plus evidence for manual drills |
| **Performance report** | Workload, dataset, p50/p95/p99, throughput, errors, resource usage | Reproducible, right units, never drops timed-out requests |
| **Runbook** | Symptoms → diagnosis → actions → stop/recovery/traffic gates | On-call engineer can execute without guessing |
| **Risk & sign-off register** | Open risks, mitigations, owners, review dates | Never marked “ready” with unaccepted blockers |

Workflow diagram:

```mermaid
flowchart TD
    R[Requirements and invariants] --> C[Technology selection criteria]
    C --> D[Architecture Decision Record]
    D --> S[Schema + ports/adapters + transactions]
    S --> T[Contract, integration, and concurrency tests]
    T --> P[Load/failure/recovery drills]
    P --> O[Runbook, SLOs, and alerts]
    O --> G{Production readiness gate}
    G -->|FAIL| X[Revise design or log blocker]
    X --> S
    G -->|PASS| W[Canary rollout with monitoring]
```

**Verification rule:** every strong claim like “no overselling,” “idempotent,” “zero lost confirmed data,” or “zero-downtime migration” must link to **a test, operational evidence, or an explicitly disclosed assumption**.

## 3. Locking Scope and Classifying Requirements Before Comparing Technologies

### 3.1. Separating Hard Requirements from Optimizable Criteria

| Area | Hard Requirement / Elimination Gate | Optimizable via Scoring |
| --- | --- | --- |
| Stock invariant | Atomic conditional updates and preventing `available < 0` | Latency under high contention |
| Transactions | Reservation and inventory commit/roll back together | Debugging simplicity, batching |
| Data | Unique `(tenant_id, request_key)`, tenant isolation | Reporting query flexibility |
| Event emission | Never claim exactly-once without end-to-end protocols | Publish latency, operational ease |
| Security | Least privilege, parameterized queries, no leaked secrets | Ease of auditing and secret rotation |
| Recovery | Recoverable within agreed bounds | Replication/backup cost |
| Team capability | Able to operate, recover, and migrate schemas | Training and development cost |
| Performance | Meets target load and SLO while staying accurate | CPU/IO/storage efficiency |

**Never let high scores “compensate” for failing a hard requirement.** A database with great read latency that cannot perform atomic stock reservations under the chosen model must be disqualified as the **authoritative inventory store**, regardless of its overall score.

### 3.2. Separating Three Independent Decisions

**Decision A — Authoritative data store:** relational PostgreSQL, a suitable transactional distributed SQL DBMS, or another store proven against the invariants.

**Decision B — Java data-access layer:** JDBC, JPA/Hibernate, jOOQ, or another adapter. This is an **access-layer choice**, not a substitute for choosing the database.

**Decision C — Auxiliary components:** Redis cache, full-text search, brokers, CDC, object storage. A cache lowers read latency, yet **cannot act as the stock reservation authority** without redesigning write and consistency contracts.

Avoid putting “PostgreSQL,” “JPA,” “Redis,” and “Kafka” in one table as four competing answers to the same question; they solve different problems.

### 3.3. Mandatory Discovery Questions

1. Can inventory and reservations live **inside one database transaction**?
2. How many hot tenants/SKUs exist and what is the actual contention level?
3. Is uniqueness scoped **per tenant** or globally?
4. When losing a primary, AZ, or region, how fresh must recovered data be? Are WAL archives, backups, and replicas rehearsed?
5. Is true multi-region active-active required, or simply a standby failover region?
6. Which actions exit the DB: payments, emails, event brokers, or search?
7. Who operates the technology, and do they have permissions and skills for deadlocks, corruption, and restores?
8. Which Java versions will access the schema simultaneously during rolling deployments?

Without knowing hot-SKU distributions, choosing sharding or enlarging pools **has no basis**. Without knowing target RTO/RPO, you cannot conclude whether a replication/backup setup suffices.

## 4. Weighted Technology Evaluation with Constraints and Evidence

### 4.1. Shortlisting Candidates That Fit the Problem

Three candidate classes for the authoritative stock store:

| Option | Potential Strengths | Risk Questions Requiring Proof |
| --- | --- | --- |
| **Single-primary PostgreSQL with replicas & WAL backups** | Local ACID, constraints, SQL, locking, rich observability/backup tooling | Throughput on hot SKUs, HA/RPO/RTO, index/schema/storage ops |
| **Distributed SQL with suitable transactions** | Node scaling and abstracted distribution | Cluster-wide isolation/unique semantics, cross-region latency, cost, recovery, driver maturity |
| **Document/KV store with conditional writes** | Simple key-access patterns, workload-friendly scaling | Multi-object transactions, constraints, consistency, reporting queries, migrations |

Never generalize “no NoSQL has transactions” or “every distributed SQL is serializable.” Capabilities vary by **product, version, configuration, topology, consistency level, and data modeling**. Test every candidate against **two requests contending on one SKU** and real recovery evidence.

This lesson selects **PostgreSQL** as baseline because inventory and reservations fit inside **one local transaction** with conditional `UPDATE`, `UNIQUE`, and `CHECK`. That decision is conditional: if hot-key load exceeds capacity after tuning or multi-region active-active becomes mandatory, reopen the ADR.

### 4.2. Sample Scoring Matrix

Scale: `1` = poor fit, `5` = best fit per measured evidence. Weights sum to `100%`. Scores below are **workshop assumptions**, not general benchmarks or rankings.

| Criterion | Weight | Single-Primary PostgreSQL | Suitable Distributed SQL | Document/KV Candidate |
| --- | ---: | ---: | ---: | ---: |
| Transactions/consistency for use case | 25% | 5 | 5 | 3 |
| Queries, constraints, and migrations | 15% | 5 | 4 | 3 |
| Operations, debugging, backup/restore | 20% | 4 | 3 | 3 |
| Performance on expected workload | 15% | 4 | 3 | 4 |
| Load distribution and scaling | 10% | 3 | 5 | 5 |
| Existing team expertise | 10% | 5 | 2 | 3 |
| TCO, licensing, and infrastructure | 5% | 4 | 2 | 3 |
| **Weighted Score / 5** | **100%** | **4.40** | **3.70** | **3.35** |

Calculation for PostgreSQL:

\[
S = \sum_i w_i s_i
= 0.25(5) + 0.15(5) + 0.20(4)
 + 0.15(4) + 0.10(3) + 0.10(5) + 0.05(4)
= 4.40.
\]

Note: scoring tables **apply only after candidates pass hard gates**. If a KV store models inventory and reservations inside one atomic aggregate, its consistency score rises. If strict multi-region active-active is mandatory, single-primary scores lower. Run **sensitivity analysis** with varied weights and data to see whether the winner changes.

### 4.3. Evidence Behind Scores

| Criterion | Strong Evidence | Weak Evidence |
| --- | --- | --- |
| Atomicity | Concurrency tests on real DB; tx rollback; invariant verification | “Framework has `@Transactional`” |
| Performance | Load test on representative dataset, p95/p99, completed RPS, error rate | A 2 ms `SELECT` on tiny data |
| Recoverability | Restore/PITR drill, measured recovery point and write-reopen time | Backup job reported “success” |
| Operations | Rehearsed runbooks for pool, locks, WAL, migrations | “DBAs will handle it” |
| Security | Role/tenant tests, SQL binding, leak canaries, secret rotation | Just TLS or disk encryption |
| Maintainability | Migration compatibility tests and clean adapter code reviews | Short CRUD code lines |

Where evidence is missing, mark **UNKNOWN** with an action item to measure—never substitute guesswork with optimistic scores.

### 4.4. Evaluating the Java Access Layer Separately

| Criterion | Plain JDBC | JPA/Hibernate |
| --- | --- | --- |
| SQL & row-count control | Explicit, ideal for conditional writes and exact retries | Supports native queries/optimistic locks, yet requires mastering flush/caching |
| Object mapping | Manual mappers to write and test | Convenient for entity graphs and CRUD |
| N+1 / lazy-loading risks | Usually obvious from explicit queries | Must monitor lazy loading, fetch plans, and N+1 |
| Transaction control | Requires explicit boundaries or framework | `@Transactional` convenient, yet scope must be understood |
| Schema evolution | Native queries must be updated deliberately | Entity mappings/queries/versions must also stay compatible |
| Operations/debugging | Easy to label SQL operations; more boilerplate | ORM telemetry and bind logs must guard against PII |

For reservation, we choose **JDBC with conditional transactions** to make `UPDATE ... WHERE available >= ?` explicit. A JPA-based codebase can still use a native-SQL repository adapter for this critical path without rewriting the entire application.

### 4.5. Auxiliary Components: Add Only When Measurable Benefits Exist

- **Broker + transactional outbox:** if `StockReserved` must publish post-commit with at-least-once delivery tolerance and idempotent consumers.
- **Cache:** suitable for catalog browsing or approximate views—never use stale cached stock as the sole authority for accepting reservations.
- **Search index:** serves product search, not authoritative stock.
- **CDC:** useful for syncing read models, requiring event contracts, ordering/idempotency/recovery, and observability.
- **Sharding:** consider only after profiling bottlenecks and designing around cross-shard invariants for inventory, reservations, and outboxes.

If no event emission is needed, choose **no broker**. If single-key PostgreSQL lookups already beat SLOs, choose **no Redis**. “Fewer moving parts” means fewer systems to reconcile after outages.

## 5. Recording the Decision in an Architecture Decision Record

Short ADR template for the handoff dossier:

```text
ADR-001: Primary store and Java persistence strategy
Status: ACCEPTED FOR PILOT (not yet production approval)
Context:
  - Reservation and available deduction must be atomic per tenant/SKU.
  - Target load 100 req/s, peak 300 req/s; illustrative SLA/SLO & RPO/RTO.
Decision:
  - PostgreSQL is source of truth for inventory, reservation, outbox.
  - JDBC adapter owns transactions and conditional UPDATEs.
  - Never hold DB transactions across broker/payment/email calls.
  - At-least-once outbox publisher; consumers dedup by event ID.
Alternatives:
  - Distributed SQL: needs proof of cross-region latency and TCO.
  - Document/KV: atomic multi-object invariants unverified for chosen model.
Consequences:
  + Clear constraints, transactions, indexes, and WAL/backup tooling.
  - Hot SKUs can contend; must benchmark and throttle.
  - Team owns monitoring pools, locks, replication, and backups.
Revisit when:
  - p95 exceeds SLO at peak despite tuning, or RPO/RTO changes.
Evidence:
  - Test suite IDs, load report, restore drill ID (updated upon execution).
Owners:
  - Tech lead, data owner, SRE/DBA, security reviewer.
```

**An ADR's value lies in its assumptions and revisit triggers**, not a permanent score. When tenant counts jump, datasets grow, or multi-region becomes mandatory, re-benchmark and re-evaluate against the same criteria.

## 6. Designing Java and Transaction Boundaries Before Writing SQL

```mermaid
flowchart LR
    CLIENT[HTTP client] --> API[ReservationController]
    API --> UC[ReserveStockUseCase]
    UC --> PORT[ReservationRepository port]
    PORT --> AD[PostgreSQL/JDBC adapter]
    AD --> DB[(Inventory + Reservation + Outbox)]
    DB --> POLL[Outbox publisher]
    POLL --> BROKER[Event broker]
    BROKER --> CONSUMER[Deduplicating order consumer]
    UC -. Never call HTTP/payment inside DB tx .-> X[External payment service]
```

**Role separation:**

- **HTTP/controller:** authenticates, extracts tenant from authorization context, validates idempotency key, and maps HTTP codes; never puts SQL in controllers.
- **Application use case:** defines reservation intent and business outcomes; handles pending states, retryable failures, and unknown commit outcomes.
- **Repository port:** expresses business operations without letting callers misorder SQL steps that must be atomic.
- **JDBC adapter:** owns the transaction boundary per reservation, binds parameters, checks row counts, maps technical errors, and writes the outbox in the same transaction.
- **Outbox publisher/consumer:** runs **post-commit** with idempotency; never holds stock locks while waiting on brokers or external services.

For simple single-DB use cases, the adapter may own the transaction. When a use case spans multiple repositories in one transaction, lift the **transaction boundary** into an application service via a clear transaction runner / Unit of Work—never let separate repositories grab independent connections and claim atomicity.

### 6.1. Illustrative Application Contract

```java
import java.util.UUID;

public record ReserveStockCommand(
        UUID tenantId,
        String sku,
        int quantity,
        String requestKey) {}

public record ReservationReceipt(UUID reservationId, String state) {}

public interface ReserveStockUseCase {
    ReservationReceipt reserve(ReserveStockCommand command);
}
```

`tenantId` in the command must be **resolved server-side from verified identity and authorization**, never blindly copied from client fields. `requestKey` is a length-bounded opaque token; never use auth tokens, emails, customer names, or raw bodies as keys.

When using Spring `@Transactional`, confirm the transaction manager wraps all SQL on the same database/connection. Self-invocations within the same bean, remote HTTP calls, and manually opened connections bypass transaction guarantees.

## 7. PostgreSQL Schema with Invariants and Key Queries

The schema below is a **testable learning model**; production systems add audit columns, DB roles, retention policies, cancellation/expiry logic, migration naming, partitioning, and operational metadata.

```sql
CREATE TABLE inventory (
    tenant_id UUID NOT NULL,
    sku TEXT NOT NULL,
    available BIGINT NOT NULL CHECK (available >= 0),
    reserved BIGINT NOT NULL CHECK (reserved >= 0),
    version BIGINT NOT NULL DEFAULT 0,
    PRIMARY KEY (tenant_id, sku)
);

CREATE TABLE reservation (
    tenant_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    request_key VARCHAR(160) NOT NULL,
    sku TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    state TEXT NOT NULL CHECK (state IN ('RESERVED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_id, reservation_id),
    UNIQUE (tenant_id, request_key),
    FOREIGN KEY (tenant_id, sku)
        REFERENCES inventory (tenant_id, sku)
);

CREATE TABLE reservation_outbox (
    tenant_id UUID NOT NULL,
    event_id UUID NOT NULL,
    reservation_id UUID NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_id, event_id),
    FOREIGN KEY (tenant_id, reservation_id)
        REFERENCES reservation (tenant_id, reservation_id)
);

CREATE INDEX idx_reservation_outbox_pending
    ON reservation_outbox (created_at, event_id)
    WHERE published_at IS NULL;
```

### 7.1. Why These Constraints?

| Invariant | DB Mechanism | Accompanying Application Mechanism |
| --- | --- | --- |
| Non-negative stock | `CHECK (available >= 0)` | `UPDATE ... WHERE available >= quantity` |
| Non-negative reserved | `CHECK (reserved >= 0)` | On cancel, release exactly once per state transition |
| No zero/negative reserve qty | `CHECK (quantity > 0)` | Validate input before borrowing connections |
| No duplicate request reservations | `UNIQUE (tenant_id, request_key)` | Same key must verify matching payload |
| Reservation references valid stock | Composite FK `(tenant_id, sku)` | Tenant scope from principal, never URL/body |
| Outbox references valid reservation | Composite FK `(tenant_id, reservation_id)` | Insert event inside the same transaction |
| Single authoritative writer | PostgreSQL row locks/transactions | One stock authority; no blind dual-writes |

Enforce `UNIQUE` in the **database**, never `SELECT` then `INSERT` as a race guard. Two concurrent requests can both observe “absent”; only a unique constraint arbitrates safely.

`CHECK (available >= 0)` alone does not prove complete correctness: a buggy cancel handler might restore stock twice. **Test state transitions and reconcile total stock**. When enforcing `available + reserved = initial_stock - fulfilled`, maintain full restock/shipment/cancellation ledgers to prove balance.

### 7.2. Atomic Reservation Statement

```sql
UPDATE inventory
SET available = available - :quantity,
    reserved = reserved + :quantity,
    version = version + 1
WHERE tenant_id = :tenant_id
  AND sku = :sku
  AND available >= :quantity;
```

This uses **named parameters for clarity**, not verbatim JDBC `PreparedStatement` syntax (which uses positional `?`).

If `UPDATE` affects **1 row**, stock updated atomically in the transaction. If **0 rows**, the standalone SQL might mean out of stock or missing SKU; in the adapter flow below, `INSERT reservation` runs first and hits its FK to `inventory`, so nonexistent SKUs fail early via FK. Map errors cleanly without leaking sensitive causes solely from row counts. Under PostgreSQL `READ COMMITTED`, concurrent `UPDATE`s on the same row wait on the row lock; once the earlier transaction finishes, `available >= quantity` re-evaluates on the committed row version, preventing two requests from claiming the last unit.

With stricter isolation or multi-row aggregates, add checks and retry `40001`. Never rely on a pre-`UPDATE` `SELECT available` under high contention.

### 7.3. Proper Transaction Scope

Inside **one transaction**:

1. Insert reservation by `(tenant_id, request_key)` with unique conflict handling.
2. If the key already exists, **compare payloads** and return the stored outcome without deducting stock again.
3. For a new reservation, conditionally update inventory; 0 rows → roll back everything.
4. Insert `reservation_outbox` with a stable event ID committed alongside the reservation.
5. Commit; post-commit workers read the outbox and emit events.

**Never** call Kafka, payment APIs, email, or search **between step 1 and commit**. External calls can succeed while PostgreSQL rolls back, creating inconsistencies local transactions cannot fix.

### 7.4. Indexes Are Performance Hypotheses, Not Checklists

- `inventory` already has B-tree primary key `(tenant_id, sku)` for conditional updates.
- `UNIQUE (tenant_id, request_key)` speeds up idempotency lookups.
- The outbox partial index supports polling unpublished rows; production workloads also need batching and publisher concurrency tuning.
- Never index `available` simply because it appears in `WHERE`: the key already locates one row, and extra indexes add write/WAL overhead.
- Verify with `EXPLAIN (ANALYZE, BUFFERS)` on test datasets; indexes helping rare reads while slowing writes may not pay off.

On hot tenant/SKU combinations, row-lock contention limits throughput even when DB CPU looks low. Raising pool size from 20 to 200 will not fix single-row lock contention—it often worsens queueing and tail latency.

## 8. Java/JDBC: Transaction, Idempotency, and Outbox in One Adapter

The code below uses Java 17+ and JDBC with PostgreSQL against section 7's schema. To stay framework-agnostic, it manages transactions directly on `Connection`. In real apps, Spring transaction managers work cleanly provided repositories and outboxes **join the same transaction**.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.UUID;
import javax.sql.DataSource;

public final class ReservationJdbcService implements ReserveStockUseCase {
    private final DataSource dataSource;

    public ReservationJdbcService(DataSource dataSource) {
        this.dataSource = Objects.requireNonNull(dataSource);
    }

    @Override
    public ReservationReceipt reserve(ReserveStockCommand request) {
        validate(request);

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                UUID candidateId = UUID.randomUUID();
                UUID insertedId = insertIfAbsent(
                        connection, request, candidateId);

                if (insertedId == null) {
                    Existing existing = findByRequestKey(
                            connection, request.tenantId(),
                            request.requestKey());
                    if (existing == null) {
                        throw new IllegalStateException(
                                "Idempotency state unresolved");
                    }
                    if (!existing.sku().equals(request.sku())
                            || existing.quantity() != request.quantity()) {
                        throw new IdempotencyConflictException();
                    }
                    connection.commit();
                    return new ReservationReceipt(
                            existing.id(), existing.state());
                }

                if (!decrementAvailable(connection, request)) {
                    throw new OutOfStockException();
                }
                insertOutbox(connection, request, insertedId);

                connection.commit();
                return new ReservationReceipt(insertedId, "RESERVED");
            } catch (SQLException | RuntimeException failure) {
                // Rollback does not prove an earlier COMMIT failed
                // if a network error dropped the acknowledgement.
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        } catch (SQLException databaseFailure) {
            // Controller logs error codes, never raw causes broadly.
            throw new PersistenceFailure(databaseFailure);
        }
    }

    private static UUID insertIfAbsent(
            Connection c, ReserveStockCommand req, UUID candidate)
            throws SQLException {
        String sql = """
                INSERT INTO reservation
                  (tenant_id, reservation_id, request_key, sku,
                   quantity, state)
                VALUES (?, ?, ?, ?, ?, 'RESERVED')
                ON CONFLICT (tenant_id, request_key) DO NOTHING
                RETURNING reservation_id
                """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, req.tenantId());
            ps.setObject(2, candidate);
            ps.setString(3, req.requestKey());
            ps.setString(4, req.sku());
            ps.setInt(5, req.quantity());
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next() ? rs.getObject(1, UUID.class) : null;
            }
        }
    }

    private static Existing findByRequestKey(
            Connection c, UUID tenantId, String requestKey)
            throws SQLException {
        String sql = """
                SELECT reservation_id, sku, quantity, state
                FROM reservation
                WHERE tenant_id = ? AND request_key = ?
                """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, tenantId);
            ps.setString(2, requestKey);
            try (ResultSet rs = ps.executeQuery()) {
                return rs.next()
                        ? new Existing(
                                rs.getObject(1, UUID.class),
                                rs.getString(2), rs.getInt(3),
                                rs.getString(4))
                        : null;
            }
        }
    }

    private static boolean decrementAvailable(
            Connection c, ReserveStockCommand req) throws SQLException {
        String sql = """
                UPDATE inventory
                SET available = available - ?,
                    reserved = reserved + ?,
                    version = version + 1
                WHERE tenant_id = ? AND sku = ?
                  AND available >= ?
                """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setInt(1, req.quantity());
            ps.setInt(2, req.quantity());
            ps.setObject(3, req.tenantId());
            ps.setString(4, req.sku());
            ps.setInt(5, req.quantity());
            return ps.executeUpdate() == 1;
        }
    }

    private static void insertOutbox(
            Connection c, ReserveStockCommand req, UUID reservationId)
            throws SQLException {
        String sql = """
                INSERT INTO reservation_outbox
                  (tenant_id, event_id, reservation_id,
                   event_type, payload)
                VALUES (?, ?, ?, 'StockReserved',
                        jsonb_build_object(
                          'reservationId', ?::text,
                          'sku', ?::text, 'quantity', ?::integer))
                """;
        try (PreparedStatement ps = c.prepareStatement(sql)) {
            ps.setObject(1, req.tenantId());
            ps.setObject(2, UUID.randomUUID());
            ps.setObject(3, reservationId);
            ps.setString(4, reservationId.toString());
            ps.setString(5, req.sku());
            ps.setInt(6, req.quantity());
            ps.executeUpdate();
        }
    }

    private static void validate(ReserveStockCommand req) {
        Objects.requireNonNull(req, "command");
        if (req.tenantId() == null || req.sku() == null
                || req.sku().isBlank() || req.sku().length() > 128
                || req.quantity() <= 0 || req.quantity() > 1_000
                || req.requestKey() == null
                || !req.requestKey().matches("[A-Za-z0-9_-]{16,100}")) {
            throw new IllegalArgumentException("Invalid reservation");
        }
    }

    private record Existing(
            UUID id, String sku, int quantity, String state) {}
}

class OutOfStockException extends RuntimeException {}
class IdempotencyConflictException extends RuntimeException {}

class PersistenceFailure extends RuntimeException {
    PersistenceFailure(SQLException cause) {
        super("Persistence operation unavailable", cause);
    }
}
```

### 8.1. What This Example Guarantees

- The unique constraint forces **two requests with the same key** to contend on one row, preventing two committed reservations for the same `(tenant_id, request_key)`.
- Under PostgreSQL `READ COMMITTED` (assumed connection isolation), once a competing request commits, the `SELECT` **after `INSERT ... ON CONFLICT DO NOTHING`** sees the committed record. Under other isolation levels, adjust snapshot/`40001` handling.
- A new reservation commits only if the conditional stock update affected 1 row and the outbox insert succeeded.
- Replaying the same key with a **different SKU or quantity** triggers conflict instead of returning another payload's outcome.
- Insufficient stock throws before commit, rolling back the pending reservation; in this design **out-of-stock errors are not persisted as final idempotent outcomes**, so retrying after restock can succeed. If business requires permanent failure replay, extend the schema/protocol to commit rejected outcomes.
- Events are **persisted in the DB** in the same transaction, not guaranteed published immediately upon API return.

### 8.2. What This Example Does *Not* Provide Automatically

This is not yet a complete production service. You still need:

- Tenant authorization, quotas, rate limits, and per-SKU quantity caps;
- Idempotent cancellation/expiry **state transitions** releasing `reserved` and restoring `available` at most once;
- Bounded **whole-transaction** retries for serialization failures/deadlocks if policy allows;
- Distinguishing `SQLException`s (transient connections, constraints, schema mismatches, unknown `COMMIT`s) rather than turning every failure into “out of stock”;
- Connection bounds, statement timeouts, transaction timeouts, and retry budgets;
- Outbox publisher/consumer handling, DLQs, deduplication, delays, and replays;
- Payload security preventing PII/secrets in events and controlling access;
- Logging/tracing, metrics, and safe request lookup by ID.

Specifically, **losing the ACK on `connection.commit()`** leaves the client unsure whether the server committed. Calling `rollback()` afterward does not prove the commit failed. Clients must **keep the same request key**, use status lookup endpoints, and reconcile—never mint a fresh key to “retry” a side-effecting request.

### 8.3. Interacting with Brokers and Consumers

Workers read unpublished outbox rows and publish them. Once the broker ACKs, the worker sets `published_at` in the DB. If the worker crashes between **publish ACK** and **marking `published_at`**, the event gets published again.

Therefore, consumers need a unique **inbox/dedup key** on `event_id`, inserted **in the same transaction** as their business update. This yields **at-least-once** delivery with idempotent processing—never casually claim “exactly-once end-to-end.”

With multiple parallel publishers, claim batches via row locking such as `FOR UPDATE SKIP LOCKED` inside controlled claim/lease transactions, or partition publishing streams. Never keep a DB transaction open while waiting on broker network I/O; design claim/lease/retry timeouts carefully to avoid duplicates or unbounded backlogs.

### 8.4. Minimal API Contract

```text
POST /reservations
Authorization: <verified, never logged raw>
Idempotency-Key: opaque stable request key
Body: { "sku": "SKU-42", "quantity": 2 }

201 Created -> { "reservationId": "...", "state": "RESERVED" }
200 OK      -> stored committed result for identical key and payload
409 Conflict -> duplicate key with different payload, or business conflict
409/422      -> out of stock per documented API contract
503/timeout  -> commit status uncertain; look up before retrying

POST /reservations/lookup
Body: { "requestKey": "opaque stable request key" }
  -> status lookup only after verifying tenant and access rights
```

This is an illustrative contract; whether out-of-stock returns `409` or `422` must be documented. `POST /reservations/lookup` queries read-only, passing the key in the body rather than URLs/access logs; protect request bodies from raw logging and do not cache responses carelessly. `Idempotency-Key` and payloads can leak into proxy logs if misconfigured; never tag metrics with tokens, raw bodies, or personal keys. Return server-assigned correlation IDs for investigation without exposing SQL or connection details.

## 9. Designing the Test Suite from Invariants, Not Line Counts

Every major risk needs **targeted verification evidence**:

| Risk | Appropriate Test Type | Minimum Expectation |
| --- | --- | --- |
| Invalid input | Domain/application unit tests | Never acquires DB connections for zero/negative qty or malformed keys |
| Bad SQL/mappers | Real PostgreSQL DB integration | Statements execute, types align, row counts match |
| Concurrent oversell | Integration/concurrency with **two real connections** | Never commits `available < 0` |
| Same-key retries | Integration + fault injection | One reservation and one stock deduction |
| Same key, different payload | Integration/API contract | Conflict; stock untouched on second call |
| Out of stock | DB integration | Pending reservation/outbox roll back; stock unchanged |
| Broker duplicate publish | Outbox/inbox integration | Consumer side effect applies once |
| `SQLSTATE 40001`/`40P01` | Fault/concurrency tests | Roll back and bounded retry of **whole transaction** |
| Lost `COMMIT` ACK | Fault injection/restart | State resolved by request key, never a new key |
| Cross-tenant leak | Security integration | Tenant A cannot read/write Tenant B records |
| v1/v2 migrations | Multi-schema contract/integration | Rolling deploy never breaks legacy reads/writes |
| Pool exhaustion / leaks | Load tests + pool metrics | Connections returned on errors too; timeouts alerted |
| Backup/WAL restore | DR drill | Evidence of RPO/RTO and post-restore invariants |

Unit tests **cannot replace** real DBMS integration tests for isolation, locks, unique constraints, `SQLSTATE`, or query plans. Mocking a repository to return `1` checks only that Java called a method—not row contention.

### 9.1. Grouping Tests by Feedback Loop

| Tier | When It Runs | Purpose | What Not to Extrapolate |
| --- | --- | --- | --- |
| Unit | Every commit/PR | Validation, state policies, domain mapping | Does not prove JDBC/SQL accuracy |
| DB integration | PR/CI per infra | DDL, constraints, JDBC, transactions/rollbacks | Does not prove peak throughput |
| Concurrency/fault | Dedicated CI or pre-release | Races, deadlocks, timeouts, dedup, unknown commits | Does not prove DR meets RTO |
| Migration compatibility | Every schema change | Old/new apps ↔ old/new schemas, backfill | Incomplete if non-HTTP workers ignored |
| Performance/capacity | Pre-major release, periodic | Latency, throughput, saturation, regressions | Meaningless if invariants break |
| Security/observability | CI & pre-prod | Tenant scope, PII log canaries, roles | Does not automatically audit third-party channels |
| Restore/DR drill | Periodic & major topology changes | Backup usability, safe traffic opening | “Backup succeeded” log is insufficient |

**Define PASS criteria before writing tests**, never moving goalposts after seeing results. Record timestamps, DB version, migration version, commit hash, dataset, sample counts, and environment for reproducibility.

## 10. PostgreSQL Integration Tests: Fixtures and Key Cases

Reliable DB tests run against real PostgreSQL matching production major version or equivalent topology **on the features under test**—never rely on H2 to infer locking, `JSONB`, unique conflicts, or transactions. Use Testcontainers in CI where container runtimes exist.

### 10.1. Testcontainers Datasource Setup

This sets up the **test connection**; test fixtures must apply section 7's SQL migrations (via your test migration runner/fixture setup) and seed known tenants/SKUs. Never point at production.

```java
import javax.sql.DataSource;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.TestInstance;
import org.postgresql.ds.PGSimpleDataSource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

@Testcontainers
@TestInstance(TestInstance.Lifecycle.PER_CLASS)
class ReservationDatabaseIT {
    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    DataSource dataSource;
    ReservationJdbcService service;

    @BeforeAll
    void initConnection() {
        PGSimpleDataSource ds = new PGSimpleDataSource();
        ds.setServerNames(new String[]{postgres.getHost()});
        ds.setPortNumbers(new int[]{postgres.getMappedPort(5432)});
        ds.setDatabaseName(postgres.getDatabaseName());
        ds.setUser(postgres.getUsername());
        ds.setPassword(postgres.getPassword());
        dataSource = ds;
        service = new ReservationJdbcService(ds);

        // Apply section 7 schema migrations and seed fixtures on test DB.
        // Never auto-migrate production from JUnit startup.
    }
}
```

This is a **test skeleton, not a standalone suite**: wire JUnit 5/Testcontainers/PostgreSQL JDBC dependencies, container runtime, and schema/fixture setup. Align versions with your project. Apply migrations with production-aligned tooling, reset data between cases, and disable real broker/payment sinks.

### 10.2. Same-Key Idempotency Test

Assume the test fixture contains:

```sql
-- SYNTHETIC DATA, run ONLY in isolated test DB.
INSERT INTO inventory (tenant_id, sku, available, reserved)
VALUES (
  '11111111-1111-1111-1111-111111111111',
  'SKU-42', 10, 0
);
```

Test sequence:

1. Send `ReserveStockCommand(tenant, "SKU-42", 3, "request_same_key_001")`.
2. Send **the exact same** command again; get matching `reservationId` and valid state.
3. Read `inventory`: `available = 7`, `reserved = 3`.
4. Read `reservation`: exactly **one** row for `(tenant_id, request_key)`.
5. Read `reservation_outbox`: exactly **one** event for that reservation.
6. Resend the same key with `quantity = 4`; verify **idempotency conflict**, `available` unchanged, and no new outbox row.

Concise assertion snippet:

```java
var first = service.reserve(
        new ReserveStockCommand(
                tenantId, "SKU-42", 3, "request_same_key_001"));
var second = service.reserve(
        new ReserveStockCommand(
                tenantId, "SKU-42", 3, "request_same_key_001"));

assertEquals(first.reservationId(), second.reservationId());
assertEquals("RESERVED", first.state());
assertEquals("RESERVED", second.state());

// DB assertions below use PreparedStatements against the same fixture:
// inventory, reservation count, outbox count.
assertEquals(7L, readAvailable(tenantId, "SKU-42"));
assertEquals(3L, readReserved(tenantId, "SKU-42"));
assertEquals(1L, countReservations(tenantId, "request_same_key_001"));
assertEquals(1L, countOutbox(tenantId, first.reservationId()));
```

This snippet uses JUnit `assertEquals` and explicitly calls out **required helper implementations**. Mocks prove nothing—helpers must query the real database.

### 10.3. Insufficient Stock and Rollback Test

With `available=2`, request quantity `3`:

- Adapter throws the contracted out-of-stock error;
- `inventory.available` remains `2`, `reserved` does not increase;
- Zero **committed** reservation/outbox rows exist for that key;
- Zero events were sent to the broker;
- Another request with a valid key succeeds afterward.

`OutOfStockException` in our sample is thrown **before commit**, triggering rollback. If stock shortages happened after an external side effect, DB rollback **would not undo** that effect; tests must catch this via fake event sinks or test brokers.

### 10.4. Two Requests Competing for the Final Unit

Fixture `inventory.available=1`, `reserved=0`. Two threads submit **two different request keys**, each requesting `1`, over **two independent connections**:

```text
T1: INSERT reservation(key-A) -> UPDATE inventory WHERE available >= 1
T2: INSERT reservation(key-B) -> UPDATE inventory WHERE available >= 1
T1 or T2: COMMIT
Other transaction: UPDATE returns 0 -> ROLLBACK
```

Expected results:

- **Exactly one** transaction reserves successfully;
- `available=0` and `reserved=1` after both finish;
- Exactly one committed `RESERVED` reservation and matching outbox event;
- No negative stock or orphaned reservations;
- No leaked exceptions pinning pool connections.

To test races **reliably**, use `CountDownLatch`/barriers at transaction boundaries, fault-injection hooks, or controlled scheduling. Simply spawning two futures with `Thread.sleep` does not guarantee true SQL overlap; repeat across multiple controlled two-connection schedules.

### 10.5. Tenant Isolation Test

Create two tenants sharing the same SKU and request key with differing stock. Verify:

- Tenant A can reserve A's stock without altering B's stock.
- Tenant A querying with B's `reservationId` never sees B's data.
- Both tenants can use the same `request_key` since uniqueness is **tenant-scoped**.
- The app resolves tenants from authenticated principals, rejecting body-supplied tenant overrides targeting B.
- If using PostgreSQL Row-Level Security, run tests with the **exact production DB role and session context**; superuser/owner connections may bypass RLS depending on configuration.

In section 8's SQL, every key query filters by `tenant_id`. That is **one defense layer**, never replacing authorization middleware and security integration tests.

## 11. Failure and Unknown-Outcome Test Suite

### 11.1. Safe Retries vs. Duplicate-Creating Retries

| Situation | Observation | Execution Policy |
| --- | --- | --- |
| Confirmed out of stock | `UPDATE` returns 0, tx rolls back | Return business error; never blindly spin-retry without restock signals |
| `40001` serialization failure | PostgreSQL aborts tx | Retry **whole transaction** with same request key, bounded attempts/backoff |
| `40P01` deadlock | PostgreSQL aborts victim tx | Roll back, bounded retry, and audit lock ordering |
| Pool exhausted | Acquire timeout before SQL runs | Backpressure/`503`; weigh retry against remaining deadline and load |
| Lost ACK on `COMMIT` | Client unsure if commit succeeded | Look up by request key; never assume failure |
| Broker got event, publisher lost ACK | Event may republish | Consumer inbox deduplicates by event ID |
| Consumer applied effect, missed ACK | Event redelivered | Idempotent consumer handling at side-effect boundary and reconciliation |
| Validation/authorization failure | Bad input/role | Return error immediately; **never retry** as transient infra |

**Never retry the workflow with a new request key** after a timeout. In a race, the server may have committed the reservation and outbox before the HTTP response dropped. Keeping the key lets you look up stored outcomes; neither `SQLException` nor timeout duration proves the transaction rolled back.

### 11.2. Fault-Injection Points to Test

Test model:

```mermaid
flowchart LR
    A[Insert reservation] --> B[Conditional inventory UPDATE]
    B --> C[Insert outbox]
    C --> D[COMMIT]
    D --> E[Outbox publish]
    E --> F[Consumer dedup + side effect]
    A -. crash/rollback .-> R[No committed reservation]
    B -. failure .-> R
    C -. failure .-> R
    D -. lost ACK .-> Q[Commit outcome UNKNOWN]
    E -. duplicate send .-> F
```

| Breakpoint | How to Simulate in Test Env | What to Assert |
| --- | --- | --- |
| After `INSERT reservation` | Throw before stock update | Zero committed reservations |
| After stock update | Throw before outbox | Stock rolled back, zero events |
| After outbox insert | Drop process/connection pre-commit | All three changes roll back or reconcile cleanly |
| During `COMMIT` | Proxy blocks response or closes socket at commit | Look up by key; never guess from timeout |
| Post-commit, pre-publish | Stop outbox publisher | Event stays pending and publishes upon restart |
| Post-broker ACK, pre-`published_at` | Kill worker | Duplicate event may arrive yet side effect runs once |
| Post-consumer commit, pre-broker ACK | Force broker redelivery | Inbox unique key blocks duplicate work |
| During cancel/release | Two workers cancel concurrently | `available` increments exactly once |

**Control failure schedules deterministically** instead of randomly killing processes and trusting luck. Use proxies, fault-injection hooks, commit barriers, and independent connections. For real database crash testing, use an isolated test cluster inspecting WAL, ACKed transactions, and recovery—never disrupt production primaries for practice.

### 11.3. Avoiding Multi-Layer “Exactly-Once” Myths

Unique `request_key` guarantees **at most one committed reservation per key per tenant** in PostgreSQL. Yet:

- It does not guarantee HTTP requests execute once;
- It does not guarantee events publish once;
- It does not guarantee consumers receive once;
- It does not guarantee payment providers charge once;
- It does not prevent two requests with **different keys** from grabbing the same unit—conditional stock updates handle that;
- It does not stop a buggy cancel handler from restoring stock twice—atomic state transitions handle that.

Document each boundary's **idempotency unit and enforcement point**. Never write “exactly-once end-to-end” when you have only proven uniqueness on a single table.

## 12. Testing Schema Evolution and Mixed Java Versions

Running deployments often span schema `S1` and `S2` concurrently during rollouts. Suppose reservation v2 adds `expires_at` while some v1 workers still know only `state` and `created_at`.

### 12.1. Expand–Transition–Contract Sequence

1. **EXPAND:** add nullable `expires_at TIMESTAMPTZ` so v1 keeps inserting; leave existing columns untouched.
2. **DEPLOY transitional writer:** app v2 writes `expires_at`; readers interpret `NULL` per legacy rules rather than assuming `NULL` means “expired.”
3. **DRAIN legacy writers:** verify API pods, background jobs, and old consumers have stopped or upgraded.
4. **BACKFILL:** compute expirations for old reservations using business rules—never invent `created_at + 15 min` if the old contract had no TTL.
5. **VALIDATE:** count `NULL`s and invalid semantics; add constraints only once data and all active writers comply.
6. **SWITCH:** new readers rely on `expires_at`, verified via canary while keeping rollback compatibility to transitional code.
7. **CONTRACT:** drop legacy fallback paths once the rollback window closes and all consumers/jobs have migrated.

Remember `ALTER TABLE ... ADD COLUMN` acquires DDL locks; never assume nullable columns ignore locks. In PostgreSQL, split `CHECK ... NOT VALID` and `VALIDATE CONSTRAINT` where appropriate. **`NOT VALID` still blocks new writes that violate the constraint**.

### 12.2. Minimum Version Matrix

| Java App | S1: no `expires_at` | S2: nullable column added | S3: validated data & expiry enforced |
| --- | --- | --- | --- |
| v1: ignores expiry | Works | Works until writer-blocking constraints apply | Fails once constraints reject v1 omissions |
| v2: handles expiry & `NULL` | Only works with designed schema fallback | Works | Works |
| v3: requires non-null expiry | Fails | Fails or misbehaves if `NULL`s exist | Works once data gate passes |

**Test bidirectionally:** run v1 on S2; run v2 on S2; write via v1 and read via v2; write via v2 and read via v1 during the allowed window; roll v3 back to a version supporting v3-written rows. Never just run `Flyway migrate` and trust exit code `0`.

### 12.3. Migration Performance and Privileges

Before adding indexes or constraints:

- Audit duplicate/invalid rows in an authorized environment on representative datasets;
- Measure lock waits, WAL, replica lag, p95/p99, and transaction age;
- When using `CREATE INDEX CONCURRENTLY`, run outside PostgreSQL transaction blocks and check for `INVALID` indexes on failure;
- Prepare per-step stop/rollback/roll-forward plans; avoid `DROP`ping columns while old clients run;
- Verify `GRANT`/RLS, views, migration roles, and backup restore compatibility with the prior schema;
- Assign a single migration owner (pipeline/DBA/coordinator), never letting every pod run migrations ad-hoc.

If v2 needs a new column across every shard, verify schema versions across **every routed shard** before sending traffic to v2. One unmigrated shard breaks requests for a subset of tenants even if others succeed.

## 13. Realistic Performance and Capacity Testing

The goal is not merely “300 req/s for 1 minute.” Prove the system handles realistic workloads **while preserving all invariants**.

### 13.1. Representative Workload Model

| Variable | Illustrative Configuration |
| --- | --- |
| Dataset | 100 tenants, 500,000 synthetic SKUs, skewed hot SKUs |
| Operation mix | 65% reserve, 20% status lookup, 10% same-key retry, 5% cancel |
| Hot keys | 10% of SKUs receive 70% of reserve requests |
| Arrival rate | 50 → 100 → 200 → 300 req/s, each step held to steady state |
| Concurrency | Open arrival model; never represent whole systems with one sequential user |
| Resources | Document container CPU/RAM, pool size, DB IOPS, network latency |
| Isolation/DB config | PostgreSQL version, `READ COMMITTED` for sample flow, prod-like WAL/durability |
| Responses | Track successes, out-of-stock, retry conflicts, timeouts, system failures |

These ratios exist to **create a reproducible benchmark**, not to represent any specific business. For hot SKUs, match real `(tenant_id, sku)` skew; uniform random keys severely underestimate lock contention.

### 13.2. Metrics to Collect Simultaneously

- HTTP: offered vs. completed req/s, p50/p95/p99, timeouts, system and business errors;
- Java: CPU/GC, thread queues, Hikari active/idle/pending, acquire/usage durations;
- PostgreSQL: lock waits, deadlocks, transactions/s, WAL bytes/flush, disk read/write, replica lag;
- SQL: `pg_stat_statements` by query ID if enabled, `EXPLAIN (ANALYZE, BUFFERS)` on controlled test runs;
- Domain: committed reservations, negative stock counts (must be 0), reservation/outbox parity, duplicate deliveries;
- Background workers: outbox lag, retries, dead letters, consumer inbox dedup counts;
- Availability: connection failures, pool timeouts, unknown commit counts.

Never put raw `requestKey`, tenant IDs, or SQL bind values into **metric labels**. Use low-cardinality tags like `operation`, `outcome`, `pool_group`, and `error_class`; per-SKU or per-tenant tags explode cardinality and leak business data.

### 13.3. Avoiding Benchmark Traps

**Coordinated omission:** closed-loop clients slow down with the server and stop sending full offered load during stalls; separate offered arrival rate from completed throughput and configure tools properly to expose true tail latency.

**Warm vs. cold caches:** initial runs incur heavier I/O; record warm-ups and data resets. Never compare Build A cold against Build B warm.

**Measuring successes only:** excluding timed-out slow requests from latency histograms makes p95 look artificially “great” while users suffer outages.

**Relaxing isolation/durability:** never disable `fsync`, drop constraints, or weaken isolation relative to production just to hit benchmark numbers. Those numbers validate the wrong contract.

**Oversized pools hiding bottlenecks:** enlarging pools just queues more transactions on row locks, raising p99 without increasing throughput.

### 13.4. Before/After Optimization Report Template

| Metric at 300 req/s | Hypothetical Baseline | Hypothetical After Tuning | How to Interpret |
| --- | ---: | ---: | --- |
| Completed req/s | 250 | 295 | Verify retries/errors and unchanged workload |
| API p95 | 420 ms | 230 ms | Meets illustrative 250 ms goal if sample valid |
| API p99 | 1,200 ms | 500 ms | Still monitor tail behavior |
| Hikari acquire p95 | 140 ms | 20 ms | Pool wait dropped, though not sole proof of cause |
| Deadlocks/min | 4 | 0 | Requires adequate measurement window |
| Outbox lag p95 | 18 s | 6 s | Must align with event delivery SLAs |
| Oversells/duplicate commits | 0 | 0 | Invariant is a **hard gate**, never traded for latency |

These are **hypothetical numbers**, not measured test runs. Replace them with real results including methodology, variance, environment, and correctness verification. Never average p95 values across multiple instances; merge histograms or sample-weighted distributions properly.

## 14. Security, Authorization, and Data Safety as Acceptance Criteria

A design is incomplete if transactions are atomic yet Tenant A can read Tenant B's reservations.

### 14.1. Layered Security Gates

| Layer | Design | Verification Test |
| --- | --- | --- |
| API | Authenticate, authorize, server-derived tenant scope | Tampering with payload tenant cannot access other data |
| SQL | `PreparedStatement`, tenant predicate, no dynamic identifiers | Quotes/SQL syntax in inputs cannot alter query structure |
| PostgreSQL | Least-privilege app role; separate migration role; RLS if used | Log in as app role and verify denied unauthorized access |
| Connections | TLS where required, centralized secrets, rotation | Revoke old secret and confirm app switches to new secret |
| Data | Minimal outbox payloads, encrypted backups/retention | Zero unnecessary PII in outboxes, logs, and test artifacts |
| Observability | Bounded operation/error codes, low-cardinality labels | Synthetic leak canary never appears in forbidden channels |
| Operations | Audit schema/restore privileges, two-person review if required | Destructive data actions leave explicit decision trails |

With PostgreSQL RLS using `current_setting(...)`/session context, explicitly design **per-transaction context setup and reset**. Never set a tenant ID on a pooled session and forget to clear it—connections get reused across requests. App roles and owners/superusers differ in RLS bypass behavior, so test using the exact production role.

### 14.2. Never Use Logs as Audit Stores or Expose Idempotency Keys

Operational logs should contain:

```text
event=reservation_completed
operation=reserve_stock
outcome=success
elapsed_ms=83
request_id=<opaque server-generated ID>
```

Never log raw `Authorization`, `Cookie`, customer names/emails, full `ReserveStockCommand` dumps, raw `request_key` values, or SQL bind values in broad-access channels. Logging a Java `record` invokes `toString()`, risking accidental field dumps; `SQLException` messages can expose table/constraint names and values.

For metrics, stick to `operation=reserve_stock`, `outcome=conflict`/`success`, `error_class=connection`—omit `tenant_id`, `sku`, and `reservation_id` tags unless cardinality and access controls explicitly permit them.

To correlate specific events, store server-side `request_id` in access-controlled logs/traces paired with queryable business audits. Aggregated telemetry should never become a shadow copy of the `reservation` table.

### 14.3. Leak Testing with Canary Tokens

In test environments:

1. Seed **synthetic** tenants/SKUs and tokens containing markers like `SYNTHETIC_SECRET_001`.
2. Exercise successes, validation errors, `23505`, timeouts, and exception mapping.
3. Collect app logs, proxy logs, JDBC/ORM logs, PostgreSQL statement/error logs, trace payloads, and metric labels.
4. Assert the canary never appears in disallowed sinks and responses never expose raw `SQLSTATE` or DB hostnames.
5. Check whether collectors/exporters dump full payloads upon errors.
6. Re-run whenever upgrading frameworks, drivers, or agents that alter instrumentation defaults.

If a real secret leaks into logs, fixing code and dropping a log index is **not enough**. Rotate/revoke credentials, quarantine raw logs/archives/backups/exports, audit access, and execute incident response.

## 15. Backup, Recovery, and Durability Testing Plans

### 15.1. Post-Commit Durability vs. Disaster RPO

- **Commit durability:** application calls `COMMIT` and receives confirmation per DB config; surviving crashes/power loss depends on WAL, `fsync`, storage, and replication settings.
- **Disaster RPO:** on losing an entire environment/region or logical corruption, how far back the **verified recovery point** sits—governed by backups, WAL archives, replicas, and verification.
- **Disaster RTO:** elapsed time until **safe business writes** reopen—spanning isolation, restore, replay, reconciliation, and canaries, not merely DB startup time.

A read replica never replaces backups: accidental deletes, bad writes, and corruptions replicate immediately. An untested backup file **proves neither RPO nor RTO**.

### 15.2. What Must Backup Metadata Track?

| Metadata / Control | Why Needed |
| --- | --- |
| Backup ID, timestamp, physical/logical type | Select right source; know PITR capability |
| Manifest/checksums, size, permissions | Detect missing/corrupted files; govern access |
| PostgreSQL version, extensions, tablespaces | Ensure compatible recovery |
| WAL range, timeline, archive continuity | Enable accurate PITR |
| Encryption keys/certs & secret access | Avoid losing decryption capability in emergencies |
| Last restore drill | Evidence of actual restore duration and steps |
| Schema migration version | Match restored DB to compatible app version |
| Recovery owner & traffic gates | Prevent opening writes prior to reconciliation |

**Physical base backups + continuous WAL archives** support PostgreSQL PITR per official docs. Logical `pg_dump` cannot arbitrarily combine with physical WAL for PITR. Storage snapshots require consistent snapshotting across data/WAL/tablespaces per platform—never assume any random volume snapshot is a valid DB backup.

### 15.3. Recovery Scenario with Outbox

Suppose:

```text
13:50    Base backup ready.
13:58    Reservation R1 commits, outbox E1 saved.
13:59    E1 publishes; order consumer processes it.
14:00    Buggy job corrupts available counts across several SKUs.
14:02    Stop writers and start PITR before the corrupting job.
```

If PITR keeps `R1`/`E1`, restarting the worker may republish `E1`, so **consumer deduplication** must hold. If restoring **before 13:58**, PostgreSQL lacks `R1`/`E1` while the broker/order service already processed `E1`—a **cross-system inconsistency** requiring reconciliation by event ID and operation ID.

Never blindly replay all restored outbox rows without checking broker/consumer state. Track consumer offsets/watermarks and states to avoid duplicate side effects.

### 15.4. Post-Restore Reconciliation Matrix

| Component | Check | Write-Open Gate |
| --- | --- | --- |
| PostgreSQL | Schema, roles, WAL target, row counts, constraints, key lookups | PASS |
| Inventory | Non-negative `available`/`reserved`, ledger balance | Zero unexplained mismatches |
| Reservation | No duplicate keys, valid states, idempotency lookups | PASS |
| Outbox/inbox | Published, pending, dedup, and consumer states | Credible replay plan |
| Broker/order service | Event IDs, reservation IDs, post-PITR outcomes | Zero double side effects |
| Cache/search | Flush stale epochs or rebuild from source | Never transact on stale views |
| Secrets/privileges | Credentials restored/rotated, tenant permissions intact | PASS |
| Java deployment | App version compatible with restored schema, routes updated | PASS |

**Never check only `SELECT 1` or `/health`.** Those test connectivity/process liveness, not stock integrity, confirmed reservations, or absence of rogue old writers.

### 15.5. DR Drills

Rehearse on an **isolated cluster** with protected data:

1. Simulate primary loss or a job corrupting test inventory.
2. Preserve forensic evidence and fence the old primary so two primaries never accept writes.
3. Select verified backup/WAL and recovery target; bring up the new cluster.
4. Check schemas/versions, reads, roles, test transactions, and invariants.
5. Reconcile outbox, brokers, consumers, and caches by event ID.
6. Open read-only checks, synthetic write canaries, then ramp writes safely.
7. Measure **actual RPO**, **actual RTO**, mismatch counts, manual steps, and causes of target misses.
8. Log runbook fixes and verify backups remain healthy once service resumes.

A “successful restore” drill that cannot be repeated under incident stress—or depends on a lost secret—is an **operational failure** even if backup bytes were valid.

## 16. Operational Runbooks: From Symptoms to Controlled Actions

Runbooks must be usable under page-out stress. Each scenario needs **detection signals, blast radius, safe read-only checks, actions, stop conditions, and approvers**. Never keep a “fix-all” script that mutates data before root cause is identified.

### 16.1. Runbook Front Page

```text
SERVICE: Inventory Reservation (Java + PostgreSQL)
ENVIRONMENT: ...
OWNER: Application on-call / DB on-call / Incident commander
PRIMARY SOURCE OF TRUTH: PostgreSQL cluster identity ...
READ/WRITE ROUTES: service discovery references (no secrets)
BUSINESS INVARIANTS:
  - available >= 0
  - reserved >= 0
  - unique (tenant_id, request_key)
  - reservation + inventory + outbox atomic
  - idempotent event consumers
SLO: p95 < 250 ms at target load; error budget ...
DR: RPO 5 minutes; write RTO 60 minutes (illustrative targets)
DEPENDENCIES: broker, outbox worker, proxy, Redis/search if present
SECURITY: never log raw tokens, customers, or payloads
FIRST ACTION: confirm incident type, log Incident ID, assign owner
SAFE MODE: disable writes, pause consumers/schedulers per runbook
ESCALATION: DBA / SRE / business data owner / security
RECOVERY GATES: G0-G6, evidence, and approvers
```

Replace `...` with approved operational configs. Never embed credentials, encryption keys, raw connection URLs, or customer data in runbooks. Version runbooks alongside architecture changes instead of letting them rot on forgotten wikis.

### 16.2. Fast Read-Only Checks

**Application side:**

- API throughput, p50/p95/p99, errors/timeouts by `operation`;
- HikariCP active/idle/pending counts, acquire durations, connection usage durations;
- Blocked threads, GC pauses, CPU, and heap;
- Retry rates by error class, unknown `COMMIT` outcome counts;
- Outbox backlog size and oldest pending event age.

**PostgreSQL side**, authorized read-only observation queries:

```sql
-- Connect to right database with an observation role.
SELECT
    pg_is_in_recovery() AS is_standby,
    current_setting('transaction_read_only') AS session_read_only,
    pg_postmaster_start_time() AS started_at;

-- Backends, long transactions, and blocking chains (omit raw query text).
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    pg_blocking_pids(pid) AS blocking_pids
FROM pg_stat_activity
WHERE datname = current_database()
  AND backend_type = 'client backend'
ORDER BY xact_start NULLS LAST;

-- Cumulative database counters; compute rates via deltas over time.
SELECT
    xact_commit,
    xact_rollback,
    deadlocks,
    blks_read,
    blks_hit,
    temp_files,
    stats_reset
FROM pg_stat_database
WHERE datname = current_database();

-- Outbox backlog by event type, omitting payloads.
SELECT
    event_type,
    count(*) AS pending_events,
    min(created_at) AS oldest_pending
FROM reservation_outbox
WHERE published_at IS NULL
GROUP BY event_type;
```

Most `pg_stat_database` columns are **cumulative counters**, not requests/sec. Compute rates by dividing deltas across two samples by elapsed seconds, checking `stats_reset`. `pg_is_in_recovery() = false` alone does not prove a node is the **sole authoritative** primary; verify fencing, HA state, routing, and absence of rogue writers.

With `pg_stat_statements` enabled, inspect SQL shapes by `queryid`, total execution time, and shared blocks; never toggle full SQL bind logging in production where it might leak PII.

### 16.3. Runbook A — Slow API, Pool Exhausted

**Symptoms:** API p95 spikes, Hikari pending climbs, acquisition timeouts rise; average SQL times may still look fast.

1. Compare **pool acquire** wait times against **connection hold** and transaction durations.
2. Query `pg_stat_activity` to separate active SQL, lock waits, and `idle in transaction`.
3. Find transactions holding connections across HTTP/broker calls or huge data mappings.
4. Check CPU, I/O, WAL, and replica lag to see if DB is saturated.
5. On hot SKUs, check row-lock contention on `inventory` and retry rates.
6. Apply backpressure/rate limits and cap queues per policy when overloaded.
7. Enlarge pools only if DB headroom exists and testing proves larger pools raise **completed throughput and lower tail latency**.

**Halt changes** if errors/timeouts climb or invariants wobble. **Never** enlarge pools endlessly, mass-kill backends, or drop constraints just to push p95 down.

### 16.4. Runbook B — Deadlocks, Lock Waits, or Serialization Failures

**Symptoms:** PostgreSQL `SQLSTATE 40P01` or `40001` spikes, transaction p99 rises, reservation retries climb.

1. Inspect transaction ages, `wait_event_type=Lock`, `pg_blocking_pids`, and data update order.
2. Distinguish real deadlocks from long lock waits or pool queueing.
3. Verify every inventory/reservation use case acquires **locks in a consistent order**.
4. Retry **whole transactions** strictly with the same idempotency key, bounded attempts, and jittered backoff.
5. If a single hot row bottlenecks throughput, limit per-SKU concurrency or redesign quota partitioning **without weakening invariants**.
6. Write a two-connection controlled-lock regression test before marking the incident resolved.

**Never run `pg_terminate_backend` automatically in production** merely because a query is waiting: it may be committing/rolling back critical work or needed for auditing. Any termination requires DBA/incident-commander approval after weighing impact and commit-outcome ambiguity.

### 16.5. Runbook C — Growing Outbox Backlog or Duplicate Events

**Symptoms:** many `published_at IS NULL` rows, event age breaches SLA, consumers see duplicate `StockReserved`.

1. Verify source PostgreSQL transactions committed and outbox rows exist.
2. Check publisher connectivity, broker ACKs, retry queues, DLQs, and tenant/event routing.
3. Confirm **consumer inbox dedup** is active before replaying backlogs.
4. Where publish succeeded before `published_at` updated, allow **replaying the same event ID**, never generating a new event ID for the same event.
5. Restart workers with bounded concurrency/rates, watching pending age and error rates.
6. Reconcile orders/reservations before equating `backlog = 0` with business completion.

**Never bulk-update `published_at = now()` to silence alerts** without confirming broker/consumer receipt; doing so drops messages permanently.

### 16.6. Runbook D — Negative Inventory or Corrupted Reservations Detected

**Symptoms:** invariant checks report negative balances, duplicate reservations, or ledger/external mismatches.

1. **Close write gates** scoped to affected tenants/SKUs per severity; stop retries from compounding drift.
2. Preserve commit evidence, transaction IDs, event IDs, timestamps, and controlled DB snapshots.
3. Determine source of truth: stock ledgers, restocks/shipments/returns, reservation events, external orders.
4. Audit for writers bypassing standard repositories, admin SQL lacking tenant filters, or faulty migrations.
5. Design **audited, idempotent, approved repairs**—never blindly run `UPDATE inventory SET available = 0` across negative rows.
6. Test repairs on a clone, reconcile before/after, and record ambiguous transactions.
7. Reopen via canary before full writes only after invariants PASS and unauthorized writers are gone.

If `CHECK` remains valid while negative values appear, investigate deeply (disabled/unvalidated constraints, bad restores, querying wrong cluster/table). Never assume root cause from one dashboard chart.

### 16.7. Runbook E — Connection Loss or Suspected Split-Brain

**Symptoms:** `SQLSTATE 08xxx` surges, commit timeouts, unreachable primary, or active HA failover.

1. Confirm primary status via the **authoritative HA controller**, not just a ping.
2. Pause dangerous writes and block blind retries using fresh keys.
3. **Fence the old primary** at routing/network/role/HA layers before allowing the new primary to take writes.
4. Inspect replicas, backups, WAL, confirmed commit points, and actual RPO.
5. Refresh connection pools and routes intentionally; pooled connections can stay pinned to an old primary despite DNS updates.
6. Reconcile ambiguous-commit requests via request keys and outboxes/ledgers; flag `NEEDS_RECONCILIATION` where unverified.
7. Pass recovery gates and canaries; reopen writes only when **exactly one authoritative writer exists**.

A cluster answering ping and `SELECT 1` is still **unsafe** if dual writers exist or timelines diverged.

### 16.8. Runbook F — Migration Failure During Rolling Deployment

**Symptoms:** post-migration, some pods throw `42703` (undefined column), `23502` (not null), or `23505`, while newer pods stay healthy.

1. Halt rollout/contract migration and inspect schema versions across all shards.
2. Inventory running app APIs, workers, and batch versions.
3. Identify incompatible app/schema pairs and whether newer-schema data was already written.
4. Keep expanded schemas where safe and roll forward to compatible adapters; **never blindly roll code back to versions needing dropped columns**.
5. If repair/restore is required, reconcile post-migration data and side effects—never treat PITR as a lossless undo button.
6. Add contract tests/canaries to CI and contract only once zero old clients remain.

### 16.9. Runbook G — Secrets Found in Logs or Traces

**Symptoms:** API keys, session tokens, PII, or raw SQL bind values discovered in logs, metric tags, or traces.

1. Stop the leaking log/trace source and never copy raw secrets into tickets or chats.
2. Revoke and rotate exposed credentials; verify apps run cleanly with new secrets.
3. Quarantine raw logs, collector buffers, archives, backups, exports, and access permissions.
4. Coordinate with security/legal/owners per incident policy; preserve needed forensics.
5. Add synthetic leak canaries, review auto-instrumentation, and tighten dashboard access.

**Silencing loggers after a leak does not revoke already-exfiltrated tokens.** For non-rotatable PII, focus on containing copies, assessing impact, and notification obligations.

## 17. Approval Gates and Production Rollout Plan

Never declare **GO** merely because builds are green or canary `/health` returns `200`. Every gate has an owner and **explicit evidence**:

| Gate | PASS Evidence | Suggested Owner | On FAIL |
| --- | --- | --- | --- |
| **G0 — Requirements** | Invariants, SLO, RPO/RTO, tenant scope approved | Product + domain owner | Hold final tech selection |
| **G1 — Technology** | ADR, hard gates, PoC, cost, and ops reviewed | Tech lead + SRE/DBA | Re-measure or swap candidate |
| **G2 — Schema/transactions** | Constraints, SQL, tx boundaries, idempotency, outbox clear | App/data owner | Revise design |
| **G3 — Correctness** | Unit, real PostgreSQL integration, concurrency, fault tests PASS | QA + app owner | Block release |
| **G4 — Evolution/security** | Migration matrix, role/tenant tests, leak canaries PASS | App + security + DBA | Block release |
| **G5 — Performance** | Representative load, throughput/p95/p99, error budget met; invariants hold | Performance + SRE | Tune or adjust approved scope |
| **G6 — Recovery/ops** | Backup/WAL restore drill, reconciliation, runbooks, owners signed off | SRE/DBA + business | Never claim DR ready |
| **G7 — Rollout** | Canary/flags, monitoring, stop conditions, rollback-compatible version | Incident owner + release lead | Keep write traffic gated |

**G3/G4 can never be “compensated” by G5.** A 20 ms latency service that creates two reservations for one key or leaks across tenants must never ship.

### 17.1. Progressive Rollout

Illustrative sequence:

1. **Expand migration:** new schema stays compatible with running Java code, constraints do not break legacy writers; monitor DDL locks.
2. **Canary deploy:** small v2 slice receiving controlled synthetic test-tenant requests.
3. **Monitor:** track errors/timeouts, p95/p99, lock waits, pool pending, outbox lag, and invariants across v1 and v2.
4. **Ramp traffic:** step gradually with observation windows; never hide one version's errors inside cluster-wide averages.
5. **Halt on breach:** preserve new data, pause side-effecting workers if invariants break; never blindly PITR-rollback the DB.
6. **Close rollback window:** drop/contract legacy fields only once all APIs, workers, consumers, reports, and DR scripts drop dependencies.

**Lowest rollback-compatible version:** once v2 writes new enums/fields or stops populating old columns, reverting to v1 can be **unsafe** even if v1 containers start up. Release plans must record the lowest safe rollback version **after each phase**, rather than assuming a generic “rollback previous image” button.

### 17.2. Mandatory Stop Conditions

Trigger **write/canary halt and escalation** when:

- Negative stock, duplicate reservations, or same-key/same-payload double effects appear;
- Any ambiguous-commit request gets auto-retried with a different key;
- Consumers emit duplicate side effects or ledger/order reconciliation drifts;
- Tenant A reads or writes Tenant B data;
- API inputs leak sensitive values into forbidden logs/traces;
- Old primary remains unfenced or split-brain evidence appears;
- Sustained SLO breaches occur on p95/p99, infra errors, lock waits, or pool pending;
- Schema versions mismatch traffic-receiving app versions;
- DR drills fail RPO/RTO without an approved exception.

Never rely on “CPU > 80%” as the sole threshold: a database can deadlock or lock-stall at low CPU. Bind each stop condition to concrete signals, real thresholds, actions, and decision makers.

## 18. Final Practice Handoff Dossier Template

Learners compile an **evidence ledger**: every claim links either to a test result or an explicitly tracked open risk.

```text
PROJECT: Inventory Reservation
RELEASE CANDIDATE: ...
DATE / ENVIRONMENT: ...
CODE ARTIFACT / DB VERSION / MIGRATION VERSION: ...
DATASET / WORKLOAD PROFILE: ...
OWNERS:
  Domain: ...
  Java application: ...
  DBA/SRE: ...
  Security: ...

REQUIREMENTS:
  Business invariants: [links to approved specifications]
  Latency / throughput / availability SLO: ...
  RPO / RTO: ...
  Tenant / audit / compliance requirements: ...

ARCHITECTURE:
  Source of truth: ...
  Access technology: ...
  Event/outbox/consumer contract: ...
  Transaction and isolation: ...
  Cache/search policy: ...
  ADR ID + alternative evaluation: ...

VERIFICATION:
  Unit: PASS/FAIL + report ID
  Integration PostgreSQL: PASS/FAIL + report ID
  Concurrency / idempotency: PASS/FAIL + report ID
  Failure / unknown commit: PASS/FAIL + report ID
  Migration v1-v2: PASS/FAIL + report ID
  Security / tenant / PII: PASS/FAIL + report ID
  Load / p95/p99/error rate: PASS/FAIL + report ID
  Backup restore + reconciliation: PASS/FAIL + drill ID

OPERATIONS:
  Dashboard and alerts: ...
  Runbook version: ...
  Recovery/failover owner: ...
  Lowest rollback-compatible app version: ...
  Canaries / stop conditions: ...

OPEN RISKS:
  Risk ID | severity | evidence | mitigation | owner | due date

DECISION:
  G0-G7: PASS/FAIL/CONDITIONAL
  GO/NO-GO:
  Approver and timestamp:
```

**Never mark `PASS` or `GO` just because this lesson includes sample code.** The Java/SQL here are design templates, not executed production runs. Real dossiers attach CI reports, load tests, fault-injection logs, and restore drills. If any check was skipped, record `NOT RUN` with a reason and owner—never write “probably fine.”

### 18.1. Example Open Risk Register

| ID | Risk | Impact | Mitigation | GO Condition |
| --- | --- | --- | --- | --- |
| R-01 | Hot SKU lock contention | Higher p99, timeouts | Skewed load tests, throttling, model review | Peak SLO PASS |
| R-02 | Lost commit ACK + client retries new key | Duplicate reservation | Stable API request-key contract, status lookup | Fault test PASS |
| R-03 | Outbox duplicate delivery | Duplicate order side effects | Unique inbox, post-publish crash tests | Replay test PASS |
| R-04 | Legacy clients break on new schema | Partial deployment outage | Expand/backfill/contract, v1/v2 matrix | Compatibility test PASS |
| R-05 | Incomplete WAL archive | RPO missed | WAL monitoring, restore drills, backup validation | DR owner sign-off |
| R-06 | Tenant leak in queries or telemetry | Data exposure | SQL scoping, RLS/role tests, log canaries | Security gate PASS |

High-severity risks never silently become “mitigated” merely by writing docs. **Completed mitigation** means tested with an owner and verified evidence.

## 19. Capstone Scenario: A “Green” System That Is Unsafe

During a readiness review, a team presents:

```text
Deployment: 100% pods healthy
Migration: success
Database CPU: 38%
Completed throughput: 300 req/s
API p95: 180 ms
Outbox backlog: 0

However:
  - Same-key different-payload test returned success instead of conflict.
  - One final SKU unit has two committed RESERVED reservations.
  - Event publisher emitted E42 twice; consumer created two orders.
  - Migration added NOT NULL, breaking v1 workers.
  - Restore drill took 25 minutes yet skipped payment reconciliation.
```

**Verdict:** must be **NO-GO**, despite gleaming performance dashboards and health checks. At least three correctness hard gates failed, and backward compatibility broke. A fast restore means nothing without RPO and business-state reconciliation.

### Layer-by-Layer Diagnosis

1. **Idempotency:** requires `UNIQUE (tenant_id, request_key)` plus payload comparison. Never look up by key and return success when payloads differ.
2. **Overselling:** two requests with distinct keys must update the same `inventory` row conditionally (`available >= quantity`) inside a transaction with row-count checks—never from cache values or a prior `SELECT`.
3. **Duplicate events:** at-least-once outbox publishing is expected; consumers need deduplication/inboxes keyed by stable event IDs.
4. **Schema evolution:** enforce new constraints only after all legacy writers/workers comply; use expand + transitional versions + backfill/gates.
5. **Recovery:** post-restore, reconcile emitted events, external payments/orders, and post-target writes, confirming only one authoritative writer exists.
6. **Release:** hold gates, fix each root cause, rerun matching suites, and only then re-evaluate SLOs/capacity.

### What Would Change the Decision?

Once integration tests prove zero overselling under concurrency, same-key idempotency handles replays/conflicts properly, consumers deduplicate across crashes, v1/v2 migrations stay compatible, recovery includes full reconciliation, and p95/p99/error rates meet targets under representative loads, the review board can **reconsider GO**. Even then, it remains an explicit recorded operational decision—never an automatic outcome from one score or isolated green test.

## 20. Practice Exercises and Self-Check Questions

**Exercise 1 — Technology selection.** A team places PostgreSQL, Redis, JPA, and Kafka into one scoring sheet and picks the highest total score as their “database.” What is wrong with this evaluation? Separate the decisions properly.

**Exercise 2 — Hard gates.** A document store scores highest on throughput and cost, yet the PoC fails to show atomic commits across reservations and inventory under the chosen data model. May it be picked based on its higher total score?

**Exercise 3 — Weighted scoring.** Using section 4's table, recompute scores for PostgreSQL and distributed SQL. If “load distribution” rises from 10% to 30% (reducing other weights), can you assume the winner stays unchanged without recalculating?

**Exercise 4 — Inventory race.** `available=1`, and two independent requests both `SELECT available` seeing `1`, then both run `UPDATE available = 0`. Why can this create two reservations? What SQL fixes it?

**Exercise 5 — Idempotency.** Two requests share `request_key` with different payloads: one reserves 1 unit of `SKU-A`, the other reserves 3 units of `SKU-B`. Is returning the old reservation without checking payload valid?

**Exercise 6 — Out-of-stock outcome.** The sample code rolls back when stock is insufficient. If a client retries the same key after restocking, can the reservation succeed? What must the design add if retries must always return **the exact prior rejection**?

**Exercise 7 — Pre-commit crash.** Java executed `INSERT reservation` and deducted stock, then the worker dies before inserting outbox or committing. What data may exist after recovery?

**Exercise 8 — Commit timeout.** A client sends reserve, `COMMIT` finishes in PostgreSQL, yet the HTTP response drops. The client retries with a **different** request key. What is the risk, and which endpoint solves it?

**Exercise 9 — Outbox duplicates.** Publisher sends `StockReserved(E42)` cleanly and dies before updating `published_at`. Restart republishes `E42`. What must the consumer guarantee?

**Exercise 10 — Testing with H2.** H2 unit tests pass for two concurrent reservations. Does that prove PostgreSQL production won't oversell? What environment/tests are required?

**Exercise 11 — Timing-flaky tests.** A concurrency test calls `Thread.sleep(100)` to “make sure threads overlap,” passing sometimes and failing other times. How do you control the schedule deterministically?

**Exercise 12 — New schema.** A migration adds `expires_at NOT NULL` while some legacy Java workers still omit the field. What happens? List safer phases.

**Exercise 13 — Adding indexes.** An outbox query needs a new index. Why measure write/WAL costs, and why can't `CREATE INDEX CONCURRENTLY` run inside a PostgreSQL transaction block?

**Exercise 14 — Metric labels.** A dashboard splits p95 by `customer_id` and `sku`, each having hundreds of thousands of values. Name two risks and propose replacement labels.

**Exercise 15 — SLOs and benchmarks.** After tuning, p95 for **successful requests** drops from 400 ms to 180 ms, while timeouts jump from 0.2% to 4%. Can this optimization be considered successful?

**Exercise 16 — Pool exhaustion.** Hikari active/max = 40/40, pending = 80, PostgreSQL CPU = 25%, and many backends wait on `Lock`. Should you immediately raise pool size to 160? What should you measure first?

**Exercise 17 — RPO/RTO.** Daily backups report success, and a demo restore takes 20 minutes. Does that prove a 5-minute RPO and 60-minute write RTO are met? What checks are missing?

**Exercise 18 — PITR and events.** Post-PITR, the DB lacks reservation `R1`, yet the broker already processed `E1` before the recovery point. Should you recreate `R1` with a new key and republish `E1`?

**Exercise 19 — Rollbacks.** New Java code writes only `expires_at` and the schema already dropped the old field. Can you safely roll containers back to Java v1 simply by redeploying the old image?

**Exercise 20 — Release decision.** Load tests pass 300 req/s with p95 under 250 ms, yet a tenant-isolation test finds one query missing the tenant filter. G5 passes, G4 fails. May the team declare GO calling it a “rare edge case”?

### Suggested Answers

1. Those four sit at different layers: PostgreSQL is a DBMS, JPA is a Java ORM/access layer, Redis is typically a cache/store with its own model, and Kafka is an event broker. Separate into **source of truth**, **Java access layer**, and **auxiliary components**, evaluating each on its proper criteria.
2. **No.** Atomicity is a hard requirement. Redesign the data model/protocol and prove via tests, or eliminate the candidate.
3. PostgreSQL `4.40/5`, distributed SQL `3.70/5` under the workshop table. Whenever weights change, recompute completely summing to 100% with matching evidence rather than extrapolating from old scores.
4. Unlocked `SELECT` before non-conditional `UPDATE` causes a check-then-act race. Use `UPDATE ... SET available=available-? WHERE available>=?` in a transaction, check affected rows, and insert reservation/outbox in the same commit.
5. **No.** Idempotency keys must bind to the stored payload. Same key with different payload must trigger a conflict per contract rather than silently returning another transaction's result.
6. **Yes**, because out-of-stock rolled back the reservation/key. If failures must stay sticky across retries, persist a terminal failure/idempotency row using dedicated concurrency control and transactional protocols.
7. Within one uncommitted PostgreSQL transaction, the pending reservation, stock deduction, and outbox must all roll back together; never leave deducted stock without a reservation. Separate pre-commit crashes from **post-commit** lost ACKs in tests.
8. Risks creating a second reservation or double-reserving stock. Reuse the **same request key** and status-lookup endpoint; reconcile `UNKNOWN` outcomes against committed state before ever switching keys.
9. Consumers need a unique event/inbox key persisted **in the same transaction as side effects**, or equivalent idempotent handling at the target. Outboxes alone do not guarantee single delivery.
10. **No.** H2 does not prove PostgreSQL row locking, `SQLSTATE`, `JSONB`, or index semantics. Use real PostgreSQL, multiple connections, fixtures, and controlled contention tests.
11. Use latches/barriers or fault hooks right before SQL/commit across two independent connections, recording execution order and asserting invariants rather than fixed sleeps.
12. Old writers hit `23502` not-null violations; add nullable first, upgrade writers, backfill per business rules, validate, then enforce constraints once legacy writers drain.
13. Indexes raise insert/update, storage, and WAL costs; `CONCURRENTLY` forbids transaction blocks and leaves `INVALID` indexes on failure. Run non-transactionally, monitor, and clean up.
14. High-cardinality identifiers leak data and cause time-series/cardinality explosion. Use bounded tags like `operation`, `outcome`, `pool_group`, `error_class`; look up individual requests via authorized logs/traces.
15. **No.** Spiking timeouts distort success-only p95 into a “false green.” Evaluate SLOs/error budgets across all offered/completed requests while maintaining correctness.
16. **Not immediately.** Lock contention is evident; adding connections worsens lock queueing. Measure query/tx durations, blocking PIDs, hot SKUs, retries, pool usage, and DB I/O before tuning pools.
17. **No.** Missing manifest/WAL chains, verified RPO recovery points, schema/data restoration checks, reconciliation, canaries, and time until **safe writes** reopen.
18. **Never replay blindly.** Reconcile stable operation/event IDs against broker/consumer and order state; design targeted repair without duplicating side effects.
19. **Uncertain and usually unsafe.** Legacy code may expect dropped columns or misunderstand new data; track lowest rollback-compatible versions and roll-forward/repair plans.
20. **NO-GO.** Tenant isolation is a hard security gate; strong performance never excuses broken access control. Fix the query/role and re-pass security tests before approval.

## 21. Final Acceptance Checklist

### Technology Selection and Design

- [ ] Requirements, invariants, load, SLO, and RPO/RTO signed off by business owners.
- [ ] Hard requirements separated from scoring criteria; scores never mask correctness or security gaps.
- [ ] Source of truth, Java access layer, and auxiliary caches/brokers/search evaluated separately.
- [ ] ADR records rejected options, assumptions, benchmarks, costs, risks, and revisit triggers.
- [ ] Schema includes PK/unique/FK/check, tenant scope, workload-driven indexes, and clear transaction boundaries.
- [ ] Inventory/reservation/outbox commit atomically; zero remote side effects inside DB transactions.
- [ ] Idempotency covers same-key/same-payload, mismatched payloads, retries, timeouts, and `UNKNOWN` outcomes.
- [ ] Consumers implement deduplication; event replay and ordering are governed.

### Test Suite and Capacity

- [ ] Unit tests cover validation, mapping, and state transitions.
- [ ] Real PostgreSQL integration tests verify constraints, SQL, and rollbacks.
- [ ] Multi-connection concurrency tests prove zero overselling and zero lost updates.
- [ ] Fault injection covers pre/post-commit, outbox publish, and consumer ACKs.
- [ ] Security tests verify tenant isolation, SQL injection defense, secret/PII canaries, and DB roles/RLS.
- [ ] Migration tests verify v1/v2 coexistence, backfills, compatibility, and lowest rollback version.
- [ ] Load tests specify dataset, hot keys, read/write mix, arrival models, and error outcomes.
- [ ] p95/p99, completed throughput, timeouts, pool/locks/WAL/IO measured alongside invariants.
- [ ] Backup/WAL/PITR restore drills verify RPO/RTO, DB/broker/order reconciliation, and writer fencing.

### Operations and Handoff

- [ ] Runbooks include owners, escalation, write-halt gates, read-only diagnostics, and stop conditions.
- [ ] Dashboards break down by operation/outcome without PII or request IDs in metric labels.
- [ ] Alerts cover latency, transaction errors, backlogs, replication, capacity, and invariants.
- [ ] Secret rotation, privilege audits, log retention, and incident response are documented.
- [ ] Release gates G0–G7 carry PASS/FAIL evidence; never force GO when a mandatory gate fails.
- [ ] Canary rollout, phased schema changes, and lossless rollback paths are ready.
- [ ] Open risks carry severity, owners, mitigations, due dates, and sign-offs.
- [ ] ADR, test reports, load reports, DR drills, and runbooks are versioned for future maintainers.

**Key takeaway:** A persistence choice is incomplete when you merely pick PostgreSQL, JPA, or another database. **A trustworthy solution** proves three things together: **the technology satisfies business invariants and constraints; the test suite actively falsifies bad assumptions; and runbooks enable safe operations, incident response, and recovery**. When any one of the three is missing, never substitute overconfidence or “green” dashboards—document the gap, test it, and make evidence-backed decisions.
