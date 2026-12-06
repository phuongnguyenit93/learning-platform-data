# Relationships Between Correctness, Durability, Performance, and Availability

## 1. Why Must All Four Goals Be Evaluated Together?

A data persistence system needs to do more than **write data to a database**. It must also ensure data has valid meaning, survives promised failures, serves requests within acceptable time limits, and stays operational when parts fail.

Consider a Java inventory-reservation service:

1. A customer submits a request to reserve 2 items with a unique request ID.
2. The system checks stock, deducts the quantity, and creates a reservation record.
3. After the transaction succeeds, the system returns the reservation ID.
4. A separate process reads the event and sends a confirmation notification.

Looking solely at whether SQL statements run without errors misses essential questions:

- **Correctness:** Will two customers buying the last item concurrently drive stock negative? Will retrying a request create two orders?
- **Durability:** If the database server loses power right after the API returns success, does the transaction survive?
- **Performance:** How many requests per second can be handled? How do p95/p99 latencies shift under heavy load?
- **Availability:** If the primary database node fails or the network partitions, what can users still read or write?

These four goals are tightly coupled. Improving one can raise the cost of another, though some designs advance multiple goals at once. Define clearly what the system **commits to** before selecting an architecture.

## 2. Understanding Each Goal Properly

| Goal | Core question | Example evaluation metrics | Common mechanisms |
|---|---|---|---|
| **Correctness** | Do outcomes satisfy business and data rules across all supported scenarios? | No overselling; each `request_id` yields one valid result; no unauthorized data exposure | SQL constraints, transactions, isolation, locks, version checks, authorization checks, idempotency |
| **Durability** | Does committed data survive the failure classes in the chosen failure model? | Confirmed transactions remain after process or server restarts; meets committed RPO | Transaction log/WAL, flush to durable storage, replication, backups, and recovery drills |
| **Performance** | How fast does the system respond, and how much work can it do with given resources? | Write p95 latency under target threshold, steady throughput, no connection exhaustion | Indexes, query design, batching, connection pools, caching, load distribution, minimizing lock hold time |
| **Availability** | Over an observation window, can the system execute its promised operations? | Request success rate, downtime duration, recovery RTO | Redundancy, monitoring, failover, timeouts, load shedding, functional isolation, operational drills |

**Correctness** comprises two layers to distinguish:

- **Business-rule correctness:** for instance, non-negative stock, balanced debits and credits, only account owners viewing their records.
- **Published consistency semantics:** for instance, whether a read immediately after a write sees the new data, and how concurrent transaction ordering behaves.

**Durability** is tied to a **commitment milestone** and **failure model**. “Written in application memory”, “SQL sent”, “database returned COMMIT success”, and “acknowledged by multiple storage nodes” do not automatically carry equal guarantees. Even an ACID-compliant database needs proper logging, storage, replication, and recovery configuration.

**Performance** must be measured via distributions, not averages alone. An API averaging 30 ms while having a 5-second p99 can trigger timeouts, retries, and cascading system overload.

**Availability** does not mean every operation must succeed during every outage. A service may keep serving historical reads while pausing new writes to protect correctness. Measure availability per promised operation category.

### Metrics Do Not Substitute for One Another

- **Latency:** time from receiving a request to sending a response; track p50, p95, and p99 per API.
- **Throughput:** transactions/requests completed per unit time; always evaluate alongside error rate and latency.
- **Availability:** fraction of eligible operations completing per the service contract within a measurement window.
- **RPO (Recovery Point Objective):** maximum acceptable data loss on recovery, usually expressed as a time span.
- **RTO (Recovery Time Objective):** target duration to restore service after an incident.

RPO and RTO are **targets**, not guaranteed results simply because backups or replicas exist. Validate them through failure drills.

## 3. Relationships and Tradeoffs Among the Four Goals

### 3.1. Correctness and Performance

To prevent overselling inventory, updates must run under safe concurrency controls. Row locks, constraint checks, conflict detection, or stricter isolation can cause transactions to wait, abort, and retry—increasing latency.

