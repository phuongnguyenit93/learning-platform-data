# How Repository, ORM, JDBC Driver, and Database Work Together

> **Chapter:** Persistence and ORM  
> **Module:** VALIDATION_TESTING_SCOPE_INTEGRATION_TEST  
> **Scope:** Learn how to design integration tests to verify real interactions between APIs, services, databases, messaging, and external dependencies. Practice JUnit, Spring TestContext, Testcontainers, fixtures, transactions, and data isolation to build a stable test suite in CI.

## Learning Objectives

After this lesson, you will be able to:

1. Describe the distinct roles of the **Repository**, **JPA/ORM provider**, **JDBC**, **connection pool**, **database engine**, and **transaction manager** along the data read/write path.
2. Explain why calling **repository.save(...)** does not mean SQL has executed, data has committed, or constraints have been verified.
3. Distinguish **persistence context/first-level cache**, dirty checking, flush, commit, lazy loading, and N+1 queries.
4. Identify which layer is responsible for unique constraints, foreign keys, locks, isolation, driver errors, and exception translation.
5. Write integration tests with **JUnit 5, Spring TestContext, MockMvc, Spring Data JPA, PostgreSQL, and Testcontainers** to observe both HTTP responses and actually persisted data.
6. Choose between **@DataJpaTest** or **@SpringBootTest**, build safe fixtures, verify transactions, and isolate data when running CI in parallel.

## 1. Central Question: From repository.save(...) to a PostgreSQL Row

Suppose the Inventory Service has a **stock reservation** business operation: a customer orders two items of a SKU that has three units remaining; the system must create a reservation and decrement available stock from three to one. In Spring Boot using JPA, the service code might simply look like:

~~~java
@Transactional
public ReservationResult reserve(CreateReservationCommand command) {
    Stock stock = stockRepository.findForUpdate(command.sku())
        .orElseThrow(() -> new SkuNotFoundException(command.sku()));

    stock.reserve(command.quantity());
    Reservation reservation = reservationRepository.save(
        new Reservation(command.orderId(), stock, command.quantity())
    );

    return ReservationResult.from(reservation);
}
~~~

Yet this short snippet raises several important questions for integration testing:

- Are **stockRepository** and **reservationRepository** SQL code that you wrote yourself, or does Spring Data generate their implementations?
- How does **Hibernate** know which columns in the `stock` table have changed?
- What does the **JDBC driver** handle when Hibernate wants to run an **UPDATE** or **INSERT** statement?
- When is the transaction opened, when is the connection acquired, and when do flush, commit, and release happen?
- Are the unique key on **order_id**, the foreign key to **stock**, and **CHECK(available >= 0)** checked in Java or PostgreSQL?
- If **save(...)** returns an object, but at commit time the database rejects it, what does the test need to verify?
- If two requests reserve the last unit of stock at the same time, does the repository automatically prevent overselling?

To answer these questions, we must first clearly distinguish each layer.

## 2. Persistence Layer Map

~~~mermaid
flowchart TD
    HTTP[HTTP API / Controller] --> S[Application Service / @Transactional]
    S --> R[Spring Data Repository interface / proxy]
    R --> E[JPA EntityManager]
    E --> H[ORM provider: Hibernate]
    H --> D[DataSource / HikariCP connection pool]
    D --> J[JDBC driver: PostgreSQL JDBC]
    J --> DB[(PostgreSQL server)]
    DB --> J
    J --> H
    H --> E
    E --> R
    R --> S
    S --> HTTP
~~~

The **Repository** is the data manipulation interface at the domain/application level. The **ORM** translates object/entity representations and JPA queries into SQL operations. The **JDBC driver** is the protocol bridge between Java and the database. The **Database engine** executes SQL, checks constraints, coordinates locks and transactions, and provides durable storage.

| Layer | Primary Responsibility | Example | What Not to Assume |
|---|---|---|---|
| **Controller / API** | Receive HTTP, validate input, return status/body | POST /v1/reservations | HTTP 201 alone does not prove the row committed correctly |
| **Application service** | Coordinate business logic and transaction boundaries | Check stock, write reservation | Does not replace database constraints or locks on its own |
| **Repository** | Query/save API for aggregates/entities | findById, save, findForUpdate | The interface is not a SQL driver |
| **JPA** | Persistence API specification for Java | EntityManager, @Entity, @Id | JPA is a specification, not a database |
| **Hibernate ORM** | JPA implementation: mapping, dirty checking, SQL generation, flush | INSERT/UPDATE/SELECT | Does not guarantee every query is efficient or automatically fix N+1 |
| **Spring transaction manager** | Set up/commit/rollback transactions per configuration | JpaTransactionManager | Does not span Kafka or out-of-process transactions by default |
| **DataSource / pool** | Manage connections for reuse and resource limits | HikariCP | A connection pool is not an ORM |
| **JDBC API/driver** | Send SQL/bind parameters/receive results, connect to PostgreSQL | org.postgresql.Driver | The driver does not decide business rules |
| **PostgreSQL** | Execute SQL, locks, isolation, constraints, indexes, commits | UNIQUE, FK, CHECK | The database does not know by default what HTTP status to return |

**A common point of confusion:** Many developers say "JPA calls the database". In reality, **JPA defines the API**, **Hibernate implements the ORM**, Hibernate uses **JDBC**, and the JDBC driver communicates over its wire protocol with PostgreSQL. A Spring Data JDBC application follows a different path (with no Hibernate persistence context); this lesson focuses on **Spring Data JPA + Hibernate**.

## 3. What Does a Data Read Go Through?

Suppose we have the method call:

~~~java
Optional<Stock> stock = stockRepository.findById("SKU-42");
~~~

A typical execution path:

1. **Spring Data JPA** provides a proxy/implementation for the repository interface.
2. The repository uses **EntityManager** to perform the entity lookup.
3. **Hibernate** checks the current **persistence context** to see if the entity for that key is already managed.
4. When it needs to query the database, Hibernate generates SQL matching the dialect and mapping.
5. Hibernate borrows a connection from the **DataSource/connection pool** (acquisition timing may vary depending on the transaction and provider strategy).
6. The **JDBC driver** sends the parameterized statement with bound values to PostgreSQL.
7. PostgreSQL uses an appropriate index/execution plan and returns rows to the driver.
8. Hibernate maps the rows into entity objects and manages entity state in the persistence context.
9. The repository returns **Optional<Stock>** to the service.

The SQL may look equivalent to:

~~~sql
SELECT s.sku, s.available, s.version
FROM stock s
WHERE s.sku = ?;
~~~

**There is not always a SELECT.** If the entity is already managed within the same persistence context, Hibernate can reuse the instance from the **first-level cache** without issuing a new SQL query. If the application enables a second-level cache or uses other queries/configurations, the path becomes even more complex. Therefore, you should observe actual SQL when you want to confirm query counts.

### 3.1. findById vs. getReferenceById

- **findById(id)** typically looks up the data immediately or returns empty if absent, depending on persistence context state.
- **getReferenceById(id)** can return a proxy/reference before a query is needed. When a property other than the ID is accessed, Hibernate then needs to load the data; if the session is already closed, **LazyInitializationException** may occur, or if the row does not exist, an entity-not-found error may be raised.

You should not check "whether a row exists" merely by calling **getReferenceById(...)** without accessing anything else. And do not infer from **no immediate SELECT upon invocation** that the database is unused in a test.

### 3.2. Repository Optional Is Not HTTP Optional

**Optional<Stock>** is a Java contract between the repository and the service. When the database has no row, the service usually must translate that into an appropriate business outcome, such as **404 SKU_NOT_FOUND** in the API. The repository does not decide the HTTP status on its own; the controller/advice is the final layer that maps errors.

## 4. A Data Write Is Not Simply repository.save()

The write path in Hibernate has three important phases:

**First — Operations on Java entities:** the application creates a new entity, mutates fields of a managed entity, and calls save/persist/merge as needed.

