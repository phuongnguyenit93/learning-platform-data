# Creating Test Fixtures and Isolating Adapters Between Tests

Reliable Spring Data KeyValue testing requires two things: input data must be reproducible, and each test must know exactly what state the adapter holds. With the Map adapter, data is stored in the memory of the store object and can persist across multiple test methods if Spring TestContext reuses the same application context. Consequently, one test may see data left behind by a previous test unless you actively clean the keyspace or create a fresh adapter/store.

Prepare fixtures with deterministic IDs, create new entities for each run, and choose an isolation strategy suited to the test type. Repository integration tests usually clean the corresponding keyspace before each method; adapter contract tests can create a new `MapKeyValueAdapter` with a fresh `KeySpaceStore` for each test. This approach ensures results do not depend on test execution order.

## 1. Why Do Test Fixtures and Isolation Matter?

Suppose one test saves product P-100, and the next test uses that same ID. If both share the same Map store, the later test's outcome can depend on the previous test's state:

~~~text
Test A
  save(P-100)
  assertion PASS
       |
       v
Map store still holds P-100
       |
       v
Test B
  insert(P-100)
  DuplicateKeyException
~~~

Even when Test B only queries, stale data can skew result counts or assertions. A test might PASS when run alone yet FAIL when run as part of the suite.

Common sources of state pollution:

- A singleton adapter or store retained inside the Spring application context.
- Spring TestContext caching reusing the context across multiple test classes with identical configurations.
- Fixtures using fixed IDs without deleting data before running.
- Tests using static Maps, static Lists, or shared mutable objects.
- Tests running in parallel against the same keyspace.
- A test calling clear() and accidentally deleting data belonging to another repository sharing the adapter.

Isolation is part of test design. Never assume each test method automatically receives a fresh Map store.

## 2. Creating Fixtures with Deterministic IDs

A fixture is prepared data so a test can focus on the behavior under verification. Good fixtures have these traits:

- Clear IDs and values that are easy to read in assertions.
- Returning new objects each time they are created, avoiding shared mutable entities.
- Containing only the data needed for the scenario.
- Reproducible in the exact same way on every run.
- Independent of test ordering or external environment data.

