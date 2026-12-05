# What Is Spring Data KeyValue and What Problems Does It Solve?

## Context

`SPRING_DATA_KEY_VALUE` introduces how Spring Data helps applications work with key–value data. The module focuses on entities, keyspaces, `KeyValueTemplate`, and repositories, while helping learners understand `Map`-based storage, querying, adapter extensibility, lifecycle management, and durability limits of in-memory data.

When an application needs to store an object by identifier, the direct approach is often to manage a `Map` structure manually, write insert, lookup, update, and delete operations by hand, and decide on its own how to group data. This approach can work for a small piece of code, but it quickly becomes difficult to maintain when multiple components access the data, when domain object mapping is required, or when the underlying storage needs to change.

Spring Data KeyValue provides an abstraction layer to organize those operations following the familiar Spring Data model. The application works with entities and unified access APIs; an adapter is responsible for connecting to the specific underlying key–value structure.

## What Is Spring Data KeyValue?

Spring Data KeyValue is Spring Data's data access infrastructure for storage structures that map keys to values. It provides both low-level and high-level APIs to store, read, update, delete, and query objects without forcing business logic to depend directly on how a storage structure is implemented.

This model can be understood through three data components:

| Component | Meaning | Example |
| --- | --- | --- |
| Keyspace | Logical namespace used to group elements of the same type or purpose | `customers` |
| Key | Unique identifier of an element within a keyspace | `customer-42` |
| Value | Object or value stored under that key | A `Customer` object |

A record can therefore be visualized as `customers` → `customer-42` → customer object. A keyspace plays a logical partitioning role similar to a collection in some document databases or a table in a relational database, though these models should not be equated: a Spring Data KeyValue keyspace is a concept managed by the mapping layer and the adapter.

If an entity does not declare its own keyspace, Spring Data KeyValue infers the keyspace from the entity type by default. An explicit name can be specified with `@KeySpace`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;
    private String displayName;

    // Constructors, getters, and setters are omitted.
}
```

`@Id` marks the identifier property of the entity. `@KeySpace` determines where entities of this type are grouped. The keyspace name is part of the storage model, so it should be chosen to be stable and meaningful to the business domain.

## Problems That Spring Data KeyValue Solves

### Reducing Repetitive Data Access Code

Without a common access layer, each component may write its own `map.put`, `map.get`, existence checks, element iteration, and deletion handling. When the storage mechanism changes, all of that code has to change as well.

Spring Data KeyValue consolidates common operations into `KeyValueOperations` and provides a base implementation via `KeyValueTemplate`. Applications can call operations such as `insert`, `update`, `findById`, `findAll`, `find`, and `delete` instead of manipulating the underlying data structure directly.

### Separating the Domain Model from the Storage Structure

Entities describe application data; adapters translate access requests into operations on a specific key–value structure. Thanks to this boundary, business logic does not need to know whether data is held in a `ConcurrentHashMap`, another `Map`, or a storage structure integrated through a custom adapter.

This boundary also creates an extension point. When a storage type has its own way of organizing keys, values, or queries, an adapter and query engine can provide the corresponding integration. Practical substitutability still depends on which features the new adapter supports; one should not assume every backend has the same performance or semantics.

### Providing Unified Access via Templates and Repositories

Spring Data KeyValue supports two primary styles:

- **Template** fits when application code needs direct control over individual operations. `KeyValueTemplate` implements `KeyValueOperations` and works through a `KeyValueAdapter`.
- **Repository** fits when you want to describe data operations using an interface. Spring Data generates the repository implementation and can parse method names to create property-based queries.

Both styles build on the same mapping and adapter infrastructure. Choosing between a template and a repository is primarily a decision about how to organize data access code.

## Core Components and How They Work Together

```mermaid
flowchart TD
    A[Application / Business Service] --> B[Repository or KeyValueOperations]
    B --> C[KeyValueTemplate]
    C --> D[Mapping Context]
    C --> E[KeyValueAdapter]
    E --> F[In-Memory Map Structure]
    E --> G[Adapter for Another Key-Value Structure]
