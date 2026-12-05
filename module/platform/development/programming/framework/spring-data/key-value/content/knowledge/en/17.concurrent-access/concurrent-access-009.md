# Single-JVM Guarantee Scope vs. Multi-Process Limitations

Spring Data KeyValue can be used by multiple threads within a single application, but the concurrency safety level depends on the data structure used by `KeyValueAdapter`. `MapKeyValueAdapter()` defaults to `ConcurrentHashMap`; therefore, basic Map operations are designed for concurrent access by multiple threads within the same JVM. This guarantee does not turn a business operation sequence into a transaction and does not share data across multiple processes.

When an application runs multiple instances, each JVM has its own heap and Map store. When Instance A writes an entity into its Map, Instance B does not automatically see that entity. For multiple processes to work on the same dataset, a shared backend such as Redis or another database is required, relying on the concurrency semantics that backend actually provides.

## 1. Three Scopes to Distinguish

When evaluating concurrency for Spring Data KeyValue, separate three questions:

| Scope | Example | Guarantees to examine |
| --- | --- | --- |
| Multiple threads in one JVM | Two requests concurrently call a repository in one Spring Boot instance | Is the Map/store thread-safe; are individual operations atomic; can operation sequences interleave? |
| Multiple adapters sharing one store in one JVM | Two `MapKeyValueAdapter` instances receiving the same `KeySpaceStore` object | Are the store and each per-keyspace Map safe under concurrent access? |
| Multiple processes/JVMs | Two or more containers/replicas running the same application | Does data reside in a shared backend; which atomic operations, transactions, locks, and consistency does the backend support? |

Do not infer from a thread-safe collection that all repositories, queries, or business workflows are thread-safe in the same sense. Determine precisely which operations are protected and their scope.

## 2. The Default Map Adapter Uses `ConcurrentHashMap`

`MapKeyValueAdapter` is a Map-based `KeyValueAdapter` implementation. The default constructor creates an adapter using `ConcurrentHashMap` as the underlying storage Map type. Spring Data KeyValue documentation also notes that the data structure used by the adapter directly affects performance and multi-threaded behavior.

Example configuring Map repositories with the default Map type:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(mapType = ConcurrentHashMap.class)
public class MapRepositoryConfiguration {
}
```

`ConcurrentHashMap` is also the default value of the `mapType` attribute in Map repository configuration. Writing it explicitly as above clarifies that the application requires a Map supporting concurrent access.

With Spring Data KeyValue 4.x, `KeySpaceStore` is the abstraction managing Maps per keyspace. The `KeySpaceStore.create()` factory creates a new store and uses `ConcurrentHashMap` for each keyspace's Map:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;

@Configuration
public class KeySpaceStoreConfiguration {

    @Bean
    KeySpaceStore keySpaceStore() {
        return KeySpaceStore.create();
    }
}
```

