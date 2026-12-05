# Thread Safety of Map vs. Thread Safety of Stored Objects

## Background

Spring Data KeyValue can use an in-memory Map as storage for entities. In a Spring Boot application, multiple requests are often handled concurrently across multiple threads. Therefore, it is necessary to clearly understand two distinct issues: whether the Map structure is safe when multiple threads read/write simultaneously, and whether the objects stored as values are safe when accessed concurrently by multiple threads.

A thread-safe Map protects operations on the key/value mapping structure according to the implementation's contract. That does not automatically make the objects stored inside thread-safe. If the value is a mutable object, two threads can still obtain the same reference and modify its fields or internal collections, causing a race condition.

The `SPRING_DATA_KEY_VALUE` module covers entities, keyspaces, `KeyValueTemplate`, repositories, and Map adapters. This lesson distinguishes container thread safety from value thread safety, analyzes the limits of `ConcurrentHashMap`, the risks of using custom Maps, and how to organize concurrent updates.

## 1. Two Layers of Thread Safety to Consider

When storing an entity, there are at least two layers of state:

1. **Container:** The Map that manages the relationship between keyspace, key, and value. It must ensure multiple threads can insert, read, replace, or delete entries without corrupting the Map structure.
2. **Value:** The object referenced by the entry. It must ensure the object's fields and sub-structures are not concurrently read/written in a way that causes race conditions.

For example, a `customers` keyspace has key `customer-42` pointing to a `Customer` object:

```text
Map / keyspace "customers"
└── "customer-42" ───────────────┐
                                 v
                           Customer object
                           ├── email
                           ├── active
                           └── tags: List<String>
```

The Map may be safe when thread A replaces entry `customer-42`, but that does not mean thread B can safely call `customer.getTags().add(...)` concurrently on the same object.

| Layer | Question to answer | Example measures |
| --- | --- | --- |
| Map container | Is the key/value structure protected when multiple threads operate on it? | `ConcurrentHashMap`, synchronization, or a store with concurrency guarantees |
| Stored object | Can fields and collections inside the value be modified concurrently? | Immutable value, defensive copy, lock, or appropriate concurrent structure |
| Business workflow | Do multiple read/write operations need to be atomic as a single unit? | Backend atomic operation, transaction, or appropriately scoped lock |

These three layers are related but do not replace one another. Using `ConcurrentHashMap` only solves part of the problem.

## 2. MapKeyValueAdapter and the Underlying Map

`MapKeyValueAdapter` provides an adapter for Spring Data KeyValue to work with an in-memory Map. The adapter's default configuration uses a Map structure that supports concurrent access; configurations or constructors accepting a custom store can change the actual implementation.

Conceptually, the store organizes data by keyspace, with each keyspace containing key/value pairs:

```text
Store
└── "customers" -> Map
    ├── "customer-42" -> Customer
    └── "customer-43" -> Customer
```

If the store has an outer Map to hold keyspaces and inner Maps to hold entities, both levels must be considered. A thread-safe outer Map does not automatically make inner Maps thread-safe. For example, an outer `ConcurrentHashMap<String, Map<Object, Object>>` containing an inner `HashMap` can still fail if multiple threads modify the same keyspace simultaneously.

When using the default adapter, keep the configuration simple unless there is a reason to change it. When passing a custom store, check the implementation of every Map used by the adapter and ensure it satisfies the application's concurrency model.

## 3. What Does ConcurrentHashMap Protect?

`ConcurrentHashMap` is designed for concurrent access. Multiple threads can read and update mappings without locking the entire Map on the caller side for each normal operation.

Key characteristics:

- Operations such as `get`, `put`, `remove`, and `containsKey` are implemented to be safe when accessed concurrently by multiple threads.
- An operation updating a mapping at a key executes according to the Map's concurrency contract; threads do not observe a corrupted Map structure from normal updates.
- Writing a value into `ConcurrentHashMap` and subsequently reading that mapping through the Map establishes a visibility relationship according to the class's memory consistency guarantees for actions prior to placing the value.
- `ConcurrentHashMap` does not allow `null` keys or `null` values.
- Its iterators and views are weakly consistent; they may reflect some concurrent modifications and are not an immutable snapshot of the entire Map.
- The Map does not guarantee iteration order based on insertion order.

These guarantees apply to the mapping structure. They do not lock a mutable object placed as a value after `put` completes.

## 4. A Thread-Safe Map Does Not Make Values Thread-Safe

Suppose an entity has mutable state:

```java
import java.util.ArrayList;
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;
    private String email;
    private final List<String> tags = new ArrayList<>();

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public List<String> getTags() {
        return tags;
    }
}
```

