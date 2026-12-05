# Integration Testing with Spring Context and a Real MapKeyValueAdapter

Spring Data KeyValue integration testing needs to verify both Spring initialization and storage behavior. A test that only calls a mock repository cannot verify the repository proxy, keyspace configuration, KeyValueTemplate, or the adapter. With a **Spring Context** and a **real MapKeyValueAdapter**, tests can confirm that Spring discovers repositories, injects the right beans, stores entities in the in-memory Map, and reads data back through the repository API.

MapKeyValueAdapter is well suited for tests because it does not require setting up an external database. The adapter's data only exists in the memory of the context/process, so tests must isolate data themselves and must not rely on transaction rollback to clean up the Map.

## Objectives

After this lesson, you will be able to:

- Distinguish unit tests from integration tests using a Spring Context.
- Configure Map repositories so Spring creates repository proxies.
- Verify that tests are using a real MapKeyValueAdapter instead of a mock.
- Test CRUD via repositories and queries via KeyValueTemplate.
- Test derived queries on data stored in the Map.
- Manage test data so tests do not depend on execution order.
- Understand MapKeyValueAdapter limitations regarding persistence, transactions, and concurrency.
- Choose between `@SpringJUnitConfig` and `@SpringBootTest` based on test scope.

## 1. What Should an Integration Test Verify?

An integration test for Spring Data KeyValue should verify that the components actually wire together properly:

1. The Spring Context initializes successfully.
2. Repository interfaces are scanned and created as proxy beans.
3. Repositories use the KeyValueTemplate configured for the Map store.
4. KeyValueTemplate invokes the real MapKeyValueAdapter.
5. Entity metadata resolves the correct keyspace and ID.
6. Data written to the Map can be read, queried, and deleted.
7. Derived queries return the matching entities according to conditions.

Testing flow:

~~~mermaid
flowchart TD
    A["JUnit test"] --> B["Spring TestContext"]
    B --> C["ApplicationContext"]
    C --> D["Repository proxy"]
    D --> E["KeyValueTemplate"]
    E --> F["Real MapKeyValueAdapter"]
    F --> G["In-memory Map"]
    G --> H["Test result"]
~~~

If you replace the adapter with a Mockito mock, the test only verifies how classes call each other according to mock-defined behavior. It does not prove that MapKeyValueAdapter works properly. Therefore, this integration test needs Spring to create and use the real adapter.

## 2. Preparing Test Dependencies

The project needs the components matching the Spring Data version in use:

| Component | Purpose |
|---|---|
| Spring Data KeyValue and Map repositories | KeyValueTemplate, MapKeyValueAdapter, repository infrastructure |
| Spring Test | Creates and manages Spring TestContext |
| JUnit Jupiter | Runs tests and assertions |
| Spring Boot Test (if the project uses Boot) | Provides `@SpringBootTest` and Boot testing utilities |

Do not mix different Spring Data versions. Let Spring Boot dependency management or the Spring Data BOM manage versions consistently. If the project does not use Spring Boot, declare compatible versions of Spring Data and Spring Test according to your current dependency management.

## 3. Declaring the Entity and Repository

The example uses a Product entity with an explicit keyspace:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String status;

    protected Product() {
    }

    public Product(String id, String name, String status) {
        this.id = id;
        this.name = name;
        this.status = status;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }
}
~~~

`@KeySpace("products")` specifies the data namespace for the entity; `@Id` marks the identifier property. In MapKeyValueAdapter, an entity's address is the pair of keyspace and ID.

Repository:

~~~java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {

    List<Product> findByStatus(String status);
}
~~~

The repository provides CRUD operations from CrudRepository and a derived query to test property-based querying. Specific query methods must be supported by the QueryCreator/QueryEngine of the version in use.

## 4. Configuring Spring Context with Map Repositories

For tests that do not need to start the full application, use a minimal Spring configuration:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class MapRepositoryTestConfiguration {
}
~~~

`@EnableMapRepositories` enables repository scanning for the Map store. The Map repositories infrastructure sets up a default MapKeyValueAdapter and KeyValueTemplate if the application does not provide an alternative configuration.

Use `basePackageClasses` to specify the package containing ProductRepository. This avoids hardcoding package names as strings and makes package refactoring safer.

If repositories are located in another package, specify the appropriate package or add a marker class in the package to scan.

## 5. Creating an Integration Test with @SpringJUnitConfig

