# Why Mocking Repositories Does Not Verify JPA Mappings or Queries

## 1. A Green Unit Test Does Not Mean the Repository Queries Correctly

In a Spring Boot application using Spring Data JPA, a service typically receives a repository through its constructor:

```java
public final class PurchaseOrderService {
    private final PurchaseOrderRepository repository;

    public PurchaseOrderService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    // Business methods using the repository.
}
```

To isolate the dependency, a unit test can use Mockito:

```java
@Mock
PurchaseOrderRepository repository;

when(repository.findByOrderNumber("PO-100"))
        .thenReturn(Optional.of(expectedOrder));
```

When the SUT calls `findByOrderNumber("PO-100")`, Mockito returns the exact object prepared by the test. **No Spring Data JPA actually parses the method name, no Hibernate maps the entity, and no SQL runs because of this mock call.**

Therefore, a unit test can stay green even when:

- `@Column(name = "...")` points to a column name that does not exist in the real database.
- A `@Query` contains JPQL with a wrong property name or native SQL with incompatible syntax.
- A derived query method name does not match any entity property.
- `@JoinColumn` relationships, foreign keys, enum mappings, or cascade rules are wrong.
- The production schema and the entity have drifted out of sync.
- The query returns data with a different ordering, filtering predicate, or column type than expected.

**Core principle:** Mocking a repository verifies how the **service uses the repository contract**, not how the **repository fulfills that contract via JPA and the database**.

This lesson belongs to the **Spring Integration** chapter in the test doubles/Mockito practice module. The goal is choosing the right test layer: fast unit tests for business logic, persistence integration tests to confirm mappings and queries, and tests against a production-like database engine when needed.

## 2. Two Completely Different Execution Paths

### 2.1. When the Dependency Is a Mockito Mock

```mermaid
flowchart TD
    A["JUnit: create @Mock PurchaseOrderRepository"] --> B["when(...).thenReturn(order)"]
    B --> C["Real service calls repository.findByOrderNumber"]
    C --> D["Mockito returns stubbed object"]
    D --> E["Assert service output"]
```

Requires none of:

- Spring `ApplicationContext`.
- `EntityManager` or persistence context.
- Hibernate mappings, generated SQL, or `@Query`.
- JDBC connections, transactions, or database tables.

The test double acts as a **stub** when supplying data to the SUT and as a **mock** when using `verify(...)` to inspect calls. Either way, it is still not a real Spring Data JPA implementation.

### 2.2. When the Dependency Is a Real Spring Data JPA Repository

```mermaid
flowchart TD
    A["@DataJpaTest opens Spring test context"] --> B["Spring Data creates real repository"]
    B --> C["Repository processes derived query or @Query"]
    C --> D["JPA/Hibernate uses entity metadata"]
    D --> E["JDBC sends SQL to test database"]
    E --> F["Database executes and returns rows"]
    F --> G["JPA hydrates rows into entities"]
    G --> H["JUnit asserts results and catches mapping/query errors"]
```

Only the second path actually passes through the **JPA provider, SQL, and database**. That is why it can catch errors Mockito cannot detect on its own. Even then, it only verifies the **database and schema used by the test**; a test running on H2 is not enough to conclude production PostgreSQL will behave identically.

## 3. Testing Capability Boundary Table

| What You Want to Verify | Mockito Mock Repository | `@DataJpaTest` with Test DB | Test with Production-Equivalent Schema/DB |
| --- | --- | --- | --- |
| Service handles `Optional.empty()` properly | **Yes** | Possible, but slower and unnecessary | Possible, but suboptimal |
| Service builds the right response DTO from returned entity | **Yes** | Possible | Possible |
| Service calls the right repository method and ID | **Yes**, using `verify` | Observed via output/spy only when truly needed | Possible |
| Spring Data parses derived query method names | **No** | **Yes** | **Yes** |
| JPQL in `@Query` is valid when real repository builds/runs | **No** | **Yes**, when context/query runs appropriately | **Yes** |
| Hibernate maps entity ↔ columns and data types | **No** | **Yes**, against the test DB schema | **Yes**, on the target schema |
| Unique/FK/not-null constraints are actually enforced by DB | **No** | **Yes**, if test schema has constraints and proper flush/commit | **Yes**, if using matching schema |
| PostgreSQL-specific native SQL/dialect | **No** | **Not guaranteed** if test DB is H2 | **Yes**, when running matching PostgreSQL |
| Flyway/Liquibase migrations match production | **No** | Only if running matching migrations/schema | Should be checked with exact migrations + target DB |
| Real transaction commit, isolation, locks/concurrency | **No** | Depends on transaction/DB config; test rollback can mask issues | Needs dedicated integration tests |

