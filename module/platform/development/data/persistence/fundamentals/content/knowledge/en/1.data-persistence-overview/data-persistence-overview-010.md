# Scope of Shared Foundations and Boundaries with Implementation Technologies

One engineering team uses PostgreSQL with JDBC, another uses MySQL with JPA, another service uses a document store, and a reporting pipeline uses object storage. These solutions differ in APIs, query languages, scaling mechanics, and operations; yet all must answer the same core questions: *Which data must be kept? Which conditions must always hold true? When multiple requests run concurrently, what outcomes are permitted? After an incident, how far can the system recover?*

This lesson belongs to the **Orientation** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module builds an understanding of persistent storage in applications: choosing data models, designing schemas, queries, and indexes; transactions, isolation, and concurrency control; designing Java persistence boundaries; handling connection errors, schema evolution, security, backups, and performance optimization. Our goal here is to separate **shared foundational knowledge**, **details specific to an implementation technology**, and how to connect both into a verifiable design.

After studying this lesson, you will be able to:

- Distinguish **business requirements**, **required data guarantees**, and **mechanisms of a specific product/driver/framework**.
- Recognize universal principles across storage types while understanding how dramatically product support varies.
- Draw clean boundaries between domain/service code and the Java data access layer without building a leaky abstraction pretending every database is identical.
- List the guarantees that must be verified via documentation, configuration, and tests on real systems.

## 1. Three Layers of Questions to Keep Separate

Consider the requirement: **each customer request creates at most one order, stock never goes negative, and orders remain queryable after the application restarts**.

| Layer | Sample questions | Who decides or owns this? |
| --- | --- | --- |
| **Needs and business invariants** | One request creates at most one order? Can stock go negative? | Product, business stakeholders, and application architects |
| **Data contract** | Where is the unique request ID stored? Which updates must be atomic? How fresh must reads be? | System designers and data owners |
| **Implementation mechanism** | Use `UNIQUE` constraints, conditional updates, JDBC transactions, document updates, locks, or version comparisons? | Implementation team, tailored to the chosen store's capabilities |

Starting with “just put `@Transactional` on it” jumps straight to the mechanism layer without defining which resources the transaction spans, when commit occurs, or what happens if a response drops. Conversely, “balance updates must be atomic” is a requirement capable of evaluating multiple technical solutions.

**Shared principles do not mean every product offers identical features.** You can ask transaction questions about both an SQL database and a NoSQL store, yet never assume multi-record transactions, isolation levels, or commit semantics work the same way across them.

## 2. Scope of Persistence Foundations

Persistence is how an application writes, retains, reads, updates, deletes, and recovers state that must outlive a single task or process. From business modeling down to operations, recurring problem areas appear:

| Shared knowledge area | Product-agnostic questions | Implementation specifics to verify |
| --- | --- | --- |
| **Data model** | What are the entities, attributes, relationships, identifiers, and lifecycles? | Tables/columns, JSON documents, key–value pairs, graph edges, bucket objects |
| **Schema and constraints** | What must hold true for every accepted state? | `PRIMARY KEY`, `UNIQUE`, `CHECK`, JSON Schema, app-level validation |
| **Reads/writes and queries** | Which keys are queried, and how do filtering/sorting/pagination work? | SQL, query APIs, partition keys, scans, cursors, pagination tokens |
| **Indexes and access structures** | Do key queries meet latency and cost targets? | B-trees, hash indexes, inverted indexes, JSON indexes, partition design |
| **Atomicity and consistency** | Which changes must succeed together? | Transactions, single-record atomic ops, batches, sagas |
| **Isolation and concurrency** | Can concurrent writers cause lost updates or break invariants? | Isolation levels, optimistic locks, conditional writes, version tokens |
| **Durability and recoverability** | After crashes, disk loss, or accidental deletes, what survives? | WAL, flushes, replication, snapshots, point-in-time recovery |
| **Data evolution** | How do formats evolve while old and new app versions run? | DDL migrations, versioned documents, backfills, controlled dual-read/write |
| **Safety and security** | Who can read/modify, and what encryption or auditing is required? | Database roles, IAM, row-level security, secret management, audit logs |
| **Performance and operations** | How are latency, throughput, cost, load, connection errors, and restore time measured? | Connection pools, query plans, quotas, metrics, backup/restore tooling |

