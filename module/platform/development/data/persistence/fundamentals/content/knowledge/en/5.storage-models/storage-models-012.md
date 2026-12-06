# Limitations of Choosing Technology Solely by the SQL or NoSQL Label

> **Chapter:** Storage Models  
> **Module:** DATA_PERSISTENCE_FUNDAMENTALS  
> **Context:** Designing persistence for Java applications based on data models, queries, indexes, transactions, isolation, and concurrency control; while considering connection failures, schema evolution, security, backups, and performance.

## 1. Opening Scenario: Is "Just Pick NoSQL to Scale" Enough?

An e-commerce team is designing order storage. Two opinions emerge:

- "Orders are critical, so just pick **SQL**, because NoSQL has no transactions."
- "The system will have huge traffic, so pick **NoSQL**, because SQL cannot scale."

Both are **premature conclusions**. "SQL" typically suggests relational databases and the SQL query language; "NoSQL" is a broad umbrella covering document, key–value, wide-column, or graph stores. Yet consistency, transactional capabilities, isolation levels, distribution models, query limits, and operational cost are **properties of a specific product, version, configuration, and deployment**—not deducible from a label.

For instance, an order system may need to:

1. Create an order and deduct inventory in a single correct transactional unit.
2. Read order history by customer, timestamp, and status.
3. Integrate product search, revenue analytics, and recommendations.
4. Absorb heavy traffic spikes during promotional campaigns.
5. Recover from node outages, network partitions, or accidental deletions.

No simple "SQL or NoSQL?" answer resolves all five requirements. This lesson focuses on **a verifiable methodology for asking questions and selecting technology**, rather than ranking two broad labels absolutely.

After this lesson, learners will be able to:

- Explain why SQL/NoSQL is an incomplete taxonomy for storage capabilities.
- Distinguish **data models**, **query languages**, **transactions**, **consistency models**, **distribution**, and **durability commitments**.
- Translate a business problem into concrete selection criteria and experiments.
- Design Java persistence boundaries without letting technology choices obscure business invariants.
- Evaluate operational, migration, data-safety, and long-term cost risks before locking in an architecture.

## 2. What Do "SQL" and "NoSQL" Actually Tell You?

### 2.1. SQL Is First and Foremost a Language

**SQL** (*Structured Query Language*) is a language for declaring, manipulating, and querying data, especially prevalent in relational databases. A relational DBMS typically offers tables, rows, columns, keys, constraints, and SQL execution.

However, **supporting SQL syntax does not mean two systems share transactional semantics or storage architecture**. A columnar analytical engine, a traditional relational database, and a distributed SQL database may all accept SQL while differing substantially in:

- Latency for single-record updates vs. scanning billions of rows.
- How joins, indexes, transactions, and distributed queries execute.
- Log synchronization, replication, failover, and recovery mechanics.
- Concurrency limits, optimal workloads, and pricing models.

In technical conversation, "SQL database" is often shorthand for **relational database**, yet architectural comparisons must specify which property layer is being discussed.

### 2.2. NoSQL Is an Umbrella Label for Multiple Models

**NoSQL** is not the name of a single protocol, data format, or consistency guarantee. The term is commonly expanded as *not only SQL* to emphasize data organizations beyond the traditional relational model.

| Model Family | Typical Data Organization | Common Strengths | Details Requiring Individual Verification |
| --- | --- | --- | --- |
| **Key–value** | Key → value | Simple key lookups, sessions, caches, compact state | Secondary-attribute lookups, atomic operations, durability, TTL |
| **Document** | JSON/BSON or equivalent documents | Nested objects, aggregate-oriented reads | Indexes, joins/lookups, partial updates, multi-document transactions |
| **Wide-column / column-family** | Rows by partition key and clustering key | High write volume, queries shaped around partition keys | Hot partitions, off-key queries, consistency, tombstones |
| **Graph** | Vertices, edges, properties | Multi-hop relationships, path finding, dependency webs | Traversal depth, distributed scaling, transactions |
| **Time-series / event store** | Timestamped data or event streams | Metrics, sensors, change logs | Retention, cardinality, event ordering, query flexibility |

This table is a **conceptual map**, not a promise that every product in a group shares identical features. One product may support multiple models; a relational database can also store JSON, perform full-text search, or provide diverse index types.

### 2.3. Selection Axes Do Not Lie on a Single Line

~~~mermaid
flowchart TD
    A["Business requirements and workload"] --> B["Data model"]
    A --> C["Queries and indexes"]
    A --> D["Transactions, consistency, isolation"]
    A --> E["Scale, distribution, latency"]
    A --> F["Durability and operations"]
    A --> G["Security, migration, cost"]
    B --> H["Evaluate specific product + configuration"]
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H
    H --> I["Test on representative data"]
    I --> J["Decide and document limitations"]
