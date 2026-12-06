# Establishing Data Store Selection Criteria from Real Requirements

In the **Storage Requirements** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, the key task is not jumping straight to a familiar database product, but translating application needs into a **verifiable set of selection criteria**. Those criteria guide data models, schemas, queries, indexes, transactions, isolation levels, concurrency control, and Java persistence boundaries. They also govern connection error handling, schema evolution, security, backups, recovery, and performance optimization.

A ticketing system may need to confirm a unique seat within a few hundred milliseconds, keep years of payment history, support keyword event search, and analyze daily revenue. All of these touch data yet have **different workload profiles and guarantees**. Forcing everything into one data store merely to "simplify architecture" risks data corruption, query bottlenecks, or excessive operational overhead.

After this lesson, learners will be able to:

- Turn business descriptions into concrete requirements for correctness, query shapes, scale, latency, availability, and recovery.
- Distinguish **hard constraints** from **trade-off criteria**, and build a weighted, evidence-backed selection matrix.
- Compare relational, document, key-value, search, analytical, and specialized stores in context.
- Design experiments proving choices against realistic workloads, including network faults, concurrent writes, data growth, and recovery.
- Record architectural decisions alongside assumptions, risks, and re-evaluation triggers.

## 1. What Does "Data Store" Mean Here?

In this lesson, a **data store** is any component persisting data for an application: relational database, document database, key-value store, search engine, analytical store, time-series database, or object storage. A **data warehouse** is only one analytical subset, not a catch-all term for storage.

Define each store's role before comparing products:

| Role | Responsibility | Examples |
| --- | --- | --- |
| **Authoritative source** | Decides valid business state and executes valid writes | Ticket orders, remaining seats, payment transactions |
| **Read model** | Fast display-oriented queries; rebuildable from source | Events currently on sale, public profiles |
| **Cache** | Reduces latency and query load | Short-lived list of featured shows |
| **Analytical store** | Aggregates history and measures trends | Tickets sold per hour, revenue by channel |
| **Backup/archive** | Restores or retains history per policy | Consistent snapshots, archived WAL, long-term files |

One product can serve multiple roles, yet **roles do not magically change with technology**. A read replica is not automatically a historical backup; a persistent cache is not automatically suitable as a transactional system of record; a fast-aggregating warehouse does not necessarily handle high-contention seat reservations.

## 2. Start from Business Behavior, Not Products

Describe real user actions and what happens when the system fails. For a ticketing platform:

1. Users search events by city, date, and keyword.
2. Users pick a seat; the system places a temporary hold.
3. Payment results arrive; the order transitions to confirmed when preconditions hold.
4. Staff inspect reports of total tickets sold by venue, event, and time.
5. When a transaction outcome is unclear due to a dropped connection, support must reconcile it.

Clarify every step with **data, access patterns, failure impact, and acceptance metrics**:

| Business flow | Data & access pattern | Correctness to protect | Typical traits |
| --- | --- | --- | --- |
| Seat hold | Read/write by `event_id`, `seat_id`; many users competing for the same seat | Never grant two active holds on the same seat | Short transactions, high concurrency, conditional writes |
| Payment | Lookup by `payment_id`/external ref; state transition + audit trail | Never apply the same payment confirmation twice | Idempotency, auditability, ambiguous commit handling |
| Event search | Multi-filter, sorting, possibly full-text search | Displayed data matches published freshness rules | Read-heavy; tolerates bounded lag |
| "My Tickets" page | Lookup orders by `customer_id`, paginated | After payment, displayed state never misleads customer | Selective reads; often needs read-your-writes |
| Sales reporting | Historical scans, JOINs, multi-dimensional GROUP BYs | No double-counting; consistent metric definitions | Analytical queries, large volume, bounded staleness |

Clearly **no single latency or consistency rule fits the whole system**. For seat holds, authoritative correctness at write time beats ultra-fast stale caches. For search, fast filtering and text indexing outweigh multi-row transactions. For dashboards, data freshness and metric accuracy matter more than millisecond single-row `UPDATE`s.

### 2.1. Questions to Ask Before Writing Requirements

