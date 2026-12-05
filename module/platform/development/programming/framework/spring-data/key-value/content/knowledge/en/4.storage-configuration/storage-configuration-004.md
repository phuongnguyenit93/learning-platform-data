# Wiring KeyValueTemplate with MapKeyValueAdapter

Spring Data KeyValue separates how an application interacts with data from how the data is stored. **KeyValueTemplate** provides the API for working with entities, while **MapKeyValueAdapter** executes operations against an in-memory Map structure. Wiring the two components as Spring beans allows services to share a single data store throughout the lifecycle of the application context.

This configuration is suitable for learning the KeyValue API, writing tests, or storing temporary data within a single process. The Map adapter does not write data to disk, so the contents of the Map do not persist automatically after the application stops.

## Objectives

After this lesson, you will be able to:

- Explain the roles of KeyValueAdapter, MapKeyValueAdapter, and KeyValueTemplate.
- Declare the adapter and template as Spring beans.
- Inject KeyValueOperations into services to save and read entities.
- Understand how entity metadata determines the keyspace and key when the template calls the adapter.
- Describe the lifecycle of the Map adapter and the limitations of in-memory data.

## 1. Role of Each Component

Spring Data KeyValue organizes data access through an abstraction layer and a concrete adapter.

| Component | Role |
|---|---|
| **KeyValueAdapter** | Storage operation contract used by the template. |
| **MapKeyValueAdapter** | Implementation of KeyValueAdapter using an in-memory Map structure. |
| **KeyValueOperations** | High-level API contract for operations on entities. |
| **KeyValueTemplate** | Implementation of KeyValueOperations that reads entity metadata and delegates operations to the adapter. |
| **Entity metadata** | Supplies the keyspace and identifier property to determine the entity's logical location. |

Applications should depend on the template API or the KeyValueOperations interface. The adapter is a storage configuration detail. When switching to another adapter, services can continue using KeyValue operations if the new adapter supports the same abstraction.

### Processing Flow

When a service calls the template to save or find an entity, the basic flow is as follows:

~~~mermaid
flowchart TD
    A["Spring application context"] --> B["MapKeyValueAdapter bean"]
    B --> C["KeyValueTemplate bean"]
    C --> D["Service receives KeyValueOperations"]
    D --> E["insert / findById"]
    E --> F["Template reads entity metadata"]
    F --> G["Determines keyspace and key"]
    G --> H["MapKeyValueAdapter operates on Map"]
    H --> I["Result returned to service"]
~~~

The template does not need to know whether the adapter stores data in a Map, a database, or another system. It works through the adapter contract.

## 2. Declaring the Spring Configuration