`@SpringJUnitConfig` combines Spring TestContext with JUnit Jupiter. This annotation loads the specified Spring configuration, creates an ApplicationContext, and injects beans into the test.

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;
import static org.junit.jupiter.api.Assertions.assertThrows;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.List;
import java.util.Optional;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private KeyValueAdapter adapter;

    @Autowired
    private KeyValueOperations operations;

    @AfterEach
    void cleanUp() {
        products.deleteAll();
    }

    @Test
    void contextUsesRealMapKeyValueAdapter() {
        assertNotNull(adapter);
        assertTrue(adapter instanceof MapKeyValueAdapter);
    }

    @Test
    void savesAndLoadsProductThroughRepository() {
        Product product =
            new Product("P-100", "Keyboard", "ACTIVE");

        products.save(product);

        Optional<Product> result = products.findById("P-100");

        assertTrue(result.isPresent());
        assertEquals("Keyboard", result.orElseThrow().getName());
        assertEquals("ACTIVE", result.orElseThrow().getStatus());
    }

    @Test
    void findsProductsByDerivedQuery() {
        products.save(new Product("P-101", "Keyboard", "ACTIVE"));
        products.save(new Product("P-102", "Mouse", "INACTIVE"));
        products.save(new Product("P-103", "Headset", "ACTIVE"));

        List<Product> activeProducts = products.findByStatus("ACTIVE");

        assertEquals(2, activeProducts.size());
    }

    @Test
    void deletesProductThroughRepository() {
        products.save(new Product("P-104", "Webcam", "ACTIVE"));

        products.deleteById("P-104");

        assertTrue(products.findById("P-104").isEmpty());
    }
}
~~~

These tests demonstrate five things:

- The Spring Context can inject the repository and adapter.
- The actual adapter bean is MapKeyValueAdapter.
- The repository can write and read entities.
- Derived queries can filter entities stored in the Map.
- The repository can delete entities by ID.

If a test fails to initialize the context, check repository scanning, the KeyValueTemplate bean, dependency versions, and query creator configuration before inspecting assertions.

## 6. Testing KeyValueOperations Directly in the Same Context

Besides the repository, you can inject `KeyValueOperations` to test the template and adapter at the KeyValue API level:

~~~java
@Test
void readsEntityThroughKeyValueOperations() {
    Product product =
        new Product("P-200", "Monitor", "ACTIVE");

    operations.insert(product);

    Product loaded = operations.findById("P-200", Product.class)
        .orElseThrow();

    assertEquals("Monitor", loaded.getName());
}
~~~

This test checks the path through KeyValueOperations/KeyValueTemplate without going through the repository proxy. It is useful when you need to determine whether an error lies in repository configuration or at the template/adapter layer.

There is no need to rewrite every CRUD test through both APIs. Only add direct tests for important KeyValue behaviors that repositories cannot clearly expose.

## 7. Testing Keyspaces and IDs

For an entity with `@KeySpace("products")` and `@Id = "P-100"`, data is addressed in the `products` keyspace by ID `P-100`.

You can verify that the same ID in a different keyspace does not collide by creating another entity type with its own keyspace. For example:

~~~java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

When Product and Customer both use ID `P-100`, the two logical addresses are:

| Entity | Keyspace | ID |
|---|---|---|
| Product | products | P-100 |
| Customer | customers | P-100 |

These are two distinct entries because the keyspace is part of the address. If you want to test this scenario via repositories, declare CustomerRepository and ensure package scanning includes both repositories.

## 8. Data Cleanup and Test Isolation

MapKeyValueAdapter keeps data in memory. When Spring TestContext reuses an ApplicationContext across multiple test methods, those methods can share the same adapter and the same Map.

There are three common ways to keep tests independent:

**Clean up data after each test**

~~~java
@AfterEach
void cleanUp() {
    products.deleteAll();
}
~~~

This is a simple choice when one repository manages a single keyspace and tests run sequentially.

**Use unique IDs per test**

Use prefixed IDs or UUIDs to avoid colliding with data created by other tests. This approach is helpful when tests need to retain data across multiple entities or multiple repositories.

**Create a fresh Context when needed**

You can use `@DirtiesContext` when a test modifies context configuration or state to a degree that cannot be cleaned up through regular APIs. This annotation causes Spring to close and recreate the context; avoid using it after every test when simple data cleanup suffices.

### Do Not Rely on Execution Order

JUnit does not guarantee test method ordering in a way applications should depend on. Each test must create the data it uses and clean up its own data. Never write tests along the lines of "test B only passes if test A inserted data beforehand."

If parallel execution is enabled, tests sharing a context may access the Map concurrently. When one test calls `deleteAll()`, it can wipe data another test is using. Use separate stores/contexts, proper synchronization locks, or disable parallel execution for tests sharing state.

## 9. MapKeyValueAdapter Is Not a Durable Database

MapKeyValueAdapter stores data in process memory. Therefore:

- Data does not survive after the JVM stops.
- A new context may create a new adapter with an empty Map.
- Multiple application contexts or processes do not automatically share the same Map.
- There is no persistence, replication, or backup like a durable database.
- Test results only confirm behavior in the Map adapter of the running context.

Do not use integration tests with MapKeyValueAdapter to conclude that a production adapter has the same transactions, durability, locking, indexing, or query performance.

The Map adapter is suitable for verifying mapping, repository wiring, and basic KeyValue logic. If the application deploys on a different storage adapter, separate integration tests against that backend are required.

## 10. Transactions and Rollback in Tests

Do not assume `@Transactional` will automatically roll back operations on MapKeyValueAdapter. Rollback only works when storage operations participate in a transaction manager and a supported resource.