- Which actors or systems may create, update, delete, and query data? Where is the authoritative source?
- Which flows cannot tolerate stale reads? Which tolerate seconds or minutes of lag?
- What are the real query keys, filters, sorts, returned row counts, and JOIN patterns?
- Are there concurrent writes to the same object? Which rules must hold when requests arrive simultaneously?
- How much data exists today, how fast does it grow, how long is it kept, and what share is "hot"?
- If connectivity drops right at commit, what happens on client retry?
- What is the impact of losing a host, a zone, or accidentally deleting data? What RPO/RTO apply?
- What operational experience, budgets, security rules, and deployment limits constrain the team?

Where answers remain uncertain, mark them as **assumptions needing verification**. Never pass unverified guesses off as approved technical specifications.

## 3. Writing Measurable, Testable Requirements

Statements like "fast queries", "never lose data", or "supports many users" cannot compare technologies. Good requirements state **scope, thresholds, load conditions, measurement method, and signoff owner**.

Below is a **hypothetical requirement set for practicing specifications**, not a universal standard:

| ID | Verifiable requirement | Verification target | Priority |
| --- | --- | --- | --- |
| R1 | Never confirm two active holds on the same seat under 500 concurrent competing requests | Concurrency test & constraint reconciliation | Mandatory |
| R2 | Seat-hold API achieves p95 ≤ 250 ms and p99 ≤ 700 ms at 300 req/s on target data and hardware | End-to-end load test | Key target |
| R3 | Request IDs identify retries; zero extra holds created after client loses commit response | Network-drop test & replay with same request ID | Mandatory |
| R4 | Search results reflect confirmed changes within 60 seconds for ≥ 99% of events | End-to-end lag monitoring | Target |
| R5 | 12-month reports complete within 10 seconds at p95 under 20 concurrent queries | Analytical query benchmark | Target |
| R6 | Transactional data achieves RPO ≤ 5 minutes and RTO ≤ 45 minutes for defined failures | Cluster-loss & restore drill | Mandatory |
| R7 | Customer and payment data enforce least privilege, encryption, and retention policies | Access, config, and process audit | Mandatory |
| R8 | Compatible schema changes deploy while two app versions run concurrently | Expand–migrate–contract test | Important |

**p95** means 95% of measurements meet or beat the threshold, not the average duration. For fair comparisons, fix load generation, dataset size, hardware, read/write mix, cache state, and client-to-DB measurement scope. Passing a 100-row test on a laptop proves nothing about 100 million rows under real load.

### 3.1. Traffic and Capacity Need Growth Models

Hypothetical assumptions:

- Starts with 8 million tickets and 120 million clickstream events, growing by 1.2 million tickets/month.
- Average order contains 2.5 ticket lines; transaction history, indexes, WAL, replicas, and backups add separate space.
- Peak hours see ~8:1 read:write ratio, while seat holds for a blockbuster event create **hot keys**.
- Reports require 3-year retention; sensitive transaction data follows dedicated retention rules.

Capacity estimates are not merely `rows × payload_bytes`. Include row overhead, indexes, WAL, replicas, snapshots/backups, temp files, history, and traffic spikes. Measure real data samples to refine assumptions.

## 4. Turning Needs into Selection Criteria

Effective criteria cover both correctness and operational lifecycle cost:

| Criterion group | Key questions | How to gather evidence |
| --- | --- | --- |
| **Consistency & transactions** | Need multi-row/entity atomicity, unique constraints, foreign keys, isolation? | Race tests, rollback tests, commit semantics review |
| **Queries & data model** | Keyed filters, JOINs, full-text, aggregations, time series, or document retrieval? | Real query suite, execution plans, index analysis |
| **Latency & throughput** | p95/p99 at peak? Hot keys or long transactions? | Benchmarks at target scale and concurrency |
| **Freshness** | Need read-your-writes or tolerate replica/cache lag? | Sync tests and cross-store lag measurement |
| **Capacity & growth** | Growth rate, retention, archival, partitioning, scaling limits? | Capacity forecasts, multi-fold growth tests |
| **Availability & recovery** | Failover, backups, PITR, RPO, RTO, accidental-delete recovery? | Fault drills and timed restores |
| **Security & governance** | Access control, encryption, auditing, data isolation, residency? | Config reviews, audit trails, policy checks |
| **Evolution & integration** | Schema migrations, CDC/outbox, Java drivers, observability? | Dual-version deploy test, pipeline tests |
| **Lifecycle cost** | Infra, ops, scaling, backups, transfer, staffing costs? | Forecasts for current and 12–24 month horizons |
| **Team capability** | Can the team operate, troubleshoot, tune queries, and recover it? | Runbook drills, skill assessment |