For Spring to manage the lifecycle and share the adapter, declare the adapter as a bean and then create the template from that bean.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueStorageConfiguration {

    @Bean
    public KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    public KeyValueOperations keyValueOperations(
            KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
~~~

There are two beans in the configuration:

1. **keyValueAdapter:** creates a MapKeyValueAdapter and exposes it via the KeyValueAdapter interface.
2. **keyValueOperations:** receives the adapter injected by Spring and creates a KeyValueTemplate. The bean is exposed via the KeyValueOperations interface so services depend only on the operations contract.

By default, Spring beans have singleton scope within an application context. Therefore, services injecting the same KeyValueOperations bean share the same KeyValueTemplate and the same MapKeyValueAdapter. This is important: if each service calls `new MapKeyValueAdapter()` directly, each instance gets its own Map region and data written in one instance will not appear in another.

### Why Inject the Adapter into the Template?

The configuration line:

~~~java
return new KeyValueTemplate(keyValueAdapter);
~~~

explicitly expresses the dependency relationship. The template receives the adapter via its constructor, so all template operations are forwarded to the configured adapter. Spring is responsible for creating the beans and resolving the dependency.

The bean return type can be declared as KeyValueTemplate if the application needs direct access to methods specific to that class. For business services, KeyValueOperations is usually the right dependency type because it expresses the exact operations the service needs.

## 3. Entities Need Keyspace and Identifier Metadata

The adapter needs an address to store and look up entities. Spring Data KeyValue uses entity metadata to determine the keyspace and ID. For example:

~~~java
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

    public String getName() {
        return name;
    }
}
~~~

With the entity above:

- **@KeySpace("products")** specifies the keyspace for Product.
- **@Id** marks the `id` property used as the key.
- **name** is data stored in the value; it does not become a key just by being declared on the entity.

For example, an object with ID **SKU-RED-01** is addressed by the logical pair **(products, SKU-RED-01)**. The adapter decides how to represent this pair in its Map structure.

## 4. Using KeyValueOperations in a Service

Once the beans are configured, a service can receive KeyValueOperations via constructor injection. The service does not need to instantiate the template or adapter itself.

~~~java
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations keyValues;

    public ProductCatalog(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public void save(Product product) {
        keyValues.insert(product);
    }

    public Optional<Product> findById(String id) {
        return Optional.ofNullable(
            keyValues.findById(id, Product.class)
        );
    }
}
~~~

When calling:

~~~java
productCatalog.save(
    new Product("SKU-RED-01", "Mechanical keyboard")
);

Optional<Product> product =
    productCatalog.findById("SKU-RED-01");
~~~

the template uses Product's metadata to determine the **products** keyspace, takes the ID **SKU-RED-01** as the key, and delegates the operation to MapKeyValueAdapter. When reading, the template asks the adapter to find the corresponding value and maps the result back to Product.

In this example, the result of KeyValueOperations.findById is wrapped in Optional so the service provides a clear API to the rest of the application. If the entity is not found, the Optional will be empty.

### Verifying Data Within the Same Application Context

A simple check can be run inside a Spring Boot test or while running the application:

~~~java
Product product = new Product("SKU-RED-01", "Mechanical keyboard");

keyValues.insert(product);

Product loaded =
    keyValues.findById("SKU-RED-01", Product.class);

if (loaded == null) {
    throw new IllegalStateException("Product not found");
}

System.out.println(loaded.getName());
~~~

The key point to observe is that both the write and read operations use the same KeyValueOperations bean. If a test or service creates two independent adapters, the two Map regions will not share data.

## 5. Lifecycle of MapKeyValueAdapter

MapKeyValueAdapter stores data in process memory. When Spring initializes the application context, the adapter bean is created and the template receives a reference to that bean. Subsequent write operations update the data region managed by the adapter.

| Point in Time | What Happens to Data |
|---|---|
| Application starts | Spring creates the adapter and a new Map region. |
| Service writes an entity | Template delegates the operation to the adapter; data is stored in the Map. |
| Service reads an entity | Template asks the adapter to look up by keyspace and key. |
| Application context closes | The adapter bean's lifecycle ends with the context. |
| Process terminates | In-memory data is no longer retained. |
| Application restarts | A new adapter is created; the Map starts with a fresh state. |

This behavior leads to several consequences:

- **No durability across restarts:** The Map adapter does not automatically persist data to files or a database.
- **Not automatically shared across processes:** Two application instances have two separate memory regions unless another sharing mechanism is added.
- **Data depends on the application context:** If the context is recreated, the new adapter gets a new Map region.
- **Suitable for temporary data:** This is a convenient choice for demos, learning the API, testing, or regenerable data.

Do not treat the Map adapter as a durable database. If data must survive restarts, choose an adapter that connects to a store with appropriate durability.

## 6. Common Configuration Errors

### Creating a New Adapter in Multiple Places

The example below creates a new adapter every time the method is called:

~~~java
public KeyValueOperations createOperations() {
    return new KeyValueTemplate(new MapKeyValueAdapter());
}
~~~

If a service calls this method multiple times, each template may work with a different Map region. Data written through an earlier template will not necessarily appear when reading through a later template.

Let Spring manage the adapter and template as shared beans in the application context.

### Declaring a Template Without Injecting the Right Adapter Bean

If the application has multiple KeyValueAdapter beans, Spring may be unable to determine which bean to inject. In that case, assign explicit bean names or use qualifiers to specify the right adapter. With a configuration that has only one adapter as in the example, Spring can inject by type.

### Missing Identifier Metadata

An entity needs a recognized ID property so the template can determine the key. If the ID is empty or the metadata does not match the entity design, save and lookup operations will not locate the record as expected. Check the **@Id** annotation, ID data type, and entity keyspace.

### Confusing Lookup by Key with Query by Property

**findById("SKU-RED-01", Product.class)** looks up by ID. It does not search for a product whose name equals the string **SKU-RED-01**. To search by name, use a property query mechanism supported by the adapter or design an appropriate key/index.

### Expecting Data to Survive a Restart

If a demo application runs properly but data disappears after a restart, that is the expected behavior of an in-memory Map adapter. Clarify durability requirements before choosing an adapter for a production application.

## 7. When Should You Use MapKeyValueAdapter?

MapKeyValueAdapter is appropriate when the goal is to experiment with the KeyValue abstraction or when you need a simple in-process store. For example:

- Learning how KeyValueTemplate delegates operations to an adapter.
- Writing examples illustrating keyspaces, keys, and values.
- Testing services without starting an external storage system.
- Storing temporary, regenerable data.

Choose a different adapter when the application requires persisting data across restarts, sharing data between multiple instances, backups, recovery, or the operational characteristics of a dedicated data store.

Changing adapters should be treated as an intentional storage configuration change. Verify that the new adapter supports the operations the application uses, how it maps keyspaces and IDs, as well as its durability and query characteristics.

## 8. Self-Check

1. What two distinct roles do KeyValueTemplate and MapKeyValueAdapter perform?
2. Why does configuring the adapter and template as Spring beans allow services to see the same data?
3. For a Product with **@KeySpace("products")** and ID **SKU-RED-01**, what is the logical address of the entity?
4. What happens if each service creates its own new MapKeyValueAdapter?
5. Why is the Map adapter unsuitable if data must persist after the application restarts?

**Answer hints:** the template provides the API and coordinates operations while the adapter performs storage; singleton beans are shared within the same context; the address is the keyspace and ID pair; each adapter has its own Map region; in-process memory data is not automatically persisted durably.

## Conclusion

To connect Spring Data KeyValue to a Map, declare a MapKeyValueAdapter bean and create a KeyValueTemplate from that adapter. Expose the template via KeyValueOperations so services receive it through dependency injection. Entities provide keyspace and ID via metadata; the template uses this information to delegate operations to the adapter. Spring bean configuration ensures components in the same application context share the Map region, while the in-memory lifecycle means data exists only within the current process.
