# Handling Resource Contention with Tested Pessimistic Locking

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Knowledge Group:** Integrated Practice

When two concurrent requests attempt to reserve the last units of a product, claim the same seat, pick up the same queue job, or edit the same record, the outcome depends on more than a Java `if` check. Both transactions can read the exact same state before either writes. Without database-level synchronization, the system risks **overselling inventory, double-claiming a resource, lost updates, or violating business invariants**.

**Pessimistic locking** is one solution: a transaction requests a database lock on the resource **before performing the contended operation**, causing competing transactions needing a conflicting lock to wait, fail, or skip depending on policy and database support.

In JPA, a familiar declaration is:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    select s from StockItem s
    where s.id = :id
      and s.tenantId = :tenant
    """)
Optional<StockItem> lockStock(
    @Param("id") Long id,
    @Param("tenant") String tenant
);
~~~

Then the application service must operate on that locked entity **inside an active transaction**:

~~~java
@Transactional
public ReservationResult reserve(
        String tenant, Long stockId, int quantity) {

    StockItem stock = repository
        .lockStock(stockId, tenant)
        .orElseThrow(StockNotFoundException::new);

    stock.reserve(quantity);

    return new ReservationResult(
        stock.getId(), stock.getAvailable()
    );
}
~~~

Yet an annotation **does not prove correctness on its own**. This lab builds a complete runnable example, simulates two real concurrent transactions, explains JPA's three lock modes, tests lock blocking and timeouts on PostgreSQL, addresses rollback, deadlocks, tenant isolation, retries, performance, and shows how to choose among pessimistic locking, optimistic locking, and atomic SQL.

## 1. Lab Objectives

Upon completing this lab, you will be able to:

1. Reproduce a read–check–write race condition when two transactions contend for one row.
2. Explain why Java `synchronized` or pre-save checks fail across multiple application instances.
3. Apply **`LockModeType.PESSIMISTIC_WRITE`** in JPA/Spring Data repositories.
4. Place **`@Transactional`** on the use-case service to retain the lock across validation and updates.
5. Distinguish **`PESSIMISTIC_READ`**, **`PESSIMISTIC_WRITE`**, **`PESSIMISTIC_FORCE_INCREMENT`**, and optimistic locking.
6. Understand how database locks interact with `@Version`, flush, commit, and rollback.
7. Write integration tests with **two threads, two physical transactions, and `CountDownLatch`/`Future`** rather than sequential-only checks.
8. Test scenarios where a second request must wait or time out while the row is locked.
9. Handle deadlocks and lock timeouts with bounded retries and idempotency without reusing faulted transactions.
10. Evaluate lock scope, query plans, transaction duration, and alternative strategies.

**Scope note:** Examples use Jakarta Persistence, Spring Data JPA, Spring Boot 3.x, JUnit 5, and PostgreSQL via Testcontainers. SQL/hints involving **NOWAIT**, **SKIP LOCKED**, or **lock_timeout** are explicitly marked as database/provider-specific behaviors rather than portable JPA guarantees.

## 2. Running Example: Selling Low-Inventory Products

Suppose an inventory table holds this row:

| stock_id | tenant_id | sku | available | version |
|---:|---|---|---:|---:|
| 101 | tenant-a | KB-001 | 5 | 0 |

Two customers simultaneously each request **4 units**. Business rules:

- Quantity must be positive.
- Must never sell more than remaining available stock.
- Each successful reservation decrements `available` by exactly `quantity`.
- If a request fails due to insufficient stock, `available` must remain unchanged.
- Users from another tenant must never lock or modify this row.
- If the service creates an Order/Outbox record in the same use case, all writes must commit or roll back atomically.

### 2.1. Bad Interleaving Without Concurrency Control

~~~text
T1                                T2
--------------------------------  --------------------------------
BEGIN                             BEGIN
SELECT available → 5              SELECT available → 5
5 >= 4 ✓                          5 >= 4 ✓
available = 1                     available = 1
UPDATE stock SET available=1      UPDATE stock SET available=1
COMMIT                            COMMIT

System recorded two orders (4 + 4),
yet inventory dropped only from 5 to 1.
~~~

Exact behavior depends on SQL, `@Version`, and isolation level. An entity properly guarded by `@Version` may abort one transaction via optimistic locking instead of producing this corrupt state. This diagram illustrates **the hazard when proper concurrency control is missing**, not a claim that every JPA update suffers lost updates unconditionally.

### 2.2. Expected Timeline with Pessimistic Locking

~~~text
T1                                T2
--------------------------------  --------------------------------
BEGIN                             BEGIN
SELECT ... FOR UPDATE             SELECT ... FOR UPDATE
Acquires row lock ✓               Waits for T1's row lock
Reads available = 5
reserve(4) → 1
UPDATE available = 1
COMMIT → releases lock
                                  Acquires lock, sees available = 1
                                  1 >= 4 ✗
                                  ROLLBACK / writes nothing
                                  Returns INSUFFICIENT_STOCK

Only one request succeeds.
Final available = 1.
~~~

Under PostgreSQL `READ COMMITTED` with a proper locking query, the waiting transaction observes the updated row committed by the lock holder once the lock releases. Always verify under your target database, isolation level, and query strategy; stricter isolation levels may raise a serialization error rather than simply exposing the newly committed row.

### 2.3. Why Sequential Unit Tests Are Insufficient

A test like:

~~~java
service.reserve(101L, 4);
assertThrows(
    InsufficientStockException.class,
    () -> service.reserve(101L, 4)
);
~~~

only verifies domain validation after the first write commits. It **proves nothing** about whether two concurrent transactions serialize via locking; someone could delete the locking annotation and this test would still pass. You need integration tests where one transaction genuinely holds the lock while another contends for it.

## 3. What Pessimistic Locking Is (and Is Not)

### 3.1. Locks Are Managed by the Database

When a transaction requests a row lock, the database server coordinates access across competing transactions regardless of whether they originate from:
- Two threads in one JVM;
- Two processes of the same service;
- Two separate application servers;
- A background job and an HTTP request;
- Completely different services sharing the database.

This stands in sharp contrast to **Java `synchronized`/`ReentrantLock`**, which serialize only threads within a single JVM/lock instance.

### 3.2. Not a Java Object Lock

Two `EntityManager` instances can materialize two distinct `StockItem` Java objects pointing to the same database row. The database row lock—not Java object identity—decides which transaction may execute the locking write.

### 3.3. Lock Lifetime Tracks the Transaction

A row lock acquired inside a transaction is normally held until the transaction finishes (`COMMIT` or `ROLLBACK`), subject to database and lock-mode semantics. **`em.flush()` is not a commit**, and **`em.clear()` does not unlock**.

### 3.4. Ordinary SELECTs May Not Block

Under PostgreSQL MVCC at `READ COMMITTED`, a plain non-locking `SELECT` normally reads the latest committed snapshot even while another transaction holds a row-level `FOR UPDATE` lock. Never think `PESSIMISTIC_WRITE` means "blocks every reader from viewing the row".

Locks coordinate **conflicting operations** such as `UPDATE`/`DELETE` or competing locking reads. The exact conflict matrix depends on the DBMS and lock mode.

### 3.5. Pessimistic Locking Does Not Replace Business Rules

Even after acquiring the lock, the service must still check:

~~~java
if (available < quantity) {
    throw new InsufficientStockException();
}
~~~

Skipping that check and subtracting unconditionally would happily oversell inventory **sequentially**, with zero race condition required. Locks protect the read–check–write window; they do not enforce domain invariants for you.

### 3.6. Never Hold Locks Across Network Calls

A workflow that acquires a row lock and waits seconds on a payment gateway stalls every other buyer touching that row. Normally:
1. Keep the database transaction short to record a reservation;
2. Commit;
3. Call the external payment API;
4. Finalize or compensate via workflow/outbox.

Pessimistic locking solves contention within **a brief DB transaction**, never long-running distributed sagas.

## 4. Related JPA Lock Modes

### 4.1. `PESSIMISTIC_READ`

~~~java
entityManager.find(
    StockItem.class,
    stockId,
    LockModeType.PESSIMISTIC_READ
);
~~~

Intends to acquire a shared/read lock preventing incompatible modifications during a read. Providers and dialects map this differently, sometimes promoting to a stronger lock if the DB lacks matching shared lock semantics.

**Never assume** concurrent `PESSIMISTIC_READ` calls always run in parallel or block writers identically across every DBMS.

### 4.2. `PESSIMISTIC_WRITE`

~~~java
entityManager.find(
    StockItem.class,
    stockId,
    LockModeType.PESSIMISTIC_WRITE
);
~~~

Used when reading state that will be modified while guarding against concurrent writers. On PostgreSQL/Hibernate, this commonly maps to SQL **`FOR UPDATE`**, though generated SQL still depends on dialect, joins, and provider version.

### 4.3. `PESSIMISTIC_FORCE_INCREMENT`

~~~java
entityManager.lock(
    stock,
    LockModeType.PESSIMISTIC_FORCE_INCREMENT
);
~~~

Requests a pessimistic lock combined with incrementing a **versioned entity's** version per JPA semantics. Useful when signaling a logical aggregate change to optimistic readers even if no ordinary field changed, at the cost of extra writes and contention. It is not the default choice for standard stock reservations.

### 4.4. Do Not Confuse with `OPTIMISTIC` / `OPTIMISTIC_FORCE_INCREMENT`

~~~java
entityManager.lock(stock, LockModeType.OPTIMISTIC);
~~~

Optimistic locking checks versions rather than locking rows before modifying. `OPTIMISTIC_FORCE_INCREMENT` bumps versions under optimistic semantics—it does not acquire a `PESSIMISTIC_WRITE` row lock.

### 4.5. Comparison Table

| Lock mode | Intent | Key Considerations |
|---|---|---|
| `NONE` | No explicit lock requested | Normal DB isolation/write locks still apply |
| `OPTIMISTIC` | Verify version | Does not lock row upfront |
| `OPTIMISTIC_FORCE_INCREMENT` | Verify and bump version | May issue an extra UPDATE |
| `PESSIMISTIC_READ` | Shared read consistency per DB capability | Shared lock mapping varies by dialect |
| `PESSIMISTIC_WRITE` | Serialize contended read–modify cycles | Amplifies contention if transactions run long |
| `PESSIMISTIC_FORCE_INCREMENT` | Pessimistic lock plus version bump | Requires versioned entity; extra write overhead |

### 4.6. Where Can `LockModeType` Be Applied?

Common JPA entry points:

~~~java
em.find(StockItem.class, id, LockModeType.PESSIMISTIC_WRITE);

em.lock(managedStock, LockModeType.PESSIMISTIC_WRITE);

em.createQuery(
    "select s from StockItem s where s.id = :id",
    StockItem.class
)
.setParameter("id", id)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getSingleResult();
~~~

In Spring Data JPA, annotate repository query methods with **`@Lock`**. All of these express locking intent, though you should verify query shape, generated SQL, and actual transaction boundaries.

## 5. Practice Code Layout

Illustrative module layout:

~~~text
src/main/java/com/example/locking/
  LockingDemoApplication.java
  domain/
    StockItem.java
    InsufficientStockException.java
    StockNotFoundException.java
  repository/
    StockRepository.java
  application/
    StockReservationService.java
    ReservationResult.java

src/test/java/com/example/locking/
  StockReservationIntegrationTest.java
  LockBlockingIntegrationTest.java
  LockTimeoutIntegrationTest.java
  TwoRowDeadlockIntegrationTest.java

src/test/resources/
  application-test.yml
~~~

Small projects can combine tests in one class, provided each test isolates its transaction boundaries cleanly so state never leaks across tests.

This code uses the **`jakarta`** namespace rather than legacy **`javax.persistence`**. Java records require a supporting JDK (such as Java 17). If targeting Spring Boot 2 / older JPA, align dependencies and imports to your stack without mixing namespaces.

## 6. Defining `StockItem` and Domain Invariants

### 6.1. Entity

~~~java
package com.example.locking.domain;

import jakarta.persistence.*;

@Entity
@Table(
    name = "stock_items",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_stock_tenant_sku",
        columnNames = {"tenant_id", "sku"}
    )
)
public class StockItem {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Version
    private Long version;

    @Column(
        name = "tenant_id",
        nullable = false,
        updatable = false,
        length = 64
    )
    private String tenantId;

    @Column(nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int available;

    protected StockItem() {
    }

    public StockItem(
            String tenantId,
            String sku,
            int available) {

        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId");
        }
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("sku");
        }
        if (available < 0) {
            throw new IllegalArgumentException("available");
        }

        this.tenantId = tenantId;
        this.sku = sku;
        this.available = available;
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        if (available < quantity) {
            throw new InsufficientStockException();
        }

        available -= quantity;
    }

    public void replenish(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("quantity");
        }
        available = Math.addExact(available, quantity);
    }

    public Long getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getTenantId() {
        return tenantId;
    }

    public String getSku() {
        return sku;
    }

    public int getAvailable() {
        return available;
    }
}
~~~

Domain exception:

~~~java
package com.example.locking.domain;

public class InsufficientStockException
        extends RuntimeException {

    public InsufficientStockException() {
        super("INSUFFICIENT_STOCK");
    }
}
~~~

Exception when the row is absent within the tenant scope:

~~~java
package com.example.locking.domain;

public class StockNotFoundException
        extends RuntimeException {

    public StockNotFoundException() {
        super("STOCK_NOT_FOUND");
    }
}
~~~

### 6.2. Why Use Primitive `int` for `available`?

In this example, unit inventory is a non-negative integer stored in a NOT NULL column. Real systems should evaluate:
- Can quantities be fractional? Use unit conversions or `BigDecimal` per domain rules.
- Could max quantity exceed `int`?
- Should reserved/available/onHand live in separate columns or ledger tables?
- Are negative adjustments allowed in special backorder workflows?
- Are there multiple warehouses and multiple stock rows per SKU?

Never change domain types because of locking mechanics; locking protects the already properly modeled invariant.

### 6.3. `@Version` Adds Defense in Depth

Even though this lab focuses on `PESSIMISTIC_WRITE`, retaining `@Version` helps:
- Protect other write paths using optimistic locking;
- Catch stale writes if another writer skips the use-case lock;
- Support multi-strategy concurrency testing;
- Keep the entity's versioning contract explicit.

Note that **native SQL UPDATEs** or external writers bypassing JPA do not bump version unless coded explicitly; align all writers under one versioning contract.

### 6.4. Domain Rules Are Still Checked Inside the Transaction

Once the row is locked, the service calls `reserve`. If `quantity=4` while `available=1`, `reserve` throws `InsufficientStockException`, the transaction rolls back, and zero inventory is deducted.

## 7. DDL and Database Transaction Scope

Illustrative PostgreSQL schema:

~~~sql
CREATE SEQUENCE stock_items_seq
    START WITH 1
    INCREMENT BY 50;

CREATE TABLE stock_items (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    tenant_id VARCHAR(64) NOT NULL,
    sku VARCHAR(64) NOT NULL,
    available INTEGER NOT NULL,
    CONSTRAINT uk_stock_tenant_sku
        UNIQUE (tenant_id, sku),
    CONSTRAINT ck_stock_available_nonnegative
        CHECK (available >= 0)
);

CREATE INDEX idx_stock_tenant_sku
    ON stock_items(tenant_id, sku);
~~~

**This DDL is illustrative** and should not collide with Hibernate auto-DDL unless sequence generators align. Using `@GeneratedValue(strategy=SEQUENCE)` without naming a custom generator leaves the exact sequence name and allocation size **provider/config-dependent**. In production, declare `@SequenceGenerator` explicitly aligned with migrations, or align DDL to the mapping. Our Testcontainers setup below uses Hibernate `create-drop` to avoid mismatches on sequence naming.

In practice:
- Locking by primary key `id` leverages the existing PK index;
- Locking by `tenantId + sku` uses the unique index to pinpoint the exact row;
- Avoid locking queries lacking indexes, as wide scans lock unrelated rows and inflate contention;
- Add `CHECK (available >= 0)` so the DB rejects negative stock from any path—while remembering `CHECK` **does not replace concurrency control**.

### 7.1. Why Can't a Database CHECK Replace Locking?

When two transactions both read `available=5` and write `available=1`, the final row value `1` satisfies `>= 0`, so the CHECK constraint misses that 8 units were sold in total. Locks, `@Version`, or atomic conditional updates are still essential to guard read–check–write races.

### 7.2. Never Omit Tenant Scope

A query like:

~~~sql
SELECT * FROM stock_items WHERE id = 101 FOR UPDATE;
~~~

locks another tenant's row if an attacker supplies arbitrary IDs. The service must authorize access and query by **both `id` and `tenantId`** (or rely on verified database row-level security).

### 7.3. Transaction Isolation

This lab assumes PostgreSQL **`READ COMMITTED`** (or controlled isolation) when illustrating post-wait visibility. Never assume `REPEATABLE READ` or `SERIALIZABLE` follows the exact same timeline: serialization failures may abort waiting writers instead of letting them read freshly committed rows, requiring rollback/retry handling.

## 8. Repository: Placing `@Lock` Correctly

### 8.1. Spring Data JPA Repository

~~~java
package com.example.locking.repository;

import com.example.locking.domain.StockItem;
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface StockRepository
        extends JpaRepository<StockItem, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("""
        select s
        from StockItem s
        where s.id = :id
          and s.tenantId = :tenant
        """)
    Optional<StockItem> lockByIdAndTenant(
        @Param("id") Long id,
        @Param("tenant") String tenant
    );

    @Query("""
        select s
        from StockItem s
        where s.id = :id
          and s.tenantId = :tenant
        """)
    Optional<StockItem> findByIdAndTenant(
        @Param("id") Long id,
        @Param("tenant") String tenant
    );
}
~~~

Usage guidelines:
- Use **`lockByIdAndTenant`** when serializing read–modify–write workflows.
- Use **`findByIdAndTenant`** for plain reads; never take a `PESSIMISTIC_WRITE` lock just to display inventory on screen.
- `save` comes from `JpaRepository` for initial persistence; for entities managed by a locking query, **dirty checking** syncs `available` automatically at flush/commit.

### 8.2. `@Lock` Does Not Create a Use-Case Transaction by Itself

Calling a locking repository method **outside an active transaction** either throws `TransactionRequiredException` or opens a tiny repository-only transaction that releases the lock before the service even mutates the entity. Both break safety.

**Right:** annotate the orchestrating service method with `@Transactional`, run the locking repository call, validate invariants, mutate the managed entity, and let the service transaction commit all writes.

### 8.3. `EntityManager.setLockMode`

Without repository annotations:

~~~java
StockItem stock = em.createQuery(
    """
    select s from StockItem s
    where s.id = :id
      and s.tenantId = :tenant
    """,
    StockItem.class
)
.setParameter("id", id)
.setParameter("tenant", tenantId)
.setLockMode(LockModeType.PESSIMISTIC_WRITE)
.getSingleResult();
~~~

Advantage: lock mode attaches directly to the query. Handle `NoResultException` per contract and keep the transaction boundary at the application service layer.

### 8.4. Locking After Already Loading an Entity

~~~java
StockItem stock = em.find(StockItem.class, stockId);
em.lock(stock, LockModeType.PESSIMISTIC_WRITE);
stock.reserve(quantity);
~~~

Valid on a managed entity in certain flows, yet if you inspected fields before acquiring the lock, check whether **data remained valid up to lock acquisition** alongside provider refresh/version semantics. For sensitive workflows, **locking reads upfront** are far easier to reason about; if locking afterward, refresh and recheck state under the lock.

### 8.5. Query Locks Across Joins

A JPQL query combining `JOIN FETCH` across multiple associations with `PESSIMISTIC_WRITE` can lock overly broad tables or force provider follow-on locking; some DBMSs disallow `FOR UPDATE` on certain joins or aggregates altogether. Keep the locking query narrowly focused on PK/unique keys and load extra associations separately under control.

### 8.6. Method Names Guarantee Nothing

Naming a method `findForUpdate` acquires zero locks without `@Lock`, `setLockMode`, or native `FOR UPDATE`. Verify generated SQL and enforce behavior with **concurrent integration tests** so refactoring never silently drops the lock.

## 9. Application Service: Transaction Wrapping Authorization, Locking, Validation, and Writes

### 9.1. Result DTO

~~~java
package com.example.locking.application;

public record ReservationResult(
    Long stockId,
    int remaining
) {}
~~~

### 9.2. `StockReservationService`

~~~java
package com.example.locking.application;

import com.example.locking.domain.*;
import com.example.locking.repository.StockRepository;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class StockReservationService {

    private final StockRepository repository;

    public StockReservationService(
            StockRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public ReservationResult reserve(
            String authorizedTenant,
            Long stockId,
            int quantity) {

        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "quantity must be positive"
            );
        }

        StockItem stock = repository
            .lockByIdAndTenant(stockId, authorizedTenant)
            .orElseThrow(StockNotFoundException::new);

        stock.reserve(quantity);

        // Managed StockItem: JPA dirty checking issues
        // UPDATE on flush/commit.
        return new ReservationResult(
            stock.getId(),
            stock.getAvailable()
        );
    }
}
~~~

**`authorizedTenant`** here comes from a trusted authentication/authorization layer. In HTTP production APIs, never blindly trust a client-supplied `tenantId`; resolve tenancy from a trusted `TenantContext` or authenticated principal.

### 9.3. Why Put `@Transactional` on the Service Rather Than Only the Repository?

If only the repository `SELECT ... FOR UPDATE` sits inside a short transaction, the lock releases immediately before `stock.reserve` runs. The entire sequence:
1. Acquire lock;
2. Check available stock;
3. Deduct quantity;
4. Persist related writes if any;
5. Commit;

must execute within one business unit of work.

### 9.4. What About Creating an Order or Outbox Record?

Extend the service method:

~~~java
@Transactional
public OrderReceipt placeOrder(PlaceOrderCommand cmd) {
    String tenant = tenantAccess.requireOrderPermission();

    StockItem stock = repository
        .lockByIdAndTenant(cmd.stockId(), tenant)
        .orElseThrow(StockNotFoundException::new);

    stock.reserve(cmd.quantity());

    Order order = orderRepository.save(
        Order.place(tenant, cmd, clock.instant())
    );

    outboxRepository.save(
        OutboxMessage.fromOrder(order)
    );

    return OrderReceipt.from(order);
}
~~~

While `Order` and `OutboxMessage` are domain skeletons, the **design principle** is concrete: stock deduction + order creation + outbox insertion share **one atomic database transaction**. If the outbox INSERT fails, stock rolls back cleanly. Never invoke external payment gateways or email APIs while holding the row lock.

### 9.5. Mind Commit-Time Exceptions

A Spring `@Transactional` method returns `ReservationResult` right before the transaction proxy flushes and commits. Callers invoking **through the Spring proxy** only observe success once commit finishes; commit failures surface **after the method body exits**. Place error mapping and retry handling outside the transactional boundary.

### 9.6. Never Swallow Exceptions and Return Success

~~~java
@Transactional
public ReservationResult brokenReserve(...) {
    StockItem stock = repository
        .lockByIdAndTenant(...)
        .orElseThrow();

    try {
        stock.reserve(quantity);
    } catch (RuntimeException ex) {
        log.warn("ignored", ex);
    }

    return new ReservationResult(...);
}
~~~

Catch-and-ignore returns a fake success even though zero reservation happened. Propagate the appropriate exception or abort the transaction explicitly per policy.

### 9.7. Never Use `em.clear` Hoping to "Release Locks" Early

Calling `em.flush(); em.clear();` prior to commit leaves database row locks held until the transaction terminates. `clear` only detaches managed Java entities; database lock lifetime never depends on persistence context attachment.

## 10. Setting Up the Integration Test Environment

An in-memory H2 database can differ significantly from PostgreSQL in:
- SQL locking syntax;
- Row-level lock conflicts;
- MVCC snapshot visibility;
- Transaction isolation behavior;
- Lock timeouts and SQLState codes;
- Deadlock detection;
- DDL and index planning.

Because this lab focuses on **real resource contention**, run concurrency tests against **real PostgreSQL via Testcontainers** rather than relying solely on mocks or H2.

### 10.1. Required Dependencies

For Maven/Gradle, include:
- Spring Boot Starter Data JPA;
- Spring Boot Starter Validation if APIs validate DTOs;
- PostgreSQL JDBC driver;
- Spring Boot Starter Test (JUnit Jupiter, Spring Test);
- Testcontainers PostgreSQL module;
- Testcontainers JUnit Jupiter integration.

**Version note:** Use compatible Spring Boot and Testcontainers versions managed via your project's BOM/`dependencyManagement` rather than mixing arbitrary versions, and ensure a working Docker/OCI runtime is available.

### 10.2. Testcontainers PostgreSQL Fixture

~~~java
package com.example.locking;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.transaction.PlatformTransactionManager;
import org.springframework.transaction.support.TransactionTemplate;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import java.util.UUID;

@SpringBootTest
@Testcontainers
class StockReservationIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> POSTGRES =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void dataSource(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url", POSTGRES::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username", POSTGRES::getUsername
        );
        registry.add(
            "spring.datasource.password", POSTGRES::getPassword
        );
        registry.add(
            "spring.jpa.hibernate.ddl-auto",
            () -> "create-drop"
        );
    }

    @Autowired
    StockRepository repository;

    @Autowired
    StockReservationService service;

    @Autowired
    PlatformTransactionManager transactionManager;

    private TransactionTemplate tx;
    private Long stockId;

    @BeforeEach
    void setUp() {
        tx = new TransactionTemplate(transactionManager);

        stockId = tx.execute(status ->
            repository.saveAndFlush(
                new StockItem(
                    "tenant-a",
                    "SKU-" + UUID.randomUUID(),
                    5
                )
            ).getId()
        );
    }
}
~~~

This is the **test skeleton**; add the test methods below inside this class alongside JUnit assertions, `java.util.concurrent.*`, and domain/repository imports.

**Never place `@Transactional` on the test method or test class itself** when testing service transaction boundaries. If the test framework wraps the test in an outer rollback-only transaction, worker threads won't see uncommitted setup data or service transactions will be distorted.

### 10.3. Why Seed Fixtures via `TransactionTemplate`?

~~~java
stockId = tx.execute(status ->
    repository.saveAndFlush(
        new StockItem("tenant-a", uniqueSku, 5)
    ).getId()
);
~~~

Once `tx.execute` returns, the fixture row is committed to PostgreSQL so both worker threads see it across **two independent transactions**. An uncommitted fixture would stay invisible or blocked behind the setup transaction's locks.

### 10.4. Don't Mistake `ddl-auto=create-drop` for a Production Setting

Hibernate auto-DDL is convenient for isolated demo tests. Production requires versioned schema migrations; never deploy `create-drop` to real databases. For production-fidelity integration tests, run Flyway/Liquibase migrations without overriding `ddl-auto`.

### 10.5. Run Tests Against an Isolated DB

Concurrency tests deliberately take locks and trigger timeouts. Never run against shared or production databases; isolate fixtures per test with unique keys.

### 10.6. Concurrent Transactions Need Separate Connections

Worker threads run concurrently in independent transactions. Ensure the connection pool has enough connections for:
- The lock holder;
- The lock contender;
- Main-thread setup and verification reads.

With `pool size = 1`, tests wait on connection acquisition rather than true row-level locking, yielding misleading results.

## 11. Integration Test 1: Two Contending Stock Reservations

Goal: two concurrent requests each request 4 units from `available = 5`. Only **one request** may succeed. This proves business correctness under concurrency (though a working `@Version` implementation would pass this test too—tests in Sections 12–13 directly verify blocking lock behavior).

### 11.1. Test Using `ExecutorService` and Two Latches

~~~java
@Test
void concurrentReservationsCannotOversell()
        throws Exception {

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch ready = new CountDownLatch(2);
    CountDownLatch start = new CountDownLatch(1);

    Callable<String> attempt = () -> {
        ready.countDown();

        if (!start.await(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Workers did not start"
            );
        }

        try {
            service.reserve("tenant-a", stockId, 4);
            return "SUCCESS";
        } catch (InsufficientStockException ex) {
            return "SOLD_OUT";
        }
    };

    try {
        Future<String> first = executor.submit(attempt);
        Future<String> second = executor.submit(attempt);

        assertTrue(ready.await(5, TimeUnit.SECONDS));

        start.countDown();

        String a = first.get(10, TimeUnit.SECONDS);
        String b = second.get(10, TimeUnit.SECONDS);

        assertEquals(
            Set.of("SUCCESS", "SOLD_OUT"),
            Set.of(a, b)
        );

        Integer remaining = tx.execute(status ->
            repository.findByIdAndTenant(
                stockId, "tenant-a"
            )
            .orElseThrow()
            .getAvailable()
        );

        assertEquals(1, remaining);
    } finally {
        start.countDown();
        executor.shutdownNow();
    }
}
~~~

Import `java.util.Set`, `java.util.concurrent.*`, and JUnit assertions; repositories and services are autowired in the fixture class.

### 11.2. Why Use `ready` and `start` Latches?

- `ready` confirms both workers are parked right at the starting gate;
- `start.countDown()` releases both simultaneously to maximize contention;
- Eliminates flaky `Thread.sleep(50)` guesswork;
- `Future.get` deadlines prevent tests from hanging forever.

Even when launched together, OS thread scheduling does not guarantee both SQL queries hit PostgreSQL at the exact same nanosecond. This test verifies **final business outcomes**, while the lock-holder and timeout tests next probe locking mechanics directly.

### 11.3. Why Assert One `SUCCESS` and One `SOLD_OUT`?

Starting from `available=5` with two requests of 4:
- First transaction drops `5 → 1` and commits;
- Second acquires the lock afterward, reads `1`, and `reserve(4)` throws `InsufficientStockException`;
- Zero overselling occurs.

If one request failed from a lock timeout instead of sold-out, this assertion fails—requiring separate timeout policies/tests.

### 11.4. Why Never Catch Every `RuntimeException` as `SOLD_OUT`?

Wrong:

~~~java
catch (RuntimeException ex) {
    return "SOLD_OUT";
}
~~~

A `DataAccessException`, broken connection, deadlock, or optimistic conflict is not "out of stock"—catching everything hides real failures. Catch strictly the **domain error** `InsufficientStockException` so technical failures surface via `ExecutionException` and fail the test.

### 11.5. Why Read Back After Futures Complete?

Both Spring service invocations have committed/rolled back by the time `get()` returns. Reading back through `TransactionTemplate` starts a fresh transaction reading real committed DB state rather than stale cached objects.

### 11.6. Anti-Pattern to Avoid: `@Transactional` on the Test

An outer `@Transactional` on the test method keeps the seeded row uncommitted and invisible to worker threads, and distorts main-thread verification reads. Never wrap concurrency tests in an outer rollback-only transaction.

## 12. Integration Test 2: Explicitly Holding a Lock Between Transactions

Goal: verify that while transaction A holds `PESSIMISTIC_WRITE`, transaction B cannot complete its locking reservation until A commits and releases the lock.

### 12.1. Latch Wait Helper with Deadline

~~~java
private static void awaitLatch(
        CountDownLatch latch,
        String description) {

    try {
        if (!latch.await(8, TimeUnit.SECONDS)) {
            throw new IllegalStateException(
                "Timed out waiting for " + description
            );
        }
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        throw new IllegalStateException(
            "Interrupted: " + description, ex
        );
    }
}
~~~

Inside a transaction callback, throwing `RuntimeException` ensures the transaction rolls back if the gate never opens.

### 12.2. Coordinating Two Threads and Two Physical Transactions

~~~java
@Test
void competingLockingReadWaitsForHolder()
        throws Exception {

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    CountDownLatch locked = new CountDownLatch(1);
    CountDownLatch release = new CountDownLatch(1);
    CountDownLatch secondStarted = new CountDownLatch(1);

    Future<?> holder = executor.submit(() -> {
        tx.executeWithoutResult(status -> {
            StockItem stock = repository
                .lockByIdAndTenant(
                    stockId, "tenant-a"
                )
                .orElseThrow();

            locked.countDown();
            awaitLatch(release, "release holder");

            stock.reserve(1);
        });
    });

    try {
        assertTrue(locked.await(5, TimeUnit.SECONDS));

        Future<ReservationResult> competitor =
            executor.submit(() -> {
                secondStarted.countDown();
                return service.reserve(
                    "tenant-a", stockId, 1
                );
            });

        assertTrue(
            secondStarted.await(5, TimeUnit.SECONDS)
        );

        // While holder keeps the row lock,
        // competitor must not finish its reservation.
        assertThrows(
            TimeoutException.class,
            () -> competitor.get(
                200, TimeUnit.MILLISECONDS
            )
        );

        release.countDown();

        holder.get(10, TimeUnit.SECONDS);

        ReservationResult result =
            competitor.get(10, TimeUnit.SECONDS);

        assertEquals(3, result.remaining());

        Integer remaining = tx.execute(status ->
            repository.findByIdAndTenant(
                stockId, "tenant-a"
            ).orElseThrow().getAvailable()
        );

        assertEquals(3, remaining);
    } finally {
        release.countDown();
        executor.shutdownNow();
    }
}
~~~

### 12.3. Why Keep the Holder Inside a Transaction Callback?

`TransactionTemplate` holds one open transaction across the callback:
- The locking repository query acquires the row lock;
- `locked` signals once the lock is held;
- The holder pauses on `release` while the transaction stays active;
- `reserve(1)` runs;
- Callback exit commits and releases the DB lock.

Worker B runs in its own transaction and must wait behind the holder before completing its read–modify–write.

### 12.4. Caveats on the `200ms` Timeout Assertion

Observing that `competitor` didn't finish within 200ms can still be affected by thread startup or pool delays. Treat this as a **complementary check** rather than definitive proof that B blocked specifically on the SQL row lock. The PostgreSQL `lock_timeout` test next provides direct database-level proof of lock contention.

Strengthen lock observability further with:
- Instrumentation hooks right before the locking repository call;
- JDBC proxies or DB wait-event queries;
- Adequate pool sizing;
- Real PostgreSQL fixtures;
- Repeated stress iterations.

Never build synchronization solely out of `Thread.sleep`.

### 12.5. Verifying Final `remaining = 3`

Starting at 5: holder reserves 1 → 4; competitor runs after holder and reserves 1 → 3. If the competitor operated on a stale unguarded snapshot, wrong final totals or silent conflicts would surface.

### 12.6. Preventing Test Hangs When Assertions Fail

Always trigger `release.countDown()` in `finally` so the holder releases its DB lock even if an earlier assertion fails, paired with `executor.shutdownNow()` and bounded `Future.get` deadlines.

## 13. Integration Test 3: Real Lock Timeouts on PostgreSQL

Even stronger than checking "Future hasn't completed yet" is instructing the database to **attempt lock acquisition and abort via timeout** when another transaction holds the row.

### 13.1. PostgreSQL `lock_timeout`

In PostgreSQL, `lock_timeout` caps how long a statement waits for a lock. Set it **`LOCAL`ly inside the transaction** so pooled connections never carry the setting into unrelated transactions.

SQL example:

~~~sql
BEGIN;

SELECT set_config('lock_timeout', '250ms', true);

SELECT *
FROM stock_items
WHERE id = 101
FOR UPDATE;

COMMIT;
~~~

Passing `true` to `set_config` scopes it to the current transaction. If another transaction holds the row beyond 250ms, PostgreSQL throws a lock-unavailable / lock-timeout error; the statement aborts and the transaction must roll back.

**This is PostgreSQL-specific**, not standard JPA. MySQL, SQL Server, and Oracle use distinct lock timeout syntax and semantics.

### 13.2. Test Using the Transaction-Bound `EntityManager`

Inject into the test class:

~~~java
@PersistenceContext
EntityManager em;
~~~

Test method:

~~~java
@Test
void lockAttemptTimesOutWhenRowIsHeld()
        throws Exception {

    ExecutorService executor =
        Executors.newSingleThreadExecutor();

    CountDownLatch holderLocked = new CountDownLatch(1);
    CountDownLatch releaseHolder = new CountDownLatch(1);

    Future<?> holder = executor.submit(() -> {
        tx.executeWithoutResult(status -> {
            repository.lockByIdAndTenant(
                stockId, "tenant-a"
            ).orElseThrow();

            holderLocked.countDown();

            awaitLatch(
                releaseHolder, "release after timeout test"
            );
        });
    });

    try {
        assertTrue(
            holderLocked.await(5, TimeUnit.SECONDS)
        );

        RuntimeException failure = assertThrows(
            RuntimeException.class,
            () -> tx.executeWithoutResult(status -> {

                // PostgreSQL-specific transaction-local setting.
                em.createNativeQuery(
                    """
                    select set_config(
                        'lock_timeout', '250ms', true
                    )
                    """
                ).getSingleResult();

                // Transaction B tries to lock the exact row
                // currently held by Transaction A.
                repository.lockByIdAndTenant(
                    stockId, "tenant-a"
                ).orElseThrow();
            })
        );

        assertNotNull(failure);

    } finally {
        releaseHolder.countDown();
        holder.get(10, TimeUnit.SECONDS);
        executor.shutdownNow();
    }
}
~~~

Add imports for `jakarta.persistence.EntityManager`, `jakarta.persistence.PersistenceContext`, `java.util.concurrent.*`, and JUnit assertions.

### 13.3. Why Run `tx.executeWithoutResult` on the Main Thread?

The background worker holds transaction A's row lock. The main thread starts transaction B via `TransactionTemplate`, sets PostgreSQL's local `lock_timeout` on **transaction B's connection**, and invokes the locking query inside the same transaction.

When timeout hits:
- B's statement fails;
- JPA/Spring wraps the driver exception;
- `TransactionTemplate` rolls back B;
- Holder A holds the lock until `releaseHolder` fires;
- `finally` guarantees clean release.

### 13.4. Why Assert `RuntimeException` in the Basic Example?

Exception wrappers vary across Hibernate and Spring versions:
- JPA `LockTimeoutException`;
- JPA `PessimisticLockException`;
- `org.springframework.dao.CannotAcquireLockException`;
- `org.springframework.dao.PessimisticLockingFailureException`;
- Other wrappers carrying the JDBC driver cause.

To assert **PostgreSQL `SQLSTATE 55P03`** explicitly, unwrap the cause chain to `SQLException` or instrument JDBC. Note that other PostgreSQL lock-not-available scenarios share SQLState codes depending on statement, so combine assertions with an active lock-holder fixture.

**Never accept arbitrary `RuntimeException`s in production code.** This snippet is condensed; stronger tests assert the specific SQLState/exception category and lock-wait state.

### 13.5. Don't Rely on the JPA Lock Timeout Hint as an Absolute Guarantee

JPA defines the hint **`jakarta.persistence.lock.timeout`** in milliseconds:

~~~java
Map<String, Object> hints = Map.of(
    "jakarta.persistence.lock.timeout", 250
);

StockItem stock = em.find(
    StockItem.class,
    stockId,
    LockModeType.PESSIMISTIC_WRITE,
    hints
);
~~~

However, provider/dialect translation varies, and drivers or databases may ignore hints they do not natively support. **Never assume** setting `250` guarantees an exact 250ms timeout everywhere.

When PostgreSQL integration tests need deterministic lock timeouts, `SET LOCAL lock_timeout` binds directly to PostgreSQL behavior while documenting the backend dependency explicitly.

### 13.6. Distinguishing Timeout Types

| Timeout | Where It Fires | What It Bounds |
|---|---|---|
| `lock_timeout` | PostgreSQL | Time a statement waits to acquire a lock |
| `statement_timeout` | PostgreSQL | Total execution duration of a statement |
| Query timeout hint | JPA / provider / driver | Query runtime (support varies) |
| Transaction timeout | Spring / JTA | Overall unit-of-work lifetime per manager |
| Connection acquisition timeout | Connection pool | Waiting for a free pool connection |
| Socket / network timeout | JDBC driver / network | Network I/O operations |

With `pool size = 1`, B waits on the pool timeout rather than the **row lock** and fails for an entirely different reason. Always isolate which timeout fired.

### 13.7. Should You Also Assert Transaction A Commits Cleanly After B Times Out?

Yes—extend the scenario:
1. Holder A calls `reserve(1)`;
2. B times out while A holds the lock;
3. Release A;
4. Assert A commits cleanly;
5. Read `available = 4`;
6. Assert B wrote nothing.

This confirms B's rollback never corrupted A's independent transaction.

## 14. `LockTimeoutException` vs. `PessimisticLockException`

### 14.1. JPA Distinguishes Lock Rollback Scope

Common JPA exceptions:
- **`LockTimeoutException`:** lock acquisition failed with statement-level rollback per provider contract;
- **`PessimisticLockException`:** lock failure triggering transaction-level rollback;
- Generic `PersistenceException` or provider wrappers;
- Spring `DataAccessException` subclasses translated from driver errors.

Never assume **every PostgreSQL `lock_timeout`** arrives unwrapped as `LockTimeoutException`; a failing backend statement frequently aborts the entire DB transaction depending on provider and execution path.

### 14.2. Always Terminate the Transaction After Any Lock Failure

In a Spring service:

~~~java
@Transactional
public ReservationResult reserve(...) {
    return repository.lockByIdAndTenant(...)
        .map(stock -> {
            stock.reserve(quantity);
            return new ReservationResult(
                stock.getId(), stock.getAvailable()
            );
        })
        .orElseThrow(StockNotFoundException::new);
}
~~~

If the locking query throws:
- Let the exception propagate out of the `@Transactional` entrypoint;
- Allow the transaction to roll back completely;
- Never keep writing other entities inside the faulted transaction;
- If retrying, start a **fresh transaction and persistence context**.

### 14.3. Never Report "Out of Stock" for a Lock Timeout

"Out of stock" means stock was read and verified insufficient. "Could not acquire lock" means the system **never checked inventory** due to contention/timeout.

Distinguish error codes cleanly:
- Business: `INSUFFICIENT_STOCK` on failed domain validation;
- Retryable: `STOCK_BUSY` / `LOCK_CONFLICT` on lock timeout;
- `TRANSIENT_TRANSACTION_FAILURE` on deadlocks or serialization failures;
- `GENERIC_FAILURE` for unexpected errors.

Map appropriately to HTTP statuses without leaking SQL, internal tenant IDs, or stack traces.

### 14.4. Never Retry Indefinitely

Lock contention is often transient, yet unlimited retries:
- Trigger synchronized thundering herds;
- Starve connection pools;
- Provoke fresh deadlocks;
- Starve legitimate traffic;
- Block graceful cancellation.

Use **bounded retries**, jittered backoff, and an overall deadline—re-executing the entire **business unit of work** in a fresh transaction rather than retrying a lone JDBC statement.

### 14.5. Errors You Must Never Retry as Lock Timeouts

- Negative quantities;
- Non-existent SKUs;
- Unauthorized tenants;
- Discontinued products;
- Idempotency `UNIQUE` key mismatches;
- FK/schema errors;
- Malformed serialization payloads.

Classifying failures early prevents bad requests from hammering the database with futile retries.

## 15. `NOWAIT`: Failing Fast Instead of Queuing

Some workflows prefer telling the user immediately "item is currently busy" rather than blocking for seconds.

PostgreSQL:

~~~sql
BEGIN;

SELECT id, tenant_id, sku, available
FROM stock_items
WHERE id = :id
FOR UPDATE NOWAIT;

-- If the row is already locked by another transaction,
-- SELECT fails immediately.
COMMIT;
~~~

### 15.1. When to Use `NOWAIT`?

- A user picks a scarce item and the UI wants instant feedback;
- Control-plane operations with tight deadlines;
- Background workers that can defer and retry later;
- Paths where blocking risks exhausting connection pools.

### 15.2. `NOWAIT` Does Not Replace Domain Validation

After acquiring the lock, still check available stock, tenant ownership, and item status. Acquiring `NOWAIT` does not mean inventory suffices.

### 15.3. JPA Portability

Some Hibernate versions/dialects translate a lock timeout hint of `0` into `NOWAIT`, yet this is not universally guaranteed across all JPA providers and databases. When depending on `NOWAIT`, test your exact provider dialect or encapsulate native SQL cleanly in a repository adapter.

### 15.4. Native SQL Still Requires a Transaction

~~~java
em.createNativeQuery(
    """
    SELECT id
    FROM stock_items
    WHERE id = :id
    FOR UPDATE NOWAIT
    """
)
.setParameter("id", id)
.getResultList();
~~~

The row lock holds only for the active transaction; if a repository method commits immediately before the service mutates state, protection disappears.

### 15.5. Missing Rows vs. Locked Rows

An absent row is not a `NOWAIT` conflict. If no row matches the predicate, the query returns an empty list; if a matching row is locked, `NOWAIT` throws immediately. Distinguish both cleanly in business and HTTP mappings.

## 16. `SKIP LOCKED`: Claiming Available Work Instead of Waiting

Another common pattern: multiple workers pull pending tasks from a table without caring which specific row they claim.

PostgreSQL:

~~~sql
SELECT id, status, created_at
FROM background_jobs
WHERE status = 'PENDING'
ORDER BY created_at, id
FOR UPDATE SKIP LOCKED
LIMIT 20;
~~~

Rows currently locked by competing transactions are **skipped** so workers immediately grab unlocked pending rows.

### 16.1. `SKIP LOCKED` Fits Queue-Like Workloads

- Multiple workers claiming pending tasks;
- Tasks are interchangeable for processing;
- No requirement to wait on one specific row;
- Claimed items are marked `CLAIMED`/`PROCESSING` inside the same transaction;
- Leases, timeouts, and reclaim policies recover from worker crashes.

### 16.2. Never Use `SKIP LOCKED` to Fulfill Exact-SKU Orders

A customer buying `StockItem#101` cannot accept getting skipped with empty results reported as "out of stock" or silently swapped to another tenant/SKU. Use blocking locks, `NOWAIT`, or atomic SQL for specific inventory items.

### 16.3. Fairness and Starvation

`SKIP LOCKED` makes zero fairness guarantees. A hot or repeatedly locked row can be skipped indefinitely; job runners need:
- Backoff and retries;
- Stale-lease recovery;
- Pending-age monitoring;
- Priority rules;
- Dead-letter / quarantine queues.

### 16.4. Native Query for Queue Claiming

~~~java
List<Number> ids = em.createNativeQuery(
    """
    select id
    from background_jobs
    where status = 'PENDING'
    order by created_at, id
    for update skip locked
    limit :batchSize
    """
)
.setParameter("batchSize", batchSize)
.getResultList();
~~~

Scalar native query IDs may map to `Number`/`BigInteger`/`Long` depending on driver/provider; convert safely. Update claimed job rows to `CLAIMED` and commit before starting long-running worker processing.

### 16.5. Row Locks Are Not Distributed Leases

Database row locks vanish when the claiming transaction commits. Never hold DB row locks across 10-minute external tasks—commit a lightweight `CLAIMED` state with `lease_until`, and handle crashed workers via lease expiration and idempotent processing.

### 16.6. JPA/Hibernate Hints for `SKIP LOCKED`

Some providers recognize special lock-timeout constants (such as `-2`) as `SKIP LOCKED`, yet those conventions are strictly provider-specific rather than portable Jakarta Persistence contracts. Inspect generated SQL and test against your target database.

## 17. Deadlocks: Two Transactions Locking Resources in Opposite Order

Pessimistic locking prevents lost updates, yet introduces **deadlocks** when transactions acquire multiple row locks in conflicting orders.

### 17.1. Two-Row Deadlock Diagram

~~~text
T1                                  T2
----------------------------------  ----------------------------------
BEGIN                               BEGIN
LOCK Stock#A ✓                      LOCK Stock#B ✓
LOCK Stock#B → waits for T2         LOCK Stock#A → waits for T1

Wait-for graph:
T1 ──waits for B held by──> T2
T2 ──waits for A held by──> T1

Database detects the cycle and aborts one victim transaction.
~~~

PostgreSQL runs deadlock detection after a brief interval and rolls back one victim transaction so the other can proceed once locks release.

### 17.2. Golden Rule: Always Lock in Deterministic Order

When one transaction updates multiple `StockItem` rows, enforce a global lock order across all code paths:
- Ascending primary key;
- Or deterministic `tenantId + stockId`;
- Followed consistently everywhere.

~~~java
List<Long> orderedIds = stockIds.stream()
    .distinct()
    .sorted()
    .toList();

for (Long stockId : orderedIds) {
    StockItem stock = repository
        .lockByIdAndTenant(stockId, tenantId)
        .orElseThrow(StockNotFoundException::new);

    reserveAccordingToRequest(stock);
}
~~~

`reserveAccordingToRequest` maps each `stockId` to its requested quantity. Locking in ascending ID order prevents opposite-order lock cycles, though it **cannot eliminate every possible deadlock** (databases still take index, foreign-key, trigger, or multi-table locks).

### 17.3. Is a Single `IN` Query with `ORDER BY` Enough?

A query like:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    select s
    from StockItem s
    where s.id in :ids
    order by s.id
    """)
