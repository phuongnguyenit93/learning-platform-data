# Mocking Repositories and Choosing Fakes or a Real Database

> **Chapter:** External Dependencies. **Module:** `ENGINEERING_VALIDATION_TESTING_TOOL_MOCKING`. This lesson guides how to isolate repositories in Java unit tests: use a **Mockito mock** when testing service logic and interactions with the data port, use an **in-memory fake** when you need a simple stateful implementation, and use a **real database** in integration tests when you need to verify SQL, mappings, constraints, or transactions. The focus is on understanding what each option verifies, avoiding confusing service tests with persistence tests, and keeping test doubles faithful to the contract.

## 1. A Repository Is the Boundary Between Business Logic and Storage

A repository typically provides an API for business logic to find, save, or update data without knowing whether it lives in PostgreSQL, MySQL, MongoDB, or another store.

Example:

```java
public interface ProductRepository {
    Optional<Product> findBySku(String sku);
    Product save(Product product);
}
```

The service can use that contract without knowing how SQL queries work. Precisely because a repository is a boundary, we can replace it with multiple kinds of test doubles.

Three common choices:

- **Mock repository:** Mockito creates a fake object; the test decides which call returns which data, and can verify how the service requested or saved data.
- **Fake repository:** a working implementation, typically storing state in memory; save and find calls actually interact with the same data structure.
- **Real database:** runs the real repository adapter against an actual database or the same engine in a test environment; verifies SQL queries, mappings, constraints, transactions, and DBMS behavior.

No single option is always right. Ask **which responsibility the test is trying to protect**:

| Test Goal | Usually Appropriate Choice |
| --- | --- |
| Does the service handle found/not-found products properly? | Mock repository |
| Does the service call the repository with the normalized SKU? | Mock repository, verifying meaningful arguments |
| Does a multi-step workflow need to save and read back state? | An in-memory fake may be clearer than many stubs |
| Are SQL, ORM mappings, unique constraints, or transactions right? | Real database in an integration test |
| Does the repository adapter implement the contract properly? | Real database; can share contract tests |
| Pure domain logic needing no persistence? | Real objects; no need to mock a repository |

## 2. Distinguishing Mocks, Fakes, and Real Databases

| Replacement | Has Real Working State? | Who Decides Responses? | What Can It Verify? | What Does It Not Prove? |
| --- | --- | --- | --- | --- |
| **Mockito mock** | No storage behavior by default; only records invocations and returns defaults/stubs | The test via stubbing | Service logic, data sent to repository, error branches | SQL, schema, mapping, transactions |
| **In-memory fake** | Yes; typically uses a Map, List, or in-memory structure | Fake code following written rules | Multi-step interactions, observable state, coordination logic | Production database-specific behavior |
| **Real database** | Yes; persisted by an actual engine | The database and repository adapter | Queries, mappings, constraints, transactions, locking, migrations | Not necessarily the cheapest option for every service test |

**Mock and fake are not two names for the same thing.** A mock is typically configured per call and can use `verify`; a fake implements a simplified contract and maintains state. A fake can return different data because data was saved earlier, not because the test declared a stub for each invocation.

A real database does not mean connecting to production. Use an isolated database dedicated to tests, often spun up via containers or a temporary test service, then clean up data after each test or transaction.

## 3. Production Example: A Service Depending on ProductRepository

Let us build a product registration service. Rules:

- SKU and name must have content; price must be non-negative.
- SKU is normalized by trimming leading and trailing whitespace.
- If the SKU already exists, the service rejects registration.
- If it does not exist yet, the service saves the normalized product and returns the product confirmed by the repository.

Place the types in package `training.repositorytesting`. Use Java 17 or newer.

```java
package training.repositorytesting;

import java.util.Objects;
import java.util.Optional;

public record Product(String sku, String name, long priceCents) {}

public interface ProductRepository {
    Optional<Product> findBySku(String sku);
    Product save(Product product);
}

public final class DuplicateProductException
        extends RuntimeException {
    public DuplicateProductException(String sku) {
        super("Product already exists: " + sku);
    }
}

public final class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = Objects.requireNonNull(repository, "repository");
    }

    public Product register(Product input) {
        validate(input);

        String normalizedSku = input.sku().trim();
        Product normalized = new Product(
                normalizedSku,
                input.name().trim(),
                input.priceCents()
        );

        if (repository.findBySku(normalizedSku).isPresent()) {
            throw new DuplicateProductException(normalizedSku);
        }

        return repository.save(normalized);
    }

    public Optional<Product> find(String sku) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        return repository.findBySku(sku.trim());
    }

    private void validate(Product product) {
        if (product == null
                || product.sku() == null || product.sku().isBlank()
                || product.name() == null || product.name().isBlank()
                || product.priceCents() < 0) {
            throw new IllegalArgumentException("Invalid product");
        }
    }
}
```

