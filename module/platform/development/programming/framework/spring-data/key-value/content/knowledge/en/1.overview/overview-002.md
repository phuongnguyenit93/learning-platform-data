# Where KeyValue Fits in the Spring Data Ecosystem

Spring Data is a collection of modules that help Spring applications work with many types of data stores using approaches tailored to each storage model. Spring Data KeyValue is the module for the **key–value** model: an object is placed in a *keyspace* and identified by a *key* (or ID). This module provides mapping, template, repository, and adapter infrastructure so applications can operate on data following that model.

In the `SPRING_DATA_KEY_VALUE` module, you learn how to model entities, organize keyspaces, use `KeyValueTemplate` and repositories, store data with the Map adapter, extend adapters, and manage data lifecycle. Therefore, it is important to place KeyValue accurately within the Spring Data ecosystem before diving into individual APIs: it is a data access infrastructure layer for the key–value model, not a standalone database server.

## 1. What Problem Does Spring Data Solve?

Applications often have to work with multiple kinds of storage systems. Business data may reside in relational databases, JSON documents, key–value stores, graph databases, or search services. Each store type has its own structure and querying mechanism. If every business layer called each vendor's API directly, application code would become tightly coupled to the storage technology.

Spring Data introduces a consistent programming model across parts that can be shared, such as repository abstractions, object mapping, type conversion, and Spring integration. On top of that foundation, each Spring Data module adds ways of working tailored to the type of data store it supports.

For example:

- Spring Data JPA and Spring Data JDBC work with relational data, though they have different mapping models and persistence management approaches.
- Spring Data MongoDB works with documents and MongoDB query constructs.
- Spring Data Redis provides APIs for interacting with Redis, including templates and repositories for objects mapped to Redis structures.
- Spring Data KeyValue provides a general access model for data organized by keyspace and key.

These modules belong to the same Spring Data ecosystem, but that does not mean all modules share one storage model or can be swapped directly for one another. When choosing a module, start from how data is organized and what operations the application needs to perform.

## 2. Where Does KeyValue Sit in the Spring Data Architecture?

The main layers can be visualized as follows:

```mermaid
flowchart TB
    APP[Spring Boot Application]
    REPO[Application Repository]
    TEMPLATE[KeyValueOperations / KeyValueTemplate]
    MAPPING[Mapping Context and Object Conversion]
    QUERY[QueryEngine]
    ADAPTER[KeyValueAdapter]
    MAP[MapKeyValueAdapter]
    STORE[In-Memory Map or KeySpaceStore]
    CUSTOM[Adapter for Another Data Store]
    BACKEND[Concrete Data Store]

    APP --> REPO
    APP --> TEMPLATE
    REPO --> TEMPLATE
    TEMPLATE --> MAPPING
    TEMPLATE --> QUERY
    TEMPLATE --> ADAPTER
    ADAPTER --> MAP
    ADAPTER --> CUSTOM
    MAP --> STORE
    CUSTOM --> BACKEND
```

Each layer has its own responsibility:

| Component | Role |
| --- | --- |
| Application and domain objects | Describe business data, such as `Session`, `FeatureFlag`, or `ShoppingCart`. |
| Repository | Provides an object-oriented interface for operations such as saving, finding, listing, and deleting entities. |
| `KeyValueOperations` / `KeyValueTemplate` | Template API for executing key–value operations directly. `KeyValueTemplate` implements `KeyValueOperations`. |
| Mapping context and converters | Determine entity metadata, ID, keyspace, and how to convert data when an adapter requires a specific representation. |
| `QueryEngine` | Interprets and executes queries according to the capabilities provided by the adapter. |
| `KeyValueAdapter` | Boundary between the KeyValue API and a concrete storage mechanism. |
| Adapter and backend | Perform reads, writes, deletes, and related operations on a Map, Redis, or custom store. |

Repositories reduce the business layer's dependency on detailed storage operations. `KeyValueTemplate` is suitable when you need to call more specific operations or when you do not want to create a repository for every need. Both rely on the KeyValue infrastructure and ultimately pass through an adapter.

The key point is that `KeyValueAdapter` creates an extension boundary. Everything above it works with keyspaces, IDs, and entities; everything below it decides where data is actually held and how it is accessed. Querying capabilities, performance, concurrency safety, and durability still depend on the adapter and backend.

## 3. Keyspace, Key, and Value Form the Data Model

In the KeyValue model, data is typically understood through three components:

- **Keyspace** is a namespace used to group entries of the same type or purpose. It can be thought of as a logical namespace or container.
- **Key** is the unique identifier of an entry within a keyspace. In Spring Data, the entity's ID property usually serves this role.
- **Value** is the data stored under that key. With repositories, the value is usually a domain object.