List<StockItem> lockAll(
    @Param("ids") List<Long> ids
);
~~~

orders the returned list, yet **result `ORDER BY` does not universally guarantee physical row-lock acquisition order** across every DBMS execution plan. When strict lock ordering is critical, inspect query plans or lock sorted IDs sequentially inside one transaction.

### 17.4. Handling Deadlocks When They Happen

You cannot merely "re-run the SELECT" inside a transaction aborted by the database:
1. Roll back the victim transaction;
2. Discard the faulted persistence context;
3. Back off with jitter outside any transaction;
4. Open a fresh transaction;
5. Reload fresh state;
6. Re-run the whole operation if idempotent and within deadline.

### 17.5. PostgreSQL SQLState Codes

Deadlocks in PostgreSQL report SQLState **`40P01`**, distinct from lock-not-available **`55P03`** and serialization failure **`40001`**. Spring/providers wrap these errors; unwrap SQLState carefully at the infrastructure boundary when classifying retryable failures.

Never leak raw SQLState codes or SQL queries to public API responses.

## 18. Practice: Controlled Deadlock Simulation

A deadlock test requires:
- Two committed rows;
- Two workers, each owning a transaction;
- Worker A locks row A first; Worker B locks row B first;
- A barrier ensuring both hold their first locks simultaneously;
- Both then attempt to lock the other row;
- Database breaks the cycle by aborting one transaction;
- `finally` cleans up threads and connections.

