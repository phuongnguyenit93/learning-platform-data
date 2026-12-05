# Testing Keyspace Isolation and Entities with Inheritance

Spring Data KeyValue testing must verify both how entities are mapped and the scope of data each repository accesses. Two key questions are: can two entities in different keyspaces share the same ID without overwriting one another; and are the identifier property and shared properties declared on a superclass mapped properly when saving/reading subclasses?

You can verify both in the same test using a base class containing `@Id` and shared properties, along with two child entities with separate keyspaces. The test saves both entities with the same ID, reads them back via their respective repositories, verifies both inherited and subclass-specific properties, and then deletes one entity to ensure the other keyspace remains unaffected.

## 1. Distinguishing Keyspaces and Java Inheritance

A KeyValue entity is addressed by the `(keyspace, ID)` pair:

```text
(keyspace, ID) -> entity value
```

These two concepts solve different problems:

- **Java inheritance** lets subclasses reuse properties and behavior from a superclass.
- **Keyspace** identifies the logical region where an entity is stored inside the KeyValue store.

Inheritance does not automatically mean subclasses must share a keyspace. Two subclasses can inherit from the same base class while mapping to two separate keyspaces. Conversely, two unrelated types can still be configured to share a single keyspace; in that case, IDs must be unique across the entire shared region.

For this test, we use two child entities with different keyspaces that both inherit the `id` property from a superclass. This allows simultaneously verifying inherited property mapping and isolation between keyspaces.

## 2. Creating a Base Class with ID and Shared Properties

Place `@Id` on the property in the base class so child entities share the identifier definition:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;

public abstract class BaseRecord {

    @Id
    private String id;

    private Instant createdAt;

    protected BaseRecord() {
    }

    protected BaseRecord(String id, Instant createdAt) {
        this.id = id;
        this.createdAt = createdAt;
    }