When providing a `KeySpaceStore` yourself, you can pass it into `MapKeyValueAdapter`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.KeySpaceStore;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class MapAdapterConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter(KeySpaceStore keySpaceStore) {
        return new MapKeyValueAdapter(keySpaceStore);
    }
}
```

When manually configuring the adapter and template for repositories, point `@EnableMapRepositories` to the corresponding `KeyValueOperations` bean using `keyValueTemplateRef`. Do not create a separate store for repositories if the goal is for operations to share the same data region.

## 3. `KeySpaceStore` Must Also Be Thread-Safe

`KeySpaceStore` is the strategy for obtaining the Map corresponding to a keyspace. It represents a Map-of-Maps structure: a namespace pointing to a Map containing keys and values for that namespace.

`KeySpaceStore`'s Javadoc explicitly states that implementations must be thread-safe when used by multiple threads; this requirement applies to both the store and the Maps used as keyspaces. Therefore, ensuring only the inner Maps are safe is insufficient if the outer structure managing keyspaces is unsafe.

When creating a store manually, verify both layers:

- **Store managing keyspaces:** obtaining/creating a Map for a keyspace must be safe when multiple threads call it concurrently.
- **Per-keyspace Maps:** read, write, delete, and entry-iteration operations must suit the application's concurrency level.

If using `KeySpaceStore.create()`, keyspace Maps default to `ConcurrentHashMap`. If using `KeySpaceStore.of(mapType)` or passing an existing Map to `KeySpaceStore.of(store)`, the application itself must understand and take responsibility for the thread-safety characteristics of the supplied structure.

Two `MapKeyValueAdapter` instances in the same JVM can see the same data if initialized with the exact same `KeySpaceStore` object. This shares one store object in process memory; creating two separate `KeySpaceStore` instances creates two separate data regions. Manage the lifecycle of a shared store as a resource with a clear owner.

## 4. Individual Operations Supported by `ConcurrentHashMap`

`ConcurrentHashMap` lets multiple threads perform operations on the same Map without locking the entire Map for each access. Operations such as `get`, `put`, `remove`, and per-key update operations have concurrency semantics defined by the Java documentation.

Example:

```java
Map<String, Customer> customers = new ConcurrentHashMap<>();

customers.put("customer-101", customer);
Customer current = customers.get("customer-101");
customers.remove("customer-101");
```

A completed update for a key has a *happens-before* relationship with a subsequent read returning that key's updated value. This supports visibility across threads within the same JVM.

In the Map adapter, `put(id, entity, keyspace)` ultimately updates the keyspace's Map. When that Map is a `ConcurrentHashMap`, the key update executes on a concurrency-capable collection. If two threads write to the same key, the later write can replace the earlier value according to actual execution order. The Map does not automatically detect that as a business conflict requiring an error.

## 5. Per-Key Atomicity Does Not Mean Business Atomicity

A single Map operation may be atomic, yet a sequence consisting of reading, computing, and writing back can be interleaved by another thread.

Example of a counter stored in a Map:

```java
Map<String, Long> counters = new ConcurrentHashMap<>();

Long current = (Long) counters.get("requests");
long next = (current == null ? 0L : current) + 1;
counters.put("requests", next);
```

If two threads execute this snippet simultaneously when the current value is `10`, both may read `10`, both compute `11`, and both write `11`. The final result is `11` instead of `12`. Each `get()` and `put()` is safe at the Map level, yet the whole `get -> increment -> put` sequence is not atomic.

If the underlying Map is actually a `ConcurrentHashMap`, per-key atomic operations like `compute` can be used:

```java
counters.compute("requests", (key, value) ->
        value == null ? 1L : ((Long) value) + 1L);
```

`compute`'s remapping function executes atomically for that key per `ConcurrentHashMap`'s contract. Keep the function short and avoid invoking mutating operations on the same Map from within the function.

This example operates directly on a Map. `KeyValueTemplate` and `CrudRepository` do not automatically provide a generic `compute` API merely because the underlying adapter uses `ConcurrentHashMap`. If business logic requires atomic read-modify-write, you must use an atomic API provided by the adapter/backend, write a custom adapter extension, or coordinate operations with an appropriately scoped synchronization mechanism.

## 6. Updating the Same ID and Last-Writer-Wins Behavior

Suppose two requests read an entity with ID `customer-101`. Request A changes `status` to `ACTIVE`, and request B changes `displayName`. If both save objects constructed from the same stale state, the later write can replace the entire previous value. The earlier request's change can be lost if the later object does not include that change.

```text
Initial value: { status: PENDING, displayName: An }

Request A reads stale copy ── update status=ACTIVE ──── save A
Request B reads stale copy ── update displayName=An N. ─ save B