Two threads may concurrently read the entity by key:

```java
Customer first = operations.findById("customer-42", Customer.class)
        .orElseThrow();

Customer second = operations.findById("customer-42", Customer.class)
        .orElseThrow();
```

If the adapter returns the same object instance held in the Map, `first` and `second` may reference the exact same object. In that case:

- Thread A calls `first.setEmail(...)`.
- Thread B concurrently calls `second.setEmail(...)`.
- Thread A adds a tag to `first.getTags()`.
- Thread B concurrently removes or iterates over `second.getTags()`.

Operations on fields and `ArrayList` are not automatically protected by `ConcurrentHashMap`. Lost updates, inconsistent reads, or `ConcurrentModificationException` when iterating over the collection concurrently with modifications can occur.

Furthermore, reading the same entity as a mutable reference means callers can modify the object even without calling `operations.update(...)`. Depending on the adapter, direct mutations on a stored object can change observable state without going through an explicit template write operation. This is why ownership and update rules for values must be defined.

## 5. Race Conditions When Reading and Modifying Objects

A common mistake is retrieving a mutable object from the store and updating it directly:

```java
public void addTag(String customerId, String tag) {
    Customer customer = operations.findById(customerId, Customer.class)
            .orElseThrow();

    customer.getTags().add(tag);
    operations.update(customer);
}
```

If two requests add a tag at the same time, both can obtain the same reference and mutate `ArrayList` concurrently. `ArrayList` does not support concurrent mutation. Even if switched to a thread-safe collection, business logic still needs to determine whether duplicate tags are allowed and how update ordering is handled.

Another issue is read-modify-write:

1. Thread A reads a balance of 100.
2. Thread B reads a balance of 100.
3. Thread A computes 110 and writes it.
4. Thread B computes 120 and writes it.

The final result can be 120 instead of 130. Each individual `put` may be safe on its own, but the read, compute, and write sequence is not an atomic operation.

## 6. HashMap and Custom Maps

Not every `Map` implementation is thread-safe:

| Implementation | Safe for concurrent multi-thread read/write? | Notes |
| --- | --- | --- |
| `ConcurrentHashMap` | Yes, for operations supported by the API | Does not protect mutable value state and does not turn multi-step sequences into transactions |
| `HashMap` | No | Requires external synchronization if concurrent writes occur |
| `LinkedHashMap` | No | Preserves iteration order but is not inherently thread-safe |
| `TreeMap` | No | Maintains key ordering; requires synchronization if concurrent access includes writes |
| `Collections.synchronizedMap(...)` | Individual operations are synchronized via the wrapper | Iterating over collections/views requires synchronizing on the wrapper itself per the JDK contract |
| `ConcurrentSkipListMap` | Yes | Supports concurrent access and maintains key ordering, but still does not protect mutable values |

Example of passing a `HashMap` as a custom store:

```java
import java.util.Map;
import java.util.HashMap;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

Map<String, Map<Object, Object>> store = new HashMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueOperations operations = new KeyValueTemplate(adapter);
```

This configuration does not provide thread safety on its own. If a web application handles multiple requests concurrently, multiple threads may write to the Map and inner Maps simultaneously. Using `HashMap` is only appropriate when access is confined to a single thread or when a synchronization mechanism properly covers all operations.

If using `Collections.synchronizedMap`, you must ensure all access goes through that wrapper. Retaining a reference to the underlying Map and accessing it directly bypasses the wrapper's synchronization. Additionally, wrapping the outer Map does not automatically synchronize inner Maps.

## 7. Immutable Values Reduce Risk

A safer design is storing immutable values. Instead of mutating fields of a stored object, create a new object containing the updated state and replace the mapping at the key.

Example using a Java record:

```java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public record Customer(
        @Id String id,
        String email,
        List<String> tags) {

    public Customer {
        tags = List.copyOf(tags);
    }

    public Customer withEmail(String newEmail) {
        return new Customer(id, newEmail, tags);
    }

    public Customer withTag(String tag) {
        List<String> updatedTags = new java.util.ArrayList<>(tags);
        updatedTags.add(tag);
        return new Customer(id, email, updatedTags);
    }
}
```

`List.copyOf` creates an unmodifiable list through the returned reference. `withEmail` and `withTag` create a new value instead of mutating the current object.

The service can write the new value:

```java
public Customer changeEmail(String id, String newEmail) {
    Customer current = operations.findById(id, Customer.class)
            .orElseThrow();

    Customer updated = current.withEmail(newEmail);
    return operations.update(id, updated);
}
```