This table is a **scope map**, not a checklist of mandatory configurations. For instance, not every store has a “schema” in the DDL sense; yet the app still needs accepted structures, conversion of legacy records, and safeguards against invalid states. Likewise, caching accelerates reads without becoming durable primary storage on its own.

### Concepts That Transfer Across Every Technology

**Identity and invariants.** Every entity needs clear identification. Which values must be unique? Which relationships must remain intact? Apps can validate conditions, yet under concurrent writes, check-then-write suffers race conditions; atomic mechanisms or storage-enforced constraints are needed.

**Consistency contract.** After a write, who must see the change and when? Reading from a primary, replica, cache, or search index yields different freshness levels. Specify read-after-write requirements, ordering guarantees, and acceptable lag rather than vaguely calling everything “real-time”.

**Failure contract.** Failing before sending a command, receiving a DB error, timing out on commit, and losing the connection after commit carry distinct meanings. A retry can duplicate effects without idempotency keys and reconciliation paths. Error contracts belong to data design, not merely networking libraries.

**Lifecycle contract.** How long is data retained, who may delete it, and what history or recovery point is required? Backup, retention, and migration strategies must satisfy those commitments.

## 3. Different Storage Technologies Solve Different Parts of the Problem

There is no single “best” data store for every need. Categories below overlap, and modern products often combine multiple models.

| Technology family | Typical strengths | Questions to verify instead of assuming |
| --- | --- | --- |
| **Relational databases** (e.g., PostgreSQL, MySQL) | Tables, relationships, SQL, constraints, transactions, flexible queries | Actual isolation levels, engine-specific behavior, locking, indexes, failover, durability config |
| **Document stores** | Flexible nested documents; aggregate-oriented access | Single- vs. multi-document atomicity, indexes, query capabilities, schema evolution |
| **Key–value stores** | Low-latency key lookups; suits sessions, caches, or simple key models | Pure RAM or persisted? TTL, eviction, disk flush, replication, atomicity semantics |
| **Wide-column / partitioned distributed stores** | High scale and throughput around pre-designed access patterns | Partition keys, read/write consistency levels, cross-partition cost, repairs, ops |
| **Graph databases** | Deep relationship traversal and complex path queries | Traversal scale, transaction guarantees, indexing, constraints, distributed behavior |
| **Object/file storage** | Large files, immutable records, media, backups, analytics data | Update/rename atomicity, versioning, consistency, retention, permissions, lifecycle, access fees |
| **Event logs / streaming platforms** | Ordered event capture, async integration, replay | Retention, per-partition ordering, write acks, replay, duplicate delivery, projections |

Purpose-based classification matters just as much: a **source-of-truth transactional database** differs from a **cache** reducing load, a **search index** powering search, or a **data warehouse** serving analytics. One record can exist in several places, yet you must define where authoritative state lives, how copies stay in sync, and how discrepancies are resolved.

For example, a website might use a relational DB for orders, object storage for invoice images, Redis for caching, and a search engine for lookup indexes. Each solves a specific part; order correctness still depends on the state owner and how updates propagate to downstream stores.

## 4. Architectural Boundaries: From Business Logic to Storage Hardware

The diagram below separates *what the application wants guaranteed* from *how a given technology delivers that guarantee*:

```mermaid
flowchart TB
    U["API / Background job"] --> S["Application service: use cases, auth, transaction orchestration"]
    S --> P["Persistence port: data needs and contract"]
    P --> A["Adapter: JDBC / JPA / R2DBC / SDK"]
    A --> D["Database / Object store / Event log"]
    D --> O["Storage, replication, backups, monitoring"]
    N["Business: invariants, identity, consistency needs"] -.-> S
    N -.-> P
    T["Engine specifics: SQL dialect, indexes, locks, TTL, flush, failover"] -.-> A
    T -.-> D
```