### 18.1. Test Skeleton

~~~java
@Test
void oppositeLockOrderCanDeadlock()
        throws Exception {

    Long stockA = tx.execute(status ->
        repository.saveAndFlush(
            new StockItem(
                "tenant-a",
                "A-" + UUID.randomUUID(),
                10
            )
        ).getId()
    );

    Long stockB = tx.execute(status ->
        repository.saveAndFlush(
            new StockItem(
                "tenant-a",
                "B-" + UUID.randomUUID(),
                10
            )
        ).getId()
    );

    CountDownLatch firstLocksHeld = new CountDownLatch(2);
    CountDownLatch allowSecondLock = new CountDownLatch(1);

    ExecutorService executor =
        Executors.newFixedThreadPool(2);

    Callable<String> first = () -> attemptTwoLocks(
        stockA, stockB,
        firstLocksHeld, allowSecondLock
    );

    Callable<String> second = () -> attemptTwoLocks(
        stockB, stockA,
        firstLocksHeld, allowSecondLock
    );

    try {
        Future<String> fa = executor.submit(first);
        Future<String> fb = executor.submit(second);

        assertTrue(
            firstLocksHeld.await(5, TimeUnit.SECONDS)
        );

        allowSecondLock.countDown();

        String ra = fa.get(15, TimeUnit.SECONDS);
        String rb = fb.get(15, TimeUnit.SECONDS);

        // At least one transaction typically fails with a
        // contention/deadlock error once both hold one row
        // and request the other.
        assertTrue(
            ra.startsWith("ERROR:")
                || rb.startsWith("ERROR:")
        );
    } finally {
        allowSecondLock.countDown();
        executor.shutdownNow();
    }
}
~~~