~~~

SQL/NoSQL can help **filter initial candidates**, but cannot replace any branch of evaluation in the diagram.

## 3. Common Misconceptions from Looking Only at Labels

| Hasty Claim | Why It Lacks Basis | Better Questions to Ask |
| --- | --- | --- |
| "SQL cannot scale horizontally." | Supports replication, partitioning, sharding, or distributed SQL; support levels and costs vary | Which operations need to scale, to what volume, and under what latency bounds? |
| "NoSQL has no transactions." | Many products offer key/document atomicity and some offer multi-record transactions; semantics differ | How many entities/partitions do transactions span, with what isolation and overhead? |
| "Schema-less means no schema needed." | Apps still depend on structure, types, and versions; bad data still breaks code | Who validates and rolls out schema changes, and how are legacy records read? |
| "SQL is always strongly consistent." | Must inspect isolation, replica reads, sync configuration, and transaction mode | Who may read stale data, and what is visible immediately after commit? |
| "NoSQL is always faster." | Latency depends on access patterns, indexes, data size, network, load, and config | Which queries are faster at p95/p99 under the exact same workload? |
| "Documents eliminate joins." | You may still need cross-document lookups or accept duplicated data | Which aggregates are read/written together and updated in how many places? |
| "Only SQL ensures accurate data." | Correctness depends on design, constraints, transactions, and error handling | Which business invariants must be guarded, and via which mechanisms? |
| "NoSQL fits all big data." | "Big" may mean bytes, request rate, link density, or tenant count | Is the real bottleneck storage, CPU, hot keys, or networking? |

A label may hint at an **initial design philosophy**; never turn it into proof of an unverified capability.

## 4. Start from Data Models and Business Invariants

Consider a sales system with entities:

~~~text
Customer 1 --- N Order
Order    1 --- N OrderLine
Product  1 --- N OrderLine
Order    1 --- N PaymentAttempt
~~~

The **data** is multi-dimensionally connected, yet how **users read and mutate it** dictates how each piece should be stored.

### 4.1. When the Relational Model Is Easy to Reason About

A relational design might look like:

~~~sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE TABLE order_lines (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    product_id BIGINT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price_minor BIGINT NOT NULL CHECK (unit_price_minor >= 0)
);
~~~

This condensed example illustrates foreign keys and `CHECK`; real systems also model currency, product foreign keys, price-override rules, timezones, and other constraints. A strength of the relational model is **explicit relationships**, query-time joins, and database-enforced constraints.

If the business regularly asks:

- Which orders of a customer have status `PAID` this month?
- How many units of a product were shipped?
- What is revenue by customer segment, product category, and period?

then SQL/joins/aggregations express these naturally. Still, execution cost must be verified via indexes and query plans; clear relationships do not make every query automatically cheap.

### 4.2. When Documents Align with Aggregates

If requests usually fetch an entire order together with its line items, storing an order as one document works well:

~~~json
{
  "id": "ORDER-1001",
  "customerId": "C-42",
  "status": "SUBMITTED",
  "createdAt": "2026-11-20T08:30:00Z",
  "currency": "VND",
  "lines": [
    {"productId": "P-1", "quantity": 2, "unitPriceMinor": 50000},
    {"productId": "P-2", "quantity": 1, "unitPriceMinor": 80000}
  ]
}
~~~

This document clearly models the order as an **aggregate**: attributes frequently read and written together. Some document engines offer atomic updates on **a single document**, enforcing intra-document invariants without multi-document transactions where appropriate.

In return, ask:

1. Do multiple actors update individual line items independently?
2. Could documents grow unboundedly, hitting size caps or write amplification?
3. Are product prices and names copied into many orders? If so, which fields are **historical snapshots** vs. synchronized fields?
4. Do you frequently query "all orders containing P-1, for customers in one province, this month"?
5. Must order status updates be **atomic with inventory and payments in separate stores**?

Fitting one read path does not mean a document automatically enforces cross-system invariants.

### 4.3. Choose Aggregates by Consistent Mutation Scope

A useful guiding question:

> Which data must change together for a business invariant to always hold?

An order and its lines can share an aggregate. By contrast, **product inventory** is contended across many orders; stuffing global stock inside an order document solves neither contention nor single-source-of-truth requirements.

When choosing storage models, define **transaction boundaries** and **aggregate boundaries**. SQL/NoSQL labels cannot substitute for either decision.