### 4.1. Disqualifiers vs. Trade-Off Criteria

Divide requirements into two classes:

1. **Hard constraints:** non-negotiable rules—for instance, enforcing "at most one active hold per seat", data residency laws, meeting RPO/RTO, or least-privilege access controls.
2. **Trade-off criteria:** weighed once candidates pass all hard constraints—for example, monthly spend, read scalability, automation, schema convenience, or reporting lag.

A system 20% faster that fails a mandatory transaction guarantee **must be rejected rather than rescued by weighted points**. A document store might support multi-document transactions; a distributed SQL store might support SQL and horizontal scaling—always verify **exact product version, configuration, transaction scope, latency, and failure behavior** rather than deciding from category labels.

### 4.2. Distinguish Capability from Guarantee

"Supports transactions", "has replication", "has backups", and "has indexes" list features, not guarantees:

- Does a transaction span one row, one partition, or multiple objects? Which anomalies does its isolation stop?
- Once commit succeeds, what WAL durability conditions were enforced? Can recent commits be lost during failover?
- How far can read replicas lag, and how do apps read their own writes?
- Do backups support PITR, restore cleanly in tests, and remain consistent with data and WAL?
- Do indexes match real predicates, sorts, JOINs, full-text queries, and data cardinality?

No technology automatically delivers guarantees if misconfigured or misused by the application.

## 5. Comparing Data Store Families by Access Pattern

| Store family | Strengths | Limits requiring verification |
| --- | --- | --- |
| **Transactional relational DB** | Constrained business state, transactions, JOINs, selective queries, clear schemas | Write scaling, hot-row contention, massive JOIN cost, migrations and indexes |
| **Document database** | Nested structures typically read/written by aggregate, evolving fields | Multi-document transactions, unique constraints, JOINs, indexing, distribution |
| **Key-value store** | Key lookups, sessions, caches, counters, simple state | Ad-hoc queries, multi-key operations, durability and eviction/TTL settings |
| **Search engine** | Full-text search, faceted filtering, ranking, autocomplete | Post-index freshness, transactions/source authority, updates/deletes |
| **Columnar analytical store / warehouse** | Wide scans, aggregations, multi-dimensional analytics | Single-row writes/UPDATEs, ingestion lag, concurrency, scan costs |
| **Time-series database** | Continuous time-ordered metrics, downsampling, retention, windowed queries | Label cardinality, historical edits, business transactions |
| **Object storage** | Large files, images, documents, long-term logs, file-based analytics | Per-entity queries, cross-file transactions, latency, metadata sync |

Never conflate a category with every product inside it. Products in the same family vary widely in concurrency, consistency, indexing, security, Java driver support, and cost. Base final decisions on target-version docs and experiments.

### 5.1. Why Not Use One Single Store for Everything?

For ticketing, one architecture might look like:

~~~mermaid
flowchart LR
    C["Java Application"] -->|"Bookings / payments"| T[("Authoritative transactional store")]
    C -->|"Event search"| S[("Search store")]
    C -->|"Fast reads"| K[("Cache")]
    T -->|"Outbox / CDC"| P["Sync pipeline"]
    P --> S
    P --> A[("Analytical store")]
    A --> B["Dashboards"]
    T -->|"Consistent backups + logs"| R[("Isolated recovery store")]
~~~

The transactional store owns bookings and payments. Search and analytical stores update within declared freshness contracts; caches can be lost and rebuilt. Backups exist for recovery, not live serving.

However, **every extra store adds operational cost**: sync pipelines, retries, deduplication, schema coordination, permissions, auditing, alerting, and recovery. For small apps with light reporting, a single relational DB with well-chosen indexes and queries can be the better choice. Split stores only with clear evidence of need, risk, or performance limits.

## 6. Weighted Evaluation Matrix

After filtering out options failing hard constraints, score eligible candidates on a **1–5** scale (1: poor fit; 5: strong fit) across weights summing to **100**. Weighted scores make trade-offs transparent; they never replace testing or override hard constraints.

Hypothetical scoring example for *the primary transactional store of a ticketing app*. Scores illustrate the math, not general verdicts on product families:

| Criterion | Weight (%) | Option A: Relational SQL | Option B: Document store |
| --- | ---: | ---: | ---: |
| Constraint & correctness support | 30 | 5 | 3 |
| Multi-key business queries | 20 | 5 | 3 |
| Multi-object transactions | 15 | 5 | 3 |
| Performance under projected load | 15 | 4 | 4 |
| Schema changes & integration | 10 | 4 | 5 |
| Operations, recovery & team skills | 10 | 4 | 3 |
| **Weighted total / 100** | **100** | **93** | **67** |

Scoring formula: `Σ(weight × score/5)`. Option A: `30×5/5 + 20×5/5 + 15×5/5 + 15×4/5 + 10×4/5 + 10×4/5 = 93`. Option B: `30×3/5 + 20×3/5 + 15×3/5 + 15×4/5 + 10×5/5 + 10×3/5 = 67`.

**Note:** real product scores must come from requirements and tests. If an option violates a hard constraint, mark it **DISQUALIFIED** instead of letting scores rationalize it. Record evidence sources (test, benchmark, ops review) and confidence levels, and align weights with business owners so the matrix does not simply echo tech preferences.

### 6.1. Never Use One Matrix for Two Different Workloads

For analytical dashboards, weights shift toward scanned bytes, aggregation speed, historical storage, incremental updates, compute cost, and resource isolation. A warehouse might win for dashboards while completely failing seat-hold writes. The outcome may be **a primary store plus a specialized companion store**, provided ownership and data flows stay explicit.

## 7. Proving Selection via PoC and Representative Workloads

A **Proof of Concept (PoC)** must answer "does this option meet our criteria under realistic conditions?"—not merely "can the app connect to the database?".

### 7.1. Experiment Design

1. **Freeze assumptions:** host specs, DB version, dataset, index count, Java pool, schema, read/write ratio, and concurrency; note any differences across candidates.
2. **Generate realistic data:** hot/cold key skew, historical time distribution, varied order states, large enough that indexes and caches do not mask real costs.
3. **Run real business flows:** contended seat holds, payment confirmations, order lookups, searches, and multi-dimensional reports. Run real queries, not just `SELECT 1`.
4. **Measure properly:** throughput, end-to-end p50/p95/p99, errors, conflicts, retries, lock waits, I/O, CPU, heap, pages scanned, WAL growth, and backups.
5. **Inject faults:** drop network at commit, kill processes, restart DB, trigger failover, throttle replication, replay duplicate events, and constrain resources.
6. **Test recovery:** restore backups and required logs into an isolated environment, measure RPO/RTO, and verify data integrity and schema compatibility.
7. **Record outcomes:** mark PASS/FAIL per requirement with evidence; update scores or disqualify candidates.

Never conclude a store "handles 300 req/s" solely from generator throughput. If reads return stale data, seat holds duplicate, or clients ignore errors, high RPS proves nothing about correctness.

### 7.2. Example of Two Distinct Tests

| Test | Required passing evidence |
| --- | --- |
| 500 clients concurrently hold the same seat | At most one valid hold exists at inspection time; all other callers get explicit outcomes; zero partial writes |
| 20 concurrent 12-month dashboards during peak ticket sales | Analytical queries meet their threshold **and** ticket-booking p95/p99 stays within SLO |

If the second test fails, you do not automatically replace the transactional DB. You may optimize queries, add summary tables, cap concurrency, or move dashboards to a dedicated read store/warehouse. Measured evidence and ops cost determine the best choice.

## 8. How Java Persistence Boundaries Influence Selection

In Java, data store choice goes hand in hand with **repository contracts** and error handling. A solid repository goes beyond CRUD: it expresses invariants, request identity, and required transaction semantics.

Example business contract:

~~~java
import java.time.Instant;
import java.util.Optional;
import java.util.UUID;

record HoldResult(UUID holdId, Instant expiresAt) {}

interface SeatHoldRepository {
    // Return stored result if the same requestId is replayed.
    Optional<HoldResult> findByRequestId(UUID requestId);

    // Must enforce rule: at most one valid hold per seat.
    HoldResult holdSeat(
            UUID eventId, String seatId, UUID customerId, UUID requestId);
}
~~~

`holdSeat` defines the **contract**, without implementation. In a relational DB, seat holding can rely on locks/unique constraints, transactions, and properly modeled expiration logic. Never assume a plain unique index on `(event_id, seat_id)` across all expired records automatically enforces "currently active": active state, release logic, and race protection must be explicit. In another store family, prove equivalent invariants using its real transaction and conditional-write capabilities.