However, dropping locks or constraints for speed usually just shifts the cost into cleaning up corrupted data. Good design can be **both correct and faster**, such as a single conditional update directly in the database:

```sql
UPDATE stock
SET available = available - 2
WHERE sku = 'BOOK-01' AND available >= 2;
```

Count the reservation as successful only if the statement affects exactly **1 row**. The relational database serializes concurrent updates to the same row; once remaining stock is insufficient, the predicate fails after the prior transaction finishes. This protects a rule on **one row**; rules spanning multiple rows or systems may require transactions, locks, or stronger isolation.

### 3.2. Durability and Performance

To ensure `COMMIT` survives crashes, databases typically write a transaction log (such as WAL) and, depending on configuration, flush it to durable storage before acknowledging. Synchronous disk flushes and waiting for replica acknowledgments add latency compared to keeping data only in RAM.

Techniques like group commit, batching, and faster storage hardware reduce overhead while preserving guarantees. Conversely, disabling sync mechanisms for prettier latency numbers **alters durability guarantees** and must be weighed against power-loss or crash risks.

### 3.3. Availability and Correctness Under Network Faults

When nodes cannot communicate, a distributed system must decide whether to continue accepting writes. If multiple nodes independently write data governed by a strict invariant (such as total stock not exceeding a cap) without coordination, outcomes can conflict.

The CAP theorem addresses **consistency in the sense of single-copy read/write behavior (linearizability)** and availability during a **network partition**. It is not identical to the “C” in ACID, nor does it claim every system permanently picks two of three traits. During a partition, a system needing strong consistency may reject writes on one side to avoid dual writers; a system prioritizing responses on multiple sides must adopt weaker consistency semantics paired with explicit reconciliation rules.

For stock, two isolated regions cannot both sell the entire remaining inventory and hope to merge later. Offline/multi-region writes require pre-allocating regional quotas, invariant-preserving merge mechanisms, or rejecting writes when safety cannot be guaranteed.

### 3.4. Durability and Availability

A primary with an **asynchronous** replica responds quickly to writes and can still serve reads if the primary fails. Yet if the primary acknowledges commits before the replica receives the logs, failing over to a lagging replica can **lose transactions already reported as successful**.

**Synchronous** replication to a required quorum reduces the risk of losing acknowledged writes when one node fails, at the cost of waiting on peers and rejecting writes if quorum is unavailable. Distinguish:

- **Replication** helps maintain service when a node fails; it does not replace backups.
- **Backups** support recovery from accidental deletes, ransomware, logic bugs replicated to all nodes, or wide-scale disasters; they do not provide instant failover.
- **Actual recovery** depends on failure scope, flush/ack settings, surviving copies, and drill results.

### 3.5. Performance and Availability

Caches, read replicas, connection pools, and load balancing increase capacity. Yet caches can serve stale data, and unbounded retries can drive an already slow database into complete overload.

When load exceeds capacity, queues, lock hold times, and timeouts climb—ultimately degrading both useful throughput and availability. Concurrency limits, budgeted timeouts, backpressure, and shedding non-critical features protect availability far better than letting every request pile in.

### Diagram of Core Relationships

```mermaid
flowchart TD
    A["Business rules<br/>and consistency semantics"]
    B["Transactions, constraints,<br/>isolation, idempotency"]
    C["Durable logging,<br/>replication, backups"]
    D["Indexes, batching, caching,<br/>pooling, and query tuning"]
    E["Failover, load shedding,<br/>incident recovery"]

    A --> B
    B -->|Protects invariants; may increase lock waits| D
    B -->|What does COMMIT guarantee?| C
    C -->|Syncing multiple copies can add latency| D
    C -->|RPO and recovery capability| E
    D -->|Overload increases errors/timeouts| E
    E -->|Degraded modes must still honor contracts| A
```

There is no universal fixed priority order for all systems. Lock down **invariants that must never break** and **response contracts** first, then pick cost-effective tradeoffs for performance, durability, and availability.

## 4. What ACID Helps With—and What It Doesn't

A relational database transaction is commonly summarized by ACID:

