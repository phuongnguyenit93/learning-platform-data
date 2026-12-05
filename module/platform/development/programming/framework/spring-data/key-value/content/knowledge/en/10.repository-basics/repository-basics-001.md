# Defining a Repository with Entity Type and ID Type

Spring Data KeyValue allows you to declare a repository using an interface with two type parameters: the managed entity type and the ID type used to identify the entity. For example, `KeyValueRepository<Product, String>` describes a repository that manages `Product` objects, where the ID has type `String`.

These two generic parameters establish the type contract for read, save, and delete operations. For the repository to work properly, the ID type in the declaration must match the entity's identifier property, and the entity must be mapped to an appropriate keyspace. Spring creates an implementation for the interface through the repository infrastructure and connects it to `KeyValueTemplate` and the configured adapter.

## 1. Entities with an ID and a Keyspace

A KeyValue entity typically has an identifier property annotated with `@Id`. The `@KeySpace` annotation specifies the logical data region to which the entity belongs.

~~~java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private boolean active;

    protected Product() {
    }

    public Product(
            String id,
            String name,
            BigDecimal price,
            boolean active) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public boolean isActive() {
        return active;
    }
}
~~~

In this example:

- `Product` is the entity type.
- `id` is the identifier property and has type `String`.
- `products` is the keyspace name.
- A product is located by the pair of keyspace and ID.

The ID should remain stable throughout the record's lifecycle and be unique within the keyspace. If two entities share a keyspace, they must also share an identification convention to avoid overwriting the same slot. You should not use a mutable descriptive field, such as a product name, as the ID if business rules allow renaming.

Spring Data needs to be able to read and write the ID property through mapping metadata. Therefore, make sure the entity has constructors and accessors compatible with the mapping mechanism of the Spring Data version in use. The example uses private fields with a protected no-arg constructor and getters to illustrate a simple model.

## 2. Declaring a Repository with Two Generic Types

Define a repository by extending `KeyValueRepository<T, ID>`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

The two parameters have the following roles:

| Parameter | Example Value | Role |
|---|---|---|
| `T` | `Product` | The entity type that the repository stores and retrieves |
| `ID` | `String` | The type of the entity's identifier value |

With this declaration, the repository APIs are typed to `Product` and `String`. For example, `findById` accepts a `String` and returns `Optional<Product>`; `save` accepts and returns a `Product` entity.

If the entity uses a `Long` ID, the corresponding repository declaration is `KeyValueRepository<Product, Long>`. If it uses `UUID`, you can declare `KeyValueRepository<Product, UUID>` when the mapping context and configured adapter support that type. You should not declare a repository with an ID type different from the property annotated with `@Id`, because doing so makes the API contract inconsistent and may lead to conversion or query errors.

A typical repository interface does not need a manually written implementation class. Spring Data generates a proxy based on entity metadata, generic types, and repository configuration at application startup.

## 3. Enabling the Repository Infrastructure

For a Map-backed store, an application can enable Map repositories with `@EnableMapRepositories`:

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueRepositoryConfiguration {
}
~~~

The Map repositories infrastructure scans repository interfaces within the configured package scope and creates the corresponding beans. If a repository is outside the default scanned package, configure the scan scope explicitly, such as with `basePackages` or `basePackageClasses` according to the annotation API of the version in use.

In the example above, the Map repository configuration uses the default Map adapter infrastructure. If the application declares its own adapter or `KeyValueTemplate`, ensure the repository is wired to the right template/operations and does not create two overlapping scan configurations for the same interface.

With another KeyValue adapter, you need to use the repository configuration mechanism corresponding to that integration module. The `KeyValueRepository` interface is a repository contract; by itself, it does not select Redis, Map, or another data store.

## 4. CRUD Operations Through the Repository

Once the repository infrastructure is configured and the bean has been created, you can inject the repository into a service using constructor injection:

~~~java
import java.util.Optional;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository products;

    public ProductService(ProductRepository products) {
        this.products = products;
    }

    public Product create(Product product) {
        return products.save(product);
    }

    public Optional<Product> find(String id) {
        return products.findById(id);
    }

    public boolean exists(String id) {
        return products.existsById(id);
    }

    public void delete(String id) {
        products.deleteById(id);
    }
}
~~~

Common operations inherited from the CRUD repository:

| Operation | API | Meaning |
|---|---|---|
| Save | `save(entity)` | Writes the entity to the corresponding keyspace by ID |
| Find one record | `findById(id)` | Looks up by ID and returns an `Optional` |
| Check existence | `existsById(id)` | Checks whether a record with that ID exists |
| Count | `count()` | Counts records within the repository scope |
| Retrieve all | `findAll()` | Reads entities within the repository scope |
| Delete one record | `deleteById(id)` | Deletes a record by ID |
| Delete all | `deleteAll()` | Deletes data belonging to the entity's repository/keyspace scope |

The scope of `deleteAll()` must be understood in terms of the keyspace to which the entity is mapped. If multiple entity types share a keyspace, a repository's delete-all operation may affect data of those other types. Use it only when the data scope is clearly defined.

`save` is a save operation under the repository contract. Do not assume that every adapter provides the same ID generation, transaction, or concurrency control mechanisms as a relational database. If the application needs ID generation, generate IDs proactively or configure an appropriate mechanism; if atomic uniqueness guarantees are needed, verify the adapter's capabilities.