**Second — Flush:** the ORM synchronizes pending changes in the persistence context to the database using SQL. Flushing can happen before commit, before certain queries, or when explicitly calling **EntityManager.flush()**, depending on flush mode and logic.

**Third — Commit:** the transaction manager asks the database to commit. If no error occurs, changes are committed according to the transaction/database contract; other sessions/connections can observe them according to their isolation levels.

~~~mermaid
sequenceDiagram
    participant C as Controller
    participant S as @Transactional Service
    participant E as EntityManager/Hibernate
    participant J as JDBC Driver
    participant P as PostgreSQL
    C->>S: reserve(orderId, SKU, quantity)
    S->>E: findForUpdate(SKU)
    E->>J: SELECT ... FOR UPDATE
    J->>P: SQL + transaction
    P-->>S: Managed Stock
    S->>S: stock.reserve(quantity)
    S->>E: save(new Reservation)
    Note over E: Dirty checking / pending INSERT
    S-->>C: Service returns through transaction proxy
    E->>J: flush UPDATE / INSERT
    J->>P: execute SQL + constraints
    S->>P: COMMIT via transaction manager/JDBC
    P-->>C: Completion or exception
~~~

The diagram illustrates the conceptual order; it **does not guarantee the exact moment each INSERT/UPDATE is emitted**. For instance, an IDENTITY generation strategy may require an early INSERT to obtain the key, whereas a UUID can be assigned prior to insertion. For a **@Transactional** method invoked through a Spring proxy, the commit finishes before the proxy call returns successfully to the controller; if flush/commit fails, the controller may receive an exception instead of a successful result.

### 4.1. save, persist, merge, and dirty checking

For a new entity, Spring Data JPA **save(...)** typically uses **persist(...)**. For an entity considered existing, it typically uses **merge(...)**. How a new entity is detected depends on the ID/version/Persistable strategy and other configurations.

If **Stock** is already managed by Hibernate in the persistence context, you can write:

~~~java
Stock stock = stockRepository.findForUpdate(sku).orElseThrow();
stock.setAvailable(stock.getAvailable() - 2);
// Inside @Transactional, Hibernate can automatically issue UPDATE on flush.
~~~

You do not necessarily need to call **stockRepository.save(stock)** a second time for Hibernate to notice the changed field; **dirty checking** can handle that while the entity remains managed.

If the entity is **detached**, field changes are not automatically flushed through a new context. **merge** has different semantics from mutating a managed entity and may return a different managed instance. In integration tests, observe the SQL and final state rather than relying on a Java object already holding the new value.

### 4.2. saveAndFlush Is Not Commit

~~~java
reservationRepository.saveAndFlush(reservation);
~~~

**saveAndFlush** requests flushing pending changes to the database. It is useful when you want to catch many constraint violations earlier, but **flush does not mean commit**. A transaction can still roll back after a flush, and other transactions may not yet see uncommitted data.

PostgreSQL constraints can also be declared **DEFERRABLE** and checked only at commit or when reset; therefore, you cannot claim every database error will definitely surface at `saveAndFlush`. A test that merely calls `saveAndFlush` and reads the Java object does not guarantee that data has committed.

### 4.3. Failures Are Detected at Different Moments

| Issue | Where Might It Be Detected? | What the Test Should Verify |
|---|---|---|
| Negative input quantity | Bean Validation/controller or service | HTTP 400; do not hit DB unnecessarily |
| Entity field null for NOT NULL column | Bean Validation or DB on INSERT/flush | Proper error type and no partial row |
| Duplicate order_id | PostgreSQL UNIQUE during INSERT or commit if deferred | Return conflict per contract; do not decrement stock twice |
| Referenced SKU does not exist | PostgreSQL FK or service check | No orphaned reservation |
| available < 0 | Service invariant and CHECK constraint | Negative stock is never committed |
| Two transactions contend for one SKU | DB lock/isolation/optimistic version | No oversell; final state is correct |
| Connection dropped | JDBC driver/pool/transaction | Safe rollback/exception, no false success |

The ORM assists with mapping and checking some rules; **the database is the final line of defense** for invariants expressed as constraints/locks. Testing against real PostgreSQL helps uncover errors that H2 or mocked repositories can miss.

## 5. Persistence Context, Cache, and Lazy Loading

### 5.1. The Persistence Context Is Not the Database

A **Persistence context** is usually tied to an **EntityManager** within a transaction/request scope depending on configuration. It tracks the identity of managed entities and changes not yet flushed.

For example:

~~~java
Stock first = entityManager.find(Stock.class, "SKU-42");
Stock second = entityManager.find(Stock.class, "SKU-42");
assertSame(first, second);
~~~

Within the **same persistence context**, two lookups by the same entity key typically return the same instance. This **does not prove two SELECTs occurred**, nor does it **prove the database reflects a newly modified value**.

When a test wants to inspect real database state:

~~~java
entityManager.flush(); // Synchronize pending SQL, not yet committed.
entityManager.clear(); // Detach managed instances from persistence context.
Stock reloaded = entityManager.find(Stock.class, "SKU-42");
~~~

Using **flush + clear** avoids getting back an already-managed entity from the same context, though it may still read **uncommitted data within the current transaction**. To prove durable commit, you must finish the transaction and read from a different transaction/connection at an appropriate isolation level. Additionally, a `JdbcTemplate` query outside `EntityManager` bypasses the **first-level cache**, though if it runs in the same transaction it can still see uncommitted changes.

### 5.2. Lazy Loading and N+1

Suppose **Reservation** has a **@ManyToOne(fetch = LAZY)** association to `Stock`. An endpoint returning a list of 100 reservations and reading **reservation.getStock().getSku()** or another `Stock` field for each row can cause **N+1 queries**:

~~~text
1 query fetching 100 reservations
+ N queries loading associated stocks (depending on identity/cache and data)
~~~

The result is higher latency and more round trips, especially with a database over the network. An integration test should not only assert row counts; when performance is a requirement, observe **SQL count/query plan** and use an appropriate query: projection/DTO query, **JOIN FETCH**, `EntityGraph`, or controlled batching.

**Do not make every association EAGER** to "fix" N+1, as that can create huge queries, Cartesian products, or over-fetching. Measure real queries for the specific endpoint.

### 5.3. Open Session in View and LazyInitializationException

In Spring web applications, configurations like **Open EntityManager in View** can extend the lifetime of the persistence context into response rendering. When that happens, controller/JSON serialization can accidentally trigger SQL after the service transaction has finished.

If this mechanism is disabled or an entity is detached, accessing a lazy association outside a session can throw **LazyInitializationException**. HTTP integration tests can catch this error while returning JSON. A maintainable design is to **map entities to DTOs at the appropriate service/transaction boundary**, rather than returning the entire entity graph directly from a REST API.

When testing, set **spring.jpa.open-in-view** according to your project's actual setup rather than blindly enabling or disabling it without understanding the consequences. Do not put **@Transactional** on a test and accidentally keep a session open longer than in production, then conclude serialization is safe.

## 6. How Transaction Manager and JDBC Connections Coordinate

### 6.1. What Does @Transactional Actually Wrap?

With Spring Data JPA, Spring typically uses **JpaTransactionManager** in JPA-enabled applications. When invoking a Spring-managed service method with **@Transactional** through a proxy:

1. The transaction interceptor creates or joins a transaction according to propagation rules.
2. An `EntityManager` is bound to the appropriate execution scope; a connection may be acquired when SQL is needed.
3. Repositories called within the same transaction can share the persistence context/connection via Spring's synchronization mechanism.
4. When the method finishes, the interceptor decides to commit or roll back based on policy, exceptions, and transaction state.
5. Hibernate flushes necessary changes; JDBC sends SQL and commit/rollback to PostgreSQL.

~~~java
@Service
class ReservationService {
    @Transactional
    public ReservationResult reserve(CreateReservationCommand command) {
        // Query, lock, update stock, and write reservation.
    }
}
~~~

