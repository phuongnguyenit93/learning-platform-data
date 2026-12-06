# Assuming an ORM Eliminates the Need to Understand Queries and Transactions

ORM (*Object–Relational Mapping*) helps Java developers work with relational data through entities, repositories, and object graphs. With Spring Data JPA and Hibernate, some operations look tiny: calling `findById(...)` to load an object, mutating a field, and letting *dirty checking* sync changes; or calling `saveAll(...)` to persist a list of entities. That convenience easily fosters a dangerous assumption: **"Once using an ORM, we no longer need to understand SQL, transactions, isolation, or how the database operates."**

This assumption fails because an ORM **does not replace the database**. It translates Java operations into SQL and coordinates entity state; the DBMS still executes queries, chooses execution plans, enforces constraints, acquires locks, manages transaction logs, caches, and durability. Without understanding the underlying layers, an application can pass unit tests yet suffer N+1 queries, hold transactions too long, lose updates, deadlock, insert duplicate rows, make network calls inside transactions, or silently corrupt data without throwing exceptions.

This lesson belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Its scope directly covers Java persistence boundaries: data modeling, schemas, queries, indexes, transactions/isolation, concurrency control, connection resources, schema evolution, security, backups, and performance tuning.

The goal is not to reject ORMs. ORMs are valuable for matching workloads, yet **an ORM should implement a well-understood persistence design**, never serve as the sole decision-maker for data structures, transactions, and SQL behavior.

## 1. Learning Objectives

After this lesson, you can:

1. Explain how an ORM bridges object models and relational models while identifying which responsibilities remain with the DBMS.
2. Distinguish `EntityManager.persist()`, `merge()`, `flush()`, `clear()`, `commit()`, and actual connection operations.
3. Spot N+1 queries, excessive eager fetching, Cartesian explosions, and pagination pitfalls.
4. Read ORM-generated SQL, evaluate indexes/selectivity/`EXPLAIN`, and verify round-trip counts.
5. Define transaction boundaries around business operations rather than individual repository methods.
6. Recognize Spring `@Transactional` traps: proxies, self-invocation, exception rollbacks, propagation, and `readOnly`.
7. Analyze isolation, optimistic/pessimistic locking, lost updates, and invariants requiring DB constraints.
8. Understand how batching, bulk JPQL, ID generation, and persistence contexts affect performance and correctness.
9. Design retries/idempotency and handle external side effects via transactional outbox when appropriate.
10. Write integration tests on a real DBMS to verify SQL, transactions, constraints, and concurrency rather than mocking repositories alone.

## 2. What Does an ORM Actually Do and Not Do?

### 2.1. ORM Is a Mapping and State-Management Layer

Illustrative JPA entity:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "products")
public class Product {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false)
    private int stock;

    protected Product() {}

    public Product(Long id, String name, int stock) {
        this.id = id;
        this.name = name;
        this.stock = stock;
    }

    public Long getId() { return id; }
    public int getStock() { return stock; }
    public void setStock(int stock) { this.stock = stock; }
}
~~~

The ORM knows basic correspondences between class `Product` and table `products`; it can hydrate objects from rows, track mutations on managed entities, and emit matching SQL.

Typical path:

~~~mermaid
flowchart TD
    A["Java use case / application service"] --> B["Repository / EntityManager"]
    B --> C["JPA provider: mapping, persistence context, dirty checking"]
    C --> D["JDBC driver / DataSource / connection pool"]
    D --> E["DBMS SQL parser, optimizer, and execution engine"]
    E --> F["Indexes / row locks / constraints / WAL / storage"]
    F --> E
    E --> D
    D --> C
    C --> A
~~~

What ORMs commonly assist with:

- Mapping tables/columns/keys to entities and relationships.
- Tracking object state inside a persistence context.
- Generating and binding SQL for CRUD operations.
- Supporting queries via JPQL/Criteria/repository conventions.
- Coordinating cascades, entity lifecycles, and optimistic versioning per configuration.
- Optionally supporting batching, fetch plans, and caching mechanisms.

What ORMs **do not automatically solve across all cases**:

- Choosing the right data model and business invariants.
- Knowing which tables a business operation must commit together.
- Automatically creating optimal indexes for real workloads.
- Preventing every lost update or write skew.
- Ensuring events/HTTP/payments roll back alongside the database.
- Understanding legacy data formats or half-finished schema migrations.
- Automatically detecting duplicate records from retries after unknown commit outcomes.
- Deciding which transactions need `READ COMMITTED` vs. `SERIALIZABLE`.
- Protecting connection pools against transactions holding connections too long.

### 2.2. Entities Are Objects; Tables Are Relational Row Sets

In Java, reading `order.getCustomer().getName()` looks like accessing in-memory objects. Yet `customer` may be a lazy proxy whose getter triggers a second `SELECT` statement, depending on session state.

Conversely, a SQL query:

~~~sql
SELECT o.id, c.display_name
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'PAID';
~~~

can retrieve a projection for thousands of orders in a single database round trip. There is no rule saying "natural object traversal = efficient data access". Object graphs and relational result sets optimize differently.

### 2.3. Repository Interfaces Do Not Alter Physical Cost

Spring Data example:

~~~java
public interface OrderRepository
        extends JpaRepository<OrderEntity, Long> {

    List<OrderEntity> findByStatus(String status);
}
~~~

The method name is concise, yet:

- Results may span hundreds of thousands of entities.
- Each accessed association can emit extra `SELECT`s.
- There is no pagination or result limit.
- The `status` column may lack a matching index.
- The ORM may retain every entity in the persistence context.
- The query may contend for resources with concurrent transactions.

Thus the right question is not "is this repository method convenient?" but **"which SQL executes, how many rows return, what resources are held, and which invariants are preserved?"**

## 3. Mistake 1: Not Reading SQL Because the ORM Generated It

### 3.1. One Java Loop Can Emit Many SQL Queries

Listing orders and printing customer names:

~~~java
List<OrderEntity> orders =
    orderRepository.findByStatus("PAID");

for (OrderEntity order : orders) {
    System.out.println(order.getCustomer().getDisplayName());
}
~~~

If `customer` is lazy-loaded and each order references an unloaded customer, the ORM can emit:

~~~sql
SELECT * FROM orders WHERE status = 'PAID';

SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
SELECT * FROM customers WHERE id = ?;
-- ... repeated for each unloaded customer.
~~~

This is the **N+1 query** problem: one query for the list, plus N follow-up queries for associations. Exact query count depends on distinct customers, persistence context, caches, fetch configuration, and code access patterns.

A flow with 10 orders passes easily in tests; with 10,000 orders it can generate thousands of network round trips and sharply spike connection/DB load.

### 3.2. Fixes Depend on the Use Case

If the API needs only order `id` and customer name, a JOIN projection is usually ideal:

~~~java
public record OrderSummary(Long id, String customerName) {}

@Query("""
    select new com.example.OrderSummary(
        o.id, c.displayName
    )
    from OrderEntity o
    join o.customer c
    where o.status = :status
    """)
List<OrderSummary> findSummaries(@Param("status") String status);
~~~

This illustrates a method inside an appropriate repository interface; package `com.example.OrderSummary`, the `customer` mapping, and imports must exist in the real project.

If a use case needs entities and associations together, consider:

- `JOIN FETCH` for appropriate relationships.
- `@EntityGraph` for query-specific fetch plans.
- Hibernate batch fetching.
- One or more ID-batched queries, assembling in the application service.
- DTO projections rather than materializing entire aggregates.

**No single option is always best.** With collections, fetch-joining multiple collections multiplies returned rows, wasting bandwidth/memory and breaking pagination.

### 3.3. `EAGER` Is Not an "N+1 Fix Button"

A common knee-jerk fix switches every association to `FetchType.EAGER`. That does not necessarily eliminate N+1: providers may issue separate `SELECT`s for eager associations, and every query loads data even when endpoints do not need it.

An endpoint listing orders needing only totals drags along customers, addresses, payment histories, and products. Bandwidth, memory, and persistence context bloat.

Design fetch plans **per operation**, rather than modeling one giant SQL graph for all requests.

### 3.4. Query Count Is a Signal, Not the Sole Metric

Two huge queries with poor JOINs can perform worse than ten small queries, depending on data and indexes. Measure:

- SQL statement/round-trip count.
- Rows and bytes returned.
- Execution time, p95/p99.
- CPU, I/O, sorts, temporary files.
- Lock waits and transaction duration.
- JVM heap/GC and materialized entity count.

The goal is **correctness and efficiency on your workload**, not minimizing query count at any cost.

## 4. Mistake 2: Assuming Query Methods Automatically Pick Optimal Plans

