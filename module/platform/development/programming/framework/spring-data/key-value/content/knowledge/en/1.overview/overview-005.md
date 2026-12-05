# Distinguishing Spring Data KeyValue, Java Map, and Key–Value Databases

When working with Spring Data KeyValue, you frequently encounter names such as `MapKeyValueAdapter`, `KeyValueTemplate`, `KeyValueRepository`, and `@KeySpace`. Because of the words “KeyValue” and an adapter that stores data using `Map`, these concepts are easily conflated into one. In reality, they sit at different layers:

- **Java `Map`** is an in-memory data structure inside a Java process.
- **Spring Data KeyValue** is a Spring Data infrastructure layer that provides a mapping model and data access APIs organized by keyspace, ID, and repository.
- **A key–value database** is a data storage system, typically running independently from the application and capable of providing durability, data sharing, replication, or other operational features.

Properly distinguishing these three concepts helps you choose the right tool, understand where data resides, and avoid confusing the access API with actual storage capabilities.

## 1. Three Concepts at Three Layers

The relationship can be visualized as follows:

```mermaid
flowchart TB
    A["Application Business Code"]
    B["Spring Data Repository or KeyValueTemplate"]
    C["KeyValueOperations"]
    D["KeyValueAdapter"]
    E["MapKeyValueAdapter"]
    F["Adapter Connecting Another Storage System"]
    G["Java Map in JVM"]
    H["External Storage System"]

    A --> B --> C --> D
    D --> E --> G
    D --> F --> H
```

The diagram shows the role of each layer; it does not assert that every key–value database comes with a ready-made adapter compatible with Spring Data KeyValue. A concrete adapter must be provided and must support the operations the application requires.

| Concept | Role | Where Does Data Live? | Guarantees Durability by Itself? |
|---|---|---|---|
| Java `Map` | Stores key–value pairs in a Java data structure | Typically in the JVM heap | No |
| Spring Data KeyValue | Provides APIs, entity mapping, keyspaces, repositories, and adapter hooks | Depends on the adapter | No |
| Key–value database | Stores and manages data in key–value form | Inside the storage system of the specific product | Depends on product and configuration |

The crucial point is that Spring Data KeyValue is not a database. It defines how applications work with data and communicate through an adapter. The adapter decides which structure holds the data or which system receives it.

## 2. Java Map: An In-Memory Data Structure

`Map<K, V>` belongs to the Java Collections Framework. It maps a key to a value; each key has at most one corresponding value at a time. Familiar implementations include:

- `HashMap`: key lookup; not safe when modified concurrently by multiple threads without proper synchronization.
- `LinkedHashMap`: preserves iteration order by insertion order or access order, depending on initialization.
- `TreeMap`: maintains keys in sorted order.
- `ConcurrentHashMap`: provides better concurrent access support for many common operations, though it does not make data durable.

Example of storing customers with a plain Java `Map`:

```java
Map<String, Customer> customers = new HashMap<>();

Customer customer = new Customer("cus-001", "An", "an@example.com");
customers.put(customer.getId(), customer);

Customer loaded = customers.get("cus-001");
customers.remove("cus-001");
```

This code uses only Java APIs. The application decides how keys are created, how data is organized, and how lookups are performed. If you need to find a customer by email, the program generally must iterate over values or build an additional index structure manually.

A `Map` inside an application has the following characteristics:

1. Data belongs to the running process. When the process terminates, data on the heap is not automatically written to disk.
2. Other JVM processes do not automatically see the same `Map`. Two application instances typically have two independent memory spaces.
3. Concurrent access behavior depends on the implementation and usage. `HashMap` is unsafe for concurrent modifications by multiple threads.
4. `Map` does not inherently provide database features such as backup, recovery, replication, access control, durable transactions, or data lifecycle management.

Therefore, `Map` is suitable for temporary data, internal structures, simple local caches, sample data, or scenarios where the data lifecycle is tied to the process lifecycle.

## 3. Spring Data KeyValue: A Data Access Abstraction Layer

Spring Data KeyValue belongs to the Spring Data ecosystem. It provides a general model for mapping Java objects into data organized by **keyspace** and **ID**, along with APIs at both the template and repository levels.

Its core components play distinct roles:

- **Entity and mapping metadata** describe the data type, identifier field, and keyspace of the entity.
- **Keyspace** is a logical namespace used to group records of the same type or purpose. It can be thought of as close to a data group name; it is not by default a physical table or a separate database.
- **ID** identifies an entity within its corresponding keyspace.
- **KeyValueOperations** defines access operations at a lower level than repositories.
- **KeyValueTemplate** is the template implementation for executing operations such as insert, update, delete, find by ID, and queries.
- **KeyValueRepository** brings familiar Spring Data repository operations to the key–value model.
- **KeyValueAdapter** is the connection point between Spring Data KeyValue infrastructure and a concrete storage mechanism.
- **MapKeyValueAdapter** is an adapter backed by an in-memory Map structure.

### 3.1. Entity, Keyspace, and ID

Example of a customer entity:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

In this example:

- `customers` is the keyspace declared for the `Customer` entity type.
- `id` is the identifier of each customer.
- The `name` and `email` fields are the entity's data.

The pair **keyspace + ID** can be viewed as the logical identifier of a record in this model. How that pair is translated into a physical key depends on the adapter. You should not assume a physical key format without knowing which adapter is in use.

### 3.2. Working Through a Repository

A repository can be declared as follows:

```java
import java.util.List;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

When configuring Map repository infrastructure, the application can enable repositories with `@EnableMapRepositories`:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(basePackages = "com.example.customer")
public class MapKeyValueConfiguration {
}
```

Once repository infrastructure is configured, business code works through the interface:

```java
Customer customer =
        new Customer("cus-001", "An", "an@example.com");

customerRepository.save(customer);

var result = customerRepository.findById("cus-001");

List<Customer> matches =
        customerRepository.findByEmail("an@example.com");

customerRepository.deleteById("cus-001");
```

The application does not need to call `Map.put()` or `Map.get()` directly in business code. Spring Data manages entity mapping and forwards repository operations down to the adapter. Derived query methods such as `findByEmail` also depend on the querying capabilities supported by the active infrastructure and adapter.

### 3.3. Working Directly Through KeyValueTemplate

When you need to operate at the template level rather than through a repository, you can use `KeyValueOperations` and `KeyValueTemplate`. The example below illustrates creating a template with the Map adapter:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.adapter.MapKeyValueAdapter;

KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());

Customer customer =
        new Customer("cus-001", "An", "an@example.com");

operations.insert(customer);

Customer loaded =
        operations.findById("cus-001", Customer.class);

operations.delete("cus-001", Customer.class);
```

This is direct instantiation to illustrate the relationship between template and adapter. In a real Spring application, these components should be registered and managed in Spring configuration consistent with how the application enables repositories and bean lifecycles.

Repositories generally suit business code that needs to work with aggregates or entities. Templates are useful when you need direct control over key–value operations, want to perform lower-level queries, or are building a custom data access layer.

## 4. Key–Value Databases: Real Storage Systems

A key–value database is a data management system whose core operations revolve around storing a value under a key and reading the value back by that key. Keys typically must be unique within the scope defined by the system. Values can be strings, bytes, data structures, or serialized objects, depending on the product.

A dedicated key–value system may provide capabilities such as:

- Retaining data beyond the lifecycle of the application process.
- Allowing multiple application instances to access the same data region.
- Writing data to disk, creating snapshots, or recovering from failures.
- Replicating data, partitioning, or deploying in a cluster.
- Setting expiration times (TTL), atomic operations, or eviction policies.
- Access control, monitoring, and resource limits.

These are potential capabilities, not universal guarantees across every product. Actual durability and availability depend on the product, version, deployment configuration, and how the application uses it.

For example, Redis is a data storage system with a key–value model alongside many specialized data structures and operations. In the Spring ecosystem, Spring Data Redis provides dedicated Redis integration with its own APIs and configuration. The fact that a system uses a key–value model does not mean it is automatically compatible with `MapKeyValueAdapter` or every part of Spring Data KeyValue. You must use an integration module or adapter designed for that system.

## 5. Comparison by Usage Needs

| Criterion | Java Map | Spring Data KeyValue with Map Adapter | Key–Value Database |
|---|---|---|---|
| Purpose | Java data structure | Data access API following the Spring Data model | Storing and serving data |
| Where stored | JVM heap | Map in the JVM when using the Map adapter | According to the storage system's architecture |
| Entity mapping | Written manually | Uses Spring Data mapping metadata | Depends on product and integration module |
| Repository | Not built in | Can use KeyValueRepository | Depends on concrete integration |
| Property-based queries | Manual iteration or manual indexing | Through query mechanisms supported by the adapter | Depends on query and indexing features |
| Shared across multiple JVMs | Not out of the box | No when using the Map adapter | Possible if the system is deployed and configured for sharing |
| Durability across app restarts | No | No when using the Map adapter | Depends on product and configuration |
| Independent operation | No | No when using the Map adapter | Typically has its own operational system |

This table also shows that two uses of Spring Data KeyValue can carry very different storage characteristics. Using `MapKeyValueAdapter` still stores data in application memory; using another adapter can change where data lives and how it operates. You cannot infer durability merely from seeing `KeyValueTemplate` or `KeyValueRepository` in source code.

## 6. Querying and Performance: Same API Does Not Mean Same Cost

With Java `Map`, lookup by key is normally a direct operation:

```java
Customer customer = customers.get("cus-001");
```

If you need to search by email, a simple approach is scanning all values:

```java
List<Customer> matches = customers.values().stream()
        .filter(customer -> "an@example.com".equals(customer.getEmail()))
        .toList();