Immutable values prevent callers from directly changing fields after the object is created. However, this approach alone does not solve lost updates if two threads read the same old version and sequentially write new objects. The later write can still overwrite the earlier thread's changes.

To be truly immutable, all nested objects must also be immutable or defensively copied. A record containing a mutable `List` without copying can still be modified from the outside.

## 8. Synchronizing the Update Workflow

If the application runs within a single JVM and needs to protect a read-modify-write workflow, locking can be applied at the service layer. A simple example using a shared monitor:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class CustomerService {

    private final KeyValueOperations operations;

    public CustomerService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public synchronized Customer changeEmail(String id, String email) {
        Customer current = operations.findById(id, Customer.class)
                .orElseThrow();

        Customer updated = current.withEmail(email);
        return operations.update(id, updated);
    }
}
```

The example uses `synchronized` on the method to illustrate covering both read and write with the same monitor of the service instance. It serializes all calls to this method on the same instance, even when updating different IDs.

This is only a measure within one JVM and on the same service instance. It does not coordinate across multiple application instances, processes, or servers. If the application runs multiple replicas, each instance has its own monitor and can still overwrite each other's data.

In larger systems, per-ID locking can be used to reduce contention between different customers. Managing the lifecycle of per-ID locks requires care to avoid memory leaks. With multiple instances, atomic primitives, optimistic locking, transactions, or backend-supported distributed locks are needed.

## 9. Atomic Operations and KeyValueTemplate Limitations

`ConcurrentHashMap` provides methods such as `compute`, `computeIfPresent`, and `merge` to update a mapping atomically at the single-key level. Plain Java example:

```java
ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();

counters.compute("customer-42", (key, current) ->
        current == null ? 1 : current + 1);
```

This snippet shows how to update a numeric value in a `ConcurrentMap`. However, `KeyValueOperations`/`KeyValueTemplate` does not provide a generic `compute` equivalent across all adapters. You cannot call `compute` through a repository and assume it updates atomically.

The remapping function passed to `compute` should be short and must not perform nested update operations on the same Map. Do not call external services or perform slow I/O inside this function because the key update operation is synchronized according to the Map's mechanism.

If business logic requires atomic updates for a key, you can:

- Extend the adapter to expose atomic operations according to the backing store's capabilities.
- Use the backend's native API if the backend supports compare-and-set or conditional updates.
- Use transactions/optimistic locking if the adapter and backend actually support them.
- Synchronize at the service layer when deployment scope is strictly a single JVM and that limitation is acceptable.

You should not access the internal Map by casting the adapter or holding an unpublished store reference just to call `compute`. Doing so creates a dependency on internal implementation details and can break Spring Data's abstraction.

## 10. Visibility and Safe Publication

Thread safety is not only about avoiding simultaneous writes; reading threads must also see the state published by writing threads.

With `ConcurrentHashMap`, placing a value and reading the corresponding mapping have memory consistency guarantees: actions by the writing thread prior to putting the object into the Map have a happens-before relationship with a successful read of that mapping in another thread. This supports safe publication of state initialized before the object is placed into the Map.

However, once the object has been placed into the Map, if thread A continues modifying mutable fields without synchronization/volatile or an appropriate coordination mechanism, thread B is not automatically guaranteed to see the latest changes. A thread-safe Map does not establish a happens-before relationship for every subsequent field mutation.

Immutable values significantly reduce this problem because state does not change after publication. When an update is needed, create a new object and replace the mapping through a Map operation with visibility guarantees. If multiple updates compete, atomic coordination is still required to avoid lost updates.

## 11. Nested Collections Inside Entities

An entity may contain a `List`, `Set`, or `Map` as a property. Those nested structures must be evaluated separately:

| Internal data type | Risk when shared across threads | Recommended approach |
| --- | --- | --- |
| `ArrayList` | Unsafe under concurrent modification | Immutable copy or synchronization |
| `HashSet` | Unsafe under concurrent add/remove | Immutable set or appropriate concurrent set |
| `HashMap` | Unsafe under concurrent writes | Immutable map or concurrent map |
| `ConcurrentHashMap` | Sub-map structure has concurrency guarantees | Still requires rules for mutable values and multi-step operations |
| `CopyOnWriteArrayList` | Suitable for read-heavy, write-rare workloads | Every write creates a copy; high overhead if writes are frequent |

Do not mechanically replace all collections with concurrent collections. Choose based on read/write ratio, size, ordering requirements, and business semantics. With multiple entities, sharing a mutable collection across entities also creates hard-to-control synchronization boundaries.

## 12. What ConcurrentHashMap Does Not Guarantee

| Expectation | Guaranteed by ConcurrentHashMap alone? | Explanation |
| --- | --- | --- |
| Map structure does not corrupt under concurrent multi-thread put/get | Yes | This is the goal of a concurrent map |
| Mutable entity is safe when modified concurrently by two threads | No | Entity fields and collections require their own mechanisms |
| Read-modify-write is an atomic operation | No | Individual calls being safe does not mean the sequence of operations is safe |
| Two keys are updated as a single transaction | No | Map does not provide multi-key transactions |
| Stable iteration order | No | ConcurrentHashMap does not guarantee iteration order |
| Data survives restarts | No | The Map resides in the process heap |
| Data is synchronized across multiple instances | No | Each process has its own memory space |
| Events or listeners execute exactly once | No | This is a delivery/application event concern, not a Map guarantee |

## 13. Testing Concurrent Access

Concurrency testing should focus on business invariants rather than merely confirming the program does not throw exceptions. For example, if multiple threads increment a counter, the final sum must equal the total number of increments when operations are properly protected.

With a plain `ConcurrentMap`, atomic updates with `compute` can be tested as follows:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;

class ConcurrentMapTest {

    @Test
    void computeKeepsAllIncrements() throws Exception {
        ConcurrentMap<String, Integer> counters = new ConcurrentHashMap<>();
        int workers = 8;
        int incrementsPerWorker = 1_000;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(workers);
        List<Future<?>> tasks = new ArrayList<>();

        for (int worker = 0; worker < workers; worker++) {
            tasks.add(executor.submit(() -> {
                ready.countDown();
                start.await();
                for (int i = 0; i < incrementsPerWorker; i++) {
                    counters.compute("total", (key, value) ->
                            value == null ? 1 : value + 1);
                }
                return null;
            }));
        }

        ready.await();
        start.countDown();
        executor.shutdown();
        assertThat(executor.awaitTermination(10, TimeUnit.SECONDS)).isTrue();
        for (Future<?> task : tasks) {
            task.get();
        }

        assertThat(counters.get("total"))
                .isEqualTo(workers * incrementsPerWorker);
    }
}
```