### 18.2. `attemptTwoLocks` Helper

~~~java
private String attemptTwoLocks(
        Long firstId,
        Long secondId,
        CountDownLatch firstLocksHeld,
        CountDownLatch allowSecondLock) {

    try {
        tx.executeWithoutResult(status -> {
            repository.lockByIdAndTenant(
                firstId, "tenant-a"
            ).orElseThrow();

            firstLocksHeld.countDown();
            awaitLatch(
                allowSecondLock, "second lock gate"
            );

            repository.lockByIdAndTenant(
                secondId, "tenant-a"
            ).orElseThrow();
        });

        return "COMMITTED";
    } catch (RuntimeException ex) {
        return "ERROR:" + ex.getClass().getSimpleName();
    }
}
~~~

**Explanation:** Because both A and B hold their first row before opening `allowSecondLock`, each attempts to lock the row already held by its peer—reproducing the wait-for cycle deterministically without `Thread.sleep`.

**Limitations:** Even on properly configured databases, tests can still trip over lock timeouts, query deadlines, or CI timing. For strict deadlock regression testing, unwrap and assert **`SQLSTATE 40P01`** on the victim; this example focuses on the coordination pattern. Never use this as a throughput benchmark or run it against shared DBs.

### 18.3. Why Avoid Swallowing Errors Inside the Callback?

The helper catches the exception **outside `tx.executeWithoutResult`** only after `TransactionTemplate` has already exited and rolled back—never swallowing errors inside the callback to continue committing partial writes.

### 18.4. Preventing Deadlocks with Sort Policies

Variant:
- Both A and B sort `[stockA, stockB]` by ID;
- Both request the lower ID first;
- One worker immediately blocks waiting on the other's first lock;
- No circular wait cycle can form as in the opposite-order run.

Write dedicated regression tests for lock-sorting utilities if your invariants rely on them.

### 18.5. Never Use Deadlock Detection as a Load-Balancing Mechanism