A common mistake is treating `verify(repository).save(entity)` as proof that a row was **successfully written to the table**. Mockito only proves the **mock received the `save` call**—not that Hibernate generated an `INSERT` SQL statement, the DB accepted constraints, or the transaction committed.

## 4. Self-Contained Example: Entity, Repository, and Service

The Java examples below use Java 17, Spring Boot **3.5.x**, Spring Data JPA, Jakarta Persistence, Mockito 5, and JUnit Jupiter. The final section notes the `@DataJpaTest` package change in Spring Boot 4.x.

Suppose the business requirements are:

1. Find an order by `orderNumber`.
2. Return order details only when status is `PAID`.
3. Query paid orders whose total is at least a specified threshold, sorted descending by amount.

The entity is stored in the `purchase_orders` table with columns `order_number`, `buyer_email`, `status`, and `amount_vnd`.

### 4.1. Status Enum

File `src/main/java/com/example/orders/OrderStatus.java`:

```java
package com.example.orders;

public enum OrderStatus {
    PENDING,
    PAID
}
```

### 4.2. JPA Entity with Real Mappings

File `src/main/java/com/example/orders/PurchaseOrder.java`:

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.util.Objects;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "order_number", nullable = false,
            unique = true, length = 30)
    private String orderNumber;

    @Column(name = "buyer_email", nullable = false, length = 255)
    private String buyerEmail;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "amount_vnd", nullable = false)
    private long amountVnd;

    protected PurchaseOrder() {
        // JPA requires a no-arg constructor with appropriate visibility.
    }

    public PurchaseOrder(String orderNumber, String buyerEmail,
                         OrderStatus status, long amountVnd) {
        this.orderNumber = Objects.requireNonNull(orderNumber);
        this.buyerEmail = Objects.requireNonNull(buyerEmail);
        this.status = Objects.requireNonNull(status);
        if (orderNumber.isBlank() || buyerEmail.isBlank()
                || amountVnd <= 0) {
            throw new IllegalArgumentException("Invalid order");
        }
        this.amountVnd = amountVnd;
    }

    public Long getId() {
        return id;
    }

    public String getOrderNumber() {
        return orderNumber;
    }

    public String getBuyerEmail() {
        return buyerEmail;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public long getAmountVnd() {
        return amountVnd;
    }
}
```

Meaning of the annotations in this example:

- `@Table(name = "purchase_orders")` declares the physical table name.
- `@Column(name = "buyer_email")` declares a column name distinct from the Java field `buyerEmail`.
- `@Enumerated(EnumType.STRING)` requests storing `"PAID"`/`"PENDING"` strings instead of enum ordinals.
- `@GeneratedValue(strategy = IDENTITY)` requires a DB-compatible identity generation mechanism.
- `@Column(nullable = false, unique = true)` describes constraints for schema generation/metadata; actual runtime enforcement depends on the **existing schema** and deployment/migrations.

Merely calling `new PurchaseOrder(...)` in a unit test causes none of these annotations to open a DB or emit SQL.

### 4.3. Spring Data JPA Repository

File `src/main/java/com/example/orders/PurchaseOrderRepository.java`:

```java
package com.example.orders;

import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.List;
import java.util.Optional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    // Spring Data parses the method name to generate a real query.
    Optional<PurchaseOrder> findByOrderNumber(String orderNumber);

    // This is JPQL: uses Java entity/field names, NOT table/column names.
    @Query("""
           select o from PurchaseOrder o
           where o.status = :status
             and o.amountVnd >= :minimumVnd
           order by o.amountVnd desc
           """)
    List<PurchaseOrder> findLargeByStatus(
            @Param("status") OrderStatus status,
            @Param("minimumVnd") long minimumVnd);
}
```

In JPQL, `o.amountVnd` is the **entity property**, not the column `amount_vnd`. Spring Data JPA and Hibernate translate JPQL into SQL according to the mappings. A Mockito mock of this interface **does not** parse `findByOrderNumber`, `@Query`, or `@Param`.

### 4.4. Service Handling Business Logic Only

Place `PaidOrderView.java` and `PurchaseOrderService.java` in the same package:

```java
// PaidOrderView.java
package com.example.orders;