In a real application, public types should be split into their own Java files; they are combined above to illustrate the contract and flow.

**The SUT** is the real `ProductService`. `ProductRepository` is the dependency. Service tests do not need to know whether the repository uses `JdbcTemplate`, JPA, plain SQL, or another storage system.

A note on concurrency: checking `findBySku` then calling `save` does not by itself guarantee uniqueness when two requests register the same SKU concurrently. The database still needs a unique constraint, and the adapter must handle conflicts properly. Service unit tests do not replace concurrency race-condition checks at the persistence layer.

## 4. Using a Mockito Mock to Test Service Logic

Mocking the repository fits when we want to force outcomes the service might receive: product found, not found, or save returning a persistence-confirmed product.

Place the test in `src/test/java/training/repositorytesting/ProductServiceMockTest.java`:

```java
package training.repositorytesting;

import java.util.Optional;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.verifyNoInteractions;
import static org.mockito.Mockito.never;
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.when;

@ExtendWith(MockitoExtension.class)
class ProductServiceMockTest {
    @Mock
    ProductRepository repository;

    private ProductService sut;

    @BeforeEach
    void setUp() {
        sut = new ProductService(repository);
    }

    @Test
    void dangKySanPhamMoiThiLuuSkuDaChuanHoa() {
        Product input = new Product(" SKU-1 ", " Keyboard ", 120_000L);
        Product expected = new Product("SKU-1", "Keyboard", 120_000L);

        when(repository.findBySku("SKU-1")).thenReturn(Optional.empty());
        when(repository.save(expected)).thenReturn(expected);

        Product actual = sut.register(input);

        assertEquals(expected, actual);
        verify(repository).findBySku("SKU-1");
        verify(repository).save(expected);
    }

    @Test
    void skuDaTonTaiThiKhongLuuSanPhamMoi() {
        Product existing = new Product("SKU-2", "Existing", 50_000L);
        Product input = new Product("SKU-2", "Another name", 60_000L);

        when(repository.findBySku("SKU-2"))
                .thenReturn(Optional.of(existing));

        assertThrows(DuplicateProductException.class,
                () -> sut.register(input));

        // Only verify the forbidden side effect.
        verify(repository).findBySku("SKU-2");
        verify(repository, never()).save(any(Product.class));
    }

    @Test
    void inputKhongHopLeThiKhongGoiRepository() {
        ProductService service = new ProductService(repository);
        Product invalid = new Product(" ", "Keyboard", 10_000L);

        assertThrows(IllegalArgumentException.class,
                () -> service.register(invalid));

        verifyNoInteractions(repository);
    }

    @Test
    void timSanPhamChuanHoaSku() {
        Product expected = new Product("SKU-3", "Mouse", 30_000L);
        when(repository.findBySku("SKU-3"))
                .thenReturn(Optional.of(expected));

        assertEquals(Optional.of(expected), sut.find(" SKU-3 "));
        verify(repository).findBySku("SKU-3");
    }
}
```

### What Do Mock Tests Prove?

- The service validates input before touching the repository.
- The service normalizes the SKU before looking it up.
- The service rejects duplicate products based on the result returned by the repository.
- The service saves the normalized product and returns the result of `save`.

These tests **do not prove** that the real repository has valid SQL, has a unique index, or actually writes data. When a test writes:

```java
when(repository.findBySku("SKU-1")).thenReturn(Optional.empty());
```

`Optional.empty()` is data decided by the test. The mock does not query any database to look for the product.

### Do Not Verify Every Internal Detail

There is no need to add `verifyNoMoreInteractions(repository)` after every test. If the service is refactored to call `existsBySku` or a legitimate cache lookup, the test could fail even though the contract has not changed. Verify only meaningful interactions, such as the SKU being normalized or not saving on duplicates.

