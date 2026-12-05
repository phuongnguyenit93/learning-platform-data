# Testing fragments and verifying configuration wiring

A fragment class might pass when instantiated directly with `new`, yet the application's repository still calls the wrong implementation or fails to find the fragment. Conversely, a context starting cleanly does not prove queries, transactions, and persistence units were chosen right. Testing custom repositories requires evidence for both behavior and wiring.

In Spring Data JPA, a fragment is part of repository composition. Therefore, the critical entry point for integration tests is the repository proxy that services actually use. This lesson uses Spring Data JPA 3.5, Spring Boot 3.5, Spring Framework 6.2, and JUnit Jupiter as reference for the examples.

## 1. Separate three testing goals

| Test layer | What to prove | What remains unproved |
|---|---|---|
| Fragment unit test | Validation, input normalization, isolated logic branches. | Discovery, repository composition, transaction proxies. |
| JPA integration test via repository | Real queries, mappings, returned data, and composed fragment. | Full profiles, deployment configuration, and app dependencies. |
| Application configuration test | Real configuration loaded, right beans, persistence units, and policies. | Every network condition or production database detail. |

You do not need to repeat every unit case in a full application context. Pick a focused set of integration tests with defect-exposing data and a suitable smoke test for critical configuration points.

A useful question before each test: "If we dropped the fragment configuration or pointed to the wrong implementation, would this test fail for the right reason?" If a test still passes because it manually constructs the implementation, it is not testing that wiring.

## 2. Illustrative fragment contract

Suppose we need to read paid orders for a tenant, newest first, with a row limit. Contract:

```text
Chỉ tenant được yêu cầu.
Chỉ trạng thái PAID.
Sắp xếp createdAt DESC, id DESC.
Số hàng tối đa theo maxResults, trong khoảng 1..100.
Trả DTO, không cần tải toàn bộ graph entity.
```

DTO and fragment interface:

```java
import java.math.BigDecimal;

public record OrderSummary(Long id, String orderNumber, BigDecimal totalAmount) {
}
```

```java
import java.util.List;

public interface PurchaseOrderReports {
    List<OrderSummary> listPaidSummaries(Long tenantId, int maxResults);
}
```

Repository exposing the fragment:

```java
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long>, PurchaseOrderReports {
}
```

`listPaidSummaries` is designed as a custom operation rather than relying on a derived query name to express the entire contract.

## 3. Intentional implementation and configuration

Assume types reside in package `com.example.orders.persistence`. The project chooses implementation suffix `Jpa` instead of the default `Impl`:

```java
package com.example.orders.persistence;

import java.util.List;

import jakarta.persistence.EntityManager;
import org.springframework.transaction.annotation.Transactional;

public class PurchaseOrderReportsJpa implements PurchaseOrderReports {

    private final EntityManager entityManager;

    public PurchaseOrderReportsJpa(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Override
    @Transactional(readOnly = true)
    public List<OrderSummary> listPaidSummaries(
            Long tenantId,
            int maxResults) {
        if (tenantId == null || maxResults < 1 || maxResults > 100) {
            throw new IllegalArgumentException("Invalid report request");
        }

        return entityManager.createQuery("""
                select new com.example.orders.persistence.OrderSummary(
                    o.id, o.orderNumber, o.totalAmount)
                from PurchaseOrder o
                where o.tenantId = :tenantId
                  and o.status = :status
                order by o.createdAt desc, o.id desc
                """, OrderSummary.class)
                .setParameter("tenantId", tenantId)
                .setParameter("status", OrderStatus.PAID)
                .setMaxResults(maxResults)
                .getResultList();
    }
}
```

Corresponding production configuration:

```java
package com.example.orders.persistence;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.jpa.repository.config.EnableJpaRepositories;

@Configuration(proxyBeanMethods = false)
@EnableJpaRepositories(
        basePackageClasses = PurchaseOrderRepository.class,
        repositoryImplementationPostfix = "Jpa")
public class OrderPersistenceConfiguration {
}
```

This configuration assumes JPA infrastructure, entity scanning, and transaction manager are already provided by the application. Avoid declaring overlapping scan configurations for the same repository group unintentionally.