## 5. Creating Query Methods by Method Name

In addition to CRUD, Spring Data can derive queries from repository method names. For example:

~~~java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {

    List<Product> findByName(String name);

    List<Product> findByActiveTrue();
}
~~~

The method names describe the properties to query:

- `findByName` finds `Product` instances whose `name` property matches the argument.
- `findByActiveTrue` finds `Product` instances whose `active` property is `true`.

Method name parsing relies on entity metadata and the Spring Data KeyValue query engine. Actual execution capabilities also depend on the adapter, mapping, and query operators supported by the store. With the Map adapter, you should test important query methods on the Spring Data version in use, especially for comparison operators, string matching, sorting, or querying on nested properties.

Do not treat query methods as a full query language like SQL. If queries require joins, aggregations, or complex indexes, evaluate whether a KeyValue store is suitable or if another data store should be used.

## 6. How Repositories Connect to the Template and Adapter

A repository is an application-layer API. The Spring Data infrastructure creates the implementation and delegates operations down to `KeyValueTemplate`/`KeyValueOperations`, after which the adapter performs operations on the backing store.

~~~mermaid
flowchart TD
    A[ProductService] --> B[ProductRepository proxy]
    B --> C[KeyValueTemplate / KeyValueOperations]
    C --> D[KeyValueAdapter]
    D --> E[(Map or another store)]
    E --> F[Keyspace products, ID]
~~~

The components have distinct roles:

- **Repository:** provides an API typed by entity and ID, suited to the application's CRUD and query method needs.
- **KeyValueTemplate:** provides a direct operations API when finer-grained control is needed.
- **KeyValueOperations:** defines the KeyValue operations contract used by the template and repository.
- **KeyValueAdapter:** bridges the KeyValue contract to a concrete storage structure.
- **Backing store:** where data actually resides, such as an in-memory Map or an external store.

Use a repository when entity-based CRUD APIs meet your needs. Use the template when you need to operate directly by keyspace, entity type, or query. You do not need to create a separate template for each repository if repositories can share the same infrastructure and adapter.

## 7. Basic Repository Testing

A repository test should verify the identifier, entity type, and storage behavior. The following example illustrates a test with a Map-backed repository:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositoryTest {

    @Autowired
    private ProductRepository products;

    @Test
    void savesAndFindsProductByStringId() {
        Product product = new Product(
            "p-100",
            "Mechanical Keyboard",
            new BigDecimal("1250000"),
            true
        );

        products.save(product);

        Product loaded = products.findById("p-100").orElseThrow();

        assertThat(loaded.getId()).isEqualTo("p-100");
        assertThat(loaded.getName()).isEqualTo("Mechanical Keyboard");
    }
}
~~~

The example uses a Spring Boot test to illustrate obtaining the repository bean from the application context. If the project does not use Spring Boot, you can use a Spring test context appropriate for the repository configuration. Ensure each test has an independent store or cleans up data after running to avoid test-order-dependent results.

Scenarios that should be tested:

1. Save an entity and find it again using the matching ID type.
2. Search for a non-existent ID and verify an empty result.
3. Update an entity with an existing ID and check the data after reading.
4. Delete by ID and verify the record is no longer present.
5. Run query methods with data containing various values.
6. Test behavior when multiple entities share a keyspace.
7. Verify that the repository is wired to the expected adapter.

## 8. Common Declaration Mistakes

**Wrong ID type in generics.** The entity has `@Id Long id` while the repository declares `KeyValueRepository<Product, String>`. Synchronize the ID type between the entity and the repository.

**Missing ID metadata.** The entity has no property recognized as an ID, or mapping cannot read the ID value. Declare `@Id` and ensure the mapping context recognizes it properly.

**Repository not scanned.** The interface exists, but no bean is available for injection. Check `@EnableMapRepositories`, package scanning, and adapter/template configuration.

**Confusing repository with adapter.** Extending `KeyValueRepository` does not automatically choose the storage backend. The corresponding repository infrastructure and adapter are required.

**Shared keyspace without unique IDs.** Two entity types can overwrite the same slot if they use the same ID in one keyspace. Separate keyspaces or standardize IDs.

**Assuming query methods always support every expression.** Verify the capabilities of the query engine and adapter with tests instead of assuming all operators can run.

## 9. Repository Definition Checklist

- [ ] The entity has an ID property recognized by mapping, typically annotated with `@Id`.
- [ ] The entity is mapped to an intentional keyspace.
- [ ] The repository's first generic parameter is the exact entity type.
- [ ] The repository's second generic parameter matches the ID property type.
- [ ] The repository is enabled and within the package scan scope.
- [ ] The repository uses the correct `KeyValueTemplate`/adapter.
- [ ] Query methods only use existing properties supported by the query engine.
- [ ] The scope of `deleteAll()` has been checked when a keyspace is shared.
- [ ] Tests have been written for saving, finding, updating, deleting, and querying.

When the entity type and ID type are defined correctly, the repository becomes a clear contract between the service layer and the storage infrastructure. Spring Data handles creating the implementation and connecting operations to `KeyValueTemplate` and the adapter, while the application retains a type-safe API tailored to its data model.