The ORM emits SQL, yet the **DBMS optimizer** mostly determines execution. Two similar-looking JPQL queries can produce vastly different plans due to statistics, indexes, data skew, and bind parameters.

### 4.1. Example Searching by Tenant

~~~sql
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = ?
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

Evaluating this query requires knowing:

- Is there an index supporting filter predicates and `ORDER BY`?
- How are `tenant_id` and `status` distributed?
- Does `LIMIT 50` reduce work or must the DB scan/sort deeply?
- Does the query fetch full heap rows after finding index entries?
- Do returned rows carry wide payloads?
- Is there skew between huge tenants and tiny tenants?

An illustrative composite index:

~~~sql
CREATE INDEX idx_orders_tenant_status_created
ON orders (tenant_id, status, created_at DESC);
~~~

This index **may** fit the access pattern, though is not universally optimal. It adds insert/update/delete overhead and storage; effectiveness must be measured alongside other real queries.

### 4.2. Read the Plan Instead of Guessing

PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, amount
FROM orders
WHERE tenant_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 50;
~~~

`EXPLAIN ANALYZE` **actually runs the query** to gather timings, so exercise caution with DML or expensive queries in production. Use approved environments/datasets with resource/time limits.

Read these signals:

- Do `Seq Scan`, `Index Scan`, or `Bitmap Heap Scan` fit the scale?
- Do estimated rows diverge sharply from actual rows?
- How expensive are sorts, hash joins, and temporary I/O?
- What are buffer hits/reads and actual execution time?
- Does post-scan filtering discard large row counts?
- Do indexes/partitions align with distribution and predicates?

Do not hardcode a unit-test assertion saying "query must always use index scan". Query plans depend on data volume, stats, and engine versions. Manage SLOs/costs and matching regression tests instead.

### 4.3. ORMs Do Not Replace Database Schema Migrations

Hibernate auto-DDL can create or alter schemas in some settings, yet it does not know:

- Whether historical data satisfies a new `NOT NULL`.
- Whether an `ALTER COLUMN` rewrites a huge table.
- Whether rolling deployments require keeping old columns.
- Whether changing monetary types loses precision.
- Which DDL acquires locks disrupting APIs.
- Which backfills require batching, checkpoints, and audits.

Production systems should use reviewed, rehearsed, versioned migrations with data verification. ORM mapping and schema validation are supporting checks, not a substitute for data-evolution strategy.

## 5. Mistake 3: Confusing Entity State With SQL and COMMIT

### 5.1. Persistence Context and Entity Lifecycle

In JPA, an entity can be in states:

- **New/transient:** newly created object not yet managed.
- **Managed:** bound to a persistence context; provider can track changes.
- **Detached:** no longer managed by the context.
- **Removed:** marked for deletion per lifecycle.

Different calls carry different effects:

| Operation | Primary Meaning | Not Equivalent To |
|---|---|---|
| `persist(entity)` | Makes new entity managed and schedules INSERT | Committed in DB |
| Mutating managed fields | Dirty checking may emit UPDATE on flush | UPDATE happening at the setter line |
| `merge(entity)` | Copies detached state onto a managed instance | Input detached object becoming managed, or safe against overwriting newer data |
| `flush()` | Syncs pending changes to DB inside transaction | `commit()` |
| `clear()` | Detaches managed entities from context | Rollback or deleting DB data |
| `remove(entity)` | Marks managed entity for deletion | Data immediately gone durably |
| Transaction `commit` | Cleanly ends transaction per DBMS | All external systems also committed |

`repository.save(...)` may invoke `persist` or `merge` depending on how the repository determines newness. It is not an "inherently safe atomic upsert across every DBMS" primitive.

### 5.2. Flushes Can Happen Earlier Than Expected

Example:

~~~java
@Transactional
public void updateAndRead(long productId) {
    Product product = entityManager.find(Product.class, productId);
    product.setStock(product.getStock() - 1);

    // Depending on flush mode and provider, the query below may trigger flush.
    long remaining = entityManager.createQuery(
        "select count(p) from Product p", Long.class
    ).getSingleResult();
}
~~~

Even without calling `save`, modifying a managed entity can trigger an UPDATE on flush. The provider may flush before queries needing synchronized data or at commit, depending on flush mode/JPQL/native query/provider.

Consequences:

- Constraint errors can surface at `flush`, before a query, or at commit—not necessarily at setters.
- SQL updates may be sent before method end yet remain uncommitted.
- If the transaction rolls back, flushed SQL is still undone per DB mechanics.
- Mock-repository unit tests miss flush/constraint timing completely.

### 5.3. `flush()` Is Not Proof of Durable Data

~~~text
BEGIN
  persist(order)
  flush()          -> INSERT sent; transaction uncommitted
  persist(outbox)
  flush()
  COMMIT           -> DB acknowledges transaction success
~~~

If `COMMIT` fails, the earlier two INSERTs can roll back. If connectivity drops around `COMMIT`, the caller may not know whether it committed.

Log and design idempotency around **confirmed business outcomes**, never assuming seeing SQL in logs means data is durable.

### 5.4. `merge` and Stale Objects

A detached entity loaded from an older version can carry outdated state. Calling `merge` without version checks or write conditions can overwrite newer modifications.

To guard concurrent updates:

- Use `@Version` properly.
- Construct patches/updates for actually changing fields.
- Avoid accepting raw entity objects from API requests as authoritative truth.
- Verify affected row counts or `OptimisticLockException`.
- Re-read state upon conflict; never overwrite blindly.

## 6. Mistake 4: Opening Transactions per Repository Instead of per Business Operation

One business action may update multiple tables. If each repository commits independently, a mid-flight failure leaves the system half-done.

### 6.1. Wrong Example: Creating Order Then Decrementing Stock

~~~java
public void placeOrder(OrderCommand command) {
    // If each call opens/commits its own transaction:
    orderRepository.save(toEntity(command));
    inventoryRepository.decreaseStock(command.sku(), command.quantity());
    paymentRepository.recordPending(command.paymentRef());
}
~~~

If stock decrement fails due to insufficient stock, the order may already be committed. If payment recording fails, the first two steps may already be committed. The ORM cannot infer that three calls form **one atomic use case**.

### 6.2. Placing Boundaries at the Application Service

~~~java
@Service
public class OrderPlacementService {
    private final OrderRepository orders;
    private final InventoryRepository inventory;
    private final PaymentRecordRepository paymentRecords;

    public OrderPlacementService(
            OrderRepository orders,
            InventoryRepository inventory,
            PaymentRecordRepository paymentRecords) {
        this.orders = orders;
        this.inventory = inventory;
        this.paymentRecords = paymentRecords;
    }

    @Transactional
    public void placeOrder(OrderCommand command) {
        int changed = inventory.decreaseIfEnough(
            command.sku(), command.quantity()
        );

        if (changed != 1) {
            throw new InsufficientStockException(command.sku());
        }

        orders.save(OrderEntity.from(command));
        paymentRecords.save(PaymentRecord.pending(
            command.paymentRef()
        ));
    }
}
~~~

This is an **architectural skeleton**; classes/repositories and full Spring config must be provided. It assumes all three repositories share the same database/transaction manager; `paymentRecords` is an **internal write**, not a live external charge call.

When all steps run within one valid DB transaction, runtime errors roll back changes per framework rollback rules. However, commit errors, duplicates, and out-of-DB resource boundaries must still be handled.

### 6.3. Conditional Stock Update SQL

Expressing "non-negative stock" in the DB:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE sku = :sku
  AND available >= :quantity;
~~~

`:quantity` and `:sku` denote named parameters for supporting frameworks (Spring/JPA); plain JDBC `PreparedStatement` uses `?`.

If affected row count = 1, sufficient stock existed at update time per DBMS isolation/locking. If 0, either the SKU does not exist or stock was insufficient; the app must return an accurate domain error. The database should also enforce a protective constraint:

~~~sql
ALTER TABLE inventory
ADD CONSTRAINT inventory_available_nonnegative
CHECK (available >= 0);
~~~

Never write only:

~~~java
Inventory inventory = repository.findBySku(sku);
if (inventory.getAvailable() >= quantity) {
    inventory.setAvailable(inventory.getAvailable() - quantity);
}
~~~

assuming no race occurs when two transactions concurrently read stale `available`.

### 6.4. Overly Long Transactions Are Also a Pitfall

Never hold transactions open across long HTTP requests or external service calls:

~~~text
BEGIN
  SELECT and lock rows
  Call HTTP payment provider (may take 5–30 seconds)
  Send email
  UPDATE orders
COMMIT
~~~