Example entity:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private String category;
    private boolean active;

    protected Product() {
    }

    public Product(String id, String name, String category, boolean active) {
        this.id = id;
        this.name = name;
        this.category = category;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getCategory() {
        return category;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

Repository used in tests:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

Create a fixture factory:

~~~java
package com.example.keyvalue.product;

import java.util.List;

public final class ProductFixtures {

    private ProductFixtures() {
    }

    public static Product keyboard() {
        return new Product("P-100", "Keyboard", "accessories", true);
    }

    public static Product mouse() {
        return new Product("P-200", "Mouse", "accessories", true);
    }

    public static Product monitor() {
        return new Product("P-300", "Monitor", "display", false);
    }

    public static List<Product> catalog() {
        return List.of(keyboard(), mouse(), monitor());
    }
}
~~~

catalog() invokes the factory methods to create fresh entities each time. Do not hold a static final List<Product> containing mutable instances and share it across tests. If one test mutates an entity in that list, subsequent tests could receive mutated state.

Fixed IDs make assertions easy to read. For tests verifying ordering, choose distinct names or values so results do not depend on Map iteration order.

## 3. Cleaning the Right Keyspace Before Each Repository Test

Repository tests typically use a Spring context to verify that mapping, repository proxies, query derivation, and the adapter work together. Spring TestContext can cache the application context; singleton beans in that context live across test methods.

With a repository for Product, you can clean the corresponding keyspace's data via deleteAll():

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ProductRepositoryTest.TestConfig.class)
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void setUp() {
        products.deleteAll();
        products.saveAll(ProductFixtures.catalog());
    }

    @AfterEach
    void cleanUp() {
        products.deleteAll();
    }

    @Test
    void findsProductById() {
        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void sortsProductsByName() {
        Iterable<Product> sorted = products.findAll(Sort.by("name"));
        List<String> ids = new ArrayList<>();
        sorted.forEach(product -> ids.add(product.getId()));

        assertThat(ids).containsExactly("P-100", "P-300", "P-200");
    }

    @org.springframework.context.annotation.Configuration
    @org.springframework.data.map.repository.config.EnableMapRepositories(
            basePackages = "com.example.keyvalue.product")
    static class TestConfig {
    }
}
~~~

The example uses EnableMapRepositories to enable Map repositories for the package containing ProductRepository. If the project already has a Spring Boot configuration or a custom repository configuration, use the application's existing configuration instead of declaring a duplicate one.

deleteAll() on the repository deletes data from the entity collection managed by that repository. This is the right choice when multiple repositories or entities share one adapter. AfterEach cleans up state after the test; BeforeEach is still necessary so each test starts from a clean state even if a previous run stopped midway.

If you do not need post-test cleanup verification, BeforeEach alone can suffice for an isolated suite. Using both reduces leftover data when the same store is reused during development.

## 4. Distinguishing deleteAll and clear

deleteAll() on a repository operates within the scope of that entity's repository/keyspace. KeyValueAdapter.clear() deletes data across the entire store managed by the adapter.

| Operation | Scope | When to Use |
|---|---|---|
| products.deleteAll() | Products in the products keyspace | Cleaning up Product repository fixtures |
| operations.delete(Product.class) | Data of type Product | Entity-scoped cleanup when using template |
| adapter.deleteAllOf("products") | One specific keyspace | Adapter-level tests or intentional infrastructure code |
| adapter.clear() | All keyspaces in the adapter | Only when the test exclusively owns the entire adapter/store |

Do not call clear() on a shared singleton adapter if other tests store Customer, Session, or other entities. A test cleaning up its own data must not delete fixtures belonging to another test.

If a test needs to call clear() directly, create a dedicated adapter/store for that test. Only when the store is exclusively owned by the test is a full clear safely and clearly scoped.

## 5. Configuring Map Repositories for Integration Tests

EnableMapRepositories registers repositories backed by the Map adapter. In integration tests, you can create a minimal context that scans only the repository package under test:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
class ProductMapTestConfiguration {
}
~~~

Test using the context:

~~~java
@SpringJUnitConfig(ProductMapTestConfiguration.class)
class ProductRepositoryIntegrationTest {

    @Autowired
    ProductRepository products;

    @BeforeEach
    void clean() {
        products.deleteAll();
    }
}
~~~

If you need to configure a custom MapKeyValueAdapter or KeySpaceStore, register that bean in the test configuration as required by your project's Spring Data KeyValue version. Do not create a new adapter inside each test method expecting the repository proxy to automatically switch to it; repositories are wired to beans in the application context when the context initializes.

For repository integration tests, keyspace-scoped cleanup is the simplest approach when the adapter is managed by a Spring context. For adapter contract tests that do not need repository proxies, creating a fresh adapter directly is usually cleaner.

## 6. Creating a Separate Adapter per Adapter-Level Test

When testing MapKeyValueAdapter behavior, you can create a new adapter with a fresh KeySpaceStore in each test method:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueAdapterIsolationTest {

    private MapKeyValueAdapter adapter;

    @BeforeEach
    void setUp() {
        adapter = new MapKeyValueAdapter(KeySpaceStore.create());
    }

    @Test
    void storesAndReadsAnEntry() {
        Product product = ProductFixtures.keyboard();

        adapter.put(product.getId(), product, "products");

        assertThat(adapter.get("P-100", "products"))
                .isSameAs(product);
    }

    @Test
    void startsWithAnEmptyStore() {
        assertThat(adapter.get("P-100", "products")).isNull();
        assertThat(adapter.count("products")).isZero();
    }
}
~~~

Each method receives a new MapKeyValueAdapter with a fresh store, so entries from the previous test are not shared with the next. This is adapter-level isolation without spinning up a Spring application context.

If you want to verify two independent adapters:

~~~java
@Test
void separateAdaptersDoNotShareEntries() {
    MapKeyValueAdapter first =
            new MapKeyValueAdapter(KeySpaceStore.create());
    MapKeyValueAdapter second =
            new MapKeyValueAdapter(KeySpaceStore.create());

    Product product = ProductFixtures.keyboard();
    first.put(product.getId(), product, "products");

    assertThat(first.get("P-100", "products")).isSameAs(product);
    assertThat(second.get("P-100", "products")).isNull();
}
~~~

This test shows that two independently created stores do not share entries. It does not test repository scanning, entity mapping, or query methods; those require repository integration tests.

## 7. Designing Test Fixtures Around Test Goals

Do not use one giant fixture for every test. Create just enough data to prove the behavior under test.

| Test Goal | What the Fixture Should Have |
|---|---|
| Lookup by ID | One entity with a known ID |
| Non-existent ID | Clean store or an ID not yet created |
| Duplicate ID insert | Two inserts with the same ID in the same keyspace |
| Keyspace isolation | Two different entity types sharing the same ID |
| Status query | At least one matching entity and one non-matching entity |
| Sort | Multiple distinct values; if testing tie-breakers, duplicate values on the primary criterion |
| Pagination | Enough entities for at least two pages and a deterministic tie-breaker |
| Object graph | Entities with nested objects or collections representing the case under test |

For example, a fixture for a status query needs both kinds:

~~~java
List<Product> products = List.of(
        new Product("P-100", "Keyboard", "accessories", true),
        new Product("P-200", "Mouse", "accessories", true),
        new Product("P-300", "Monitor", "display", false)
);
~~~

If you only create active products, testing an `active == true` query does not prove the filter excludes inactive products.

If testing sorting by price, create at least two products in the same category with different prices to verify secondary criteria. If testing tie-breakers, create two products with the same price and category but different IDs.

## 8. Using a Fixture Builder for Complex Object Graphs

When an entity has many fields, a builder helps tests specify only the relevant fields clearly. For example:

~~~java
public final class ProductFixtureBuilder {

    private String id = "P-100";
    private String name = "Keyboard";
    private String category = "accessories";
    private boolean active = true;

    public ProductFixtureBuilder withId(String id) {
        this.id = id;
        return this;
    }

    public ProductFixtureBuilder withName(String name) {
        this.name = name;
        return this;
    }

    public ProductFixtureBuilder inactive() {
        this.active = false;
        return this;
    }

    public Product build() {
        return new Product(id, name, category, active);
    }
}
~~~

Using the builder:

~~~java
Product activeKeyboard = new ProductFixtureBuilder()
        .withId("P-100")
        .withName("Keyboard")
        .build();

Product inactiveMouse = new ProductFixtureBuilder()
        .withId("P-200")
        .withName("Mouse")
        .inactive()
        .build();
~~~

The builder must create a new object every time build() is called. If the builder returns the same previously created instance, tests can still suffer from mutation side effects.

For entities with collections, create a separate collection for each object if tests need to modify its contents. Avoid sharing a mutable ArrayList across multiple fixtures unless sharing itself is what is being tested.

## 9. Never Depend on Test Execution Order

Every test must set up the data it needs. Never write test B assuming test A already ran and saved an entity.

Bad example:

~~~java
@Test
void createProduct() {
    products.save(ProductFixtures.keyboard());
}

@Test
void readsProductCreatedByPreviousTest() {
    assertThat(products.findById("P-100")).isPresent();
}
~~~

These two tests have an implicit dependency through the store. When running the second test alone, it fails; when changing order or running in parallel, the result is nondeterministic.

Each test should create its own fixture:

~~~java
@Test
void readsProductAfterSavingIt() {
    Product product = ProductFixtures.keyboard();
    products.save(product);

    assertThat(products.findById("P-100")).isPresent();
}
~~~

The test is self-contained with the data and actions it requires, so it can run independently.

## 10. Isolation When Running Tests in Parallel

If multiple tests share the same Spring application context and the same keyspace, cleanup in BeforeEach is not enough to prevent race conditions when tests run concurrently:

~~~text
Test A: deleteAll()
Test B: save(P-200)
Test A: save(P-100)
Test B: findAll()  -> may also see P-100
~~~

Appropriate strategies:

1. Create a separate adapter/store per test or per test class.
2. Use separate keyspaces if configuration permits and the tests genuinely need namespace separation.
3. Do not run tests sharing the same store in parallel, or use the test framework's resource locking mechanism.
4. Use separate contexts when testing different Spring configurations.

Unique IDs per test only prevent key collisions. They do not prevent `findAll()` or conditional queries from seeing another test's data in the same keyspace. Therefore, unique IDs do not replace isolation.

With JUnit Jupiter, you can use ResourceLock to serialize tests sharing a resource:

~~~java
import org.junit.jupiter.api.parallel.ResourceLock;

@ResourceLock("spring-data-keyvalue-products")
class ProductRepositoryParallelTest {
    // Tests in this class share the Product keyspace.
}
~~~

Resource locks only coordinate tests that declare the exact same lock name. Every test class accessing the store must follow a shared convention; if one class omits the lock, race conditions can still occur.

## 11. When Should You Use @DirtiesContext?

@DirtiesContext marks the application context as dirty and tells Spring TestContext to evict the context from its cache. The next test will receive a fresh context.

Consider it when:

- A test alters singleton bean configuration or global state that cannot be cleaned up with regular APIs.
- A test needs to verify lifecycle behavior when the context closes.
- A test intentionally corrupts context state.

Do not use @DirtiesContext after every method just to clear a few entities. Recreating the context is costly and can slow down the suite significantly. For ordinary Map repositories, keyspace-level deleteAll() or a fresh store in adapter-level tests is usually sufficient.

## 12. Do Not Rely on @Transactional to Roll Back the Map Store

Some database tests use @Transactional to roll back data after each test. Do not automatically apply that assumption to the Map adapter.

MapKeyValueAdapter stores data in an in-process Map. It does not inherently provide a transaction manager or rollback semantics for Map mutations. Putting @Transactional on a test will not automatically restore the Map to its pre-test state without real transaction integration supporting the adapter.

For the Map adapter:

- Proactively clean up data via the repository or template.
- Create an isolated adapter/store when strong isolation is required.
- Test transactions separately if a custom adapter integrates with a transaction manager.
- Do not treat database test rollback as proof that the Map store was cleaned.

## 13. Testing by Layer

Fixtures and adapter isolation should be applied according to the test objective:

| Test Type | How to Prepare Data | How to Isolate |
|---|---|---|
| Entity unit test | Instantiate objects directly | No adapter needed |
| Service unit test | Create entity fixtures and mock/fake repositories | Mocks do not share a store |
| Repository integration test | Fixture factory + real repository | Keyspace-scoped deleteAll() before each test |
| Adapter contract test | Simple entities or objects | Create a fresh adapter/store per test |
| Context/lifecycle test | Minimal data in Spring context | Dedicated context or intentional @DirtiesContext |
| Parallel test | Independent fixtures and clear namespaces | Dedicated adapter or resource lock |

You do not need to start a Spring context to test an entity factory. Conversely, a unit test calling a mock repository cannot prove that EnableMapRepositories created the right repository proxy or that the query engine works.

## 14. Complete Test Example with Fixtures and Cleanup

The following example combines a fixture factory, pre/post-test cleanup, and assertions independent of iteration order when not testing sorting:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.data.domain.Sort;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(ProductMapTestConfiguration.class)
class ProductRepositoryFixtureTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void prepareStore() {
        products.deleteAll();
        products.saveAll(ProductFixtures.catalog());
    }

    @AfterEach
    void removeFixtureData() {
        products.deleteAll();
    }

    @Test
    void fixtureContainsExpectedProducts() {
        assertThat(products.count()).isEqualTo(3);
        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void sortedReadUsesTheRequestedProperty() {
        List<String> names = new ArrayList<>();
        products.findAll(Sort.by("name"))
                .forEach(product -> names.add(product.getName()));

        assertThat(names).containsExactly("Keyboard", "Monitor", "Mouse");
    }
}
~~~

ProductMapTestConfiguration is a test configuration enabling EnableMapRepositories for the repository package. If this configuration is used across multiple test classes, Spring may reuse the context; keyspace-level cleanup is still required.

The first test verifies the fixture is loaded properly. The second test verifies sorting by name. Each test starts with the same freshly created data state, regardless of which method ran earlier.

## 15. Common Mistakes

### Using static entities or mutable collections for fixtures

One test mutating an entity can alter another test's data. Factories should return new instances; if using a builder, every build() call must also create a new instance.

### Only deleting data at the end of a test

If the previous test terminated abnormally or the test process exited before cleanup, data may remain in the store. Clean before every test to guarantee initial state.

### Calling clear on a shared adapter

Clear can wipe data from every keyspace. Use the repository's deleteAll() or deleteAllOf(keyspace) when only one region needs cleaning.

### Using unique IDs without cleaning the keyspace

Unique IDs avoid key collisions, yet queries can still see another test's data. Query scope must also be isolated.

### Relying on Map iteration order

If a test is not testing sorting, use order-independent assertions. If testing sorting, pass an explicit Sort and assert the expected order.

### Treating @Transactional as a default rollback mechanism

The Map adapter has no built-in transaction rollback. Clean up data explicitly or create a fresh store.

### Using @DirtiesContext for every test

Context reloading is slow. Only use it when context state genuinely must be discarded.

### Running tests sharing a keyspace in parallel without locks

Cleanup, inserts, and queries can interleave. Use dedicated stores or a consistent resource lock.

## 16. Fixture and Adapter Isolation Checklist

- [ ] Fixtures have deterministic, reproducible IDs and data.
- [ ] Each fixture creation call returns fresh entities.
- [ ] Every test sets up the data it needs.
- [ ] Repository tests clean the right keyspace before loading fixtures.
- [ ] Cleanup does not delete another repository's keyspace.
- [ ] clear() is only used when the test exclusively owns the entire adapter/store.
- [ ] Adapter-level tests create a new KeySpaceStore and adapter when isolation is required.
- [ ] Tests do not depend on execution order or another test's data.
- [ ] Assertions do not depend on Map order unless sorting is being tested.
- [ ] Parallel tests use separate adapters or a shared resource lock.
- [ ] Never assume @Transactional automatically rolls back the Map store.
- [ ] @DirtiesContext is only used when the application context must be discarded.

## 17. Self-Check Exercises

1. Why can a Map store retain data after a test method finishes?
2. How does the Spring TestContext cache affect a singleton adapter?
3. Why should you use a fixture factory instead of a static List<Product> holding mutable objects?
4. How does products.deleteAll() differ from adapter.clear() in scope?
5. When should you create a new MapKeyValueAdapter and KeySpaceStore per test?
6. Why are unique IDs insufficient to isolate findAll() queries?
7. When is ResourceLock useful for parallel tests?
8. Why does @Transactional not automatically roll back Map adapter changes?
9. In what situations is @DirtiesContext appropriate?

**Hint:** Run a single test alone, run the whole class, and run the full suite. If results differ, check shared stores, cleanup, static fixtures, and parallel execution before changing assertions.

## References

- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Framework – Testing and the TestContext Framework](https://docs.spring.io/spring-framework/reference/testing/testcontext-framework.html)
- [JUnit 5 – Parallel Execution and Resource Locks](https://junit.org/junit5/docs/current/user-guide/#writing-tests-parallel-execution)
