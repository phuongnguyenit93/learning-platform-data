# Alternative Map Choices and Adapter Initialization Requirements

## Context

Spring Data KeyValue provides `MapKeyValueAdapter` to store entities in in-memory `Map` structures. This adapter is a convenient choice for learning the key–value model, prototyping repositories, or building a temporary data region within a single process. The Map structure can be changed to satisfy ordering, concurrent access, or key-characteristic requirements.

The `SPRING_DATA_KEY_VALUE` module focuses on entities, keyspaces, `KeyValueTemplate`, repositories, queries, adapter extensions, and data lifecycle. This lesson explains how to choose an appropriate Map implementation and the conditions that must be met when initializing `MapKeyValueAdapter` with a custom store.

The key point is that the Map only determines how data is held in memory. Choosing a concurrent or ordered Map does not turn the adapter into a durable database, nor does it provide multi-operation transactions or query indexes.

## 1. The Data Structure Managed by the Map Adapter

Conceptually, the adapter organizes values by keyspace and then locates each value by key:

```text
Store
└── Keyspace -> Map<Key, Value>
    ├── customers
    │   ├── customer-42 -> Customer(...)
    │   └── customer-43 -> Customer(...)
    └── orders
        └── order-9001 -> PurchaseOrder(...)
```

A general store structure can be represented by the Java type:

```java
Map<String, Map<Object, Object>> store;
```

The outer Map links each keyspace name to an inner key/value Map. The inner Map holds the IDs and stored objects. The concrete implementation chosen for each Map affects lookup behavior, iteration order, and concurrent access.

In the default configuration, `MapKeyValueAdapter` uses a concurrent Map structure (`ConcurrentHashMap`) as its backing store. When a different structure is needed, an appropriate store can be passed into the adapter constructor. Constructor signatures and nested-Map creation details should be checked against the Spring Data KeyValue version used by the project.

## 2. Criteria for Choosing a Map

No single `Map` implementation is optimal for every case. Start from the application's requirements:

- Do multiple threads read and write concurrently, or is there only a single thread operating?
- Is insertion order or sorted key order required during iteration?
- Do keys have natural ordering, or is a `Comparator` needed?
- Is `null` support needed, and is `null` actually valid for IDs/values?
- Is the store used in tests, demos, or a process serving concurrent requests?
- Is special behavior needed, such as identity-based key comparison or automatically discarding keys when no references remain?

The table below summarizes several common Java implementations:

| Map implementation | Characteristics | When to consider | Main limitations |
| --- | --- | --- | --- |
| `ConcurrentHashMap` | Supports concurrent access; disallows `null` keys/values | Reasonable default choice for multiple reader/writer threads | Does not guarantee atomicity for a workflow of multiple separate operations; does not preserve iteration order |
| `HashMap` | Hash-based lookup; no ordering guarantee; allows one `null` key and multiple `null` values | Demos or controlled single-threaded processing | Not safe when multiple threads modify it concurrently without synchronization |
| `LinkedHashMap` | Preserves iteration order by insertion order or access order depending on constructor | When stable iteration order is needed for a specific Map | Not safe for concurrent access without synchronization |
| `TreeMap` | Maintains keys in natural sorted order or by `Comparator` | When keys need to be traversed in sorted order | Keys must be comparable; operations typically cost \(O(\log n)\) |
| `ConcurrentSkipListMap` | Ordered Map that supports concurrent access | When both key ordering and multi-threaded access are needed | Usually higher overhead and memory usage than hash-based Maps; keys must be comparable |
| `IdentityHashMap` | Compares keys using `==` instead of `equals()` | Special cases requiring identity semantics | Unsuitable for normal IDs such as `String`, because two `String` objects with the same content can be treated as two different keys |
| `WeakHashMap` | Keys are held via weak references and may be removed after garbage collection | Specialized caches whose lifecycle depends on references | Data can disappear during GC; unsuitable as a business data store |

For entity IDs, standard behavior should rely on `equals()` and `hashCode()`. Therefore, `HashMap` or `ConcurrentHashMap` is usually more suitable than `IdentityHashMap`. `WeakHashMap` is also unsuitable when the application must guarantee that a record remains present until explicitly deleted.

## 3. Using the Default Configuration

If there are no special requirements, you can use the default constructor of `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        return new KeyValueTemplate(new MapKeyValueAdapter());
    }
}
```

Here, the adapter creates and manages the default backing store. `KeyValueTemplate` exposes the data-manipulation API via `KeyValueOperations`. Services can inject `KeyValueOperations` to call `insert`, `findById`, `find`, `update`, or `delete` as needed.