### 4.1. Domain and Application Service

The domain models concepts and invariants like “order quantity cannot exceed stock”. The application service coordinates a use case: loading data, checking authorization, enforcing rules, saving state, and emitting appropriate events.

Defining **atomic boundaries** is vital: if order creation and stock deduction must commit together, place them within the transaction scope the store supports. Across separate databases or services, a local transaction does not automatically span external resources; you may need transactional outbox, compensation flows, or eventual consistency depending on requirements.

### 4.2. Persistence Port

A port is an interface expressing the application's data needs—such as “find product by SKU”, “record a request with a unique key”, or “reserve stock if available”. Methods should describe **behavioral semantics**, inputs, outputs, failure modes, and freshness expectations required by callers.

You do not need a port for every entity or to wrap every CRUD operation mechanically. Dedicated reporting SQL may fit a specialized query service. Analytics pipelines or migration tools often work cleaner directly against engine APIs. Clean boundaries minimize unnecessary coupling while still letting the system leverage true backend capabilities.

### 4.3. Adapters and Drivers

Adapters translate requests into queries, writes, and transactions tailored to the chosen store. JDBC/JPA/Hibernate/Spring Data/jOOQ/MyBatis/R2DBC are **access or programming-layer** choices—not storage guarantees on their own. Drivers serialize calls onto the wire protocol; the database engine enforces transactions, constraints, storage, and replication.

A framework that cuts boilerplate does not eliminate the need to understand commits, isolation, query plans, and failure handling. Two adapters implementing the same interface are equivalent only if they **honor the same observable contract**; matching method signatures alone proves nothing.

## 5. Java Example: Separating Lookup Needs from Concrete SQL

Suppose the domain needs a product's name and price by SKU. Callers need only a lookup operation; SQL mechanics live in the adapter.

```java
import java.util.Optional;

record ProductView(String sku, String name, long priceCents) { }

interface ProductReader {
    Optional<ProductView> findBySku(String sku);
}
```

JDBC implementation targeting a `product(sku, name, price_cents)` table:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Optional;
import javax.sql.DataSource;

final class JdbcProductReader implements ProductReader {
    private final DataSource dataSource;

    JdbcProductReader(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    @Override
    public Optional<ProductView> findBySku(String sku) {
        String sql = """
                SELECT sku, name, price_cents
                FROM product
                WHERE sku = ?
                """;

        try (Connection connection = dataSource.getConnection();
             PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, sku);
            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(new ProductView(
                        result.getString("sku"),
                        result.getString("name"),
                        result.getLong("price_cents")
                ));
            }
        } catch (SQLException error) {
            throw new PersistenceReadException("Cannot read product", error);
        }
    }
}