public record PaidOrderView(
        String orderNumber,
        String buyerEmail,
        long amountVnd) {}
```

```java
// PurchaseOrderService.java
package com.example.orders;

import java.util.Objects;
import java.util.Optional;

public final class PurchaseOrderService {
    private final PurchaseOrderRepository repository;

    public PurchaseOrderService(PurchaseOrderRepository repository) {
        this.repository = Objects.requireNonNull(repository);
    }

    public Optional<PaidOrderView> findPaid(String orderNumber) {
        if (orderNumber == null || orderNumber.isBlank()) {
            throw new IllegalArgumentException("orderNumber is required");
        }

        return repository.findByOrderNumber(orderNumber)
                .filter(order -> order.getStatus() == OrderStatus.PAID)
                .map(order -> new PaidOrderView(
                        order.getOrderNumber(),
                        order.getBuyerEmail(),
                        order.getAmountVnd()));
    }
}
```

This is the right boundary for Mockito unit tests: verifying the service rejects invalid input, filters unpaid orders, and builds the right DTO. Database reading/writing belongs to the real repository.

## 5. Mockito Unit Test: Testing the Service, Not JPA

File `src/test/java/com/example/orders/PurchaseOrderServiceTest.java`:

```java
package com.example.orders;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import java.util.Optional;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class PurchaseOrderServiceTest {
    @Mock PurchaseOrderRepository repository;

    private PurchaseOrderService service;

    @BeforeEach
    void setUp() {
        service = new PurchaseOrderService(repository);
    }

    @Test
    void mapsPaidOrderReturnedByRepositoryToView() {
        PurchaseOrder order = new PurchaseOrder(
                "PO-100", "lan@example.test", OrderStatus.PAID, 120_000L);

        when(repository.findByOrderNumber("PO-100"))
                .thenReturn(Optional.of(order));

        Optional<PaidOrderView> actual = service.findPaid("PO-100");

        assertEquals(new PaidOrderView(
                "PO-100", "lan@example.test", 120_000L),
                actual.orElseThrow());
        verify(repository).findByOrderNumber("PO-100");
    }

    @Test
    void hidesPendingOrderEvenWhenRepositoryReturnsOne() {
        when(repository.findByOrderNumber("PO-200"))
                .thenReturn(Optional.of(new PurchaseOrder(
                        "PO-200", "minh@example.test",
                        OrderStatus.PENDING, 200_000L)));

        assertTrue(service.findPaid("PO-200").isEmpty());
    }

    @Test
    void returnsEmptyWhenRepositoryFindsNothing() {
        when(repository.findByOrderNumber("PO-404"))
                .thenReturn(Optional.empty());

        assertTrue(service.findPaid("PO-404").isEmpty());
    }

    @Test
    void rejectsBlankNumberBeforeCallingRepository() {
        assertThrows(IllegalArgumentException.class,
                () -> service.findPaid(" "));
        verifyNoInteractions(repository);
    }
}
```

These tests prove:

- The service passes the right order number to its dependency.
- The service handles `Optional` and `PENDING/PAID` statuses properly.
- The service builds `PaidOrderView` accurately from provided data.
- For blank order numbers, the service does not touch its collaborator.

These tests **do not prove**:

- A `purchase_orders` table exists in the database.
- `buyer_email` is an actual existing column name.
- `findByOrderNumber` can be parsed by Spring Data into a valid query.
- The `findLargeByStatus` JPQL executes against a database.
- Hibernate can persist or hydrate `PurchaseOrder`.

`verify(repository).findByOrderNumber("PO-100")` only checks an invocation on the **mock**. It is not proof that a SQL `SELECT` ran.

## 6. Try Breaking a Mapping or Query: Why Does the Mock Still Pass?

To inspect the boundary, imagine a developer accidentally edits the entity to:

```java
@Column(name = "buyer_email_typo", nullable = false)
private String buyerEmail;
```

or edits the JPQL:

```java
@Query("""
       select o from PurchaseOrder o
       where o.unknownProperty = :status
       """)