Result may be:
{ status: PENDING, displayName: An N. }
```

This is a lost update. `ConcurrentHashMap.put()` still updates the key safely, but has no knowledge that request B was based on a stale version. Spring Data Commons can use a `@Version` property in its new-entity detection strategy; that differs from atomic version checking on updates. Do not infer optimistic locking/CAS solely because an entity has `@Version` or the Map is concurrent. Check whether `KeyValueTemplate` and the specific adapter atomically compare the expected version before writing.

If lost updates must be detected, the backend must provide versioning/CAS or an appropriate locking mechanism. With the Map adapter, per-ID application locks within a single JVM can be used if all write paths follow the same mechanism; this does not protect across multiple instances. Another option is designing an atomic update operation at the adapter rather than reading the entity and writing back the entire object.

## 7. Map Iteration and Queries Are Not Snapshots

`ConcurrentHashMap` iterators are *weakly consistent*. They do not throw `ConcurrentModificationException` merely because the Map is concurrently updated, yet iteration results may reflect some changes occurring while the iterator runs. Iterators do not represent an immutable snapshot of the entire Map at a single point in time.

This impacts operations examining multiple entries:

- A query engine filtering entities while another thread adds or removes entries can observe changing state during iteration.
- `count()` or `size()` during concurrent updates can reflect transient state and should not be used as proof of an exact business-point total.
- `clear()` and aggregate operations do not necessarily present an all-or-nothing state to concurrent readers.
- Sorting a result set does not turn data collection into a transactional snapshot.

Therefore, a `find(query, type)` call does not automatically mean all entities were evaluated on a consistent snapshot unless the adapter/query engine guarantees it. When a report or pagination must reflect a single consistent state, an appropriate snapshot/transaction mechanism or data materialization is required.

## 8. Do Not Confuse Thread Safety with Transactions

Collection thread safety answers whether multiple threads can safely call collection operations. Transactions answer whether a group of operations executes as an indivisible unit with commit/rollback/isolation guarantees.

| Capability | Default Map adapter |
| --- | --- |
| Multiple threads reading/writing the Map | Supported at the `ConcurrentHashMap` level for operations specified in Java documentation. |
| Atomic single-key update via `compute` directly on Map | Yes, when the actual Map is `ConcurrentHashMap`. |
| Atomic multi-key or multi-keyspace updates as one unit | Not guaranteed by `ConcurrentHashMap`. |
| Rollback of a sequence of repository/template operations | Not automatically provided just by using the Map adapter. |
| Snapshot isolation across multiple queries | Not guaranteed by the default Map adapter. |
| Distributed locking across multiple JVMs | No. |
| Persistence after process termination | No. |

The `@Transactional` annotation also does not automatically turn a Map store into a transaction-aware resource. Only when a transaction manager exists and the adapter/backend participates in transactions under a specific contract can you rely on those transaction semantics. Do not infer rollback or isolation simply because a service has the annotation.

## 9. Across Multiple Processes, Each Map Is Isolated

An application with two instances typically has two separate JVMs:

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> A[Instance A / JVM A]
    LB --> B[Instance B / JVM B]
    A --> MA[MapKeyValueAdapter A]
    B --> MB[MapKeyValueAdapter B]
    MA --> SA[Map store A]
    MB --> SB[Map store B]
    SA -. No shared heap .- SB
```

If the first request hits A and saves `session-42`, a subsequent request routed to B will not find that entity in B's Map. Sticky sessions can keep a client returning to A, but do not replicate data to B and do not protect data when A restarts or is replaced.

Practical consequences:

- Each instance can return different counts.
- The same ID can point to two different values on two instances.
- Updates on A do not automatically appear on B.
- Scaling out can scatter temporary data across whichever instances handle requests.
- Restarting or rescheduling an instance wipes that instance's Map store.

Consequently, the Map adapter suits temporary per-process data, demos, or tests. It is not a shared backend for an application cluster.

## 10. Use a Shared Backend for Multiple Instances

If multiple processes must read and write the same dataset, switch to a backend shared over the network. For example, Spring Data Redis provides an adapter/repository integrating with Redis; instances connect to the same Redis deployment per configuration.