| Letter | Meaning | Practical connection |
|---|---|---|
| **Atomicity** | Group of changes succeeds together or rolls back together | Deducting stock and creating the reservation must succeed together |
| **Consistency** | Transaction transitions valid state to valid state per declared/enforced rules | `CHECK`, `UNIQUE`, foreign keys, and business logic prevent invalid states |
| **Isolation** | Controls how concurrent transactions observe and affect one another | Prevents anomalies like lost update, non-repeatable read, or write skew per isolation level |
| **Durability** | Committed data survives failures covered by storage guarantees | Depends on transaction logs, flushes, configuration, and failure scope |

Three common misconceptions:

1. **ACID does not infer arbitrary business rules.** The database cannot know “a customer may reserve at most 3 tickets” unless the app encodes that rule using constraints, atomic operations, or proper transactions.
2. **Isolation is not a binary on/off switch.** `READ COMMITTED`, `REPEATABLE READ`, and `SERIALIZABLE` differ across DBMSs. For instance, two transactions reading different rows and writing cross-dependent updates can experience **write skew** unless guarded properly. Consult your specific DBMS documentation when selecting isolation levels.
3. **A local transaction does not automatically cover HTTP, brokers, or payment gateways.** Calling an external API mid-transaction before `COMMIT` can leave split state if one side succeeds and the other fails. Use patterns like transactional outbox, idempotency, sagas, or reconciliation per business requirements.

## 5. Java/PostgreSQL Example: Data Integrity and Durable Event Recording

Goal: each reservation request has a unique `request_id`; stock never goes negative; the reservation record and outbound event live in the **same transaction**. This example uses PostgreSQL at `READ COMMITTED` isolation.

### 5.1. Schema and Invariants

```sql
CREATE TABLE stock (
    sku TEXT PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0)
);

CREATE TABLE reservations (
    id UUID PRIMARY KEY,
    request_id UUID NOT NULL UNIQUE,
    sku TEXT NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE outbox (
    event_id UUID PRIMARY KEY,
    aggregate_id UUID NOT NULL REFERENCES reservations(id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    published_at TIMESTAMPTZ
);
```

Here:

- `CHECK (available >= 0)` stops negative stock even if another write path bypasses Java validation.
- `UNIQUE (request_id)` prevents two successful outcomes for a single request key.
- The transaction ensures reservation data and outbox events commit or roll back together.
- Primary key and `UNIQUE` indexes accelerate lookups on those keys; avoid creating redundant duplicate indexes solely for those queries.

### 5.2. Write Path Inside One Transaction

```java
import javax.sql.DataSource;
import java.sql.*;
import java.util.UUID;

public final class ReservationService {
    private final DataSource dataSource;

    public ReservationService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public UUID reserve(UUID requestId, String sku, int quantity)
            throws SQLException {
        if (requestId == null || sku == null || sku.isBlank() || quantity <= 0) {
            throw new IllegalArgumentException("Invalid request");
        }

        try (Connection c = dataSource.getConnection()) {
            c.setTransactionIsolation(Connection.TRANSACTION_READ_COMMITTED);
            c.setAutoCommit(false);

            try {
                UUID reservationId = UUID.randomUUID();
                int inserted;

                try (PreparedStatement p = c.prepareStatement("""
                    INSERT INTO reservations (id, request_id, sku, quantity)
                    VALUES (?, ?, ?, ?)
                    ON CONFLICT (request_id) DO NOTHING
                    """)) {
                    p.setObject(1, reservationId);
                    p.setObject(2, requestId);
                    p.setString(3, sku);
                    p.setInt(4, quantity);
                    inserted = p.executeUpdate();
                }

                if (inserted == 0) {
                    // Retry of the same request: return the committed outcome.
                    try (PreparedStatement p = c.prepareStatement("""
                        SELECT id, sku, quantity
                        FROM reservations
                        WHERE request_id = ?
                        """)) {
                        p.setObject(1, requestId);
                        try (ResultSet rs = p.executeQuery()) {
                            if (!rs.next()) {
                                throw new SQLException("request_id not found");
                            }
                            if (!sku.equals(rs.getString("sku"))
                                    || quantity != rs.getInt("quantity")) {
                                throw new IllegalArgumentException(
                                    "request_id reused with different payload");
                            }
                            UUID existing = (UUID) rs.getObject("id");
                            c.rollback();
                            return existing;
                        }
                    }
                }

                int updated;
                try (PreparedStatement p = c.prepareStatement("""
                    UPDATE stock
                    SET available = available - ?
                    WHERE sku = ? AND available >= ?
                    """)) {
                    p.setInt(1, quantity);
                    p.setString(2, sku);
                    p.setInt(3, quantity);
                    updated = p.executeUpdate();
                }
                if (updated != 1) {
                    throw new IllegalStateException("Insufficient stock");
                }

                try (PreparedStatement p = c.prepareStatement("""
                    INSERT INTO outbox
                        (event_id, aggregate_id, event_type, payload)
                    VALUES (?, ?, 'RESERVATION_CREATED',
                        jsonb_build_object(
                            'reservationId', ?, 'sku', ?, 'quantity', ?))
                    """)) {
                    p.setObject(1, UUID.randomUUID());
                    p.setObject(2, reservationId);
                    p.setString(3, reservationId.toString());
                    p.setString(4, sku);
                    p.setInt(5, quantity);
                    p.executeUpdate();
                }

                c.commit();
                return reservationId;
            } catch (SQLException | RuntimeException ex) {
                try {
                    c.rollback();
                } catch (SQLException rollbackFailure) {
                    ex.addSuppressed(rollbackFailure);
                }
                throw ex;
            }
        }
    }
}
```

