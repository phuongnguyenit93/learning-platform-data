# Configuring Lock Timeout Hints and Verifying Support

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge group:** Pessimistic Locking

In an ordering system, two transactions may want to modify the same product, wallet, or job record concurrently. The first transaction has already locked the data row; the second transaction must decide whether to **wait for the lock to be released**, **fail immediately**, or **wait for a bounded duration**. If it waits too long, HTTP requests can time out, connection pools can drain, or a scheduled job can hang longer than expected.

Jakarta Persistence (JPA) provides a **pessimistic lock timeout hint** via the standard hint name:

~~~java
"jakarta.persistence.lock.timeout"
~~~

The value is typically expressed in **milliseconds**. For example, setting `750` means **requesting** that lock acquisition waiting be bounded to around 750 ms, when the JPA provider, JDBC driver, and database management system can enforce that request:

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout", 750
);

Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE,
    properties
);
~~~

However, the word **hint** is key. **JPA does not guarantee that every provider/driver/database supports or honors the exact timeout duration.** An unrecognized or unsupported hint may be silently ignored; databases may also restrict how milliseconds convert to their supported timeout units. Do not treat `setHint` succeeding without exception as proof that the timeout is in effect.

This lesson covers both parts of the topic:

1. **Configuration:** setting lock timeouts with the right API, right unit, right transaction, and right lock type.
2. **Verifying support:** observing SQL/driver/database behavior, creating two genuinely competing transactions, measuring outcomes, and classifying exceptions.

The content uses **Jakarta Persistence**; legacy projects still on the **javax.persistence** namespace must use the hint names matching their API/provider. SQL examples explicitly state the database; lock-control syntax is not completely portable across PostgreSQL, SQL Server, Oracle, MySQL, and other databases.

## 1. Context: a locked data row

Suppose there is a product table with stock quantities. When deciding to decrement stock, the service needs to prevent two transactions from reading and writing based on inconsistent state.

~~~text
Transaction A                        Transaction B
─────────────                        ─────────────
BEGIN                                BEGIN
find(Product#42, PESSIMISTIC_WRITE)
  → acquires lock on row #42
                                     find(Product#42, PESSIMISTIC_WRITE)
                                       → must wait for A's lock
Read stock
Decrement stock
Flush / Commit
  → releases lock
                                     → acquires lock if not timed out
                                     Read fresh state and decide
                                     Commit / Rollback
~~~

If A holds the transaction for 8 seconds while B is only allowed to wait 500 ms per business requirements, B should receive a timeout signal **when database/provider capabilities support it**. Without a controlled wait limit, B may continue waiting per the database's default policy.

### 1.1. Why is pessimistic locking used?

**Pessimistic locking** places a lock request in the database when a transaction reads/uses data. It fits cases where:
- Multiple writers frequently contend on the same row;
- A business invariant must be checked inside a short transaction;
- You want to avoid writers detecting conflicts late and re-running the entire business logic;
- You need to ensure one worker processes one job at a time under a locking strategy;
- A brief lock wait is more acceptable than repeated retries.

Do not assume pessimistic locking is better than optimistic locking for every problem. If a user keeps a form open for many minutes, do not hold a DB lock while they type. For simple conditional updates, an atomic UPDATE with a WHERE clause may also be more suitable.

### 1.2. How long is a lock held?

In typical SQL transactions, locks are held until **commit/rollback**, not just until `em.find` returns. Lock timeout limits **how long the transaction tries to acquire the lock**, not **how long the transaction holds the lock after acquiring it**.

~~~text
Wait for lock   = time before B is granted the lock
Hold lock       = time B holds the lock until commit/rollback
Query time      = query execution duration, which can include multiple factors
HTTP time       = full request handling at the application layer
~~~

Transaction B might acquire a lock after 200 ms, then hold it for 30 seconds because the code calls an external service. A 500 ms lock timeout **does not automatically abort transaction B after 500 ms**.

### 1.3. Ensure a valid transaction before considering timeouts

JPA pessimistic locks typically require an **active transaction**. Using pessimistic locking outside an appropriate transaction can cause JPA to throw **`TransactionRequiredException`** before any timeout is even considered.

Example in Spring:

~~~java
@Transactional
public void reserveProduct(Long id, int quantity) {
    // The PESSIMISTIC_WRITE call must happen inside
    // a transaction actually managed by Spring.
}
~~~

Do not call `em.find(..., PESSIMISTIC_WRITE, ...)` in a non-transactional service and attribute every exception to "the lock is currently held."

## 2. Product entity used throughout the lesson

Examples use a minimal `Product`:

~~~java
package com.example.inventory;

import jakarta.persistence.*;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(nullable = false)
    private Long version;

    @Column(nullable = false, unique = true, length = 64)
    private String sku;

    @Column(name = "stock_quantity", nullable = false)
    private int stockQuantity;

    protected Product() {}

    public Product(String sku, int initialStock) {
        this.sku = Objects.requireNonNull(sku);
        if (initialStock < 0) {
            throw new IllegalArgumentException(
                "Stock cannot be negative"
            );
        }
        this.stockQuantity = initialStock;
    }

    public Long getId() { return id; }
    public Long getVersion() { return version; }
    public String getSku() { return sku; }
    public int getStockQuantity() { return stockQuantity; }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Reservation quantity must be positive"
            );
        }
        if (stockQuantity < quantity) {
            throw new IllegalStateException(
                "Insufficient stock"
            );
        }
        stockQuantity -= quantity;
    }
}
~~~

There is **`@Version`** so JPA can support optimistic checks when needed. Yet choosing **`PESSIMISTIC_WRITE`** in a transaction is a database lock request; the two mechanisms are not the same.

### 2.1. Example schema for PostgreSQL

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    version BIGINT NOT NULL,
    sku VARCHAR(64) NOT NULL UNIQUE,
    stock_quantity INTEGER NOT NULL
        CHECK (stock_quantity >= 0)
);
~~~

The DDL is illustrative; INSERT/version initialization must match your actual provider and migrations. The CHECK constraint protects stock state against all SQL writers, yet does not replace atomic reserve control under concurrency.

### 2.2. One Product does not mean only one lock

The database may hold multiple lock types—row locks, key-range/gap locks, table intention locks, advisory locks—depending on the DB and isolation level. JPA only specifies the **requested lock mode**; it does not control every low-level lock primitive of every DBMS.

For example, the corresponding SQL may use `FOR UPDATE` in PostgreSQL but a different locking strategy in SQL Server.

### 2.3. Why choose the reserve method?

This method expresses the business invariant:
- `quantity > 0`;
- `stockQuantity` is sufficient;
- remains non-negative after subtraction.

If two transactions both read `stock=5` before subtracting 4, both may think stock suffices without proper concurrency protection. Pessimistic locking helps serialize reading/writing that row when used correctly; lock timeout governs when the second transaction waits too long.

## 3. Relevant LockModeType values

JPA provides various lock modes; this section focuses on **pessimistic modes**.

| Lock mode | Primary meaning | Notes |
|---|---|---|
| `PESSIMISTIC_READ` | Requests a pessimistic read lock | DB/provider may use a shared lock or stronger strategy |
| `PESSIMISTIC_WRITE` | Requests a pessimistic write lock | Commonly used for read-modify-write of an entity |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock while forcing version increment per JPA semantics | Requires an appropriate versioned entity and impact assessment |
| `OPTIMISTIC` | Version check per optimistic locking | Not equivalent to waiting for a row lock |
| `OPTIMISTIC_FORCE_INCREMENT` | Checks and requests version increment | Not a way to configure pessimistic lock wait timeouts |
| `NONE` | No additional lock mode requested | Does not mean the DB never acquires any locks |

### 3.1. PESSIMISTIC_READ is not always a shared SQL lock

Not every RDBMS supports shared row locks or applies them identically across isolation levels. A JPA provider is allowed to translate `PESSIMISTIC_READ` into an available locking strategy (possibly stronger than expected) when the DB lacks matching support.

Do not deduce exact SQL from the Java enum name. To know real behavior, inspect SQL/DB and run contention tests.

### 3.2. PESSIMISTIC_WRITE is typically used for state that will be modified

~~~java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE
);

product.reserve(2);
~~~

The transaction must wrap **the entire process of acquiring the lock, checking stock, and committing**, rather than splitting lock acquisition into a separate transaction and modifying in another.

### 3.3. PESSIMISTIC_FORCE_INCREMENT is not a "stronger timeout"

~~~java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
~~~

This mode also carries **version increment** semantics. It is not an option for shortening wait times; use it when the aggregate's concurrency strategy truly requires incrementing the version.

### 3.4. Locking can interact with versioned entities

JPA combines version checking with pessimistic locking under specification/provider conditions. Still, do not think adding `PESSIMISTIC_WRITE` replaces the entire `@Version` policy, or that lock timeouts detect optimistic conflicts. These are two distinct problems:
- Optimistic conflict: snapshot/version is no longer valid;
- Pessimistic lock timeout: lock could not be acquired within the limit.

### 3.5. When not to use pessimistic locks

An atomic conditional UPDATE:

~~~sql
UPDATE products
SET stock_quantity = stock_quantity - :quantity,
    version = version + 1
WHERE id = :id
  AND stock_quantity >= :quantity;
~~~

can perform stock deduction in a single SQL statement. Affected rows = 1 means success; 0 may mean the product does not exist or lacks sufficient stock. This is an alternative design that avoids a SELECT round trip + long lock holding, while still obeying DB locks/transactions and requiring a writer/version policy.

Do not assume every inventory problem must use `em.find` with `PESSIMISTIC_WRITE`.

## 4. Standard hint jakarta.persistence.lock.timeout

Standard hint name in Jakarta Persistence:

~~~java
"jakarta.persistence.lock.timeout"
~~~

The value describes **how long to wait to acquire a pessimistic lock**, typically expressed in **milliseconds**.

### 4.1. Positive value: bounded wait request

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout",
    1500
);
~~~

`1500` means **1.5 seconds**, not 1500 seconds. However, actual timing is not guaranteed down to the exact millisecond: drivers, DBs, and how providers translate hints may round, cap, or ignore the suggestion.

### 4.2. Zero: no-wait request

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout",
    0
);
~~~

When supported by the DB/provider, **`0`** typically corresponds to **`NOWAIT`** behavior: if the row holds an incompatible lock, the lock request fails immediately instead of waiting.

`NOWAIT` does not mean "skip the locked row and return another row"—that is **`SKIP LOCKED`** semantics, a different capability that depends on the DB/provider.

### 4.3. Negative values are not portable

Some libraries/providers define special constants for **`WAIT_FOREVER`**, **`SKIP_LOCKED`**, or custom lock modes that may use negative values. **Do not treat arbitrary negative values as part of the portable `jakarta.persistence.lock.timeout` contract.**

If you see examples using `-1` or `-2`:
1. Identify which library/provider convention it belongs to;
2. Check the version, dialect, and official documentation for that API;
3. Do not assume every JPA provider treats `-2` as `SKIP LOCKED`;
4. Run integration tests on the target database.

### 4.4. Choose the right value type

With Map-based properties:

~~~java
Map<String, Object> hints = new HashMap<>();
hints.put("jakarta.persistence.lock.timeout", 750);
~~~

An **`Integer`** is the customary type for milliseconds in JPA hints. With the `@QueryHint` annotation, the value is expressed as a **`String`**, such as `"750"`.

