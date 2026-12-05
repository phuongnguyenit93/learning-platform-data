# Choosing mapType and Its Relationship with an Explicitly Configured Adapter

Spring Data KeyValue can use a `Map` as the data store for repositories. When enabling Map repositories via annotation, the `mapType` attribute lets you choose the `Map` implementation class used by the repository infrastructure. On the other hand, if the application instantiates `MapKeyValueAdapter` and `KeyValueTemplate` itself, the instantiated adapter determines the underlying Map structure.

Understanding both configuration approaches prevents a common misconception: changing `mapType` does not turn an in-memory Map into Redis or a durable data store, and that attribute does not automatically override an adapter that the application has configured explicitly.

## 1. What Does mapType Control?

Map repositories organize data by keyspace and ID. The keyspace groups objects, and the ID identifies an object within the group. The adapter translates Spring Data KeyValue operations into operations on the Map structure.

With Map repository configuration, `mapType` selects the Map type used as the backing store. For example:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(mapType = ConcurrentHashMap.class)
class MapRepositoryConfiguration {
}
~~~

This configuration enables Map repositories and explicitly specifies `ConcurrentHashMap` as the Map type. If omitted, the Map repository infrastructure uses the default type provided by the Spring Data Map version; in common setups, this is `ConcurrentHashMap`.

`mapType` is a choice about the in-memory storage structure. It does not change:

- The entity type, the `@Id` property, or the keyspace name.
- How the repository identifies a record by ID.
- Where data is stored after the application process terminates.
- Whether data can be shared across multiple application instances.
- Transactional or query features that the adapter does not support.

For instance, changing from `ConcurrentHashMap.class` to `HashMap.class` only changes the Map structure used within the process. Data still resides in application memory.

## 2. Choosing a Map Type by Access Pattern

Some common options:

| Map Type | Characteristics | When to Consider |
|---|---|---|
| `ConcurrentHashMap` | Supports concurrent access at the Map operation level | Suitable choice for an in-memory store accessed by multiple threads |
| `HashMap` | Standard Map, not automatically synchronized under concurrent reads/writes | Simple examples or environments with controlled concurrency |
| `LinkedHashMap` | Maintains iteration order by insertion order (or access order if configured accordingly) | When iteration order is useful locally, not as a repository query guarantee |
| `TreeMap` | Maintains key order according to a comparator | When a key-ordered Map structure is needed and keys satisfy comparison requirements |

For applications handling multiple requests or multiple threads, `ConcurrentHashMap` is usually a better starting point than `HashMap`. However, thread-safety at the Map level does not mean the entire business flow is concurrency-safe. A sequence that reads, checks, and then updates multiple records may still require dedicated synchronization or coordination.

Do not choose `HashMap` merely for simplicity if the repository is accessed concurrently from multiple threads. Conversely, do not choose `TreeMap` expecting the repository to automatically support range queries or sorting by arbitrary entity properties; Map ordering applies to the storage structure's keys and does not automatically create domain query indexes.

## 3. Automatic Configuration with @EnableMapRepositories

When using `@EnableMapRepositories`, Spring Data sets up the Map repository infrastructure based on the annotation configuration. This is a concise approach when the application wants to use the provided Map adapter and only needs to select the Map type.

Example entity and repository:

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

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

When Map repositories are enabled and the repository is within the scan scope, Spring creates the necessary infrastructure for the repository to work with the Map adapter. The application can use the repository via familiar Spring Data APIs:

~~~java
Product product = new Product("p-200", "Wireless mouse");

productRepository.save(product);

Product loaded = productRepository.findById("p-200")
    .orElseThrow();

productRepository.deleteById("p-200");
~~~

In this approach, `mapType` belongs to the Map repository creation configuration. Use it when you want the annotation-enabled infrastructure to select the Map type for the backing store.

## 4. Configuring the Adapter Explicitly

Some applications need direct control over adapter instantiation, sharing a single store instance, or custom infrastructure wiring. In those cases, the application can declare `MapKeyValueAdapter` and `KeyValueTemplate` as beans:

~~~java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class ExplicitKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new MapKeyValueAdapter(new ConcurrentHashMap<>());
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter keyValueAdapter) {
        return new KeyValueTemplate(keyValueAdapter);
    }
}
~~~

Here, the application directly instantiates `MapKeyValueAdapter` with a specific Map. The structure passed into the adapter determines the backing store. If you switch to a different Map, that change is made at the adapter instantiation site.

