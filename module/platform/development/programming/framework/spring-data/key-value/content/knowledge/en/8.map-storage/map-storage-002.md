# ConcurrentHashMap as the Default Storage Structure

In the **SPRING_DATA_KEY_VALUE** module, Spring Data KeyValue provides a data-access model through entities, keyspaces, `KeyValueTemplate`, and repositories. When using the Map-backed adapter, data is kept in the memory of the Java process. `ConcurrentHashMap` is the concurrent Map structure used as the default choice for Map storage, enabling multiple threads to read and update mappings without locking the entire Map on every operation.

The key point is that `ConcurrentHashMap` provides thread safety for operations on the mapping structure itself. That alone does not make an entire business workflow, mutable entities, multi-record operations, or the data lifecycle safe and durable. When using the Map adapter, you need to understand the exact scope of guarantees offered by the Map structure and what the application must still manage on its own.

## 1. Why Is a Thread-Safe Map Structure Needed?

`HashMap` is a regular Map structure and is not designed to be modified concurrently by multiple threads without synchronization. In a Spring application, multiple requests can be processed concurrently on different threads. If multiple threads read and write to a shared Map simultaneously, unsynchronized access can lead to race conditions and inconsistent state.

`ConcurrentHashMap` is designed for concurrent access. It allows multiple threads to perform read and update operations on the same data structure with internal synchronization mechanisms, reducing the need to lock the entire Map for every operation.

For example, two requests can concurrently save two customers with different IDs:

```java
customerRepository.save(new Customer("cus-1001", "Lan"));
customerRepository.save(new Customer("cus-1002", "Minh"));
```

If the two operations write to distinct keys, the concurrent Map structure allows parallel processing by design. The application does not have to place a `synchronized` block around the entire Map just to protect basic Map operations.

## 2. ConcurrentHashMap in the Map-Backed Adapter

In Spring Data Map, `MapKeyValueAdapter` provides a Map-based storage adapter. When creating the adapter with the default configuration, a concurrent structure based on `ConcurrentHashMap` is used to hold the keyspace and data mappings. The logical organization can be visualized as follows:

```text
MapKeyValueAdapter
└── ConcurrentHashMap
    ├── keyspace "customers"
    │   └── ConcurrentHashMap
    │       ├── "cus-1001" -> Customer
    │       └── "cus-1002" -> Customer
    └── keyspace "products"
        └── ConcurrentHashMap
            ├── "prd-001" -> Product
            └── "prd-002" -> Product
```

This illustrates the relationship between keyspaces and ID–entity pairs. Internal structural details may vary across Spring Data Map versions; when relying on a specific implementation detail, check the source/API of the version in use.

Initializing the adapter and template can be done as follows:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueTemplate keyValueTemplate() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Repositories can be registered to use this template:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.app.repository",
    keyValueTemplateRef = "keyValueTemplate"
)
public class MapRepositoryConfiguration {
}
```

In a Spring Boot application, these configurations should be placed within component-scanned packages or imported explicitly. The exact repository configuration and API must match the Spring Data Map version in use.

## 3. Relationship Between Keyspace, ID, and ConcurrentHashMap

A keyspace divides data into logical groups. An ID is the key that locates an entity within that group. When the adapter uses a Map, the keyspace and ID pair determines the logical location of a value:

```text
Keyspace: customers
  ID: cus-1001 -> Customer("cus-1001", "Lan")

Keyspace: products
  ID: cus-1001 -> Product("cus-1001", "Keyboard")
```

Two keyspaces can contain the same ID string because they are separate groups. Within the same keyspace, an ID must identify one record. Saving another value with the same keyspace and ID may replace the existing value according to the adapter's semantics.

Example entity and repository:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;
import org.springframework.data.keyvalue.repository.KeyValueRepository;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

The repository operates through Spring Data; the adapter is responsible for executing operations on the Map. Using `ConcurrentHashMap` at the storage layer does not change ID selection rules or the meaning of a keyspace.

## 4. Concurrency Guarantees of ConcurrentHashMap

`ConcurrentHashMap` supports multiple threads operating on the same Map concurrently. Individual read and update operations are designed to be safe under concurrent execution. Notable characteristics include:

- Multiple threads can read simultaneously without locking the entire Map.
- Update operations on a single key are coordinated to avoid corrupting the mapping structure.
- Operations such as `putIfAbsent`, `replace`, `remove(key, value)`, and `compute` provide atomic semantics at the scope of the corresponding mapping.
- Reads have memory visibility guarantees consistent with completed updates under the `ConcurrentHashMap` contract.
- Iterators and views such as `keySet()` or `values()` are weakly consistent: they may observe some concurrent modifications and are not an immutable snapshot of the entire Map.

Example with a plain Java Map:

```java
Map<String, Integer> counters = new ConcurrentHashMap<>();