This intentionally uses PostgreSQL syntax (`ON CONFLICT`, `jsonb_build_object`). When `request_id` collides, PostgreSQL's `UNIQUE` enforcement waits for the competing transaction's outcome; under `READ COMMITTED`, the subsequent `SELECT` sees the newly committed row. Checking `sku` and `quantity` blocks reusing the same key for two different requests.

This write path does **not** call a broker or external API while holding the transaction open. A separate worker polls the outbox, publishes events, and marks them published; either worker or consumer can encounter duplicates after a crash, so consumers must remain idempotent (for example, tracking processed `event_id` values).

If `commit()` times out or drops the connection, the Java side may **not know** whether the transaction committed. Never assume failure and generate a new request key. The client resends the **same `request_id`**, queries the existing outcome, and creates a new reservation only if the prior one truly never happened. Operations with external side effects require additional reconciliation.

**Limitations of this example:** The conditional update protects single-row stock. If business rules impose limits across multiple SKUs, global quotas, cross-row policies, or multi-DB writes, analyze concurrency anomalies and design appropriate locking/isolation. Production systems also need tuned connection pools, timeouts, DB privileges, and data cleanup schedules.

## 6. Analyzing Behavior Along a Failure Timeline

Suppose an HTTP client sends the key `R-42`.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant DB as PostgreSQL
    participant W as Outbox worker

    C->>A: reserve(request_id=R-42)
    A->>DB: BEGIN; INSERT reservation
    A->>DB: UPDATE stock; INSERT outbox
    A->>DB: COMMIT
    DB-->>A: COMMIT succeeded
    Note over A,C: HTTP response may be lost here
    C-->>A: Retry with same request_id=R-42
    A->>DB: Check existing key
    DB-->>A: Return existing reservation
    A-->>C: Same reservation ID
    W->>DB: Poll unpublished outbox
    W-->>C: Notify via separate channel