```

With Spring Data KeyValue, an application can express queries at the repository or template level. However, query expressiveness and execution depend on the query engine and the adapter. A readable repository method does not mean the adapter always has a matching index or executes the query at low cost.

With a key–value database, lookup by key is usually the core operation. Querying by an attribute inside the value may require secondary indexes, specialized data types, or another search mechanism. Consult the product documentation and benchmark performance on realistic data.

When designing, determine upfront:

- What is the primary access key, and within what scope must it be unique?
- Does the application need to look up records by properties other than the key?
- Does the data require TTL, atomic updates, or transactions?
- How many instances need to read and write the same data?
- What are the expected data size and access frequency?

These questions determine whether a local Map suffices or a dedicated storage system is required.

## 7. Data Lifecycle and Durability

When using `MapKeyValueAdapter`, data lives in process memory. This has direct consequences:

- Restarting the JVM discards data in the Map.
- Redeploying the application or spinning up a new instance creates a new memory region.
- Instances running in parallel do not automatically synchronize data with one another.
- Data can disappear if the process is terminated abruptly or the host crashes.

Thus, the Map adapter suits learning examples, experimenting with mapping and repositories, or temporary data that can be reconstructed. It does not replace a durable database for orders, payments, user profiles, or data the system must recover after a failure.

When moving to a key–value database, explicitly check persistence modes, snapshot or append-log policies, replication, backups, recovery, TTL, and behavior upon connection loss. The label “database” by itself is not enough to conclude data is always persisted durably; configuration and operational policies decide that.

## 8. Which Tool to Choose?

**Use Java Map** when data only serves a local piece of processing inside the application, has a short lifecycle, has a simple structure, and does not need Spring Data repository APIs or mapping.

**Use Spring Data KeyValue with the Map adapter** when you want to practice Spring Data's entity, keyspace, ID, repository, and template model, or need an in-memory data store for an appropriate scenario. Treat the data as temporary and tied to the JVM lifecycle.

**Use a key–value database** when data must be shared across multiple instances, survive application restarts, or require storage and operational features that an in-JVM Map does not provide. Choose the corresponding Spring module or an adapter with explicit support for that storage system.

Before deploying to production, evaluate at least four factors: data durability, querying capabilities, consistency under concurrent updates, and operational requirements. If the system requires multi-record transactions, complex relationships, or analytical queries, a relational database or another storage type may be more appropriate.

## 9. Common Misconceptions

1. **“Spring Data KeyValue is just Java Map.”** Incorrect. Map is only one storage structure; Spring Data KeyValue adds mapping, templates, repositories, and adapters.
2. **“Using KeyValueTemplate automatically persists data durably.”** Incorrect. The template only provides an API. Durability depends on the adapter and the backing storage system.
3. **“MapKeyValueAdapter can replace Redis.”** Incorrect. The Map adapter stores data in JVM memory; Redis is a separate storage system with dedicated operational mechanisms and integrations.
4. **“A keyspace is a physical database or table.”** Not necessarily. It is primarily a logical namespace in mapping; the adapter determines how it is represented when stored.
5. **“If a repository has a query method, every adapter queries the same way.”** Incorrect. Query capabilities and execution costs depend on the adapter, query engine, and backend features.

When reading or designing a Spring Data KeyValue application, trace the flow from repository/template to adapter and then to the storage location. Only once you identify the specific adapter and the lifecycle of where data is stored can you conclude whether data is shared, queryable, and preserved after the application stops.