Do not arbitrarily pass `"750s"` or `Duration.ofMillis(750)` to the standard hint unless the provider documents support for those types.

### 4.5. A hint is not a guaranteed command

A provider might:
- Not support timeouts for the current dialect;
- Support `NOWAIT` yet not arbitrary positive wait durations;
- Round to whole seconds;
- Apply it only to the locking SELECT, not all join/follow-on locking cases;
- Ignore unrecognized or unsupported hints;
- Depend on database session-level lock wait configuration.

**`setHint` not throwing an exception** does not prove the DB enforced the timeout. That is why a large part of this lesson covers **empirical support verification**.

### 4.6. Table of values and semantics

| Example value | Caller's intent | What to verify |
|---:|---|---|
| 0 | Do not wait for lock (`NOWAIT`) | Does DB/provider really emit `NOWAIT` or equivalent? |
| 250 | Limit wait to roughly 250 ms | Is it applied or rounded? |
| 1000 | Limit wait to roughly 1 second | Does it map milliseconds properly? |
| 5000 | Limit wait to roughly 5 seconds | Does DB have its own caps/settings? |
| Hint omitted | Provider/DB default | Do not assume it always waits forever |
| Negative value | Not portable without vendor docs | Check specific provider extension |

Do not treat 250 ms as an SLA guarantee for the entire HTTP request. It only targets **a lock-acquisition wait step**.

## 5. Applying timeout to EntityManager.find

This is the most common and readable API when acquiring a pessimistic lock for **one entity by ID**.

### 5.1. Using the find overload with lock mode and properties

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import java.util.Map;

Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 750)
);
~~~

Explanation:
- `Product.class` is the entity type;
- `productId` is the primary key;
- `PESSIMISTIC_WRITE` requests a pessimistic write lock;
- `Map` provides the lock timeout hint;
- The call must reside within an appropriate transaction.

### 5.2. More complete Spring service example

~~~java
package com.example.inventory;

import jakarta.persistence.EntityManager;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceContext;
import java.util.Map;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class InventoryService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void reserve(
            long productId, int quantity) {

        Product product = em.find(
            Product.class,
            productId,
            LockModeType.PESSIMISTIC_WRITE,
            Map.of(
                "jakarta.persistence.lock.timeout",
                750
            )
        );

        if (product == null) {
            throw new IllegalArgumentException(
                "Product not found"
            );
        }

        product.reserve(quantity);
        // Dirty checking + flush/commit handled by JPA/Spring.
    }
}
~~~

In the standard Spring proxy model, the `@Transactional` method must be invoked across a real transaction boundary (not via internal `this.` calls assuming advice ran). The core flow is **lock, check business rules, mutate, and commit in the same transaction**.

### 5.3. Do not perform external I/O while holding locks

Avoid:

~~~java
@Transactional
public void reserveAndNotify(...) {
    Product product = em.find(
        Product.class, id,
        LockModeType.PESSIMISTIC_WRITE,
        Map.of("jakarta.persistence.lock.timeout", 750)
    );

    product.reserve(quantity);

    externalPaymentApi.call(); // May take multiple seconds.
}
~~~

External HTTP calls while a transaction holds locks force other transactions to wait longer. Move external interactions outside the critical section or use outbox/saga/compensation per business requirements.

### 5.4. Null result is not a lock timeout

If `em.find` returns **`null`**, the corresponding entity was not found (per lookup semantics), not evidence of a lock timeout. Lock acquisition failures typically result in exceptions per JPA/driver behavior.

Do not write error handling like:
- `product == null` → "Someone is currently locking the product";
- any `RuntimeException` → "Product not found".

Classify missing resources, lock failures, optimistic conflicts, and database connection errors separately.

## 6. Applying timeout when locking a managed entity via EntityManager.lock

If the entity is **already managed** in the persistence context, you can request a lock explicitly:

~~~java
Product product =
    em.find(Product.class, productId);

em.lock(
    product,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 750)
);
~~~

### 6.1. There is an unlocked read step before locking

Note this sequence:
1. `find` loads `Product` without requesting a pessimistic lock;
2. `lock` subsequently requests the lock.

Between the two steps, another transaction may have modified `Product`; the provider must run appropriate version checks for versioned entities. When the goal is read-modify-write locked from the outset, **`find` with a lock mode** is usually simpler.

### 6.2. Entity must be managed