The default configuration is a good starting point because you do not have to manage Map structures manually. Use this approach unless you have a specific reason to change the implementation.

## 4. Passing a Custom Map Store

When you need to choose the outer Map managing keyspaces, you can create a store matching the type accepted by `MapKeyValueAdapter`'s constructor and pass it to the adapter.

Example using `HashMap` as the store:

```java
import java.util.HashMap;
import java.util.Map;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        Map<String, Map<Object, Object>> store = new HashMap<>();
        MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
        return new KeyValueTemplate(adapter);
    }
}
```

The store must be mutable because the adapter needs to add keyspace Maps and insert/remove values. Do not pass an immutable Map such as `Map.of(...)` or `Collections.emptyMap()` as a writable backing store. Immutable structures are only suitable as read-only input data, not as a store that the adapter must update.

`HashMap` does not support safe concurrent modification by multiple threads. Choose it only when the application ensures single-threaded access or wraps all operations with appropriate synchronization. In a web application, multiple requests can be processed concurrently, so do not replace `ConcurrentHashMap` with `HashMap` merely for a shorter configuration.

## 5. Choosing LinkedHashMap or TreeMap

If iteration order is needed, consider `LinkedHashMap` or `TreeMap`. Example of creating the outer store with `LinkedHashMap`:

```java
Map<String, Map<Object, Object>> store = new LinkedHashMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueOperations operations = new KeyValueTemplate(adapter);
```

Note: the outer store here manages the order of keyspaces. The order of records within each keyspace depends on the inner Map created or received by the adapter. Therefore, using `LinkedHashMap` for the outer store does not automatically guarantee that `findAll()` returns entities in insertion order. If record ordering is needed, verify how the adapter creates inner Maps and use a sorting mechanism supported by the API.

With `TreeMap`, keys are sorted in natural order or by a `Comparator`:

```java
Map<String, Map<Object, Object>> store = new TreeMap<>();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

This example sorts keyspace names in the outer Map. If you want to sort IDs within each keyspace, you must control the corresponding inner Map and ensure the ID type is comparable. A `TreeMap` using natural ordering cannot handle keys that do not implement `Comparable`; if a `Comparator` is used, it must be consistent with how the application identifies and compares keys.

Do not rely on internal Map ordering as a substitute for `Sort` in queries. When the query API supports sorting, pass an explicit sort specification and verify the adapter's behavior.

## 6. Initializing a Store with Seed Data

Some demo or test applications need to preload initial data. You can create an inner Map for a keyspace and place it into the store before creating the adapter:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    KeyValueOperations keyValueOperations() {
        Map<Object, Object> customers = new ConcurrentHashMap<>();
        customers.put("customer-42",
                new Customer("customer-42", "An Nguyen", "an@example.com"));

        Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
        store.put("customers", customers);

        return new KeyValueTemplate(new MapKeyValueAdapter(store));
    }
}
```

The example assumes the `Customer` entity declares `@KeySpace("customers")` and has a matching constructor. The keyspace in the Map must match the name resolved by mapping metadata. If the entity does not declare `@KeySpace`, use the default keyspace produced by the resolver instead of guessing a name from the package.

Initial data loading should be idempotent. If every initialization overwrites existing records, the application may lose state modified at runtime. With an in-memory store, each application context creation can produce a fresh data region; decide clearly whether sample data should be reloaded on every startup or only under a specific profile/test.

## 7. Requirements for a Map Passed to the Adapter

When passing a custom store, ensure the following conditions are met:

1. **Matching structural type:** the store must be compatible with the Map type required by the adapter constructor, typically a Map from keyspace to a key/value Map.
2. **Writable:** the adapter needs to add keyspaces, insert values, update, and delete; an immutable Map will fail on writes.
3. **Keyspace matches metadata:** keyspace names in the store must match the resolver result or `@KeySpace` value.
4. **Valid keys:** keys must match the type and values of the entity's ID. Avoid `null` because many concurrent Maps reject null keys and null IDs do not suit entity identification.
5. **Correctly typed values:** values within each keyspace should be the corresponding entities; avoid mixing incompatible object types in the same namespace.
6. **Appropriate synchronization:** choose a Map based on the number of accessing threads and protect multi-step workflows when necessary.
7. **Clear lifecycle:** the store must be created before templates/repositories use it and shared properly among beans that need the same data.

Do not swap the backing store after the adapter is already active without a migration and synchronization plan. If one bean holds a reference to the old store while another uses the new store, the application may end up with two independent data regions.

## 8. Sharing the Same Store Across Components

If a service uses `KeyValueTemplate` and another component uses a separate adapter, the two components see the same data only if they actually share the same store and keyspace rules. Calling `new MapKeyValueAdapter()` twice typically creates two adapters with two separate data regions.