List<PurchaseOrder> broken(@Param("status") OrderStatus status);
```

**These two snippets are deliberate error examples; do not add them to Section 4's production code.**

The `PurchaseOrderService` unit tests can still pass, because objects in the mocks are constructed with Java constructors rather than JPA, and the query string was never parsed or executed by Hibernate during those calls.

Even if the test verifies:

```java
verify(repository).findByOrderNumber("PO-100");
```

`verify` has no idea whether mappings are right or wrong; it merely sees an invocation on a mock with matching method and arguments.

**Nuance:** A real Spring application may detect certain invalid JPQL queries right when initializing repository beans, without waiting for the first query call. However, when a test relies solely on `@Mock`/`MockitoExtension` and creates no JPA context, that startup validation never participates in the test.

## 7. Replacing Mocks with `@DataJpaTest` to Test the Real Repository

`@DataJpaTest` is a **Spring Boot test slice** dedicated to the JPA layer. In Spring Boot 3.5.x, import:

```java
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
```

It normally configures only the components needed for entities/JPA repositories rather than booting the entire application. When a suitable embedded database is on the test classpath, Boot can use it for the slice test; by default these tests are transactional and roll back after each run.

Running this example requires a Spring Boot application config in an appropriate root package (such as `com.example` with `@SpringBootApplication`) or explicit slice configuration, Spring Data JPA and test dependencies, plus an available test database.

### 7.1. Full Test for Mappings and Derived Queries

File `src/test/java/com/example/orders/PurchaseOrderRepositoryJpaTest.java`:

```java
package com.example.orders;

import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

import java.util.List;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

@DataJpaTest
class PurchaseOrderRepositoryJpaTest {
    @Autowired PurchaseOrderRepository repository;
    @Autowired EntityManager entityManager;

    @Test
    void persistsAndReloadsMappedColumnsThroughDerivedQuery() {
        entityManager.persist(new PurchaseOrder(
                "PO-100", "lan@example.test",
                OrderStatus.PAID, 120_000L));

        // Flush INSERT to DB and evict managed entity from 1st-level cache.
        entityManager.flush();
        entityManager.clear();

        PurchaseOrder actual =
                repository.findByOrderNumber("PO-100").orElseThrow();

        assertEquals("PO-100", actual.getOrderNumber());
        assertEquals("lan@example.test", actual.getBuyerEmail());
        assertEquals(OrderStatus.PAID, actual.getStatus());
        assertEquals(120_000L, actual.getAmountVnd());
    }

    @Test
    void executesJpqlWithCorrectFilterAndOrdering() {
        entityManager.persist(new PurchaseOrder(
                "PO-100", "a@example.test", OrderStatus.PAID, 120_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-200", "b@example.test", OrderStatus.PENDING, 300_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-300", "c@example.test", OrderStatus.PAID, 250_000L));
        entityManager.persist(new PurchaseOrder(
                "PO-400", "d@example.test", OrderStatus.PAID, 80_000L));

        entityManager.flush();
        entityManager.clear();

        List<PurchaseOrder> actual = repository.findLargeByStatus(
                OrderStatus.PAID, 100_000L);

        assertEquals(List.of("PO-300", "PO-100"),
                actual.stream().map(PurchaseOrder::getOrderNumber).toList());
    }