This is an illustrative test for `ConcurrentHashMap.compute`, not a test of `KeyValueTemplate` or `MapKeyValueAdapter`. When testing adapters, separate integration tests should be written for the actual behavior of the adapter and service. In real test suites, use `awaitTermination` with a timeout and handle errors from `Future` rather than waiting indefinitely.

Scenarios worth testing in an application:

- Multiple threads updating the same key simultaneously.
- Multiple threads updating different keys.
- One thread deleting while another thread writes the same key.
- Multiple threads modifying nested collections inside an entity.
- Two read-modify-write cycles starting from the same old version.
- Whether service locks protect only a single instance or the backend provides multi-instance coordination primitives.

## 14. Strategy Selection Guide

| Scenario | Appropriate approach |
| --- | --- |
| Multiple requests reading/writing the Map in a single process | Use the default concurrent Map or a store with concurrency guarantees |
| Mostly-read, rarely-changed entities | Prefer immutable values and replace the object on update |
| Entities with mutable collections | Defensive copy or synchronize collections according to clear rules |
| Multiple threads updating the same key | Atomic operations, per-key locks, or supported versioning/transactions |
| Custom store using HashMap | Use only with single-threaded control or synchronization covering all access |
| Application running multiple instances | Use a shared backend and appropriate atomic/transaction/lock mechanisms; JVM locks are insufficient |
| Durable data required | Choose a backend with persistence; changing the Map implementation does not solve durability |

Before implementing, determine who is allowed to modify values, whether objects are shared across multiple services, at what scope updates must be atomic, and whether the application runs on one or multiple instances.

## Conclusion

Thread safety of the Map and thread safety of stored objects are two separate concerns. `ConcurrentHashMap` protects operations on the key/value structure and supports visibility when publishing mappings, but it does not lock mutable fields or collections inside an entity. `HashMap`, `LinkedHashMap`, and `TreeMap` are not automatically safe under concurrent multi-thread writes; custom stores must be selected and synchronized across every Map layer used by the adapter.

Designing immutable values, defensive copying, and coordinating updates at the right scope help reduce race conditions. When atomic read-modify-write is required, you must use atomic primitives, transactions, versioning, or locks that the adapter/backend actually supports. Do not assume that a concurrent Map makes all repository operations, entity graphs, or business workflows thread-safe.

## References

- [Java SE — ConcurrentHashMap API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
- [Java SE — Map API](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/util/Map.html)
- [Java Concurrency — Memory Consistency Properties](https://docs.oracle.com/javase/8/docs/api/java/util/concurrent/package-summary.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
