# Testing CRUD, Duplicate Keys, and Generated or Pre-Assigned IDs

Spring Data KeyValue testing must verify both the repository contract and the behavior of the adapter in use. A basic CRUD test should prove that an entity is stored, read back, updated, and deleted in the right keyspace. For IDs, at least two cases must be tested: a missing ID so Spring Data or the application generates a value, and an ID pre-assigned before calling `save`. Saving two entities with the same ID should also be tested according to the adapter's semantics.

In `SPRING_DATA_KEY_VALUE`, repositories run on top of `KeyValueTemplate`, and `MapKeyValueAdapter` uses a Map as its store. This lesson builds integration tests with Map repositories, isolates data between tests, tests CRUD, generated IDs, pre-assigned UUIDs/codes, and duplicate key behavior. The final part clearly separates default storage behavior from create-only business rules.

## 1. Choosing the Right Type of Test

There are three commonly used test layers:

| Test Type | Scope | What to Verify |
|---|---|---|
| Unit test | Service or business class, with repository replaced by a mock/fake | Creation rules, input validation, and reaction when the repository reports a duplicate |
| Repository integration test | Real repository with `MapKeyValueAdapter` | CRUD, keyspaces, IDs, derived queries, and Map behavior on duplicate writes |
| Adapter contract test | Custom adapter or external store | How insert/update/delete, duplicate keys, resource errors, mapping, and concurrency behave per the adapter contract |

Do not merely mock `CrudRepository` and draw conclusions about how the Map adapter handles duplicate keys. Mocks can verify that a service calls the right methods, but they do not run `SimpleKeyValueRepository`, `KeyValueTemplate`, or `MapKeyValueAdapter`.

With Map repositories, you can use JUnit Jupiter with Spring Test to start a small ApplicationContext. There is no need to start a full web server if the test only checks repositories.

## 2. Entity and Repository Used in Tests

Declare an entity with an explicit keyspace and ID property:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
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
}
```

`@KeySpace("products")` ensures tests work against a known keyspace name. `@Id` marks the property used as the key. A setter for the ID is needed when `KeyValueTemplate` is expected to generate an ID and assign it back onto the entity.

Repository:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

`CrudRepository` provides `save`, `findById`, `existsById`, `count`, `deleteById`, and `deleteAll`. When you need to test query methods, you can add methods such as `findByName(String name)`; the tests continue to use the same Map repositories configuration.

## 3. Creating an ApplicationContext for Repository Integration Tests

`@EnableMapRepositories` activates Map repository scanning. `basePackageClasses` points to the package containing repository interfaces via a marker class, avoiding string-based package names:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
class MapRepositoryTestConfiguration {
}
```

The test class uses `@SpringJUnitConfig` to create the Spring context and inject repositories:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.SpringJUnitConfig;

@SpringJUnitConfig(MapRepositoryTestConfiguration.class)
class ProductRepositoryTest {

    @Autowired
    private ProductRepository repository;

    @Autowired
    private ManualProductRepository manualProductRepository;

    @BeforeEach
    void clearStore() {
        repository.deleteAll();
        manualProductRepository.deleteAll();
    }
}
```

Spring Test can reuse the ApplicationContext across test methods. Because the Map adapter keeps data in the context's memory, an earlier test can leave entities behind for a subsequent test. Calling `deleteAll()` in `@BeforeEach` ensures an empty initial state for the `Product` keyspace.

If parallel test execution is enabled, do not let multiple tests share a Map store and call `deleteAll()` concurrently. When parallel execution is needed, create a separate store/context per test or use per-test isolated keyspaces/IDs. Cleaning up data is unsafe if another test is actively using the same store.

## 4. Testing the Full CRUD Lifecycle

A CRUD test should verify both the returned results and the state read back from the repository:

```java
@Test
void shouldCompleteCrudLifecycle() {
    Product created = repository.save(
            new Product("p-100", "Keyboard")
    );

    assertEquals("p-100", created.getId());
    assertTrue(repository.existsById("p-100"));
    assertEquals(1, repository.count());

    Product loaded = repository.findById("p-100").orElseThrow();
    assertEquals("Keyboard", loaded.getName());

    loaded.setName("Mechanical Keyboard");
    repository.save(loaded);

    Product updated = repository.findById("p-100").orElseThrow();
    assertEquals("Mechanical Keyboard", updated.getName());
    assertEquals(1, repository.count());

    repository.deleteById("p-100");

    assertFalse(repository.existsById("p-100"));
    assertTrue(repository.findById("p-100").isEmpty());
    assertEquals(0, repository.count());
}
```

This test checks:

1. An entity with an ID is written to the keyspace.
2. `existsById` and `findById` see the saved entity.
3. `save` with an existing ID updates the data.
4. Updating does not create a second entry.
5. `deleteById` removes the entity from the keyspace.

With the Map adapter, tests should read back through the repository after each operation. Merely checking that the input object holds expected values does not prove the adapter stored the data properly.

## 5. Testing Generated IDs When No Value Is Present

When an entity has an `@Id` property whose value is `null`, Spring Data's default state-detection rule considers the entity new. `SimpleKeyValueRepository.save` takes the insert branch; `KeyValueTemplate.insert(entity)` can generate an ID via `IdentifierGenerator` and assign it to the ID property.

Test:

```java
@Test
void shouldGenerateIdWhenIdIsMissing() {
    Product candidate = new Product(null, "Mouse");

    Product saved = repository.save(candidate);

    assertNotNull(saved.getId());
    assertFalse(saved.getId().isBlank());
    assertTrue(repository.existsById(saved.getId()));

    Product loaded = repository.findById(saved.getId()).orElseThrow();
    assertEquals("Mouse", loaded.getName());
}
```

Tests should not depend on a specific ID value if the ID is produced by a generator. Verify that the ID has a value, can be used to look up the entity again, and is not unexpectedly modified. The ID type must be supported by the configured `IdentifierGenerator`; if using a custom type, provide an appropriate generator.

If the ID is generated at the application layer instead of `KeyValueTemplate`, the test should verify that the factory/service creates the ID before calling the repository:

```java
import java.util.UUID;