Once an explicitly configured adapter or template is used, do not expect `mapType` in another Map repository configuration to automatically replace the Map inside the adapter. `mapType` serves the automatic Map repository configuration path; an adapter created in application code has its own configuration and is the place to inspect when changing the backing Map.

If enabling repositories backed by an existing `KeyValueTemplate`, ensure the repositories are wired to that exact `KeyValueOperations`/template using the reference attribute provided by the repository configuration in your version. Do not create multiple repository configurations scanning the same interface without clearly specifying the corresponding template and adapter.

## 5. Comparing the Two Configuration Approaches

| Aspect | Using mapType in @EnableMapRepositories | Configuring Adapter Explicitly |
|---|---|---|
| Who creates the adapter? | Spring Data's Map repositories infrastructure | The application declaring the bean |
| Where is the Map type chosen? | `mapType` attribute | Map argument passed to `MapKeyValueAdapter` |
| Level of control | Concise, following options provided by the infrastructure | Full control over creating and sharing the adapter/store |
| Changing the backing Map | Change the `mapType` configuration | Change the Map when instantiating the adapter |
| Template | Created and used by the repository infrastructure as configured | The application can declare `KeyValueTemplate` |
| Suitable when | Using Map repositories with standard configuration | Custom wiring or control over bean/store lifecycle is needed |

Both approaches can lead to a Map-backed KeyValue store. The difference lies in where the adapter is created and where the Map is selected. Choose one clear configuration path for each repository group to avoid overlapping configurations or ambiguity about which adapter a repository uses.

## 6. mapType Does Not Replace the Adapter

The operation flow can be visualized as follows:

~~~mermaid
flowchart TD
    A[Application calls ProductRepository] --> B[KeyValueTemplate / KeyValueOperations]
    B --> C[KeyValueAdapter]
    C --> D[Map backing store]
    D --> E[Object stored by keyspace and ID]

    F["@EnableMapRepositories(mapType=...)"] --> G[Infrastructure creates Map adapter]
    G --> C

    H[Application configures MapKeyValueAdapter explicitly] --> C
~~~

Repositories and the template work through the KeyValue abstraction. The adapter performs operations on the concrete store. With the Map adapter, the store is an in-memory Map. `mapType` participates in the Map creation step along the automatic configuration path; it is not a separate adapter, nor is it another name for a data store.

If the application needs to move from a Map to an external store, select an adapter that integrates with that store, add the required dependency module, and configure connectivity. Changing `mapType` alone will not accomplish this migration.

## 7. Notes on Concurrency, Lifecycle, and Durability

Choosing a Map affects how threads access the data structure within the same process, but does not change its in-memory storage nature:

- **Concurrency:** `ConcurrentHashMap` handles concurrent Map operations better than `HashMap`, but does not provide transactions across a multi-operation business workflow.
- **Scope:** The Map lives in the memory of a single process. Two application instances have two separate stores unless an external shared store is used.
- **Restarts:** Data in the Map is lost when the process stops or the store is recreated, unless the application provides its own save/restore mechanism.
- **Capacity:** Data occupies JVM heap memory. Increasing record counts increases memory pressure and can affect garbage collection times.
- **Querying:** The Map adapter does not automatically build an indexing system or query language like a dedicated database.
- **Durability:** Map types, including `ConcurrentHashMap`, do not provide durable storage across restarts.

Therefore, Map-backed repositories are suitable for examples, testing, temporary data, or regenerable local state. If data represents business state that must be preserved, evaluate an adapter connecting to a durable data store.

## 8. Configuration Selection Checklist

- [ ] Determine whether you are using automatic Map repositories or declaring the adapter explicitly.
- [ ] If using `@EnableMapRepositories`, choose a `mapType` suited to the access pattern.
- [ ] If configuring explicitly, inspect the Map passed into `MapKeyValueAdapter`.
- [ ] Ensure repositories use the intended template/operations and adapter.
- [ ] Evaluate concurrent access, especially when considering `HashMap`.
- [ ] Determine whether data loss on restart and across multiple instances is acceptable.
- [ ] Switch to another adapter/data store if durability or data sharing is required.

Understanding this relationship lets you read a Map repository configuration and pinpoint exactly where to make changes: `mapType` for auto-configured infrastructure, or the adapter bean and backing Map when the application handles wiring itself. This forms the foundation for controlling Spring Data KeyValue storage behavior in development and testing environments.
