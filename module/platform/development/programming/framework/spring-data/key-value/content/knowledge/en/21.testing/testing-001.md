# Unit Testing the Service Layer and the Limitations of Mock Repositories

When testing a Spring Data KeyValue application, two questions should be separated: whether the service implements the business rules correctly, and whether the repository/adapter stores and queries data properly. Service-layer unit tests typically use mock repositories to isolate business logic. This approach is fast and focused, but mocks do not execute the real Spring Data implementation, do not verify entity mapping, and do not prove that `MapKeyValueAdapter` behaves correctly.

For thorough verification, combine unit tests using mocks with integration tests that initialize real repositories backed by a Map adapter. Unit tests verify service decisions and repository calls; integration tests verify the repository proxy, keyspaces, IDs, derived queries, and actual storage behavior. With an in-memory Map, tests must also manage data cleanup between runs because `@Transactional` does not automatically roll back Map changes.

## 1. Separating Testing Scopes

Each layer answers a different set of questions:

| Scope | Real Components | Mockable Components | What to Verify |
|---|---|---|---|
| Service unit test | Service and business logic | Repository, clock, or external collaborators | Business conditions, outcomes, exceptions, and repository calls. |
| Repository integration test | Repository proxy, mapping, KeyValueTemplate, and Map adapter | Unrelated external services | `@Id`, keyspace, CRUD, derived queries, and adapter semantics. |
| Application integration test | Multiple beans in the ApplicationContext | External systems if needed | Wiring, configuration, events, transaction boundaries, and cross-layer flows. |

There is no need to start the entire Spring context for every service unit test. Conversely, you should not rely on a mock repository to conclude that a derived query or adapter works properly.

## 2. Example Service Under Test

Suppose an application manages product quantities. The service allows reserving stock if the ID exists, the requested quantity is valid, and sufficient inventory is available.

Entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private int quantity;
    private String category;

    public Product(String id, String name, int quantity, String category) {
        this.id = id;
        this.name = name;
        this.quantity = quantity;
        this.category = category;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public int getQuantity() { return quantity; }
    public String getCategory() { return category; }
    public void setQuantity(int quantity) { this.quantity = quantity; }
}
```

Repository:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, String> {

    List<Product> findByCategory(String category);
}
```

Service:

```java
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product reserve(String id, int amount) {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        Product product = products.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Product not found: " + id));

        if (product.getQuantity() < amount) {
            throw new IllegalStateException("Insufficient stock");
        }

        product.setQuantity(product.getQuantity() - amount);
        products.save(product);
        return product;
    }
}
```

This service has three branches to test: invalid requested quantity, product not found, and insufficient stock. For the valid case, the service decreases the quantity and instructs the repository to save the modified entity.

## 3. Writing Unit Tests with Mockito

Unit tests do not need an ApplicationContext. Mockito creates a fake repository so the service receives its dependency via the constructor:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import java.util.Optional;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductServiceTest {

    @Mock
    private ProductRepository products;

    @InjectMocks
    private ProductService service;

    @Test
    void reserveDecreasesQuantityAndSavesProduct() {
        Product product = new Product("p-1", "Coffee", 10, "DRINK");
        when(products.findById("p-1")).thenReturn(Optional.of(product));

        Product result = service.reserve("p-1", 3);

        assertEquals(7, result.getQuantity());
        verify(products).findById("p-1");
        verify(products).save(product);
    }

    @Test
    void reserveRejectsNonPositiveAmountBeforeRepositoryAccess() {
        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("p-1", 0));

        verify(products, never()).findById("p-1");
        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
    }

    @Test
    void reserveFailsWhenProductDoesNotExist() {
        when(products.findById("missing")).thenReturn(Optional.empty());

        assertThrows(IllegalArgumentException.class,
                () -> service.reserve("missing", 1));

        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
    }

    @Test
    void reserveDoesNotSaveWhenStockIsInsufficient() {
        Product product = new Product("p-1", "Coffee", 2, "DRINK");
        when(products.findById("p-1")).thenReturn(Optional.of(product));

        assertThrows(IllegalStateException.class,
                () -> service.reserve("p-1", 3));

        verify(products, never()).save(org.mockito.ArgumentMatchers.any(Product.class));
        assertEquals(2, product.getQuantity());
    }
}
```

`@ExtendWith(MockitoExtension.class)` initializes Mockito for JUnit 5. `@Mock` creates a fake repository, while `@InjectMocks` creates the service and injects the mock into the matching constructor or field.

The tests verify business outcomes, exceptions, and significant interactions with the repository. There is no need to verify every internal call; only verify interactions that matter to the service contract, such as not saving when stock is insufficient.

## 4. Stubbing and Verifying Properly

A mock does not contain data on its own. Tests must declare the behavior the service expects:

```java
when(products.findById("p-1"))
        .thenReturn(Optional.of(product));