## 5. Why Mocking a Repository Can Create a False Sense of Security

A test can stay green even when the repository implementation is broken, because the mock replaces the entire real repository.

Example:

```java
when(repository.findBySku("SKU-1"))
        .thenReturn(Optional.of(product));

assertEquals(Optional.of(product), sut.find("SKU-1"));
```

This test verifies that the service returns the result from the repository. It does not check:

- Whether SQL queries the right table/columns.
- Whether column names in the mapping match the schema.
- Whether `LIKE`, collation, or case sensitivity behaves properly.
- Whether unique constraints are actually enforced by the database.
- Whether transactions roll back on error.
- Whether pagination and sorting match the engine's behavior.
- Whether generated IDs or timestamps are populated properly.

Another anti-pattern is mocking the repository inside a test for the repository itself:

```java
@Test
void repositoryTimSanPham() {
    ProductRepository repository = mock(ProductRepository.class);
    when(repository.findBySku("SKU-1"))
            .thenReturn(Optional.of(product));

    assertTrue(repository.findBySku("SKU-1").isPresent());
}
```

This snippet only checks that the Mockito stub works. It **never invokes the repository implementation under test**. To test a repository, instantiate the real implementation and connect it to a database or an appropriate persistence environment.

## 6. In-Memory Fake: When a Test Needs a Stateful Store

A fake fits when a service or business flow needs multiple save/read operations within the same scenario. Rather than stubbing every call, we use a simple implementation of `ProductRepository`.

Example fake:

```java
package training.repositorytesting;

import java.util.HashMap;
import java.util.Map;
import java.util.Optional;

public final class InMemoryProductRepository
        implements ProductRepository {

    private final Map<String, Product> products = new HashMap<>();

    @Override
    public Optional<Product> findBySku(String sku) {
        return Optional.ofNullable(products.get(sku));
    }

    @Override
    public Product save(Product product) {
        if (products.containsKey(product.sku())) {
            throw new DuplicateProductException(product.sku());
        }
        products.put(product.sku(), product);
        return product;
    }

    public int size() {
        return products.size();
    }
}
```

This fake has real behavior:

- `save(product)` updates the map.
- `findBySku(sku)` reads from the exact map that was written.
- Consecutive calls observe the same state.
- No need to configure `when(...).thenReturn(...)` for each read.

Testing the service with the fake:

```java
package training.repositorytesting;

import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

class ProductServiceFakeTest {

    @Test
    void dangKyXongCoTheTimLaiSanPham() {
        InMemoryProductRepository repository =
                new InMemoryProductRepository();
        ProductService sut = new ProductService(repository);

        Product saved = sut.register(
                new Product(" SKU-10 ", " Monitor ", 2_500_000L)
        );

        assertEquals(
                new Product("SKU-10", "Monitor", 2_500_000L),
                saved
        );
        assertEquals(
                saved,
                sut.find("SKU-10").orElseThrow()
        );
        assertEquals(1, repository.size());
    }

    @Test
    void dangKyTrungSkuThiFakeVanBaoTonTrangThaiCu() {
        InMemoryProductRepository repository =
                new InMemoryProductRepository();
        ProductService sut = new ProductService(repository);

        Product original =
                sut.register(new Product("SKU-11", "Keyboard", 100_000L));

        assertThrows(DuplicateProductException.class,
                () -> sut.register(
                        new Product("SKU-11", "Changed", 200_000L)
                ));

        assertEquals(original, sut.find("SKU-11").orElseThrow());
        assertEquals(1, repository.size());
    }
}
```

This test runs the real `ProductService` together with the fake repository. It is useful when testing a stateful sequence of operations: registering then looking up again, or attempting a duplicate registration and confirming original data remains intact.

### A Fake Does Not Automatically Simulate a Database

Because the fake above uses a `Map`, it has important differences:

- No transactions or rollbacks.
- The fake checks duplicate SKUs using a `Map`, which is the fake's Java logic, not a database-enforced unique constraint.
- Does not simulate concurrency, locks, or isolation.
- Does not simulate SQL, collation, indexes, query planners, or database pagination.
- Does not auto-generate IDs, triggers, default values, or timestamps like a real schema.
- May have different semantics when comparing SKUs, nulls, or duplicate data.