With Spring AOP proxies, an **internal self-invocation via `this.reserve(...)`** inside the same class normally **does not go through the proxy**, so transaction advice is not applied as when another bean invokes the method. Likewise, putting **@Transactional** on a non-Spring-managed method or calling it from a constructor may not behave as expected.

### 6.2. Default Rollback Does Not Cover Every Exception

In Spring declarative transactions, the default policy normally rolls back on **RuntimeException** and **Error**, and does not automatically roll back on every checked exception. You can configure **rollbackFor** or other rules.

~~~java
@Transactional(rollbackFor = PaymentGatewayCheckedException.class)
public void doSomething() throws PaymentGatewayCheckedException {
    // ...
}
~~~

This illustrates syntax; the exception and method must exist in your application. Integration tests must trigger the exact exception type actually thrown and observe the database state afterward, rather than only asserting an exception was thrown.

### 6.3. Spring Transactions Do Not Automatically Span Kafka and Other Services

A JPA transaction in Order Service does not automatically make PostgreSQL commit and Kafka publish an atomic transaction across two systems. If code writes to the DB successfully and then fails while sending to Kafka, there is a risk that data committed while the event never arrived.

For an **API → service → database → messaging** flow, consider **transactional outbox**, retries, and idempotent consumers per contract. Test separately:

- What did the database write after the request?
- Was the outbox row created within the same DB transaction?
- When does the publisher send the event to the broker?
- How many times did the consumer process it, and did it write duplicates?

A test that only calls **repository.save(...)** and inspects the entity does not prove a Kafka consumer or target system was updated.

### 6.4. Isolation and Locks

JPA provides locking APIs such as **LockModeType.PESSIMISTIC_WRITE** or **OPTIMISTIC**. What actually happens at the database depends on dialect, isolation level, transaction, and engine.

| Mechanism | Meaning | Evidence Needed in Tests |
|---|---|---|
| **PESSIMISTIC_WRITE** | Request an appropriate lock when reading/modifying data in a transaction | Two competing requests do not corrupt stock updates |
| **@Version optimistic locking** | Use a version check when updating a managed entity | Conflicting concurrent updates are detected/resolved |
| **DB unique constraint** | No two rows share the same business key | Duplicate commands do not create two reservations |
| **CHECK available >= 0** | Prevent negative stock in the DB | Races/errors still never commit negative values |
| **Transaction isolation** | Defines visibility of data versions and concurrent phenomena | Scenarios with two real connections/transactions, not a single thread |

**Read-then-write across two separate transactions** can break invariants even when repository methods work properly in isolation. To test concurrency, you must trigger **two genuinely near-simultaneous requests/transactions** and assert final state; two sequential calls are insufficient evidence.

## 7. Example Application: Reserving Stock with Spring Data JPA and PostgreSQL

### 7.1. Chosen Business Contract

Let us build a consistent example to observe the layers:

~~~http
POST /v1/reservations
Content-Type: application/json

{
  "orderId": "ORD-101",
  "sku": "SKU-42",
  "quantity": 2
}
~~~

Rules for the **example**:

1. SKU exists and **available >= quantity > 0**: reserve stock, decrement `available`, create a reservation with status **RESERVED**, return **201**.
2. SKU does not exist: return **404 SKU_NOT_FOUND**; do not create a reservation.
3. Insufficient stock: return **409 OUT_OF_STOCK**; do not decrement stock and do not create a reservation.
4. Each **orderId** can have at most one reservation; the database has a unique constraint. The minimal example does not yet implement an idempotent retry policy; an explicit business rule must be added to return **200/409** on duplicate requests.
5. A reservation must execute within **a single transaction**: never commit a stock decrement without a reservation or vice versa.

Distinguish the **business invariant** from the implementation mechanism:

~~~text
Before: stock.available = 3, reservations(orderId=ORD-101) = 0
Action: POST reserve quantity = 2
After:  stock.available = 1, reservations(orderId=ORD-101) = 1
~~~

The final thing to test is the **committed state**, not merely the response object.

### 7.2. Schema via Migration

Assume the application manages schema with **Flyway** or **Liquibase**, using PostgreSQL:

~~~sql
CREATE TABLE stock (
    sku VARCHAR(100) PRIMARY KEY,
    available INTEGER NOT NULL CHECK (available >= 0),
    version BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE reservations (
    reservation_id UUID PRIMARY KEY,
    order_id VARCHAR(100) NOT NULL UNIQUE,
    sku VARCHAR(100) NOT NULL REFERENCES stock(sku),
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    status VARCHAR(24) NOT NULL
        CHECK (status IN ('RESERVED'))
);

CREATE INDEX idx_reservations_sku ON reservations(sku);
~~~

**Design constraints:**

- **stock.sku** is the primary key.
- **reservations.sku** is a foreign key; a reservation cannot point to a missing stock row.
- **order_id UNIQUE** is the last line of defense against duplicate business keys.
- **available >= 0** and **quantity > 0** remain protected even if a code path bypasses service validation.
- **version** illustrates optimistic versioning, even though the service below chooses **PESSIMISTIC_WRITE** to serialize stock updates.

In a real project, do not default to **spring.jpa.hibernate.ddl-auto=create-drop** and skip migrations. Integration tests are valuable because they use the **same migration-built schema and database dialect expected in production**.

### 7.3. Stock Entity and Dirty Checking

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "stock")
class Stock {

    @Id
    @Column(name = "sku", length = 100, nullable = false)
    private String sku;

    @Column(name = "available", nullable = false)
    private int available;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Stock() {
        // JPA requires a constructor accessible to the provider.
    }

    Stock(String sku, int available) {
        this.sku = sku;
        this.available = available;
    }

    String getSku() {
        return sku;
    }

    int getAvailable() {
        return available;
    }

    void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException(
                "Quantity must be positive"
            );
        }
        if (available < quantity) {
            throw new OutOfStockException(sku);
        }
        available -= quantity;
    }
}
~~~

In this example, **Stock** is an entity managed by Hibernate after being queried from the repository. When calling **stock.reserve(2)** inside a transaction, Hibernate detects that **available** changed and emits an **UPDATE** on flush. Calling **save(stock)** is unnecessary as long as the entity stays managed.

**@Version** normally helps Hibernate check versions during updates; SQL and version increment details depend on the provider and lock mode. If multiple transactions concurrently modify an entity without proper protection, optimistic conflicts can arise. Subsequent tests must verify concurrency directly; never use a single request to claim a locking strategy is sufficient.

### 7.4. Reservation Entity and Lazy Association

~~~java
import java.util.UUID;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.Table;

enum ReservationStatus {
    RESERVED
}

@Entity
@Table(name = "reservations")
class Reservation {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    @Column(name = "reservation_id", nullable = false)
    private UUID reservationId;

    @Column(name = "order_id", nullable = false, unique = true)
    private String orderId;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "sku", nullable = false)
    private Stock stock;

    @Column(name = "quantity", nullable = false)
    private int quantity;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private ReservationStatus status;

    protected Reservation() {}

    Reservation(String orderId, Stock stock, int quantity) {
        this.orderId = orderId;
        this.stock = stock;
        this.quantity = quantity;
        this.status = ReservationStatus.RESERVED;
    }

    UUID getReservationId() { return reservationId; }
    String getOrderId() { return orderId; }
    Stock getStock() { return stock; }
    int getQuantity() { return quantity; }
    ReservationStatus getStatus() { return status; }
}
~~~

**@ManyToOne(fetch = LAZY)** represents the relationship at the object level. In the database, this relationship is the **reservations.sku column** and a foreign key to **stock.sku**. Hibernate decides when to load the related `Stock` based on access/fetch graph behavior, while PostgreSQL decides whether a given FK value is allowed to commit.

**Do not return JPA entities directly over HTTP** in this example. Dedicated DTOs avoid lazy loading during JSON serialization, circular references, and accidentally exposing internal columns.