```

After invoking the service, use `verify` to confirm interactions:

```java
verify(products).save(product);
verify(products, never()).deleteById("p-1");
```

If you need to inspect the object passed into the repository, you can use `ArgumentCaptor`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.mockito.Mockito.verify;

import org.mockito.ArgumentCaptor;

ArgumentCaptor<Product> captor = ArgumentCaptor.forClass(Product.class);
verify(products).save(captor.capture());
assertEquals(7, captor.getValue().getQuantity());
```

A captor is useful when the service creates a new entity or transforms data before saving. If the service mutates the same object received from the mock, remember that the mock is returning the exact instance created by the test; that does not fully simulate an adapter converting or copying objects.

Do not rely on default mock return values. Unstubbed methods may return `null`, `false`, `0`, or the default value for the return type. For `Optional`, collections, and calls that affect business branches, stub explicitly so the test clearly expresses its input data.

## 5. What Can a Mock Repository Not Verify?

Mocking a repository interface only creates a fake object that responds to calls according to stubs. It does not run the repository proxy generated by Spring Data. Therefore, the service tests above do not prove that:

- `@Id` is recognized properly and the repository ID type matches the entity.
- `@KeySpace` or the keyspace resolver selects the right namespace.
- `findByCategory` is parsed and generates a query successfully.
- `existsById`, `count`, `save`, and `delete` have the right semantics with the adapter.
- `KeyValueTemplate` passes the right ID, entity, and keyspace down to the adapter.
- `SpelQueryEngine` evaluates expressions and accesses properties correctly.
- Sorting, null handling, nested properties, or events work properly.
- The Map adapter holds references, handles duplicate keys, or manages concurrent access as expected.
- Data persists across restarts.

For example, a mock repository can still be created even if the interface declares a misspelled `findByCatgory(...)`. Mockito does not require Spring Data to parse method names. A `PropertyReferenceException` can only be caught when Spring creates the real repository and parses the derived query.

## 6. Integration Testing with a Real Map Repository

To test the repository, initialize an ApplicationContext with `@EnableMapRepositories` and inject the real repository:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
class MapRepositoryTestConfiguration {
}
```

Test using Spring TestContext:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void cleanStore() {
        products.deleteAll();
    }

    @Test
    void storesAndFindsProductByDerivedQuery() {
        products.save(new Product("p-1", "Coffee", 10, "DRINK"));
        products.save(new Product("p-2", "Tea", 8, "DRINK"));
        products.save(new Product("p-3", "Notebook", 20, "OFFICE"));

        List<Product> drinks = products.findByCategory("DRINK");

        assertEquals(2, drinks.size());
        assertTrue(products.existsById("p-1"));
        assertEquals(3L, products.count());
    }
}
```

`@SpringJUnitConfig` creates a Spring context for the test. `@EnableMapRepositories` registers repository proxies backed by the Map infrastructure. The test above verifies that the real repository is initialized, the derived query `findByCategory` executes, and basic operations return results matching the stored data.

Place `ProductRepository` in the configured package so repository scanning finds the interface. If the project structure differs, adjust `basePackageClasses` or `basePackages` accordingly. In applications with custom template configurations, tests must import the corresponding adapter/template configuration instead of accidentally testing a different default store.

## 7. Cleaning Up Data Between Tests

The Map adapter holds data in the ApplicationContext's memory. Spring TestContext may cache and reuse contexts across test classes. Consequently, data from a previous test may still remain when the next test runs.

A simple approach is to call `repository.deleteAll()` in `@BeforeEach` or `@AfterEach`. Another option is to use unique IDs per test and clean up the created entries. Choose a strategy that fits the keyspace scope and how tests run in parallel.

Do not rely on `@Transactional` on tests to roll back a Map repository. `MapKeyValueAdapter` does not participate in a transaction manager, so test transactions do not automatically restore the Map state after a test finishes. If tests run in parallel on the same context, `deleteAll()` can also delete another test's data; use isolated contexts/stores or coordinate test execution.

## 8. Testing Mapping and Keyspaces

Repository integration tests should include cases where the same ID appears in two different keyspaces. For example, both `Product` and `Customer` have ID `42`, but are mapped to `products` and `customers`.