final class PersistenceReadException extends RuntimeException {
    PersistenceReadException(String message, Throwable cause) {
        super(message, cause);
    }
}
```

This uses Java text blocks (Java 15+) and requires an actual schema, datasource, and driver to execute. Mapping from `ResultSet` to `ProductView` stays inside the JDBC adapter. Callers import nothing from `java.sql` and stay unaware whether the table sits in PostgreSQL or another relational engine.

Yet this interface **does not yet specify** how stale the data may be. If a second adapter reads from a cache or read replica, clarify read-your-writes requirements, TTLs, stale results, and authorization checks. If a use case requires reading data just committed in the same flow, the port needs a stronger contract around transactions/sessions; never silently swap in a cache with weaker semantics.

**Another nuance to notice:** for simplicity, every `SQLException` becomes a generic read exception here; production code should classify transient vs. fatal failures (connection loss, timeouts, permission errors) while preserving root causes. On writes—especially failures around commit—never assume rollback and retry unconditionally.

## 6. From Shared Requirement to Concrete Write Strategy

Now examine inventory. The invariant is **available >= 0**, and two concurrent buyers must never both consume the last remaining unit.

**A pattern prone to race conditions:**

```text
Read available = 1
→ request A sees enough stock, request B also sees enough stock
→ A deducts 1; B deducts 1 based on the same stale value
→ lost update, oversell, or erroneous success response
```

**One SQL database implementation** uses a conditional update:

```sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku AND available >= :quantity;
```

Here `:quantity` and `:sku` denote bound parameters supplied by the data access library; raw JDBC typically uses `?`. In a DB providing atomic single-statement updates and proper row concurrency control, the app checks affected rows: `1` means the deduction took effect in that transaction; `0` means no row met the condition when evaluated. To confirm durability, **commit** and commit errors still apply.

A document store supporting conditional atomic updates on a **single document** can express a similar pattern. Yet if inventory and orders live in separate documents, partitions, or services, atomicity capabilities and mechanics differ. Never copy SQL assumptions or transaction promises blindly onto another backend without verification.

For real order requests, you also need:

1. **Idempotency key:** the same order intent may be retried after a timeout; prevent duplicate orders or double deductions.
2. **Identifiers and constraints:** SKUs, orders, and request keys need corresponding uniqueness rules enforced at the right scope.
3. **Transaction boundary:** the order row, stock deduction, and deduplication record must align under the chosen contract. One isolated update cannot protect a multi-step flow by itself.
4. **Unknown outcomes:** if the client disconnects during commit, query/reconcile by a stable identifier. Reading a lagging replica can return stale absence.
5. **Outbound side effects:** sending notifications, updating search indexes, or publishing broker messages need separate failure handling; DB commit does not atomically commit external systems.

These five requirements are **transferable design concerns**; exact implementations vary by store transactions and APIs.

## 7. Where Implementation Details Commonly “Leak” Through Abstractions

Two Java implementations behind an identical interface can still behave very differently in critical ways:

| Difference | Example risk | What to clarify in contracts or tests |
| --- | --- | --- |
| **Transactions** | Backend A supports multi-table transactions; B is atomic only per document | Which changes commit/roll back together? |
| **Isolation** | Two DBMSs share an isolation level name while locking and anomalies differ | Which scenarios need protection against lost update, write skew, or phantom reads? |
| **Read-after-write** | Records appear immediately on primary yet lag on replicas | Does the port guarantee read-your-writes or permit stale reads? |
| **Uniqueness** | Duplicates slip through check-then-insert or partition-scoped uniqueness | At what scope is uniqueness enforced, and how are races handled? |
| **Data types** | Decimals, timestamps, timezones, nulls, JSON, Unicode behave differently | Where are normalization and validation enforced? |
| **Pagination** | Offsets slow down and drift on edits; cursors depend on sort keys | Is there a deterministic unique ordering, or can concurrent writes cause gaps/duplicates? |
| **Errors and timeouts** | Dropped connection leaves commit state unknown | Classify transient/permanent/unknown; reconcile before retrying |
| **Indexes and queries** | Queries look fast on small dev sets yet full-scan in production | Access patterns, query plans, index limits, row volumes |
| **Durability and recovery** | Replicas exist without backups for accidental deletions | RPO/RTO, independent backups, and restore drills |

This leads to a practical principle: **abstractions should hide only details the application genuinely does not care about; differences affecting correctness must become explicit contracts or architectural decisions**.

For instance, a method named `save(Order)` hides whether it inserts, updates, upserts, enqueues, or caches. A clearer name like `createIfAbsent(requestKey, order)` communicates expected behavior—yet it must still specify atomicity, uniqueness scope, and conflict reporting. Never promise “switch databases with zero code changes” when the design depends on engine-specific guarantees.

## 8. Separating Foundational Concerns from Java Ecosystem Tools

| Tool / layer | Primary role | What the tool does NOT decide for you |
| --- | --- | --- |
| **JDBC** | Standard Java API for connections, statements, result sets, and transactions | Schema design, indexing, SQL dialect, proper isolation, recovery |
| **JPA/Hibernate** | Object–relational mapping, persistence context, dirty checking, flush | Avoiding N+1 queries, commit boundaries, fetch sizing, distributed transaction correctness |
| **Spring Data** | Repository abstractions and multi-store integration | Business rules, idempotency semantics, individual store limitations |
| **jOOQ/MyBatis** | Explicit SQL construction or query result mapping | Well-indexed queries, isolation, retries, backups |
| **R2DBC** | Reactive, non-blocking relational database access API | Changing underlying database transaction/durability semantics |
| **Migration tools** (Flyway/Liquibase) | Ordering and versioning schema changes | Ensuring migrations remain compatible with all running app versions |
| **Connection pools** | Connection reuse and resource bounds | Automatically solving deadlocks, transaction leaks, timeouts, or network faults |

You may choose JDBC for direct SQL control, an ORM to reduce mapping boilerplate, or mix both for different paths. Choose libraries based on access patterns, team expertise, observability, performance, and maintenance cost. Picking a popular framework never compensates for missing unique constraints or missing restore plans.

## 9. Moving from Requirements to Technology Decisions

Instead of starting with a product list, walk through these steps:

1. **Define the data contract:** what facts, relationships, and invariants must hold? Who is the data owner and source of truth?
2. **List key operations:** single vs. batch writes; key lookups vs. composite queries; joins, full-text search, aggregations, or time-series access?
3. **State required guarantees:** single-record vs. multi-record atomicity; isolation; read-your-writes; durability against which failures; deduplication needs?
4. **Quantify load and operational bounds:** record counts, QPS, data size and growth, query distribution, p95/p99 latency, cost, and data residency rules.
5. **Quantify recovery and security:** RPO (acceptable data loss), RTO (acceptable recovery time), retention, encryption, permissions, auditing, and compliance rules.
6. **Compare options via testing:** seed production-like volumes, run core queries, test concurrent writes, inject failures, and drill restores; document gaps between requirements and observed behavior.

### Minimal Decision Matrix Example

Consider two flows: (A) orders/payments needing multi-record transactions and strict constraints; (B) large product images accessed by object key with minimal structured querying.

| Criterion | Flow A: Orders | Flow B: Product images |
| --- | --- | --- |
| Primary data | Relational records, status, and history | Binary content and metadata |
| Key invariants | No duplicate orders; valid balances and stock | Files belong to valid owners; metadata references existing objects |
| Typical access | Creates, conditional updates, queries by customer/status | Upload, download, delete by key |
| Usually fitting choice | Relational database with suitable transactions and constraints | Object storage; metadata in DB when needed |
| Must-test areas | Concurrent writes, isolation, commit failures, restore | Complete uploads, versioning, access control, partial write failures |

This table shows an initial choice only. If images need strict transactional consistency with metadata, design cleanup/compensation workflows for orphaned objects; object storage and relational databases do not automatically share an ACID transaction.

### Lightweight Architecture Decision Template

```text
Need: One order request must create at most one order.
Invariant: Each request_key has at most one business outcome.
Access pattern: Write by request_key; read back on client retries.
Guarantee: Unique across all orders; stored in the same order transaction.
Chosen mechanism: UNIQUE(request_key) + transaction + lookup path by key.
Risks: Lost COMMIT response, replica lag, payload mutation on key reuse.
Verification: Run 100 concurrent calls with the same key, cut connections,
              resend the same key; verify order count and returned responses.