public Product createProduct(String name) {
    String id = UUID.randomUUID().toString();
    return repository.save(new Product(id, name));
}
```

When an ID is already assigned, Spring Data by default identifies the entity as not new based on a non-`null` ID. `save` takes the update branch. With the Map adapter, update writes the entity under that key; if the key does not exist yet, the Map operation still creates the entry. If another adapter has different update semantics, test its specific contract separately.

## 6. Testing Pre-Assigned IDs Before Save

An ID may come from a request, a business code, or an ID-issuing service. Tests should prove the ID value is preserved and the entity can be read back under that exact ID:

```java
@Test
void shouldKeepIdAssignedBeforeSave() {
    String assignedId = "sku-2026-0007";
    Product candidate = new Product(assignedId, "Monitor");

    Product saved = repository.save(candidate);

    assertEquals(assignedId, saved.getId());
    assertTrue(repository.existsById(assignedId));
    assertEquals(
            "Monitor",
            repository.findById(assignedId).orElseThrow().getName()
    );
}
```

For a UUID generated before saving, test similarly without hardcoding the UUID:

```java
import java.util.UUID;

@Test
void shouldPersistApplicationGeneratedUuid() {
    String generatedId = UUID.randomUUID().toString();
    Product saved = repository.save(new Product(generatedId, "Webcam"));

    assertEquals(generatedId, saved.getId());
    assertEquals("Webcam", repository.findById(generatedId)
            .orElseThrow()
            .getName());
}
```

The key point is distinguishing "an ID created before save" from "the repository treating the entity as new." Under the default ID-based strategy, a non-`null` ID causes the entity to be treated as existing. If you need the repository to take the insert branch for a self-assigned ID, test the `Persistable.isNew()` or `@Version` strategy used by the entity. Do not write tests assuming every non-`null` ID triggers an insert.

## 7. Testing Duplicate Keys on the Map Adapter

`save` is not a create-only operation. `SimpleKeyValueRepository.save` inspects entity state: new entities call `operations.insert`, while non-new entities call `operations.update`. With the Map adapter, the underlying write uses `Map.put` for the ID/entity pair; if the key already exists, the old value is replaced and the adapter returns the previous value.

Thus, the test below describes the Map adapter's semantics: saving a second entity with the same ID replaces the first entity.

```java
@Test
void shouldReplaceExistingValueWhenSavingSameIdOnMapAdapter() {
    repository.save(new Product("p-duplicate", "First value"));

    repository.save(new Product("p-duplicate", "Second value"));

    assertEquals(1, repository.count());
    Product stored = repository.findById("p-duplicate").orElseThrow();
    assertEquals("Second value", stored.getName());
}
```

This is a test specific to a Map-backed repository. It verifies that the keyspace holds only one entry under key `p-duplicate` and the final value is the second entity. Do not use this test as a universal contract for all `KeyValueAdapter` implementations: other adapters may reject duplicate keys, overwrite, or apply custom semantics.

If business rules require "never overwrite an existing ID," create a dedicated create-only operation and test that rule separately. Do not infer a uniqueness constraint simply from an entity having `@Id`.

## 8. Testing a Create-Only Rule in the Service

A service can reject an existing ID before calling the repository:

```java
public class DuplicateProductIdException extends RuntimeException {