Verify:

1. Save Product and Customer with the same ID.
2. Read Product through the Product repository and Customer through the Customer repository.
3. Delete Product.
4. Confirm Customer still exists.

This test uses the real adapter to verify identifier scoping by `(keyspace, ID)`. A mock repository can return any stubbed object, so it cannot verify keyspace isolation.

In addition, check that the ID type in the generic repository matches the `@Id` property type. For a `UUID` ID, the repository must declare `CrudRepository<Entity, UUID>`; do not use `String` merely because the ID is exposed as a string in an API.

## 9. Service Testing and Repository Testing Have Different Goals

| Scenario | Service Unit Test with Mock | Real Repository Integration Test |
|---|---|---|
| Invalid order quantity | Suitable | Unnecessary for testing this rule. |
| Product not found | Stub `Optional.empty()` and check exception | Can test `findById` behavior with missing data. |
| Insufficient stock | Suitable for verifying service does not call save | Can test persistence after valid operations. |
| Derived query with wrong property | Not detected | Caught when the repository is created. |
| Wrong `@Id` or keyspace | Not detected | Verified with the real adapter. |
| Different keyspaces using the same ID | Cannot be proven | Can be verified directly. |
| Events or query engine | Only testable if mocking separate collaborators | Requires real context and template/adapter. |
| Map rollback | Cannot test actual transactions | Requires integration test with proper transaction setup; Map still does not roll back automatically. |

Unit tests should be numerous and fast to cover business branches. Integration tests should focus on persistence contracts at risk of failing due to configuration or adapter differences.

## 10. Common Testing Mistakes

| Mistake | Why It Is Bad | How to Fix |
|---|---|---|
| Using mock repositories to conclude queries work | Mocks do not create repository proxies or parse method names | Add integration tests with real repositories. |
| Not stubbing `findById` | Mocks return default values, causing tests to take unintended branches | Explicitly stub `Optional.of` or `Optional.empty`. |
| Verifying every internal call | Tests couple to implementation and break easily on refactoring | Only verify interactions significant to the service contract. |
| Not cleaning up the Map store | Stale test data makes results order-dependent | Use explicit cleanup or isolated stores/contexts. |
| Expecting `@Transactional` to roll back Map | Map adapter does not enlist in transactions | Clean up data explicitly or use a transactional backend when needed. |
| Only checking result counts | Fails to confirm the right entity or keyspace | Check IDs, fields, and keyspace scope. |
| Sharing a store across parallel tests | Cleanup from one test can affect another | Isolate stores or disable parallel execution for shared-store tests. |
| Only testing service happy paths | Misses validation, missing entities, and business errors | Add tests for every important branch. |

## 11. Practice Exercises and Checklist

**Exercise 1 — Service unit test:** write tests for `reserve` covering success, invalid amount, product not found, and insufficient stock. Use appropriate stubbing and verification.

**Exercise 2 — ArgumentCaptor:** capture the entity passed to `save` and verify the new quantity is correct after reserving stock.

**Exercise 3 — Repository integration:** initialize `@EnableMapRepositories`, save a Product, and call `findByCategory`. Intentionally misspell the property name to observe the error when Spring creates the repository.

**Exercise 4 — Keyspace isolation:** create two different entity types with the same ID in two keyspaces. Delete one entity and verify the other remains unaffected.

**Exercise 5 — Test isolation:** run integration tests multiple times and vary execution order. Try removing cleanup to observe leftover data; restore cleanup and verify again.

**Exercise 6 — Transaction misconception:** annotate a test or service with `@Transactional`, write data to the Map, and make the test fail. Verify why the Map is not rolled back and design proper cleanup.

- [ ] I can distinguish between service unit tests and repository integration tests.
- [ ] I use Mockito to stub and verify repository dependencies.
- [ ] I test both happy paths and business error branches.
- [ ] I understand that mock repositories do not run real derived queries or mappings.
- [ ] I initialize real repositories to verify `@Id`, keyspaces, and queries.
- [ ] I clean up Map data between tests.
- [ ] I do not rely on `@Transactional` to roll back the Map adapter.
- [ ] I isolate tests when running in parallel or using context caching.

Unit tests with mock repositories keep service testing fast and clear, but only verify behaviors that the tests stub and verify. To trust Spring Data KeyValue behavior, add integration tests with real repository proxies and adapters to verify mapping, keyspaces, the query engine, and storage semantics. Explicit cleanup management is mandatory when testing against an in-memory Map, because test transactions do not automatically undo data in this adapter.