```mermaid
flowchart TB
    LB[Load Balancer]
    LB --> A[Instance A]
    LB --> B[Instance B]
    A --> RA[Redis adapter]
    B --> RB[Redis adapter]
    RA --> REDIS[(Shared Redis)]
    RB --> REDIS
```

A shared backend solves the per-JVM isolated Map problem, but does not automatically eliminate race conditions. Choose the right backend primitives:

- Use atomic commands for increments/decrements or per-key updates if supported by the backend.
- Use transactions/scripts/CAS when multiple steps or related keys are involved.
- Use distributed locks only when needed, understanding leases, timeouts, fencing tokens, and failure modes.
- Configure persistence, replication, and backups according to durability requirements.
- Verify consistency semantics and failover behavior of the deployment.

An adapter is only a bridge between the KeyValue API and the backend. Atomicity, transactions, locking, and consistency must be provided by the specific adapter/backend; the `KeyValueTemplate` abstraction does not add guarantees the underlying store lacks.

## 11. Providing a Custom Map Type or Custom Store

`MapKeyValueAdapter` allows choosing a different Map type via its constructor. `KeySpaceStore` also supports creating a store from a Map type or wrapping an existing store. This configuration is useful for controlling ordering, performance, or integrating another Map structure, but concurrency must be evaluated.

Example creating a store with `LinkedHashMap`:

```java
import java.util.LinkedHashMap;

KeySpaceStore store = KeySpaceStore.of(LinkedHashMap.class);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

`LinkedHashMap` preserves iteration order but is not thread-safe. If multiple threads access the store concurrently, do not use this configuration without proper synchronization. Replacing `ConcurrentHashMap` with an ordered Map does not preserve multi-threaded guarantees.

If passing a store built from existing Maps:

```java
Map<String, Map<Object, Object>> backingStore =
        new ConcurrentHashMap<>();
backingStore.put("customers", new ConcurrentHashMap<>());

KeySpaceStore store = KeySpaceStore.of(backingStore);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
```

Ensure both the outer Map and the Maps placed in each keyspace are suitable for concurrency. If inner Maps are created as `HashMap`, using `ConcurrentHashMap` for the outer Map does not make the inner Maps thread-safe.

## 12. What Are the Limits of In-JVM Synchronization?

`synchronized`, `ReentrantLock`, or a per-ID lock registry can coordinate operations within a single process. Example:

```java
private final ReentrantLock lock = new ReentrantLock();

public Customer updateCustomer(Customer customer) {
    lock.lock();
    try {
        return customerRepository.save(customer);
    } finally {
        lock.unlock();
    }
}
```

This example only serializes calls passing through the same service instance and the same lock object. If another service writes directly to the repository, or Instance B has its own lock, those operations are not locked by Instance A.

For per-key locks, manage the lock registry lifecycle to avoid retaining unused IDs indefinitely. Also avoid deadlocks when a business operation locks multiple IDs; enforce a consistent lock ordering and always release locks in `finally`.

In a multi-JVM system, local locks are not distributed locks. To coordinate across instances, use synchronization primitives in a shared backend or a locking service designed for distributed environments.

## 13. Testing Concurrency Within a Single JVM

Concurrency tests should use real multiple threads and synchronize their starting point to increase the likelihood of reproducing races. The example below tests `compute` on `ConcurrentHashMap`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.Test;

class ConcurrentMapTest {

    @Test
    void atomicComputeDoesNotLoseIncrements() throws Exception {
        Map<String, Long> counters = new ConcurrentHashMap<>();
        int workers = 8;
        int incrementsPerWorker = 1_000;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService executor = Executors.newFixedThreadPool(workers);

        try {
            for (int worker = 0; worker < workers; worker++) {
                executor.submit(() -> {
                    ready.countDown();
                    start.await();

                    for (int i = 0; i < incrementsPerWorker; i++) {
                        counters.compute("requests", (key, value) ->
                                value == null ? 1L : value + 1L);
                    }
                    return null;
                });
            }

            assertThat(ready.await(5, TimeUnit.SECONDS)).isTrue();
            start.countDown();
            executor.shutdown();
            assertThat(executor.awaitTermination(10, TimeUnit.SECONDS)).isTrue();
        } finally {
            executor.shutdownNow();
        }

        assertThat(counters.get("requests"))
                .isEqualTo((long) workers * incrementsPerWorker);
    }
}
```