### 7.5. Spring Data Repository Interfaces

~~~java
import java.util.Optional;
import java.util.UUID;

import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

interface StockRepository extends JpaRepository<Stock, String> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select s from Stock s where s.sku = :sku")
    Optional<Stock> findForUpdate(@Param("sku") String sku);
}

interface ReservationRepository
        extends JpaRepository<Reservation, UUID> {

    long countByOrderId(String orderId);
}
~~~

You do not write implementations for **StockRepository** or **ReservationRepository** manually: Spring Data JPA generates proxies/implementations from the interfaces. The **@Query** in this example is **JPQL using entity `Stock` and property `s.sku`**, not direct SQL using table names.

When **findForUpdate(...)** is called, Hibernate translates the query and lock mode into SQL matching the PostgreSQL dialect. For many queries, this produces **FOR UPDATE** or an equivalent lock clause. Tests aiming to prove actual locking must run **two concurrent transactions/connections** rather than merely checking that the annotation exists.

### 7.6. Application Service as Transaction Boundary

~~~java
import java.util.UUID;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record CreateReservationCommand(
    String orderId, String sku, int quantity
) {}

record ReservationResult(
    UUID reservationId,
    String orderId,
    String sku,
    int quantity,
    String status
) {}

class OutOfStockException extends RuntimeException {
    OutOfStockException(String sku) {
        super("Insufficient stock for SKU: " + sku);
    }
}

class SkuNotFoundException extends RuntimeException {
    SkuNotFoundException(String sku) {
        super("SKU not found: " + sku);
    }
}

@Service
class ReservationService {
    private final StockRepository stocks;
    private final ReservationRepository reservations;

    ReservationService(
            StockRepository stocks,
            ReservationRepository reservations) {
        this.stocks = stocks;
        this.reservations = reservations;
    }

    @Transactional
    public ReservationResult reserve(CreateReservationCommand command) {
        Stock stock = stocks.findForUpdate(command.sku())
            .orElseThrow(
                () -> new SkuNotFoundException(command.sku())
            );

        stock.reserve(command.quantity());
        Reservation reservation = reservations.save(
            new Reservation(
                command.orderId(),
                stock,
                command.quantity()
            )
        );

        return new ReservationResult(
            reservation.getReservationId(),
            reservation.getOrderId(),
            stock.getSku(),
            reservation.getQuantity(),
            reservation.getStatus().name()
        );
    }
}
~~~

**Why put this logic in the service?**

- The transaction encompasses both updating **Stock** and creating **Reservation**.
- The repository is not the place to define 201/409 responses.
- The entity method **reserve(...)** protects basic quantity invariants.
- PostgreSQL further protects invariants using CHECK/UNIQUE/FK and real locks.

**Illustrative limitation:** The method does not yet implement idempotent behavior for **duplicate orderId**. The UNIQUE constraint can reject the INSERT on flush/commit; if the API should return **409 IDEMPOTENCY_CONFLICT** or the existing reservation, you must add concurrency-safe handling and explicit exception mapping. Do not assume this snippet guarantees safe retries merely because a unique key exists.

### 7.7. Controller, Validation, and HTTP Error Mapping

~~~java
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.bind.annotation.RestControllerAdvice;

record ReservationRequest(
        @NotBlank String orderId,
        @NotBlank String sku,
        @Positive int quantity
) {}

record ApiError(String code, String message) {}

@RestController
@RequestMapping("/v1/reservations")
class ReservationController {
    private final ReservationService service;

    ReservationController(ReservationService service) {
        this.service = service;
    }

    @PostMapping
    ResponseEntity<ReservationResult> reserve(
            @Valid @RequestBody ReservationRequest request) {
        var command = new CreateReservationCommand(
            request.orderId(),
            request.sku(),
            request.quantity()
        );
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .body(service.reserve(command));
    }
}

@RestControllerAdvice
class ReservationErrorAdvice {
    @ExceptionHandler(SkuNotFoundException.class)
    ResponseEntity<ApiError> notFound(SkuNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(new ApiError("SKU_NOT_FOUND", ex.getMessage()));
    }

    @ExceptionHandler(OutOfStockException.class)
    ResponseEntity<ApiError> noStock(OutOfStockException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(new ApiError("OUT_OF_STOCK", ex.getMessage()));
    }
}
~~~

The controller assumes the application includes a **Bean Validation provider**, such as the Spring Boot validation starter compatible with Jakarta Validation. **@Positive** rejects `quantity=0` or negative values; with a primitive `int`, an omitted field defaults to `0` and is also rejected.

The controller **has no direct awareness of the JDBC driver or UPDATE statements**. If **ReservationService.reserve(...)** succeeds through the transaction proxy, the controller receives a constructed DTO and returns `201`. Errors during commit or database locking propagate back to the controller/advice; hence tests must read the real database to verify outcomes.

## 8. Integration Test Across API → ORM → JDBC → PostgreSQL

### 8.1. Assumed Structure and Dependencies

The example uses:

- **JUnit Jupiter** to define tests and lifecycle.
- **@SpringBootTest** to load controllers, services, repositories, Hibernate, and DataSource.
- **@AutoConfigureMockMvc** to dispatch requests through Spring MVC inside the test JVM.
- **Testcontainers PostgreSQL** to run a real engine and dynamically supply JDBC URL/username/password.
- **JdbcTemplate** to seed fixtures and **read back from the database directly**, avoiding confusion with entities cached in the persistence context.
- Real migrations creating the two tables described; if the app checks mappings with **ddl-auto=validate**, ensure mappings and migrations are compatible.

~~~text
src/
 ├─ main/java/                   # Controller, service, entities, repositories
 ├─ main/resources/db/migration/ # Application-managed migrations
 └─ integrationTest/java/       # ReservationPersistenceIT
~~~

If a project places integration tests in **src/integrationTest/java**, Gradle needs a separate source set or JVM Test Suite configured with Spring/JUnit/Testcontainers dependencies. If **src/test/java** is used, the default test task typically runs that test. The source set location does not make a test an integration test; **evidence of real interaction** defines its scope.

### 8.2. Test Class with Isolated Fixtures

~~~java
import java.util.Map;
import java.util.UUID;