    public DuplicateProductIdException(String id) {
        super("Product ID already exists: " + id);
    }
}
```

```java
public class ProductCreationService {

    private final ProductRepository repository;

    public ProductCreationService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product createOnly(Product product) {
        if (product.getId() == null || product.getId().isBlank()) {
            throw new IllegalArgumentException("Product ID is required");
        }

        if (repository.existsById(product.getId())) {
            throw new DuplicateProductIdException(product.getId());
        }

        return repository.save(product);
    }
}
```

Testing the rule sequentially:

```java
@Test
void createOnlyShouldRejectAnExistingId() {
    repository.save(new Product("p-200", "Original"));
    ProductCreationService service = new ProductCreationService(repository);

    assertThrows(
            DuplicateProductIdException.class,
            () -> service.createOnly(new Product("p-200", "Replacement"))
    );

    assertEquals(
            "Original",
            repository.findById("p-200").orElseThrow().getName()
    );
}
```

This test proves the create-only rule in the service under sequential execution. It does not prove safety when two concurrent requests pass `existsById` simultaneously. For duplicate prevention under concurrent load, a uniqueness constraint or atomic insert-if-absent operation at the store/adapter level is required; the default Map repository does not enforce uniqueness merely from `@Id`.

## 9. Testing Persistable with Manually Assigned IDs

If an entity manages its own new state via `Persistable`, tests should verify both the ID and the `isNew` flag:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("manual-products")
public class ManualProduct implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity;

    protected ManualProduct() {
        this.newEntity = false;
    }

    public ManualProduct(String id, String name) {
        this.id = id;
        this.name = name;
        this.newEntity = true;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }

    public String getName() {
        return name;
    }
}
```

Repository for this entity (placed in the package scanned by `basePackageClasses` in the test configuration):

```java
public interface ManualProductRepository
        extends CrudRepository<ManualProduct, String> {
}
```

Test creating an entity with an existing ID while still reporting new state:

```java
@Test
void shouldRespectPersistableNewStateForAssignedId() {
    ManualProduct candidate = new ManualProduct("manual-01", "Keyboard");

    assertTrue(candidate.isNew());

    ManualProduct saved = manualProductRepository.save(candidate);
    saved.markPersisted();

    assertFalse(saved.isNew());
    assertEquals("manual-01", saved.getId());
    assertTrue(manualProductRepository.existsById("manual-01"));
}
```

`Persistable` makes Spring Data rely on `isNew()` instead of checking only the ID. `@Transient` marks the state flag as not a mapped data property. The application must flip the flag to `false` after saving succeeds and ensure reloaded entities carry existing state. With the Map adapter storing the object directly, the flag remains on the same object instance; therefore, the flag must be updated explicitly after saving.

If you include `ManualProduct` in the test suite, declare a dedicated `ManualProductRepository` and ensure its `deleteAll()` is called before each test. Do not reuse the same repository interface across different entity types.

## 10. Testing Delete, Count, and Missing Data

Beyond core CRUD, add tests for edge cases:

```java
@Test
void shouldHandleMissingIdAndDeleteIdempotently() {
    assertTrue(repository.findById("missing").isEmpty());
    assertFalse(repository.existsById("missing"));

    repository.deleteById("missing");
    assertEquals(0, repository.count());

    repository.save(new Product("p-300", "Mouse"));
    repository.deleteById("p-300");
    repository.deleteById("p-300");

    assertFalse(repository.existsById("p-300"));
    assertEquals(0, repository.count());
}
```

With `CrudRepository`, `findById` returns `Optional.empty()` when not found. `deleteById` returns `void`; tests should verify state after the operation rather than expecting a boolean indicating whether deletion happened. If a custom adapter has different semantics when deleting a missing ID, document it clearly and test against that adapter's contract.

## 11. Testing KeyValueTemplate Directly

Repository integration tests verify the proxy path and CRUD abstraction. When you need to separate repository issues from template/adapter issues, inject `KeyValueOperations` or `KeyValueTemplate` and test the same entity:

```java
@Autowired
private KeyValueOperations operations;

@Test
void shouldInsertAndFindThroughKeyValueOperations() {
    Product inserted = operations.insert(
            "template-01",
            new Product("template-01", "Webcam")
    );

    assertEquals("template-01", inserted.getId());
    assertEquals(
            "Webcam",
            operations.findById("template-01", Product.class)
                    .orElseThrow()
                    .getName()
    );
}
```