## 5. Decide Using Real Read Patterns

List mandatory queries before selecting technology:

| Use Case | Access Pattern | Questions to Test |
| --- | --- | --- |
| View order by ID | Point lookup | Direct lookup by key; what is p99 latency? |
| List customer's 20 newest orders | Filter + sort + pagination | Do indexes support customer + timestamp ordering? |
| Find all orders containing a product | Many-to-many / secondary index | Does query need joins, fan-out, or a separate index? |
| Quarterly revenue totals | Scan/aggregate | Can OLTP handle it, or is an analytical store needed? |
| Keyword product search | Full-text search | Which engine/index truly satisfies search quality needs? |
| Multi-level referral graph | Graph traversal | What are traversal depth, latency, and fan-out? |
| Latest location from a device | Latest value per device | What are partition key, retention, and write schedule? |

**"Read-heavy" alone is too vague.** Key lookups differ from dynamic multi-filter queries; fetching latest rows differs from scanning years of history.

### 5.1. Design Indexes and Queries Together

In relational SQL, for example:

~~~sql
SELECT id, status, created_at
FROM orders
WHERE customer_id = :customerId
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

A composite index like `(customer_id, created_at DESC, id DESC)` may fit well; verify with your DBMS, data distribution, and write ratio. In a document model, you still need equivalent filter/sort indexes. In wide-column stores, you usually design partition and clustering keys around expected queries upfront.

**Common design mistake:** picking a database by label, only to discover a core query scans multiple partitions, overflows memory, or fires loops of Java queries to join in application code.

### 5.2. Query Flexibility Has Costs Too

If a product requires hundreds of ad hoc filters and unforeseen reports, flexible querying matters. Yet even powerful query engines need indexes, statistics, and compute; distributed queries pay network and shuffle costs.

Conversely, if 95% of requests are ID lookups on a fixed shape, a key–value store can be simple and effective. However, if next week brings "filter by five attributes and sort", you may have to add **secondary indexes, a search service, or derived read models**. Factor the cost of evolving requirements into initial choices.

## 6. Decide Using Write Patterns and Concurrency Control

Distinguish at least four write patterns:

1. **Append-only:** inserting new events or records; minimal in-place mutation.
2. **Key-based update:** modifying an independent record or document.
3. **Conditional write:** e.g., decrementing stock only if enough remains.
4. **Multi-entity transaction:** creating an order, deducting stock, recording payment, or writing an outbox.

Each places different demands on contention, atomicity, rollback, retries, and latency.

### 6.1. Single-Record Atomicity Is Not Cross-Record Atomicity

Guaranteeing atomic updates on one document **does not automatically** make simultaneous updates to an order document and an inventory document atomic. Another product may offer multi-document transactions, yet you must measure its limits, overhead, and failure behavior.

On the SQL side, multi-table transactions are familiar across relational systems, though you still must verify:

- Isolation level and which anomalies it permits.
- When statements acquire locks, hold duration, and deadlock potential.
- When commits are acknowledged and whether network loss leaves uncertain outcomes.
- Whether transactions span shards/nodes and at what communication cost.

**Specify transaction requirements first**, then test whether a product satisfies them—never work backward from a label.

### 6.2. Inventory Invariant Example

A common buggy pattern:

~~~text
read available = 1
if available >= 1:
    write available = 0
    confirm order
~~~

Two concurrent requests can both read `1` and confirm orders. In relational DBs supporting conditional updates, a safer pattern is:

~~~sql
UPDATE inventory
SET available_qty = available_qty - :quantity
WHERE product_id = :productId
  AND available_qty >= :quantity;
~~~

The application must verify **exactly one row was updated**; when updating orders and stock together, wrap changes in a transaction per business requirements. On another engine, look for **compare-and-set/conditional writes**, transactions, or locks with equivalent guarantees. Without one, adjust the architecture—for example, via serialized write coordinators or partitioned quotas.

Crucially, never read "eventual consistency" or "ACID" and assume stock deduction is safe. Prove **the check and mutation are protected atomically**.

## 7. Consistency, Isolation, and Durability Are Distinct Properties

Frequently conflated terms:

| Property | Practical Definition to Verify | Example Question |
| --- | --- | --- |
| **Consistency** (ACID) | Transactions preserve modeled constraints/invariants | Can orphaned order lines remain after commit? |
| **Consistency** (distributed) | Ordering/visibility rules between reads and writes | After a write completes, when do other clients see the new value? |
| **Isolation** | How concurrent transactions interact | Are lost updates, phantoms, or write skew possible? |
| **Durability** | How committed changes survive crashes | Is the commit flushed to durable logs and confirmed by replicas? |
| **Availability** | Whether the system serves requests under given failures | If one network zone fails, do writes continue? |
| **Partition tolerance** | Handling unreliable communication between nodes | When a network splits, how do surviving partitions behave? |