Spring Data finds fragment implementations according to scan scope and configured conventions. Default suffix is `Impl`; changing `repositoryImplementationPostfix` changes the implementation name infrastructure looks for. [Spring Data JPA 3.5: Fragment Configuration](https://docs.spring.io/spring-data/jpa/reference/3.5/repositories/custom-implementations.html#repositories.custom-implementations.configuration).

Choosing a different suffix here is not a recommendation to customize every project. Here it creates a concrete configuration requirement that the test suite must prove is applied.

## 4. Minimal entity for persistence examples

```java
package com.example.orders.persistence;

import java.math.BigDecimal;
import java.time.Instant;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "order_number", nullable = false)
    private String orderNumber;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Column(name = "total_amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            Long tenantId,
            String orderNumber,
            OrderStatus status,
            Instant createdAt,
            BigDecimal totalAmount) {
        this.tenantId = tenantId;
        this.orderNumber = orderNumber;
        this.status = status;
        this.createdAt = createdAt;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }
}
```

```java
package com.example.orders.persistence;

public enum OrderStatus {
    PENDING, PAID, CANCELLED
}
```

The entity trims business logic to focus on testing the fragment. Real schemas still must be managed per project process, including data types, constraints, and indexes needed for queries.

## 5. Unit tests: test what can be isolated

Input validation should be tested fast without a database:

```java
import jakarta.persistence.EntityManager;
import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

import static org.assertj.core.api.Assertions.assertThatIllegalArgumentException;
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.verifyNoInteractions;

class PurchaseOrderReportsUnitTest {

    @Test
    void rejectsMissingTenantBeforeTouchingPersistence() {
        EntityManager entityManager = mock(EntityManager.class);
        PurchaseOrderReportsJpa fragment =
                new PurchaseOrderReportsJpa(entityManager);

        assertThatIllegalArgumentException().isThrownBy(() ->
                fragment.listPaidSummaries(null, 10));

        verifyNoInteractions(entityManager);
    }

    @ParameterizedTest
    @ValueSource(ints = {-1, 0, 101})
    void rejectsInvalidLimitBeforeTouchingPersistence(int limit) {
        EntityManager entityManager = mock(EntityManager.class);
        PurchaseOrderReportsJpa fragment =
                new PurchaseOrderReportsJpa(entityManager);

        assertThatIllegalArgumentException().isThrownBy(() ->
                fragment.listPaidSummaries(10L, limit));

        verifyNoInteractions(entityManager);
    }
}
```

If the test sits in another package, add imports for the example types. These tests prove bad inputs are blocked before touching persistence operations.

They do not prove `@Transactional` takes effect: an object created with `new` does not automatically receive a Spring proxy. Nor do they prove the repository discovered the `Jpa`-suffixed class.

Do not mock the entire `createQuery`, `setParameter`, `setMaxResults`, `getResultList` chain and treat that as proof the JPQL works. A query with a wrong entity name or wrong constructor can still pass a pre-stubbed mock chain.

## 6. Integration tests: invoke through the injected repository

A slice test can import the production configuration itself:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.junit.jupiter.api.Test;

import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.context.annotation.Import;
import org.springframework.test.context.bean.override.mockito.MockitoSpyBean;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.verify;

@DataJpaTest
@Import(OrderPersistenceConfiguration.class)
class PurchaseOrderReportsIntegrationTest {

    @Autowired
    PurchaseOrderRepository repository;

    @PersistenceContext
    EntityManager entityManager;

    @MockitoSpyBean(name = "purchaseOrderReportsJpa")
    PurchaseOrderReportsJpa fragment;

    @Test
    void delegatesToConfiguredFragmentAndReturnsExpectedRows() {
        persist(10L, "A", OrderStatus.PAID, "2026-01-01T12:00:00Z", "100.00");
        persist(10L, "B", OrderStatus.PENDING, "2026-01-01T14:00:00Z", "200.00");
        persist(20L, "C", OrderStatus.PAID, "2026-01-01T15:00:00Z", "300.00");
        persist(10L, "D", OrderStatus.PAID, "2026-01-01T11:00:00Z", "50.00");
        persist(10L, "E", OrderStatus.PAID, "2026-01-01T10:00:00Z", "25.00");
        entityManager.flush();
        entityManager.clear();

        List<OrderSummary> rows = repository.listPaidSummaries(10L, 2);

        assertThat(rows)
                .extracting(OrderSummary::orderNumber)
                .containsExactly("A", "D");
        assertThat(rows.get(0).totalAmount())
                .isEqualByComparingTo("100.00");
        verify(fragment).listPaidSummaries(10L, 2);
    }

    private void persist(
            Long tenantId,
            String number,
            OrderStatus status,
            String createdAt,
            String totalAmount) {
        entityManager.persist(new PurchaseOrder(
                tenantId,
                number,
                status,
                Instant.parse(createdAt),
                new BigDecimal(totalAmount)));
    }
}
```

The test assumes package and primary configuration allow discovering the example entities, test/JPA dependencies are present, and a test database is prepared. If the application already imports this configuration another way, avoid creating a competing scan configuration just to make the test pass.

Intentional control data:

- B is newer yet not PAID, so it must be excluded.
- C is newer yet belongs to another tenant, so it must be excluded.
- E is valid yet outside the two-row limit.
- A and D verify ordering alongside DTO mapping.

Flush/clear ensures the test passes through real persistence state rather than merely reading data sitting in memory. For dialect, schema, or native SQL bugs, use a representative database rather than solely an embedded database.

## 7. What role does a spy play and how should it not be used?

In the example, the spy wraps an already existing fragment bean. It preserves the real implementation and lets you verify that public repository calls actually reach the intended fragment.

`@MockitoSpyBean` requires a matching bean to already exist for wrapping, unlike mock mechanisms that can replace or create beans. This is helpful when the goal is verifying discovery. Specify the right bean name or qualifier when multiple implementations exist. [Spring Framework 6.2: MockitoSpyBean](https://docs.spring.io/spring-framework/reference/6.2/testing/annotations/integration-spring/annotation-mockitobean.html).

Do not stub the method under test to return a fixed result. If you write:

```text
Khi fragment.listPaidSummaries(...) được gọi,
luôn trả hai DTO đã chuẩn bị.
```

then the test no longer tests the real query implementation, even though `verify` still passes.

A spy is supplementary evidence for a specific wiring requirement. You do not need spies for every fragment when behavioral results and configuration tests suffice. Avoid turning the test suite into a checklist of internal calls outside the contract.

When transaction proxies or other advice participate, check how your framework version's spy tooling handles proxied beans. Do not unwrap the target and call it directly in an integration test meant to test advice.

## 8. Use @DataJpaTest within its proper scope

`@DataJpaTest` focuses on JPA and does not scan all application components and configurations like a full context. By default these tests run inside a transaction and roll back after each method. You may need to import configurations or collaborators that the slice does not load automatically. [Spring Boot 3.5: Data JPA Tests](https://docs.spring.io/spring-boot/3.5/reference/testing/spring-boot-applications.html#testing.spring-boot-applications.autoconfigured-spring-data-jpa).

Distinguish two actions:

```text
Import cấu hình repository production
    -> kiểm tra cấu hình đó trong phạm vi slice

Tạo một cấu hình repository mới chỉ trong test
    -> kiểm tra cấu hình mới, chưa chứng minh production dùng nó
```

A test declaring `@Bean PurchaseOrderReportsJpa` itself may be useful when testing the bean in isolation, yet if the goal is convention discovery, it takes a shortcut. Infrastructure no longer has to find the implementation the way production intends.

Similarly, changing `repositoryImplementationPostfix="Jpa"` to `Impl` in a test-only configuration and renaming the test class to match does not prove the production application is configured right.

## 9. Verify configuration is applied via distinguishable behavior

A "context boots without error" assertion is usually too weak when fallback paths exist. Choose a property that is true only when the critical configuration took effect.

| Configuration to verify | Appropriate behavioral evidence |
|---|---|
| Custom fragment suffix | Call custom method via repository and verify real implementation. |
| Selection among multiple fragments with same signature | Result reflects desired policy, optionally with selective spy. |
| Custom base repository class | Call a public behavior altered by that base class and verify results. |
| Configuration limit via property | Use a test value different from default and verify the limit takes effect. |
| Selecting EntityManagerFactory | Sentinel data existing only in the target persistence unit is returned. |
| Selecting transaction manager | Verify boundaries and rollback on the exact resource involved. |
| Named beans or qualifiers | No ambiguity and calls use the right collaborator. |

Do not assert only the final proxy class name. Runtime names can vary across JDKs, AOP configs, or versions; public contracts are usually more durable.

A test checking "value equals default" also fails to prove external configuration was bound. If the property was ignored and fallback matched expectations, the test still passes. Pick a valid sentinel value to make the difference observable.

## 10. Default test transactions can hide fragment bugs

In the integration test above, a test transaction was already active before calling the fragment. Hence it fits testing the query yet is insufficient to prove the fragment's `@Transactional(readOnly=true)` opens a transaction when a caller lacks an outer transaction.

Even if you delete the annotation on the implementation, read queries can still run or join the existing test transaction. Passing tests do not mean the fragment's transaction metadata was verified.

If the goal is transaction behavior, write a separate test not running under a test-managed transaction, for example using:

```java
@Transactional(propagation = Propagation.NOT_SUPPORTED)
```

on the appropriate test method/class. Then fixtures must be set up and cleaned up using intentional transactions, such as `TransactionTemplate`, because automatic whole-test rollback is no longer active. Spring Test supports `NOT_SUPPORTED` or `NEVER` to avoid running tests inside a test-managed transaction. [Spring Framework: Test-managed Transactions](https://docs.spring.io/spring-framework/reference/6.2/testing/testcontext-framework/tx.html).

A transaction test may need to:

1. Confirm the caller has no active transaction.
2. Invoke through the repository proxy.
3. Observe transaction status inside a suitable collaborator/execution path.
4. For write operations, trigger an error after changes and verify rollback per contract.
5. Inspect resulting data from a separate read context/transaction.

Do not measure read-only merely by attempting a write and expecting every database to reject it. Read-only can be a hint with specific optimizations, not a universal write-blocking mechanism.

When an outer service transaction exists, attributes of the participating transaction also affect behavior. Testing the fragment alone and testing a business unit of work have different goals.

## 11. When do you need a full application configuration test?

A slice test importing production configuration still does not prove the real application entry point loads that configuration. Nor may it carry the same profiles, conditional beans, or persistence unit selection.

Include some tests booting the real app with `@SpringBootTest` when:

- Multiple repository groups or persistence units exist.
- Configuration depends on profiles or properties.
- Custom base classes, factories, or post-processors exist.
- Multiple implementations and critical qualifiers exist.
- You need to confirm real configuration is component-scanned/imported properly.

Example test skeleton:

```java
@SpringBootTest(webEnvironment = SpringBootTest.WebEnvironment.NONE)
@ActiveProfiles("repository-contract")
class RepositoryApplicationConfigurationTest {
    // Inject repository từ entry point ứng dụng thật.
    // Chuẩn bị dữ liệu trong database kiểm thử biệt lập.
    // Gọi custom operation qua repository và assert hợp đồng cần kiểm tra.
}
```

The skeleton above is not yet a complete test; declare dependencies, data setup, and cleanup accordingly. What matters is not manually importing an alternate path to compensate for production configuration failing to load when the main goal is testing that loading path.

Do not combine `@DataJpaTest` and `@SpringBootTest` on the same class trying to get both scopes. Choose one suitable bootstrap model for each goal.

## 12. Multiple persistence units need data proving the path

If two databases both have a `purchase_orders` table, a fragment using the wrong `EntityManager` can still execute without errors. Identical test data on both sides hides the bug.

Prepare distinct sentinel data:

```text
Database orders: một đơn PAID với số ORDERS-SENTINEL
Database archive: một đơn PAID với số ARCHIVE-SENTINEL
```

Then invoke the operation through the orders-group repository and confirm only data specified from the right source is returned.

Check these points:

- Repository scanning belongs to the right base packages.
- `entityManagerFactoryRef` and `transactionManagerRef` are selected per group.
- Fragments receive the right `EntityManager`/qualifier/persistence unit.
- Test transactions or fixtures do not accidentally mask source-selection errors.

Do not assert merely that a bean has a non-null field. A valid reference pointing to the wrong resource is still a configuration bug.

## 13. Test databases and schemas must reflect the target

Embedded databases fit many simple JPQL checks, yet do not prove correctness of native SQL, locking, or database-specific syntax.

When using a database container or dedicated test database:

- Use drivers and versions representative of the target environment.
- Run real migrations when schema compatibility is the goal.
- Supply test URLs and credentials via an appropriate configuration mechanism.
- Confirm the test framework does not replace the DataSource unintentionally.
- Isolate test data with predictable cleanup.

If you let Hibernate auto-generate schemas from entities alone, tests may miss production migrations missing columns or having wrong index names. Conversely, query-behavior tests do not necessarily need to assert every index if that is not their goal.

Do not use a shared developer database or a production system just to prove fragment discovery.

## 14. Data cases usually worth testing

For a read fragment like the example, choose by risk:

| Data case | What it guards against |
|---|---|
| Another tenant still matching status | Scope condition omitted. |
| Different status yet newer date | Filtering before row limit applied as intended. |
| More valid rows than limit | Limit is actually applied. |
| Two rows sharing `createdAt` | ID tie-breaker is stable. |
| No matching results | Returns empty collection per contract. |
| Amount with scale or null per schema | Constructor/result mapping compatible. |
| Unqualified fixtures | Does not return rows because query dropped filters. |

For write fragments, also test:

- Affected row counts and database state after commit/rollback.
- Validation before side effects.
- Persistence context state after bulk operations.
- Versions/optimistic locking or locks when part of the contract.
- Idempotency or concurrency conditions if the use case requires them.

Do not assert SQL verbatim string-by-string in every test if the provider can generate different aliases while semantics remain right. When performance or query count is the goal, use dedicated instrumentation with controlled scope and cache settings.

## 15. Common sources of false-positive tests

| Practice | Why it is insufficient |
|---|---|
| `new FragmentImpl(...)` and query passes | Bypasses discovery and repository composition. |
| Mocking the repository/fragment under test itself | May only be testing stubbed data. |
| Manually declaring a bean to fix missing implementation | Masks convention or scan-configuration bugs. |
| Asserting only that context starts | May not have called methods, or metadata is lazy. |
| Testing all inputs on uniform data | Lacks controls to detect missing filters. |
| Always running under a test transaction | Masks missing transactions or wrong fragment boundaries. |
| Re-reading the same just-modified entity | May be reading persistence-context state without testing SQL/mapping. |
| H2 passes so concluding production native SQL is right | Dialects and schemas can differ. |
| Asserting a property equal to its default | Unknown whether external configuration was applied. |
| Test creates configuration differing from production | Proves only that test configuration works. |

A test does not need to deliberately break the system on every run. Still, when designing tests, reason through whether critical configuration bugs would genuinely be distinguished by the suite.

## 16. Diagnosing when fragment tests fail

```text
Context chưa khởi động
    -> scan, entity mapping, query parsing, hạ tầng JPA, fragment discovery

Context có nhưng custom method không tới đúng implementation
    -> composition, tên/postfix, bean name, chữ ký, qualifier

Đúng implementation nhưng kết quả sai
    -> JPQL/Criteria/SQL, dữ liệu, parameter, limit, sort, DTO mapping

Kết quả đậu nhưng transaction sai
    -> ambient transaction, proxy, metadata, transaction manager

Slice đậu nhưng application test lỗi
    -> profile, conditional configuration, imports, nhiều persistence unit
```

Keep root-cause stack traces and test requests/inputs clear. A "No property ... found" error on a custom method can indicate the method was treated as a derived query because the fragment was not composed, not necessarily that the entity needs a property of that name.

If a spy reports no bean exists to wrap, check bean existence via real discovery before switching to a newly created mock. Changing test tools just to make the context boot can erase the ability to catch what is broken.

## 17. Check your understanding

**Is a unit test calling the fragment directly enough to prove postfix is configured properly?**

No. It bypasses implementation discovery and repository composition. You must invoke the repository proxy in an appropriate context.

**Why should integration tests include data from another tenant with the same status?**

To catch omitted scope filters. Single-tenant data hides many query bugs.

**Does spying the implementation replace verifying database results?**

No. Verify checks the call path, yet the query can still be wrong. Behavioral assertions are needed alongside wiring checks.

**Why can @DataJpaTest hide a fragment missing @Transactional?**

Because tests normally already have an outer transaction. The method can run inside that transaction without proving the fragment's own metadata creates the right boundary.

**Does importing the real repository configuration into a slice prove the main application loads it?**

Not yet. The slice explicitly imported it; a full configuration test is needed if production loading paths are a risk to guard.

**With two databases sharing the same schema, is a query succeeding without errors proof it hit the right persistence unit?**

Not yet. Use distinct sentinel data and verify behavior against the designated source.

**When is a configuration-value test stronger?**

When it picks a value different from the fallback and verifies observable effects, rather than merely checking a field exists or always equals the default.

Good fragment testing maintains a chain of evidence from the public repository through the implementation, queries, and right resources. Separating logic, composition, and application configuration into clear goals lets the test suite catch real bugs instead of only confirming a manually instantiated implementation can run.