You can register the adapter and template as separate beans to make the lifecycle explicit:

```java
@Configuration
public class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueOperations(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

In this example, the template receives the exact registered adapter bean. If you need to integrate Map repositories, check how `@EnableMapRepositories` creates and resolves the adapter in the version in use. Do not assume that simply declaring an extra `MapKeyValueAdapter` bean causes repositories to use that same bean automatically. Configure the repository infrastructure using the mechanism supported by your Spring Data version, or choose a unified access style.

## 9. Concurrency Does Not Mean Transactions

`ConcurrentHashMap` allows multiple threads to execute individual operations safely according to its contract. That does not make a multi-step sequence of operations an atomic transaction.

For example, a flow that checks whether a key does not exist before inserting a value can be executed concurrently by two threads:

```java
if (!operations.contains("customer-42", Customer.class)) {
    operations.insert("customer-42", customer);
}
```

Between the check step and the insert step, another thread can modify the same key. This is a race condition. If uniqueness or conditional updates must be guaranteed, use an atomic operation supported by the adapter or synchronize the workflow at the application layer. Do not treat two separate API calls as one transaction.

In addition, the Map adapter keeps data in the process's memory. If a value is a mutable object, multiple pieces of code may hold references to that same object. `ConcurrentHashMap` protects the Map structure, not the internal fields of an entity against concurrent mutation by multiple threads. Apply ownership rules, immutable values, or proper synchronization to stored objects.

## 10. Limitations Not Solved by Changing the Map

Switching from `HashMap` to `ConcurrentHashMap`, `TreeMap`, or `LinkedHashMap` does not add the following capabilities:

- **Data durability:** data is still lost when the process stops unless an external persistence mechanism exists.
- **Multi-instance sharing:** each process has its own Map unless the store is shared via another mechanism.
- **Multi-entity transactions:** Maps do not automatically provide rollback or a transaction manager across multiple operations.
- **Query indexes:** searching by property may require scanning values; Map keys only support direct key lookup.
- **Backup and recovery:** a backing Map on the heap does not automatically create durable snapshots.
- **Capacity limits and TTL:** capacity, time-to-live, and data eviction must be managed manually if required by the business logic.

When these requirements become mandatory, choose a backend with the corresponding features or build a custom adapter. Changing the Map implementation only alters the behavior of the local data structure.

## 11. Quick Selection Guide

| Scenario | Recommended Choice | Reason |
| --- | --- | --- |
| Demo app or service handling multiple requests | Default `ConcurrentHashMap` | Supports concurrent operations without manual store management. |
| Single-threaded test wanting a simple structure | Custom `HashMap` | Easy to create and inspect; requires test isolation and no concurrent access. |
| Need insertion order for a specific Map | `LinkedHashMap` | Preserves iteration order per that Map's policy; must clarify outer Map vs. per-keyspace Map. |
| Need natural key sorting | `TreeMap` | Maintains key order; keys must be comparable. |
| Need sorting and concurrent access | `ConcurrentSkipListMap` | Combines ordering and concurrency support; consider overhead. |
| Want keys to disappear on garbage collection | Do not use as a business store | `WeakHashMap` can automatically drop entries. |

If you have no specific requirements, keep the default configuration. Only change the Map after clearly defining the desired behavior and the customization scope permitted by the adapter.

## 12. Checklist Before Initializing the Adapter

- [ ] Concurrency, ordering, and key-comparison requirements have been identified.
- [ ] The passed-in Map has the exact generic type required by the constructor.
- [ ] The store and required inner Maps are mutable.
- [ ] Keyspaces match `@KeySpace` or the default resolver.
- [ ] IDs are non-null and consistently typed.
- [ ] Seed data loading is idempotent and runs only in appropriate environments.
- [ ] Beans that need to share data receive the same adapter/store.
- [ ] Limitations regarding persistence, transactions, indexing, and multiple instances are understood.

## Conclusion

`MapKeyValueAdapter` enables using Map structures as a backing store for Spring Data KeyValue. The default configuration based on `ConcurrentHashMap` fits many learning scenarios and single-process applications. When another Map is needed, choose according to actual characteristics: `HashMap` for controlled single-threaded cases, `LinkedHashMap` for iteration order, `TreeMap` for ordered keys, and concurrent Maps when concurrent access occurs.

A custom store must have the type required by the adapter, be writable, use keyspaces matching metadata, and be initialized before data operations begin. If multiple beans must see the same data, they must share the same adapter/store. A Map's concurrency capabilities do not create transactions, durability, or indexes; those requirements must be addressed at the backend and application architecture layers.