An "ACID" system still demands sound constraints. A database **cannot enforce** "do not ship before payment" unless the application validates or models that rule.

### 7.1. Strong Consistency, Eventual Consistency, and Read-After-Write

In distributed setups, define what users are allowed to observe:

- **Read-after-write:** must a customer who just paid immediately see `PAID` on the next page?
- **Cross-region reads:** can read replicas lag by a few seconds?
- **Session consistency:** must a user always see their own prior writes?
- **Concurrent edits:** if two actors modify one item, does the system return conflict errors, enforce an ordering winner, or merge?

Some flows tolerate stale data (e.g., reference catalogs), while charging money or reserving stock requires stricter concurrency guarantees. Different read paths can even use **different consistency guarantees** when architecture supports it.

### 7.2. CAP Is Not a Database Scorecard

The CAP theorem describes limits in distributed systems **during a network partition**: you cannot simultaneously guarantee both a strong consistency model (commonly linearizability for the affected operations) and that every request reaching a live node receives a non-error response during that partition.

What CAP **does not** say:

- That systems permanently pick "two out of three" as static labels.
- That a product is strictly "AP" or "CP" across all APIs, configs, and topologies.
- That low latency implies strong consistency.
- That CAP alone settles durability, transactions, operations, and cost.

Ask specifically: **when two zones lose contact, which operations are rejected or block, which proceed, and how are conflicts reconciled once connectivity returns?**

## 8. "Scaling" Means Scaling Which Component?

"Lots of data" and "lots of requests" are distinct problems. Measure specifically:

| Need | Example | Mechanisms Potentially Needed |
| --- | --- | --- |
| Growing storage volume | 5 TB of transactional data | Partitioning, sharding, cold storage, retention |
| Higher read throughput | 50,000 views/sec | Indexes, caches, read replicas, query distribution |
| Higher write throughput | 20,000 events/sec | Batch/append logs, good partition keys, ingest pipelines |
| One heavily written key | A flash-sale product | Hotspot coordination, contention reduction, alternative counters |
| Large analytical queries | Multi-year historical scans | Columnar analytics, pre-aggregated rollups, separate OLAP |
| Geographic spread | Globally distributed users | Data locality, geo-replication, consistency tuning |

**Vertical scaling** (bigger machines) and **horizontal scaling** (more nodes) both carry cost and complexity limits. Sharding does not automatically scale every query linearly with node count: cross-shard queries, joins, distributed transactions, and skew create new bottlenecks.

### 8.1. Partition Keys Matter More Than Labels

Suppose orders are partitioned by `customer_id`. A customer's history stays local to one partition, yet:

- One huge customer creates a **hot partition**.
- Reporting all orders with `status = 'PAID'` fans out across many partitions.
- Transactions spanning multiple customers or products may require cross-partition coordination.

In key–value or document stores, a poor key choice stalls a multi-node cluster. In sharded relational DBs, the exact same issue appears. **Topology and key distribution govern real behavior**, not the technology family name.

### 8.2. Capacity Planning Must Include Peaks and Growth

Useful storage requirements quantify:

~~~text
Read queries/s: average and p95/p99 latency at peak load
Write ops/s:    per operation type and affected record counts
Data volume:    row/document counts, byte size, daily growth
Key skew:       top hot keys, traffic share of top 1% partitions
Concurrency:    active transactions and lock hold durations
Recovery:       RPO/RTO, failover and restore drills
~~~

Saying "we'll have one million users later" without translating into **read/write shapes, distributions, and service levels** cannot prove one product beats another.

## 9. Single-Query Speed Does Not Represent System Performance

Benchmarking 100,000 cached `GET(key)` calls in RAM reveals very little about a system that must:

- Create orders across multiple tables/documents inside transactions.
- Scan date ranges and sort millions of records.
- Write durable logs, replicate changes, and recover from restarts.
- Serve multi-tenant traffic with uneven hot keys.
- Enforce row-level or document-level authorization.

Benchmark **mixed workloads** resembling production rather than a vendor's fastest path:

1. Datasets with realistic record counts, payload sizes, and key skew.
2. Authentic read/write mix and real statements per request.
3. Hot/cold working sets, cache hit ratios, and secondary indexes.
4. p50/p95/p99 latencies, errors, CPU, RAM, network, and disk I/O.
5. Behavior during compaction, checkpoints, backups, reindexing, replica lag, or rebalancing.
6. Behavior on node disconnects, client timeouts, and retries.