For example, a login session management application might organize data as follows:

| Keyspace | Key | Value |
| --- | --- | --- |
| `sessions` | `session-42` | `{ userId: "user-7", expiresAt: "2026-11-28T22:00:00Z" }` |
| `sessions` | `session-43` | `{ userId: "user-9", expiresAt: "2026-11-28T23:00:00Z" }` |
| `feature-flags` | `checkout-v2` | `{ enabled: true }` |

`session-42` only needs to be unique within the `sessions` keyspace; the same string can appear in another keyspace without conflict. The keyspace separates identifier namespaces, while the key identifies a specific entry.

Spring Data KeyValue supports declaring a keyspace for an entity with `@KeySpace`. The ID can be marked with Spring Data Commons' `@Id` annotation:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;
    private Instant expiresAt;

    // Constructors, getters, and setters are omitted.
}
```

In this example, `@KeySpace("sessions")` binds the `Session` entity to the `sessions` keyspace; `id` identifies each session. The keyspace annotation can accept a static value or a value expression when the storage area needs to be resolved dynamically by context. If not declared explicitly, the mapping context's keyspace resolution mechanism determines the name based on the entity type's metadata.

This model suits key-based lookups. It does not automatically provide foreign-key relationships, joins, or integrity constraints like a relational model. If the domain requires those capabilities, consider a Spring Data module tailored to the appropriate data store type.

## 4. Repository and Template Are Two Ways to Access the Same Infrastructure

A repository represents data operations through an interface. With Map repositories, Spring Data KeyValue can generate an implementation from the repository interface and supports queries derived from method names:

```java
import java.util.List;

import org.springframework.data.repository.CrudRepository;

public interface SessionRepository extends CrudRepository<Session, String> {

    List<Session> findByUserId(String userId);
}
```

Enable Map repositories in Spring configuration:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories
public class KeyValueConfiguration {
}
```

Place the configuration and repository in scanned packages. When the application starts, Spring Data registers the repository and wires it to `KeyValueTemplate` and the default Map adapter. This example illustrates how a repository hides Map operations from the service:

```java
@Service
public class SessionService {

    private final SessionRepository sessions;

    public SessionService(SessionRepository sessions) {
        this.sessions = sessions;
    }

    public Session findRequired(String id) {
        return sessions.findById(id)
                .orElseThrow(() -> new IllegalArgumentException("Session not found: " + id));
    }
}
```

When you need to call the template API directly, you can declare a `KeyValueOperations` bean using `KeyValueTemplate` and an adapter:

```java
@Bean
KeyValueOperations keyValueOperations() {
    KeyValueAdapter adapter = new MapKeyValueAdapter();
    return new KeyValueTemplate(adapter);
}
```

`KeyValueTemplate` is the class that coordinates operations; the adapter handles storage. The example above uses `MapKeyValueAdapter`, the default adapter backed by `ConcurrentHashMap`. In a real application, use either repository configuration or template beans according to the integration approach the application chooses, avoiding registering two configurations that both create beans for the same role.

Repositories are suitable when you want services to depend on a stable domain contract that is easy to replace and test. Templates are suitable when you need fine-grained control over operations, execute dynamic queries, or integrate a specialized storage workflow. Choosing a repository or a template does not change the underlying keyspace–key model.

## 5. Relationship Between Spring Data KeyValue and Other Storage Modules

Spring Data KeyValue is a distinct module in the Spring Data ecosystem. It is neither a generic name for all NoSQL databases, nor does it mean that all NoSQL modules are implemented on top of KeyValue.

| Module or Component | Primary Model | Position Relative to KeyValue |
| --- | --- | --- |
| Spring Data Commons | Shared abstractions and infrastructure such as repositories, metadata, and conversion | Provides the common foundation used by Spring Data modules. |
| Spring Data KeyValue | Entities organized by keyspace and key | Provides template, repository infrastructure, and adapters for the key–value model. |
| Spring Data Redis | Redis data structures and commands | Includes KeyValue integration for entity repositories via `RedisKeyValueAdapter` and `RedisKeyValueTemplate`; also provides Redis-specific APIs such as `RedisTemplate`. |
| Spring Data JPA / JDBC | Tables, rows, columns, and relationships in relational databases | Has its own mapping and querying mechanisms; not a KeyValue adapter. |
| Spring Data MongoDB | Documents and collections | Has its own mapping, repository, and query APIs for MongoDB. |