~~~java
em.lock(
    detachedProduct,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
~~~

on a detached entity violates the `EntityManager.lock` contract for managed entities; JPA may throw `IllegalArgumentException` for a detached entity. To handle detached objects, design proper merging/reloading rather than calling `lock` directly on an unmanaged object.

### 6.3. Do not use em.lock to extend locks across multiple transactions

After a transaction commits/rolls back, DB locks are no longer held as a long-term worker lease. If ownership across multiple transactions is required, use business status/lease expiry in the database and a dedicated protocol rather than JPA lock modes as timed distributed locks.

### 6.4. refresh with a lock mode

`EntityManager` also has `refresh` overloads accepting a lock mode and properties, for example:

~~~java
em.refresh(
    managedProduct,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of("jakarta.persistence.lock.timeout", 750)
);
~~~

`refresh` also carries state-reloading semantics and can overwrite pending in-memory changes. Do not pick `refresh` just to set a timeout if you only want a lock without reloading state.

## 7. Applying lock timeout to JPQL TypedQuery

Not every entity lookup is `em.find` by ID. When selecting a row by a business condition, use **`query.setLockMode(...)`** along with a hint.

### 7.1. Example query selecting Product by SKU

~~~java
TypedQuery<Product> query = em.createQuery(
    """
    select p
    from Product p
    where p.sku = :sku
    """,
    Product.class
);

query.setParameter("sku", "KB-001");
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint("jakarta.persistence.lock.timeout", 1000);

Product product = query.getSingleResult();

product.reserve(2);
~~~

The entire flow runs inside one transaction. Calling **`setLockMode`** must make sense for an entity-returning query; a query selecting only scalars or DTOs does not become an entity locking operation.

### 7.2. Clean configuration sequence

A readable sequence:

~~~java
TypedQuery<Product> query = em.createQuery(
    "select p from Product p where p.sku = :sku",
    Product.class
);

query.setParameter("sku", sku);
query.setLockMode(LockModeType.PESSIMISTIC_WRITE);
query.setHint("jakarta.persistence.lock.timeout", 500);

Product product = query.getSingleResult();
~~~

Hints must be set **before executing the query**. Calling `setHint` after `getSingleResult` does not alter the lock acquisition that already occurred.

### 7.3. Querying multiple entities with pessimistic locking

~~~java
List<Product> products = em.createQuery(
    """
    select p
    from Product p
    where p.id in :ids
    order by p.id
    """,
    Product.class
)
.setParameter("ids", ids)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.setHint("jakarta.persistence.lock.timeout", 1000)
.getResultList();
~~~

In this query, the database may have to lock multiple rows. **Lock timeout does not mean each row gets an independent 1000 ms wait or that the whole statement necessarily finishes in strictly 1000 ms.** How DBs calculate lock waits and timeout precision varies. A query can also incur query timeouts, network delays, disk I/O, or other locks.

Adding **`ORDER BY id`** helps express a consistent business order, yet does not guarantee the engine acquires locks strictly in `ORDER BY` order or eliminate deadlocks. Inspect the actual execution plan and locking strategy.

### 7.4. Distinguishing getSingleResult exceptions and timeouts

With `getSingleResult`:
- No result may throw **`NoResultException`**.
- Multiple results may throw **`NonUniqueResultException`**.
- Failure to acquire lock may throw **`LockTimeoutException`** or **`PessimisticLockException`**, depending on failure scope.
- The query/DB may throw other exceptions; not every error is caused by lock waiting.

Do not catch broadly and return "product not found," as that hides contention.

### 7.5. Queries with JOIN FETCH require caution

~~~java
select o
from PurchaseOrder o
join fetch o.lines
where o.id = :id
~~~

When attaching a lock mode, which rows/associations are locked can differ across providers and databases; some dialects restrict applying `FOR UPDATE` with `JOIN`/`FETCH` and may use **follow-on locking** (locking via additional queries).

When locking multiple relationships, inspect the SQL and DB lock footprint. Do not claim `graph`/`JOIN FETCH` + `setLockMode` always locks the entire entity graph in one portable statement.

### 7.6. Locking queries do not replace data-modification checks

A query selecting `Product` by SKU and acquiring a lock does not verify the user is allowed to reserve that quantity. Authorization rules, tenant scopes, stock validation, and database constraints must be applied independently. If access is tenant-scoped, the locking query must also restrict the tenant appropriately.

## 8. Named queries and Spring Data JPA

### 8.1. @NamedQuery with @QueryHint

JPA lets you declare query hints on named queries:

~~~java
@NamedQuery(
    name = "Product.bySkuForReserve",
    query = """
        select p
        from Product p
        where p.sku = :sku
        """,
    lockMode = LockModeType.PESSIMISTIC_WRITE,
    hints = {
        @QueryHint(
            name = "jakarta.persistence.lock.timeout",
            value = "750"
        )
    }
)
~~~

This illustrative annotation must be placed on valid JPA metadata, such as the `Product` entity. Note:
- In **`@QueryHint`**, `value` is the string `"750"`.
- This is still a **hint**, not a guarantee the provider/DB always enforces 750 ms.
- When invoking the named query, an appropriate transaction must be active.

~~~java
Product product = em.createNamedQuery(
    "Product.bySkuForReserve",
    Product.class
)
.setParameter("sku", sku)
.getSingleResult();
~~~

### 8.2. Spring Data @Lock

Spring Data JPA provides **`@Lock`** to declare the lock mode on a repository query.

~~~java
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select p
        from Product p
        where p.sku = :sku
        """)
    Product lockBySku(@Param("sku") String sku);
}
~~~

This repository query requests a pessimistic lock. However, `@Lock` alone **does not configure a specific wait timeout**.

### 8.3. Spring Data @QueryHints

Combining `@Lock` with `@QueryHints`:

~~~java
import jakarta.persistence.LockModeType;
import jakarta.persistence.QueryHint;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;

@Lock(LockModeType.PESSIMISTIC_WRITE)
@QueryHints(
    value = {
        @QueryHint(
            name = "jakarta.persistence.lock.timeout",
            value = "750"
        )
    }
)
@Query("""
    select p
    from Product p
    where p.id = :id
    """)
Product lockForReserve(@Param("id") Long id);
~~~

Place this inside a properly declared `ProductRepository` interface. **`@QueryHints`** here is the Spring Data JPA annotation, distinct from **`jakarta.persistence.QueryHint`** nested inside it.

### 8.4. Service owning the transaction

~~~java
@Service
public class InventoryRepositoryService {

    private final ProductRepository products;

    public InventoryRepositoryService(
            ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void reserve(Long id, int quantity) {
        Product product = products.lockForReserve(id);

        if (product == null) {
            throw new IllegalArgumentException(
                "Product does not exist"
            );
        }

        product.reserve(quantity);
    }
}
~~~

**`@Lock` does not create a sufficiently long transaction when the service has no transaction**, so transaction boundaries still matter. Repository methods can have different transaction semantics; place business read-modify-write operations inside a controlled transactional service.

### 8.5. @Transactional(timeout) differs from lock timeout

Spring:

~~~java
@Transactional(timeout = 5)
public void performWork() {
    // ...
}
~~~

typically sets a **transaction timeout in seconds** at the transaction manager layer; whereas:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 750);
~~~

is a **lock acquisition timeout hint in milliseconds**.

Do not write:

~~~java
@Transactional(timeout = 750)
~~~

thinking it means 750 ms. It usually means 750 **seconds** for the transaction timeout.

Transaction timeouts also depend on the transaction manager/DB and enforcement behavior; they are not guaranteed to translate into `NOWAIT`/`WAIT` on `SELECT FOR UPDATE`.

### 8.6. Repository save does not automatically inherit a lock mode

~~~java
repository.save(product);
~~~

does not mean JPA automatically takes a `PESSIMISTIC_WRITE` lock using a timeout declared on another query. If business logic requires a lock, call the locking query/operation in the same transaction and then mutate the managed entity.

### 8.7. Different namespaces easily confused

| API | Package or key |
|---|---|
| Jakarta `LockModeType` | `jakarta.persistence.LockModeType` |
| Jakarta `QueryHint` | `jakarta.persistence.QueryHint` |
| JPA hint name | `jakarta.persistence.lock.timeout` |
| Spring Data `@Lock` | `org.springframework.data.jpa.repository.Lock` |
| Spring Data `@QueryHints` | `org.springframework.data.jpa.repository.QueryHints` |
| Spring `@Transactional` | `org.springframework.transaction.annotation.Transactional` |

In legacy Java EE/JPA projects, the corresponding property key is usually **`javax.persistence.lock.timeout`**. Migrating to Jakarta requires aligning dependencies/imports/hints, not changing just one string.

## 9. Lock timeout, query timeout, statement timeout, and transaction timeout

A common design mistake is configuring one timeout and expecting it to bound **every wait inside the request**.

### 9.1. Diagram of timeout layers

~~~text
HTTP client timeout
  |
  +-- API service / @Transactional timeout
        |
        +-- Waiting on connection pool
        |     |
        |     +-- JDBC connection timeout
        |
        +-- Query execution
              |
              +-- Query / statement timeout
              |     |
              |     +-- DB lock acquisition timeout
              |     |
              |     +-- CPU / I/O / plan execution
              |
              +-- Fetch results / network I/O
        |
        +-- Transaction commit / rollback
~~~

They differ in scope, units, error reporting, and enforcement reliability.

### 9.2. Comparison table

| Mechanism | Configuration example | Intended scope | Common unit |
|---|---|---|---|
| JPA lock timeout | `jakarta.persistence.lock.timeout=750` | Waiting to acquire pessimistic lock | ms |
| JPA query timeout | `jakarta.persistence.query.timeout=3000` | Query execution duration | ms |
| Spring transaction timeout | `@Transactional(timeout=5)` | Transaction lifetime per manager | seconds |
| JDBC Statement timeout | `Statement.setQueryTimeout(3)` | Statement execution limit | seconds |
| Database lock wait setting | PostgreSQL `lock_timeout` / SQL Server `LOCK_TIMEOUT` | Lock waiting per DB/session/statement | DB-dependent |
| Connection pool acquisition timeout | Hikari `connectionTimeout=2000` | Waiting to borrow JDBC connection from pool | ms |
| HTTP timeout | API gateway/client configuration | Request/response | Stack-dependent |

These examples are directional, not a guarantee that every platform enforces all mechanisms uniformly.

### 9.3. JPA query timeout

~~~java
query.setHint(
    "jakarta.persistence.query.timeout",
    3000
);
~~~

Query timeout targets total query execution time and may include lock wait time in many DBs/drivers, yet it does not replace a dedicated lock timeout. If a query takes 10 seconds sorting/joining I/O without waiting for any lock, **lock timeout will not help**.

### 9.4. Which timeout "wins"?

Suppose:
- Lock timeout = 1500 ms;
- Query timeout = 1000 ms;
- Transaction timeout = 10 s.

Do not assert "query timeout is guaranteed to always fire before lock timeout." Providers/drivers/DBs vary in granularity, cancellation semantics, and scheduling. Which exception is observed can also depend on which timeout fires first.

To know the behavior, **test on the actual provider + driver + DB + transaction manager combination**.

### 9.5. Connection pool timeout is not lock timeout

If B cannot obtain a JDBC connection because the pool is exhausted, it may never even send SQL to the DB. The error may come from HikariCP or the datasource, not a JPA `LockTimeoutException`.

Simply seeing a request "wait long and time out" is insufficient to conclude row-lock contention.

### 9.6. HTTP-side deadlines do not automatically roll back the database

A client closing a connection after 2 seconds does not necessarily stop the server's DB transaction at that exact moment. You need timeout/cancellation/rollback policies across service/transaction/driver layers and idempotency controls to prevent "client thought it failed, yet server committed."

### 9.7. Do not hold locks while waiting on external APIs

Even if transaction B sets a very short lock timeout, transaction A can hold locks for a long time if it calls external payment/email/HTTP APIs. Optimizing **lock hold duration** usually has a much bigger impact than merely lowering the waiter's timeout.

## 10. Exceptions when failing to acquire a pessimistic lock

Two standard JPA exceptions to distinguish:

- **`jakarta.persistence.LockTimeoutException`**
- **`jakarta.persistence.PessimisticLockException`**

### 10.1. LockTimeoutException

Under JPA semantics, **`LockTimeoutException`** represents a pessimistic lock acquisition failure that only rolls back the corresponding **statement**, without requiring the transaction to be marked for rollback solely due to this exception type.

It is typically used when the provider can determine the error is limited to the statement. However, a specific database may have already put the transaction into an error state; **do not assume catching `LockTimeoutException` makes it safe to continue writing in that transaction**.

### 10.2. PessimisticLockException

**`PessimisticLockException`** pertains to a pessimistic lock failure requiring the transaction to roll back or be marked rollback-only per JPA semantics. When seeing this exception, do not proceed as if the transaction were still healthy.

### 10.3. Differences in rollback scope

| Error type | JPA semantics | Typical safe service action |
|---|---|---|
| `LockTimeoutException` | Does not automatically mark whole transaction rollback-only per spec | Usually roll back unit of work and return retryable error per policy |
| `PessimisticLockException` | Transaction-level rollback/failure | Roll back, open new transaction if retrying |
| `OptimisticLockException` | Version conflict, not lock wait | Roll back, reload/resolve snapshot |
| `QueryTimeoutException` | Query exceeded limit, not necessarily due to locks | Check cause/transaction/DB, roll back appropriately |
| `TransactionRequiredException` | No transaction for lock operation | Fix transaction boundary |
| `NoResultException` | Query found no matching row | Do not misreport as lock timeout |

### 10.4. PostgreSQL can render the transaction unusable

In PostgreSQL, a statement error caused by lock wait timeout/`NOWAIT` typically puts the current transaction into an **aborted** state until rollback (unless savepoints/recovery are specifically designed).

Thus, even if a framework translates the error into `LockTimeoutException`, the service should **roll back the current transaction** rather than optimistically executing further SQL statements.

### 10.5. Bounded error handling code

In Spring, a clean approach is letting the exception escape the `@Transactional` method and roll back:

~~~java
@Transactional
public void reserve(Long productId, int quantity) {
    Product product = em.find(
        Product.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE,
        Map.of("jakarta.persistence.lock.timeout", 500)
    );

    if (product == null) {
        throw new ProductNotFoundException(productId);
    }

    product.reserve(quantity);
}
~~~

**`ProductNotFoundException`** is an illustrative application exception. A controller advice or application boundary outside the transaction can map `LockTimeoutException`/`PessimisticLockException` (or appropriate Spring-translated exceptions) to a **retry later** response without masking other failures.

### 10.6. Do not retry immediately inside the failed transaction

Wrong:

~~~java
try {
    Product product = em.find(
        Product.class, id,
        LockModeType.PESSIMISTIC_WRITE,
        hints
    );
} catch (LockTimeoutException ex) {
    // Retry em.find immediately on the same transaction?
}
~~~

The transaction may have already been marked aborted by the DB, or not properly rolled back. Proper retrying needs:
1. Classify the error;
2. Roll back the failed transaction;
3. Create a new transaction if policy allows;
4. Cap attempts and apply backoff;
5. Ensure the operation is idempotent or guarded by a request ID against duplicate processing.

### 10.7. Appropriate HTTP responses

- **409 Conflict**: may fit resource/state conflicts per API contract.
- **423 Locked**: may be chosen by an API in some cases, though not a JPA-mandated code and carries specific HTTP semantics.
- **503 Service Unavailable** with a retry hint: may fit temporary contention/system load per policy.
- **504 Gateway Timeout**: carries upstream gateway timeout semantics; should not be returned by default just for a DB lock timeout.

Do not map every `LockTimeoutException` to a generic 404 or 500; likewise, do not promise an exact retry time without basis. Status choice depends on the API contract and error nature.

## 11. When must support be verified?

Configuring:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 750);
~~~

only proves **the application passed a request to the JPA provider**, not that the database will stop waiting at exactly 750 ms.

### 11.1. Chain of layers involved

~~~text
Application
  setHint(lock.timeout=750)
         |
         v
JPA provider (Hibernate/EclipseLink/...)
  recognizes hint?
  translates to dialect?
         |
         v
JDBC driver
  supports SQL/call/timeout API?
         |
         v
Database dialect + version
  NOWAIT / WAIT n / lock_timeout?
         |
         v
Actual transaction
  is row locked by another session?
  actual wait duration and exception?
~~~

If one layer lacks support, the desired timeout behavior fails even though the Java code compiles.

### 11.2. Questions to answer

1. Which **Jakarta Persistence** version does the project use?
2. Is the provider Hibernate, EclipseLink, or another implementation? Which version?
3. What JDBC driver version is used?
4. What are the database type, version, and dialect?
5. Are `PESSIMISTIC_READ`, `WRITE`, and `FORCE_INCREMENT` supported on the target DB?
6. Is **`jakarta.persistence.lock.timeout`** recognized by the provider?
7. Does **`0`** translate to `NOWAIT` or equivalent?
8. Do **positive** values enforce bounded waits, or are they ignored/rounded?
9. Does lock timeout apply across `find`, `lock`, and `TypedQuery` on all code paths actually used?
10. Do joins, pagination, inheritance, or secondary locking affect it?
11. On timeout, what exception is thrown/translated by the framework?
12. Is the transaction still usable, or must it roll back immediately per the DB?
13. Are session/DB settings overriding behavior?
14. Are there metrics/SQL logs proving contention and wait duration?

### 11.3. Do not rely solely on metadata APIs

JPA has no simple portable method like `provider.supportsExactLockTimeout(750)` guaranteeing behavior across all databases.

You must combine:
- Checking docs for the provider/dialect in use;
- Enabling SQL logging/driver logging;
- Inspecting emitted SQL and database configuration;
- Running two-connection/two-transaction contention integration tests;
- Verifying exceptions and rollbacks;
- Monitoring the real application in staging/production.

### 11.4. Query.getHints is not proof of database enforcement

If the API returns a Map containing:

~~~text
jakarta.persistence.lock.timeout = 750
~~~

that mainly reflects that the hint was attached to the query. You cannot conclude from it that SQL enforces the timeout properly, especially with providers lacking dialect-specific wait controls.

### 11.5. Behavior can change across upgrades

Upgrading Hibernate, EclipseLink, JDBC drivers, or database versions can change:
- How `0` translates to `NOWAIT`;
- How milliseconds are rounded;
- Use of statement-level vs session-level timeouts;
- Follow-on locking SQL;
- Exception translation;
- `SKIP LOCKED` support;
- Interactions with pagination/joins.

Keep integration tests verifying lock timeouts across upgrades rather than checking only once at project start.

## 12. Specific characteristics of PostgreSQL, SQL Server, Oracle, and MySQL

JPA standardizes API names, yet lock-wait control is executed by the **database dialect**. Below are illustrations of **database-side SQL**, not SQL that JPA is required to emit.

### 12.1. PostgreSQL: SELECT FOR UPDATE NOWAIT

Transaction A acquires a lock:

~~~sql
BEGIN;

SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE;

-- Keep transaction open so another transaction hits contention.
-- End with COMMIT or ROLLBACK after testing.
~~~

Another connection/transaction B tries not waiting:

~~~sql
BEGIN;

SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE NOWAIT;

-- If the row holds an incompatible lock,
-- PostgreSQL may raise lock_not_available.

ROLLBACK;
~~~

This verifies **directly at the database** that `NOWAIT` works. It does not yet prove the JPA provider translates `lock.timeout=0` into `FOR UPDATE NOWAIT`; that step requires inspecting JPA's SQL.

### 12.2. PostgreSQL: lock_timeout at statement/session scope

PostgreSQL has the `lock_timeout` setting, for example:

~~~sql
BEGIN;

SET LOCAL lock_timeout = '750ms';

SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE;

COMMIT;
~~~

**`SET LOCAL`** applies within the current transaction. If a timeout occurs and the statement errors, a PostgreSQL transaction normally enters an aborted state requiring **`ROLLBACK`** instead of proceeding with `COMMIT` as if nothing happened. Thus the SQL above illustrates the success path; on the error branch, roll back.

The benefit of **`SET LOCAL`** over a persistent session setting is avoiding unintended timeout changes leaking to a connection returned to the pool. However, this is a **PostgreSQL-specific mechanism** and cannot be used verbatim on SQL Server or Oracle.

### 12.3. SQL Server: SET LOCK_TIMEOUT

SQL Server supports:

~~~sql
SET LOCK_TIMEOUT 750;
~~~

The number is milliseconds in SQL Server syntax. A transaction can do:

~~~sql
SET LOCK_TIMEOUT 750;

BEGIN TRANSACTION;

SELECT id, sku, stock_quantity
FROM dbo.products WITH (UPDLOCK, ROWLOCK)
WHERE id = 42;

COMMIT TRANSACTION;

SET LOCK_TIMEOUT -1;
~~~

These SQL statements illustrate a success path; on error, roll back properly and restore the session setting. **`-1`** here is a **SQL Server `SET LOCK_TIMEOUT` convention**, not a portable value for **`jakarta.persistence.lock.timeout`**.

**`UPDLOCK`/`ROWLOCK`** are SQL Server table hints, not direct equivalents of JPA `LockModeType` names. `ROWLOCK` is a hint and the database may still choose a different locking strategy in some cases. Do not assume SQL Server emits this exact syntax from every provider.

If the application uses a connection pool and alters session settings itself, ensure cleanup/reset even when exceptions occur. Avoid "leaking" session-level timeouts to subsequent requests.

### 12.4. Oracle: FOR UPDATE NOWAIT/WAIT

In supporting Oracle versions:

~~~sql
SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE NOWAIT;
~~~

Or bounded wait per dialect syntax:

~~~sql
SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE WAIT 5;
~~~

**`WAIT 5`** in that Oracle example is interpreted in **seconds** in that syntax, not 5 milliseconds. A JPA hint of **`5000`** milliseconds may need provider conversion to database units. Confirm conversion and rounding during testing.

### 12.5. MySQL/InnoDB: wait duration and NOWAIT

MySQL/InnoDB has mechanisms like **`innodb_lock_wait_timeout`** (typically in seconds), while `NOWAIT`/`SKIP LOCKED` syntax depends on version and SELECT form.

Directional example:

~~~sql
START TRANSACTION;

SELECT id, sku, stock_quantity
FROM products
WHERE id = 42
FOR UPDATE NOWAIT;

ROLLBACK;
~~~

Do not use this if the DB/version lacks support. Moreover, InnoDB lock wait timeout configuration differs from PostgreSQL `lock_timeout`: units, lock scope, and statement-failure behavior must be verified.

### 12.6. Directional comparison table

| Database | Lock wait mechanism examples | What to verify |
|---|---|---|
| PostgreSQL | `FOR UPDATE NOWAIT`, `SET LOCAL lock_timeout` | Provider translation, transaction aborted after error |
| SQL Server | `SET LOCK_TIMEOUT`, `UPDLOCK`/`READPAST` | Session cleanup, driver, SQL hints, lock escalation |
| Oracle | `FOR UPDATE NOWAIT` / `WAIT n` | Second units, dialect, and query shape |
| MySQL/InnoDB | `NOWAIT` on supporting versions, `innodb_lock_wait_timeout` | Version, engine, granularity, statement failure |
| MariaDB/others | DB-dependent syntax/config | Do not infer from MySQL or JPA API |

**This table is not a guarantee that every JPA provider on these DBs supports the same timeout values.** DB features usable via raw SQL may not be wired to the JPA hint by every provider.

### 12.7. When database-specific fallbacks are needed

If the JPA hint is not applied and bounded waits are mandatory, consider:
- Session/transaction-local lock timeouts;
- Native SQL `FOR UPDATE NOWAIT`/`WAIT`;
- Appropriate JDBC `CallableStatement`/`Statement` timeouts;
- Per-dialect repository implementations;
- An atomic conditional update instead of read-lock-modify;
- Changing the concurrency/queue design.

Any fallback must be **tested properly on the target DB**, preserving transaction boundaries and connection pool lifecycles. Do not carelessly mix conflicting mechanisms in the same transaction.

## 13. SKIP LOCKED is not a normal wait value

**`SKIP LOCKED`** is a special mechanism: instead of waiting on a locked row, the database can **skip that row** and return other unlocked rows.

~~~text
NOWAIT:
    Row A is locked → fail immediately when trying to lock A

WAIT 750ms:
    Row A is locked → bounded wait if supported

SKIP LOCKED:
    Row A is locked → do not take A;
    may take Row B if B matches criteria and is unlocked
~~~

### 13.1. Use case for SKIP LOCKED

A worker queue can pick work **not yet held by another worker**, processing other tasks without waiting on one hot row.

~~~sql
-- PostgreSQL illustration:
SELECT id
FROM jobs
WHERE status = 'READY'
ORDER BY priority DESC, id
FOR UPDATE SKIP LOCKED
LIMIT 10;
~~~

This SQL is dialect-specific. All claim/status-update operations must run inside an appropriate transaction, alongside idempotency, retries, and lease/visibility timeouts for long jobs.

### 13.2. Do not use SKIP LOCKED for operations with wrong semantics

If a user requests debiting **`Account#42`**, skipping `Account#42` because it is locked and operating on another account is a business error.

`SKIP LOCKED` is only suitable when business rules allow **picking an alternative item**. Updating one fixed row needs `NOWAIT`, bounded `WAIT`, or another explicit mechanism.

### 13.3. Hibernate negative values are not portable JPA

Some Hibernate versions support special constants/values to request `SKIP LOCKED` through lock options. Do not treat any negative value such as `-2` as guaranteed by the standard hint across every provider/version/dialect.

If intending to use it:
1. Document the provider/version;
2. Use the official API/constant of that version;
3. Inspect the actual SQL;
4. Test multiple workers claiming jobs concurrently;
5. Verify jobs are neither lost nor double-processed.

### 13.4. SKIP LOCKED does not guarantee fairness

A frequently locked job can be skipped repeatedly. If a queue requires fairness or deadlines, add:
- Priority aging;
- Retries/checkpoints;
- Lease expiry;
- Monitoring of skipped jobs;
- Mechanisms handling jobs at risk of starvation.

Do not assume `SKIP LOCKED` equals a FIFO queue.

## 14. Systematic process to verify support

A practical verification checklist separates **API**, **SQL**, **DB wait**, and **application**.

### 14.1. Step 1 — Record the environment

Example test record:

~~~text
JDK:                   running version
Jakarta Persistence:   API version
JPA provider:          Hibernate/EclipseLink and version
JDBC driver:           name + version
Database:              PostgreSQL/SQL Server/... and version
Database dialect:      dialect used by provider
Connection pool:       Hikari/... + pool size
Transaction manager:   resource-local/JTA/Spring
Lock mode:             PESSIMISTIC_WRITE
Timeout hint:          0 / 750 / unconfigured
Query path:            em.find / em.lock / JPQL / repository
~~~

Without recording these parameters, it is hard to explain why test outcomes change after upgrades.

### 14.2. Step 2 — Verify the row exists

Before creating contention, confirm `Product#42` exists and is committed. If `em.find` returns null due to a wrong ID, the test might "finish fast" without `NOWAIT` actually working.

### 14.3. Step 3 — Two physical DB connections are required

Transaction A must hold the lock while transaction B on **another connection** gets blocked. If both operations share the same EntityManager/connection/transaction, B may access the row locked by itself without creating real contention.

With connection pool size = 1, B may wait to borrow a **connection** rather than wait on the row lock—testing the wrong thing. Have at least two independent physical connections in the test environment.

### 14.4. Step 4 — Transaction A acquires lock and holds

~~~java
EntityManager a = emf.createEntityManager();
a.getTransaction().begin();

Product held = a.find(
    Product.class, id,
    LockModeType.PESSIMISTIC_WRITE
);

// Do not commit/roll back A before B actually tries to lock.
~~~

In a real test, do not share `EntityManager a` across threads; thread A owns its context/transaction and uses coordination signals to hold the lock.

### 14.5. Step 5 — B attempts lock with hint 0

~~~java
EntityManager b = emf.createEntityManager();
b.getTransaction().begin();

long begin = System.nanoTime();

try {
    b.find(
        Product.class, id,
        LockModeType.PESSIMISTIC_WRITE,
        Map.of("jakarta.persistence.lock.timeout", 0)
    );
} finally {
    long elapsedMs =
        TimeUnit.NANOSECONDS.toMillis(
            System.nanoTime() - begin
        );

    System.out.println(
        "elapsedMs=" + elapsedMs
    );

    if (b.getTransaction().isActive()) {
        b.getTransaction().rollback();
    }
    b.close();
}
~~~

This is an **observation scaffold**; it does not yet assert which exception occurs. When hint `0` is supported and the row holds an incompatible lock, B should fail fast under `NOWAIT` semantics. If B waits until A releases the lock and succeeds, suspect the hint was not applied or the test did not create proper contention.

### 14.6. Step 6 — Repeat with a positive duration

~~~java
Map.of(
    "jakarta.persistence.lock.timeout",
    750
)
~~~

Hold A's lock longer than the expected duration, then measure:
- Did B fail due to lock timeout?
- Which boundary is the actual duration close to?
- Did it wait until A committed?
- Did the driver/provider round up to 1 second?
- On timeout, what was the exception type/cause?
- Is transaction B still active in Java yet aborted in the DB?

Do not rely on a single measurement in an overloaded CI environment to claim 1 ms precision.

### 14.7. Step 7 — Run a control case without timeout hint

Run the same query **omitting the hint** to observe default behavior:
- If B waits until A releases the lock, you have a baseline for comparison;
- If B also fails immediately, the DB session may have a default `lock_timeout` or another timeout;
- If B is not blocked, A may not be holding the right lock, B may share the transaction, or the query may miss the same row.

A useful test needs a **control** to avoid false positives.

### 14.8. Step 8 — Inspect SQL and database

Inspect provider SQL logs, JDBC traces, and DB views:
- Is there `SELECT ... FOR UPDATE` or equivalent syntax?
- Is there `NOWAIT`/`WAIT n` or a corresponding session setting?
- Is B waiting on a lock, a connection, or query I/O?
- Do A and B have two distinct DB session IDs?

In PostgreSQL, inspect **`pg_stat_activity`**, **`pg_locks`**, and **`pg_blocking_pids(pid)`** when authorized; in SQL Server, use relevant DMVs and wait types; in Oracle, use dynamic performance views. Never put credentials or sensitive data into logs.

### 14.9. Step 9 — Record actual support findings

Report template:

~~~text
Scenario:      Two concurrent transactions, same Product#42
Lock mode:     PESSIMISTIC_WRITE
Path:          EntityManager.find(...)
Hint:          jakarta.persistence.lock.timeout = 750
Provider/DB:   [versions]
Holder:        Held lock until test released
Waiter:        [exception / acquired after release]
Observed wait: [ms, with tolerance]
SQL evidence:  [NOWAIT / WAIT / session setting / none]
Transaction:   [rolled back / status after failure]
Conclusion:    [supported / ignored / inconclusive]
~~~

If the waiter waits several seconds and succeeds after A releases the lock when `timeout=750` was expected, the reasonable conclusion is **hint operation not proven**; it may have been ignored or mis-mapped. Refine the test before calling it a database bug.

### 14.10. Test every real code path

A provider may support `em.find` differently from JPQL queries with JOIN/FETCH/pagination, or have limits with `PESSIMISTIC_READ` versus `WRITE`. If the application actually uses a repository `@Lock` + `@QueryHints`, test **that exact repository method**, not just a sample `em.find`.

### 14.11. Use findings to decide fallbacks

Conclusions should drive engineering decisions:

| Empirical outcome | Decision |
|---|---|
| `NOWAIT` works properly on target stack | Usable when business rules allow fail-fast |
| Positive wait works near expectations | Use with tolerance, monitoring, and other timeout layers |
| Positive wait ignored, yet `NOWAIT` works | Consider fail-fast or database-specific setting |
| Lock hint completely ignored | Do not base correctness/SLAs on the hint; choose another solution |
| Exception/rollback differs from expected | Design boundary rollback/retry to match DB |
| JOIN/fetch makes locking SQL unavailable | Split ID query, lock root rows, then load graph cleanly |

Do not turn "worked on my laptop" into a production assumption if DB/driver/version or connection pool behavior differs.

## 15. Integration test: two truly competing transactions

To test lock timeouts, you need **one transaction holding a lock** and **another transaction attempting an incompatible lock on the same row**. Do not mock `EntityManager` or use a single `EntityManager` and conclude the database supports `NOWAIT`.

### 15.1. Test prerequisites

- Test `Product` exists, is committed, and has a known ID in the fixture.
- Real database or container matching production type/version.
- Connection pool has at least two concurrently usable connections.
- JPA provider and JDBC driver match the target configuration.
- Two independent `EntityManager`s; never share `EntityManager` across threads.
- Test has timeout guards, a lock-release signal, and `finally` cleanup.
- No external jobs hold the same row or mutate fixtures.
- Record SQL and elapsed time to distinguish real support from coincidence.

### 15.2. Testing NOWAIT with CountDownLatch

JUnit 5 example with resource-local `EntityManager`; this is a relatively complete template—adjust exception types/tolerances to match your actual provider/DB:

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.LockModeType;
import jakarta.persistence.PersistenceException;

import org.junit.jupiter.api.Test;

import java.util.Map;
import java.util.concurrent.*;

import static org.junit.jupiter.api.Assertions.*;

class LockTimeoutIntegrationTest {

    private EntityManagerFactory emf;
    private Long productId;

    @Test
    void nowaitMustNotWaitForHolderToCommit()
            throws Exception {

        ExecutorService executor =
            Executors.newSingleThreadExecutor();

        CountDownLatch lockAcquired =
            new CountDownLatch(1);

        CountDownLatch releaseLock =
            new CountDownLatch(1);

        Future<?> holder = executor.submit(() -> {
            EntityManager a = emf.createEntityManager();

            try {
                a.getTransaction().begin();

                Product row = a.find(
                    Product.class,
                    productId,
                    LockModeType.PESSIMISTIC_WRITE
                );

                if (row == null) {
                    throw new IllegalStateException(
                        "Fixture Product does not exist"
                    );
                }

                lockAcquired.countDown();

                // Do not hold lock forever if waiter fails.
                if (!releaseLock.await(
                        6, TimeUnit.SECONDS)) {
                    throw new IllegalStateException(
                        "Test did not release lock in time"
                    );
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(ex);
            } finally {
                if (a.getTransaction().isActive()) {
                    a.getTransaction().rollback();
                }
                a.close();
            }
        });

        try {
            assertTrue(
                lockAcquired.await(3, TimeUnit.SECONDS),
                "Holder did not acquire lock"
            );

            EntityManager b = emf.createEntityManager();

            try {
                b.getTransaction().begin();

                long started = System.nanoTime();

                assertThrows(
                    PersistenceException.class,
                    () -> b.find(
                        Product.class,
                        productId,
                        LockModeType.PESSIMISTIC_WRITE,
                        Map.of(
                            "jakarta.persistence.lock.timeout",
                            0
                        )
                    )
                );

                long elapsedMs =
                    TimeUnit.NANOSECONDS.toMillis(
                        System.nanoTime() - started
                    );

                // Threshold checks the stack in use,
                // NOT a JPA specification guarantee.
                assertTrue(
                    elapsedMs < 2000,
                    "NOWAIT may not have been applied"
                );
            } finally {
                if (b.getTransaction().isActive()) {
                    b.getTransaction().rollback();
                }
                b.close();
            }
        } finally {
            releaseLock.countDown();

            try {
                holder.get(10, TimeUnit.SECONDS);
            } finally {
                executor.shutdownNow();
            }
        }
    }
}
~~~

`emf` and `productId` must be initialized by fixtures before the test; for instance, do not use Spring `@Transactional` test auto-rollback assuming all DB setup is committed.

**Important point:** this assertion tests **environment capability/behavior**, not a spec mandate that every provider must throw within 2000 ms. If the hint is unsupported, the test should **fail or be marked environment capability unsupported**, rather than relaxing the assertion into a claim that JPA forces `NOWAIT` support.

### 15.3. Why avoid blind Thread.sleep?

A test like:

~~~java
Thread.sleep(1000);
startSecondTransaction();
~~~

does not prove the holder acquired the lock. If thread A stalls due to CI/scheduling/connection pool, B can run first and produce misleading test results.

Using **`CountDownLatch lockAcquired`** signals **only after the lock call completes**, ensuring B starts when A truly holds the lock. A second latch keeps A's transaction open until B finishes measuring.

### 15.4. Why does the holder roll back instead of commit?

The goal of the test is checking **lock wait**, with no need to alter stock. Rolling back A suffices to release the lock. If a test also checks committed data changes, write a separate test with clearer scope.

### 15.5. Why does the test threshold need to be wider than 0?

`NOWAIT` does not mean the entire Java call takes strictly **0 ms**. There is still:
- Network/JDBC overhead;
- SQL parse/execute time;
- JPA provider preparation;
- Thread scheduling;
- Exception construction/translation.

We expect not **waiting until A commits**, not zero elapsed time. Set the threshold reasonably for the test environment without documenting it as a JPA guarantee.

### 15.6. Testing a positive timeout

Replace hint `0` with `750` and have the holder keep the lock longer than that:

~~~java
Map<String, Object> properties = Map.of(
    "jakarta.persistence.lock.timeout", 750
);
~~~

Measure `elapsedMs`, exception, and holder state. Possible observations:

| Observation | Initial interpretation |
|---|---|
| B fails with lock timeout near 750 ms while A still holds lock | Evidence positive timeout works |
| B fails immediately | Provider may round to `NOWAIT` or a DB setting differs |
| B waits until A releases lock and succeeds | Positive hint may be ignored |
| B fails due to connection pool | Not testing lock timeout |
| B fails with query timeout/transaction timeout | Need to separate timeout layers |
| B is not blocked even though A holds lock | May not be same row, no real lock, or DB handles differently |

Do not assert strictly `750 ms`. When a provider only supports whole seconds, variance can be substantial.

### 15.7. Testing unsupported behavior is also valuable

If tests confirm the hint is ignored in the production configuration, that is critical information to decide:
- Using database-native lock timeouts;
- Choosing `NOWAIT` over positive waits;
- Designing conditional updates;
- Shortening the critical section;
- Avoiding promising callers unguaranteed lock-wait deadlines.

Do not hide unsupported behavior by disabling the test and keeping inaccurate API SLAs.

### 15.8. A statement error does not mean the transaction is healthy

After a timeout, a DB like PostgreSQL may abort the transaction. Tests should:
1. Catch the exception;
2. Roll back B;
3. Open `EntityManager` C with a new transaction;
4. Run a simple query;
5. Verify the connection pool did not leak state.

Do not write tests asserting "catch `LockTimeoutException` then continue another UPDATE in B" as a universally safe default.

### 15.9. Repeat with real queries and repositories

Once `em.find` works, test:

~~~java
TypedQuery<Product> q = em.createQuery(
    "select p from Product p where p.id = :id",
    Product.class
);
q.setParameter("id", productId);
q.setLockMode(LockModeType.PESSIMISTIC_WRITE);
q.setHint("jakarta.persistence.lock.timeout", 750);
q.getSingleResult();
~~~

And if production uses Spring Data:

~~~java
repository.lockForReserve(productId);
~~~

in an independent transaction. The goal is verifying **the production code path**, not just an illustrative API.

## 16. Inspecting SQL, locks, and telemetry

### 16.1. Enable bounded SQL logging

In a Hibernate test environment, enable SQL logging via the appropriate logger for your Hibernate version; e.g., Spring Boot:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

Loggers for bind parameters and statistics vary across Hibernate versions; check the corresponding configuration before enabling. Never enable logging of bind values containing personal data or secrets in uncontrolled production environments.

### 16.2. Look for locking statement evidence

With PostgreSQL, you may see SQL like:

~~~sql
SELECT ...
FROM products p
WHERE p.id = ?
FOR UPDATE NOWAIT;
~~~

or an equivalent query. However, providers can emit different SQL. If a statement looks like an unlocked SELECT where `PESSIMISTIC_WRITE` was expected, check:
- Was the entity already managed before the query?
- Is secondary/follow-on locking occurring?
- Was the hint attached to the right query?
- Is a transaction active?
- Does the dialect support locking?

Do not treat the absence of the string `FOR UPDATE` in **one log line** as sole proof that no lock was acquired.

### 16.3. PostgreSQL: inspect waiting sessions

A diagnostic query (requires appropriate privileges):

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    pg_blocking_pids(pid) AS blocking_pids,
    query
FROM pg_stat_activity
WHERE datname = current_database();
~~~

While transaction B waits, `wait_event_type` can show the wait category and `pg_blocking_pids` can identify the blocking session. This distinguishes lock contention from query I/O or waiting for a pooled connection (which does not appear as a DB backend waiting on a lock).

Do not expose SQL query texts containing sensitive data on production dashboards to unauthorized users.

### 16.4. SQL Server and Oracle also have dedicated wait diagnostics

SQL Server has dynamic management views for requests/waits/locks; Oracle has views for sessions, blocking sessions, and waits. Names/columns/privileges vary by version, so use queries suited to the system you operate.

Do not copy a `pg_stat_activity` query into Oracle or SQL Server.

### 16.5. Measure multiple metrics together

| Metric | Meaning |
|---|---|
| Lock acquisition attempts | Number of pessimistic lock requests |
| Lock wait duration | Time spent waiting for locks |
| Lock timeout count | Frequency of failing to acquire locks in time |
| DB deadlock count | Transactions locked in a wait cycle |
| Transaction duration | Total open transaction time, not just wait |
| Connection pool active/waiting | Separates DB locks from pool starvation |
| Query execution time | Overall SQL duration |
| Retry count | Load generated by retries |
| User-facing error rate | Actual business impact |
| Hot row/entity key | Identifies contention points, without logging secrets |

Rising p95 lock wait can indicate traffic concentrating on a few rows, transactions holding locks too long, or DB issues. Do not fix it merely by raising timeouts if the root cause is an oversized critical section.

### 16.6. Observing "success after wait" is also important

Request B might wait 700 ms for a lock and then reserve successfully. Counting only exceptions misses contention latency. Track **wait duration for successful acquisitions** as well, where DB/provider instrumentation permits.

### 16.7. Avoid logging raw sensitive IDs/parameters

In systems with customer financial accounts, raw account numbers, payment tokens, or PII must not go straight into logs. Use correlation IDs and hashed keys/safe tags when analyzing hot keys.

## 17. Architecture for handling timeouts and retries

### 17.1. Timeout is a normal contention outcome

When multiple valid writers contend on one row, a lock acquisition timeout is not necessarily a code bug. Still, the application must define a handling contract:
- The user is prompted to retry, or the request is automatically retried in a controlled way;
- The transaction rolls back safely;
- The request is not double-processed;
- The service does not exhaust the connection pool with excessive retries.

### 17.2. Retry after rollback with a new transaction

~~~text
Try #1:
  begin tx
  lock Product#42 with timeout
  → LockTimeoutException
  rollback tx

Bounded backoff

Try #2:
  begin NEW tx
  lock Product#42
  read CURRENT stock
  apply business rule
  commit
~~~

Do not keep old version/stock from the failed transaction and apply it directly without re-reading when starting the new attempt.

### 17.3. Do not retry infinitely

If 100 requests lock the same row, all time out, and all retry immediately, contention worsens (thundering herd).

Include:
- Max retry limits;
- Randomized backoff/jitter;
- Retry budgets;
- Circuit breakers/load shedding when overloaded;
- Monitoring retry counts per operation;
- Idempotency keys for operations with side effects.

### 17.4. Separate optimistic conflicts from pessimistic contention

| Situation | Typically appropriate response |
|---|---|
| Row locked, fail-fast | Retry after backoff or report busy |
| Lock wait exceeded limit | Roll back and bounded retry if appropriate |
| Optimistic version conflict on stale form | Reload/compare; do not blindly retry identical payload |
| Deadlock victim | Roll back; bounded retry if operation is safe |
| Constraint violation due to bad input | Do not auto-retry |
| Out of database connections | Diagnose pool/DB availability; do not hammer continuously |

### 17.5. Idempotency of reserve

If a request decrements stock by 2 units, the caller times out, and resends the request, row locks alone cannot guarantee decrementing only once. The first request may have committed right before the response was lost.

Designs can use:
- A reservation request ID;
- A `UNIQUE` constraint on the request ID;
- A transaction writing the reservation and updating stock together;
- Returning the stored prior outcome if the request ID was already processed;
- Never automatically retrying external side effects outside the transaction.

**Lock timeout is not an exactly-once processing mechanism.**

### 17.6. Choose timeout values per business goal

No single number fits every task:
- Interactive UIs may prefer fail-fast with a retry prompt;
- Batch jobs may wait longer to reduce retries;
- Hot accounts may need partitioning/queueing designs;
- Admin tasks may tolerate longer lock waits with cancellation/monitoring;
- Job queues may use `SKIP LOCKED` if choosing another item is permitted.

Measure lock wait distributions and align budgets across timeout layers, rather than picking `5000 ms` just because it is easy to remember.

### 17.7. Reducing lock hold duration usually beats raising timeouts

Possible improvements:
1. Never call external APIs inside a lock-holding transaction.
2. Read only data strictly needed before locking when business rules permit.
3. Acquire locks late, yet still before the operation needing protection.
4. Keep transactions small and commit/roll back early.
5. Standardize multi-lock ordering where possible to reduce deadlocks.
6. Minimize the number of rows locked per transaction.
7. Consider atomic SQL updates instead of select-lock-update when appropriate.
8. Consider sharding/partitioning or per-key application serialization when traffic concentrates.

### 17.8. Do not use lock timeout to mask deadlocks

A deadlock is a circular wait across transactions:

~~~text
Tx A holds Product#1, wants Product#2
Tx B holds Product#2, wants Product#1
             → wait cycle
~~~

The database can detect the deadlock and abort one transaction as a victim, often before or independently of your configured timeout. Solutions include consistent lock ordering and short transactions, not just increasing `lock.timeout`.

### 17.9. One transaction can hold multiple locks

When a service locks `Product` and then modifies `Reservation` and `Account`, the locks in the transaction extend beyond one `Product` row. A lock timeout on one `find` call does not automatically impose a unified deadline across all subsequent lock acquisitions on other SQL statements.

For an overall SLA, configure transaction/query/DB settings appropriately and observe the entire execution path.

## 18. Common mistakes when configuring lock timeouts

| Symptom | Common cause | Resolution |
|---|---|---|
| Set `5000` yet still waits very long | Provider/dialect ignores positive hint | Inspect SQL, run two-connection test |
| Set `750` yet times out after 1 second | DB/provider rounds to whole seconds | Verify actual granularity |
| Set `5` thinking it is 5 seconds | JPA `lock.timeout` uses milliseconds | Use `5000` to target 5 s |
| `@Transactional(timeout=500)` assumed to be 500 ms | Spring transaction timeout is usually in seconds | Distinguish timeout layers |
| `setHint` succeeds yet no `NOWAIT` | Hint recorded, not executed | Inspect SQL + real lock contention |
| `LockTimeoutException` missing with hint `0` | Row unlocked or provider ignores hint | Two sessions, same row, `PESSIMISTIC_WRITE` |
| Lock timeout test passes too fast | A didn't lock yet or B shares transaction | Use `CountDownLatch` after A locked |
| Test hangs before SQL | Connection pool has only 1 connection | Set pool size to at least 2 in tests |
| `find` returns `null` | ID does not exist | Check fixture; do not treat `null` as timeout |
| Query throws `NoResultException` | No row matches WHERE | Handle missing data separately from timeout |
| Query throws `TransactionRequiredException` | No transaction for pessimistic lock | Open a real transaction |
| Spring `@Transactional` has no effect | Self-invocation/proxy boundary | Call through proper Spring bean/proxy |
| Locked read holds lock too long | Transaction has external API or heavy work | Shrink critical section |
| B waits even after A called `em.find` | A may not have locked properly or hit another path | Inspect SQL/session/transaction |
| `PESSIMISTIC_READ` doesn't block other READs | Shared/read locks may be compatible | Test WRITE vs WRITE for contention |
| `NOWAIT` confused with `SKIP LOCKED` | Two different semantics | Choose per business meaning |
| `SKIP LOCKED` skips a job forever | Starvation/fairness | Track age, retry/lease |
| `-2` treated as standard JPA | Provider-specific extension | Check API docs and verify dialect |
| SQL Server `LOCK_TIMEOUT` affects next request | Session setting leaked on pooled connection | Reset in `finally` or isolate pool |
| PostgreSQL reports transaction aborted after timeout | Statement error triggered error state | Roll back transaction and open a new one |
| Catch `LockTimeoutException` and keep saving | Transaction/DB may no longer be usable | Roll back, retry in new transaction |
| `QueryTimeoutException` blamed on lock contention | Query slow due to I/O/sort/network | Inspect DB wait events |
| Client times out yet DB commits | HTTP timeout differs from transaction cancel | Idempotency and timeout policy |
| A rolls back yet B still waits | Another transaction or lock is holding it | DB blocking sessions/locks diagnostics |
| Behavior changes after ORM upgrade | Dialect/provider/driver semantics changed | Re-run capability tests |
| `@Lock` on repository ineffective | Different query path or wrong context | Test exact repository method |
| Locking a detached entity | `em.lock` requires managed entity | Load/merge properly |
| Using `@Version` thinking it sets a timeout | Optimistic check differs from pessimistic wait | Use `LockModeType` + hint |
| `PESSIMISTIC_WRITE` causes more deadlocks | Transactions lock in reverse order | Standardize lock order |
| `JOIN FETCH` query produces lock SQL error | DB restricts `FOR UPDATE` with joins | Separate ID/root lock query from fetch |
| Positive lock timeout fails to protect SLA | Query/connection/commit can still be slow | Layer multiple timeouts |
| Wrong tenant's rows locked | Missing tenant/security predicate | Add scope to query |
| Retry decrements stock twice | Non-idempotent operation when response lost | Request ID + unique constraint |
| Large bulk updates cause stalls | Broad lock scope and long transactions | Chunking/atomic SQL/batch redesign |

## 19. Design scenarios: choosing WAIT, NOWAIT, or another technique

### 19.1. Hot inventory during checkout

Customers A and B both buy `Product#42`, `stock=1`. A read-modify-write service can use `PESSIMISTIC_WRITE` in a transaction:

~~~java
@Transactional
public void reserveOne(Long productId) {
    Product p = em.find(
        Product.class,
        productId,
        LockModeType.PESSIMISTIC_WRITE,
        Map.of("jakarta.persistence.lock.timeout", 500)
    );

    if (p == null) {
        throw new ProductNotFoundException(productId);
    }

    p.reserve(1);
}
~~~

When B times out, the API can return a busy status and ask for controlled retries. However, if read-modify-write involves only one row and a simple decrement, an **atomic conditional UPDATE** can save a read/lock round trip while still enforcing `stock >= 0`.

Do not choose pessimistic locking merely because a race exists; compare it with optimistic version checks and atomic DML for your workload.

### 19.2. A job queue with many interchangeable tasks

There are thousands of `READY` jobs and multiple workers. If `Job#1` is locked, another worker is allowed to pick `Job#2`. On databases supporting it, `SKIP LOCKED` can fit better than waiting 500 ms on `Job#1`.

Also add:
- Claim status/lease;
- Transition `READY` → `RUNNING` in a transaction;
- Idempotent processing;
- Worker crash handling;
- Lease expiration retries;
- Starvation monitoring.

**Locks must not be held for the duration of a multi-minute job** if you want high throughput and no long-running transactions. Use leases/states instead of holding DB transactions.

### 19.3. Money transfer between two accounts

When transferring from Account A to B, the transaction may lock two rows. If transaction 1 locks A then B while transaction 2 locks B then A, a deadlock can occur.

Typical solutions to consider:
- Consistent lock acquisition order by account ID;
- Atomic database operations and constraints;
- Short transactions;
- Controlled deadlock retries;
- Idempotency key for the transfer request;
- Synchronized ledger/audit.

Setting `lock.timeout=5000` alone neither eliminates deadlocks nor guarantees money transfers only once.

### 19.4. A long-running profile edit form

A user opens a profile, edits for 10 minutes, and clicks Save. **Do not hold `PESSIMISTIC_WRITE` while the form is open**. Using optimistic locking with `@Version`/ETag and opening a short transaction only at Save time is usually much more appropriate.

Lock timeouts do not help if the application keeps the row locked continuously across a long edit session.

### 19.5. Read-only reports

An endpoint aggregating data without modifying rows normally does not need `PESSIMISTIC_WRITE`. Putting write locks on millions of rows "just to be sure of data" causes severe contention.

Consider transaction isolation/snapshot consistency, DTO projections, or read replicas depending on requirements. Do not turn every SELECT into a locked SELECT just to get recent data.

### 19.6. Admin action requiring fail-fast

One admin is editing a unique configuration; another invokes an action on the same row. If business rules allow rejecting immediately:
- `PESSIMISTIC_WRITE` + `lock.timeout=0` when supported;
- Return "Resource is currently being modified, please try again";
- Do not wait indefinitely in a transaction;
- Emit traces to diagnose hot rows.

When the provider does not support `NOWAIT`, use a DB-specific fallback or an explicit state-management protocol.

### 19.7. Bulk maintenance job

A job runs for hours updating millions of rows. If it holds one huge transaction, OLTP requests can time out even if they configured `lock.timeout` properly.

Consider:
- Checkpointed batch chunking;
- Running off-peak;
- Minimizing lock footprint;
- Standardizing lock order;
- Keyset-based updates;
- Measuring replication lag/WAL/logging;
- Accepting partial success when business rules permit.

Do not treat increasing OLTP service timeouts as the primary fix for an unreasonable maintenance transaction.

### 19.8. Decision table

| Need | Tool to consider | Trade-off |
|---|---|---|
| Fail fast if row is locked | `PESSIMISTIC_WRITE` + timeout `0` | May return errors under contention |
| Wait briefly to avoid retries | Positive timeout if provider supports | No portable exactness |
| Wait per DB default | Omit timeout hint | May wait long; needs monitoring |
| Pick another row in queue | `SKIP LOCKED` on supporting DB | Skips rows; fairness concerns |
| Write only if stock suffices | Atomic conditional UPDATE | No entity bulk domain callbacks |
| Stale user edits | `@Version`/ETag | Requires conflict resolution |
| Lock multiple rows in order | Deterministic lock order + transaction | Deadlocks still possible per DB |
| Long reporting queries | Snapshot isolation/read model | Never lock for writes casually |
| DB lacks JPA timeout support | Native DB settings/separate DAO | Dialect-coupled; needs testing |
| Multi-DB product | Interface + verified implementations | Maintenance cost across dialects |

## 20. Practice exercises

These exercises ask you to **write code, predict behavior, and verify support**. Do not answer merely by quoting a hint name; explain what is **required by the JPA standard** versus what **depends on the provider/database**.

### Exercise 1. Basic configuration

Write `EntityManager.find` looking up `Product` by ID with:
- `LockModeType.PESSIMISTIC_WRITE`;
- `jakarta.persistence.lock.timeout=1000`;
- An active transaction.

Explain whether `1000` is milliseconds or seconds.

### Exercise 2. NOWAIT

Rewrite Exercise 1 with `timeout=0`. When another transaction already holds an incompatible lock on the row:
- What does the caller expect?
- Which exceptions might occur?
- Why can't you claim every provider must fail in strictly 0 ms?

### Exercise 3. No hint

Remove the lock timeout while keeping `PESSIMISTIC_WRITE`. Which layers decide the wait duration? Why shouldn't you conclude "omitting the hint always waits forever"?

### Exercise 4. Timeout units

Given:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 5);
~~~

A developer documents it as "wait 5 seconds." Correct the documentation and show how to request roughly 5 seconds.

### Exercise 5. Negative values

An online snippet uses:

~~~java
query.setHint("jakarta.persistence.lock.timeout", -2);
~~~

Explain why you must not assume this is portable JPA `SKIP LOCKED`, and how to verify it for your provider/version/DB.

### Exercise 6. EntityManager.lock

A `Product` is already managed. Write `em.lock(product, PESSIMISTIC_WRITE, properties)`. What happens if `Product` is actually detached? Compare with `find(Class, id, lockMode, props)`.

### Exercise 7. refresh and lock

Write `em.refresh(managed, PESSIMISTIC_WRITE, properties)`. Explain the risk if the managed entity has unflushed pending changes.

### Exercise 8. JPQL TypedQuery

Write a query selecting `Product` by `sku`, calling `setLockMode(PESSIMISTIC_WRITE)` and `setHint(lock.timeout=750)`, then `getSingleResult`. Name the distinct errors for zero rows, multiple rows, and lock acquisition failure.

### Exercise 9. Spring Data @Lock

Create a repository method finding `Product` by ID/SKU with **`@Lock(PESSIMISTIC_WRITE)`**. Does that annotation alone set a 500 ms wait timeout? If not, add the proper configuration.

### Exercise 10. Spring @QueryHints

Write `@QueryHints` containing **`jakarta.persistence.QueryHint`** `name="jakarta.persistence.lock.timeout"`, `value="750"`. Why is `value` in the annotation a `String` while Map hints typically use `Integer`?

### Exercise 11. Namespace migration

A project migrates from `javax.persistence` to `jakarta.persistence`. List the imports and hint names to update. What can a leftover `"javax.persistence.lock.timeout"` string cause?

### Exercise 12. Lock timeout vs query timeout

A query has no lock contention yet takes 10 seconds to sort. Will a 500 ms lock timeout cut off the query after 500 ms? When should `jakarta.persistence.query.timeout` be considered?

### Exercise 13. Transaction timeout units

Compare:

~~~java
@Transactional(timeout = 5)
~~~

with:

~~~java
query.setHint("jakarta.persistence.lock.timeout", 5000);
~~~

Both express 5 seconds, yet how do their scopes differ? Are they guaranteed to enforce identically?

### Exercise 14. Pool starvation

A test has connection pool size = 1. A holds one connection and a row lock; B tries to execute a query and waits on the pool. Is B actually waiting on a database row lock? Fix the test environment.

### Exercise 15. Two-EntityManager test

Design:
- Transaction A locks `Product#42` and holds;
- Transaction B on another connection tries `timeout=0`;
- Use `CountDownLatch` so B starts after A has definitely acquired the lock;
- Measure elapsed time and exception;
- Roll back both in `finally`.

Why not use the same `EntityManager` or same transaction?

### Exercise 16. Testing positive timeout

A holds the lock for 5 seconds; B requests 750 ms. List possible observed outcomes and how to distinguish:
- Hint enforced;
- Hint ignored;
- Query timeout triggered;
- B waited for a pooled connection;
- Both did not actually contend on the same row.

### Exercise 17. LockTimeoutException and PessimisticLockException

Explain the difference in rollback scope under JPA semantics. Why on PostgreSQL should you still roll back after a lock timeout even if you encounter an exception meaning statement-level rollback?

### Exercise 18. PostgreSQL SET LOCAL

Write SQL inside a transaction using:

~~~sql
SET LOCAL lock_timeout = '750ms';
~~~

followed by `SELECT FOR UPDATE`. Why is `SET LOCAL` preferable to changing persistent session settings on pooled connections? When the statement errors, what must the transaction do?

### Exercise 19. SQL Server LOCK_TIMEOUT

Write SQL Server `SET LOCK_TIMEOUT 750` before a locking read and reset to `-1` after completion. Explain why **`-1`** in `SET LOCK_TIMEOUT` must not be treated as a standard JPA hint value.

### Exercise 20. Oracle WAIT units

In Oracle SQL `FOR UPDATE WAIT 5`, that means five seconds in the illustrated syntax. If the JPA hint = `5000` ms, what must the provider do to translate it? Why might `hint=5` behave unexpectedly?

### Exercise 21. NOWAIT vs SKIP LOCKED

Jobs #1, #2, and #3 are `READY`; #1 is locked. Compare:
- `NOWAIT` when trying to lock #1;
- `WAIT` 750 ms;
- `SKIP LOCKED` when workers may pick other jobs.

Which fits a worker queue? When is `SKIP LOCKED` unsafe?

### Exercise 22. Is PESSIMISTIC_READ compatible with another READ?

Two transactions both request `PESSIMISTIC_READ`. Is transaction B guaranteed to wait on A? Why do reliable timeout tests usually use two `PESSIMISTIC_WRITE` locks on the same row?

### Exercise 23. Limitations of SQL logging

Enable Hibernate SQL logs and inspect the locking query. If `NOWAIT` does not appear, what possibilities must be checked before claiming the provider lacks support? Why is seeing SQL text in one log line insufficient to prove lock scope?

### Exercise 24. Deadlock

A locks `Product#1` then wants `#2`; B locks `#2` then wants `#1`. Draw the wait-for graph and propose:
- Consistent lock ordering;
- Short transactions;
- Bounded deadlock retries;
- Idempotency;
- Monitoring.

Why does simply raising lock timeout not fix the root cause of the wait cycle?

### Exercise 25. HTTP timeout

A client times out after 2 seconds, yet the server transaction commits after 2.5 seconds. If the client resends the reserve request, how does the system avoid decrementing inventory twice?

### Exercise 26. Retry policy

Write retry pseudocode for lock timeouts:
- Max 3 attempts;
- Roll back on each failure;
- New transaction per attempt;
- Backoff with jitter;
- Re-read `Product` stock;
- Do not retry constraint violations or stale HTTP forms verbatim.

### Exercise 27. Overly broad transaction

A service locks `Product#42` and waits 10 seconds for an external payment API. Design a flow shortening lock hold time while keeping reservation/payment state consistent on errors.

### Exercise 28. Handling multiple rows

A query locks 500 Products in one transaction with `timeout=1000`. Is the entire query guaranteed to finish within 1 second? Identify issues around multi-row lock acquisition, SQL execution, driver/DB granularity, and transaction duration.

### Exercise 29. Capability matrix

A product supports PostgreSQL and SQL Server, deploying Hibernate across multiple versions. Build a verification matrix covering:
- Provider/driver/DB versions;
- `find` vs repository `@Lock`;
- `Timeout=0`;
- `Timeout=750`;
- `LockTimeoutException`/`PessimisticLockException`;
- SQL evidence;
- Transaction behavior;
- Conclusion (`supported`/`unsupported`/`inconclusive`).

### Exercise 30. Choosing a solution

Given six workflows:
1. Checkout needing atomic stock decrement;
2. Offline product edit form lasting several minutes;
3. Job queue with thousands of interchangeable items;
4. Admin action needing fail-fast;
5. Batch maintenance updating millions of rows;
6. Money transfer between two Accounts.

Choose among pessimistic locking with timeouts, optimistic `@Version`, atomic conditional SQL, `SKIP LOCKED`, and appropriate transaction/job architectures. Explain trade-offs and testing.

### Exercise 31. Distinguishing timeout layers from logs

Suppose a request timed out; logs show:
- Connection pool pending=20;
- DB recorded no lock waits;
- Query timeout=3000;
- Lock timeout=500.

Explain why the fault may lie in the connection pool rather than lock waits. Propose metrics to collect and how to test each layer independently.

### Exercise 32. Unsupported provider

An integration test shows `timeout=0` and `timeout=750` both wait until the holder commits, while SQL shows `FOR UPDATE` without `NOWAIT` even though the DB supports `NOWAIT`.

Analyze:
- The hint may not be translated to SQL;
- Potential wrong dialect configuration;
- Need to verify provider version;
- Database-native fallbacks;
- How to document limitations clearly in system docs.

Do not advertise timeouts as supported just because `setHint` runs without throwing.

## 21. Quick lookup tables

### 21.1. Important APIs and hints

| Need | API or configuration |
|---|---|
| Request pessimistic read lock | `LockModeType.PESSIMISTIC_READ` |
| Request pessimistic write lock | `LockModeType.PESSIMISTIC_WRITE` |
| Pessimistic lock and force version increment | `LockModeType.PESSIMISTIC_FORCE_INCREMENT` |
| Standard Jakarta hint | `"jakarta.persistence.lock.timeout"` |
| Legacy JPA hint | `"javax.persistence.lock.timeout"` per old API/version |
| Request `NOWAIT` if supported | `lock.timeout = 0` |
| Request waiting roughly 750 ms | `lock.timeout = 750` |
| Find entity by ID with lock | `em.find(Entity.class, id, lockMode, properties)` |
| Lock already-managed entity | `em.lock(managed, lockMode, properties)` |
| Refresh entity and request lock | `em.refresh(managed, lockMode, properties)` |
| Set lock on `TypedQuery` | `query.setLockMode(PESSIMISTIC_WRITE)` |
| Set lock timeout on query | `query.setHint("jakarta.persistence.lock.timeout", 750)` |
| Set query execution timeout | `query.setHint("jakarta.persistence.query.timeout", 3000)` |
| Named JPQL query | `@NamedQuery` with `lockMode`/`hints` when suitable |
| Spring Data lock mode | `@Lock(PESSIMISTIC_WRITE)` |
| Spring Data query hints | `@QueryHints({@QueryHint(name=..., value="750")})` |
| Spring transactional service | `@Transactional` |
| Spring transaction timeout | `@Transactional(timeout=5)` (seconds, per manager) |
| Statement-level lock failure | `LockTimeoutException` |
| Transaction-level pessimistic lock failure | `PessimisticLockException` |
| Version conflict | `OptimisticLockException` |
| No transaction | `TransactionRequiredException` |
| PostgreSQL `NOWAIT` SQL | `SELECT ... FOR UPDATE NOWAIT` |
| PostgreSQL bounded wait SQL | `SET LOCAL lock_timeout = '750ms'` |
| SQL Server lock wait | `SET LOCK_TIMEOUT 750` |
| Oracle bounded wait | `FOR UPDATE WAIT n` |
| Skip locked rows if business allows | `SKIP LOCKED` per DB/provider |
| Proper contention test | 2 `EntityManager`s + 2 physical connections + 2 transactions |
| Synchronize test threads | `CountDownLatch`/Barrier after A has locked |
| PostgreSQL diagnostics | `pg_stat_activity`, `pg_locks`, `pg_blocking_pids` |
| Assessing real support | SQL log + elapsed time + exception + DB wait diagnostics |
| When hint is ignored | Dialect-specific fallback or alternative concurrency design |

### 21.2. Quick timing comparison table

| Value | Layer | Interpretation |
|---|---|---|
| `lock.timeout=0` | JPA | Request no lock waiting if supported |
| `lock.timeout=750` | JPA | Request waiting roughly 750 milliseconds |
| `query.timeout=3000` | JPA | Request query execution limit roughly 3 seconds |
| `@Transactional(timeout=5)` | Spring | 5-second transaction timeout per manager |
| `SET LOCAL lock_timeout='750ms'` | PostgreSQL | Configures lock wait for current transaction |
| `SET LOCK_TIMEOUT 750` | SQL Server | Configures session lock wait; requires cleanup |
| `FOR UPDATE WAIT 5` | Oracle | Wait roughly 5 seconds per dialect syntax |
| `innodb_lock_wait_timeout=5` | MySQL/InnoDB | Setting usually in seconds; check DB version |

**Do not convert values merely by comparing timeout names.** Units, scope, granularity, and cancellation mechanisms differ.

## 22. Pre-deployment checklist for lock timeouts

### 22.1. Business and transactions

1. **Why is pessimistic locking needed?** Could `@Version` or an atomic conditional UPDATE work?
2. **Which resource is locked?** One `Product` row or multiple rows?
3. **Did you choose the right lock mode?** `READ`, `WRITE`, and `FORCE_INCREMENT` have distinct intents.
4. **Is the transaction truly active?** No Spring self-invocation?
5. **How long does the transaction hold the lock?** Any external HTTP calls while holding locks?
6. **Are there multiple locks and deadlock risks?** Is lock ordering consistent?
7. **Are tenant/authorization predicates applied?** Never lock/modify out of scope.
8. **Do DB constraints protect core invariants?** Locks do not replace `CHECK`/`UNIQUE`/`FK`.
9. **If an API request retries, is the operation idempotent?**
10. **Are side effects handled post-commit or via outbox?**

### 22.2. JPA configuration

11. **Using the right hint namespace?** `jakarta` or `javax` per version?
12. **Is the timeout in milliseconds?** `750` means roughly 0.75 seconds.
13. **Is `0` verified for `NOWAIT` semantics?**
14. **Are positive waits supported by provider/dialect?**
15. **Are provider-specific negative values documented as extensions?**
16. **Did you distinguish `SKIP LOCKED` from `NOWAIT`?**
17. **Is the hint set before query execution?**
18. **Did you set `setLockMode(PESSIMISTIC_WRITE)` on the query?** `setHint` alone does not request a lock.
19. **If using `em.lock`, is the entity already managed?**
20. **If using `@QueryHints` in Spring, are imports and `String` values correct?**
21. **If using `@Transactional(timeout)`, do you account for seconds unit and scope?**
22. **Do query timeouts/connection timeouts affect outcomes?**
23. **Do `JOIN FETCH`/pagination make locking SQL provider-specific?**

### 22.3. Verification and operations

24. **Recorded versions of JPA provider, driver, and database?**
25. **Tested on the target DB environment?** Not just mocks/H2.
26. **Does the test use two `EntityManager`s and two physical connections?**
27. **Is the holder guaranteed to have locked before the waiter starts?**
28. **Does the test have latches/cleanup/guards so CI won't hang?**
29. **Tested `timeout=0` and positive timeouts separately?**
30. **Ran an un-hinted control case for comparison?**
31. **Observed SQL `NOWAIT`/`WAIT` or matching DB session settings?**
32. **Measured elapsed time with reasonable tolerance?** Not demanding 1 ms precision.
33. **Distinguished lock waits from connection pool waits?**
34. **Distinguished `LockTimeoutException` and `PessimisticLockException`?**
35. **Handled PostgreSQL aborted transactions or matching DB error states?**
36. **After timeout, rolled back and used a new transaction?**
37. **Configured retry caps, backoff, jitter, and retry budgets?**
38. **Avoided leaking modified session settings onto pooled connections?**
39. **Have metrics for lock waits, deadlocks, pool saturation, and long transactions?**
40. **Re-verified after Hibernate/driver/database upgrades?**
41. **If the hint is unsupported, selected a verified fallback?**
42. **Does API documentation distinguish a timeout request from an SLA guarantee?**

### 22.4. Decision diagram

~~~text
Do multiple transactions contend on the data?
                     |
              +------+------+
              |             |
             No            Yes
              |             |
        Don't lock          v
        out of habit   Need to hold row lock across read/modify?
                            |
                  +---------+---------+
                  |                   |
                 No                  Yes
                  |                   |
          @Version / CAS        Use PESSIMISTIC_WRITE
          or appropriate        in a short transaction
          tx strategy                     |
                                          v
                            How should business react
                            if the row is already locked?
                                 |
             +-------------------+-------------------+
             |                   |                   |
         Fail fast         Bounded wait       Pick another item
             |                   |                   |
         timeout=0           timeout>0           SKIP LOCKED
         (if supported)      (if supported)      (DB/provider-specific)
             |                   |                   |
             +-------------------+-------------------+
                                 |
                                 v
                   Test two real transactions
                                 |
                 +---------------+---------------+
                 |                               |
          Provider supports               Unsupported / unclear
                 |                               |
         Monitor latency                 DB-native SQL fallback or
         + exceptions                    change concurrency design
                 |                               |
                 +---------------+---------------+
                                 |
                                 v
                    Rollback/retry/idempotency
                    and monitor in production
~~~

## 23. Summary

**Configuring lock timeout hints** in Jakarta Persistence is primarily done using the hint:

~~~java
"jakarta.persistence.lock.timeout"
~~~

It can be applied via **`EntityManager.find`**, **`EntityManager.lock`**, **`EntityManager.refresh`**, **`TypedQuery.setHint`**, named queries, or via **Spring Data JPA `@Lock` + `@QueryHints`**.

~~~java
Product product = em.find(
    Product.class,
    productId,
    LockModeType.PESSIMISTIC_WRITE,
    Map.of(
        "jakarta.persistence.lock.timeout",
        750
    )
);
~~~

Remember four principles:

1. **Lock timeout is a hint for how long to wait to acquire a pessimistic lock**, normally in milliseconds. `0` targets `NOWAIT`; positive values target bounded waits. It is not synonymous with query/transaction/HTTP timeouts.
2. **There is no absolute portable guarantee of support and precision.** Providers, JDBC drivers, dialects, and databases may cap, round, or ignore the hint. Negative values and `SKIP LOCKED` require checking vendor extensions.
3. **Simply verifying `setHint` code is not enough.** To know real support, run two transactions holding/requesting the same row across two connections, inspect SQL/DB waits, measure elapsed time and exceptions, and verify transaction cleanup.
4. **Timeout handling is part of concurrency design.** Roll back when appropriate, retry with bounds in a new transaction, protect idempotency, and shorten lock hold time. When the hint is unsupported, use a tested database-native fallback or a different design instead of assuming the configuration worked.

Short diagram:

~~~text
PESSIMISTIC_WRITE + lock.timeout hint
                   |
                   v
             Provider/dialect
                   |
                   v
            JDBC / Database
                   |
         +---------+----------+
         |                    |
    Lock acquired        Lock not acquired
         |                    |
    Logic checks        Timeout/lock exception
    Dirty checking            |
         |                    v
    Commit/rollback     Appropriate rollback
                              |
                              v
                       Bounded retry
                       or clear error

How to prove support:
2 independent DB connections + real lock contention
+ SQL evidence + wait duration + exception classification.
~~~

**Final practical rule:** timeout configuration must be treated as a **request requiring verification in the real environment**, not a guaranteed feature simply because Java code compiles cleanly. Only when real support, transaction bounds, and contention responses are clearly understood does pessimistic locking truly serve the correctness and stability of a JPA system.
