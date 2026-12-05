# Separating Data by Keyspace and Verifying Identifier Scope

In this capstone practice, you build a small catalog using Spring Data KeyValue and a Map-backed adapter. The catalog has two data types: Product and ServicePlan. Both use String IDs, and can intentionally use the same ID value, but are stored in two separate keyspaces.

The goal is to prove that an identifier in Spring Data KeyValue is not just an ID. An entity's location is determined by the pair **keyspace + ID**. When keyspaces are separate, the same ID can exist independently. When two entity types share a keyspace, the same ID can collide and a keyspace-level delete operation can affect multiple data types.

You will configure Map repositories, declare entities and repositories, save and read data back, verify count/delete scope, and then create a shared-keyspace scenario to observe a duplicate-key error.

## 1. Expected Outcomes

After completion, the application should demonstrate the following behaviors:

1. Product and ServicePlan are mapped to two separate keyspaces.
2. Both entities can use the same ID item-001 without overwriting each other.
3. Repository and KeyValueOperations read the right entity by ID and type.
4. count, findAll, and deleteAll are scoped to the entity's keyspace.
5. Deleting a Product does not remove a ServicePlan with the same ID.
6. When two entity types intentionally share a keyspace and the same ID, an insert-only operation detects the existing key.
7. Tests can be run repeatedly without depending on execution order or leftover data.

Storage layout when configured correctly:

~~~text
catalog-products
└── item-001 -> Product("item-001", "Mechanical Keyboard")

catalog-plans
└── item-001 -> ServicePlan("item-001", "Extended Warranty")
~~~

The same ID value appears in both keyspaces, yet they are two distinct entries.

## 2. Initializing Map Repositories Configuration

Create an example package com.example.keyvalue.capstone. Enable Map repositories for the package containing the repositories:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackageClasses = ProductRepository.class)
public class KeyValueConfiguration {
}
~~~

basePackageClasses tells Spring to scan the package containing ProductRepository. Place ServicePlanRepository in the same package so both repositories are discovered.

The Map adapter is a good fit for a single-JVM practice exercise. Data is held in the process's memory and will be lost when the process exits unless the application adds its own persistence.

## 3. Declaring Product and ServicePlan

Each entity has an ID property marked with org.springframework.data.annotation.Id. Use @KeySpace to specify the keyspace name explicitly:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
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

    public String getName() {
        return name;
    }
}
~~~

The second entity uses the same ID type but a different keyspace:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-plans")
public class ServicePlan {

    @Id
    private String id;

    private String name;

    protected ServicePlan() {
    }