While waiting on the network, the transaction can hold row locks, connections, and MVCC snapshots; timeouts or retries spike database load.

Keep short transactions around DB-atomic mutations, splitting external side effects via workflows/outboxes/Sagas.

## 7. Mistake 5: Treating `@Transactional` as a "Safety Charm"

`@Transactional` is useful, yet you must understand **transaction managers, proxies, threads, propagation, isolation, and rollback rules**. Annotations do not guarantee every Java method call automatically runs inside a transaction.

### 7.1. Self-Invocation Can Bypass Proxies

Classic example in Spring proxy mode:

~~~java
@Service
public class BatchService {
    public void run() {
        // Call via this bypasses the transactional proxy.
        this.processChunk();
    }

    @Transactional
    public void processChunk() {
        // May not open a new transaction as the author expects.
    }
}
~~~

Standard proxy-based Spring transaction interception happens when calls go **through the proxy**. Internal calls via `this` are not intercepted unless an intentionally configured alternative mechanism is active.

Typical fixes:

- Move `processChunk` to another bean/service and invoke through the Spring bean.
- Use `TransactionTemplate` for programmatic boundaries.
- Or place the transaction boundary on the public method called from outside the proxy.

Never try to work around it by annotating private helpers assuming they magically work.

### 7.2. Checked Exceptions and Rollback

Under common Spring defaults:

- `RuntimeException` and `Error` trigger rollback.
- Checked exceptions normally **do not automatically** trigger rollback without extra rules/config.

Example:

~~~java
@Transactional(rollbackFor = BusinessValidationException.class)
public void importOrder(OrderCommand command)
        throws BusinessValidationException {
    // ...
}
~~~

`BusinessValidationException` must be an appropriately defined exception type. If a service catches and swallows an exception, the transaction interceptor sees normal return and commits, unless the transaction was already marked rollback-only or the DB entered an errored state.

Tests must never assume "throwing any exception rolls back". Check actual persisted state after errors.

### 7.3. `readOnly = true` Is Not a Read-Only Security Permission

~~~java
@Transactional(readOnly = true)
public OrderDetail loadOrder(long id) {
    // ...
}
~~~

`readOnly=true` is a **transaction hint/configuration** that frameworks/drivers/providers may optimize in specific ways, such as altering flush behavior. It does not replace SQL permissions of the DB user and is not a security enforcement preventing `UPDATE`s across all backends.

To truly forbid writes, use a read-only database role or infrastructure enforcement, verified by tests on the real DBMS.

### 7.4. Transactions Normally Bind to the Current Thread/Context

An `@Async` call, `CompletableFuture`, or new thread **does not inherently inherit the current thread's JPA/JDBC transaction**. Reactive stacks use distinct context propagation requiring matching transaction managers.

Never spin up a background thread expecting it to run lazy queries or writes sharing the caller's session and rollback. Give each async task its own transaction and explicit coordination.

## 8. Understand Transaction Propagation Before Splitting Services

Two methods both annotated `@Transactional` do not necessarily run in two separate transactions. In Spring, propagation controls whether a callee joins an existing transaction or creates another scope.

### 8.1. Common Propagation Modes

| Propagation | General Meaning | Risk When Misunderstood |
|---|---|---|
| `REQUIRED` | Joins existing tx; creates new one if none exists | Assuming child method always commits independently |
| `REQUIRES_NEW` | Suspends current tx and starts an independent tx | Audit commits even if main business tx rolls back; requires extra connection |
| `NESTED` | May use a savepoint inside current tx if supported by manager | Assuming it is a completely independent transaction |
| `SUPPORTS` | Joins if active; otherwise runs non-transactionally per framework | Behavior varies depending on caller |
| `MANDATORY` | Requires an active transaction | Fails when called outside a transaction |
| `NOT_SUPPORTED` | Runs outside transaction, suspending any active one | Reads/writes fall outside expected atomic boundary |

Do not assume `NESTED` behaves identically across all transaction managers, providers, and DBMSs. In particular, JDBC transaction savepoints do not automatically revert every managed entity in ORM memory to its pre-savepoint snapshot.

### 8.2. Example Where `REQUIRES_NEW` Can Break Invariants

~~~java
@Service
public class AuditService {
    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void recordOrderAttempt(long orderId) {
        auditRepository.save(new AuditEntry(orderId));
    }
}
~~~

Suppose the outer transaction begins creating an order and calls audit. If audit commits while the outer transaction rolls back, an audit record exists for a **nonexistent** order. That may be valid if audit means "order creation was attempted", yet wrong if audit is interpreted as "order created successfully".

Define the exact semantics of every table and transaction. Never sprinkle `REQUIRES_NEW` as a trick to "dodge rollback-only errors" without understanding side effects.

Furthermore, an active outer transaction already holds a connection; opening a new inner transaction may require a second connection. If many requests do `REQUIRES_NEW` against a small pool, threads can deadlock waiting for connections and stall the system.

### 8.3. `UnexpectedRollbackException` Is Not a Random Glitch

A child method with `REQUIRED` propagation can mark the shared transaction rollback-only upon failure. If the outer method catches that exception, continues, and attempts to commit, the framework throws `UnexpectedRollbackException`.

This signals the **transaction was already marked uncommittable**, not something to "fix" by swallowing exceptions elsewhere. Adjust boundaries, rollback policies, or deliberately decouple operations.

### 8.4. Transaction Boundaries and Distributed Software

~~~mermaid
flowchart LR
    A["HTTP request / use case"] --> B["Application service @Transactional"]
    B --> C["Order repository"]
    B --> D["Inventory repository"]
    B --> E["Outbox repository"]
    C --> F["Same DB transaction"]
    D --> F
    E --> F
    F --> G["Commit"]
    G --> H["Outbox publisher"]
    H --> I["Broker / external consumer"]
~~~

All three DB writes can commit atomically when sharing a compatible transaction manager and connection source. Yet the publisher and broker **are not** wrapped in the DB transaction simply by sitting in the same Java method.

## 9. Mistake 6: Thinking Isolation Automatically Stops Every Race

Transactions group atomic actions, while isolation controls what concurrent changes transactions observe. ORMs do not automatically serialize all operations according to business logic.

### 9.1. Lost Update on Read–Modify–Write

Suppose initial stock is 10:

~~~text
T1: SELECT available FROM inventory WHERE sku='A' -> 10
T2: SELECT available FROM inventory WHERE sku='A' -> 10
T1: available = 10 - 7 -> UPDATE available=3
T2: available = 10 - 6 -> UPDATE available=4

Final value: 4, even though 13 units were accepted.
~~~

This schedule illustrates one case without proper conflict control; under other locks/isolation/ORM versions, a transaction might wait or abort.

If the application simply runs `entity.setAvailable(entity.getAvailable() - quantity)`, the ORM may emit an UPDATE assigning a constant computed from a stale snapshot. Wrapping each request in its own transaction **does not automatically ensure** inventory math is right.

### 9.2. Conditional Database Updates

~~~sql
UPDATE inventory
SET available = available - ?
WHERE sku = ?
  AND available >= ?;
~~~

Placeholders here bind via JDBC. If `affected rows = 1`, the subtraction occurred while stock sufficed per DB locking/serialization rules. If `0`, never proceed to create the order as if stock were reserved.

Combine:

- Constraint `CHECK (available >= 0)`.
- Shared transaction for stock decrement and order creation.
- Unique/idempotency keys preventing duplicate requests.
- Appropriate locking/isolation and retries for multi-row logic.

A single conditional UPDATE does not solve multi-warehouse or complex reservation logic: design real invariants and locking conditions.

### 9.3. Optimistic Locking via `@Version`

~~~java
@Entity
@Table(name = "products")
public class ProductEntity {
    @Id
    private Long id;

    @Version
    private Long version;

    private String name;

    private int stock;

    protected ProductEntity() {}
}
~~~

With provider optimistic locking, UPDATE typically adds a version predicate equivalent to:

~~~sql
UPDATE products
SET stock = ?, version = ?
WHERE id = ?
  AND version = ?;
~~~

If another transaction bumped the version, affecting 0 rows triggers `OptimisticLockException` or the provider's corresponding exception.

However, note:

- `@Version` applies only along **corresponding ORM-managed update paths**.
- Native SQL, JPQL bulk updates, or migration scripts may not check/increment version automatically.
- Retries must reload fresh state, rerun the **entire use case**, and re-verify business preconditions—not simply re-apply setters from stale snapshots.
- Versioning one entity does not protect invariants spanning multiple separate rows.

### 9.4. Pessimistic Locking