    public String getId() {
        return id;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

`BaseRecord` is a base domain class, not one a repository needs to store directly. It provides the ID and creation timestamp for concrete types. Spring Data mapping metadata can recognize persistent properties inherited from a superclass; round-trip tests will confirm that behavior in the active configuration.

Do not declare a second `@Id` in each subclass. An entity should have a single unambiguous identifier. Placing the annotation on the base class prevents inconsistent ID definitions across types.

## 3. Creating Two Child Entities with Separate Keyspaces

The `Customer` entity inherits ID and `createdAt`, while adding `name`:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer extends BaseRecord {

    private String name;

    protected Customer() {
    }

    public Customer(String id, Instant createdAt, String name) {
        super(id, createdAt);
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
```

The `PurchaseOrder` entity also inherits from the base class but maps to the `orders` keyspace:

```java
import java.time.Instant;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("orders")
public class PurchaseOrder extends BaseRecord {

    private String customerId;
    private String status;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            String id,
            Instant createdAt,
            String customerId,
            String status) {
        super(id, createdAt);
        this.customerId = customerId;
        this.status = status;
    }

    public String getCustomerId() {
        return customerId;
    }

    public String getStatus() {
        return status;
    }
}
```

The concrete classes declare `@KeySpace` explicitly. Consequently, the addresses of the two entities are:

```text
customers / shared-101 -> Customer(...)
orders    / shared-101 -> PurchaseOrder(...)
```

Even though the ID is identical, the `(keyspace, ID)` pairs differ, so the two entities have separate logical addresses. This is what should be verified through repository integration tests.

## 4. Declaring a Repository for Each Entity

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface PurchaseOrderRepository
        extends KeyValueRepository<PurchaseOrder, String> {
}
```

Each repository manages a specific entity type. `Customer` metadata resolves to the `customers` keyspace; `PurchaseOrder` metadata resolves to the `orders` keyspace. Both repositories use the `String` ID type inherited from `BaseRecord`.

## 5. Configuring Map Repositories in the Test Context

With the Map adapter, repository scanning can be enabled with `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = {
    CustomerRepository.class,
    PurchaseOrderRepository.class
})
public class KeyValueTestConfiguration {
}
```

The test context needs to load this configuration alongside required application beans. In a Spring Boot application, repository configuration may already live in the main configuration class; in that case, tests use the existing application context without registering a duplicate Map repository configuration.

Do not create a new `MapKeyValueAdapter` in tests for each individual repository. If each repository receives its own adapter/store, the test will no longer verify two keyspaces inside the same KeyValue store. Let Spring manage a shared adapter configuration for the repositories under test.

## 6. Testing the Same ID Across Two Different Keyspaces

The most important test is saving two entities with the same ID belonging to two keyspaces:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class KeyspaceInheritanceIntegrationTest {

    @Autowired
    CustomerRepository customers;

    @Autowired
    PurchaseOrderRepository orders;

    @BeforeEach
    void cleanStores() {
        customers.deleteAll();
        orders.deleteAll();
    }

    @Test
    void sameIdIsIsolatedAcrossDifferentKeyspaces() {
        Instant createdAt = Instant.parse("2026-01-10T08:00:00Z");

        customers.save(new Customer("shared-101", createdAt, "An"));
        orders.save(new PurchaseOrder(
            "shared-101", createdAt, "customer-9", "NEW"
        ));

        assertThat(customers.findById("shared-101"))
            .hasValueSatisfying(customer -> {
                assertThat(customer.getId()).isEqualTo("shared-101");
                assertThat(customer.getName()).isEqualTo("An");
            });

        assertThat(orders.findById("shared-101"))
            .hasValueSatisfying(order -> {
                assertThat(order.getId()).isEqualTo("shared-101");
                assertThat(order.getStatus()).isEqualTo("NEW");
            });
    }
}
```

If the two keyspaces are accidentally merged or metadata is not applied as expected, the second write could cause the test to read back the wrong value. Both repositories reading back their own distinct entities with the same ID confirms that the keyspace boundary is working.

## 7. Verifying the Inherited `@Id` Property

The test above called `findById` on both subclass repositories. That indirectly verifies that mapping recognizes the ID declared in `BaseRecord`. You can additionally verify the shared `createdAt` property and each class's own properties after reading them back:

```java
@Test
void inheritedAndSubclassPropertiesSurviveRoundTrip() {
    Instant createdAt = Instant.parse("2026-02-12T09:30:00Z");

    customers.save(new Customer("customer-201", createdAt, "Binh"));
    orders.save(new PurchaseOrder(
        "order-201", createdAt, "customer-201", "PAID"
    ));

    Customer customer = customers.findById("customer-201").orElseThrow();
    PurchaseOrder order = orders.findById("order-201").orElseThrow();

    assertThat(customer.getCreatedAt()).isEqualTo(createdAt);
    assertThat(customer.getName()).isEqualTo("Binh");

    assertThat(order.getCreatedAt()).isEqualTo(createdAt);
    assertThat(order.getCustomerId()).isEqualTo("customer-201");
    assertThat(order.getStatus()).isEqualTo("PAID");
}
```

A round-trip test verifies both inherited properties and subclass-declared properties. If the ID is readable but superclass or subclass properties are missing, inspect constructor mapping, access strategy, and the adapter's converter.

## 8. Verifying Deletion Does Not Cross Keyspaces

Isolation checks must not stop at `save` and `findById`. Deletion must also be confined to the repository's keyspace:

```java
@Test
void deletingCustomerDoesNotDeleteOrderWithSameId() {
    Instant createdAt = Instant.parse("2026-03-01T10:00:00Z");

    customers.save(new Customer("shared-303", createdAt, "Chi"));
    orders.save(new PurchaseOrder(
        "shared-303", createdAt, "customer-303", "PROCESSING"
    ));

    customers.deleteById("shared-303");

    assertThat(customers.findById("shared-303")).isEmpty();
    assertThat(orders.findById("shared-303"))
        .hasValueSatisfying(order ->
            assertThat(order.getStatus()).isEqualTo("PROCESSING")
        );
}
```

This test catches adapter bugs that use the ID while forgetting the keyspace during deletion. The `(keyspace, ID)` pair must be used consistently across read, write, update, and delete operations.

## 9. Verifying Repository-Scoped `findAll`

When each entity has its own keyspace, `findAll()` on each repository must return only data belonging to that entity/keyspace:

```java
@Test
void eachRepositoryReadsItsOwnKeyspace() {
    Instant createdAt = Instant.parse("2026-04-01T00:00:00Z");

    customers.save(new Customer("c-1", createdAt, "Dung"));
    orders.save(new PurchaseOrder("o-1", createdAt, "c-1", "NEW"));

    assertThat(customers.findAll())
        .extracting(Customer::getId)
        .containsExactly("c-1");

    assertThat(orders.findAll())
        .extracting(PurchaseOrder::getId)
        .containsExactly("o-1");
}
```

If the adapter or query engine does not guarantee result order, use an order-independent assertion such as `containsExactlyInAnyOrder`. The test above uses `containsExactly` only because the dataset is controlled and a single-element sequence is unambiguous; with multiple entities, prefer order-agnostic assertions.

## 10. When Multiple Subclasses Share a Keyspace

Another design is having multiple child entities declare the same `@KeySpace("catalog-items")`. In that case, they share a storage region and must have unique IDs across the entire keyspace:

```text
catalog-items / book-101   -> Book(...)
catalog-items / device-101 -> Device(...)
```

Do not assume a `Book` with ID `101` and a `Device` with ID `101` will live in separate regions if they share the same keyspace. Their logical address is identical and overwrites can occur.

If using per-subclass repositories sharing a keyspace, additionally verify:

- Does the adapter preserve runtime type or type metadata upon read?
- Does the repository/query engine filter by the right entity type on `findAll`?
- Can the converter deserialize values back to the proper subclass?
- Are IDs unique across the entire keyspace?

These polymorphic behaviors depend on mapping, converters, and the adapter. Do not infer that a subclass-typed repository always automatically filters values in a shared keyspace across all implementations. Write dedicated integration tests for your actual adapter before choosing a shared-keyspace model.

## 11. Cleaning Up Data for Independent Tests

The Map adapter typically holds data in the application context's memory. Multiple tests sharing a context may see data created by earlier tests. Thus, tests need an explicit cleanup strategy.

A simple approach is clearing each repository in `@BeforeEach`:

```java
@BeforeEach
void cleanStores() {
    customers.deleteAll();
    orders.deleteAll();
}
```

You can use unique IDs per test, but unique IDs do not replace shared-state control if tests assert on `findAll()` or `count()`.

Notes when running tests in parallel:

- Two tests calling `deleteAll()` on the same keyspace can wipe each other's data.
- Two tests sharing an ID can overwrite each other or break assertions.
- Cleanup in `@AfterEach` can also delete data that another concurrent test is actively using.
- You can disable parallel execution for groups sharing a store, use separate test namespaces if the model supports it, or create isolated application contexts/stores.

Do not rely on `@Transactional` to roll back the Map adapter unless the adapter actually participates in the corresponding transaction manager. Use explicit cleanup and verify behavior on the target adapter.

## 12. Testing the Map Adapter vs. Deployment Adapters

The Map adapter is a good fit for quickly verifying keyspace mapping, IDs, and repository behavior within a single JVM. However, tests on the Map adapter do not replace integration tests for the actual deployment backend.

| Test Type | Goal | What Cannot Be Inferred Instead |
|---|---|---|
| Domain unit test | Verify superclass/subclass behavior and invariants | Does not verify mapping or keyspaces |
| Repository test with Map adapter | Verify keyspaces, IDs, and repository proxies | Does not verify transactions, durability, or type conversion of other backends |
| Adapter integration test | Verify real adapter and backend behavior | Does not automatically guarantee all multi-instance use cases |
| Concurrency test | Verify update conflicts and isolation | Does not replace persistence or migration tests |

If the application will use another adapter in production, repeat these keyspace isolation and entity inheritance tests against that adapter. Differences in serializers, type metadata, transactions, and namespace rules can make results differ from the Map adapter.

## 13. Recommended Test Cases

Minimum test checklist:

1. Two child entities inheriting from the same base class are stored in two different keyspaces.
2. Both entities use the same ID yet read back the right values through their respective repositories.
3. `@Id` declared on the superclass serves as the ID for each subclass.
4. Inherited properties and subclass-specific properties survive round-trip.
5. Deleting an entity in the first keyspace does not affect the entity with the same ID in the second keyspace.
6. Repository `findAll` does not mix data from other keyspaces.
7. Cleanup keeps tests independent when the application context is reused.
8. Parallel tests do not delete or overwrite each other's data.
9. If multiple types share a keyspace, test runtime types, converters, and ID uniqueness.
10. Re-run critical tests on the actual adapter used in deployment.

## 14. Common Mistakes

**Assuming IDs must be unique across the entire store.** IDs need to be unique within a keyspace; two different keyspaces can share the same ID.

**Assuming Java inheritance automatically creates keyspaces.** Keyspaces are storage metadata. Declare them explicitly on concrete entities when namespace control is needed.

**Redeclaring `@Id` in subclasses.** Place the ID on the base class and verify inherited property mapping to avoid competing identifiers.

**Only testing `save` without reading back.** A round-trip through the repository verifies writing, keyspaces, IDs, and entity mapping together.

**Only testing reads without testing delete/update.** Keyspace-omission bugs can surface in any individual operation.

**Creating a separate adapter per repository in tests.** Doing so defeats testing isolation between keyspaces within the same store.

**Relying on transaction rollback to clean the Map.** The Map adapter does not provide transactions by default; clean up data explicitly.

**Assuming subclass repositories automatically filter types in a shared keyspace.** This behavior depends on the adapter, query engine, and type metadata; it must be tested.

## 15. Test Design Checklist

- Each concrete entity has an explicit keyspace when isolation is needed.
- ID is declared once on the base class and recognized by mapping.
- Repositories are configured to share the same adapter/store in tests.
- Tests use the same ID across different keyspaces.
- Assertions verify both inherited and subclass-specific properties.
- Delete tests exist to guarantee operations do not cross keyspaces.
- Cleanup is explicit and does not conflict under parallel execution.
- Do not assume the Map adapter provides transactions or durability.
- Test type metadata separately if multiple child entities share a keyspace.
- Repeat integration tests on the production adapter if it differs from the Map adapter.

Testing keyspace isolation and entities with inheritance must prove two things: mapping recognizes inherited properties properly, and every repository operation is confined to its entity's keyspace. Using the same ID in two keyspaces, reading properties back, and testing cross-deletion is a direct way to catch mapping or adapter bugs.