    public ServicePlan(String id, String name) {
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

Both entities have a String ID, but the mapping metadata provides separate keyspaces:

| Entity | ID Property | Keyspace |
|---|---|---|
| Product | String id | catalog-products |
| ServicePlan | String id | catalog-plans |

Do not rely on class names or packages as implicit identification rules in business code. Setting an explicit keyspace lets you rename classes without accidentally changing storage scope.

## 4. Declaring Repositories with Matching ID Types

Each repository declares the corresponding entity type and ID type:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ServicePlanRepository
        extends KeyValueRepository<ServicePlan, String> {
}
~~~

The first generic parameter is the entity type; the second parameter is the type of the @Id property. If an entity changes its ID to UUID, the repository must also change its generic ID type and service calls must use the same type.

## 5. Creating a Service Operating Across Both Keyspaces

The service receives both repositories via constructor injection. Methods do not need to manually concatenate the keyspace with the ID; the repository uses the entity's mapping metadata:

~~~java
package com.example.keyvalue.capstone;

import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class CatalogService {

    private final ProductRepository products;
    private final ServicePlanRepository plans;

    public CatalogService(
            ProductRepository products,
            ServicePlanRepository plans) {
        this.products = products;
        this.plans = plans;
    }

    public Product saveProduct(Product product) {
        return products.save(product);
    }

    public ServicePlan savePlan(ServicePlan plan) {
        return plans.save(plan);
    }

    public Optional<Product> findProduct(String id) {
        return products.findById(id);
    }

    public Optional<ServicePlan> findPlan(String id) {
        return plans.findById(id);
    }

    public void deleteProduct(String id) {
        products.deleteById(id);
    }
}
~~~

Key point: findById("item-001") on ProductRepository and the same call on ServicePlanRepository do not access the same storage region. Each repository knows the entity type it manages and resolves the corresponding keyspace.

## 6. Saving the Same ID to Both Keyspaces and Reading Back

Use the same ID for both entities:

~~~java
String id = "item-001";

Product savedProduct = catalogService.saveProduct(
    new Product(id, "Mechanical Keyboard")
);

ServicePlan savedPlan = catalogService.savePlan(
    new ServicePlan(id, "Extended Warranty")
);

Product product = catalogService.findProduct(id).orElseThrow();
ServicePlan plan = catalogService.findPlan(id).orElseThrow();
~~~

Expected result:

~~~text
Product:
  id   = item-001
  name = Mechanical Keyboard

ServicePlan:
  id   = item-001
  name = Extended Warranty
~~~

Both records coexist because their actual storage addresses differ:

- ("catalog-products", "item-001")
- ("catalog-plans", "item-001")

There is no need to generate different IDs solely to avoid conflicts between two independent keyspaces. However, IDs must still be unique within the keyspace used by that entity.

## 7. Verifying with KeyValueOperations

Repositories are well suited for per-entity CRUD. When you need to verify directly via the template API, you can inject KeyValueOperations:

~~~java
package com.example.keyvalue.capstone;

import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Component;

@Component
public class CatalogInspector {

    private final KeyValueOperations operations;

    public CatalogInspector(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Optional<Product> findProduct(String id) {
        return operations.findById(id, Product.class);
    }

    public Optional<ServicePlan> findPlan(String id) {
        return operations.findById(id, ServicePlan.class);
    }

    public long countProducts() {
        return operations.count(Product.class);
    }

    public long countPlans() {
        return operations.count(ServicePlan.class);
    }
}
~~~

At the KeyValueOperations level, pass the entity type so the template resolves the keyspace and applies mapping. Do not pass String.class just because the ID is a String; the Class<T> parameter here is the entity type to read.

You can use the inspector to verify that the same ID is found independently across both types:

~~~java
assertThat(inspector.findProduct("item-001")).isPresent();
assertThat(inspector.findPlan("item-001")).isPresent();
assertThat(inspector.countProducts()).isEqualTo(1L);
assertThat(inspector.countPlans()).isEqualTo(1L);
~~~

## 8. Checking Deletion Scope

Delete Product by ID:

~~~java
catalogService.deleteProduct("item-001");
~~~

Then verify:

~~~java
assertThat(products.findById("item-001")).isEmpty();
assertThat(plans.findById("item-001")).isPresent();
~~~

Product disappears from catalog-products, while ServicePlan remains in catalog-plans.

Similarly, products.deleteAll() should only be used within the keyspace scope managed by ProductRepository. Because the two entities have separate keyspaces, clearing Product does not delete ServicePlan.

Do not confuse per-entity deletion with adapter-wide deletion. At the adapter level, deleteAllOf(keyspace) deletes all entries in the specified keyspace; clear() deletes all data managed by the adapter. Only use clear() in tests or environments where resetting the entire store is acceptable.

## 9. Creating an Error Scenario: Two Entities Sharing a Keyspace

Now create two experimental entities that both map to catalog-shared:

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-shared")
public class SharedProduct {

    @Id
    private String id;

    private String name;

    protected SharedProduct() {
    }

    public SharedProduct(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

~~~java
package com.example.keyvalue.capstone;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-shared")
public class SharedServicePlan {

    @Id
    private String id;

    private String name;

    protected SharedServicePlan() {
    }

    public SharedServicePlan(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}
~~~

Both entity types now share a keyspace. If both use ID shared-001, they compete for the same storage slot. To express create-only semantics, use KeyValueOperations.insert(id, entity):

~~~java
String sharedId = "shared-001";

operations.insert(
    sharedId,
    new SharedProduct(sharedId, "Mouse")
);

assertThatThrownBy(() ->
    operations.insert(
        sharedId,
        new SharedServicePlan(sharedId, "Warranty")
    )
).isInstanceOf(DuplicateKeyException.class);
~~~

The second insert is rejected because the keyspace already contains that ID. This differs from save(): repository save uses entity state detection to choose insert or update. Do not use save as a create-only guarantee when you need to reject an existing ID.

In real designs, choose one of two directions:

- Separate keyspaces when two entity types have independent lifecycles and identification rules.
- Share a keyspace when the intent is a single namespace, while designing IDs to be unique across the entire namespace and managing type mapping explicitly.

## 10. Integration Tests for Identifier Scope

The following test verifies that two entities can use the same ID in two separate keyspaces, and deleting from one side does not affect the other:

~~~java
package com.example.keyvalue.capstone;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class KeyspaceIsolationIntegrationTest {

    @Autowired
    private ProductRepository products;

    @Autowired
    private ServicePlanRepository plans;

    @BeforeEach
    void clean() {
        products.deleteAll();
        plans.deleteAll();
    }

    @Test
    void sameIdIsIndependentAcrossDifferentKeyspaces() {
        String id = "item-001";

        products.save(new Product(id, "Mechanical Keyboard"));
        plans.save(new ServicePlan(id, "Extended Warranty"));

        Product product = products.findById(id).orElseThrow();
        ServicePlan plan = plans.findById(id).orElseThrow();

        assertThat(product.getName()).isEqualTo("Mechanical Keyboard");
        assertThat(plan.getName()).isEqualTo("Extended Warranty");
        assertThat(products.count()).isEqualTo(1L);
        assertThat(plans.count()).isEqualTo(1L);

        products.deleteById(id);

        assertThat(products.findById(id)).isEmpty();
        assertThat(plans.findById(id)).isPresent();
    }
}
~~~

Test for the shared-keyspace case:

~~~java
package com.example.keyvalue.capstone;

import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class SharedKeyspaceCollisionTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void insertRejectsDuplicateIdInSharedKeyspace() {
        String id = UUID.randomUUID().toString();

        operations.insert(id, new SharedProduct(id, "Mouse"));

        assertThatThrownBy(() ->
            operations.insert(
                id,
                new SharedServicePlan(id, "Warranty")
            )
        ).isInstanceOf(DuplicateKeyException.class);

        operations.delete(id, SharedProduct.class);
    }
}
~~~

Use random IDs so tests do not depend on data from previous runs. Tests must use the same application context/adapter for both operations to genuinely test the same keyspace.

## 11. Troubleshooting Unexpected Results

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Wrote Product but reading via ServicePlan returns empty | Two entities use separate keyspaces | Read with the matching repository/entity type |
| Same ID causes two entities to overwrite each other | Two entities share a keyspace | Check @KeySpace and ID |
| Insert throws DuplicateKeyException | Pair keyspace + ID already exists | Check seed data, test cleanup, and generator |
| findById returns empty after save | Wrong keyspace, ID runtime type, or adapter instance | Compare metadata at write/read time and bean wiring |
| Deleting one type removes another | Both types share a keyspace and a keyspace-level delete ran | Separate keyspaces or design per-type deletion rules |
| Test passes alone, fails in suite | Store shared between tests or uncleaned data | Isolate context/store and generate unique IDs |

When logging diagnostics, include all three pieces of information: entity type, resolved keyspace, and ID along with its runtime type. Logging only the string representation of an ID can hide cases where "42" and 42L are two different keys in the Map.

## 12. Extending the Capstone

Once the basic tests pass, you can extend in the following directions:

1. Add Customer with its own keyspace and intentionally reuse ID item-001.
2. Add a query method to Product and confirm the query runs only against Product's keyspace.
3. Use KeyValueTemplate to count, read, and delete by entity type.
4. Write a test for two entities in the same keyspace with different IDs to prove they can coexist.
5. Try changing ServicePlan's keyspace and observe that old data does not automatically move to the new keyspace.
6. Add a small migration that reads the old keyspace and writes to the new keyspace, then reconcile counts.
7. Run the application in two separate JVMs to confirm the Map adapter does not share data across processes.

For each extension, write down the expected condition first before changing code. That helps distinguish mapping bugs, identifier bugs, and inherent limitations of the Map adapter.

## 13. Completion Criteria

- [ ] @EnableMapRepositories is configured to scan the right package.
- [ ] Product and ServicePlan have explicit @Id and @KeySpace.
- [ ] Both repositories declare the matching generic entity and ID types.
- [ ] Can save two entities with the same ID in two separate keyspaces.
- [ ] Can read back the right entity via repository and KeyValueOperations.
- [ ] Count of each entity reflects the proper scope.
- [ ] Deleting Product does not affect ServicePlan.
- [ ] Shared-keyspace variant demonstrates ID collision.
- [ ] Duplicate insert test verifies DuplicateKeyException.
- [ ] Tests clean up data and are repeatable.
- [ ] Clearly notes that the Map store is in-memory within the JVM.

The exercise is complete when you can explain why the same ID can be valid in two different keyspaces, yet can conflict when sharing a keyspace. This is the foundation for designing namespaces, choosing ID types, and scoping operations in Spring Data KeyValue.

## References

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/KeyValueRepository.html)