A standard MapKeyValueAdapter holds data in a Map; adding `@Transactional` to a test does not automatically restore the Map to its pre-test state. Clean up data via the repository or use a fresh context/adapter.

If the actual storage adapter supports transactions, test transaction behavior separately with that transaction manager and adapter.

## 11. When to Use @SpringBootTest?

If you need to verify the full configuration of a Spring Boot application, use `@SpringBootTest`:

~~~java
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositoryApplicationIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Test
    void applicationContextCreatesRepository() {
        assertNotNull(products);
    }
}
~~~

`@SpringBootTest` loads the ApplicationContext according to the application's configuration, which is usually broader than a test configuration with only `@SpringJUnitConfig`.

| Annotation | Scope | Suitable When |
|---|---|---|
| `@SpringJUnitConfig` | Explicitly specified test context | Testing Map repositories with a minimal configuration |
| `@SpringBootTest` | Spring Boot application context | Testing repositories within the application's real configuration |

There is no need to use `@SpringBootTest` just to prove MapKeyValueAdapter works. Choosing a minimal context keeps tests fast and clarifies which beans actually participate.

## 12. Testing Errors and Edge Cases

Besides the happy path, important cases should be tested:

| Scenario | What to Verify |
|---|---|
| Non-existent ID | `findById` returns an empty Optional |
| Deleting non-existent ID | Behavior matches the repository contract |
| Inserting duplicate ID | `insert` via KeyValueOperations throws DuplicateKeyException |
| Same ID, different keyspace | The two entities do not overwrite each other |
| Unmatched query | Returns an empty list |
| Query with multiple results | Result set matches the condition |
| Data cleanup | `deleteAll` leaves no entries for subsequent tests |
| New context | A new Map adapter does not automatically contain the old context's data |

Example testing duplicate insertion:

~~~java
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.springframework.dao.DuplicateKeyException;

@Test
void insertWithExistingKeyThrowsDuplicateKeyException() {
    operations.insert(new Product("P-300", "Keyboard", "ACTIVE"));

    assertThrows(
        DuplicateKeyException.class,
        () -> operations.insert(
            new Product("P-300", "Another keyboard", "ACTIVE")
        )
    );
}
~~~

Note: this test verifies the semantics of the `insert` operation. Repository `save` may choose to update depending on how new entities are detected, so do not use `save` to prove duplicate-key rejection behavior.

## 13. Common Mistakes

**Mocking repositories in integration tests.** Mocks do not test the repository proxy, Spring Context, or MapKeyValueAdapter. Use the real adapter for integration tests.

**Repository not scanned.** Check the package containing the repository and the `@EnableMapRepositories` configuration.

**Test injects the wrong adapter.** Verify the actual bean is MapKeyValueAdapter; avoid declaring a mock or custom adapter in this test context.

**Using unsupported query methods.** Check the QueryCreator, QueryEngine, and Spring Data version in use. Start with simple conditions like equality.

**Data leaks between tests.** Clean up the keyspace after tests or use unique IDs; do not depend on execution order.

**Relying on @Transactional to roll back the Map.** MapKeyValueAdapter does not automatically enlist in a transaction just because the test has this annotation.

**Assuming the Map has durability.** Data disappears when the corresponding process/context ends.

**Overusing @DirtiesContext.** Recreating the context is expensive; only use it when you need to reset context-wide state or configuration.

**Counting all shared data.** Tests can be affected by entries from other tests. Use unique IDs and assert against deterministic result sets.

## 14. Self-Check

1. Why do integration tests need a Spring Context instead of just creating a mock repository?
2. What is `@EnableMapRepositories` responsible for?
3. How do you confirm a test is using the real MapKeyValueAdapter?
4. Why is `@AfterEach` or a data isolation strategy necessary?
5. How does `@SpringJUnitConfig` differ from `@SpringBootTest` in scope?
6. Why should you not assume `@Transactional` will roll back Map data?
7. Does MapKeyValueAdapter guarantee data survives after the JVM stops?
8. Why are separate tests against the production adapter needed if the application uses a different storage backend?

**Answer hints:** Spring Context creates repository proxies and injects the real template/adapter; EnableMapRepositories scans repositories and configures Map infrastructure; inject KeyValueAdapter and verify the instance is MapKeyValueAdapter; contexts can be cached and reused so the Map needs cleanup; SpringJUnitConfig loads a specific test configuration whereas SpringBootTest loads the application context; the Map adapter does not automatically participate in transactions; data is strictly in memory; production adapters have their own transaction, query, durability, and concurrency semantics.

## Conclusion

Integration testing with Spring Context and a real MapKeyValueAdapter verifies repository scanning, bean wiring, entity metadata, and in-memory KeyValue behavior. Use a minimal test configuration with `@SpringJUnitConfig` when you only need to verify Map repositories, or `@SpringBootTest` when you need to test the full application. Clean up data explicitly between tests, do not rely on transaction rollback, and always remember that MapKeyValueAdapter does not provide the durability of persistent storage.