`KeyValueOperations.insert(id, entity)` lets you pass an explicit ID. When testing the template's ID generation mechanism, use the `insert(entity)` overload with an entity whose ID property is unassigned; this API requires an ID property to assign the value provided by `IdentifierGenerator`. The ID type must match the configured generator.

Do not use `operations` and a repository simultaneously to inspect two different stores. Both must point to the same `KeyValueTemplate`/adapter if writes from one path are expected to be readable from the other.

## 12. Unit Testing Services with a Mock Repository

The integration tests above verify the adapter. Service unit tests should focus on business decisions and avoid duplicating all Map adapter behavior.

Example using Mockito:

```java
import static org.mockito.ArgumentMatchers.any;
import static org.mockito.Mockito.never;
import static org.mockito.Mockito.verify;
import static org.mockito.Mockito.when;

import org.junit.jupiter.api.extension.ExtendWith;
import org.mockito.InjectMocks;
import org.mockito.Mock;
import org.mockito.junit.jupiter.MockitoExtension;

@ExtendWith(MockitoExtension.class)
class ProductCreationServiceUnitTest {

    @Mock
    ProductRepository repository;

    @InjectMocks
    ProductCreationService service;

    @Test
    void shouldRejectDuplicateIdBeforeSaving() {
        Product duplicate = new Product("p-400", "Mouse");
        when(repository.existsById("p-400")).thenReturn(true);

        assertThrows(
                DuplicateProductIdException.class,
                () -> service.createOnly(duplicate)
        );

        verify(repository).existsById("p-400");
        verify(repository, never()).save(any());
    }
}
```

This unit test is fast and focused on the duplicate handling branch. Integration tests are still required to verify actual duplicate-write behavior of the Map adapter. Do not use mock results to assert that the adapter throws `DuplicateKeyException` or rejects overwrites.

## 13. Common Testing Mistakes

**Not cleaning up data between tests.** The Map store lives with the ApplicationContext; data from previous tests can cause `count` or duplicate-ID checks to fail. Clean the appropriate keyspace in `@BeforeEach` or create a dedicated store.

**Using fixed IDs and forgetting cleanup.** Individual tests may pass, while the full suite fails because the ID already exists. Pair fixed IDs with cleanup or generate unique IDs per test.

**Assuming a pre-populated ID means a new entity.** By default, Spring Data checks the ID; a non-`null` ID usually treats the entity as already existing. When using `Persistable` or `@Version`, tests must reflect the corresponding state-detection strategy.

**Expecting save to always error on duplicate IDs.** `save` is not create-only. The Map adapter may replace the current value under the same key. Duplicate tests must reflect Map semantics or the service's create-only rule.

**Only asserting on the returned object.** Read the entity back with `findById` to verify the data truly resides in the adapter.

**Relying on transaction rollback to clean the Map store.** Do not assume the Map adapter has JPA-like transaction semantics. Clean data explicitly or create a fresh store.

**Running parallel tests sharing the same ApplicationContext.** `deleteAll()` can wipe another test's data. Use separate contexts/stores or avoid sharing mutable keyspaces during parallel execution.

**Using Map tests to claim another adapter behaves identically.** Duplicate handling, ID generation, updates, and deletes are adapter-dependent. Write adapter contract tests against the actual implementation you plan to deploy.

## 14. Test Suite Construction Workflow

When starting to test repositories, follow this sequence:

1. Declare entities with `@Id` and a stable keyspace.
2. Create a minimal repository interface extending `CrudRepository` or `KeyValueRepository`.
3. Initialize a Spring Test context with `@EnableMapRepositories`.
4. Clean the keyspace before each test and do not share a mutable Map between parallel tests.
5. Verify CRUD by reading back after save, update, and delete.
6. Test a null ID to verify the configured ID generator or generation mechanism.
7. Test application-generated or caller-assigned IDs before save.
8. Test two saves with the same ID and verify the specific semantics of the Map adapter.
9. If business rules require create-only, test that the service rejects duplicate IDs; evaluate concurrency requirements separately.
10. If entities implement `Persistable` or `@Version`, test state detection and the version lifecycle.
11. Run adapter contract tests when replacing Map with another adapter.

## 15. References

- [Spring Data KeyValue: Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Javadoc: SimpleKeyValueRepository](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [Javadoc: KeyValueTemplate](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Javadoc: MapKeyValueAdapter](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data Commons: Entity State Detection](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html#repositories.entity-state-detection-strategies)

A useful test suite must verify data after each operation and accurately describe the adapter's semantics. With Map repositories, testing CRUD, generated IDs, pre-assigned IDs, and duplicate keys catches state-detection bugs or unintended overwrites early; complementary service unit tests protect the create-only rules enforced by the application.
