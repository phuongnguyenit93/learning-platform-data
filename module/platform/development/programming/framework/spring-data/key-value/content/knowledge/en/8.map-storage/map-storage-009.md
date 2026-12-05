# Releasing Data and Resources When Calling `destroy`

`destroy()` is the operation that ends the lifecycle of a storage adapter and cleans up the store managed by that adapter. With `MapKeyValueAdapter`, data is held in per-keyspace Map regions; when the adapter is destroyed, the corresponding Map store is cleared to release the entries and references it holds. This is an adapter/store-level operation that can affect all entities across every keyspace managed by the store.

Therefore, you must distinguish `destroy()` from deleting a single entity. `delete(id, keyspace)` targets one specific entry; `destroy()` ends the adapter lifecycle and cleans up the store. Call it when the application is actually shutting down or when the store owner intentionally terminates its lifecycle. Do not call `destroy()` as a routine business operation while the application is still serving requests.

## 1. What Does `destroy()` Handle?

A Map adapter holds data via a `KeySpaceStore`. The store organizes Maps by keyspace; the adapter uses them to read, write, and delete entities. When the application exits, unreferenced Map objects can be reclaimed by the garbage collector. Calling `destroy()` performs intentional cleanup according to the adapter's lifecycle contract.

Conceptual flow:

```mermaid
flowchart TB
    APP[Spring Application] --> TEMPLATE[KeyValueTemplate / Repository]
    TEMPLATE --> ADAPTER[MapKeyValueAdapter]
    ADAPTER --> STORE[KeySpaceStore]
    STORE --> KS1[Map: sessions]
    STORE --> KS2[Map: customers]
    STORE --> KS3[Map: feature-flags]
    SHUTDOWN[Application shutdown] --> DESTROY[adapter.destroy()]
    DESTROY --> CLEAN[Store cleanup]
    CLEAN --> RELEASE[Release entries and references]
```

With the default Map store, cleanup means clearing the in-memory contents managed by the store. Afterward, the adapter is no longer a place from which the application can continue reading old entries. If the application creates a new adapter/store, the new Map region starts in its initial state.

`destroy()` is not a backup mechanism or a flush-to-disk operation. If data needs to be preserved, back it up or migrate it to a durable backend before destroying. With a custom store holding files, database connections, or off-heap resources, exact resource release depends on the store and adapter implementation; do not assume clearing Maps automatically closes every external resource.

## 2. Distinguishing `delete`, `clear`, and `destroy`

Cleanup operations have different scopes:

| Operation | Scope | Purpose |
| --- | --- | --- |
| `delete(id, keyspace)` | One entry in one keyspace | Delete a single entity by identifier. |
| Delete all entries of a keyspace (if the store/adapter provides the corresponding operation) | One logical data region | Clean up data of one entity type. |
| `clear()` on a store supporting this operation | Contents of the store | Remove entries managed by the store, per the store's contract. |
| `destroy()` on the adapter | Lifecycle of the adapter and the store it owns/manages | Perform cleanup when the adapter is no longer in use. |

For example, if you only want to delete one login session, use a repository or template to delete by ID:

```java
sessionRepository.deleteById("session-42");
```

If you need to delete all data of one keyspace, use the keyspace deletion API supported by that specific adapter/store. Never call `destroy()` just to clean up one entity group, because destroy can affect every keyspace residing in the adapter's store.

For example, suppose one adapter is shared by repositories for `sessions`, `customers`, and `feature-flags`. Calling destroy when the session service finishes can wipe out the data of the other two groups as well. Ownership of the adapter must therefore be as broad as all repositories using it.

## 3. Lifecycle Management When the Adapter Is a Spring Bean

In a Spring application, the adapter should be created and managed by the `ApplicationContext`. When the context closes, Spring executes bean destruction callbacks according to the lifecycle contract supported by the bean, such as `DisposableBean.destroy()` or a destroy method declared on `@Bean`.

Example configuring the Map adapter as a bean:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

@Configuration
public class KeyValueConfiguration {

    @Bean
    MapKeyValueAdapter mapKeyValueAdapter() {
        return new MapKeyValueAdapter();
    }

