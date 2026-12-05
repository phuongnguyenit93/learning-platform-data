# Suitable Use Cases and Limitations of In-Memory Storage

In the **SPRING_DATA_KEY_VALUE** module, Spring Data KeyValue provides a way to work with data under the key–value model through entities, keyspaces, `KeyValueTemplate`, and repositories. When combined with a `Map`-backed adapter, an application can store and retrieve objects directly in the memory of the Java process.

This approach is useful when data is small, short-lived, and can be recreated after the application starts. It suits testing, demonstrations, temporary data, and certain state that serves only a single process. However, using Spring Data KeyValue does not automatically turn an in-memory `Map` into a durable database. Long-term persistence, querying, synchronization, and concurrency handling depend on the chosen adapter and storage system.

## 1. Understanding the Exact Scope of In-Memory Storage

With the key-value model, the application associates a value with a key inside a keyspace. A keyspace partitions data into groups, such as `drafts`, `temporary-sessions`, or `feature-flags`. The entity describes the object structure; the identifier field determines the key used to look up the object. `KeyValueTemplate` provides template-level operations, while repositories provide Spring Data-style access.

When using the Map adapter, data resides in the application's data structures. Its organization can be visualized as follows:

```text
Java process
└── Map-backed KeyValueAdapter
    ├── keyspace "drafts"
    │   ├── "draft-101" -> Draft
    │   └── "draft-102" -> Draft
    └── keyspace "temporary-sessions"
        └── "session-abc" -> TemporarySession
```

This data is tied to the lifecycle of the process and the adapter holding the Map. When the process terminates, that memory region is gone. If the application restarts and creates a new Map adapter, previous data does not automatically reappear.

For example, an entity can declare its own keyspace and an identifier field:

```java
@KeySpace("drafts")
public class Draft {

    @Id
    private String id;

    private String content;
    private Instant updatedAt;

    // Constructors, getters, and setters
}

public interface DraftRepository
        extends KeyValueRepository<Draft, String> {
}
```

With the corresponding Map repository configuration, the repository can perform save, find, and delete operations by identifier. If you need to operate directly at the template level, you can instantiate `KeyValueTemplate` with a `MapKeyValueAdapter`:

```java
KeyValueOperations operations =
        new KeyValueTemplate(new MapKeyValueAdapter());
```

These examples illustrate how the API is used. Exact repository configuration, package imports, and query capabilities must match the Spring Data version in use.

## 2. Suitable Use Cases

### Learning, Demonstrations, and Testing

The Map adapter is convenient when you want to focus on learning the Spring Data KeyValue programming model without installing or operating a separate storage server. It can be used to demonstrate entities, identifiers, keyspaces, repositories, and `KeyValueTemplate`.

In testing, data can be created from fixtures before each test and cleared when the test ends. This enables testing repositories or simple business flows in an isolated environment. Be careful to recreate or clear the adapter between tests if they share the same Spring context; otherwise, data from an earlier test may affect subsequent tests.

### Temporary Data That Can Be Recreated

In-memory storage suits data that only needs to exist during a single run and causes no significant harm if lost, for example:

- Intermediate computation results in a short-lived job.
- Temporary drafts during an internal working session, where users accept losing drafts if the application restarts.
- Temporary processing state of a single process.
- Sample data or test configuration reloaded from another source on startup.

The crucial condition is that the application must have a way to recreate the data, or the business domain must tolerate its disappearance. If users expect to resume their work after a server restart, that data is no longer temporary data suitable for the Map adapter.

### Fast Lookups Within a Single Process

When the dataset is small and the application only needs key-based access, an in-heap Map can serve well with minimal operational components. For instance, an experimental process might hold a mapping table from status codes to descriptions to support local logic.

Do not assume that every query is fast simply because data lives in RAM. Key-based lookup and property-based querying differ in how they execute. Filtering, sorting, or searching across many records may have to scan entries, depending on the adapter and query mechanism. Benchmark on realistic data sizes and query patterns.

### Local State That Does Not Need Sharing

If the application runs a single instance and state is meaningful only inside that instance, in-memory storage can be a simple choice. For example, a command-line tool or demo application can hold state for the current run without sharing it with other processes.

For web applications with multiple instances, each instance typically has its own memory space. When the next request is routed to another instance, that instance does not automatically see the first instance's Map. Therefore, state that must be shared across instances must live in a shared storage system.

## 3. Limitations to Evaluate

### No Data Durability Across Restarts

The Map adapter stores data in process memory. Data can be lost when the application stops, the process crashes, a container is replaced, or the server restarts. The repository mechanism does not automatically create data files, backups, or recovery logs.

Do not use this storage approach as the source of truth for orders, payments, customer profiles, audit history, or data that users rightfully expect to be retained. Such data requires a data store with appropriate durability, backup policies, and tested recovery procedures.

### Bounded Memory

Data held in the heap consumes application memory alongside objects, collections, and runtime overhead. As record counts or sizes grow, heap usage can spike, garbage collection pauses can lengthen, and the process can eventually run out of memory.