This is a small fake for the **example's minimal contract**, not a database replica. The fake rejects duplicate SKUs to mirror the repository's insert rule, but it does not prove that a real unique index works or that two concurrent transactions cannot hit a race condition.

## 7. Making Fakes More Faithful Through the Repository Contract

A fake is only useful when its behavior is close enough to the contract expected by consuming code. Before writing a fake, write down the rules:

| Behavior | Contract to Specify |
| --- | --- |
| `findBySku` | Is SKU case-sensitive? Is it trimmed? Does missing return `Optional.empty()` or throw? |
| `save` | Insert or upsert? Does a duplicate key throw or update? Does it return the persisted entity or just accept it? |
| ID | Supplied by caller, generated by fake, or generated by a database sequence? |
| Ordering | Do list queries have a default order or require explicit sorting? |
| Transaction | When one step fails, do previous changes roll back? |
| Null | Are nulls rejected by the service, repository, or database? |
| Concurrency | Are there uniqueness or optimistic locking guarantees to verify? |

If the repository contract says `save` rejects existing SKUs, the fake can implement:

```java
@Override
public Product save(Product product) {
    if (products.containsKey(product.sku())) {
        throw new DuplicateProductException(product.sku());
    }
    products.put(product.sku(), product);
    return product;
}
```

But if the contract is upsert, that snippet is wrong. **The fake must reflect the chosen contract**, not impose arbitrary rules just for test convenience.

A useful practice is writing a shared contract test suite that runs against both the fake and the real repository adapter. The suite shares operations and expectations, while each implementation supplies its own fixture. That way, both the fake and the adapter are tested against the same basic contract, though the database still needs dedicated integration tests for transactions, indexes, and SQL.

## 8. When Do You Need a Real Database?

Use a real database when the test question involves behavior only the database can confirm:

- Whether SQL or JPQL queries are valid and executable.
- Whether entity, column, enum, relationship, and converter mappings are right.
- Whether unique, foreign key, and check constraints work.
- Whether transaction commit/rollback and propagation behave properly.
- Whether locking, isolation, concurrent updates, or optimistic versions work.
- Whether pagination, sorting, null ordering, collation, and data types behave right.
- Whether migrations create the right schema on the production engine.

A test using a mock repository cannot detect a broken column mapping if the mock bypasses mapping altogether. A map fake also cannot detect missing columns or uncreated unique indexes.

**Prefer the same database engine as production** when tests rely on engine-specific semantics. H2 can be very useful for quick checks, but it does not replace PostgreSQL/MySQL when the application depends on behavior specific to those engines.

### Integration Tests Need Isolation and Data Cleanup

A good integration test needs:

1. A database dedicated to tests—never production data.
2. Schema created from migrations or the exact schema mechanism the real app uses.
3. Test data with distinct IDs/SKUs, independent of test execution order.
4. Data cleanup via transaction rollback or intentional cleanup.
5. Repeatability and independence from other tests.
6. Verification of both real read/write operations and the constraint errors being guarded.

Not every test needs to spin up a database container. Pick representative tests for the adapter and critical persistence risks, while covering most service logic quickly with mocks/fakes.

## 9. Integration Test Example with a Real Database

If the application uses Spring Data JPA and PostgreSQL, you can use Testcontainers to start a dedicated PostgreSQL instance for tests. The following is an **integration test skeleton**; it requires compatible Spring Boot Test, Spring Data JPA, PostgreSQL JDBC driver, and Testcontainers dependencies in the project.

Illustrative entity and repository:

```java
package training.repositorytesting;

import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "products")
public class ProductEntity {
    @Id
    private String sku;

    private String name;
    private long priceCents;

    protected ProductEntity() {}

    public ProductEntity(String sku, String name, long priceCents) {
        this.sku = sku;
        this.name = name;
        this.priceCents = priceCents;
    }

    public String getSku() { return sku; }
    public String getName() { return name; }
    public long getPriceCents() { return priceCents; }
}
```

```java
package training.repositorytesting;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, String> {
}
```

Adapter converting between the domain model and the JPA entity:

```java
package training.repositorytesting;

import java.util.Optional;

final class JpaProductRepositoryAdapter implements ProductRepository {
    private final ProductJpaRepository jpaRepository;

    JpaProductRepositoryAdapter(ProductJpaRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Optional<Product> findBySku(String sku) {
        return jpaRepository.findById(sku).map(this::toDomain);
    }

    @Override
    public Product save(Product product) {
        ProductEntity entity = new ProductEntity(
                product.sku(), product.name(), product.priceCents()
        );
        return toDomain(jpaRepository.save(entity));
    }

    private Product toDomain(ProductEntity entity) {
        return new Product(
                entity.getSku(), entity.getName(), entity.getPriceCents()
        );
    }
}
```

Integration test:

```java
package training.repositorytesting;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.BeforeEach;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@DataJpaTest
@AutoConfigureTestDatabase(replace = AutoConfigureTestDatabase.Replace.NONE)
@Testcontainers
class ProductJpaRepositoryIntegrationTest {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine")
                    .withDatabaseName("catalog_test")
                    .withUsername("test")
                    .withPassword("test");

    @DynamicPropertySource
    static void databaseProperties(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired
    ProductJpaRepository jpaRepository;

    @PersistenceContext
    EntityManager entityManager;

    private ProductRepository repository;

    @BeforeEach
    void setUp() {
        repository = new JpaProductRepositoryAdapter(jpaRepository);
    }

    @Test
    void saveVaFindDocLaiDuLieuTuPostgres() {
        repository.save(new Product("SKU-DB-1", "Keyboard", 120_000L));

        // Flush SQL to the database then clear the persistence context so the next
        // read does not merely fetch the entity from the first-level cache.
        entityManager.flush();
        entityManager.clear();

        Product actual = repository.findBySku("SKU-DB-1").orElseThrow();

        assertEquals("Keyboard", actual.getName());
        assertEquals(120_000L, actual.getPriceCents());
    }
}
```

This example runs the real Spring Data JPA repository against a PostgreSQL container. It can uncover mapping/schema issues that a mock repository cannot see. However, to mirror production more accurately, the project should run real migrations rather than relying solely on Hibernate auto-generating the schema, and should explicitly test important constraints/transactions.

`@DataJpaTest` typically runs inside a test transaction and rolls back after each test method by default. Verify the project's datasource/schema configuration, because migrations and test transactions can be customized. If you need to test commits, isolation, or multi-transaction behavior, a default rollback test is not enough; design an appropriate integration test.

## 10. Three Complementary Test Layers

```text
                    Service unit test
                  Real ProductService
                    + Mockito mock
                  /      |       \
       input validation  duplicate  normalized SKU
                  \      |       /
                   +-----+------+

                  Stateful service test
                  Real ProductService
                    + in-memory fake
                  /      |       \
                save   find again  state changes

                  Persistence integration
               Real repository adapter
                    + real database
                  /      |       \
                SQL    mapping    constraints
               transaction / migration
```

Each layer catches a distinct category of bugs:

| Layer | Relative Speed | Bugs Typically Caught Well |
| --- | --- | --- |
| Unit with mock | Fast | Wrong service branch, wrong arguments, missing side effect call |
| Test with fake | Fast to moderate | Multi-step flows, state interactions, coordination bugs |
| Integration with real DB | Slower | SQL, mappings, schema, constraints, transactions, engine behavior |

Not every test needs to repeat the same assertion across every layer. A service test with mocks focuses on business decisions; a fake test focuses on stateful workflows; an integration test focuses on the adapter and database.

## 11. Choices That Commonly Lead to Flawed Tests

### 11.1. Mocking a Repository and Calling `verify` as If Data Were Saved

```java
verify(repository).save(product);
```

This line only confirms that the service called `save` on the mock with matching arguments. It **does not prove data was written to the database**. To verify real saving, you need an adapter/database test or a stateful fake (within the limits of a fake).

### 11.2. Using a Fake and Claiming SQL Is Correct

A fake backed by a `HashMap` does not execute SQL. If the production query has a broken `ORDER BY`, the fake can still return expected results based on how the `Map` was written. Do not use a fake to replace integration tests when SQL or mapping is the target.

### 11.3. Using a Real Database for Every Service Branch

If a test only needs to force `findBySku` to return `Optional.empty()` or throw an exception, starting a database for every case slows the suite and complicates setup. A mock is better suited to test how the service reacts to that return value.

### 11.4. Overly Clever Fakes

If a fake tries to recreate the whole database, transaction manager, locking, query planner, and mappings, it becomes a second database that can diverge from production. Keep fakes small around the contract needed for tests. Database-specific semantics must be tested with a real database.