    @Bean
    KeyValueOperations keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

In an actual configuration, confirm that `MapKeyValueAdapter` is managed by Spring under the lifecycle contract of the version in use. If the implementation does not participate in Spring's lifecycle automatically, declare an appropriate destroy method on the bean definition. There is no need to call `adapter.destroy()` manually inside individual services when the adapter is owned by the context.

When the application closes its context, beans using the adapter should finish their work before the adapter is destroyed. A sensible shutdown sequence is:

1. Stop accepting new requests and transition the application into shutdown state.
2. Wait for or cleanly cancel in-flight tasks using repositories/templates.
3. If data must be retained, export or back up data to another store before cleaning up the store.
4. Close `ApplicationContext` so Spring destroys beans according to the configured lifecycle.
5. Verify that resources owned by the adapter/store have been released.

The default Map store has no flush-to-disk step. Thus, the data export step is only needed when the application requires retaining contents; it is not an automatic part of `destroy()`.

## 4. When Creating the Adapter Manually, the Application Must Manage Its Lifecycle

If you instantiate the adapter with `new` outside a Spring context, the application itself is responsible for calling cleanup exactly once after ceasing to use the adapter:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;

public class StandaloneKeyValueExample {

    public static void main(String[] args) {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();
        KeyValueOperations keyValues = new KeyValueTemplate(adapter);

        try {
            // Perform operations with keyValues within the adapter ownership scope.
            // For example: insert, findById, or delete.
        } finally {
            adapter.destroy();
        }
    }
}
```

The `finally` block ensures cleanup is called whether the flow finishes normally or throws an exception. In the example, `keyValues` must not be used after the adapter has been destroyed.

Do not call `destroy()` twice from two different lifecycle managers. If Spring owns the adapter, let Spring invoke the callback. If a custom factory or container owns the adapter, that owner is responsible for cleanup. Single ownership avoids duplicate cleanup, operations on a closed store, and ambiguity over which component controls the resource.

## 5. What Happens to Data After Destroy?

With an in-memory Map store, destroy cleans up the entries in the managed store. References to entities held by the store are dropped; objects still referenced elsewhere in the application can continue to exist until those references are released.

This means:

- A Java variable still holding a reference to an entity does not vanish simply because the adapter was destroyed.
- A repository/template still holding a reference to a destroyed adapter should not continue to be used as an active store.
- Creating a new Map adapter typically creates a fresh store; old data is not automatically reloaded.
- Data already copied to an independent backend or file persists according to the lifecycle of that destination.
- Destroy does not automatically produce a backup, snapshot, or audit record.

For instance, if the application already read a `Customer` into a local variable and then destroyed the adapter, the local variable can still reference that object. However, calling `findById` through the cleared adapter can no longer rely on the old entry to return the entity as before.

## 6. Custom Stores and Off-Memory Resources

Spring Data KeyValue decouples the adapter from how the store is organized. A custom `KeySpaceStore` may use a different Map structure or connect to a separate storage library. When a store owns off-heap resources, the implementer must clearly distinguish two responsibilities:

1. **Data cleanup:** clearing entries, keyspaces, or temporary data according to the semantics the application expects.
2. **Resource closing:** closing file handles, database connections, transactions, executors, or resource handles opened by the store.

These two tasks are not always identical. For example, `clear()` might remove entries while keeping a connection open for reuse; `close()` might close connections without erasing durable data; `destroy()` might coordinate both or invoke only one depending on the implementation.

When implementing your own store, clearly define the lifecycle contract and ensure the adapter invokes the right callbacks. A common pattern is having the store implement `AutoCloseable` or `DisposableBean` where appropriate, with the adapter calling the corresponding cleanup on destroy. If both the adapter and the store are independently managed by Spring, avoid having both close the same resource in an error-prone way; make clear which side owns the resource and which side merely uses it.

Example illustrating a store with a resource to close:

```java
public final class ResourceBackedStore implements AutoCloseable {

    private final ResourceHandle handle;

    public ResourceBackedStore(ResourceHandle handle) {
        this.handle = handle;
    }