    @Test
    void returnsEmptyWhenDatabaseHasNoMatchingOrder() {
        assertTrue(repository.findByOrderNumber("PO-404").isEmpty());
    }
}
```

These tests differ from Mockito unit tests because **`repository` is a real Spring Data JPA bean**. There is no `@Mock`, `@MockitoBean`, or `when(...)` for the repository; rows are **persisted for real into the test DB**, and repository methods execute via Hibernate and JDBC.

### 7.2. Why Are `flush()` and `clear()` Important?

- `entityManager.persist(...)` registers a new object in the persistence context; depending on the ID strategy/JPA provider, SQL may run immediately or be deferred.
- `flush()` synchronizes pending changes with the test DB, surfacing many constraint, write-SQL, and mapping errors immediately inside the test.
- `clear()` detaches managed entities from the **first-level persistence context**, preventing the test from accidentally observing the same already-persisted instance without forcing a real reload along the expected path.
- `repository.findByOrderNumber(...)` and `findLargeByStatus(...)` then execute real query paths against the database.

`flush()` **does not mean `commit()`**. `@DataJpaTest` normally rolls back transactions at the end of each test, so verifying reads/writes inside a transaction does not automatically prove commit-boundary behavior, locks, isolation, or multi-transaction interactions.

### 7.3. Bugs a Slice Test Can Catch

If JPQL references `o.unknownProperty`, creating the real repository or running the query fails because Hibernate does not recognize the property. If the test database schema lacks the `buyer_email` column, insert or select fails. If `@Enumerated` mismatches the data/schema, enum round-tripping fails or throws an error.

Notably, `@DataJpaTest` lets you verify **filtering and sorting in real SQL**, instead of hardcoding `List.of(expectedOrder)` inside a mock. If a query accidentally uses `<` instead of `>=`, boundary test data catches the discrepancy.

Still, if Hibernate auto-generates the test schema from the broken annotations themselves, the test schema can end up with the **same misspelled column name** and the test still passes. Therefore, when the goal is checking compatibility with an **existing production schema**, run exact target migrations/schemas instead of relying solely on DDL auto-generated from entities.

## 8. A Passing H2 Test Does Not Guarantee Equivalent Execution on PostgreSQL

With an embedded database like H2, `@DataJpaTest` checks many common JPA behaviors very quickly. Yet database engines differ on:

- Column types: UUID, JSON/JSONB, arrays, native enums, timestamps/time zones.
- SQL functions, operators, native query syntax, `LIMIT/OFFSET`, and dialects.
- Collation, case-insensitive comparison, `NULL` ordering.
- Constraint strictness, indexes, unique behavior with `NULL`.
- Locking, isolation, deadlocks, transactions, and execution plans.
- Sequence/identity generation and how migrations build schemas.

| Goal | Test Database to Choose |
| --- | --- |
| Check basic JPA mappings/queries quickly | `@DataJpaTest` with a suitable embedded DB |
| Check native SQL, PostgreSQL-specific functions, JSONB | PostgreSQL test via Testcontainers or an equivalent disposable DB |
| Check production schema from Flyway/Liquibase | Run real migrations against the test's target DB |
| Check transaction isolation/locking or indexes | Dedicated integration tests on a production-like engine |

**Illustrative Testcontainers Configuration Example (Spring Boot 3.x):**

```java
package com.example.orders;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.testcontainers.service.connection.ServiceConnection;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertTrue;

@Testcontainers
@DataJpaTest
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE)
class PurchaseOrderRepositoryPostgresTest {
    @Container
    @ServiceConnection
    static PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @Autowired PurchaseOrderRepository repository;

    @Test
    void queriesRealPostgresSchema() {
        assertTrue(repository.findByOrderNumber("PO-NOT-EXIST").isEmpty());
    }
}
```

This snippet is a **suggested integration test configuration**, not a replacement for the two write/read tests in Section 7: it requires Docker availability, PostgreSQL driver, Testcontainers/Spring Boot Testcontainers dependencies, appropriate schema/migrations, and container execution permissions. In particular, testing only a nonexistent ID is a very weak smoke test; move the persist–flush–clear–query tests and boundary cases from Section 7 to PostgreSQL for stronger real-world evidence.

When production uses migrations, ensure test configuration **actually runs migrations** rather than letting Hibernate silently generate a completely different schema. Schema validation can be enabled instead of silently recreating every table depending on project policy.

## 9. `@Mock`, `@MockitoBean`, and `@DataJpaTest` Are Not the Same

In Spring tests, how mocks enter dependencies is a frequent source of confusion:

| Technique | Object Received | Is There a Real JPA Repository? |
| --- | --- | --- |
| `@Mock PurchaseOrderRepository` + `MockitoExtension` | Standalone Mockito mock, no Spring context needed | **No** |
| `@MockitoBean PurchaseOrderRepository` in a Spring test | Mockito mock registered/replaced in `ApplicationContext` | **No**, for the replaced bean |
| `@Autowired PurchaseOrderRepository` in `@DataJpaTest` | Real Spring Data repository connected to JPA + test DB | **Yes** |

Example in a test loading a Spring context:

```java
import org.springframework.test.context.bean.override.mockito.MockitoBean;