```

Specific scenarios worth examining:

| Incident | Risk | Safeguards and costs |
|---|---|---|
| App dies before `COMMIT` | Partial changes might linger | DB rolls back incomplete transactions; client retries with same key |
| Response lost after `COMMIT` | Client unsure of success; risks duplicate records | Idempotency key and result lookup; account for “commit outcome unknown” |
| Two requests compete for last stock | Oversell, lost update | Row-level conditional update and row-count check; lock wait may rise |
| Primary dies before async replica receives log | May lose acknowledged transactions if failing over to lagging replica | Consider sync/quorum per RPO; trades off latency and write availability |
| Network partition between nodes | Both sides accept conflicting writes | Leader/quorum rules, pre-split quotas, or reject writes when uncertain |
| DB alive yet connection pool exhausted | Cascading timeouts, degraded availability | Load limits, properly sized pool, short queries, timeouts, and backpressure |
| Stale cache | Users see outdated stock | Define stale-read policy, invalidation/versioning; final decision stays in DB |
| Accidental delete replicated | Replicas also delete data | Independent backups, point-in-time recovery, and actual restore drills |

Takeaway from this table: **you cannot infer durability from having replicas**, nor can you infer correctness from returning HTTP 200.

## 7. Choosing Persistence Boundaries by Commitment Level

A Java application's persistence boundary should answer three questions: **who owns the data**, **which operations must be atomic**, and **when is “success” reported to the client**.

A common separation:

- **Domain/service layer:** owns business invariants, validates intent, decides transaction scopes.
- **Repository/data-access layer:** runs parameterized SQL, maps data, handles optimistic locking/row counts, and translates DB errors cleanly.
- **Transaction boundary:** encloses updates that must succeed together; stays short, avoiding external service waits.
- **Outbox/event publisher:** delivers committed changes externally at least once; consumers handle duplicates safely.
- **Operations/recovery:** manages durable write configuration, replicas, backups, permissions, monitoring, and recovery runbooks.

Pushing rules expressible via `UNIQUE`, `CHECK`, foreign keys, and atomic updates down into the DB is a strong practice. Java-side checks are still needed for clear errors and authorization, yet **check-then-write** without concurrency controls cannot uphold invariants.

### Which Approach Fits When?

| Need | Implementation approach | What to verify |
|---|---|---|
| Conditional update on a single row | `UPDATE ... WHERE ...` + row-count check | High write contention, no write path bypassing the invariant |
| Multi-table changes in one DB together | Transaction + constraints; isolation matched to potential anomalies | Rollbacks, deadlocks, timeouts, bounded retries |
| Prevent overwriting concurrent user edits | Optimistic locking via `version` column or ETag | Conflict detection and clear notification/merge |
| Syncing changes to a broker | Transactional outbox | Publisher retries, duplicate events, backlog, idempotent consumers |
| Multi-region writes needing strong consistency | Leader/quorum or consensus service | Availability during partitions and cross-region latency |
| Very high read volume | Indexes, caching, read replicas | Data freshness and flows needing read-your-writes |

Never use a cache as the final decision source for stock or balances unless it guarantees invariant-preserving consistency. Never stretch a transaction across sending emails, HTTP payment calls, or unpredictable waits.

## 8. Service Objectives and Business-Driven Decisions

An architecture choice only makes sense against measurable objectives. Illustrative example for the reservation service (numbers below are **hypothetical for discussion**, not industry standards):

| Dimension | Hypothetical target | Decisions to examine |
|---|---|---|
| Correctness | 0 negative stock cases or single `request_id` creating two reservations | Constraints, transactions, idempotency, concurrency testing |
| Durability | Zero loss of confirmed reservations on single DB node failure | Commit/replication config and failure model; measure actual RPO |
| Performance | Write p95 under 200 ms at 300 req/s, error rate within threshold | Load testing, indexes, lock wait times, pools, capacity planning |
| Availability | 99.9% of valid writes succeed in window; target RTO 15 minutes | Failover, alerts, runbooks, error definitions, and drills |

“No data loss on single-node failure” **is not enough** to promise zero loss on datacenter power loss, logic bugs, or accidental deletion. Every guarantee must state its **supported failure scope**.

Priorities shift by business domain:

- **Money transfers:** never misaccount or double-charge; when outcome is uncertain, return “processing/reconciling” instead of a false success.
- **Inventory reservation:** never oversell; when DB writes are unsafe, allow catalog browsing while pausing new reservations.
- **News feed:** prioritize read latency and availability, accepting slightly delayed updates within published bounds; data access permissions must still remain exact.
- **Analytics reporting:** recompute derived data from durable sources, speed up via batches and snapshots; explicitly label data cutoff timestamps.

## 9. Measuring and Verifying with Real Faults

To tell which goal a change improves or harms, monitor both **business outcomes** and **infrastructure**:

- **Correctness:** invariant violations, duplicate `request_id` entries, detected conflicts, failed reconciliation jobs.
- **Durability:** recovery drill results, replica lag, latest recovery point, backup restore checks, actual RPO delta.
- **Performance:** p50/p95/p99 per operation type, **successful** throughput, lock waits, slow queries, pool/CPU/IO saturation.
- **Availability:** error rates per endpoint, timeouts, detection and recovery times, failover counts, actual RTO.

Valuable tests:

1. **Contention:** start with 5 items, send 100 distinct requests each reserving 1 item. At most 5 confirm; stock never goes negative.
2. **Duplicates:** send multiple concurrent calls with the same `request_id` and payload. Successful responses reference one reservation; outbox emits only one event.
3. **Disconnect at `COMMIT` boundary:** inject a timeout after DB may have committed; client retries with the same key without double-deducting stock.
4. **Component failure:** kill the app, a DB node, or sever network links in a test environment; record returned errors, surviving data, and recovery duration.
5. **Restore:** restore from backups and logs to a chosen timestamp; compare achieved RPO/RTO against targets.
6. **Overload:** ramp traffic safely; note when p99, lock waits, queues, and timeouts spike, then verify load limits and backpressure.

A resilient system **alerts on user-facing outcomes**, not solely on “DB process is running”. A live database whose write requests time out en masse is still an availability outage.

## 10. Misconceptions to Avoid

- **“Using transactions means data can never be wrong.”** Transactions need proper invariants and isolation; buggy business logic can still commit.
- **“Having two replicas prevents data loss.”** Async replicas can lag, and bad writes replicate to every node.
- **“A successful `COMMIT` prevents loss under any failure.”** Guarantees depend on DBMS, settings, hardware, and failure model; backups and restore testing remain essential.
- **“Adding a cache always improves quality.”** Caches lower latency yet introduce staleness and invalidation complexity.
- **“More retries are always better.”** Retries without idempotency, deadlines, and backoff duplicate data or amplify overload.
- **“High availability means writes are always allowed.”** Controlled write rejection can be the right choice to preserve business invariants.

## 11. Design Checklist for a New Persistence Feature

Before implementation, answer:

1. **Invariants:** what must never be invalid? Which constraints belong directly in the schema?
2. **Concurrency:** which operations can race? What isolation, lock, version, or atomic update truly blocks the race?
3. **Commit:** after which milestone is “success” returned? How are unknown `COMMIT` outcomes handled?
4. **Idempotency:** which key do clients retry with, for how long, and what happens if the same key arrives with a different payload?
5. **Failure scope:** how far are app crashes, DB node loss, partitions, zone loss, and logic data loss tolerated? What are RPO/RTO targets?
6. **Load:** how are p95/p99, successful throughput, lock wait, and saturation measured under realistic traffic?
7. **Degradation:** when quorum is lost or DB is overloaded, which endpoints stay readable, which stop writes, and what status do clients receive?
8. **Recovery and security:** have backups/restores been tested? Are least-privilege DB roles, encryption, secret management, and schema migrations controlled?

### Self-Check

**Scenario A:** The API committed an order yet lost the network before returning HTTP 200. Should the client resend with a new key or the old key? Why?

**Scenario B:** A primary has one async replica, normally with very low write lag. The primary fails right after a successful `COMMIT`. Can we claim RPO is 0? What else is required?

**Scenario C:** A cache lowers read p95 from 100 ms to 10 ms but occasionally serves stale stock. Can that cached value be used to decide selling the last item? Where must the invariant be protected?

**Suggested answers:** (A) Reuse the old key and check the stored outcome because the `COMMIT` status may be unknown; (B) No, because the replica may lack the log and we must inspect sync acknowledgment, failover, and failure scope; (C) The cache can serve display needs per freshness policy, yet reservation decisions must rely on atomic writes/transactions protecting stock at the authoritative source.

Good persistence design does not maximize a single metric in isolation. It specifies **what must never break**, **when data counts as durable**, **what load must be served**, and **which operations stay safe under failure**, then measures and verifies those commitments in practice.