```

Each component has a distinct responsibility:

| Component | Responsibility |
| --- | --- |
| Entity | Represents business domain data; has an identifier property and may declare a keyspace. |
| Mapping context | Provides metadata about entities and properties so the access layer knows how to map data. |
| `KeyValueAdapter` | Hides the concrete storage API and executes operations on keyspaces, keys, and values. |
| `KeyValueTemplate` | Provides a high-level data manipulation API through `KeyValueOperations`. |
| Repository | Provides a domain-oriented API such as `save`, `findById`, `delete`, and query methods. |
| Query engine | Interprets query conditions and sorting according to the capabilities of the configured adapter. |

Reading an entity by ID typically flows as follows: the application calls a repository or template; the access layer determines the entity type and keyspace; the mapping context provides metadata; the adapter looks up the key in the storage structure and returns the value; Spring Data converts the result into an entity for the application to use.

Writing flows in the opposite direction: Spring Data receives the entity, determines its identifier and keyspace, and then instructs the adapter to store the value at the corresponding location. Details of ID generation, updates, and query handling may depend on mapping, configuration, and the adapter.

## Working with KeyValueTemplate

`KeyValueTemplate` is a direct choice when you want to work with data without declaring a repository interface. The following example illustrates configuring a template using a `Map`-based adapter:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
class KeyValueConfiguration {

    @Bean
    KeyValueOperations mapKeyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Once injected, the template can be used to work with entities:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class CustomerStore {

    private final KeyValueOperations keyValues;

    CustomerStore(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    Customer save(Customer customer) {
        return keyValues.insert(customer.getId(), customer);
    }

    Customer find(String id) {
        return keyValues.findById(id, Customer.class).orElse(null);
    }

    void delete(String id) {
        keyValues.delete(id, Customer.class);
    }
}
```

The example assumes `Customer` has a `getId()` getter and that the ID has already been assigned before saving. `findById` returns an `Optional`, so in a real application it is better to preserve that return type or translate a missing result into an appropriate domain outcome rather than always returning `null`.

Templates are useful when you need to combine multiple operations in a service, use dynamic queries, or leverage specific access APIs. In return, the service must explicitly define its business methods and handle results.

## Working with Repositories

Repositories reduce repetitive access code through interface declarations. With Map Repositories, you can enable configuration with `@EnableMapRepositories` and define a repository for the entity:

```java
import java.util.List;
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {

    List<Customer> findByEmail(String email);
}
```

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
class RepositoryConfiguration {
}
```

Spring Data generates implementations for the inherited CRUD operations. The `findByEmail` method is an example of a query derived from a method name: the `findBy` part indicates a lookup operation, and `Email` specifies the property to match.

Repositories help the business-layer API express intent clearly, such as `customerRepository.findByEmail(email)`. However, querying and sorting capabilities depend on the query creator, query engine, and adapter. The fact that a method can be parsed into a query does not mean every backend executes it with the same cost or optimization capabilities.

## Querying and Sorting

Lookup by key is normally the natural operation of a key–value model. Querying by properties of the value requires an additional mechanism. Spring Data KeyValue uses a query engine to evaluate conditions; the default Map adapter can use Spring Expression Language (SpEL) to evaluate queries and sorting.

Example of querying directly with a template:

```java
import org.springframework.data.domain.Sort;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query =
        new KeyValueQuery<>("email == 'linh@example.com'");

Iterable<Customer> customers = keyValues.find(query, Customer.class);

Iterable<Customer> ordered =
        keyValues.findAll(Sort.by("displayName"), Customer.class);