### 11.5. Verifying Too Many Interactions

Avoid checking the call order of every repository method when order is not part of the contract. For example, a service might switch from `findBySku` to `existsBySku` or add caching while preserving user-visible behavior. Verify important inputs and side effects that truly need protection; use outcome assertions to keep tests stable across refactorings.

## 12. Transactions, Concurrency, and Unique Constraints

A mock or fake cannot by itself prove the transactional properties of a real database.

For instance, two concurrent requests registering `SKU-20`:

1. Request A calls `findBySku` and receives empty.
2. Request B also calls `findBySku` and receives empty.
3. Both attempt to `save`.

A unit test with a mock can verify that the service handles a duplicate-exception response if the repository throws one. But to prove the database allows only one row with that SKU, you need a real unique constraint and an integration test running two controlled transactions/concurrent requests.

Issues that must be tested at the database layer:

- Unique indexes/constraints.
- Foreign key and check constraints.
- Transaction rollback when a subsequent write step fails.
- Locking, isolation levels, and lost updates.
- Deadlocks/timeouts if they are significant risks.
- Migrations from previous schema versions.

**Do not rely on check-then-save in the service as a uniqueness guarantee.** Checking upfront provides friendly error messages, but a database constraint is the final line of defense under race conditions.

## 13. Diagnosing Repository and Service Tests

| Symptom | Possible Cause | How to Handle |
| --- | --- | --- |
| Service unit test passes, but production fails to find data | Mock always returns stubbed results; real query may be broken | Add an integration test for the repository adapter on an appropriate DB. |
| `verify(repository).save(...)` passes, but no row appears in DB | `verify` only confirms invocation on the mock | Test with the real repository adapter and a test database. |
| Fake test passes, but production unique constraint fails | Fake does not run DB constraints or has different semantics | Create an integration test verifying duplicate inserts against a real database. |
| Mock test has excessive stubbing | Test is simulating all of persistence rather than controlling a boundary | Keep stubs needed for service branches; consider a fake for stateful flows. |
| Test depends on order or data from an earlier test | Shared fake/mock/database state was not reset | Create fresh fixtures, explicit transactions/cleanup, and unique identifiers. |
| Fake test overwrites duplicate records while DB throws | Fake does not yet reflect the duplicate contract | Fix the fake to match the contract or stop using the fake to test that constraint. |
| Integration tests are slow from recreating context/containers | Different context configurations or container lifecycle not reused | Optimize config/caching carefully; do not drop critical integration coverage. |
| H2 passes, but PostgreSQL/MySQL fails | Differences in SQL, data types, collation, or transaction engine | Test on the production engine, e.g., via Testcontainers. |
| Test transaction rolls back, but message/email was still sent | Off-DB side effects do not participate in the transaction | Mock publisher in unit tests; use outbox/transactional messaging and appropriate integration tests. |
| Parallel tests cause duplicates or flakiness | Shared data, keys, or cleanup collisions | Use isolated schemas/databases/containers, unique keys, and deliberate synchronization. |
| `PotentialStubbingProblem` | Actual call differs from stubbed mock arguments | Inspect arguments passed by the service; do not mask bugs with broad matchers. |
| `UnnecessaryStubbingException` | Stub is unused in the scenario | Remove or move the stub into the test that needs it; avoid blanket `lenient()`. |

## 14. Workflow for Choosing How to Test a Repository

Before writing a test, follow this order:

1. **Identify the class under test.** If it is the service, keep the service real. If it is the repository adapter, keep the adapter real.
2. **Identify what you are trying to prove.** Business branch, stateful flow, or SQL/transactions?
3. **Pick the smallest test double that meets the goal.** Mock for single responses and verification; fake for simple stateful behavior.
4. **Choose a real database for persistence semantics.** Use a production-like engine if tests depend on engine behavior.
5. **Place assertions at the right layer.** Unit tests assert outputs/service effects; fake tests assert state; DB tests assert persisted rows/constraints/transactions.
6. **Keep fixtures independent.** No test-order dependency and no unintended shared mutable mock/fake/database state.
7. **Avoid over-verification.** Verify only calls that are part of the contract; do not lock down the full internal sequence of repository calls.