Low **steady-state p95** proves little if latency spikes uncontrollably during backups, single-node loss, or short traffic bursts.

## 10. Querying Also Connects to History and Analytics

A system well suited for daily transactions (*OLTP*) is often poorly suited for scanning billions of events (*OLAP*).

Consider a delivery platform:

- **OLTP:** drivers update parcel status; customers view current status.
- **Analytics:** 3-year late-delivery rates by region, carrier, and category.
- **Search:** support staff search notes, phone numbers, or partial addresses under access control.
- **Event history:** full audit trail of every status transition.

These four access paths differ in indexing and latency needs. A single capable store can serve early stages; as traffic and features grow, consider splitting out dedicated search or analytical stores.

**Do not slap SQL/NoSQL labels over every requirement as one binary choice.** Often the real question is **OLTP vs. OLAP**, **current state vs. event history**, **key lookup vs. full-text search**, or **authoritative source vs. derived replica**.

## 11. Fixed and Flexible Schemas Both Evolve

Explicit relational schemas use migrations; documents offer looser field layouts. Yet both must answer:

1. How do older app versions read records written by newer versions?
2. When renaming or dropping fields, how are historical documents/rows handled?
3. When changing `total` from a number to a Money object with currency, do old records carry enough info to convert safely?
4. Do adding indexes or constraints block live reads/writes during rollout?
5. Could an older running instance write data under old rules and corrupt new invariants?

### 11.1. Order Data Evolution Example

First version:

~~~json
{"orderId": "O-1", "total": 250000}
~~~

Later version:

~~~json
{
  "orderId": "O-1",
  "total": {"amountMinor": 250000, "currency": "VND"},
  "schemaVersion": 2
}
~~~

Not every legacy record necessarily used VND. If the system ever supported multiple currencies without storing currency codes, blindly defaulting to `VND` corrupts business data. Determine **historical semantics**, migrate from trustworthy sources, or flag records needing reconciliation.

### 11.2. "Schema-less" Does Not Mean "Validation-less"

In Java, DTOs, serializers, domain models, and consumers expect concrete shapes. Without application/database validation, two records in the same collection might store `quantity` as a string in one and a number in another, making aggregate queries and migrations unpredictable.

Treat schemas as **contracts among data, applications, and consumers**. Contracts can be enforced at the DB, API, schema registry, or across layers. Never pick a technology merely because it relaxes schema notation.

## 12. Java: Persistence Boundaries Should Not Depend on Technology Buzzwords

Application services should express **business intent and persistence guarantees**, while adapters implement them using the chosen product.

Java 17+ example:

~~~java
import java.math.BigDecimal;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

record OrderLine(UUID productId, int quantity, BigDecimal unitPrice) {}

record Order(UUID id, UUID customerId, String status,
             long version, List<OrderLine> lines) {}

interface OrderRepository {
    Optional<Order> findById(UUID id);

    // Completes only when the change commits under the adapter's contract.
    // Returns false if version/state no longer matches preconditions.
    boolean saveIfVersionMatches(Order proposed, long expectedVersion);
}

final class OrderService {
    private final OrderRepository repository;

    OrderService(OrderRepository repository) {
        this.repository = repository;
    }

    void cancelDraft(UUID orderId, UUID actingCustomerId) {
        Order current = repository.findById(orderId)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Order not found"));

        if (!current.customerId().equals(actingCustomerId)) {
            throw new SecurityException("Not authorized to cancel");
        }
        if (!"DRAFT".equals(current.status())) {
            throw new IllegalStateException("Status does not allow cancellation");
        }

        Order proposed = new Order(
                current.id(), current.customerId(), "CANCELLED",
                current.version() + 1, current.lines());

        if (!repository.saveIfVersionMatches(proposed, current.version())) {
            throw new java.util.ConcurrentModificationException(
                    "Order changed concurrently; reload required");
        }
    }
}
~~~

This illustrates **caller-side semantics**:

- Enforce authorization and source state preconditions.
- Prevent overwriting concurrent version updates.
- Report success only once the adapter fulfills `saveIfVersionMatches`.

When building an adapter, **prove** that the underlying store's write statement honors this contract. Relational stores can use transactional `UPDATE ... WHERE id=? AND version=?`; document or key–value stores may require conditional writes/CAS or transaction APIs.