```

With SpEL, properties being queried or sorted must have appropriate accessors, typically getters and setters as required by the mapping mechanism.

As data grows, you need to check how the query engine executes conditions. Filtering over values in a `Map` may have to scan many elements; it does not automatically become an indexed query as in a dedicated database management system. If an application requires complex queries or large volumes, evaluate the native querying capabilities of the backend and adapter.

## Map Adapter and In-Memory Data Limitations

`MapKeyValueAdapter` is the adapter for `Map` structures. The base configuration uses `ConcurrentHashMap` as the backing store; another `Map` type or a suitable store can also be specified. This is a convenient way to learn the model, test repository logic, and run scenarios that do not require a separate storage service.

However, data in a `Map` resides in process memory. When the application stops or restarts, data is normally lost unless the application proactively loads and persists it to another durable store. Using `ConcurrentHashMap` gives operations on the map structure certain concurrency properties; it does not by itself provide durability, multi-operation transactions, backups, or synchronization across multiple application instances.

| Need | In-Memory Map Adapter | Considerations |
| --- | --- | --- |
| Demos and learning APIs | Suitable | Easy to configure with minimal infrastructure dependencies. |
| Testing data access logic | Can be suitable | Must clarify how test data is initialized and cleaned up. |
| In-process cache or temporary data | Can be suitable | Must manually design size limits, expiration, and restart behavior. |
| Business data that must survive restarts | Insufficient if only using an in-memory Map | Requires a durable backend and a corresponding adapter. |
| Multiple instances needing shared data | Not satisfied when each instance holds its own Map | Requires a shared data store with an appropriate consistency mechanism. |

Do not choose the Map adapter for critical data simply because the repository API looks like a real database. Repositories standardize how operations are called; they do not change the storage characteristics of the adapter.

## When Should You Use Spring Data KeyValue?

Spring Data KeyValue fits when a problem can be naturally modeled as keyspace groups and values accessed by identifier. It is useful when you want to use the Spring Data programming model for key–value structures, reduce repetitive CRUD code, or need a custom adapter to integrate a storage structure.

Some scenarios worth considering:

- Small lookup datasets with simple structures that are frequently fetched by ID.
- Temporary state or data supporting a processing flow within a single process.
- Prototypes that need to experiment with entities, keyspaces, templates, and repositories before integrating a real backend.
- Systems with a custom key–value structure that want to wrap it in an adapter to share the Spring Data model.

Consider other solutions or evaluate the backend more carefully when the business logic requires multi-entity joins, rich relational queries, complex transactions, data recovery, replication, or distributed consistency. Spring Data KeyValue does not turn a `Map` structure into a relational database or a distributed storage system.

## Distinguishing Easily Confused Concepts

| Concept | Role | What Not to Confuse It With |
| --- | --- | --- |
| Spring Data KeyValue | Infrastructure and abstraction for key–value data access | Not a standalone database server. |
| `KeyValueTemplate` | Template-level data manipulation API | Not the component that decides whether or where data is persisted durably. |
| `KeyValueAdapter` | Bridge to a concrete storage structure | Does not guarantee that all adapters share the same features. |
| `MapKeyValueAdapter` | Adapter backed by a `Map` structure | Not a durable data store by default. |
| KeyValue Repository | Repository abstraction on top of key–value infrastructure | Not equivalent to a JPA repository or SQL join capabilities. |

In particular, distinguish the abstraction from the backend. `KeyValueTemplate` and repositories let the application work through a structured API; the adapter determines where data is actually stored and which operations are supported. Therefore, when swapping adapters, re-evaluate querying, performance, concurrency, lifecycle, and data durability.

## Conclusion

Spring Data KeyValue addresses the need to standardize how key–value data is mapped and accessed in Spring applications. Entities describe values, keyspaces group data, IDs identify individual elements, templates provide direct operations, repositories provide domain-oriented APIs, and adapters connect to the actual storage structure.

The value of the abstraction lies in code organization and an extension point for adapters. Characteristics such as durability, querying, performance, and concurrency remain determined by the backend. When starting with the Map adapter, treat it as a useful tool for learning, experimentation, and temporary in-memory data; before using it for real business workloads, clearly determine whether the data must survive restarts and whether it needs to be shared across multiple instances.

## References

- [Spring Data KeyValue Reference — KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [Spring Data KeyValue Reference — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue Reference — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
