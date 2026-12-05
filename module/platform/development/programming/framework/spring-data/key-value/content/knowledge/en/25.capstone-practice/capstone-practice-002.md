# Implementing the Same CRUD Flow Using Repository and KeyValueTemplate

In this capstone, you build a mini product catalog to implement the same CRUD flow in two ways: using a Spring Data Repository and using `KeyValueTemplate`. Both approaches operate on the same `Product` entity, the same `products` keyspace, and the same backing store. As a result, data created through the repository can be read through the template, and vice versa.

The goal is not merely to call the APIs. You need to understand how a repository encapsulates operations per entity type, how the template gives more direct control, and why both components must share the same `KeyValueAdapter` if they are to see the same data.

## 1. Capstone Requirements

The application manages products with the following fields:

| Field | Type | Rule |
|---|---|---|
| `id` | `String` | Product identifier, must not be null or blank. |
| `name` | `String` | Product name, must not be blank. |
| `price` | `BigDecimal` | Price must be greater than zero. |
| `stock` | `int` | Stock quantity must be non-negative. |

You need to complete the following operations:

1. **Create:** save a new product.
2. **Read:** find a product by ID.
3. **Update:** change the name, price, or stock of an existing product.
4. **Delete:** delete a product by ID.
5. **Cross-check:** write with Repository then read with Template, and write with Template then read with Repository.

Both implementations use the same entity and the same store:

```mermaid
flowchart TD
    A[Product service] --> B[Repository API]
    A --> C[KeyValueTemplate API]
    B --> D[Shared KeyValueTemplate]
    C --> D
    D --> E[MapKeyValueAdapter]
    E --> F[(Keyspace products)]
    F --> G[Product by ID]
```

If each API is configured with a separate Map adapter, they will have two different backing stores. In that case, data written through the Repository will not automatically appear in the Template. Sharing the same adapter is a prerequisite for this practice.

## 2. Shared Entity for Both Approaches

Create the `Product` entity with `@KeySpace` and `@Id`:

```java
import java.math.BigDecimal;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private int stock;

    protected Product() {
        // Default constructor for mapping.
    }

    public Product(String id, String name, BigDecimal price, int stock) {
        this.id = requireText(id, "id");
        this.name = requireText(name, "name");
        this.price = requirePrice(price);
        this.stock = requireStock(stock);
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public int getStock() { return stock; }

    public Product withChanges(String name, BigDecimal price, int stock) {
        return new Product(id, name, price, stock);
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }

    private static BigDecimal requirePrice(BigDecimal value) {
        Objects.requireNonNull(value, "price must not be null");
        if (value.signum() <= 0) {
            throw new IllegalArgumentException("price must be greater than zero");
        }
        return value;
    }

    private static int requireStock(int value) {
        if (value < 0) {
            throw new IllegalArgumentException("stock must not be negative");
        }
        return value;
    }
}
```

`@KeySpace("products")` places the entity in the `products` keyspace. `@Id` identifies the ID of each entry. The logical address of a product is the pair `(products, id)`.

The `withChanges` method creates a new instance instead of mutating the object just read. This makes the update flow clearly show when the new state is created and avoids relying on the fact that the Map adapter might hold the same object reference. The default constructor and getters allow Spring Data mapping to access the entity according to the module's conventions.

## 3. Repository Interface

The repository only needs to extend `CrudRepository` to get standard CRUD operations:

```java
import java.util.Optional;
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository extends CrudRepository<Product, String> {

    Optional<Product> findByName(String name);
}
```

`CrudRepository<Product, String>` specifies `Product` as the entity type and `String` as the ID type. Basic methods include:

| Method | Purpose |
|---|---|
| `save(product)` | Save an entity; the repository chooses the write path suited to the entity state and implementation. |
| `findById(id)` | Read an entity by ID; returns `Optional<Product>`. |
| `existsById(id)` | Check whether an ID exists in the repository. |
| `deleteById(id)` | Delete an entity by ID. |
| `findAll()` | Retrieve entities within the repository scope. |
| `count()` | Count entities belonging to the repository. |

`findByName` is an example of a derived query. The ability to generate and execute derived queries depends on the query creator and the configured adapter; in this exercise, it is an optional extension for practice, while the four CRUD operations are the core requirement.