**Limits of abstraction:** if creating an order + reserving stock + writing an outbox must share **one transaction**, a single-entity `save` method is insufficient. Interfaces must reflect real transaction boundaries or explicit multi-step workflows. Never hide fundamental store differences behind an interface promising guarantees an adapter cannot fulfill.

### 12.1. Avoid Coupling the Domain to Vendor Data Types

Between domain and persistence, mappers often translate boundaries:

~~~text
Business command
       |
       v
Java domain model + invariants
       |
       v
Repository port / transaction contract
       |
       +---- JDBC/JPA adapter -> relational database
       |
       +---- Document adapter -> document store
       |
       +---- Conditional-write adapter -> key-value store
~~~

Not every adapter swaps painlessly: query expressiveness, isolation, cross-entity transactions, indexing, and search vary. Architectural boundaries exist to **make dependencies explicit**, not to pretend swapping databases is a one-dependency change.

## 13. Connection Errors, Retries, and "Write Success" Must Be Defined

Suppose an app sends a commit and loses connectivity before receiving a response. Never assume the transaction **definitely failed**—it may have committed on the server.

Systems need:

- **Stable request identifiers** to query outcomes on retry.
- **Unique constraints or conditional writes** to prevent duplicate creation.
- **Documented retry policies** matched to product and driver error semantics.
- **Clear write-acknowledgement definitions:** queued, local log flushed, replica-synced, or transactionally committed?
- **Observability** over latency, timeouts, replica lag, retry rates, and conflicts.

### 13.1. Idempotency Example

Client sends:

~~~json
{
  "idempotencyKey": "REQ-903",
  "customerId": "C-42",
  "items": [{"productId": "P-1", "quantity": 1}]
}
~~~

If the first request created the order but the response dropped on the wire, a retry with the same key must **retrieve the existing outcome or reconcile idempotently**, never create a second order. Relational stores can enforce a unique constraint on the key; key–value/document stores need conditional writes with strong guarantees. If storing the idempotency key and creating the order cannot be atomic across two stores, redesign boundaries so one cannot succeed while the other fails.

SQL/NoSQL labels **do not answer** this problem; solutions come from concrete transaction and write guarantees.

## 14. Backups, Restores, HA, and Security Are Selection Criteria Too

A fast database that cannot meet recovery goals is the wrong choice for financial records.

| Criterion | Questions to Verify |
| --- | --- |
| **Durability** | How far are commits persisted; what data can be lost on power/node failure? |
| **Backups** | Are consistent, incremental, PITR, or snapshot backups supported? |
| **Restores** | Have full restores of schema, data, indexes, and permissions been drilled? |
| **RPO** | Maximum acceptable data loss, measured from what point? |
| **RTO** | Target duration to restore service? |
| **HA / failover** | On primary outage, how is promotion decided and split-brain avoided? |
| **Encryption & authz** | Are TLS, encryption at rest, RBAC, tenant isolation, and auditing supported? |
| **Compliance & retention** | Are deletion, retention, and data-residency controls supported? |
| **Observability** | Are query metrics, locks, compaction, replication lag, and backup status visible? |

**Replication does not replace backups.** Accidental deletes replicate to standbys. Synchronous replicas aid availability, not historical recovery.

**Backups do not prove restores work.** Run full restore drills in test environments, timing recovery and verifying data integrity rather than trusting "backup succeeded" logs alone.

### 14.1. Security Features Vary Independently of Labels

SQL does not prevent SQL injection automatically; parameterized queries, least-privilege roles, and secret management are mandatory. NoSQL stores are equally vulnerable to **query-structure injection** or overly broad permissions if untrusted input enters query expressions.

For multi-tenant data, verify tenant isolation across **every** read, write, export, search index, and backup path. When using application-layer encryption, evaluate impacts on indexing and querying.

## 15. Operating Costs, Team Skills, and Exit Paths

Total cost of ownership goes well beyond monthly server bills:

~~~text
TCO ≈ compute + storage + network + backups
      + operations/monitoring + engineering effort
      + application complexity
      + migrations + outage risk
~~~

A technology offering sub-millisecond key lookups that forces the team to build three custom secondary index services can cost far more than a store supporting needed queries natively. Conversely, feeding massive short-retention append-only logs into a large transactional RDBMS can incur unnecessary index/WAL overhead.

Evaluate:

- **Team fluency:** can the team operate replication, upgrades, partitioning, and incidents reliably?
- **Managed services:** what does the provider operate vs. what remains the team's duty?
- **Service limits:** throughput, item sizes, transactions, indexes, retention, request/query pricing.
- **Egress and lock-in:** how hard is migrating bulk data, changing APIs, and handling historical formats?
- **Testability:** are production-like staging environments, driver docs, and fault-injection failover tests practical?
- **Java ecosystem:** drivers, JDBC/JPA integration, telemetry, security hooks, and migration tools.