import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@Testcontainers
@SpringBootTest
@AutoConfigureMockMvc
class ReservationPersistenceIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add(
            "spring.datasource.url",
            postgres::getJdbcUrl
        );
        registry.add(
            "spring.datasource.username",
            postgres::getUsername
        );
        registry.add(
            "spring.datasource.password",
            postgres::getPassword
        );
    }

    @Autowired MockMvc mvc;
    @Autowired JdbcTemplate jdbc;
    @Autowired ObjectMapper json;

    private final String suffix = UUID.randomUUID().toString();
    private final String sku = "SKU-IT-" + suffix;
    private final String orderId = "ORD-IT-" + suffix;

    @BeforeEach
    void seedStock() {
        jdbc.update(
            """
            INSERT INTO stock(sku, available, version)
            VALUES (?, ?, 0)
            """,
            sku, 3
        );
    }

    @AfterEach
    void cleanRowsOwnedByTest() {
        // Delete child before parent to satisfy FK reservations.sku.
        jdbc.update(
            "DELETE FROM reservations WHERE order_id = ?",
            orderId
        );
        jdbc.update(
            "DELETE FROM stock WHERE sku = ?",
            sku
        );
    }

    private int available() {
        return jdbc.queryForObject(
            "SELECT available FROM stock WHERE sku = ?",
            Integer.class, sku
        );
    }

    private int reservationCount() {
        return jdbc.queryForObject(
            """
            SELECT count(*)
            FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
    }

    @Test
    void successfulReservationUpdatesTwoTables() throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 2
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isCreated())
            .andExpect(jsonPath("$.reservationId").isNotEmpty())
            .andExpect(jsonPath("$.status").value("RESERVED"))
            .andExpect(jsonPath("$.orderId").value(orderId))
            .andExpect(jsonPath("$.sku").value(sku));

        // Read PostgreSQL directly after the @Transactional call.
        assertEquals(1, available());
        assertEquals(1, reservationCount());

        Integer quantity = jdbc.queryForObject(
            """
            SELECT quantity FROM reservations
            WHERE order_id = ?
            """,
            Integer.class, orderId
        );
        assertEquals(2, quantity);
    }

    @Test
    void insufficientStockLeavesDatabaseUnchanged()
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 4
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isConflict())
            .andExpect(jsonPath("$.code").value("OUT_OF_STOCK"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void missingSkuDoesNotCreateReservation() throws Exception {
        String missingSku = "MISSING-" + suffix;
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", missingSku,
            "quantity", 1
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isNotFound())
            .andExpect(jsonPath("$.code").value("SKU_NOT_FOUND"));

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }

    @Test
    void invalidQuantityIsRejectedBeforeDatabaseWrite()
            throws Exception {
        String body = json.writeValueAsString(Map.of(
            "orderId", orderId,
            "sku", sku,
            "quantity", 0
        ));

        mvc.perform(
                post("/v1/reservations")
                    .contentType(MediaType.APPLICATION_JSON)
                    .content(body)
            )
            .andExpect(status().isBadRequest());

        assertEquals(3, available());
        assertEquals(0, reservationCount());
    }
}
~~~

**Technical note:** The example assumes JPA entities/repositories, controller, service, PostgreSQL driver, migrations, and Bean Validation are configured. Imports and dependencies may differ by Spring Boot/Testcontainers major version; this is an **educational integration pattern inside an existing project**, not a complete standalone build without production components.

### 8.3. Why Assert the Database with JdbcTemplate?

When the test invokes **mvc.perform(...)**, Spring MVC dispatches the request to the real service. **ReservationService.reserve(...)** is wrapped by a Spring transaction proxy. In the illustrated setup, the test method is **not** annotated with **@Transactional**, so the service transaction completes during the request call.

Then **JdbcTemplate** reads the actual state from the database:

- **available = 1** proves the stock decrement was applied by SQL.
- **count = 1** proves a real reservation exists.
- **quantity = 2** proves the record holds the right data, not just that it exists.
- On error paths, **unchanged available** and **count=0** prove there were no partial writes.

This is stronger than merely asserting HTTP 201. Moreover, **JdbcTemplate** avoids accidentally receiving a managed entity from Hibernate's first-level cache.

**Transaction note:** If you put **@Transactional** on the test class when using same-thread MockMvc, the request/service can join the test transaction. A JDBC read inside the same transaction would still see **uncommitted data**, and post-test rollback would erase the result. To verify commit, separate transaction boundaries or use a test without a test-managed transaction as shown above.

### 8.4. Why Not Mock Repositories in This Lesson?

If you write:

~~~java
when(stockRepository.findForUpdate("SKU-42"))
    .thenReturn(Optional.of(new Stock("SKU-42", 3)));
~~~

then there is no SQL, no PostgreSQL lock, no FK/unique constraint, no Hibernate dirty checking, and no real JDBC driver. Such a test can be useful for service logic, but **it does not test the persistence coordination** targeted by this lesson.

### 8.5. Why Is It Still an Integration Test When Using MockMvc?

**MockMvc** does not open a TCP listener; it passes through the Spring MVC servlet stack inside the test process. However, the controller, service, transaction manager, repositories, Hibernate, JDBC pool/driver, and **PostgreSQL in Testcontainers** are all real application components.

If your goal also covers sockets, TLS, proxies, network timeouts, or another service calling the API over the network, use **@SpringBootTest(webEnvironment = RANDOM_PORT)** with a real HTTP client and appropriate topology. Merely swapping MockMvc for an HTTP client does not turn a mocked database into a real one, nor does it test a Kafka consumer.

## 9. @DataJpaTest: A Slice for Repository, ORM, and Database

When the goal is solely to verify mappings, SQL, entity relationships, or repository queries, loading web controllers and the entire application can be unnecessary overhead. **@DataJpaTest** is a Spring Boot test slice focused on JPA, EntityManager, and repositories.

### 9.1. Choosing Scope Based on the Question Being Proven

| Question | @DataJpaTest | @SpringBootTest + MockMvc |
|---|---|---|
| Do entity mappings match the PostgreSQL schema? | Suitable | Also possible, heavier |
| Do repository JPQL/derived queries return the right data? | Suitable | Also possible |
| Are database FK, UNIQUE, and CHECK active? | Suitable if using a real DB and proper flush/commit | Suitable |
| Does Spring MVC map business errors to 409? | Does not test HTTP controllers | Suitable |
| Does a @Transactional service create reservation and decrement stock together? | Requires importing specific services/config; not all beans auto-loaded | Suitable |
| Does a full HTTP request leave real data after commit? | No web stack in default slice | Suitable |
| Does a real Kafka consumer process events? | Outside slice scope | Only suitable when real broker/consumer is configured |

### 9.2. Use Real PostgreSQL, Avoid Silent Datasource Replacement

A JPA slice example:

~~~java
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.TestEntityManager;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
    replace = AutoConfigureTestDatabase.Replace.NONE
)
class StockRepositoryJpaIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
        new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void datasource(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired TestEntityManager em;
    @Autowired StockRepository stocks;

    @Test
    void repositoryReadsMappedStockFromRealPostgres() {
        String sku = "SKU-JPA-" + UUID.randomUUID();
        em.persistAndFlush(new Stock(sku, 3));
        em.clear(); // Bypass first-level cache before re-reading.

        Stock loaded = stocks.findById(sku).orElseThrow();
        assertEquals(3, loaded.getAvailable());
    }
}
~~~

Meaning:

- **@DataJpaTest** creates a JPA-focused context without automatically loading application controllers or services.
- **@AutoConfigureTestDatabase(replace=NONE)** ensures an embedded database does not replace the configured datasource in the example.
- **@DynamicPropertySource** passes the JDBC URL/port allocated by Testcontainers.
- **TestEntityManager.persistAndFlush(...)** inserts the row via Hibernate/JDBC on PostgreSQL.
- **em.clear()** evicts the entity from the first-level cache so the subsequent **findById** may query the database again.

**Important limitation:** `@DataJpaTest` normally runs each test inside a **test-managed transaction that rolls back after the test**. The example above checks repository/mapping and SQL execution within that transaction; it **does not prove the row committed and remains visible to another transaction**.

To test commits, locks across multiple connections, or independent service data, design explicit transaction boundaries—for instance using **@SpringBootTest** without a test-managed transaction, or test transaction utilities like **TestTransaction** where truly appropriate. Do not sprinkle **@Commit** indiscriminately, as that leaves fixtures in a shared database.

### 9.3. Risks of Using an Embedded Database Instead of PostgreSQL

Some JPA tests run very fast with H2/HSQL/Derby, but they are not fully equivalent to PostgreSQL regarding:

- Data types such as **UUID, JSONB, ARRAY, TIMESTAMPTZ**, and generated columns.
- Sequence/identity behavior, SQL dialect, reserved keywords, and quoting.
- Lock syntax, isolation, transaction, and deadlock semantics.
- Indexes, operators, query plans, and constraint deferral.
- Vendor-specific migrations, extensions, and triggers.

Not every integration test requires real PostgreSQL, but when the goal is verifying **ORM + JDBC driver + database engine work together properly**, test against the engine matching production. A test running on H2 cannot claim it verified the PostgreSQL JDBC driver.

### 9.4. @ServiceConnection as an Alternative in Supported Spring Boot Versions

In Spring Boot versions with supporting Testcontainers integration, you can annotate the container with **@ServiceConnection** so Boot generates **connection details** instead of declaring every URL property in **@DynamicPropertySource**:

~~~java
@Container
@ServiceConnection
static PostgreSQLContainer<?> postgres =
    new PostgreSQLContainer<>("postgres:16-alpine");
~~~

This snippet illustrates configuration only; it requires importing **@ServiceConnection**, Testcontainers, and the corresponding Spring Boot integration dependency. Do not mix conflicting **@ServiceConnection** and **@DynamicPropertySource** configs for the same datasource without knowing precedence. Regardless of approach, the container lifecycle must align with the **Spring TestContext cache**.

## 10. Observing SQL, JDBC Connections, and Hibernate Behavior

### 10.1. Enable SQL Logging Deliberately

In a test profile, you can enable Hibernate logging levels matching your version:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.open-in-view=false
~~~

With Hibernate 6, the **org.hibernate.orm.jdbc.bind** logger helps observe parameter bindings. Logger names differ across major versions. **TRACE** can expose bound values; enable it only in safe test environments and never log credentials, tokens, or real user data.

**ddl-auto=validate** lets Hibernate catch certain entity/schema mismatches at startup. It does not replace migration tests, does not check all constraints/indexes/performance, and does not create missing tables. If the app uses Flyway, configure migrations to run before validation.

### 10.2. Reading SQL to Spot the Right Kind of Bug

Suppose the service runs:

~~~java
Stock stock = stocks.findForUpdate(sku).orElseThrow();
stock.reserve(2);
reservations.save(new Reservation(orderId, stock, 2));
~~~

Clues to look for in logs/traces:

1. Does the stock query include a lock?
2. Does Hibernate emit **UPDATE stock SET available=?, version=? ...** on flush?
3. Is there an **INSERT INTO reservations(...)**?
4. Do bound parameters carry the right `SKU`, `orderId`, and `quantity` values?
5. When the database rejects UNIQUE/FK/CHECK, what are the SQLState and Spring exception translation?
6. Did the transaction commit or roll back? Were there any connection leaks or connection pool timeouts?

Do not write tests tightly coupled to **exact SQL strings generated by Hibernate** unless that is specifically what is under test. SQL can change across provider versions, mappings, and dialects while remaining functionally equivalent. For correctness, prefer asserting **final state and constraints**; use SQL inspection for diagnosis or dedicated query-count/performance checks.

### 10.3. Hibernate Statistics and N+1 Tests

If you suspect N+1 queries, you can enable Hibernate statistics in the test profile:

~~~properties
spring.jpa.properties.hibernate.generate_statistics=true
~~~

Then observe statement counts or entity fetch counts in a scenario with a known fixture. **Statistics add overhead**, so they do not need to be enabled across all CI jobs. If multiple tests run in parallel against the same `SessionFactory`, aggregate counters can include activity from other tests; choose an appropriate isolation scope and avoid assertions sensitive to uncontrolled concurrency.

Include at least one test checking list endpoints with sufficiently rich data so SQL counts grow with `N`. A test with only a single reservation cannot reveal a meaningful N+1 problem.

### 10.4. JDBC Driver and Connection Pool Are Not "One Fixed Connection"

**HikariCP** is a common connection pool in Spring Boot. A **DataSource** hands out connections when code needs to talk to the database; concurrent transactions need multiple connections or wait on the pool. The **PostgreSQL JDBC driver** implements the JDBC API to communicate with the server.

Common failure modes:

| Symptom | Component to Inspect | Example Cause |
|---|---|---|
| **Connection refused** | Testcontainers lifecycle, host/port, JDBC URL | Context cache holds URL of a stopped container |
| **Connection is not available / timeout** | Hikari pool, transaction duration | Pool exhausted due to slow queries, leaks, or long transactions |
| **Relation does not exist** | Migrations, schema, datasource | Connected to wrong database/schema or migrations did not run |
| **Column does not exist** | Entity mapping and migrations | `@Column` does not match the actual table |
| **Could not extract ResultSet** | JDBC driver/result mapping | Incompatible data types or malformed SQL |
| **Hibernate ConstraintViolationException** | DB constraints and SQL flush | UNIQUE/FK/CHECK violated |
| **LazyInitializationException** | Hibernate session/persistence context | Accessing lazy association after session closed |
| **Deadlock detected / lock timeout** | DB locks, isolation, update order | Two transactions contend for resources in opposite orders |

**A note on exceptions:** **Hibernate `ConstraintViolationException`** (a persistence error) is not **jakarta.validation.ConstraintViolationException** (Bean Validation); despite similar names, they originate at different layers. Spring may translate `SQLException`/JPA exceptions into the **DataAccessException** hierarchy, though the exact subtype depends on the scenario and translator.

## 11. Testing Commonly Missed Boundaries

### 11.1. UNIQUE Protects Data but Is Insufficient for Idempotency

A business key like **orderId** is marked unique to prevent storing two reservations for the same order. However, duplicate requests happen when clients retry after timeouts:

~~~text
Request #1: DB commits reservation successfully,
            but HTTP response is lost.
Request #2: same orderId/sku/quantity.
~~~

If the service simply tries to INSERT again, PostgreSQL rejects it via UNIQUE. Data is not duplicated, yet the client may receive an unexpected server error. Full idempotency typically requires:

- Explicitly defining the idempotency key and which request fields identify "the same command".
- Returning the same stored result when a retry has an equivalent payload.
- Rejecting per contract when the key matches but the payload differs.
- Surviving two requests with the same key **arriving concurrently**, not just checking `exists` then inserting in a racy way.
- Verifying after commit errors/timeouts that no duplicate side effects occurred.

**Strong test:** send the first request through the real API, resend with the same key, verify `reservationId` and stock quantity do not change a second time; then retry the same key with a different payload. Do not merely assert `repository.countByOrderId=1` without verifying the retry request finished properly.

### 11.2. Testing True Rollback: Two Operations Must Share One Transaction

To verify rollback when inserting a reservation fails, you need a reproducible failure point, such as a unique constraint violation **after** the `Stock` entity was modified in the transaction.

Illustrative scenario:

~~~gherkin
Scenario: Failure to write reservation does not lose stock
  Given SKU-A has available = 3
  And orderId ORD-DUP already has a valid reservation
  When a new request triggers a UNIQUE order_id error while reserving stock
  Then the system returns the error defined in the contract
  And available for SKU-A is not decremented by the failed attempt
  And no new reservation is committed
~~~

This is a **design target**, not a test already implemented by the minimal service in Section 7. You need exception mapping and a **business-consistent fixture**: the existing reservation must match stock and reservation history. In JPA, errors may appear only at **flush/commit**, so you cannot test rollback by assuming `save()` always throws immediately.

### 11.3. Testing Two Requests Competing for Stock

Seed **available=1** for a SKU, then send two requests with **different orderIds but the same SKU** across two independent transactions/connections:

~~~text
Request A ───────┐
                 ├── stock SKU-X (available = 1)
Request B ───────┘
~~~

Expectations per the reservation contract:

- **Only one** request reserves stock successfully.
- **Only one** reservation is committed.
- **available=0**, never negative.
- The other request is rejected per contract, or retried/resolved cleanly if optimistic locking is used.

For the test to be valid:

1. Use a **barrier/latch in the test harness** or controlled orchestration to create real overlap, rather than vague sleeps in production code.
2. Do not wrap both requests in a single test-managed transaction.
3. Ensure the database connection pool has enough connections to run concurrently.
4. Wait for **both** requests to finish, including controlled failures.
5. Check **final state** from the real DB, not just HTTP 201 counts.

If using pessimistic locks, the second transaction may wait for the first; if using `@Version`, the second transaction may hit an optimistic conflict. Choose error mapping/timeouts/retries to match your contract; do not assume every strategy returns the same HTTP status.

### 11.4. Testing ORM Relationships Is More Than a Successful INSERT

When **Reservation.stock** is **@ManyToOne(fetch=LAZY)**, tests should examine:

- Does the database reject a reservation for a missing SKU?
- When querying a reservation, when does stock load, and does it cause N+1?
- When returning a DTO, does Hibernate attempt lazy loading outside the transaction?
- Does deleting a stock item with reservations get rejected by FK or cascade as designed?
- If **cascade=REMOVE** is set, is that truly the desired business behavior?

Especially in financial/order systems, unintended cascade deletes can destroy history. Both ORM mappings and database FKs shape the outcome; tests must protect data integrity invariants.

## 12. Fixtures: Building Business State Instead of Just Seeding Rows

### 12.1. Given State Must Be Consistent

Avoid a generic **prepareData()** fixture that inserts 100 rows and forces tests to guess which ones matter. For stock reservation, name the states explicitly:

| Fixture | Preconditions | Scenario |
|---|---|---|
| **Stock has three remaining** | SKU exists, available=3, no reservation for new order | Reserving quantity=3 succeeds |
| **Insufficient stock** | SKU exists, available=1 | Reserving quantity=2 fails with no partial write |
| **Missing SKU** | No matching stock row | 404 SKU_NOT_FOUND |
| **Existing reservation** | `orderId` has row, stock reflects reserved units | Retry same key or payload conflict |
| **Rolled-back transaction** | Initial stock deterministic, controlled fault trigger | No half-committed transaction |
| **Two orders competing for one SKU** | One SKU available=1, two distinct new orderIds | No oversell under concurrency |
| **Pending event** | Proper outbox/inbox/DB state | Publisher/consumer processes properly via real Kafka |

Two fixtures—**SKU does not exist** and **SKU exists with available=0**—represent different states. Their requests may return **404** and **409** respectively. Sharing a vague "unavailableStock" helper without distinguishing them makes it hard for tests to pinpoint logic bugs.

### 12.2. Protecting Data via Unique IDs and Ordered Cleanup

Each test should generate isolated **SKU/orderId** values prefixed by test run and UUID:

~~~java
String testId = UUID.randomUUID().toString();
String sku = "SKU-IT-" + testId;
String orderId = "ORD-IT-" + testId;
~~~

Given the FK relationship **reservations.sku → stock.sku**, delete reservations before stock; if other child tables exist (outbox, reservation items, audit), clean up all tables touched by the test. Never **TRUNCATE** shared tables when tests or pipelines can run in parallel.

**Retry scenarios** are an intentional exception: retries must reuse the **same orderId** per contract; generating a fresh UUID for the retry accidentally tests two independent commands instead of idempotency.

### 12.3. Should Fixtures Be Seeded via Repository or JDBC?

| Seeding Approach | Benefits | Drawbacks |
|---|---|---|
| **Repository.save(...)** | Close to domain API; exercises real entity/mapping | May delay SQL, trigger entity callbacks/cascades, needs flush/transaction |
| **EntityManager.persist(...)** | Controls persistence context, flush/clear | Easy to trip over first-level cache and test transactions during assertions |
| **JdbcTemplate/JDBC SQL** | Fast, direct, deterministic real rows | Bypasses entity callbacks/ORM; SQL must track schema changes |
| **@Sql scripts** | Reusable fixtures organized by test phase | Requires managing transactions, script order, namespaces |
| **API setup** | Builds state through real business path | Can be slow and couples Given to multiple services |
| **Dedicated snapshot/container/schema** | Strong isolation, easy full reset | Resource-heavy, requires lifecycle management |

**How to choose:** If a test verifies **repository mappings**, using JPA to create and read data can make sense. If a test verifies **HTTP/service → ORM**, seeding Given via JDBC and running When through the ORM helps separate failure causes: setup does not rely on the very repository logic under test.

There is no rule that "all fixtures must use JDBC"; what matters is knowing **which path builds Given** and avoiding accidental reuse of managed objects when inspecting real database state.

### 12.4. Real Datasource, Yet Data May Still Be Uncommitted

If a fixture is seeded inside an uncommitted transaction, a service using a separate transaction/connection may **not see** the row due to isolation. A "SKU_NOT_FOUND" failure when the test thought it seeded stock may not be a repository bug, but a **test setup transaction boundary issue**.

This happens especially often with **RANDOM_PORT**:

- The JUnit test seeds a row inside an uncommitted test-managed transaction.
- The web server handles the request on another thread and transaction.
- Under default isolation, the service query does not see the row.
- The test fails even though SQL/ORM code works fine.

Seed with controlled autocommit operations, complete the fixture transaction before the request, or use appropriate transaction utilities. When specifically testing **uncommitted visibility**, build a dedicated isolation scenario with two explicit connections.

## 13. Spring TestContext, Testcontainers, and CI Strategy

### 13.1. Context and Container Lifecycles Must Align

**Spring TestContext** caches `ApplicationContext` instances across test classes with equivalent configurations. If a cached context holds a **DataSource/JDBC URL** pointing to a class-scoped PostgreSQL container that has already stopped, subsequent classes can hit **connection refused**.

Options:

1. Keep the container alive for the full scope of the shared context/suite.
2. Ensure classes with separate containers do not inadvertently reuse a context holding stale connection details.
3. Use **@DirtiesContext** deliberately when context eviction is genuinely needed, understanding it does not automatically wipe PostgreSQL data and adds startup overhead.
4. Isolate schemas/data inside a shared container when multiple tests run concurrently.

**Do not** assume a shared container gives every test a clean database. It is simply a test-managed real database; committed rows remain until cleaned up or reset.

### 13.2. Differences Between Local Tests, CI, and Production Databases

| Condition | Developer Laptop | CI Runner | Production |
|---|---|---|---|
| Database | Can run PostgreSQL Testcontainers | Requires allowed Docker/container runtime | Real PostgreSQL, long-lived data |
| Resources | CPU/RAM vary by machine | CPU/RAM may be shared and constrained | Has autoscaling and dedicated operational limits |
| Migrations | Runs current source version | Must reproduce cleanly from scratch | May migrate schemas holding years of data |
| Connection pool | Typically low concurrency | May run multiple test workers | Tuned to load and DB limits |
| Isolation | Distinct IDs or test schemas | Per-job namespaces/schemas/containers | Real transactions, tenants, and row-level policies |
| Failure visibility | IDE, SQL console | Log artifacts, JUnit XML, container logs | Metrics, traces, SQL/DB monitoring |

Integration tests boost confidence, yet **they do not guarantee every production condition is reproduced**. For instance, an empty Testcontainers PostgreSQL database will not automatically reveal a slow migration on a table with millions of rows; you may need migration tests on a representative snapshot/sanitized dataset.

### 13.3. What Should Run on Every Pull Request?

A layered approach may include:

- **Unit tests**: entity/domain logic, mappers, pure validation; no database required.
- **JPA repository integration tests**: real PostgreSQL via `@DataJpaTest` to verify mappings, queries, and key constraints.
- **Component integration tests**: real API/service/repository/JDBC/DB for invariants like reservation, rollback, and idempotency.
- **Messaging integration tests**: real Kafka producer/consumer and DB when business flows require it.
- **System integration tests**: multiple real services, networking/auth, eventual consistency, and cross-system state.

You do not need hundreds of full `@SpringBootTest` tests for every parsing or validation case already well covered in slices. However, critical transaction paths need at least some tests against real PostgreSQL to catch mapping/SQL/commit discrepancies.

### 13.4. Diagnostics Better Than "Test Failed"

When an integration test fails, the report should be rich enough to answer:

- Which request/test IDs and fixture data were involved?
- Was the failure **binding**, a **business rule**, **Hibernate mapping**, **JDBC connection**, or a **PostgreSQL constraint**?
- Which SQLState or exception class appeared? Is the root cause in the logs?
- Did the transaction roll back or leave partial rows?
- Which container image version, migration version, schema, and JDBC URL were used?
- If Kafka was involved, were the message/eventId published and how far did the consumer get?

Never log credentials or sensitive data; prefer synthetic test-only data and mask sensitive fields when needed.

## 14. Choosing Test Types by Persistence Risk

| Risk to Catch | Recommended Test Type | Key Assertions |
|---|---|---|
| Incorrect stock calculation method | Unit test of entity/domain | Valid/insufficient quantities |
| Entity mapping wrong column name | `@DataJpaTest` + real PostgreSQL | Persist/flush/clear/query succeeds |
| UUID or enum dialect mismatch | `@DataJpaTest` + real PostgreSQL | Correct row and column types |
| Wrong Spring Data JPQL/derived query | `@DataJpaTest` + precise fixtures | Correct rows/filters/sorting |
| N+1 when listing records | Repository/API integration with SQL count | Round trips and output data |
| Lazy association error on JSON serialization | `@SpringBootTest` + MVC/HTTP | HTTP 200, accurate DTO, no `LazyInitializationException` |
| `save` returns object but DB rejects at commit | Full integration or transaction test with flush/commit | Constraint error and no partial side effects |
| Duplicate `orderId` unique key | Real PostgreSQL, two requests/transactions as needed | One reservation, right error code/idempotency |
| Oversell on 2 concurrent requests | Full integration with 2 connections/transactions | `available >= 0`, only one request succeeds |
| Rollback fails to protect both stock & reservation | Full integration + fault injection | Both tables roll back together |
| Pool exhaustion or slow queries | Load/concurrency test with metrics | Controlled pool utilization, query latency, timeouts |
| Kafka publish / DB commit mismatch | DB integration + outbox + real broker | Event/DB state consistent per architecture |
| Order/Inventory mismatch over network | Multi-service system integration | Final state of both systems and retries |

**Important:** A test with many mocks can still be a useful component test. But if the goal is proving that **JDBC driver and PostgreSQL coordinate properly**, the **real JDBC driver and PostgreSQL** must be on the When/Then path. Never extrapolate from mocked repositories to the entire persistence stack.

## 15. Hands-On Exercises

### Exercise A — Tracing SQL from a Repository

Given:

~~~java
@Transactional
void lowerStock(String sku) {
    Stock stock = stockRepository.findById(sku).orElseThrow();
    stock.reserve(1);
}
~~~

Answer the following:

1. Which layer creates the repository implementation?
2. When does **Stock** become a managed entity?
3. Why is calling **save(stock)** not strictly necessary?
4. When can **UPDATE stock** be emitted?
5. At which steps do the driver and PostgreSQL participate?
6. Why is checking **stock.getAvailable()==2** insufficient to prove the database committed?

Design a test using PostgreSQL Testcontainers that seeds `available=3`, invokes the service through a Spring proxy, and reads the DB back via `JdbcTemplate` after the transaction finishes.

### Exercise B — Distinguishing Flush from Commit

Suppose a service calls **reservationRepository.saveAndFlush(...)** and then throws a `RuntimeException` before the transaction finishes.

Explain:

- Might the flush already have sent an INSERT to PostgreSQL?
- Is the row necessarily visible to other transactions?
- Once rollback occurs, does the row still exist?
- At which step can a deferrable constraint cause a failure after flush?
- How many transactions/connections are needed in a test to prove durability after commit?

**Hint:** Flush synchronizes SQL, commit confirms the transaction; they are not the same event.

### Exercise C — Designing Fixtures That Do Not Mask ORM Bugs

A test creates `Stock` via repository, creates `Reservation` via repository, and then calls a GET API to verify the reservation. The test passes, yet production occasionally throws **LazyInitializationException**.

Analyze:

1. Is the test holding **@Transactional**, keeping the session open differently from production?
2. Is the controller returning an entity directly to Jackson instead of a DTO?
3. Is the `Stock` association lazy-loaded after the service transaction ends?
4. How should **flush/clear** or an HTTP test without a test-managed transaction be structured?
5. Why can a GET/serialization test with **open-in-view=false** help catch this bug?

### Exercise D — Preventing Oversell

With **available=1**, two distinct orders simultaneously try to reserve **quantity=1**. Design:

- Given: shared SKU, distinct `orderId` values, no initial reservations.
- When: two nearly simultaneous HTTP requests across two real transactions.
- Then: only one reservation, `available=0`, the other request leaves no side effects.
- Observation of locking or version conflict matching the application's strategy.
- Safe cleanup after both requests complete.

**Hint:** Testing two sequential requests does **not** prove locking works under concurrency. The test needs a mechanism to create overlap and verify final state.

### Exercise E — Idempotency When an HTTP Response Is Lost

A client sends **POST /v1/reservations**. The database commits, but the client times out and retries with the same **orderId**. The app only has `UNIQUE(order_id)`, so the second call returns 500.

Propose:

1. The retry contract for the same `orderId` and same payload.
2. The contract when `orderId` matches but payload differs.
3. How to prevent races when two retries execute concurrently.
4. Expected row count and final `available` stock.
5. An integration test verifying both the response and DB state rather than only expecting an exception on the second call.

### Exercise F — Investigating Flaky CI

A suite shows three symptoms:

- A repository test passes in isolation but fails with **connection refused** when running the whole module.
- A `@DataJpaTest` sees the row via `EntityManager`, yet after the test the database has no row.
- Two full integration tests both seed `SKU-TEST` and fail with **duplicate key** in parallel CI.

For each symptom, distinguish **Testcontainers lifecycle + context cache**, **test-managed transaction rollback**, and **fixture isolation**. Propose a diagnostic check to confirm the root cause without solving everything with **@DirtiesContext**.

## 16. Persistence Integration Test Review Checklist

- [ ] Can trace the path **API → service → repository → JPA/Hibernate → DataSource/JDBC → PostgreSQL**.
- [ ] Properly distinguishes **Repository interface**, **ORM provider**, **JDBC driver**, **connection pool**, and **database engine**.
- [ ] Understands **save**, **dirty checking**, **flush**, and **commit** as distinct operations/phases.
- [ ] Tests do not confuse managed objects in the persistence context with committed database state.
- [ ] Uses **flush/clear** or reads from an appropriate transaction to avoid false positives from the first-level cache.
- [ ] ORM mappings match real migrations; does not rely solely on H2 when targeting PostgreSQL.
- [ ] UNIQUE, FK, CHECK, and vendor-specific types are verified against a real database where needed.
- [ ] Rollback tests inspect **all related state** after failure, not just the exception or HTTP status.
- [ ] For idempotency, duplicate requests and duplicate side effects are explicitly tested, including concurrency.
- [ ] For locking/isolation, uses **two real transactions or connections** with controlled overlap.
- [ ] Lazy loading/N+1 are evaluated on relevant endpoints/aggregates without returning uncontrolled entity graphs.
- [ ] `@DataJpaTest` is understood as a JPA slice that typically rolls back test transactions; commit is not assumed unverified.
- [ ] `@SpringBootTest`/`MockMvc` are used when verifying coordination across controller, service, persistence, and real DB.
- [ ] Does not rely on **@Transactional on JUnit** to roll back commits from an HTTP server or separate Kafka consumer.
- [ ] Fixtures are named by business state, use per-test IDs, and clean up in FK order.
- [ ] Testcontainers uses dynamic JDBC URLs and a lifecycle compatible with Spring TestContext caching.
- [ ] Does not use `@DirtiesContext` as a substitute for data cleanup or fixing pool/SQL bugs.
- [ ] Logging/metrics are sufficient to trace JDBC/SQLState, migrations, pool, transaction, and root causes on CI failure.
- [ ] Does not conflate persistence correctness with proof of Kafka publish/consume or two-service integration.
- [ ] CI runs the right Gradle/JUnit suite with a container runtime, preserves test reports, and fails gates when data invariants break.

**Takeaway:** The **Repository** expresses persistence operations at the application level; **Hibernate/JPA** manages entities, mappings, and SQL; the **JDBC driver** carries SQL commands to PostgreSQL over connections supplied by the DataSource; **PostgreSQL** enforces constraints, locks, and real commits. Integration tests are valuable when they exercise this **real coordination path**: building intentional business state, invoking behavior through Spring, inspecting post-transaction data, isolating failures per layer, and keeping fixtures isolated for deterministic CI runs.