## 4. Configuring a Shared Backing Store

When enabling Map repositories, ensure that the repository and template use the same `KeyValueTemplate` and adapter. Exact configuration may vary by Spring Data KeyValue version; the example below shows the wiring clearly:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
        basePackageClasses = ProductRepository.class,
        keyValueTemplateRef = "keyValueTemplate"
)
class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean("keyValueTemplate")
    KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

In a real project, check the configuration against the Spring Data Map version in use. If the `@EnableMapRepositories` infrastructure already registers a template or adapter automatically, configure beans according to that version's extension points and avoid creating an extra independent adapter. The strict requirement is that the repository factory and the template-using service reference the exact same store.

Inject the template via the `KeyValueOperations` API:

```java
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Component;

@Component
class ProductTemplateGateway {

    private final KeyValueOperations operations;

    ProductTemplateGateway(
            @Qualifier("keyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

`KeyValueTemplate` implements `KeyValueOperations`. Using the interface in the service keeps the code focused on the operations contract while the injected bean remains the configured template.

## 5. CRUD Flow via Repository

Create a service using `ProductRepository`:

```java
import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
class ProductRepositoryService {

    private final ProductRepository products;

    ProductRepositoryService(ProductRepository products) {
        this.products = products;
    }

    public Product create(
            String id, String name, BigDecimal price, int stock) {
        if (products.existsById(id)) {
            throw new IllegalArgumentException("Product already exists: " + id);
        }
        return products.save(new Product(id, name, price, stock));
    }

    public Product get(String id) {
        return products.findById(id)
                .orElseThrow(() -> notFound(id));
    }

    public Product update(
            String id, String name, BigDecimal price, int stock) {
        Product current = get(id);
        Product changed = current.withChanges(name, price, stock);
        return products.save(changed);
    }

    public void delete(String id) {
        if (!products.existsById(id)) {
            throw notFound(id);
        }
        products.deleteById(id);
    }