```

Short notes like this let teams evaluate solutions by verifiable behavior, even when drivers, frameworks, or backends change later.

## 10. Testing at the Right Boundaries

Test each layer for what it can actually prove; never rely on unit tests with mocked repositories to claim database atomicity:

| Test tier | What it proves | Examples |
| --- | --- | --- |
| **Domain/service unit tests** | Business decision rules under simulated state | Reject negative quantities; identical payloads return identical decisions |
| **Port contract tests** | Adapters fulfill the same defined behavior | Missing item returns empty; duplicate key behaves consistently |
| **Real-DB integration tests** | Schema, constraints, queries, mappings, transactions work on the target engine | Two competing requests for one SKU; rollbacks; unique conflicts |
| **Failure/recovery tests** | Behavior under real faults or restoration in a test environment | Connection drop at commit, process kill, failover, backup restore |
| **Performance tests** | SLOs met under realistic data volumes and concurrency | Query plans, p95 latency, pool saturation, backfill speed |

Mocks are great for business logic, yet they cannot accurately simulate transaction isolation, locks, deadlocks, query planners, or flush behavior. When adapters use features specific to PostgreSQL or MySQL, testing solely on H2 or an in-memory database can miss production behavior; keep at least one test tier running against the actual target engine and configuration.

**Production observability** is also part of verification: track commit errors, retries, pool saturation, query latency, replication lag, backup age, and latest successful restore; set SLO alerts. Never log passwords, tokens, or sensitive payloads in pursuit of easier debugging.

## 11. Misconceptions to Avoid

- **“Persistence equals ORM.”** An ORM is just one mapping strategy; persistence covers models, transactions, non-relational data, failure handling, recovery, and operations.
- **“Having a repository interface means we can swap databases effortlessly.”** A port only helps if transaction, error, consistency, and query contracts match the new backend.
- **“Schema-less means no schema is needed.”** Structure and validation rules still exist even when enforced in application code, contracts, or validation checks rather than DDL.
- **“Putting data in a cache means it is safely saved.”** Caches evict and expire; know when a cache is merely a copy vs. an authoritative store.
- **“A service transaction covers emails and message brokers too.”** Local transactions do not span external systems; use sync protocols or outbox/idempotent consumers where required.
- **“Once a write completes, it can always be recovered.”** Durability, replicas, backups, and restores give different guarantees depending on config and failure type.
- **“Indexes and query tuning are solely the DBA's job.”** Application access patterns drive index design; indexes also carry storage and write costs.

## 12. Practice Exercises

**Exercise 1 — Layering a requirement.** Given “a user may register at most one account per normalized email”, separate: (a) the business invariant, (b) the data contract, (c) an SQL mechanism, and (d) questions to verify if migrating to a document store.

*Hint:* The invariant is uniqueness per normalized email. The contract defines uniqueness scope and conflict handling under concurrency. SQL can enforce a unique key/index on normalized values; in a document store, verify at what scope unique indexes/transactions apply instead of relying on a standalone “check before insert”.

**Exercise 2 — Swapping adapters.** An interface returning `Optional<ProductView>` currently reads the primary. If switched to read a cache with a 60-second TTL, which callers could break?

*Hint:* Use cases needing immediate visibility of updates, updated pricing rules, deactivated items, permission changes, and read-after-write flows. Clarify acceptable staleness or provide dedicated read paths rather than swapping adapters silently.

**Exercise 3 — Selecting technologies.** An application needs to store orders, image attachments, and daily analytics reports. Propose a source of truth for each, how systems stay connected, and how to handle order DB success followed by image upload failure.

*Hint:* Relational DB for orders, object storage for images, and a pipeline/warehouse for analytics. Design upload states, retries, or compensation; DB writes and object uploads do not atomically commit together.

**Hands-on task:** Pick one Java use case using a repository/DAO. Write a one-page summary covering: retained data, 3 key invariants, transaction boundary, timeout handling, read-after-write behavior, RPO/RTO, and 3 tests separating business errors from infrastructure failures. Only then list the adapters, APIs/SQL, and configurations in use.

## Key Takeaways

**Persistence foundations are the set of data questions and guarantees; implementation technologies are concrete mechanisms delivering them.** Understanding data models, identity, constraints, transactions, concurrency, consistency, durability, migrations, security, backups, and performance equips Java engineers to pick the right tools and recognize their limits. Good boundaries keep business code clear without hiding differences that could corrupt, lose, duplicate, or lock away data permanently.