Deadlock detection is a safety net, not a scheduler. If deadlocks happen frequently, fix lock ordering, lower contention, shorten transactions, or adjust aggregate design instead of cranking retry counts up.

## 19. Rollback After Locking and Mutating a Managed Entity

### 19.1. Flush Is Not Commit

Inside a transaction:

~~~java
StockItem stock = repository
    .lockByIdAndTenant(id, "tenant-a")
    .orElseThrow();

stock.reserve(2);

entityManager.flush();

throw new IllegalStateException("simulate failure");
~~~

When the exception triggers rollback, database `available` reverts to its pre-transaction value even though SQL `UPDATE` ran during `flush()`.

### 19.2. Test Rollback After Flush

~~~java
@Test
void rollbackAfterFlushRestoresStock() {

    Integer before = tx.execute(status ->
        repository.findByIdAndTenant(
            stockId, "tenant-a"
        ).orElseThrow().getAvailable()
    );

    assertThrows(
        IllegalStateException.class,
        () -> tx.executeWithoutResult(status -> {

            StockItem stock = repository
                .lockByIdAndTenant(
                    stockId, "tenant-a"
                )
                .orElseThrow();

            stock.reserve(2);
            em.flush();

            throw new IllegalStateException(
                "force rollback"
            );
        })
    );

    Integer after = tx.execute(status ->
        repository.findByIdAndTenant(
            stockId, "tenant-a"
        ).orElseThrow().getAvailable()
    );

    assertEquals(before, after);
}
~~~

`em` is the Spring-managed `EntityManager` proxy bound to `TransactionTemplate`'s transaction. Read back using a **fresh transaction** afterward rather than inspecting a stale in-memory managed entity.

### 19.3. Locks Release on Rollback

Once transaction A rolls back, transaction B can immediately acquire the row lock (absent other holders). Add a follow-up test calling `service.reserve` in a new transaction to prove recovery succeeds.

### 19.4. Never Catch and Return Silently

When validation fails, throw `InsufficientStockException` so the transaction rolls back. Never catch and emit a fake `ReservationResult`.

### 19.5. Failure in Step Two of a Use Case

When a workflow spans:
- reserving stock;
- persisting an order;
- persisting an outbox message;

simulate `OutboxRepository` failing before commit. After rollback, DB inventory must match initial stock with zero orphan Orders or Outbox rows. This tests **transaction atomicity boundaries**, not locking alone.

## 20. Testing Isolation: `READ COMMITTED` vs. `REPEATABLE READ`

### 20.1. PostgreSQL `READ COMMITTED`

Under normal conditions, transaction B waiting on `SELECT FOR UPDATE` reads the freshly committed row state after A commits—illustrated by our `5 → 1` reservation test where B sees `1`.

### 20.2. PostgreSQL `REPEATABLE READ`

Once B establishes an earlier snapshot and A modifies the row first, B hitting a locking write fails with a serialization conflict rather than proceeding on the newly committed row. Never write portable unit assumptions claiming every isolation level returns `InsufficientStockException`.

### 20.3. `SERIALIZABLE`

Can raise serialization failures even when explicit row locks are used. Wrap retryable concurrency errors with full-transaction retries and idempotency keys.

### 20.4. Spring Isolation Annotations

~~~java
@Transactional(isolation = Isolation.READ_COMMITTED)
public ReservationResult reserve(...) {
    // ...
}
~~~

If an inner `REQUIRED` method joins an existing outer transaction, the inner method's isolation attribute **does not alter the physical isolation of the already running transaction**. Test through the proxy outside any ambient transaction or define strict propagation rules.

### 20.5. Never Assume `Isolation.DEFAULT`

`Isolation.DEFAULT` delegates to database/transaction-manager defaults. Never assume identical locking and visibility across PostgreSQL, Oracle, SQL Server, MySQL, or H2.

### 20.6. Snapshots and Multi-Row Invariants

When an invariant spans multiple rows ("at least one operator remains active"), locking a single row is insufficient. Use:
- Deterministic ordered multi-row locks;
- A shared coordinator row;
- `SERIALIZABLE` + retries;
- Database constraints where expressible;
- Atomic SQL or revised aggregate models.

Pessimistic locking protects nothing if code **locks the wrong resource**.

## 21. Lock by Resource Key, Never "First Matching Row"

### 21.1. Queries Lacking Key/Tenant Lock Too Broadly

Wrong:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select s from StockItem s where s.available > 0")
List<StockItem> lockAllAvailable();
~~~

A tiny request locks huge numbers of inventory rows, crushing throughput. If buying `StockItem#101`, lock strictly that row.