    private IllegalArgumentException notFound(String id) {
        return new IllegalArgumentException("Product not found: " + id);
    }
}
```

On the Repository path, `create` verifies that the ID does not yet exist, creates the entity, and calls `save`; `get` converts `Optional` into an entity or business error; `update` reads the current state, creates a new instance, and calls `save`; `delete` checks existence before calling `deleteById`.

`existsById` followed by `save` are two separate operations. Two concurrent requests can both pass the check; this code does not create a unique constraint or an atomic create-if-absent operation. If uniqueness under concurrent load is needed, use a backend mechanism that supports constraints or atomic inserts.

`save` is the repository's save API; do not treat it as an insert-only command. For entities with pre-assigned IDs, the rules for determining new vs. existing entities and how the adapter executes them must be verified against the implementation. If business logic requires explicit insert or update semantics, the template provides corresponding operations.

## 6. Same CRUD Flow via KeyValueTemplate

The template lets you specify the entity type directly for operations that require metadata. The following example gateway implements the same four use cases:

```java
import java.math.BigDecimal;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductTemplateService {

    private final KeyValueOperations operations;

    ProductTemplateService(
            @Qualifier("keyValueTemplate") KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(
            String id, String name, BigDecimal price, int stock) {
        if (operations.contains(id, Product.class)) {
            throw new IllegalArgumentException("Product already exists: " + id);
        }
        return operations.insert(new Product(id, name, price, stock));
    }

    public Product get(String id) {
        Product product = operations.findById(id, Product.class);
        if (product == null) {
            throw notFound(id);
        }
        return product;
    }

    public Product update(
            String id, String name, BigDecimal price, int stock) {
        Product current = get(id);
        Product changed = current.withChanges(name, price, stock);
        return operations.update(changed);
    }

    public void delete(String id) {
        if (!operations.contains(id, Product.class)) {
            throw notFound(id);
        }
        operations.delete(id, Product.class);
    }

    private IllegalArgumentException notFound(String id) {
        return new IllegalArgumentException("Product not found: " + id);
    }
}
```

Corresponding template operations:

| Use case | Repository | KeyValueTemplate / KeyValueOperations |
|---|---|---|
| Create | `save(product)` | `insert(product)` |
| Read | `findById(id)` | `findById(id, Product.class)` |
| Update | Read, create new entity, `save(changed)` | Read, create new entity, `update(changed)` |
| Delete | `deleteById(id)` | `delete(id, Product.class)` |
| Exists | `existsById(id)` | `contains(id, Product.class)` |

The template requires passing `Product.class` when operating by ID so Spring Data can resolve metadata and the keyspace. The repository is already bound to `Product`, so the entity type is held inside the repository abstraction.

`contains` followed by `insert` is still check-then-act, not an atomic operation. If two requests create the same ID concurrently, a backend primitive or appropriate synchronization mechanism is needed. Do not assume `insert` always has the same duplicate-key policy across every adapter.

## 7. Comparing the Two Implementations

| Criterion | Repository | KeyValueTemplate |
|---|---|---|
| Entity type | Fixed in the interface | Passed via class when needed. |
| API | Domain-oriented, method names express use cases clearly | General-purpose, direct control over operations. |
| CRUD | `save`, `findById`, `deleteById` | `insert`, `findById`, `update`, `delete`. |
| Query | Derived queries or supported query methods | Build a query and pass it directly to the template. |
| Best suited for | Services focused on a single entity | Infrastructure components or services needing generic KeyValue operations. |
| Complexity | Fewer storage details exposed | Caller must supply the type and choose the right operation. |

Repositories usually keep service APIs concise and express domain language. Templates are useful when you need separate control over insert/update, operate across multiple entity types, or build a shared infrastructure component.

## 8. Verifying Both APIs Share Data

This is the most important part of the capstone. Test in both directions:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import java.math.BigDecimal;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductCrudIntegrationTest {

    @Autowired
    private ProductRepository repository;

    @Autowired
    @Qualifier("keyValueTemplate")
    private KeyValueOperations operations;

    @BeforeEach
    void clean() {
        repository.deleteAll();
    }

    @Test
    void repositoryWriteCanBeReadThroughTemplate() {
        Product saved = repository.save(
                new Product("p-1", "Coffee", new BigDecimal("12.50"), 8)
        );

        Product readByTemplate =
                operations.findById("p-1", Product.class);

        assertNotNull(readByTemplate);
        assertEquals(saved.getName(), readByTemplate.getName());
        assertEquals(saved.getPrice(), readByTemplate.getPrice());
    }

    @Test
    void templateWriteCanBeReadThroughRepository() {
        Product inserted = new Product(
                "p-2", "Tea", new BigDecimal("8.00"), 15
        );
        operations.insert(inserted);

        Product readByRepository =
                repository.findById("p-2").orElseThrow();

        assertEquals("Tea", readByRepository.getName());
        assertEquals(15, readByRepository.getStock());
    }
}
```

Both tests prove that the repository and template see the same backing store. If one test fails to read data written by the other API, check:

1. Do both components use the same `KeyValueTemplate` bean?
2. Does the repository registrar reference the right `keyValueTemplateRef`?
3. Were two separate `MapKeyValueAdapter` instances accidentally created?
4. Does the entity have the same `@KeySpace` and `@Id` on both paths?
5. Are the tests using the same `ApplicationContext` and store?

Calling `repository.deleteAll()` in setup is only appropriate when the test owns the entire shared keyspace/store. If tests run in parallel or other fixture data exists, isolate the context/store or clean only the test's own IDs.

## 9. Testing the Full CRUD Flow

After the two cross-read tests, add an end-to-end scenario:

1. Create `p-10` via the Repository.
2. Read `p-10` via the Template and verify name, price, and stock.
3. Create a new entity using `withChanges`, and call `operations.update`.
4. Read again via the Repository and verify the new values.
5. Delete using `repository.deleteById`.
6. Check that `operations.contains("p-10", Product.class)` returns `false`.

The reverse scenario should also be included:

1. Create via the Template.
2. Read via the Repository.
3. Update using `repository.save`.
4. Read via the Template.
5. Delete using `operations.delete(id, Product.class)`.
6. Verify that the Repository can no longer find the ID.

Tests should compare business-meaningful fields, not just check that the object is non-null. With mutable entities and a Map adapter holding object references, avoid mutating a just-read instance directly if you want to verify write boundaries; use `withChanges` to create a new object.

## 10. Error Handling and Missing-Entity Semantics

The two APIs return different results:

- `repository.findById(id)` returns `Optional<Product>`.
- `operations.findById(id, Product.class)` returns the entity or `null` if not found according to the template's contract.

Normalize this difference in the service layer with a unified domain error, such as `ProductNotFoundException`, so the controller does not need to know whether the service uses the Repository or the Template.

When deleting:

- `repository.deleteById(id)` does not require the caller to pass an entity type because the repository is already bound to `Product`.
- `operations.delete(id, Product.class)` needs the class to determine the keyspace.

If an external API requires idempotent deletion, explicitly define whether deleting a non-existent ID counts as success or returns 404. Do not let adapter behavior accidentally dictate the HTTP contract.

## 11. Limitations of the Map Adapter to Note

The capstone uses the Map adapter to learn the abstraction, so its limitations must be understood:

- **In-memory:** data resides in the JVM heap and is lost when the process exits.
- **No durability:** `save`, `insert`, or `update` does not automatically persist to a database or file.
- **No default transaction rollback:** `@Transactional` does not turn the Map adapter into a transactional resource.
- **Reference semantics:** stored objects may be held by reference; mutating a read object can alter the data visible in the Map even before calling a write API.
- **Concurrency:** `contains` followed by `insert` is not atomic; Map thread safety does not turn read-modify-write into a transaction.
- **TTL/eviction:** the default Map adapter does not automatically provide TTL or capacity eviction policies.

Therefore, this example is suitable for learning Repositories and Templates, testing, or temporary data. If the business requires persistence, transactions, constraints, native TTL, or shared state across multiple instances, choose an appropriate backend and verify that backend's adapter.

## 12. Capstone Completion Criteria

| Criterion | Evidence |
|---|---|
| Entity mapping | `Product` has `@KeySpace("products")` and `@Id`. |
| Repository CRUD | Service implements create/read/update/delete using `ProductRepository`. |
| Template CRUD | Service implements the same use cases using `KeyValueOperations`. |
| Shared store | Repository writes are readable by Template and Template writes are readable by Repository. |
| Explicit update | Uses a new instance from `withChanges` before writing. |
| Keyspace-aware delete | Template passes `Product.class` when deleting by ID. |
| Validation | ID, name, price, and stock are validated. |
| Tests | Bidirectional integration tests and full CRUD tests exist. |
| Limitations | Can explain in-memory, durability, transaction, and concurrency limits. |

## 13. Extending After the Capstone

Once the basic CRUD flow works, you can extend it in the following directions:

- Add `findByName` and test query methods on the Map adapter in use.
- Add `Sort` for the product list and verify deterministic ordering using ID as a tie-breaker.
- Add a `category` field and compare derived queries with `KeyValueQuery`.
- Build another adapter with persistence to compare semantics against Map.
- Add audit fields and lifecycle events to observe inserts and updates.
- Add TTL in a custom adapter or a backend with native TTL.
- Create contract tests to run the same CRUD test suite across multiple adapters.

Contract tests should verify the same observable behavior rather than relying on internal details of each adapter. Aspects such as durability, transactions, duplicate-key behavior, and TTL require separate tests aligned with the guarantees promised by each backend.

## 14. Self-Assessment Checklist

- [ ] I can explain the roles of `@KeySpace` and `@Id`.
- [ ] I can declare `ProductRepository extends CrudRepository<Product, String>`.
- [ ] I can perform create/read/update/delete via a Repository.
- [ ] I can perform create/read/update/delete via `KeyValueOperations`.
- [ ] I know when to use `save`, `insert`, and `update`.
- [ ] I pass `Product.class` when the template operates by ID.
- [ ] I configured the repository and template to share the same adapter.
- [ ] I proved that data written through one API can be read through the other.
- [ ] I handle missing-entity cases consistently.
- [ ] I understand in-memory, transaction, concurrency, and durability limitations.

The capstone is complete when both CRUD paths produce the same business results and tests prove they share the same backing store. The Repository provides an entity-typed API, while `KeyValueTemplate` enables more direct interaction with the key-value abstraction. Once you understand how to configure a shared store and the limitations of the Map adapter, you can choose the right abstraction for each layer of a Spring Data KeyValue application.