A simple Map also does not inherently provide capacity limits, eviction policies for old entries, or expiration times. If you need a cache with size bounds, TTL, eviction, hit/miss metrics, or cache management integration, choose a dedicated caching solution and configure those policies explicitly.

### No Data Sharing Across Processes

Each Java process has its own heap. Two instances running the same application with separate Map adapters will have two separate datasets. Scaling replicas up, performing rolling updates, or routing requests across instances can expose state discrepancies.

A local Map also provides no cross-machine synchronization, replication, or automatic recovery when an instance is replaced. If shared state is required, use a centralized backend or a storage service accessed jointly by all instances.

### Querying and Indexing Depend on the Adapter

Spring Data KeyValue provides an abstraction for working with key-value stores, but it does not guarantee every adapter has the same querying capabilities. A Map can support direct lookup by key, whereas querying across multiple properties, sorting, pagination, or complex filtering may require scanning entries or additional mechanisms.

Do not assume secondary indexes, query optimization, multi-property unique constraints, or analytical querying like in a database management system. Verify the capabilities of the concrete adapter and evaluate query complexity before choosing it for large datasets.

### Limited Scope of Concurrency and Transactions

Multiple threads accessing the same Map does not mean an entire business workflow executes atomically. A single operation may have concurrency guarantees depending on the Map type, yet a read–check–write sequence can still suffer race conditions if not coordinated.

Do not assume `@Transactional` will provide full rollback, isolation, or cross-record consistency for every KeyValueAdapter. Transactional guarantees depend on the configured backend and transaction manager. With the Map adapter, evaluate synchronization and atomicity for each business flow yourself; do not use it in place of transactional mechanisms required for critical business logic.

### Operations, Backup, and Security

Because data does not sit in an independent store, database backup and restore tools cannot automatically protect an in-heap Map. Observing capacity, lifetimes, item counts, and eviction behavior must also be designed separately if the application has operational requirements.

Sensitive data in the heap can still appear in heap dumps or be accessed if the process is compromised. Storing data in memory is no substitute for access control, sensitive-data minimization, proper encryption, and secrets management.

## 4. Comparison by Application Requirements

| Requirement | In-Memory Map Adapter | Direction When Exceeding Limits |
|---|---|---|
| API demos, learning Spring Data KeyValue | Suitable | Keep the Map adapter to minimize operational components |
| Fixtures for isolated tests | Suitable | Recreate or clean up data between tests |
| Temporary, disposable, recreatable data | Suitable if small in volume | Set lifecycle and capacity bounds |
| Cache with TTL, eviction, and metrics | Only suitable if you implement all policies manually | Use a dedicated cache such as Caffeine or Redis depending on scope |
| Data that must survive restarts | Unsuitable | Choose a backend with appropriate durability and backups |
| State shared across multiple instances | Unsuitable | Use a shared data store or service |
| Complex queries, multiple indexes, reporting | Usually unsuitable | Choose a database supporting the required query patterns |
| Strict business transactions and consistency | Should not be assumed to be satisfied | Choose a backend with appropriate transactional guarantees |

The choices in the last column are directional references. For example, Redis can store data in memory and offers persistence options, yet actual durability depends on configuration and real-world operations. Match requirements against the concrete guarantees of the backend rather than relying solely on a technology name.

## 5. How to Decide Before Choosing the Map Adapter

Before using the Map adapter for a business flow, answer these questions:

1. **Is data allowed to be lost?** If losing data after a restart corrupts business state or affects users, a durable store is required.
2. **Who needs to see the data?** If multiple instances, servers, or services must share it, a local Map will not suffice.
3. **How large can the data grow?** Estimate record counts, object sizes, growth rates, and heap budget; define limits before deployment.
4. **What kinds of queries are needed?** Distinguish key-based lookups from property filtering, sorting, pagination, and multi-condition queries.
5. **What concurrency guarantees are needed?** Determine whether multiple threads update the same key or whether multi-step flows must be atomic, then check the adapter's capabilities.
6. **What lifecycle policies are needed?** If data requires TTL, eviction, backup, restore, or auditing, choose a solution that supports and verifies those policies.

For example, a demo app managing drafts within a single run can use the Map adapter: the data is small, there is only one instance, and users accept recreating drafts. By contrast, a login session service running multiple replicas needs shared state storage; if sessions must continue across redeployments, that store must also meet the corresponding durability requirements.

## 6. Selection Conclusion

In-memory storage using the Map adapter is a compact choice for learning, testing, demos, and recreatable temporary data within a single process. It lets you practice Spring Data KeyValue's entity, keyspace, `KeyValueTemplate`, and repository model without operating a separate data store.

When data must survive restarts, be shared across multiple instances, grow beyond comfortable heap bounds, require rich queries, or demand strict transactions, switch to a backend that meets those requirements. Spring Data KeyValue lets the application work through a unified access model; ultimate storage quality remains determined by the adapter and backend.