counters.putIfAbsent("processed", 0);
counters.compute("processed", (key, current) -> current + 1);
```

`compute` performs a value update for a key as an atomic Map operation. However, this does not mean a Spring Data KeyValue repository automatically exposes every `compute` operation or executes every business workflow atomically. Rely only on the APIs actually exposed by the adapter/template.

## 5. Map Safety Does Not Equal Entity Safety

`ConcurrentHashMap` protects the mapping structure, but does not automatically make the stored objects thread-safe. If the Map holds references to a mutable entity, multiple threads may obtain or modify the exact same object.

For example:

```java
Customer customer = customerRepository.findById("cus-1001")
        .orElseThrow();

// Another thread might also be reading or updating this object.
customer.setName("New name");
```

Mutating a field of `customer` is not a Map update operation. Nor is it automatically protected by the Map's concurrency mechanisms. If multiple threads mutate the same object, lost updates or partially observed state may occur.

Ways to reduce risk:

1. Prefer immutable entities or avoid modifying objects directly after reading them.
2. Create a copy/new object when updating and save it back through the repository under clear rules.
3. If multiple operations update the same entity concurrently, apply synchronization or coordination at the business layer.
4. Do not share a mutable object across multiple threads without a strategy to protect its state.

Saving an entity again after updating ensures the adapter receives a new write operation, yet control mechanisms are still needed if multiple writers update the same ID concurrently. You should not assume the last write always produces the right business outcome.

## 6. ConcurrentHashMap Does Not Provide Multi-Key Transactions

An atomic operation on a single key does not form a transaction across multiple keys or multiple keyspaces. Consider transferring a product from warehouse A to warehouse B:

1. Read the quantity at warehouse A.
2. Check whether sufficient quantity is available.
3. Decrease the quantity at warehouse A.
4. Increase the quantity at warehouse B.

If two requests run concurrently, each individual Map operation may be thread-safe, yet the overall sequence can still suffer from a race condition. Both requests may read the same stale quantity and both decide to ship stock.

Similarly, `@Transactional` does not automatically turn operations on the Map adapter into transactions with rollback and isolation like a relational database management system. Transactional guarantees depend on the configured backend and transaction manager. With the Map adapter, design synchronization at the business scope yourself or use a backend with appropriate transaction support when multi-record consistency is required.

Do not use `ConcurrentHashMap` as a substitute for distributed locking, optimistic locking, or a transaction coordinator. It synchronizes only within the scope of a Map structure residing in a single process.

## 7. Limitations of ConcurrentHashMap

### Does Not Accept Null

`ConcurrentHashMap` does not allow `null` keys or `null` values. Therefore, the application must ensure that stored IDs and entities have valid non-null values. With Spring Data, validate IDs before calling save, find, or delete operations; do not use `null` to represent an absent Map entry.

### No Element Ordering Guarantees

Do not rely on the iteration order of `keySet`, `values`, or `entrySet` to represent business ordering. If ordering is required, use queries or sort at an appropriate layer after retrieving the data, while evaluating the cost.

### Inconsistent Snapshots Under Concurrent Updates

`ConcurrentHashMap` iterators are weakly consistent. When one thread iterates over the Map while another adds or removes elements, the traversal result is not an atomic point-in-time snapshot. Counts, aggregations, or full data exports need their own consistency strategy if exact point-in-time accuracy is required.

### Does Not Replace Query Indexes

`ConcurrentHashMap` is optimized for key-based operations. It does not automatically build secondary indexes for entity attributes. Searching by property, filtering by multiple conditions, pagination, or sorting may require scanning data and depends on the adapter's query capabilities.

### Limited by Heap and Process Lifecycle

Stored entries and objects consume heap memory. As record counts or object sizes grow, memory consumption rises and can cause garbage collection pressure or `OutOfMemoryError`. Data is also lost when the process terminates unless a separate persistence mechanism is present.

## 8. Comparison with Other Map Choices

| Structure | Characteristics | When to Consider |
|---|---|---|
| `HashMap` | Fast and simple for single-threaded access; not safe for concurrent modification by multiple threads | Data is strictly local, unshared, or externally synchronized |
| `Collections.synchronizedMap(...)` | Wraps a Map with synchronization; operations are serialized on the wrapper's lock | Need a simple Map with a coarser synchronization model |
| `ConcurrentHashMap` | Supports concurrent access with internal coordination, suitable for multiple threads | Shared Map storage within a single process |
| Out-of-process backend | Can support cross-instance sharing, persistence, transactions, or querying depending on the product | Critical data, multi-instance scaling, or durability requirements |

No single structure fits all scenarios. The choice must be based on concurrency level, query patterns, capacity, durability, and data-sharing scope.

## 9. Example of Testing Concurrent Access

With a plain Java Map, you can verify that multiple threads updating the same counter use an atomic operation:

```java
Map<String, Long> counts = new ConcurrentHashMap<>();
counts.put("requests", 0L);