SQL or NoSQL labels never tell you **whether your team can operate the system reliably**.

## 16. Systems Can Use Multiple Models—With One Source of Truth

An architecture might combine:

- Transactional database holding **authoritative orders and payments**.
- Search index powering **full-text search and faceted filtering**.
- Cache serving **high-read, rebuildable data**.
- Analytical warehouse serving **historical reporting**.
- Object storage holding **invoices or attachments**.

~~~mermaid
flowchart TD
    A["Java application"] --> B[("Transactional store - source of truth")]
    A --> C[("Cache - rebuildable copy")]
    B --> D["Outbox / change events"]
    D --> E["Controlled sync consumers"]
    E --> F[("Search index")]
    E --> G[("Analytical warehouse")]
    A --> H[("Object storage for files")]
~~~

This approach is broadly known as **polyglot persistence**. It matches each query style to an apt engine, while introducing:

1. Data synchronization cost and duplicate/late-event handling.
2. Read-after-write rules while search indexes catch up.
3. Enforcing permissions and data deletion across every copy.
4. Rebuilding search indexes and reports from the primary source when needed.
5. Transaction limits: multi-system updates are not automatically atomic.

**Never add multiple technologies merely to follow trends.** When workloads are modest and one store satisfies needs cleanly, fewer moving parts are easier to operate, secure, and recover.

## 17. Decision Matrix: Define Needs Before Scoring Candidates

Suppose an order-management team evaluates three candidates:

- **R:** transactional relational database.
- **D:** document store.
- **K:** key–value/wide-column store.

Never score by labels. Define concrete criteria, necessity tiers, and verification tests:

| Criterion | Problem Requirement | Verification Method |
| --- | --- | --- |
| Order and stock consistency | **Mandatory**: no overselling per defined rules | Concurrency tests and rollbacks across transaction boundaries |
| Customer order history | **Mandatory**: 20 newest orders, paginated | Representative dataset queries, p95/p99 latency, and indexes |
| Duplicate payment callbacks | **Mandatory**: never record twice | Idempotency tests and network drop at commit |
| Peak load burst | E.g., 1,000 order creates/sec | Mixed-load benchmark with realistic key skew |
| Monthly revenue report | Can run asynchronously | Query benchmarks or analytical pipeline |
| Backup/restore | RPO ≤ 5 min; RTO ≤ 1 hr (*illustrative*) | Recovery drill and data verification |
| Migrations | Zero-downtime two-version rollout | Concurrent read/write compatibility tests during rollout |
| TCO & team skill | Fits budget and operational capacity | Resource estimates, pricing, and runbook review |

Throughput and recovery numbers above are **illustrative assumptions**. Teams must substitute targets approved by business stakeholders.

### 17.1. Distinguish "Fails Mandatory Criterion" from "Lower Performance Score"

If a candidate violates a transactional invariant without an accepted compensating design, **never let raw speed scores outweigh that failure**. Security, durability, business correctness, and compliance are often **disqualifying gates**.

Only after candidates pass all mandatory gates should you trade off cost, latency, operational toil, and scaling headroom.

### 17.2. Reproducible Evaluation Process

1. Select the 5–10 most critical business flows.
2. Quantify requests/sec, transactions/sec, hot-key write rates, queries, payload sizes, and key skew.
3. Model invariants, permissions, and consistency requirements.
4. Design schemas/documents/keys **idiomatically for each candidate**, never forcing one structure across all stores.
5. Build a prototype end-to-end flow with a Java adapter, covering commits, timeouts, and retries.
6. Measure mixed workloads, indexes, p95/p99 latency, and scaling with dataset size.
7. Inject controlled faults: dropped connections, killed nodes, replica lag, restores, and write conflicts.
8. Document what each candidate **fails** to cover, underlying assumptions, and mitigation costs.
9. Finalize a **reasoned decision** along with triggers for re-evaluation as workloads evolve.

Never time a lone `INSERT` or `GET` and declare one solution "X times faster" for the whole system.

## 18. Practice Scenarios: Three Storage Decisions

### Scenario A — Ticketing Platform

Requirements:

- Each seat can be sold to only one customer under reservation/payment rules.
- Buyers may change or cancel tickets before a deadline.
- Requires sales reporting and audit logs.
- The Java app must respond reliably under heavy concurrent contention.