    public void clearEntries() {
        handle.clearEntries();
    }

    @Override
    public void close() {
        handle.close();
    }
}
```

`ResourceHandle` here is a hypothetical API of a specific storage library. When applying this pattern, replace it with the actual resource and verify the library's semantics. Do not copy this example assuming it is a built-in Spring Data KeyValue API.

## 7. Do Not Call Destroy Inside a Request Flow

An adapter is typically shared across multiple repositories and services throughout the application. If one request calls destroy, other requests may concurrently be reading from or writing to the same store. The outcome can be unexpected data disappearance, access errors, or inconsistent state.

Scenarios to avoid:

- Calling `adapter.destroy()` after handling each request.
- Calling destroy inside a `@Service` simply because one business workflow completed.
- Destroying a shared adapter when you only meant to delete a single user's data.
- Closing the store while scheduled jobs or background workers are still using repositories.
- Invoking cleanup from multiple callbacks without clear ownership rules.

If the requirement is deleting one customer's data, remove the related entries via the repository/template API. If the requirement is stopping the application, let the application lifecycle coordinate stopping requests, background tasks, and finally cleaning up the adapter.

## 8. Testing Cleanup Behavior

Test both data behavior and lifecycle callbacks. With the default Map adapter, you can write an integration test that creates an isolated adapter, inserts data, and calls destroy:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.annotation.KeySpace;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueDestroyTest {

    @KeySpace("destroy-test")
    static class TestEntry {

        @Id
        private String id;

        protected TestEntry() {
        }

        TestEntry(String id) {
            this.id = id;
        }
    }

    @Test
    void destroyCleansTheAdapterStore() {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();
        KeyValueOperations operations = new KeyValueTemplate(adapter);

        try {
            operations.insert(new TestEntry("entry-1"));
            assertThat(operations.findById("entry-1", TestEntry.class))
                    .isPresent();
        } finally {
            adapter.destroy();
        }

        // Do not continue using operations after the adapter has been destroyed.
    }
}
```

The test above verifies the entry is read successfully before cleanup and guarantees `destroy()` runs in `finally`. Do not keep calling repositories/templates after destroy unless the API guarantees support for such operations. With a custom store, use a test double or spy to confirm `clear` and `close` callbacks are invoked according to the lifecycle contract.

With custom stores, add tests to verify file handles/connections are closed, callbacks execute the exact expected number of times, and post-close operations are handled per the published contract. With Spring context tests, close the context and verify bean lifecycle callbacks run; avoid calling destroy manually again if Spring already owns the bean.

## 9. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Data across multiple keyspaces vanishes together | Called destroy on an adapter managing a shared store | Call destroy only at the end of the adapter's lifecycle; use delete for individual entries. |
| Repository can no longer read data | Adapter was destroyed or store was cleared | Recreate context/store under a new lifecycle or restore data from a persistent backend. |
| Off-heap resources remain open | Cleanup only cleared entries without closing resources | Add close/dispose to the store and wire it into the adapter lifecycle. |
| Cleanup runs twice | Both Spring and application code manage the adapter | Designate a single lifecycle owner. |
| Data cannot be recovered after destroy | Confused destroy with snapshot or backup | Back up/migrate data before cleanup if retention is needed. |
| Other requests fail while running | Destroy was called while the adapter was still shared | Move cleanup to the shutdown phase after tasks using the store have stopped. |

## 10. Checklist Before Calling `destroy()`

- Identify the exact adapter and store that will be cleaned up.
- Check which repositories/services are still using that adapter.
- Stop requests and background tasks that might access the store.
- Back up or migrate data before cleanup if business rules require retaining it.
- Clarify lifecycle ownership: Spring context or manually managed code.
- Ensure both data cleanup and off-heap resource closing are handled.
- Do not call destroy per request or per business operation.
- Test cleanup, callbacks, and behavior when closing the context.

`destroy()` marks the end of the adapter/store lifecycle, so its impact scope must match resource ownership. With proper lifecycle management, the application can clean up temporary data and close resources cleanly; if data must survive shutdown, migrate it to a durable backend before performing cleanup.