### 8.1. Illustrating Atomic Update Checks with JDBC

A simpler case maintains remaining ticket counts in an `event_inventory` row keyed by `event_id`, with non-negative `available` and integer `version`:

~~~sql
CREATE TABLE event_inventory (
    event_id UUID PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

-- Atomic update; bind the same positive quantity in both positions.
UPDATE event_inventory
SET available = available - ?,
    version = version + 1
WHERE event_id = ?
  AND available >= ?;
~~~

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import java.util.UUID;
import javax.sql.DataSource;

public final class InventoryWriter {
    private final DataSource transactionStore;

    public InventoryWriter(DataSource transactionStore) {
        this.transactionStore = transactionStore;
    }

    public boolean decrease(UUID eventId, int quantity) throws SQLException {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity must be positive");
        }

        String sql = "UPDATE event_inventory "
                + "SET available = available - ?, version = version + 1 "
                + "WHERE event_id = ? AND available >= ?";

        try (Connection connection = transactionStore.getConnection()) {
            connection.setAutoCommit(false);
            try {
                int changed;
                try (PreparedStatement statement =
                        connection.prepareStatement(sql)) {
                    statement.setInt(1, quantity);
                    statement.setObject(2, eventId);
                    statement.setInt(3, quantity);
                    changed = statement.executeUpdate();
                }

                if (changed != 1) {
                    connection.rollback();
                    return false;
                }
                connection.commit();
                return true;
            } catch (SQLException | RuntimeException error) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackError) {
                    error.addSuppressed(rollbackError);
                }
                throw error;
            }
        }
    }
}
~~~

This illustrates only **a conditional update inside one local transaction**, not full seat-hold logic. Real systems persist hold records, statuses, expirations, idempotency, access checks, and events/outbox in matching transaction boundaries. If connectivity drops during `COMMIT`, clients cannot tell whether it finished; reconcile via request/hold IDs instead of repeating the decrement. Specific seat-holding mechanisms must also handle expiry and seat release.

This exact requirement drives data-store evaluation: the store must provide mechanisms to guard concurrent updates along with traceable, recoverable guarantees. **Convenient SQL is helpful; operational correctness is decisive.**

## 9. Choices Must Also Satisfy Connection Faults, Schemas, and Security

A database passing benchmarks can still fail in production if it neglects these operational criteria.

### 9.1. Retries, Replication, and Availability

- **Error before sending:** safe to retry if business rules permit.
- **Error during commit:** outcome may be **indeterminate from the client**; use idempotency keys, unique constraints, or authoritative status lookup before re-issuing.
- **Async replicas:** may serve stale state; flows needing read-your-writes must route to compliant sources.
- **Failover:** define write authority, split-brain prevention, unreplicated commit handling, and client reconnection.

### 9.2. Schema Evolution

When Java apps run multiple versions concurrently during rollouts, the chosen store must support compatible migrations: **expand schema → dual read/write & backfill → contract old paths**. Document stores likewise need structure versioning and missing-field handling; "flexible schema" does not mean "zero migrations".

### 9.3. Data Protection and Recovery

Selection must cover least-privilege access, encryption in transit/at rest as required, auditing, retention, policy-driven deletion, key management, and storage residency. For backups, verify restoring the **matching data and app versions** within RTO and RPO bounds. Replication never replaces backups because accidental deletes and bad writes replicate too.

Even for rebuildable search or analytical stores, measure backfill time and verify source retention. If rebuilding a critical dashboard takes days, "rebuildable" will not meet RTO.

## 10. Calculating Lifecycle Cost and Re-Evaluation Triggers

Evaluate full-lifecycle cost rather than disk GB rates alone:

| Component | Questions to estimate |
| --- | --- |
| Compute & I/O | Peak read/write load, heavy queries, batches, index builds, vacuum/compaction |
| Storage | Base data, indexes, replicas, WAL, snapshots, backups, growth |
| Network | Cross-region sync, cross-service reads, exports/imports |
| People | Deployment, upgrades, monitoring, incident response, training |
| Recovery | Restore drills, multi-point retention, downtime duration |
| Product lock-in | Data migration effort, driver/query/API rewrites, managed-service limits |

Forecast **current, 12-month, and 24-month** spend across growth scenarios. An option cheap at small scale can turn pricey as scans and egress climb. Conversely, adding specialized stores prematurely can cost more in ops overhead than it saves in performance.