Spring Data Redis is a useful example for seeing the role of an adapter. `RedisKeyValueAdapter` implements `KeyValueAdapter` and maps entities into Redis Hashes; the keyspace and ID are combined to form the Redis identifier. `RedisKeyValueTemplate` is a Redis-specific variant extending `KeyValueTemplate`. However, direct Redis operations or storing simple values may fit `RedisTemplate` better; KeyValue repositories should not be treated as an API covering every capability of Redis.

Consequently, when an application needs an external key-value store, select the module that integrates with that store and verify whether the adapter actually supports the required model and operations. You cannot simply swap `MapKeyValueAdapter` for an arbitrary adapter class and assume you will get the exact same features, performance, or semantics.

## 6. What Is the Map Adapter For and Where Are Its Limits?

The Map adapter makes it easy to practice the KeyValue model without launching a database server. `MapKeyValueAdapter` provides an implementation of `KeyValueAdapter`; by default, it uses `ConcurrentHashMap` as the backing data structure. Each keyspace is represented as a Map region where keys map to values.

The Map adapter is useful in cases such as:

- Learning how entities, keyspaces, and IDs are mapped to the key–value model.
- Building small examples or prototypes without installing an external storage service.
- Testing repositories and services when data can live in the test process's memory.
- Experimenting with the query engine or `KeySpaceStore` structure before connecting another backend.

The biggest limitation is data durability. The default Map resides in the Java process's memory. When the application stops or restarts, data in the Map is not recovered from disk. Each application instance has its own memory space, so multiple instances do not automatically share the same dataset. `ConcurrentHashMap` supports concurrent access at the Map structure level, but that does not create distributed transactions, data replicas, backups, or crash recovery.

Because Spring Data KeyValue separates the abstraction from the backend, storage can be extended. For instance, `KeySpaceStore` allows providing a Map structure per keyspace; the Map repositories documentation illustrates connecting a `KeySpaceStore` to a backend such as MapDB. Another adapter can implement `KeyValueAdapter` to work directly with a different data store. Regardless of the choice, actual durability comes from the backend and how it is configured, not from the KeyValue name.

When you need data shared across multiple instances, persisted across restarts, TTL, replication, or recovery mechanisms, choose a backend that supports those requirements and configure them explicitly. For example, Redis has its own persistence and replication options; using Redis does not automatically guarantee data is always durably written. You must evaluate Redis configuration, expiration policies, eviction, and the application's recovery requirements.

## 7. Choosing KeyValue or Another Spring Data Module?

Start from how the application reads and writes data:

| Need | Selection Direction |
| --- | --- |
| Looking up entities primarily by ID in a keyspace, needing a general repository/template abstraction | Spring Data KeyValue with an appropriate adapter. |
| Temporary data that only needs to exist during a single process lifecycle or lab exercise | Map adapter. |
| Needing a shared networked key-value store, TTL, or Redis data structures | Spring Data Redis; choose repositories, `RedisTemplate`, or the API that fits the operations. |
| Needing joins, relational constraints, and SQL queries | Spring Data JPA or Spring Data JDBC depending on the persistence model. |
| Document-structured data and document-based queries | Spring Data MongoDB. |

Before deciding, answer the following questions:

1. Is data accessed primarily by key, or does it require queries across multiple relationships and complex conditions?
2. Does data need to survive process restarts?
3. Do multiple instances need to see the same data?
4. Does the backend support querying, sorting, TTL, atomic operations, and transactions as required by the business domain?
5. Does the application need a general repository API or a vendor-specific API?

If the answers indicate that the data consists primarily of independent entries identified by key, the KeyValue model is worth considering. If the system requires relational queries or deep database-specific semantics, prefer the module designed for that database.

## 8. Key Takeaways

- Spring Data KeyValue provides data access infrastructure following the keyspace–key–value model.
- Spring Data Commons provides many foundational abstractions; KeyValue adds a storage model and adapters for key–value data.
- Repositories and `KeyValueTemplate` are two ways to access the same infrastructure; the adapter decides how data is stored and queried.
- `MapKeyValueAdapter` is a convenient choice for learning and testing, though data resides only in process memory by default.
- Spring Data Redis has its own KeyValue adapter while still providing Redis-specific APIs. Capabilities and durability depend on the backend and its configuration.
- Choosing KeyValue should be based on the application's access patterns, query requirements, data sharing, and data lifecycle.

## References

- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
- [Spring Data KeyValue — `EnableMapRepositories`](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Redis — `RedisKeyValueAdapter`](https://docs.spring.io/spring-data/redis/reference/api/java/org/springframework/data/redis/core/RedisKeyValueAdapter.html)