```text
Need to test service logic?
   -> Real service + mock repository

Need to test multiple save/read operations in one flow?
   -> Real service + in-memory fake

Need to test SQL, mappings, constraints, transactions?
   -> Real repository adapter + real database

Only need to test a pure domain algorithm?
   -> Real objects + JUnit assertions
```

## 15. Self-Check Practice Exercises

### Exercise A — Pick the Right Test Double

An `OrderService` uses `OrderRepository`, `PaymentGateway`, `Clock`, and `OrderEventPublisher`.

Propose choices for the service's unit tests:

- Repository returns an order present or absent.
- Gateway succeeds or throws a timeout.
- Clock determines whether the order has expired.
- Event publisher records emitted notifications.

Explain when to use mocks, when to use `Clock.fixed(...)`, and why a real database is not needed for every service branch.

### Exercise B — Write Unit Tests with a Mock Repository

Using `ProductService` from Section 3, write tests:

1. New SKU: `findBySku` returns empty, `save` returns the normalized product.
2. Duplicate SKU: `findBySku` returns an existing product, service throws `DuplicateProductException`.
3. Invalid SKU: throws `IllegalArgumentException` before calling the repository.

Keep the service real and mock only `ProductRepository`.

### Exercise C — Write a Stateful Fake

Use `InMemoryProductRepository` to register two products and look up each SKU. Attempt to register a duplicate SKU and determine whether the fake models the contract accurately. If `save` must reject duplicates, update the fake to throw an exception rather than silently overwriting.

### Exercise D — Spot False Confidence

A test calls `verify(repository).save(product)` and concludes "the database saved the product." Explain why this conclusion is wrong. Propose an integration test running the real repository adapter to read the record back from the database.

### Exercise E — Test Unique Constraints

Design an integration test inserting two rows with the same SKU into the test database. Identify the exception or constraint error received by the adapter. Explain why a `Map` fake or mock repository does not prove the production unique index works.

### Exercise F — Compare H2 and the Production Engine

The application uses PostgreSQL, but integration tests run on H2. Name at least three differences that can cause tests to pass on H2 yet fail in production: SQL syntax, data types, collation, locking/isolation, sequences, or constraint behavior. Select key tests to run against real PostgreSQL with Testcontainers.

### Exercise G — Reduce Over-Verification

A unit test verifies the exact sequence `findBySku`, `existsBySku`, `save`, `findBySku` and `verifyNoMoreInteractions`. After refactoring the service to use a cache and skip `existsBySku`, the test fails even though users get the exact same result. Rewrite it to protect outcomes and required interactions without locking unimportant internal calls.

## 16. Checklist Before Choosing a Mock, Fake, or Real Database

- [ ] I clearly distinguish whether I am testing the service or the repository adapter.
- [ ] I keep the SUT real and replace only the dependency that needs isolation.
- [ ] I use Mockito mocks to control responses and verify meaningful interactions.
- [ ] I use fakes when stateful behavior across multiple operations is needed and the fake reflects a clear contract.
- [ ] I do not treat a `Map` fake as equivalent to a production database.
- [ ] I use a real database when I need to verify SQL, mappings, constraints, transactions, locking, or migrations.
- [ ] I choose a database engine close to production when engine semantics matter.
- [ ] I do not conclude that `verify(repository).save(...)` means data was persisted.
- [ ] I do not use a mock repository in tests of the repository adapter itself.
- [ ] I place stubs close to the test that needs them and avoid redundant stubbing in shared setup.
- [ ] I do not verify every internal call if it is not part of the contract.
- [ ] I isolate data and cleanup so tests repeat independently.
- [ ] I test race conditions/unique constraints at the database layer rather than relying on check-then-save.
- [ ] I understand that transaction rollback does not automatically roll back off-DB messages/emails.
- [ ] I maintain representative integration tests even when mock/fake unit tests cover many branches.

**Conclusion:** Mocking a repository lets you test that a service reacts properly to data and errors from its dependency; an in-memory fake helps test stateful flows with a simple implementation; a real database verifies SQL, mappings, constraints, and transactions. These three approaches complement one another. Choose based on **the responsibility under test**, keep mocks at the right boundary, keep fakes small around the contract, and reserve integration tests for behaviors only a real database can prove. That way, your test suite stays fast for most scenarios while providing trustworthy evidence for the persistence layer.