When a row must be locked before deciding, JPA provides lock modes like `PESSIMISTIC_WRITE`, typically mapping to matching DB row locks:

~~~java
ProductEntity product = entityManager.find(
    ProductEntity.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Verify actual emitted SQL and provider/DBMS support; lock hold durations, deadlocks, lock waits, and transaction boundaries remain critical.

Never acquire locks before slow HTTP calls or broad unrelated queries. One long-locked transaction can stall piles of concurrent requests.

### 9.5. Write Skew and Multi-Row Invariants

Suppose two doctors are on call; invariant: at least one doctor must stay on call. T1 checks "2 on call" and takes A off duty; T2 checks "2 on call" and takes B off duty. Both transactions update **two distinct rows**, so per-row optimistic versioning detects no conflict, leaving zero doctors on call.

This is a classic **write skew** example under certain isolation levels and schedules. Protect multi-row invariants at the proper scope:

- Stronger transaction isolation (e.g., `SERIALIZABLE` with retry handling).
- Locking a coordination/aggregate row as a synchronization point when appropriate.
- Alternative constraints/data layouts letting the DB enforce the rule directly.
- Serialized workflows keyed by business scope.

Never slap `@Version` onto individual entities and assume cross-row rules are safe.

### 9.6. Configured Isolation Names Do Not Mean Identical Behavior Everywhere

`READ_COMMITTED`, `REPEATABLE_READ`, and `SERIALIZABLE` follow DBMS-specific mechanics. For instance, PostgreSQL uses MVCC with distinct guarantees, whereas MySQL/InnoDB uses gap/next-key locks and different defaults.

`@Transactional(isolation = Isolation.SERIALIZABLE)` matters only if the transaction manager/driver/DBMS actually enforces it. Test contending schedules on the target production engine/version and handle serialization failures with **controlled transaction retries**, never assuming higher isolation removes all errors.

## 10. Mistake 7: Skipping DB Constraints Because Java Already Validates

### 10.1. Java Validation Is Not the Only Entry Point

Bean Validation and service checks give great user feedback, yet data can enter the DB via:

- Batch imports or ETL.
- Admin SQL/maintenance jobs.
- Another microservice.
- Older running application versions.
- Worker retries/bugs.
- Check–then–act races slipping past code checks.

Whenever a rule is a true data invariant enforceable in the DB, add matching constraints.

Example:

~~~sql
CREATE TABLE users (
    id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES users(id),
    total_amount NUMERIC(14,2) NOT NULL CHECK (total_amount >= 0),
    currency VARCHAR(3) NOT NULL
);
~~~

This schema does not enforce every business rule, yet protects `NOT NULL`, `UNIQUE`, `FOREIGN KEY`, and `CHECK` even outside Java.

### 10.2. Check–Then–Insert Does Not Replace Unique Constraints

Error-prone pattern:

~~~java
if (!userRepository.existsByEmail(email)) {
    userRepository.save(new UserEntity(email));
}
~~~

Two requests can both observe "absent" and both INSERT. Without a unique constraint, duplicates land.

Standard fix:

1. Enforce a unique key in DB matching domain/tenant email semantics.
2. Optionally precheck in app for friendlier errors without relying on it for uniqueness.
3. When the DB rejects a unique violation, translate to the proper business response.
4. Never blindly retry the exact same INSERT as if it were transient.
5. With upserts, define how same-ID differing-payload conflicts behave.

In multi-tenant systems, unique on `email` differs from unique on `(tenant_id, email)`; indexes/constraints must match real invariants. For case-insensitive matching, define normalization/collation explicitly instead of assuming JPA annotations handle every casing rule.

### 10.3. Do Not Turn Every Validation Into a DB Constraint

Some rules depend on external systems, wall-clock time, or multi-resource workflows. DB constraints cannot check all permissions or cross-system causality. Combine domain validation + transactions + constraints + outbox, letting each layer own its strength.

Aim for **defense in depth with consistent semantics**, neither cramming every rule into entity annotations nor dumping all domain logic into triggers.

## 11. Mistake 8: Treating Lazy Loading as a Harmless Internal Detail

### 11.1. `LazyInitializationException` Is Not a "Missing Annotation" Bug

When an entity is loaded inside a transaction and returned to a controller, the persistence context may close. Accessing lazy associations outside that context triggers `LazyInitializationException` in Hibernate.

Uncontrolled workarounds often enable **Open Session in View (OSIV)** or flip everything to `EAGER`. OSIV lets lazy queries fire during response rendering, hiding where SQL executes, adding round trips, and reading data outside intended transaction boundaries. An open session does not mean a single transaction still guards everything.

Cleaner design:

- Service transactions load all data required for the use case.
- Return purpose-built DTOs/projections to APIs.
- Use `EntityGraph`/fetch joins or dedicated queries as needed.
- Never directly serialize unbounded JPA object graphs.
- Inspect SQL during DTO mapping to prevent N+1.

### 11.2. Serializing Entities Directly Risks Security and Performance

Returning `OrderEntity` straight from a REST endpoint can cause serializers to trigger lazy associations, emit extra queries, or expose internal fields unintentionally.

Even with JSON-exclusion annotations, manage API contracts separately from persistence entities. Explicit DTOs limit exposed data, protect PII, prevent circular references, and separate read representations from update payloads.

### 11.3. Eager-Fetching Multiple Collections Bloats Results

An order has 10 items and 8 audit events. A query fetch-joining both collections can return **80 rows** for a single order before the ORM deduplicates root entities. Across many orders, row counts explode.

Beyond network/memory overhead, ORMs impose limits or warnings on multi-collection fetches (especially bags). Never assume "one SQL query is optimal" when that SQL creates Cartesian multiplication.

### 11.4. Pagination Breaks Easily With Collection Fetch Joins

If you want a page of 20 orders, joining `order_items` can yield 200 rows. Putting `LIMIT 20` on the joined SQL rows cuts mid-order or yields fewer root orders than expected. ORMs may fall back to in-memory pagination or warn/fail per config.

Safer strategy depending on use case:

1. Paginate by **root order ID** with stable indexes/`ORDER BY`.
2. Fetch required details for that page's ID set.
3. Re-order results to match the original page order.
4. Build a matching count query if needed.
5. Test under concurrent mutations.

For large, rapidly changing datasets, **keyset pagination** often beats `OFFSET`, requiring stable sort keys and explicit API contracts.

## 12. Mistake 9: Using Bulk Updates and Expecting the Persistence Context to Auto-Sync

### 12.1. JPQL Bulk Bypasses Managed-Entity State

Example:

~~~java
int changed = entityManager.createQuery(
    """
    update ProductEntity p
    set p.archived = true
    where p.lastSeenAt < :cutoff
      and p.archived = false
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

Bulk updates let the DB process sets without loading every entity. However, under JPA semantics, bulk operations do not normally sync already-managed entities in the persistence context and may bypass per-object lifecycle callbacks/optimistic checks.

Common bug:

~~~text
1. Entity product 42 is managed with archived=false.
2. Bulk JPQL updates DB archived=true.
3. Java reads product 42 from persistence context -> still sees false.
4. Subsequent logic computes on stale state or flushes overwrites.
~~~

Call `flush` before bulk operations when needed, then `clear` or `refresh` appropriately; consider effects on other managed entities. Never blindly call `clear()` dropping unflushed pending changes.

### 12.2. Bulk Updates and `@Version`

A JPQL bulk `UPDATE` may not automatically check/increment `@Version` like per-entity ORM management. If business invariants depend on optimistic locking, enforce version predicates explicitly or use another strategy, checking affected row counts and concurrent writers.

Never use bulk SQL for operations requiring entity callbacks, cascades, or mandatory per-entity audits unless replaced with verified equivalents.

### 12.3. One-Line Methods Do Not Mean One Row

In Spring Data JPA, methods like `deleteAll()` and `deleteAllInBatch()` differ in semantics and cost. One may load entities and delete object-by-object to honor lifecycles, while bulk delete can skip ORM callbacks/cascades.

Before calling convenient methods on large tables:

- Inspect the actual SQL generated by the provider.
- Estimate row counts and lock durations.
- Verify cascade/foreign-key behavior.
- Include scoping `WHERE` clauses when business rules demand.
- Test rollbacks and stale persistence contexts.

## 13. Mistake 10: Assuming `saveAll` Means Efficient Batch Inserts

### 13.1. ORM Batching Depends on Drivers and ID Strategies

~~~java
orderItemRepository.saveAll(items);
~~~

The name `saveAll` does not guarantee the driver sends a JDBC batch or multi-row SQL statement. Hibernate offers settings like:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

Yet actual batching depends on statement shapes, versions, JDBC drivers, ID generators, and generated-key retrieval.

With `GenerationType.IDENTITY`, Hibernate often must run `INSERT` early to retrieve database IDs, which can restrict or disable standard JDBC INSERT batching. Pooled sequences or application-generated IDs can improve batching in some setups, though changing ID strategies in production requires migration/evaluation of indexes, FKs, ordering, and storage.

### 13.2. Flush/Clear Manages Memory, Not Chunk Commits

Illustrative snippet:

~~~java
@Transactional
public void persistAll(List<ProductEntity> products) {
    int i = 0;

    for (ProductEntity product : products) {
        entityManager.persist(product);
        if (++i % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
    entityManager.flush();
    entityManager.clear();
}
~~~

This bounds managed entities in the persistence context; however:

- The entire method remains **one single transaction**.
- `flush` does not commit every 100 rows.
- `clear` detaches all managed entities, not just the new products.
- `List` may still hold all input data in RAM.
- To commit per chunk, design service/transaction boundaries per chunk.
- If rows share cross-row business invariants, chunking changes atomicity.

### 13.3. Multi-Row SQL and `COPY` Can Fit Better

For importing millions of rows, PostgreSQL `COPY` and staging tables often outperform ORM entity persistence. SQL `INSERT ... SELECT`, `UPDATE ... FROM`, or JDBC batching can also be more effective for specific workloads.

However, if JPA callbacks, audits/cascades/versioning matter, bypassing the ORM must be **replaced deliberately**, never trading correctness for speed.

Match tools to tasks:

| Need | Approach to Consider |
|---|---|
| Aggregate CRUD with lifecycle | ORM/JPA with clear transactions and fetch plans |
| List API needing few fields | DTO projections, JPQL/native queries |
| Bulk updates with clear SQL rules | Controlled set-based SQL/JPQL bulk |
| Large file imports | Staging + bulk loader, validate, merge |
| Writing many identically shaped rows | JDBC batching / Hibernate batching where viable |
| Heavy analytical reports | Read models or analytical warehouses, tuned queries |

**You do not need to force every operation through one repository/entity abstraction.** One system can use an ORM for domain logic and SQL-centric code for reporting/imports while keeping transactions, ownership, and tests consistent.

## 14. Mistake 11: Treating ORM Caches as Authoritative Sources

### 14.1. Persistence Context vs. Shared Cache

JPA's first-level cache belongs to the persistence context, preserving identity for managed entities within that scope. Second-level caches (if configured) can share data across sessions. Query caches, Redis caches, and application caches are additional separate layers.

A row updated by raw SQL, ETL jobs, or another service can leave entities/caches holding stale data depending on transactions/isolation and invalidation.

Never assume:

> Enabling a second-level cache means every transaction always sees the latest data.

### 14.2. Caches Do Not Guarantee Distributed Consistency

Updating the database and then invalidating Redis/caches leaves a window where the two diverge. If a transaction rolls back after cache eviction, performance can dip; if a cache is written before commit and the transaction rolls back, the cache exposes uncommitted data.

Strategies like cache-aside, TTLs, transactional invalidation, versioned keys, or event-driven refresh offer different consistency trade-offs. Choose based on use case and acceptable staleness.

For inventory, balances, or access permissions, never rely solely on reading an uncoordinated cache to commit business decisions as if it were locked database state.

### 14.3. Caches Can Hide N+1 During Tests

An endpoint fast locally due to warm caches can blow up with N+1 when caches are cold or new instances scale up. Benchmarks should test both warm and cold caches, measuring actual SQL counts, p95/p99, and hit ratios under realistic load.

## 15. Mistake 12: Expecting the ORM to Handle Retries and Idempotency

### 15.1. Disconnections Around COMMIT

An order request sends transaction COMMIT, and the network breaks before the client gets a response. The database may have **committed or not**. In Java, an `SQLException` or ORM exception does not prove rollback.

Retrying order creation with a fresh ID can duplicate orders and double-decrement inventory. You need a stable operation ID/idempotency key enforced by DB constraints.

Conceptual model:

~~~sql
CREATE TABLE order_commands (
    request_id UUID PRIMARY KEY,
    payload_hash TEXT NOT NULL,
    order_id BIGINT,
    state TEXT NOT NULL
);
~~~

Inside the transaction:

1. Claim unique `request_id`.
2. If key exists, verify payload hash and outcome.
3. Execute business work only when determined new.
4. Save order, inventory, and command result in the same transaction.
5. After commit, repeated requests replay the persisted result.

This is a mental model, not production-complete concurrent SQL; design isolation/uniqueness/locking, in-flight states, and unknown-outcome reconciliation.

### 15.2. Retries Must Rerun Transactions, Not Reuse Failed Sessions

On deadlocks or serialization failures, transactions abort. Never continue using a session holding errored managed entities trying to flush again.

Valid retries typically:

- Target only retryable error classes.
- Roll back the failed transaction.
- Open a fresh transaction/persistence context.
- Re-read state and re-verify invariants.
- Enforce attempt caps, backoff, and metrics.
- Avoid repeating external side effects.

A unique violation on a business key rarely merits retry; handle conflicts per domain semantics.

### 15.3. Never Catch-and-Ignore Letting the "ORM Handle It"

~~~java
try {
    repository.save(entity);
} catch (RuntimeException ex) {
    log.warn("Ignoring persistence error", ex);
}
~~~

If errors happen during flush/commit after `save`, the `catch` block may not even run around the failure point. If the transaction is marked rollback-only, swallowing errors will not make it commit cleanly. Handle errors at boundaries aware of transaction state, preserving causes/SQLSTATE and returning reliable business results.

## 16. Mistake 13: Calling External Systems Inside DB Transactions

Local DB transactions guarantee atomicity only for participating resources. Invoking payment APIs, email, Kafka, or object storage inside `@Transactional` never rolls those side effects back automatically.

### 16.1. Unsafe Example

~~~java
@Transactional
public void checkout(CheckoutCommand command) {
    orderRepository.save(toOrder(command));
    paymentGateway.charge(command.paymentToken(), command.amount());
    emailGateway.sendReceipt(command.customerEmail());
}
~~~

If `charge` succeeds yet a later INSERT fails or the transaction rolls back, the charge is **not reversed** by DB rollback. If email sends and commit fails, the customer gets a receipt for a nonexistent order.

Adding `REQUIRES_NEW` on another method still does not turn an HTTP API into a member of the same atomic transaction.

### 16.2. Transactional Outbox

A common strategy writes the order and an outbox event in the same DB transaction:

~~~sql
BEGIN;

INSERT INTO orders (id, status) VALUES (?, 'PENDING');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
) VALUES (?, ?, 'OrderCreated', ?);

COMMIT;
~~~

This illustrative SQL uses JDBC `?` placeholders; proper binding and outbox schema must be defined. Post-COMMIT, a worker reads events and publishes to the broker.

Outbox prevents losing committed intent before publishing. Yet outbox relays can deliver **duplicates**, so consumers must be idempotent. Nor does outbox merge payment providers into one DB transaction: payment workflows usually need Sagas/state machines, operation IDs, reconciliation, and potential compensation.

### 16.3. External Side Effects Need Separate Boundaries and Retries

For payment APIs:

- Store request IDs/operation IDs to prevent duplicate sends.
- Know when charge state is confirmed.
- Avoid blind resends after timeouts when outcomes are uncertain.
- Coordinate via provider idempotency keys and status-query APIs if supported.
- Apply proper timeouts, circuit breakers, and backoff.
- Maintain intermediate DB states for asynchronous steps.

ORMs persist workflow state; **they do not design workflows for you**.

## 17. Mistake 14: Assuming ORMs Remove SQL Injection and Authorization Concerns

### 17.1. Bind Parameters; Never Concatenate Arbitrary Strings Into SQL

ORMs bind parameters automatically in derived queries and properly written JPQL/Criteria, yet vulnerabilities reappear when developers concatenate user strings into queries.

Unsafe:

~~~java
String jpql = "select u from UserEntity u " +
    "where u.displayName = '" + userInput + "'";

entityManager.createQuery(jpql).getResultList();
~~~

Bind values instead:

~~~java
List<UserEntity> users = entityManager.createQuery(
    "select u from UserEntity u where u.displayName = :name",
    UserEntity.class
)
.setParameter("name", userInput)
.getResultList();
~~~

With native SQL via `PreparedStatement`, use `?` placeholders and bind in order. **Parameter binding protects only values**, never table names, column names, or `ORDER BY` fragments. When users pick sort fields, map from a code-defined allowlist of valid fields; never concatenate arbitrary SQL identifiers.

### 17.2. ORM Repositories Do Not Enforce Tenant Isolation Automatically

In a multi-tenant service:

~~~java
Optional<OrderEntity> findById(Long id);
~~~

does not automatically scope data by tenant. With guessable IDs, missing access checks can expose another tenant's orders.

Enforce permissions in queries/use cases:

~~~sql
SELECT id, amount, status
FROM orders
WHERE tenant_id = ?
  AND id = ?;
~~~

At the database layer, row-level security or equivalent can add defense in depth, yet requires careful role/connection-state setup with pooling and testing. Never assume `@Entity` or default Hibernate filters guard every native query, background job, or admin path.

### 17.3. Entity Mappings Do Not Replace Backup Security

DataSource credentials and pools need least privilege. An application account allowed to drop/create schemas can wreck data upon bugs or compromises. Migration runners and runtime services often warrant separate identities.

When backing up databases for testing, ORM mappings do not scrub PII inside dumps, events, logs, or search indexes. Production data must be protected across all copies and sanitized per policy before non-prod release.

### 17.4. SQL Logs Can Leak Data

When debugging, developers often enable SQL logging with bound parameters. In production carrying emails, tokens, addresses, card numbers, or sensitive business fields, logs become an unprotected secondary data store.

Better practices:

- Log SQL templates, durations, statement IDs, and error codes rather than raw payloads.
- Restrict sampling and log viewing permissions.
- Redact/hash approved fields per policy.
- Never print full entity `toString()` inside exception logs.
- Keep SQLSTATE/vendor codes and trace IDs for investigation without leaking data.

**Security and observability** must be designed together; never sacrifice one just to debug N+1.

## 18. Mistake 15: Ignoring Connection Pools and Transaction Durations

ORMs hide connection plumbing, yet every query/transaction ultimately consumes real DB resources.

### 18.1. Small Pool With Transactions Waiting on Network

Suppose an app handles 50 concurrent requests with a max pool size of 10 connections. If each request holds a connection in a transaction for 5 seconds calling an external HTTP service, throughput stalls and 40 requests queue waiting on the pool.

Model:

~~~text
HTTP requests -> thread pool -> transaction manager
              -> HikariCP / JDBC pool (10 connections)
              -> PostgreSQL server (CPU/I/O/locks)
~~~

Bumping the pool from 10 to 100 will not fix anything if the DB is already saturated. Multiple replicas each holding large pools can exceed server connection limits.

### 18.2. Separating Connection Acquisition From Transaction Span

Hibernate/Spring may lazily acquire pool connections depending on configuration, yet never rely on that detail to justify huge transactions. Measure:

- Transaction durations and connection hold times.
- Pool active/idle/pending metrics.
- Connection acquisition timeouts.
- DB lock waits and deadlocks.
- Query latencies and DB server CPU/I/O.
- Total connections across **all replicas**, not one instance.

If a read-only transaction loads 100,000 entities and serializes them to JSON in the controller with the session still open, it holds memory/connections longer than needed and harms SLOs.

### 18.3. Resource Cleanup and Error Handling

ORMs and Spring manage many resources automatically within limits. When using JDBC directly, close `ResultSet`, `Statement`, and `Connection` according to ownership (typically via `try-with-resources`). Never manually close a connection managed by Spring's transaction manager mid-`@Transactional` method.

If cleanup/rollback throws an error, preserve the original error and attach suppressed causes properly. Never wrap into a generic `RuntimeException("DB failed")` stripping SQLSTATE, constraint names, and retry-classification details.

### 18.4. Streaming Many Entities Requires Proper Transaction Scope

JPA/JDBC result streams can keep cursors, transactions, and connections open until closed. Returning `Stream<Entity>` outside a service transaction for lazy consumption in a controller can fail once the session closes or hold connections far too long.

Instead:

- Consume streams **inside** the resource-managed scope.
- Bound read sizes.
- Use keyset pagination/chunks where appropriate.
- Keep slow uploads/network I/O outside transactions.
- Account for cross-page consistency if data mutates.

## 19. Choosing Tools per Use Case Instead of Forcing ORM Everywhere

A strong persistence design mixes techniques cleanly as long as ownership, transactions, data, and tests stay consistent.

| Use Case | ORM Helps When | SQL/JDBC or Other Technique to Consider |
|---|---|---|
| Simple CRUD with relations | Entity lifecycle, dirty checking, mapping | Query/DTO when only a few fields are needed |
| Multi-table aggregate writes | Shared transaction, identity/relationship control | Constraints + conditional SQL for invariants |
| Large list lookups | Appropriate projections/`EntityGraph` | Native SQL/indexes/`EXPLAIN`, keyset paging |
| Analytical reports | Simple JPQL with acceptable cost | CTEs/window functions/read models |
| Mass updates | Entity callbacks/versions must run | Controlled set-based SQL, bulk ops |
| Large file imports | Complex domain validation per record | Staging + PostgreSQL `COPY`/batch JDBC |
| Durable event publishing | ORM writes outbox in same transaction | Relay/idempotent consumers/brokers |
| Hot-key contention | Appropriate ORM `@Version` or pessimistic locks | Conditional SQL/DB locks/serialization |
| Schema evolution | Mappings stay compatible with new columns | Flyway/Liquibase + backfill + rehearsal |
| Audit and security | Helpful entity metadata | DB grants/RLS, immutable audits, encryption |

### 19.1. Put Business Invariants First, Then Pick APIs

"Order without overselling" requires at least three things:

1. Never allow negative stock.
2. Create order and decrement stock in one atomic transaction.
3. Repeated requests must not create duplicate orders or double-decrement stock.

Picking `Repository.save` answers none of these three. Define the invariants first, then pick:

- DB constraint `CHECK (available >= 0)`.
- Conditional UPDATE or appropriate locking.
- Transaction boundary at the application service.
- Unique idempotency key/command ledger.
- Outbox if events must be published.
- Integration tests controlling concurrency and failures.

### 19.2. Separate Read Query Models When Useful

Reading order lists rarely requires materializing full aggregates with cascades and lazy state. A SQL/JPQL projection fetching only API-needed columns cuts memory, avoids lazy loading, and makes query tuning straightforward.

This **does not require full CQRS**. Simply separating command use-case repositories from query/projection repositories delivers huge gains without introducing distributed architectures.

### 19.3. Mixing JPA and JDBC Requires Unified Transactions

When one use case mixes JPA and raw JDBC SQL, ensure both join the same transaction manager and connection boundary when atomicity is needed. Calling `DriverManager.getConnection(...)` opens an independent connection outside Spring's transaction that can commit on its own.

Use a Spring-managed `DataSource`, `JdbcTemplate`, or transaction-aware APIs, and test rollbacks across both paths. Never see `@Transactional` on a method and assume every connection opened in the JVM joins it.

## 20. Integration Testing to Catch ORM Bugs Invisible to Mocks

### 20.1. Unit Tests Cannot Replace Database Tests

A mocked unit test:

~~~java
when(orderRepository.save(any()))
    .thenAnswer(call -> call.getArgument(0));

orderService.placeOrder(command);

verify(orderRepository).save(any());
~~~

proves the service called the repository, yet proves nothing about:

- DB constraints being enforced.
- SQL actually updating the right rows.
- Transactions rolling back order and inventory together.
- Optimistic locking catching contention.
- Absence of N+1 queries.
- Hibernate flushing before commit and hitting constraint errors.
- Transaction annotations actually running through proxies.
- Indexes/plans handling production-scale loads.

You need integration tests against a real DBMS, driver, and transaction manager.

### 20.2. Testcontainers/JDBC to Verify Transactions

Example using PostgreSQL Testcontainers and plain JDBC to illustrate transaction boundaries. This does not test a specific JPA provider; it demonstrates **asserting DB state after failure**.

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.sql.Connection;
import java.sql.DriverManager;
import java.sql.ResultSet;
import java.sql.Statement;

import org.junit.jupiter.api.Test;
import org.testcontainers.containers.PostgreSQLContainer;

class TransactionRollbackTest {
    @Test
    void rollbackRestoresState() throws Exception {
        try (PostgreSQLContainer<?> pg =
                new PostgreSQLContainer<>("postgres:16-alpine")) {
            pg.start();

            try (Connection c = DriverManager.getConnection(
                    pg.getJdbcUrl(), pg.getUsername(), pg.getPassword());
                 Statement s = c.createStatement()) {
                s.executeUpdate(
                    "CREATE TABLE demo_balance (" +
                    "id INTEGER PRIMARY KEY, amount INTEGER NOT NULL)");
                s.executeUpdate(
                    "INSERT INTO demo_balance VALUES (1, 10)");

                c.setAutoCommit(false);
                try {
                    s.executeUpdate(
                        "UPDATE demo_balance SET amount = 7 WHERE id = 1");
                    // Simulate a failing business step.
                    throw new IllegalStateException("payment record failed");
                } catch (IllegalStateException failure) {
                    c.rollback();
                } finally {
                    c.setAutoCommit(true);
                }

                try (ResultSet rs = s.executeQuery(
                        "SELECT amount FROM demo_balance WHERE id = 1")) {
                    assertTrue(rs.next());
                    assertEquals(10, rs.getInt(1));
                    assertFalse(rs.next());
                }
            }
        }
    }
}
~~~

This assumes JUnit 5, Testcontainers, and PostgreSQL JDBC dependencies are configured. Table/row creation uses autocommit before opening the update transaction so rolling back the update leaves the table/row intact.

In real Spring JPA projects, also test calling application services through Spring proxies, verifying flush behavior and transaction-manager rollbacks. Never annotate a **test method** with `@Transactional` assuming it tests service transactions; test frameworks auto-rolling back test transactions can mask production boundary bugs.

### 20.3. Integration Tests for N+1 and Fetch Plans

Test recipe:

~~~text
Seed 30 orders, each with its own customer.
Call API/query fetching order summaries.
Measure actual SELECTs executed and rows fetched.
Check output and enforce a reasonable query budget.
~~~

Avoid hardcoding "query count must equal 1" if a two-query solution is designed cleanly. A budget like "does not scale linearly with order count" paired with latency/row metrics reflects the real goal better.

Also check:

- Cold/warm persistence contexts and second-level caches.
- Proper query paging and sorting.
- Zero queries emitted outside transactions during response serialization.
- Bounded row counts and memory.
- No accidental fetching of sensitive fields.

### 20.4. Testing Two Concurrent Transactions

Use two connections or two service calls on separate threads coordinated by latches/barriers so both read the same state before updating. Then assert:

- No oversells/overwrites in conditional stock decrements.
- Optimistic locking throws on version mismatch.
- Retries use fresh transactions and do not duplicate orders.
- No leaked DB connections if one thread throws.
- Explicit timeouts and cleanup on test completion.

Concurrency tests become flaky with `Thread.sleep(...)`. Use explicit barriers and row locks, observing final DB state deterministically.

### 20.5. Running Migration and Data-Quality Tests

Changing an entity to `@Column(nullable=false)` does not clean legacy data. Tests should:

1. Set up pre-migration schemas populated with legacy data.
2. Execute the real versioned Flyway/Liquibase migrations.
3. Verify row counts, ID sets, FKs, monetary values, and constraints.
4. Exercise old/new readers per contract.
5. Test unconvertible/dirty rows.
6. Interrupt/retry backfills and verify checkpoints.
7. Rehearse restoring old backups on compatible engines.

Never edit already-applied migrations just to make "schema validation pass": protect checksums, artifact retention, and historical upgrade paths.

## 21. Observing ORM Behavior Through SQL and Metrics

Teams using ORMs effectively still maintain clear visibility into database impact.

### 21.1. Key Metrics

| Metric | Question |
|---|---|
| SQL statements per request | How many queries does an endpoint emit? |
| Rows returned / bytes transferred | Is eager fetching/JOIN bloating transfers? |
| Query p50/p95/p99 | Which queries are slow or regressing? |
| Database CPU, I/O, temp files | Are optimizers/indexes struggling? |
| Lock waits / deadlocks | Are transactions blocking one another? |
| Connection pool active/pending | Are connections held too long? |
| Transaction duration / rollbacks | Are transactions long or failing often? |
| Optimistic locking conflicts | Is there contention or broken retry logic? |
| Batch sizes / inserts | Is Hibernate batching actually engaging? |
| Cache hit/miss | Is caching masking N+1 or serving stale reads? |
| Replication lag / WAL | Are bulk writes/migrations overloading the DB? |
| Idempotency conflicts | Are retries duplicating commands or mismatching payloads? |

### 21.2. Tracing Should Link Requests to Queries

When requests slow down, logs/traces should correlate:

~~~text
trace_id
  -> HTTP endpoint / use case
  -> transaction boundary
  -> repository/JPQL/native query
  -> SQL template + duration + rows
  -> DB lock wait / connection borrow
~~~

Never default to logging stack traces carrying PII bind values. Use templates, sampling, redaction, and proper log access controls.

### 21.3. Pre-Optimization Checklist

A practical cycle:

1. Define the use case and actual data the response needs.
2. Record emitted SQL, query count, and row counts.
3. Measure p95/p99 and execution plans on representative data.
4. Check indexes, fetch plans, transactions, and connection pools.
5. Change one variable under control.
6. Rerun correctness/concurrency tests.
7. Compare throughput and side effects on other use cases.
8. Monitor post-deploy and keep a roll-forward plan ready for regressions.

**Adding caches or turning on batching can merely mask bad queries or domain boundaries.** Fix boundaries and query shapes before introducing complex caching layers.

## 22. Synthesis Scenario: Slow Checkout and Duplicate Orders

A team builds an e-commerce app with Spring Boot, Spring Data JPA, and PostgreSQL. After a promotion, four symptoms appear:

1. Checkout slows down when carts contain many lines.
2. Some SKUs oversell past stock.
3. Users clicking pay again after timeouts create duplicate orders.
4. Confirmation emails sometimes go out even when the DB rolls back.

The team says: "We used Hibernate, repositories, and `@Transactional`; the DB should handle it." Time to trace from symptoms down to actual SQL and transactions.

### 22.1. Layer-by-Layer Breakdown

| Symptom | Root Cause to Verify | Tool / Fix |
|---|---|---|
| Slow checkout | Lazy N+1 reading products/prices/promos | SQL tracing, projections/`EntityGraph`, query plans |
| Overselling | Check–then–act on stale snapshot, missing locks | Conditional UPDATE, constraints, transactions |
| Duplicate orders | HTTP retries after unknown commit outcome | Idempotency keys + unique/command ledger |
| Wrong emails | Sent outside DB tx assuming rollback | Outbox/async workers + consumer idempotency |
| Pool waiting | Transaction holds connection during payment call | Short split transactions, state workflows |
| Stale records | Unsynced bulk updates/second-level cache | Version checks and cache invalidation |

### 22.2. Reproducing an Oversell

Suppose `available = 5`, and two transactions both buy 4:

~~~text
T1: read available = 5
T2: read available = 5
T1: save available = 1
T2: save available = 1

If both requests confirm:
  8 sold, yet DB still records available = 1.
~~~

A conditional subtraction:

~~~sql
UPDATE inventory
SET available = available - 4
WHERE sku = 'BOOK-01' AND available >= 4;
~~~

with affected row count checked inside the order-placement transaction stops **both from succeeding together** under that update model. Still, add tests for duplicate requests, multi-warehouse cases, reservation expirations, and any alternative writers.

### 22.3. Improved Business Boundaries

~~~text
POST /checkout (idempotency-key)
   |
   v
Application service:
  1. Check/claim idempotency key in DB.
  2. Conditional inventory decrement.
  3. Insert order + payment-intent state.
  4. Insert outbox event.
  5. COMMIT short transaction.
   |
   v
Outbox relay:
  publish event (at-least-once possible)
   |
   v
Payment worker:
  call external provider with stable operation ID
  reconcile timeout/unknown result
  update order/payment state in new transaction
   |
   v
Notification worker:
  send email only after state confirmed, deduplicate event
~~~

This illustrates one sound architecture; valid variations depend on product rules. **Never** assume this flow guarantees end-to-end exactly-once delivery, especially when providers/brokers can redeliver. Design and test every consistency boundary.

### 22.4. Tests Preventing Regression

- 100 order summaries -> SQL count does not grow linearly with order count.
- Two concurrent requests for SKU with stock 5, each buying 4 -> at most one reserves stock successfully.
- Retrying same idempotency key/payload -> creates no extra order.
- Same key with differing payload -> returns explicit conflict.
- Failure after order insert before commit -> order, inventory, and outbox roll back together.
- Broker delivers event twice -> consumer applies side effect once per idempotency.
- Payment timeout around response -> reconciles before retrying.
- Load test verifying p95/p99, active pool, SQL plans, and lock waits.
- Schema migration on old backup -> current code reads historical data accurately.

This suite validates **business contracts and real persistence behavior**, not merely whether a mock repository method was invoked.

## 23. Summary Table of Common Design Pitfalls

| False Assumption | Consequence | Fix Direction |
|---|---|---|
| "The ORM optimized SQL for me" | N+1, costly scans/sorts | Inspect generated SQL, measure plans and rows |
| "`EAGER` on everything is fast" | Over-fetching, bloated JOINs, broken paging | Use-case-specific fetch plans/projections |
| "`save` means COMMITted" | Reporting success before tx commits | Understand flush/commit and ambiguous commits |
| "`flush()` equals `commit()`" | Flushed data can still roll back | Design explicit transaction boundaries |
| "`@Transactional` works on every method" | Self-invocation, async, wrong proxies | Test across real bean boundaries |
| "Checked exceptions always roll back" | Transaction commits despite thrown error | Configure rollback rules and test really |
| "`readOnly=true` blocks all UPDATEs" | Not a DB security permission | Real DB roles and enforcement |
| "`REQUIRES_NEW` fixes all rollbacks" | Split commits, connection starvation | Separate transactions only when semantics fit |
| "Transactions prevent all races" | Lost updates / write skew | Versions, conditional SQL, locks/isolation |
| "`@Version` blocks all conflicts" | Bulk SQL and multi-row invariants leak | Test concurrency at true domain boundaries |
| "Java validation is enough" | Duplicates/FKs/negative stock from other paths | DB constraints + transactions |
| "`saveAll` is always efficient batching" | Individual INSERTs/ID overhead | Measure driver SQL, ID strategies, batching |
| "Bulk JPQL updates managed entities immediately" | Stale state / broken dirty checking | Controlled flush/clear/refresh |
| "Caches always serve latest data" | Stale business decisions | Consistency policies/versions/invalidation |
| "One annotation rolls back payment APIs" | Charges/emails are not undone | Workflows/outbox/Sagas and idempotency |
| "Retrying any `SQLException` is safe" | Duplicate orders/side effects | Classify errors and reconcile commits |
| "Repositories isolate tenants automatically" | Cross-tenant data leaks | Scoped queries, authz, RLS per policy |
| "Mock tests are enough" | Misses SQL/locks/DDL/constraints | Real DBMS integration and failure tests |
| "Enlarging pool fixes slowness" | DB connection exhaustion | Shorten transactions, measure end-to-end |
| "Auto-DDL replaces migrations" | Corrupt schemas/historical data and DDL locks | Versioned migrations + backfills + rehearsals |

## 24. Applied Exercises

### Exercise 1. Why Can One Java Loop Emit Many SQL Statements?

Code iterates over 500 `OrderEntity` instances and reads `order.getCustomer().getDisplayName()`. Why might N+1 queries occur, and how do you verify?

**Hint:** Lazy associations issue `SELECT`s when uninitialized; inspect SQL logs/stats, test projections/JOIN/`EntityGraph`, and measure rows/round trips with cold caches.

### Exercise 2. Is One Query Always Better Than Many?

A team replaced N+1 with fetch-joining two collections, and payload size multiplied dramatically. Why?

**Hint:** Cartesian product of two collections, over-fetching, and broken pagination. Consider splitting queries per set and using DTOs.

### Exercise 3. Why Does `save` Not Prove Commit?

A managed entity was flushed to SQL, then the service threw a `RuntimeException`. Is the data guaranteed to remain?

**Hint:** No. Flush is not commit; the transaction can roll back sent SQL.

### Exercise 4. Self-Invocation

A public `run()` method calls `this.processChunk()`, where the inner method carries `@Transactional`. Why might it fail to open a transaction as intended?

**Hint:** Spring proxy interceptors bypass internal `this` calls; extract to another bean or use `TransactionTemplate`.

### Exercise 5. Checked Exceptions

A `@Transactional` service throws a checked exception, yet the database still commits. Is that a contradiction?

**Hint:** Not necessarily; default Spring rollback rules usually do not roll back checked exceptions. Configure and test properly.

### Exercise 6. Inventory

Stock is 10; two requests ask for 7 and 6, both reading 10. How do you guarantee zero oversells?

**Hint:** Conditional UPDATE verifying sufficient stock directly in DB, checking affected rows, sharing the order transaction, and adding DB constraints.

### Exercise 7. Write Skew

Two doctors both see two on call and each goes off duty. Is `@Version` on each row sufficient to block this?

**Hint:** Possibly not; two transactions update two distinct rows. You need invariant serialization/locking or appropriate constraints.

### Exercise 8. Bulk JPQL and Stale Entities

After bulk-updating `archived=true`, an entity already loaded in the persistence context still returns `archived=false`. What should you do?

**Hint:** Recognize bulk updates do not sync managed state; flush beforehand if needed, clear/refresh carefully, and test lifecycles.

### Exercise 9. Slow `saveAll`

Hibernate sets batch size 50, yet the entity uses `GenerationType.IDENTITY` with heavy INSERT volume. What must you investigate?

**Hint:** ID generation, driver rewrite/generated keys, statement shapes, actual SQL counts, and choosing sequence/ID strategies appropriately.

### Exercise 10. `REQUIRES_NEW` and Auditing

An audit method commits inside `REQUIRES_NEW`, while the outer order transaction rolls back. Is that always wrong?

**Hint:** Depends on audit semantics: recording "attempt" may be fine, recording "order succeeded" is wrong. Transactions must match invariants.

### Exercise 11. Timeout During Payment

The payment provider collected funds, yet Java hit a timeout and the DB rolled back. How do you retry safely?

**Hint:** Operation ID/idempotency key with the provider, status lookup/reconciliation, workflow states, never blindly charging again.

### Exercise 12. Multi-Tenant Environment

A service calls `findById(orderId)` and returns the entity without checking tenant. Does the ORM automatically block cross-tenant access?

**Hint:** Not by default; scope queries by tenant, enforce authorization, and add DB policies/RLS if needed.

### Exercise 13. Measuring Performance

A JPQL query behaves nicely on 100 rows yet stalls on 5 million rows. Why are `EXPLAIN` and data statistics needed?

**Hint:** Execution plans, selectivity, indexes, sorts/hashes, row counts, and data skew govern real cost.

### Exercise 14. Mock Repository Tests

A test verifies `orderRepository.save` was called yet fails to catch oversells. What tests should be added?

**Hint:** Integration tests against a real DB, two concurrent transactions with barriers, checking final stock/orders and rollbacks.

### Exercise 15. ORM vs. Bulk SQL

A job imports 10 million CSV rows needing validation and deduplication without entity lifecycle callbacks. Should `persist` per row be the default?

**Hint:** Evaluate staging + bulk load/set-based SQL, chunked transactions, idempotency, and DB constraints.

### Exercise 16. Restoring After Migration

A new Hibernate entity requires a non-null `currency` column, while an old backup lacks `currency`. Is turning on ORM auto-update upon restore safe?

**Hint:** No. You need versioned migrations, compatible readers, backfills, verification, and rehearsals before opening traffic.

## 25. Key Takeaways

- **An ORM is a mapping tool, not a database substitute.** Every entity/query still relies on SQL, indexes, connections, locks, transactions, and storage.
- **Learn SQL to understand your ORM.** Watch generated SQL, N+1 queries, fetch plans, join cardinality, `EXPLAIN`, and indexes on representative data.
- **Master the persistence context.** `persist`/`merge`/dirty checking/`flush` differ from `COMMIT`, and bulk operations can leave stale managed state.
- **Place transactions at business boundaries.** Multi-step atomic use cases cannot rely on per-repository transactions; avoid holding transactions across slow network calls.
- **Never treat `@Transactional` as magic.** Proxies, self-invocation, checked exceptions, propagation, `readOnly`, and async code all demand real testing.
- **Isolation does not replace invariants.** Use constraints, conditional UPDATEs, optimistic/pessimistic locking, and semantic retries against races.
- **Durable data has many write paths.** ORM validation never replaces DB `UNIQUE`/FK/`CHECK`/permissions and versioned migrations.
- **Caching and batching are conditional.** Never assume `saveAll` batches well or caches stay consistent; measure and verify drivers/providers.
- **DB transactions do not cover external systems.** Outboxes, idempotency, workflows/Sagas, and reconciliation require deliberate design.
- **Test against a real DBMS.** Mock repositories cannot verify locking, commits, schema migrations, or execution plans.
- **Observe end-to-end.** Query counts, p95/p99, lock waits, pool saturation, WAL/replica lag, and correctness matter far more than annotation counts.

ORMs help Java developers build persistence faster by cutting repetitive mapping boilerplate, yet **cannot replace knowledge of relational modeling, querying, and transactions**. Sound engineering knows when an ORM helps, when direct SQL or another model fits better, and always verifies with evidence that data is read accurately, written accurately, committed reliably, and kept consistent under concurrency.