**Analysis hint:** unique-seat invariants and state transitions require strong transactions or conditional updates. A relational model with unique constraints/conditional updates is an easy candidate to implement and verify; another engine can qualify if it delivers equivalent guarantees with proper design.

Never decide by "big app means NoSQL" or "money means SQL". Precisely specifying **when seats are held**, **for how long**, **when payment captures**, and **when seats release** dictates the transaction model.

### Scenario B — Device Telemetry Collection

Requirements:

- Each device emits timestamped measurements.
- Frequent writes, rare in-place edits, most queries ask for "recent values of device X".
- Raw readings retained 30 days; long-term reports use rollups.
- Slight dashboard lag is acceptable, whereas mixing up measurement units is forbidden.

**Analysis hint:** time-series stores, wide-column stores, or partitioned relational tables are all viable candidates; test partition keys, retention, batch ingestion, and time-range queries. Normalize units, handle late events and duplicates, and store long-term rollups.

This system does not require the same cross-table transactions as ticketing, yet still demands durability, deduplication, security, and restore capability.

### Scenario C — Adding Product Search

An existing system has a transactional DB and now needs ranked keyword search, suggestions, and multi-attribute faceting.

**Analysis hint:** before migrating all data elsewhere, evaluate built-in full-text/indexing features in the existing DB against actual scale. If adding a dedicated search service, define the source of truth, sync pipeline, acceptable lag, and index rebuild procedures.

## 19. Comprehension Check Questions

**Question 1.** A document store supports atomic single-document updates. Can we conclude updating "order" and "inventory" documents together is always atomic?

**Answer:** No. You need multi-document transactions or a workflow/conditional-write design proving the business invariant; single-document atomicity does not automatically extend.

**Question 2.** A relational system supports SQL and transactions. Can we skip idempotency design for timeouts around commit?

**Answer:** No. Clients may not know the commit outcome; stable IDs, unique constraints, and retry lookups remain essential.

**Question 3.** With "schema-less" NoSQL, can you freely change `total` from a number to an object anytime?

**Answer:** You should not. Legacy readers/consumers may fail and historical data loses semantics; plan versioning and migrations.

**Question 4.** A candidate delivers blazing-fast key-lookup speeds. Is that sufficient to choose it for multi-dimensional relational reporting?

**Answer:** Not yet. Measure real filter/aggregate queries, secondary index or pipeline costs, and operational effort.

**Question 5.** Once replication is enabled, can backups be skipped?

**Answer:** No. Accidental deletions and logic bugs replicate to replicas; point-in-time recovery and tested restores remain mandatory.

**Question 6.** If a workload requires multi-entity transactions that a candidate lacks directly, can a team still choose it?

**Answer:** Possibly, **only if** an alternative design (such as restructuring aggregates or compensating workflows) proves invariants hold and wins business approval. Never disguise weakened consistency guarantees as "architectural optimization".

## 20. Pre-Decision Storage Technology Checklist

- [ ] Documented **data semantics and business invariants** rather than picking SQL/NoSQL labels.
- [ ] Enumerated mandatory queries, indexes, filters, sorts, pagination, and reports.
- [ ] Measured or estimated read/write rates, peaks, growth, hot keys, and tenant skew.
- [ ] Defined transaction boundaries, isolation, conditional writes, and idempotency mechanisms.
- [ ] Specified consistency per read path, including read-after-write and replica lag.
- [ ] Verified durability, failover, backup/restore, and RPO/RTO for the planned topology.
- [ ] Reviewed access control, encryption, auditing, and retention/deletion rules.
- [ ] Established schema/versioning/migration plans and reader/writer compatibility tests.
- [ ] Evaluated Java drivers, adapters, transaction mapping, and observability.
- [ ] Tested **mixed workloads** on representative data, not just microbenchmarks.
- [ ] Accounted for infrastructure, operations, training, migration, and derived-store costs.
- [ ] Recorded an architecture decision noting **rationale, assumptions, limits, and revisit triggers**.

## 21. Summary

**SQL and NoSQL are directional labels, not complete engineering contracts.** They do not automatically prove a system delivers correct transactions, fast queries, effortless scaling, safe durability, or low operating cost.

For Java applications, proceed from **data semantics and lifecycle → read/write patterns → constraints and transactions → consistency, durability, and recovery needs → load testing → operational cost**. Only then choose the right **product, version, configuration, and deployment model**. When multiple stores are warranted, make the source of truth and sync explicit; when unnecessary, keeping the architecture simple reduces risk.

Responsible selection is never "SQL beats NoSQL" or vice versa, but **proving the solution satisfies real invariants and system behavior** under data growth, concurrent contention, schema upgrades, and failures.
