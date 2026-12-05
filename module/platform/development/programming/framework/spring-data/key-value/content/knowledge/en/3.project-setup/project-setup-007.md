# Running Your First Save, Read, Update, and Delete Example

Spring Data KeyValue provides a common working model for key–value data. To get started, you can use the `Map`-based adapter: each entity is stored in a keyspace and identified by an ID. The example below builds a small Spring Boot application to save a product, read the product back by ID, update its information, and delete the data.

The example focuses on the first CRUD lifecycle. `Map` is suitable for learning the API and running quick experiments because no storage server installation is needed. Data resides in process memory; when the application stops, data may be lost.

## 1. Creating the Project and Adding Dependencies

Create a Spring Boot project with a Java version compatible with the Spring Boot version you are using. The example requires core Spring Boot and Spring Data KeyValue. If the project uses Spring Boot dependency management, let the BOM manage the Spring Data version to keep libraries compatible with one another.

With Maven, add the following dependencies to `pom.xml`:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter</artifactId>
    </dependency>

    <dependency>
        <groupId>org.springframework.data</groupId>
        <artifactId>spring-data-keyvalue</artifactId>
    </dependency>
</dependencies>
```

This dependency snippet assumes the project already declares the Spring Boot parent or equivalent dependency management mechanism. If the project does not use a BOM, declare compatible versions for Spring Boot and Spring Data libraries from the same release set.

No connection URL, account, or server port configuration is needed for an in-memory Map example. The required configuration is enabling Map repositories so Spring Data creates the repository infrastructure for the application.

## 2. Creating the Product Entity

An entity describes the data to be stored. Use `@Id` to mark the property acting as the key. The example has three fields: `id`, `name`, and `price`.

```java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = name;
    }

    public long getPrice() {
        return price;
    }

    public void setPrice(long price) {
        this.price = price;
    }

    @Override
    public String toString() {
        return String.format(
                "Product{id='%s', name='%s', price=%d}", id, name, price
        );
    }
}
```

`@Id` comes from Spring Data Commons. `id` identifies the entity's location within the keyspace; `name` and `price` are descriptive data. In this example, the ID is supplied when creating the product so that subsequent read, update, and delete calls all use the same value.

The no-argument constructor lets the framework instantiate the entity when mapping data. Getters and setters let the application read and modify properties. Constructor mapping or Java records can be used in appropriate designs, but this simple class makes each CRUD step easy to follow.

## 3. Declaring the Repository and Enabling Map Repositories

A repository provides typed CRUD operations. Create `ProductRepository` in the same package as the entity:

```java
package com.example.keyvalue.product;

import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

The two generic parameters of `CrudRepository` are the entity type and the ID type, respectively. With the declaration above, the application gains operations such as `save`, `findById`, `existsById`, `findAll`, `deleteById`, and `delete`.

Enable Map repositories in Spring configuration:

```java
package com.example.keyvalue;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

`@SpringBootApplication` boots the Spring Boot application. `@EnableMapRepositories` instructs Spring Data to discover repositories in the specified package and configure the Map-backed repository infrastructure. Make sure the package in `basePackages` matches the actual location of `ProductRepository`.

Under the default configuration, Map repositories use `KeyValueTemplate` with an adapter backed by `ConcurrentHashMap`. You can change the `Map` type via the `mapType` attribute of `@EnableMapRepositories`, or provide a custom `KeyValueOperations`/`KeyValueTemplate` when customization is needed. This example keeps the default configuration to focus on CRUD operations.

If you use another adapter or data store, you must enable the repository configuration corresponding to that adapter. Do not assume that the Map configuration can automatically connect to an external storage system.

## 4. Saving a New Product

Inject `ProductRepository` into the service or component that performs data operations. Call `save` with an entity that has an ID:

```java
package com.example.keyvalue.product;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(String id, String name, long price) {
        Product product = new Product(id, name, price);
        return repository.save(product);
    }
}
```

`save` returns the saved entity. Use the returned instance, especially when a store may populate or modify fields during saving. The ID should be non-null and unique within the entity's keyspace to avoid accidentally overwriting another product.

Example call from a `CommandLineRunner` at application startup:

```java
@Bean
CommandLineRunner createProduct(ProductService service) {
    return args -> {
        Product saved = service.create("p-100", "Keyboard", 890000);
        System.out.println("Saved: " + saved);
    };
}
```

Place this bean in a configuration class or the application class. If the runner runs multiple times against a persistent store that still holds data, `save` with the same ID may replace the previously stored data. With an in-memory Map, restarting the process normally begins with a fresh data space.

## 5. Reading a Product by ID

`findById` returns `Optional<Product>` because the product might not exist:

```java
public Product getById(String id) {
    return repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Product not found: " + id
            ));
}
```

At the API layer, a not-found case can be translated into HTTP `404`. At the business layer, the application can use a dedicated exception to distinguish not-found errors from system errors.

To read all records in a small example:

```java
Iterable<Product> products = repository.findAll();
products.forEach(System.out::println);
```

`findAll` is handy when test data is small. For large datasets, consider pagination capabilities and the limits of the active adapter; do not assume every KeyValue adapter provides the same pagination support or performance.

## 6. Updating a Product

With a repository, `save` is used both to store a new entity and to store the updated state of an existing entity. To update safely, read the entity first, modify the required properties, and then call `save`:

```java
public Product updatePrice(String id, long newPrice) {
    Product product = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException(
                    "Product not found: " + id
            ));

    product.setPrice(newPrice);
    return repository.save(product);
}
```

Example call:

```java
Product updated = productService.updatePrice("p-100", 950000);
System.out.println("Updated: " + updated);
```

Because the ID stays the same, the entity is still recognized as the same product. Changing only `price` preserves other properties such as `name`. If you construct a new entity containing only the ID and one field and call `save`, unassigned properties may become default values or `null` depending on mapping behavior; therefore, understand the semantics of update operations in your application.

`save` does not automatically establish concurrency control rules when multiple threads modify the same entity simultaneously. If the application has multiple writers, define an overwrite policy, locking, or version control suited to the adapter and business requirements.

## 7. Deleting a Product

When you know the ID, call `deleteById`:

```java
public void delete(String id) {
    if (!repository.existsById(id)) {
        throw new IllegalArgumentException(
                "Product not found: " + id
        );
    }

    repository.deleteById(id);
}
```

Checking existence before deletion helps this example clearly demonstrate the missing-data case. In real applications, checking and then deleting are two separate operations; under concurrent modifications, the entity could be deleted between the two steps. Choose behavior matching your API contract and adapter capabilities.

You can also delete an already-loaded entity directly with `repository.delete(product)`. Use `deleteById` when the flow only has the ID and does not need to load the full entity first.

## 8. Running the Full CRUD Lifecycle

The runner below sequentially performs save, read, update, re-read, and delete on the same product:

```java
@Bean
CommandLineRunner crudDemo(ProductRepository repository) {
    return args -> {
        // Create
        Product created = repository.save(
                new Product("p-100", "Keyboard", 890000)
        );
        System.out.println("CREATE: " + created);

        // Read
        Product found = repository.findById("p-100")
                .orElseThrow();
        System.out.println("READ: " + found);

        // Update
        found.setPrice(950000);
        Product updated = repository.save(found);
        System.out.println("UPDATE: " + updated);

        // Read after update
        repository.findById("p-100")
                .ifPresent(product -> System.out.println("AFTER UPDATE: " + product));

        // Delete
        repository.deleteById("p-100");
        System.out.println("EXISTS AFTER DELETE: "
                + repository.existsById("p-100"));
    };
}
```

Sample output looks like:

```text
CREATE: Product{id='p-100', name='Keyboard', price=890000}
READ: Product{id='p-100', name='Keyboard', price=890000}
UPDATE: Product{id='p-100', name='Keyboard', price=950000}
AFTER UPDATE: Product{id='p-100', name='Keyboard', price=950000}
EXISTS AFTER DELETE: false
```

Actual output may vary in log formatting or entity rendering, but the key values to observe are: the product is created with the initial price, the read returns that price, the update returns the new price, and after deletion the ID no longer exists.

Do not declare multiple `CommandLineRunner` beans creating the same ID if they can run in the same startup; execution order between runners should not be relied upon to coordinate demo data. You can combine the entire flow into one runner as shown above.

## 9. Things to Remember When Using In-Memory Map

A Map-backed repository makes quick testing easy but has clear limitations:

- **Data lives with the process:** when the application stops or restarts, data in the Map is not guaranteed to be retained.
- **Not a replacement for a durable store:** do not use this setup to store business data that must survive deployments or crashes.
- **Application-scoped data:** separate application instances have separate Map regions unless a sharing mechanism is added.
- **Query capabilities depend on the adapter:** queries, sorting, pagination, and performance characteristics must be verified against the actual adapter.
- **IDs must be managed explicitly:** duplicate IDs in the same keyspace can cause a later save to replace an earlier value.

When switching to another adapter, most of the entity model and repository contract can be preserved, but configuration, query types, transaction limits, durability, and operations must be evaluated against the target store.

## 10. Self-Check After Running

After running the application, verify each of the following points in order:

1. Spring starts successfully and recognizes `ProductRepository`.
2. Calling `save` creates a product with ID `p-100`.
3. `findById("p-100")` returns the product with name `Keyboard` and price `890000`.
4. After changing the price and calling `save`, the next read returns price `950000`.
5. After `deleteById("p-100")`, `existsById("p-100")` returns `false`.
6. Restart the application and observe that the Map data created in the previous run is no longer guaranteed to exist.

Once these steps work, you have completed your first CRUD lifecycle with Spring Data KeyValue. This is the foundation for further exploring `KeyValueTemplate`, property-based queries, keyspaces, adapters, and choosing the right data store for your application.