@MockitoBean
PurchaseOrderRepository repository;
```

This annotation is useful when you want to run a service/controller in a Spring context while replacing the repository with a test double. **It is not magic that verifies repository queries or mappings.** Even though the context may initialize other JPA components and catch some configuration errors, the methods of the mocked repository itself **do not execute**.

**Version note:** Spring Boot 3.4 deprecated Boot's `@MockBean` in favor of Spring Framework's `@MockitoBean`; Spring Boot 4 removes the legacy `@MockBean` API. Therefore, new Spring examples should use `org.springframework.test.context.bean.override.mockito.MockitoBean` where supported. Never confuse `@MockitoBean` with `org.mockito.Mock`: one replaces beans in the context, while the other merely creates a mock for tests.

Likewise, `@WebMvcTest` can use mock services/repositories to test controllers, status codes, and JSON, yet that does not prove JPA repositories query properly. A `@SpringBootTest` with a mocked repository also fails to test query execution of the replaced bean.

## 10. Note on Package Changes in Spring Boot 4

Code in Sections 7 and 8 intentionally targets **Spring Boot 3.5.x**:

```java
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
```

In **Spring Boot 4.x**, Spring Boot reorganized test slice modules and packages. `@DataJpaTest` is located at:

```java
import org.springframework.boot.data.jpa.test.autoconfigure.DataJpaTest;
```

In Spring Boot 4, you must add the matching test module (such as `spring-boot-data-jpa-test` per Boot 4 docs) and verify packages for other test annotations/utilities against your version. Do not simply change imports and assume all Boot 3 dependencies remain unchanged.

**The test-boundary message does not change across versions:** Mockito stubs bypass JPA; a real repository test must activate Spring Data JPA/Hibernate against an appropriate database.

## 11. Common Mistakes

| Symptom | Misconception | Fix |
| --- | --- | --- |
| `when(repo.findById(...))` passes | "`findById` query ran correctly" | That is just a stub; add persistence tests when needed |
| `verify(repo).save(order)` passes | "Order was INSERTed and COMMITted" | Check via real repository/DB, flush/commit when appropriate |
| SUT builds the right DTO from a fake object | "`@Column` mapping is correct" | Persist, clear, query, and assert real fields |
| Using `@MockitoBean` in `@SpringBootTest` | "Full Spring context means real repository" | The mock replaced the bean; run `@DataJpaTest` without mocking the repo |
| H2 test is green | "PostgreSQL native SQL is definitely right" | Use PostgreSQL Testcontainers if queries depend on dialect |
| Hibernate auto-DDL test is green | "Production migration schema is compatible" | Run real migrations/schema and check validation |
| Asserting `repository.save(entity)` returned an entity | "Database saved successfully" | Mock `save` can return a fake object; run integration tests |
| Test only queries an empty DB | "Filter/order/query is correct" | Seed control data with both matches/non-matches and boundary cases |
| Reading entity right after `persist` without `clear` | "Verified hydration from DB" | Use `flush()`, `clear()`, and a real query |
| Calling `verifyNoMoreInteractions(repo)` in every unit test | "Stricter tests are always better" | Verify only contract interactions to avoid brittle tests |

## 12. A Multi-Layered Testing Strategy Without Duplicate Effort

A typical Spring Data JPA feature can be split as follows:

1. **Service unit tests with Mockito:** intentionally return entities or `Optional.empty()`; assert business handling, validation, DTO mapping, and important side effects. Fast, no context opened.
2. **Repository integration tests with `@DataJpaTest`:** persist rows, flush/clear, and invoke the real repository; verify named/derived queries, JPQL, column mappings, enums, boundaries, and sort order.
3. **Persistence tests with a production-like DB/schema:** use PostgreSQL/MySQL/Testcontainers and real migrations when checking dialects, native SQL, constraints, locks, and transactions.
4. **End-to-end or API integration tests:** reserved for journeys requiring multi-layer coordination; do not replace the focused unit/repository tests above.

Example for the requirement **"return PAID order by order number"**:

| Test | Test Data | Bug Caught |
| --- | --- | --- |
| Service unit: repo returns `PENDING` | Mock returns `PENDING` entity | Service must not return a paid view |
| Service unit: blank order number | No stub, verify no interactions | Validation and dependency isolation |
| JPA derived query | DB has `PO-100` and `PO-200` | Repository returns exact row matching `orderNumber` |
| JPA JPQL filter/sort | PAID/PENDING, below/above threshold | Query filters and orders properly |
| Production-like DB + migrations | Real schema/driver | Mappings, column types, SQL/constraints match target environment |

You do not need 10,000 unit tests mocking repositories to replace one query integration test with good control data. Conversely, do not start PostgreSQL for every pure validation branch in a service. **Placing assertions at the layer that owns that responsibility** combines speed with confidence.

## 13. Practice Exercises

1. **False-green mock:** Create a `findPaid("PO-100")` unit test stubbing `repository.findByOrderNumber(...)` to return a `PAID` order. Rename `@Column(name = "buyer_email")` to `buyer_email_typo`. Why can the unit test still pass?
2. **Broken query:** Change JPQL `o.amountVnd` to `o.unknownProperty`. Compare expected outcomes between the mock unit test and a test using a real Spring Data JPA repository.
3. **Mapping round-trip:** Write a `@DataJpaTest` persisting an order, calling `flush()`, `clear()`, and then `findByOrderNumber(...)`. Assert `buyerEmail`, `status`, and `amountVnd`, and explain why comparing object references alone is insufficient.
4. **Query with control data:** Seed four orders: two `PAID` above threshold, one `PENDING` above threshold, and one `PAID` below threshold. Use `findLargeByStatus(PAID, 100_000L)` to verify filtering and sorting.
5. **Schema drift:** Let Hibernate auto-generate a schema with column `buyer_email_typo` and observe that the slice test can still stay green. Propose how to use migrations + test DB to catch mismatches against production tables.
6. **Choose test doubles:** Compare `@Mock`, `@MockitoBean`, and `@Autowired` real repository. When is each used?
7. **DB differences:** Find a native query using a PostgreSQL-specific function. Explain why H2 is insufficient evidence, and design a Testcontainers test running on PostgreSQL.
8. **Avoid over-verification:** In service unit tests, remove `verifyNoMoreInteractions(...)` calls that do not reflect contracts. Keep output assertions and truly essential interactions.

### Pre-Completion Checklist

- [ ] I know a Mockito repository mock generates no SQL and executes no Hibernate mappings.
- [ ] I distinguish `@Mock`/`@MockitoBean` from real repositories injected into `@DataJpaTest`.
- [ ] I know how to test real queries using rows persisted in a test DB, not just `thenReturn(...)`.
- [ ] I understand the roles of `flush()`, `clear()`, and transaction rollback in JPA tests.
- [ ] I do not confuse JPQL Java property names with physical SQL column names.
- [ ] I know H2 and Hibernate-generated schemas do not fully substitute for production databases/migrations.
- [ ] I have tests for boundaries, filtering, and sorting rather than only empty-data tests.
- [ ] I use unit tests for services and persistence tests for repositories.
- [ ] I verify just enough interactions, avoiding locking tests to irrelevant refactoring details.

## 14. Official References

- [Spring Data JPA — JPA Query Methods](https://docs.spring.io/spring-data/jpa/reference/jpa/query-methods.html): derived queries, `@Query`, JPQL, parameter names.
- [Spring Boot 3.5 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html): `@DataJpaTest`, embedded databases, rollback, and `TestEntityManager`.
- [Spring Boot 4 — Testing Spring Boot Applications](https://docs.spring.io/spring-boot/4.0/reference/testing/spring-boot-applications.html): new packages/modules for JPA test slices.
- [Spring Framework — `@MockitoBean` / `@MockitoSpyBean`](https://docs.spring.io/spring-framework/reference/testing/annotations/integration-spring/annotation-mockitobean.html): bean overrides in test contexts.
- [Spring Boot 3.4 — `@MockBean` API (deprecated)](https://docs.spring.io/spring-boot/3.4/api/java/org/springframework/boot/test/mock/mockito/MockBean.html): reasons for moving to `@MockitoBean`.

**Key takeaway:** `when(repository.find...()).thenReturn(...)` only teaches **Mockito what data to return** to the service; it does not run the real repository and does not verify JPA mappings, JPQL, or SQL. Use **Mockito unit tests** to verify service business decisions, **`@DataJpaTest`** to verify repositories through Hibernate and a test database, and **production-like databases/schemas** when real compatibility must be guaranteed. Combining the layers properly keeps tests trustworthy without over-verifying details prone to change during refactoring.