### 21.2. Querying by ID and Tenant

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    select s
    from StockItem s
    where s.id = :id
      and s.tenantId = :tenant
    """)
Optional<StockItem> lockByIdAndTenant(...);
~~~

Lock scope stays predictable. Primary key lookups hit indexes directly; tenant predicates enforce isolation—provided **`tenant` comes from trusted authentication**, not raw user input.

### 21.3. Can You Lock a Non-Existent Row?

When a query matches zero rows, databases normally hold no row lock on a nonexistent record. Under concurrent "create if missing" flows:
- Both transactions query and find nothing;
- Both INSERT the same unique key;
- The database `UNIQUE` constraint breaks the tie.

Rely on `UNIQUE` constraints/UPSERTs or lock a parent coordinator row. Never assume `PESSIMISTIC_WRITE` on an empty query blocks concurrent INSERTs across all DBs and isolation modes.

### 21.4. Scope of `SELECT FOR UPDATE` Across Joins

Locking queries with `JOIN`s can lock rows across multiple tables or hit DBMS restrictions. PostgreSQL supports `FOR UPDATE OF table_alias`, yet JPA providers generate dialect-specific SQL. Inspect generated SQL and DB locks whenever join scope matters.

### 21.5. Indexes and Execution Plans

Locking queries scanning unindexed columns lock extra scanned rows/gaps depending on DBMS and delay transactions. For hot locking paths:
- Index lookup keys properly;
- Avoid broad scans;
- Bound result sets;
- Enforce lock/query timeout policies;
- Monitor DB wait events;
- Benchmark on production-scale row counts.

## 22. Pessimistic Locking vs. Optimistic Locking

The same inventory invariant can be protected in several ways. Pessimistic locking is not always fastest or simplest.

### 22.1. Optimistic Locking with `@Version`

Flow:
1. T1 and T2 both read `available=5`, `version=7` without locks.
2. Both compute `reserve(4) → available=1`.
3. T1 executes a versioned UPDATE, succeeds, and bumps version.
4. T2's stale-version UPDATE hits 0 rows (or triggers an optimistic conflict in the provider).
5. T2 rolls back and optionally retries by reloading state, seeing `available=1` and failing business validation.

Pros:
- Zero upfront blocking under low contention;
- Fits read-heavy, low-conflict workloads;
- Guards stale edits cleanly across all `@Version`-aware JPA writers.

Cons:
- Conflicts surface **late** at flush/commit;
- Must roll back and retry the whole unit of work;
- Heavy retry churn on ultra-hot rows;
- Pre-commit external side effects make retries hazardous;
- Native SQL writers must cooperate on versioning.

### 22.2. Pessimistic Locking

Flow:
1. T1 acquires the row lock and reads `available=5`;
2. T2 requests the lock and blocks or fails per policy;
3. T1 reserves 4 and commits;
4. T2 acquires the lock post-commit, sees `available=1`, and fails validation.

Pros:
- Prevents two writers from progressing simultaneously on stale mutable rows;
- Eliminates optimistic retry loops on contended rows;
- Wait behavior tunable via `NOWAIT` or timeouts.

Cons:
- Lock waits and blocking latency;
- Deadlock risks across multi-row operations;
- Connection pool exhaustion if transactions linger;
- Does not replace business checks;
- Dependent on DB/provider locking semantics;
- Can cap throughput under extreme hot-key contention.

### 22.3. Decision Matrix

| Criterion | Optimistic `@Version` | Pessimistic Lock |
|---|---|---|
| Low contention | Usually ideal | Unnecessary lock overhead |
| Single ultra-hot row | Excessive retry churn | Serializes cleanly |
| Blocking before mutation | Normally no | Yes |
| Conflict detection timing | Flush / commit | Lock acquisition / access |
| Early read-phase deadlocks | Lower risk | Higher risk across multiple rows |
| Retry triggers | Stale writes | Timeouts / deadlocks / serialization errors |
| Long transactions | Still harmful | Especially dangerous |
| Portable JPA concept | Yes | Yes (SQL/timeouts DB-dependent) |
| Native SQL writers | Must bump version manually | Must align with locking protocol |
| Multi-instance deployments | Works via DB | Works via DB |
| User-facing latency | Late failure at save | Upfront blocking wait |

Never pick by buzzword alone. Measure conflict rates, throughput, p95/p99 latency, lock wait times, retries, and DB load on real workloads.

## 23. Third Option: Atomic Conditional `UPDATE`

For a straightforward invariant like **`available >= quantity`**, you do not always need to load a managed entity and hold a lock before deducting:

~~~sql
UPDATE stock_items
SET available = available - :quantity,
    version = version + 1
WHERE id = :id
  AND tenant_id = :tenant
  AND available >= :quantity;
~~~

If affected rows = 1, reservation succeeded. If 0, causes include:
- Missing ID;
- Wrong tenant;
- Insufficient stock;
- Soft-deleted/inactive row;
- Another failed predicate.

Never automatically label every `0` result as `INSUFFICIENT_STOCK` if the API distinguishes not-found or forbidden—query inside the transaction or return a safe scoped response per security policy.

### 23.1. Why Does This Single Statement Prevent Lost Updates?

The database evaluates **`available >= quantity`** and updates atomically inside one statement. Under PostgreSQL `READ COMMITTED`, a second concurrent UPDATE waits on the row lock and then evaluates its condition against the freshly committed row version—preventing double deductions as long as every writer uses compatible predicates.

### 23.2. Executing the Native Update in JPA

~~~java
int affected = em.createNativeQuery(
    """
    UPDATE stock_items
    SET available = available - :qty,
        version = version + 1
    WHERE id = :id
      AND tenant_id = :tenant
      AND available >= :qty
    """
)
.setParameter("qty", quantity)
.setParameter("id", stockId)
.setParameter("tenant", authorizedTenant)
.executeUpdate();
~~~

This is a **PostgreSQL/JDBC SQL pattern**, not JPA dirty checking. It bypasses entity callbacks and automatic `@Version` management (the manual `version + 1` keeps `@Version` writers compatible). If `StockItem` was already loaded in the same `EntityManager`, it becomes **stale**—design flush/clear/refresh or isolate contexts carefully.

### 23.3. When Is Atomic `UPDATE` Better?

- The rule reduces to arithmetic plus predicates;
- No entity graph loading or lifecycle callbacks are needed;
- High-contention / ultra-hot throughput paths;
- Cutting `SELECT` + `UPDATE` network round trips matters;
- Invariants express cleanly in transactional SQL;
- Order/Outbox inserts stay inside the **same transaction**.

Avoid atomic updates when domain workflows span rich entity methods, callbacks, or cascades that you have not safely ported.

### 23.4. Locking and Atomic SQL Are Not Mutually Exclusive Worlds

The database still uses internal row locks during `UPDATE`. The difference is shifting the check-and-deduct into **one atomic statement** instead of a locking `SELECT` followed by Java logic and `UPDATE`.

### 23.5. Test Both Implementations Against One Contract

Define a shared port:

~~~java
public interface StockReservationPort {
    ReservationResult reserve(
        String tenantId, Long stockId, int quantity
    );
}
~~~

Back one adapter with JPA pessimistic locking and another with atomic conditional `UPDATE`. Run identical tests against both:
- 5 available, two requests of 4 each;
- Negative quantity;
- Cross-tenant rejection;
- Rollback on commit failure;
- High-contention stress runs.

Benchmark only after both pass the **exact same correctness contract**.

## 24. Transaction Boundaries Determine Whether Locks Actually Hold

### 24.1. Lock Remains Active Throughout the Transaction

~~~java
@Transactional
public void reserve(...) {
    StockItem item = repo.lockByIdAndTenant(...).orElseThrow();
    item.reserve(quantity);
    // Transaction commits when proxy interceptor returns.
}
~~~

With Spring proxies, the transaction spans both the locking query and the managed dirty-checked update; the lock never drops mid-operation.

### 24.2. Bug: Non-Transactional Service

~~~java
public void reserve(...) {
    StockItem item = repo.lockByIdAndTenant(...).orElseThrow();
    item.reserve(quantity);
}
~~~

If the repository method starts its own short transaction, the lock drops immediately as the query returns, leaving the entity detached and losing protection or flushing nothing. Without a repository transaction, the provider throws `TransactionRequiredException`. Never assume locking works just because a method is named `lockByIdAndTenant`.

### 24.3. `@Transactional` Self-Invocation

~~~java
@Service
class StockService {

    public void handle(...) {
        this.reserve(...); // Direct call on `this`.
    }

    @Transactional
    public void reserve(...) {
        // ...
    }
}
~~~

In standard Spring AOP proxies, `this.reserve(...)` bypasses the transaction proxy entirely. Route calls through injected beans/proxies or `TransactionTemplate`.

### 24.4. Proxy Commits After Method Body Returns

`ReservationResult` is constructed before commit while callers receive it only after the proxy finishes committing. Deadlocks, optimistic errors, or constraint failures at commit surface after the body returns—catch and retry at an outer layer.

### 24.5. Flush and Clear Do Not Release Locks

~~~java
em.flush();
em.clear();
~~~

Neither commits the transaction nor releases row locks. To reduce lock hold times, shorten the transaction—don't call `clear()`.

### 24.6. `REQUIRES_NEW` Can Self-Block

If an outer transaction holds a lock and calls an inner `REQUIRES_NEW` method targeting the same row, suspending the outer transaction without releasing its lock deadlocks the inner transaction against itself.

### 24.7. Keep Repositories on One Transaction Manager

If `lockStock` hits DataSource A while Order writes hit DataSource B under separate local transaction managers, `@Transactional` gives zero cross-DB atomicity. Align resources, use JTA/XA, or use outbox/saga orchestration.

### 24.8. Never Use Read-Only Transactions for Reservations

~~~java
@Transactional(readOnly = true)
public void reserve(...) {
    // mutates managed entity
}
~~~

`readOnly` is for read paths; write operations under read-only configurations risk skipped flushes or DBMS rejections. Always use standard read-write transactions for reservations.

## 25. Retry Policy for Pessimistic Locking

### 25.1. Retry the Entire Unit of Work

On lock timeout or deadlock:
1. Let the current transaction roll back;
2. Discard the broken persistence context;
3. Back off outside any transaction;
4. Open a fresh transaction;
5. Acquire the lock and reload fresh stock;
6. Re-evaluate domain rules;
7. Write Order/Outbox records and commit.

**Never** retry `stock.reserve()` in isolation on a stale detached entity after failure.

### 25.2. Outer Retry Coordinator Outside the Transactional Service

Example structure:

~~~java
@Service
public class ReservationRetryCoordinator {

    private final StockReservationService transactionalService;

    public ReservationRetryCoordinator(
            StockReservationService transactionalService) {
        this.transactionalService = transactionalService;
    }

    public ReservationResult reserveWithRetry(
            String tenant, Long stockId, int quantity) {

        int maxAttempts = 3;

        for (int attempt = 1; attempt <= maxAttempts; attempt++) {
            try {
                return transactionalService.reserve(
                    tenant, stockId, quantity
                );
            } catch (RuntimeException failure) {

                if (!isRetryableConcurrencyFailure(failure)
                        || attempt == maxAttempts) {
                    throw failure;
                }

                backoffOutsideTransaction(attempt);
            }
        }

        throw new IllegalStateException("unreachable");
    }
}
~~~

Implement `isRetryableConcurrencyFailure` and `backoffOutsideTransaction` per your SQLState/provider exceptions and deadlines. **Retry strictly transient concurrency failures**, never arbitrary `RuntimeException`s.

Because the coordinator is non-transactional, each invocation through the proxied service gets a fresh transaction. Watch that no outer `REQUIRED` caller accidentally wraps the coordinator in an ambient transaction and breaks retry semantics.

### 25.3. Exponential Backoff with Jitter

Example schedule:
- Attempt 1: immediate;
- Attempt 2: random 40–120ms;
- Attempt 3: random 100–300ms;
- Stop if overall deadline expires.

Tune numbers to SLA and contention profiles. **Never sleep inside an open transaction** holding locks or connections.

### 25.4. Never Retry Business Failures

When a transaction waits for a lock, reads `available=1 < 4`, and rejects, that is **sold out**—retrying 10 times will not conjure stock. Inform the user or trigger a replenishment flow.

### 25.5. Idempotency When Creating Orders

When a network timeout strikes right at `COMMIT`, the client may retry an already-committed order. Guard with:
- Request ID / idempotency key;
- `UNIQUE(tenant_id, request_key)`;
- Same-intent payload validation;
- Returning the prior committed result when appropriate instead of deducting stock twice.

Pessimistic row locks serialize concurrent access; they **never provide request idempotency** by themselves.

### 25.6. Multi-Row Deadlocks

When deadlocks retry repeatedly, enforce consistent lock ordering, shrink transaction scope, or partition contention. Raising retry counts alone leaves the cycle intact and worsens tail latency.

## 26. Pessimistic Locking and Multi-Tenancy

### 26.1. Knowing an ID Never Grants Access

A client guessing `StockItem ID=101` belonging to `tenant-a` must never read, modify, or lock that row. Resolve tenant from the authenticated principal/context and scope queries by `id + tenant`.

### 26.2. Cross-Tenant Test

~~~java
@Test
void cannotReserveStockFromAnotherTenant() {

    assertThrows(
        StockNotFoundException.class,
        () -> service.reserve(
            "tenant-b", stockId, 1
        )
    );

    Integer remaining = tx.execute(status ->
        repository.findByIdAndTenant(
            stockId, "tenant-a"
        ).orElseThrow().getAvailable()
    );

    assertEquals(5, remaining);
}
~~~

Never let HTTP callers pass unchecked tenant strings in production. Pair this repository scope test with HTTP security tests verifying principal-derived tenant resolution.

### 26.3. Locking Another Tenant's Row Is Also a DoS Vector

Even without modifying data, letting caller B acquire `PESSIMISTIC_WRITE` on arbitrary IDs stalls tenant A's legitimate buyers. Enforce tenant/authorization **before or inside the locking query**, never lock first and authorize afterward.

### 26.4. Tenant-Scoped Uniqueness

Use `UNIQUE(tenant_id, sku)` when SKUs are tenant-scoped rather than a global `UNIQUE(sku)`.

### 26.5. Cross-Tenant Foreign Keys

A plain FK on `stock_id` validates existence without stopping tenant-b's Order from pointing to tenant-a's StockItem. Enforce composite FKs, RLS, and application checks as appropriate.

## 27. Frequent Mistakes When Implementing `PESSIMISTIC_WRITE`

### 27.1. Locking in Repository While Transaction Ends Too Early

Calling a Spring Data `@Lock` method without an outer `@Transactional` releases the lock before service edits run. **Fix:** annotate the orchestrating use-case service method `@Transactional` and test concurrently.

### 27.2. Using Java `synchronized` as a Distributed Lock

~~~java
public synchronized ReservationResult reserve(...) {
    // JPA query and update
}
~~~

Protects only one JVM instance. Across three pods, each JVM holds its own monitor and races unchecked against the database. Only database locks or atomic SQL synchronize across processes.

### 27.3. Locking One Row While Mutating Another

Locking a `ProductCatalog` row while deducting `StockItem` leaves `StockItem` unprotected unless all writers follow that convention. **Always lock the resource directly owning the invariant.**

### 27.4. Locking After Making the Business Decision

Wrong:

~~~java
StockItem stock = repository.findById(stockId).orElseThrow();
if (stock.getAvailable() >= quantity) {
    repository.lockByIdAndTenant(stockId, tenantId);
    stock.reserve(quantity);
}
~~~

Checking `available` before locking evaluates stale data. Always **execute the locking read first**, then validate under the lock.

### 27.5. `@Version` Does Not Protect Rogue Native SQL Writers

External SQL processes ignoring version columns silently break optimistic assumptions. Align all writers under consistent locking, constraints, and versioning rules.

### 27.6. Catching Lock Timeouts and Continuing Inside the Same Transaction

In PostgreSQL, a failing statement puts the transaction in an aborted state until `ROLLBACK`. Calling `em.clear()` and keeping going fails immediately.

### 27.7. Raising Transaction Timeouts Without Reducing Contention

Letting requests wait 60 seconds behind a single hot row rapidly drains the connection pool. Inspect key skew, transaction length, pool capacity, wait percentiles, retry churn, and atomic SQL/queueing options.

### 27.8. Placing `@Lock` on Overly Broad Queries

Unbounded `WHERE` clauses or wide joins lock unrelated rows and stall unrelated workflows. Narrow lock queries and index predicates properly.

### 27.9. Assuming Seeing `FOR UPDATE` in Logs Proves Everything Works

Logs alone never verify active transaction boundaries, lock lifetime, tenant scoping, bypass paths, or rollback/retry logic. Always back it up with concurrent tests asserting DB state.

### 27.10. Putting `@Transactional` on Concurrency Test Classes

Hides uncommitted fixtures from worker threads and masks real service transaction boundaries. Manage test fixtures via `TransactionTemplate`.

### 27.11. Testing Only Sequential Calls

Sequential tests still pass even after someone accidentally deletes `@Lock`. Use latched overlapping worker threads.

### 27.12. Relying on `Thread.sleep` for Synchronization

Racy and slow. Coordinate real milestones with `CountDownLatch`/`Barrier`, bounded deadlines, and DB timeout/wait checks.

### 27.13. Sharing One `EntityManager` Across Threads

`EntityManager` is never thread-safe. Let each thread open its own transaction/context (via Spring transaction proxies or separate EMs).

### 27.14. Testing Concurrency with `pool size = 1`

Needs at least two physical connections for holder + contender so tests measure row-lock blocking rather than connection pool starvation.

### 27.15. Leaving Holder Latches Unreleased on Failure

Always signal `release.countDown()` in `finally`, bound `Future.get`, shut down executors, and keep fixtures clean.

### 27.16. Locking Across Tenant Boundaries

Missing tenant checks turn lock queries into cross-tenant DoS vectors.

### 27.17. Expecting Locking Empty Queries to Stop Duplicate Inserts

Non-existent rows cannot reliably take portable row locks; use `UNIQUE` constraints/UPSERTs or parent coordinator locks.

### 27.18. Using `SKIP LOCKED` for Exact SKU Orders

Skipping locked rows returns empty instead of reserving the requested item.

## 28. Observing Locks and Lock Waits in PostgreSQL

### 28.1. `pg_stat_activity`

Inspect waiting sessions during staging/tests:

~~~sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    query
FROM pg_stat_activity
WHERE datname = current_database();
~~~

Row lock waits show `wait_event_type = 'Lock'` (often `transactionid` or `tuple` depending on PostgreSQL version and scenario).

### 28.2. `pg_blocking_pids`

Identify which session blocks another:

~~~sql
SELECT
    a.pid AS waiting_pid,
    pg_blocking_pids(a.pid) AS blocking_pids,
    a.wait_event_type,
    a.wait_event,
    a.query
FROM pg_stat_activity a
WHERE a.wait_event_type = 'Lock';
~~~

Useful for diagnosing lock chains during latched holder tests (DB-specific diagnostic, not needed in every unit test).

### 28.3. `pg_locks`

~~~sql
SELECT
    pid,
    locktype,
    mode,
    granted,
    relation::regclass AS relation_name
FROM pg_locks
WHERE database = (
    SELECT oid FROM pg_database
    WHERE datname = current_database()
);
~~~

Updating rows also takes relation-level lock modes (e.g., `RowExclusiveLock`), which does not mean the whole table's rows are locked.

### 28.4. Securing Monitoring Access

Catalog views expose SQL text and identifiers; restrict access, scrub sensitive parameters, and never dump raw SQL diagnostics into public APIs.

### 28.5. Key Metrics to Track

| Metric | Meaning |
|---|---|
| Row-lock wait duration p50/p95/p99 | Contention delay |
| Lock timeout count | Overheated rows or tight timeout policy |
| Deadlock count | Lock ordering or transaction scope issues |
| Transaction duration | Lock hold window |
| Connection acquire wait | Distinguishes pool saturation from DB locks |
| Retry attempts | Retry storm risk |
| Reservation success/fail | Domain outcomes |
| Insufficient-stock count | Genuine inventory depletion |
| SQL statements per reservation | N+1 or redundant round trips |
| DB CPU / I/O / WAL | Server saturation |
| Unknown commit outcome count | Needs reconciliation |
| Pending queue job age | `SKIP LOCKED` starvation |

Always separate **business sold-out** from **technical lock timeouts** in dashboards so operators solve the right problem.

### 28.6. Avoid High-Cardinality / Sensitive Labels in Metrics

Putting raw `stockId`/`SKU` into metric tags explodes cardinality and risks leaking data. Aggregate by endpoint, operation, or tenant tier.

## 29. Measuring Performance and Hot-Row Trade-Offs

### 29.1. A Very Hot Row Is an Inherent Bottleneck

Thousands of requests hitting one stock row must serialize at the row level. Adding application pods will not parallelize single-row writes. Mitigations:
- Shrink lock hold duration;
- Switch to atomic conditional `UPDATE`;
- Move non-critical reads outside the critical section;
- Rate-limit concurrent calls per hot key;
- Queue or token-bucket hot SKUs;
- Partition inventory buckets where domain permits;
- Use optimistic locking when conflict rates are low.

### 29.2. Benchmarks Must Validate Correctness First

A broken unguarded endpoint hits blazing throughput precisely because it **drops updates and oversells**. Only compare strategies after verifying invariants and post-run data reconciliation.

### 29.3. Benchmark Matrix

| Case | Lock Strategy | Contention | Metrics |
|---|---|---|---|
| A | No upfront lock + `@Version` | Low | Throughput, optimistic conflicts |
| B | `PESSIMISTIC_WRITE` | Low | Baseline lock overhead |
| C | `PESSIMISTIC_WRITE` | High (one hot key) | Wait p95/p99, pool saturation |
| D | Atomic conditional `UPDATE` | High (one hot key) | Affected row counts, throughput |
| E | `PESSIMISTIC_WRITE` + `NOWAIT` | High | Fast-fail rate, retry rate |
| F | `SKIP LOCKED` task queue | Many jobs | Claim throughput, pending age |

Never claim "20% faster" without measuring on your real workload, DB, driver, and SQL.

### 29.4. Impact of Network Latency

A transaction doing 20ms of DB work plus a 500ms remote API call holds row locks ~520ms, amplifying wait queues catastrophically under load. Trimming transaction scope usually beats tweaking lock hints.

### 29.5. Pessimistic Locking in Batch Jobs

For jobs updating multiple stock rows:
1. Cap batch size;
2. Sort row IDs deterministically;
3. Open transaction;
4. Acquire locks in order;
5. Apply domain rules;
6. Flush/commit;
7. Retry entire chunk on deadlock;
8. Persist checkpoint post-commit.

Never lock tens of thousands of rows in a single hours-long transaction.

### 29.6. Every Isolation Choice Carries Costs

`SERIALIZABLE` increases serialization retries. `PESSIMISTIC_WRITE` introduces lock waits. Atomic `UPDATE` leaves persistence contexts stale. Pick based on **invariants + empirical measurement + operational resilience**.

## 30. Regression Testing When Refactoring Repositories

### 30.1. Editing `@Query` Can Quietly Drop Locks

If someone drops `@Lock(LockModeType.PESSIMISTIC_WRITE)` during refactoring, sequential tests stay green while concurrent lock-holder and timeout tests catch the regression immediately.

### 30.2. Changing `@Transactional` Changes Physical Boundaries

Removing `@Transactional` or adding `@Async` alters lock lifetime and context bounds. Integration tests must call through the real Spring proxy without mocking transaction managers.

### 30.3. Switching Databases or Versions

Re-test locking SQL, `NOWAIT`/`SKIP LOCKED`, timeouts, isolation behavior, deadlock SQLStates, and constraints whenever migrating DBMSs or major versions.

### 30.4. Altering Tenant Predicates

Replacing `lockByIdAndTenant` with `findById` opens BOLA and cross-tenant lock DoS risks. Keep negative cross-tenant tests active in CI.

### 30.5. Removing `@Version`

Other optimistic writers lose protection even if the main endpoint holds pessimistic locks. Test secondary optimistic paths explicitly.

### 30.6. Migrating from JPA Locks to Native SQL

Verify tenant predicates, non-negative stock guards, affected-row handling, compatible version bumps, Order/Outbox rollback atomicity, and protection against stale managed entities.

### 30.7. Never Let Tests Swallow Failures

Tests mapping arbitrary `RuntimeException`s to `SOLD_OUT` stay green even on broken SQL syntax. Catch strictly `InsufficientStockException`.

## 31. Guided Practice Exercises

Base these exercises on `StockItem`, `StockRepository`, `StockReservationService`, and the PostgreSQL integration tests above. For each exercise, specify:
- **Which transaction holds the lock, and until when?**
- **Do both threads open genuinely distinct physical transactions?**
- **How is committed database state verified?**
- **How are business errors distinguished from DB contention errors?**
- **What changes if targeting a DBMS other than PostgreSQL?**

### Exercise 1. Reproduce an Unguarded Race

Build a service reading `StockItem` with a normal query and deducting stock without `@Lock`, `@Version`, or conditional `UPDATE`. Have two latched threads read `available=5` and reserve 4 simultaneously.

**Note:** Never deploy this unsafe code to production; run only in an isolated test DB to observe why concurrency control is required.

### Exercise 2. Guard with `PESSIMISTIC_WRITE`

Add `@Lock(LockModeType.PESSIMISTIC_WRITE)` on the repository method and wrap it in `@Transactional`. Re-run two concurrent requests of 4 on `stock=5` and verify exact outcomes and remaining stock.

### Exercise 3. Negative Quantity Input

Call `service.reserve(..., -1)`. Should it throw domain validation or hit lock acquisition? Move input validation before acquiring DB locks.

### Exercise 4. Zero Quantity

Call `reserve(..., 0)`. How does `StockItem`'s invariant respond? If an API intends zero as a no-op, define an explicit contract rather than quietly removing guards.

### Exercise 5. Java `synchronized` Across Multiple Pods

Two pods each run a `synchronized` reservation method. Do they share one Java monitor? Explain why DB locks span pods cleanly.

### Exercise 6. Comparing Lock Modes

Contrast `PESSIMISTIC_READ`, `PESSIMISTIC_WRITE`, and `PESSIMISTIC_FORCE_INCREMENT` when reading and updating `StockItem` on PostgreSQL, distinguishing portable JPA semantics from dialect SQL.

### Exercise 7. Same Row Across Two `EntityManager`s

Load `StockItem#101` in EM A and EM B. Are they distinct heap objects? Does `@Lock` coordinate by Java identity or DB row identity?

### Exercise 8. Missing Transaction

Remove `@Transactional` from the service while keeping `@Lock` on the repository. Observe `TransactionRequiredException` or premature lock release.

### Exercise 9. Repository-Only Transaction

Place `@Transactional` only on `lockByIdAndTenant` while the service modifies the entity afterward. Does the lock hold through mutation?

### Exercise 10. Spring Proxy Self-Invocation

A public `handle()` method calls `this.reserve()`, where `reserve()` is `@Transactional`. Explain why AOP proxies skip interception and refactor via another bean or `TransactionTemplate`.

### Exercise 11. Uncommitted Test Fixtures

Create `StockItem` inside a `@Transactional` test method without committing, then spawn two worker threads querying it. Why do workers miss the fixture? Fix with `TransactionTemplate`.

### Exercise 12. Pool Size = 1

Run concurrent lock tests with max pool size 1. Explain why worker B blocks on connection acquisition instead of the row lock.

### Exercise 13. Latched Two-Request Contention Test

Write the `ready`/`start` latch test reserving 4 twice from `available=5` and assert outcomes plus final DB remaining=1.

### Exercise 14. Don't Swallow `RuntimeException` in Tests

Show how catching `RuntimeException` as `SOLD_OUT` masks SQL/connection outages; restrict catch strictly to `InsufficientStockException`.

### Exercise 15. Lock-Holder Blocking Test

Write the latched holder-lock test confirming the competitor waits until `release` opens. Include timeouts and `finally` cleanup.

### Exercise 16. Scheduler Timing Limits

Why doesn't `Future.get(200ms)` timing out prove SQL actually hit the row lock? Pair with wait-event queries or `lock_timeout` tests.

### Exercise 17. PostgreSQL `lock_timeout`

Apply `set_config('lock_timeout','250ms',true)` in transaction B while A holds the lock. Inspect exceptions and rollback state.

### Exercise 18. `LockTimeoutException` vs. `PessimisticLockException`

Explain statement-level vs. transaction-level rollback in JPA and why driver/provider wrapping varies.

### Exercise 19. Pool Timeouts

Differentiate Hikari/pool acquisition timeouts from PostgreSQL `lock_timeout` using logs and metrics.

### Exercise 20. `NOWAIT`

Write PostgreSQL `SELECT ... FOR UPDATE NOWAIT` for `StockItem`. When locked, does it return empty or fail? Distinguish from not-found.

### Exercise 21. `SKIP LOCKED`

Write a queue-claiming query taking 20 `PENDING` jobs with `FOR UPDATE SKIP LOCKED`. Explain why it fits job queues yet breaks exact-SKU inventory orders.

### Exercise 22. Worker Crash After Claiming Jobs

If a claim transaction commits and the worker crashes 10 minutes later, does any DB row lock remain? Design `leaseUntil`, reclaim, and idempotency.

### Exercise 23. `SKIP LOCKED` Starvation

Prevent hot/locked jobs from starving indefinitely via pending-age metrics, backoff, and requeue policies.

### Exercise 24. Two-Row Deadlock

Draw the wait-for graph for T1 locking A→B and T2 locking B→A. Describe DB victim selection and application retry scope.

### Exercise 25. Ascending ID Lock Order

Sort multiple SKUs by ID ascending before locking. Explain why this eliminates opposite-order cycles while still requiring awareness of FK/index locks.

### Exercise 26. `ORDER BY` vs. Physical Lock Order

Does `SELECT ... WHERE id IN :ids ORDER BY id` with `PESSIMISTIC_WRITE` universally guarantee physical row lock order across all DB query plans? How can you enforce strict ordering?

### Exercise 27. PostgreSQL SQLState Classification

Distinguish `40P01`, `40001`, and `55P03`. Which are retryable under idempotent commands? Should "SKU not found" ever retry?

### Exercise 28. Rollback After Flush

Lock, reserve 2, `em.flush()`, then throw `RuntimeException`. Confirm a fresh transaction sees unchanged `available`.

### Exercise 29. Clear Does Not Unlock

Call `em.flush()` and `em.clear()` without committing. Explain why competing transaction B stays blocked until commit/rollback.

### Exercise 30. `READ COMMITTED` Post-Wait Visibility

T1 reserves 4 and commits while T2 waits on `PESSIMISTIC_WRITE`. What `available` does T2 read on PostgreSQL `READ COMMITTED`, and how does `REPEATABLE READ` differ?

### Exercise 31. Cross-Tenant Lock Abuse

Fix a `lockById(id)` missing tenant checks and write a negative test confirming `tenant-b` cannot lock or touch `tenant-a`'s stock.

### Exercise 32. Locking Non-Existent Rows

Explain why locking empty results does not stop duplicate concurrent INSERTs and solve with `UNIQUE` constraints / UPSERTs.

### Exercise 33. Overly Broad Locking Queries

Show how `available > 0` with `@Lock` blocks unrelated operations and refine to indexed ID+tenant lookups.

### Exercise 34. Late Locking

Fix code that checks `available` before acquiring the lock.

### Exercise 35. Comparing with Optimistic Locking

Trace the two requests of 4 on `available=5` using `@Version` instead of `PESSIMISTIC_WRITE` and describe retry behavior.

### Exercise 36. Atomic Conditional `UPDATE`

Write `UPDATE stock_items SET available = available - :qty WHERE ...` and distinguish `affected == 1` vs. `0`.

### Exercise 37. Stale Persistence Context After Native Update

Explain why a managed `StockItem` keeps old `available`/`version` after native SQL updates and design flush/clear/refresh rules.

### Exercise 38. `@Version` and `PESSIMISTIC_FORCE_INCREMENT`

When is forced increment appropriate, and why avoid it on normal reads?

### Exercise 39. Remote APIs Under Locks

Redesign a flow holding row locks during a 3-second payment call into short reservation + outbox/saga orchestration.

### Exercise 40. Bounded Retries

Explain why backoff sleeps must stay outside failed transactions in a `maxAttempts=3` retry loop.

### Exercise 41. Never Retry Sold-Out

Explain why waiting B seeing `available=1 < 4` must return a domain error rather than retrying.

### Exercise 42. Idempotency for Order Creation

Design `UNIQUE(tenant_id, request_key)` and payload validation when clients retry after post-commit network timeouts.

### Exercise 43. Atomic Order + Outbox Writes

Verify via test that an Outbox insert failure rolls back both Stock deduction and Order insertion.

### Exercise 44. Monitoring Lock Waits

Write `pg_stat_activity`/`pg_blocking_pids` queries and explain why `transactionid` waits differ from tuple locks in `pg_locks`.

### Exercise 45. Hot-Row Benchmark

Design a 1,000-concurrent-request benchmark comparing `PESSIMISTIC_WRITE`, `@Version`, and atomic conditional `UPDATE` with final invariant reconciliation.

### Exercise 46. Repository Refactor Regressions

Identify which concurrent tests catch accidental removal of `@Lock` when sequential unit tests stay green.

### Exercise 47. Porting Away from PostgreSQL

List portable JPA constructs vs. DBMS-specific lock timeouts, `NOWAIT`/`SKIP LOCKED`, isolation semantics, and SQLState mapping when moving to MySQL/Oracle.

### Exercise 48. Multi-Threaded Persistence Context Rules

Explain why sharing raw `EntityManager` across threads breaks and how transaction-scoped Spring proxies isolate worker threads.

### Exercise 49. Upgrading Weak Assertions

Strengthen `assertThrows(RuntimeException.class)` lock-timeout tests by asserting PostgreSQL SQLState alongside confirmed lock holding.

### Exercise 50. Complete Reservation Architecture Design

Design an end-to-end reservation workflow covering:
1. Authenticated tenant and permissions;
2. DTO/input validation;
3. Idempotency key;
4. Scoped `StockRepository` locking query;
5. Service `@Transactional` boundary;
6. Domain checks and deduction;
7. Atomic Order/Outbox commit;
8. Lock timeout/`NOWAIT` policy;
9. Bounded deadlock/serialization retries;
10. No retries on sold-out;
11. Safe API error codes;
12. Lock-wait/deadlock metrics;
13. Testcontainers PostgreSQL fixtures;
14. Two-thread latched concurrency tests;
15. Rollback/tenant/idempotency tests;
16. Comparison against atomic `UPDATE` under hot-key saturation.

Explain **why every step sits inside or outside the database transaction**, how remote calls stay free of row locks, and which guarantees integration tests must prove prior to production.

## 32. Implementation Checklist for Tested Pessimistic Locking

### 32.1. Data Model and Invariants

1. **Have contended resources been explicitly identified?**
2. **Is the invariant stated in a single testable sentence?**
3. **Do domain rules verify `available >= quantity`?**
4. **Are `quantity <= 0` values rejected at DTO and domain layers?**
5. **Is a DB `CHECK (available >= 0)` configured where suitable?**
6. **Are `UNIQUE(tenant_id, sku)` or business keys enforced?**
7. **Is `@Version` kept when optimistic writers coexist?**
8. **Do native SQL writers maintain `version` consistently?**
9. **Do ID/sequence strategies match schema migrations cleanly?**
10. **Does the locked row directly represent the protected invariant?**

### 32.2. Repositories and Locks

11. **Does the repository locking method declare `@Lock(PESSIMISTIC_WRITE)` or equivalent?**
12. **Does the query target exact ID/unique keys?**
13. **Are tenant predicates or RLS policies included?**
14. **Are broad multi-row lock scans avoided?**
15. **Do indexes back every locking lookup predicate?**
16. **Has generated `FOR UPDATE` / lock SQL been inspected on the target DB?**
17. **Is dialect-specific `PESSIMISTIC_READ` behavior understood?**
18. **Is indiscriminate `PESSIMISTIC_FORCE_INCREMENT` avoided?**
19. **Are empty results cleanly separated from lock timeouts?**
20. **Is locking nonexistent rows never treated as duplicate-INSERT protection?**
21. **Is lock scope across joins evaluated?**
22. **Are provider follow-on lock behaviors checked on complex queries?**

### 32.3. Transaction Boundaries

23. **Do locking reads execute inside an active transaction?**
24. **Does service `@Transactional` cover the entire read–check–write unit?**
25. **Are transactional services invoked through real Spring proxies?**
26. **Are self-invocation and private-method proxy bypasses avoided?**
27. **Are early repository-only commits before mutation prevented?**
28. **Is `em.flush()` distinguished from `COMMIT`?**
29. **Is it clear `em.clear()` never releases DB row locks?**
30. **Are HTTP/payment/email calls kept strictly outside row-locked transactions?**
31. **Is `@Transactional(readOnly=true)` avoided on reservations?**
32. **Do all repositories share the proper transaction manager and datasource?**
33. **Is misuse of `REQUIRES_NEW` breaking atomicity or self-blocking avoided?**
34. **Do Stock, Order, and Outbox share one transaction where required?**
35. **Are commit-time errors handled outside the transactional method body?**

### 32.4. Concurrency and Deadlocks

36. **Is production DB isolation level verified?**
37. **Is `READ COMMITTED` locking behavior tested?**
38. **Are serialization retries planned if using `REPEATABLE READ` / `SERIALIZABLE`?**
39. **Are multi-row locks acquired in a deterministic order?**
40. **Are lock hold times kept minimal to reduce deadlock exposure?**
41. **Are DB lock waits distinguished from connection pool waits?**
42. **Are explicit timeouts/deadlines defined for hot resources?**
43. **Are bounded retries configured for deadlocks, serialization errors, and timeouts?**
44. **Do retries execute in fresh transactions and persistence contexts?**
45. **Do retries reload fresh state and recheck domain rules?**
46. **Are `InsufficientStockException` errors excluded from transient SQL retries?**
47. **Are idempotency keys enforced on Order/reservation endpoints?**
48. **Is unknown commit-outcome recovery designed?**

### 32.5. `NOWAIT`, `SKIP LOCKED`, and DB-Specific Locking

49. **Is `NOWAIT` chosen intentionally where fast-fail UX is needed?**
50. **Are `NOWAIT` conflicts separated from not-found responses?**
51. **Are PostgreSQL `lock_timeout` behaviors verified via Testcontainers?**
52. **Are portable JPA timeout hints not assumed to behave identically everywhere?**
53. **Is `SKIP LOCKED` restricted strictly to interchangeable work items?**
54. **Do queue consumers enforce claim/lease/reclaim policies?**
55. **Is starvation/pending-age monitored for `SKIP LOCKED` queues?**
56. **Are long worker tasks kept free of open DB row locks?**
57. **Are provider/dialect SQL conventions explicitly documented?**

### 32.6. Tests and Test Reliability

58. **Do concurrency tests run against real PostgreSQL/Testcontainers (or target DB)?**
59. **Are test fixtures committed before worker threads start?**
60. **Are outer rollback-only `@Transactional` annotations omitted from concurrency tests?**
61. **Do tests verify real contention across two physical transactions and connections?**
62. **Do worker threads avoid sharing a raw `EntityManager`?**
63. **Does the test connection pool exceed concurrent workers?**
64. **Are `CountDownLatch`/barriers used instead of fragile `Thread.sleep` guesses?**
65. **Does the blocking test confirm holder acquired the lock before launching contender?**
66. **Do `Future.get` calls enforce timeouts?**
67. **Do `finally` blocks release holder latches reliably?**
68. **Does `stock=5, qty=4 × 2` assert 1 success + 1 sold-out?**
69. **Does the test verify committed `remaining = 1` afterward?**
70. **Are blocking waits tested explicitly with a lock holder?**
71. **Are PostgreSQL `lock_timeout` errors verified under real contention?**
72. **Are `SQLException` SQLStates checked where exact lock classification matters?**
73. **Do tests avoid catching generic `RuntimeException` as sold-out?**
74. **Does rollback after `em.flush()` prove zero partial updates survive?**
75. **Do negative cross-tenant tests prevent unauthorized locks and mutations?**
76. **Are missing-row and `UNIQUE` insert races tested?**
77. **Are multi-row lock orderings / deadlocks tested when applicable?**
78. **Are optimistic `@Version` paths tested if mixed with pessimistic locks?**
79. **Does Order/Outbox rollback testing verify full unit-of-work atomicity?**
80. **Are idempotent retries tested across unknown commit outcomes?**

### 32.7. Operations and Performance

81. **Are lock-wait p95/p99 and timeout counts monitored?**
82. **Are deadlock and serialization failure metrics tracked?**
83. **Are connection acquisition waits and transaction durations measured?**
84. **Do metrics separate business sold-out from technical lock conflicts?**
85. **Are N+1 queries eliminated inside critical locked sections?**
86. **Are logs scrubbed of raw SQL PII and high-cardinality metric tags?**
87. **Are hot-row benchmarks run under realistic concurrency rather than single-threaded?**
88. **Are optimistic locking and atomic `UPDATE` compared where applicable?**
89. **Do benchmarks enforce identical business invariants before comparing speed?**
90. **Are backpressure/overload guards configured to stop retry storms?**
91. **Do circuit breakers or timeouts handle DB lock-wait spikes?**
92. **Are index/migration plans monitored as traffic grows?**
93. **Do shutdown hooks drain in-flight locked transactions cleanly?**
94. **Does the runbook distinguish pool timeouts, lock timeouts, and deadlocks?**
95. **Do regression tests catch accidental removal of `@Lock` or `@Transactional`?**

## 33. Quick Decision Reference

| Scenario | Candidate Approach | Watch Out For |
|---|---|---|
| Rare writes, frequent reads | Optimistic `@Version` | Retry stale writes |
| Single hot inventory row | `PESSIMISTIC_WRITE` or atomic `UPDATE` | Single-row bottleneck |
| Client prefers fast-fail when busy | `NOWAIT` / short `lock_timeout` | Don't confuse busy with sold-out |
| Interchangeable task queue | `FOR UPDATE SKIP LOCKED` | Starvation and lease recovery |
| Booking one unique seat | Lock exact seat/availability row | Tenant and owner validation |
| Multi-row updates | Deterministic sorted lock order | FK/index deadlocks still possible |
| Simple arithmetic invariant | Atomic conditional `UPDATE` | Stale JPA context / skipped callbacks |
| Rich domain methods / cascades | Managed entity + locking query | Keep transaction tight |
| Display-only inventory count | Normal read or DTO projection | Never take write locks unnecessarily |
| Multi-read consistent snapshot | Proper isolation / read transaction | DBMS snapshot semantics vary |
| Minutes/hours-long worker job | Claim/lease status + workflow | Never hold DB row locks across external work |
| Order + Stock + Outbox | Single use-case DB transaction | Dispatch external events post-commit |
| Cross-datasource transaction | JTA/XA or saga | Local transactions lack cross-DB atomicity |
| Concurrent tests | Threads + separate transactions + latches | Never share raw `EntityManager` |
| Lock timeout tests | PostgreSQL Testcontainers + `lock_timeout` | Verify SQLState and wrappers |
| Deadlock tests | Two rows, reverse order, barriers | Cleanup and rollback mandatory |
| Production diagnostics | `pg_stat_activity`, `pg_blocking_pids` | Guard access to raw SQL text |

## 34. Concurrency Control Selection Flow

~~~text
      Can concurrent operations mutate the same resource?
                         |
                   +-----+-----+
                   |           |
                  No          Yes
                   |           |
                   v           v
           Normal reads or   Identify invariant
           optimistic         and DB resource
                                   |
                                   v
                   Expressible in one atomic
                      SQL UPDATE statement?
                           /         \
                         Yes          No
                          |            |
                          v            v
                   Evaluate atomic   Load domain
                   conditional SQL   entity
                          |            |
                          |            v
                          |     Frequent conflicts?
                          |         /          \
                          |       Low          High
                          |        |             |
                          |        v             v
                          |    Optimistic   PESSIMISTIC_WRITE
                          |    @Version     + bounded wait
                          |        |             |
                          +--------+-------------+
                                   |
                                   v
                     Use-case @Transactional
                     (read-check-write together)
                                   |
                                   v
                       Tenant + authorization
                                   |
                                   v
                      Domain invariant + DB
                      UNIQUE/CHECK/FK/Version
                                   |
                                   v
                   External calls or non-DB events?
                          /                  \
                        Yes                   No
                         |                    |
                         v                    v
                    Outbox / saga          Commit
                    post-commit
                         |
                         v
                     Verify DB state
                         |
                         v
                    Concurrent integration
                    tests + timeout + rollback
                         |
                         v
                    Monitor metrics / lock waits
~~~

## 35. Sample Code-Review Response

Suppose a teammate asks: **"Why not just put `synchronized` on the method deducting stock?"**

A well-grounded answer:

1. Services scale across multiple instances/pods; `synchronized` guards only one JVM's monitor.
2. Contention happens at the **database stock row**, so concurrency control must govern every writer sharing that database.
3. A JPQL locking query with `PESSIMISTIC_WRITE` acquires the row lock in PostgreSQL.
4. `@Transactional` on the application service wraps the entire lock–check–reserve–Order/Outbox sequence.
5. Domain methods enforce `available >= quantity`, backed by a DB `CHECK` constraint.
6. Lock timeouts and deadlocks roll back cleanly and retry the full unit of work in a fresh transaction—never returning fake "sold out" errors without reading stock.
7. PostgreSQL Testcontainers integration tests verify two threads reserving 4 from stock=5 allow only one winner, plus lock-holder timeout, post-flush rollback, and cross-tenant rejection tests.
8. Monitoring tracks lock waits, pool saturation, and retry counts, ready to switch hot keys to atomic conditional `UPDATE` if contention climbs.
9. Payment calls stay outside DB locks via post-commit outbox/saga orchestration.

This ties **architecture, transaction boundaries, concurrency proof, and operational resilience** together rather than tossing around a bare annotation.

## 36. Summary

**Handling resource contention with tested pessimistic locking** blends JPA, database transactions, domain invariants, and real concurrent testing. `@Lock` declares **locking intent**, while true correctness comes from **locking the right row, locking before business decisions, holding the lock until writes commit, and proving behavior under real concurrent transactions**.

### 36.1. Core JPA Pattern

Repository:

~~~java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("""
    select s from StockItem s
    where s.id = :id and s.tenantId = :tenant
    """)
Optional<StockItem> lockByIdAndTenant(
    Long id, String tenant
);
~~~

Application service:

~~~java
@Transactional
public ReservationResult reserve(
        String authorizedTenant, Long stockId, int qty) {

    StockItem stock = repository
        .lockByIdAndTenant(stockId, authorizedTenant)
        .orElseThrow(StockNotFoundException::new);

    stock.reserve(qty);

    return new ReservationResult(
        stock.getId(), stock.getAvailable()
    );
}
~~~

**Locks belong to the database transaction**, not a Java object's lifecycle. `@Transactional` must cover both the locking read and the managed update until commit or rollback settles the outcome.

### 36.2. Core Testing Pattern

~~~text
Seed & commit StockItem available=5
                  |
                  v
Launch worker A and worker B together
                  |
                  v
Both invoke the real @Transactional service
                  |
                  v
One acquires PESSIMISTIC_WRITE lock
                  |
                  v
Reserves(4), COMMIT → available=1
                  |
                  v
Peer sees 1, throws InsufficientStock
                  |
                  v
Fresh transaction verifies DB:
  success count = 1
  remaining = 1

Plus:
  holder-lock test → contender blocks
  lock_timeout test → DB confirms conflict
  rollback test → zero partial state
  tenant test → zero cross-tenant locks/writes
~~~

Never stop at sequential tests, mock row locks, or rely on `Thread.sleep` for coordination. Use PostgreSQL/Testcontainers (or your target DB), latches, isolated transactions, future deadlines, and fresh DB read-backs.

### 36.3. What Pessimistic Locking Does Not Solve Automatically

- Does not replace domain checks (`available >= qty`);
- Does not enforce tenant permissions automatically;
- Does not lock nonexistent rows portably;
- Does not prevent all deadlocks;
- Does not unify multi-database transactions;
- Does not roll back already-sent emails or payments;
- Does not stop duplicate requests lacking idempotency keys;
- Does not guarantee portable `NOWAIT`/`SKIP LOCKED` across every DBMS;
- Does not make long-running transactions cheap;
- Does not fix legacy native SQL writers ignoring concurrency policies;
- Does not eliminate unknown commit outcomes when networks drop right at `COMMIT`.

### 36.4. Three Decisive Check Questions

1. **Are you locking the exact resource owning the invariant?** E.g., `StockItem` by `id + tenant`, not an arbitrary parent entity.
2. **Does the lock persist across the full read–check–write cycle inside one transaction?** If the repository commits early before the service mutates state, the design is broken.
3. **Have real concurrent contention tests proven it?** Two workers, two transactions, target database, verified timeout/deadlock/rollback behavior, and post-commit DB read-backs.

**Conclusion:** Apply `PESSIMISTIC_WRITE` when contended updates on a specific record must serialize—always paired with **clean transaction boundaries, domain invariants, tenant authorization, failure/retry policies, and real concurrent integration tests**. When lock waits become the bottleneck, benchmark against optimistic `@Version` or atomic conditional SQL under the exact same correctness rules and choose based on measured telemetry and operational resilience.