Runnable increment = () ->
        counts.compute("requests", (key, current) -> current + 1L);

// Run increment from multiple threads in the test.
// After all threads finish, verify the total update count.
```

For repositories, tests should focus on actual adapter behaviors:

1. Multiple threads saving entities with different IDs in the same keyspace.
2. Multiple threads updating the same ID and verifying the expected outcome rules.
3. Reading data while concurrent writes and deletes occur.
4. Verifying that no `null` IDs or `null` entities are placed into the Map.
5. Separately testing multi-step workflows that require synchronization or transactions.

Example of saving multiple entities with different IDs:

```java
ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    List<CompletableFuture<Void>> tasks = IntStream.range(0, 100)
            .mapToObj(index -> CompletableFuture.runAsync(() ->
                    customerRepository.save(
                            new Customer("cus-" + index, "Customer " + index)
                    ), executor))
            .toList();

    CompletableFuture.allOf(tasks.toArray(CompletableFuture[]::new)).join();
} finally {
    executor.shutdown();
}
```

This example illustrates generating concurrent write load. In real tests, wait for the executor to finish, verify the count, and read back each ID, while configuring the test repository to use an isolated adapter for that test.

## 10. When Should You Use the Default Map Adapter?

The Map adapter with `ConcurrentHashMap` is suitable when:

- Learning and demonstrating the Spring Data KeyValue API without installing a separate storage server.
- Testing repositories or small business flows within a single process.
- Storing temporary data that can be rebuilt after application startup.
- Multiple threads access the Map within the same process and need thread-safe basic Map operations.

You should not choose the Map adapter as your primary source of truth when:

- Data must survive restarts or process crashes.
- Multiple instances must read and write the same state.
- Business logic requires multi-record transactions or strict contention control.
- Data is large and requires capacity limits, TTL, eviction, or rich query indexes.
- Backups, restores, auditing, and operational tooling of an independent data store are required.

## 11. Checklist When Using ConcurrentHashMap

| Question | What to Verify |
|---|---|
| Do multiple threads share the adapter? | If yes, keep the default concurrent structure or choose an adapter with equivalent guarantees |
| Can IDs or values be null? | Validate before operating because `ConcurrentHashMap` rejects nulls |
| Do multiple threads mutate the same entity? | Define protection mechanisms for mutable objects and update rules |
| Does the business logic update multiple keys? | Design proper synchronization/transactions; do not rely on single-entry atomicity |
| Are consistent snapshots or stable ordering needed? | Use appropriate data capture and sorting mechanisms |
| Must data be shared across multiple instances? | Choose an out-of-process backend |
| Must data survive restarts? | Choose a backend with appropriate persistence and backup support |
| How large can the dataset grow? | Estimate heap usage and set operational limits |

`ConcurrentHashMap` provides a solid foundation for default Map storage when accessed concurrently within a single process. It protects the mapping structure and key-based operations, while the application remains responsible for entity consistency, multi-step business workflows, memory limits, and data durability. Choose the Map adapter for temporary data or environments needing simplicity; when requirements exceed a single process, migrate to a backend that meets the required storage guarantees.