This test verifies `ConcurrentHashMap.compute` semantics directly. It does not prove that `KeyValueTemplate` or a custom adapter has atomic read-modify-write operations. For repositories, write tests matching the API the adapter actually provides and test cases where two threads write the same ID, write different IDs, or concurrently edit the same business property.

## 14. Testing Multi-Process Limitations

An integration test running inside one JVM cannot prove that a Map store is shared across multiple JVMs. To validate deployment architecture:

1. Start two independent application processes/instances with the default Map adapter.
2. Send a write request for an entity to Instance A.
3. Send a read request for the same ID to Instance B.
4. Confirm B does not automatically see the entry in A's Map.
5. Switch both instances to a shared backend.
6. Repeat the test and confirm both access the data per the backend's semantics.

For a shared backend, add tests for multiple writers updating the same key, multiple writers creating different IDs, failover or connection loss, and retries after timeouts. Tests must verify the backend's actual atomic/transaction contract, not merely that two processes can connect to the same endpoint.

## 15. Choosing Structures Based on Deployment Requirements

| Requirement | Suitable choice |
| --- | --- |
| Single process, temporary data, multiple threads | Default Map adapter with `ConcurrentHashMap`. |
| Single JVM, per-key atomic operations needed | Use atomic Map operations if accessible and appropriate; if going through repositories/templates, extend the adapter/API when needed. |
| Multiple threads concurrently updating complex entities | Use versioning/CAS/locks within supported scope; avoid unprotected read-modify-write. |
| Multiple JVMs needing the same data | Shared backend such as Redis or an appropriate database. |
| Multi-key transactions or rollback needed | Choose a backend and adapter with transaction semantics meeting the requirements. |
| Data must survive restarts | Backend with persistence and backup/restore procedures. |
| Specific iteration order needed | Choose a Map/query engine with appropriate sorting while evaluating the Map type's thread safety. |

## 16. Concurrency Evaluation Checklist

- Determine whether the application runs in one JVM or multiple instances.
- Check whether `MapKeyValueAdapter` uses `ConcurrentHashMap` or a custom Map type.
- If using `KeySpaceStore`, ensure both the store and each keyspace's Map are thread-safe.
- Distinguish single-key atomicity from read-modify-write sequence atomicity.
- Define the policy when multiple threads write the same ID: last-writer-wins, reject, version check, or merge.
- Do not treat concurrent iterators, queries, or counts as exact snapshots.
- Do not infer transactions/rollback solely from `ConcurrentHashMap` or `@Transactional`.
- Do not use local locks to protect data across multiple JVMs.
- Choose a shared backend when multiple instances need to see the same data.
- Verify atomic operations, transactions, persistence, and consistency per the backend's contract.
- Write in-JVM concurrency tests and separate multi-process tests for distributed deployments.

`ConcurrentHashMap` enables the Map adapter to serve multiple threads in the same JVM at the collection and per-key operation level. Applications still need dedicated design for business operation sequences, concurrent updates, and queries over changing data. When running multiple processes, in-memory Maps do not create shared data; move to a shared backend and rely on that backend's actual concurrency guarantees.

## References

- [Spring Data KeyValue — Template API and Adapter Structure Impact on Multi-Threading](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — `KeySpaceStore` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/KeySpaceStore.html)
- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `EnableMapRepositories` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/repository/config/EnableMapRepositories.html)
- [Spring Data Commons — `@Version` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/annotation/Version.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` implementation](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
- [Java API — `ConcurrentHashMap` concurrency and memory consistency](https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/util/concurrent/ConcurrentHashMap.html)