Define **re-evaluation triggers**, such as transactional p95 breaking SLO despite query tuning, reports raising lock waits or CPU on the write primary, persistent ingestion lag breaches, or measured restore times exceeding RTO. When triggers fire, the team has objective data to resize, re-index, split workloads, or change architecture.

## 11. Architecture Decision Record (ADR) Template

Every store selection deserves a concise decision record so newcomers understand why the technology was chosen:

~~~text
Title: Select transactional data store for ticketing system
Status: Proposed / Accepted / Needs Review

Needs:
- Deduplicated seat holds under 500 concurrent competing requests
- Seat-hold API p95 <= 250 ms at 300 req/s
- RPO <= 5 minutes; RTO <= 45 minutes

Scope:
- Authoritative source for seat inventory, holds, ticket orders
- Excludes full-text search and analytical dashboards

Hard constraints:
- Atomic updates, concurrency control, idempotency
- Testable backup/restore; access control meeting policy

Options considered:
- A: transactional relational database
- B: document store with suitable transaction support

Evidence:
- Workload, dataset, version, configuration, test results
- Failover, restore, migration, and cost forecast checks

Decision and trade-offs:
- Choose option meeting all hard constraints; note remaining risks
- Assign owner, review schedule, and re-evaluation triggers
~~~

An ADR captures **evidence at the time of decision**. If data, traffic, or business needs shift later, revisiting the choice does not mean the original decision was wrong in its original context.

## 12. Case Study Exercise

A team is building a new ticketing platform with these assumed details:

- 50,000 concurrent users during ticket drops; several thousand competing for seats at a major event.
- Must prevent overselling seats and double-confirming payments.
- App provides event search by keyword, venue, and date.
- 24-month analytical dashboard tolerating up to 10 minutes of lag.
- Must recover from cluster loss with 5-minute RPO and 45-minute RTO.
- Engineering team knows Java/JDBC and relational DB operations; little experience operating distributed search clusters.

**Practice requirements:**

1. Split into at least three workloads: transactional, search, and reporting; list the five most critical queries or commands.
2. Propose five hard constraints and five trade-off criteria, with test methods for each.
3. Build a weighted matrix **specifically for the transactional store**; do not mix search scoring into the same table if roles differ.
4. Propose a single-store or multi-store architecture, specifying authoritative sources, sync lag, and retry handling.
5. Design a PoC testing concurrent seat holds, dropped connections at commit, p95/p99 latency, and backup restoration.
6. Write a concise ADR stating the choice, evidence still required, and re-evaluation triggers.

**Reference analysis direction:** start with a transactional store offering constraints and transactions suited for seat holds; use queries/indexes within it for basic search if benchmarks pass, moving to a dedicated search store only when full-text features or query scale require it. Dashboards can begin as bounded read queries and graduate to an analytical store once volume or isolation demands it. Outbox/CDC pipelines need deduplication, reconciliation, and observable lag. Final selection is confirmed only after contention testing and recovery drills.

## 13. Pre-Signoff Data Store Selection Checklist

- [ ] Documented business flows and authoritative sources per data type.
- [ ] Captured representative queries/writes with concurrency demands and realistic sample sizes.
- [ ] Defined invariants, transaction scopes, isolation levels, and ambiguous-commit handling.
- [ ] Attached thresholds, load levels, measurement setups, and signoff owners to every performance requirement.
- [ ] Specified freshness, read-your-writes, and cross-store lag bounds.
- [ ] Estimated capacity, growth rates, retention, indexes, replicas, and backups.
- [ ] Separated hard constraints from weighted trade-off criteria.
- [ ] Verified actual product and version behavior, including limits and trade-offs.
- [ ] Collected PoC evidence across correctness, latency, concurrency, failover, schema migrations, and restore.
- [ ] Planned access governance, sensitive-data protection, audits, and RPO/RTO recovery.
- [ ] Accounted for lifecycle TCO, team skills, and vendor lock-in risks.
- [ ] Recorded the decision in an ADR with explicit re-evaluation triggers.

**Key takeaway:** choosing a data store is a **decision driven by workload and business guarantees**. Start from what must stay true, turn requirements into measurable criteria, eliminate candidates failing hard constraints, weigh trade-offs with evidence, and validate against realistic data and failures. A dependable Java persistence architecture may span multiple stores, provided **write authority**, **read freshness**, and **incident recovery** always remain crystal clear.
