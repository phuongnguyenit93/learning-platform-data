# Testing Destroy, Reinitialization, and Data Loss Behavior

Spring Data KeyValue provides `MapKeyValueAdapter` to store entities in a JVM `Map` structure. This adapter implements `KeyValueAdapter` and is also a Spring `DisposableBean`. When the adapter is managed by Spring as a bean, the container invokes the `destroy()` callback during context shutdown. When creating a new adapter with the default constructor, the adapter gets a fresh backing store based on `ConcurrentHashMap`; data from an older adapter is not automatically transferred to the new instance.

Lifecycle tests need to distinguish three things: whether the `destroy()` callback is invoked, whether a new adapter reuses the exact same backing store, and whether data can survive across process boundaries. Invoking a callback does not mean data was persisted or that every external store was wiped.

## 1. Participants in the Lifecycle

In a Spring Data KeyValue configuration, the main components are:

- **`ApplicationContext`:** creates and manages beans, invoking destruction callbacks when the context closes normally.
- **`MapKeyValueAdapter`:** implements `KeyValueAdapter` and holds data by keyspace/ID.
- **`KeyValueTemplate`:** uses the adapter to execute entity-level operations.
- **Repository:** invokes operations through the configured template.

`KeyValueAdapter` extends `DisposableBean`, so it provides a `destroy()` method. `MapKeyValueAdapter` is also documented as implementing `DisposableBean`. The default constructor of `MapKeyValueAdapter` creates a backing store using `ConcurrentHashMap`. In addition, the API provides constructors accepting an externally supplied `Map` or `KeySpaceStore`.

That yields two ways to organize the store:

1. Each adapter creates its own backing store. A new adapter gets a new store.
2. Multiple adapters are created with the same application-supplied store object. They can observe the same data while that store object remains alive in the JVM.

## 2. Distinguishing destroy, clear, and deleteAllOf

These operations serve different purposes:

| Operation | Scope | Meaning |
|---|---|---|
| `deleteAllOf(keyspace)` | Single keyspace | Removes entries belonging to the specified keyspace. |
| `clear()` | Entire adapter store | Removes all objects in the adapter. |
| `destroy()` | Bean/adapter lifecycle | Resource cleanup callback per the `DisposableBean` contract. |
| `ApplicationContext.close()` | Entire context | Closes the context and invokes destruction callbacks on managed beans. |

Do not treat `destroy()` as just another name for `clear()`. The Javadoc describes `clear()` as removing all objects, whereas `destroy()` is a lifecycle callback and does not specify every side effect on an externally passed backing store. If an application depends on the store being cleared on destroy, verify the exact version's implementation with a test.

Similarly, `context.close()` is not a command to flush data to disk. It closes beans and releases lifecycle resources; data durability depends on the backend.

## 3. Flow of Initialization, Usage, and Context Closure

For a default adapter registered as a bean, the conceptual lifecycle is:

```mermaid
sequenceDiagram
    participant App as Application
    participant C as ApplicationContext
    participant A as MapKeyValueAdapter
    participant M as Backing Map
    App->>C: refresh()
    C->>A: create adapter bean
    A->>M: create new ConcurrentHashMap
    App->>A: put(id, entity, keyspace)
    A->>M: store entry in JVM heap
    App->>C: close()
    C->>A: destroy()
    Note over A,M: Destruction callback invoked per DisposableBean
    App->>C: create new context
    C->>A: create new adapter instance
    A->>M: create new backing Map
    App->>A: get(id, keyspace)
    A-->>App: old entry not found
```

The key thing to verify is which adapter instance and backing store are being used. If a new context creates a new default adapter, it has no reference to the old adapter's internal Map. Thus, old data does not appear in the new context.

## 4. Testing That a New Default Adapter Starts Empty

The unit test below demonstrates that two adapters created with the default constructor have independent stores:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class MapAdapterReinitializationTest {

    @Test
    void newDefaultAdapterDoesNotSeeEntriesOfPreviousAdapter() throws Exception {
        MapKeyValueAdapter first = new MapKeyValueAdapter();
        first.put("p-42", "Coffee", "products");

        assertTrue(first.contains("p-42", "products"));

        MapKeyValueAdapter second = new MapKeyValueAdapter();

        assertFalse(second.contains("p-42", "products"));

        first.destroy();
        second.destroy();
    }
}
```

The test does not need to spin up a Spring context since its goal is comparing two adapter instances. `first` and `second` are instantiated independently; the default constructor allocates a new backing Map for each instance. Calling `destroy()` at the end shows the callback can be invoked directly when an adapter is not container-managed.

## 5. Testing That Spring Calls destroy When Context Closes

Because `KeyValueAdapter` extends `DisposableBean`, Spring calls `destroy()` when the adapter bean is context-managed and the context closes normally. You can subclass the adapter to record the callback:

```java
import org.springframework.data.map.MapKeyValueAdapter;

class TrackingMapKeyValueAdapter extends MapKeyValueAdapter {

    private boolean destroyCalled;

    @Override
    public void destroy() throws Exception {
        destroyCalled = true;
        super.destroy();
    }

    boolean isDestroyCalled() {
        return destroyCalled;
    }
}
```

Lifecycle test:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;

class AdapterDestroyLifecycleTest {

    @Test
    void contextCloseInvokesAdapterDestroy() {
        AnnotationConfigApplicationContext context =
                new AnnotationConfigApplicationContext();

        context.registerBean("mapAdapter", TrackingMapKeyValueAdapter.class);
        context.refresh();

        TrackingMapKeyValueAdapter adapter =
                context.getBean(TrackingMapKeyValueAdapter.class);

        context.close();

        assertTrue(adapter.isDestroyCalled());
    }
}
```

This test confirms the container invokes the `destroy()` callback. It does not prove an external backing Map is always cleared, nor does it prove data was persisted. If you need to verify specific side effects of `destroy()` in a particular Spring Data version, add explicit assertions on the store and run tests against your project's exact dependency version.

## 6. Testing Closing and Recreating a Context

You can test context-level behavior by creating two contexts sequentially. Each context registers a new default adapter:

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.context.annotation.AnnotationConfigApplicationContext;
import org.springframework.data.map.MapKeyValueAdapter;

class ContextRestartDataLossTest {

    @Test
    void freshContextGetsFreshDefaultMapStore() {
        AnnotationConfigApplicationContext firstContext =
                new AnnotationConfigApplicationContext();
        firstContext.registerBean("mapAdapter", MapKeyValueAdapter.class);
        firstContext.refresh();

        MapKeyValueAdapter firstAdapter =
                firstContext.getBean(MapKeyValueAdapter.class);
        firstAdapter.put("p-1", "Tea", "products");
        assertTrue(firstAdapter.contains("p-1", "products"));

        firstContext.close();

        AnnotationConfigApplicationContext secondContext =
                new AnnotationConfigApplicationContext();
        secondContext.registerBean("mapAdapter", MapKeyValueAdapter.class);
        secondContext.refresh();

        try {
            MapKeyValueAdapter secondAdapter =
                    secondContext.getBean(MapKeyValueAdapter.class);
            assertFalse(secondAdapter.contains("p-1", "products"));
        } finally {
            secondContext.close();
        }
    }
}
```

The test keeps the two contexts separate and shares no backing Map. When the second context creates a new adapter with the default constructor, key `p-1` does not exist in the new store. This is the expected behavior of a fresh in-memory store.

## 7. Reinitializing a New Adapter While Reusing the Same Backing Map

`MapKeyValueAdapter` has a constructor accepting an application-supplied store. If two adapters receive the same Map object still alive in the JVM, data can be shared across both adapter instances:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertTrue;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class SharedMapStoreTest {

    @Test
    void newAdapterCanReadFromTheSameSuppliedStore() {
        Map<String, Map<Object, Object>> sharedStore =
                new ConcurrentHashMap<>();

        MapKeyValueAdapter first = new MapKeyValueAdapter(sharedStore);
        first.put("p-42", "Coffee", "products");

        MapKeyValueAdapter second = new MapKeyValueAdapter(sharedStore);

        assertTrue(second.contains("p-42", "products"));
        assertEquals("Coffee", second.get("p-42", "products"));
    }
}
```

This is sharing a store object within the same process. It shows that the adapter instance and backing store are two separate concepts: replacing the adapter while retaining the same Map object keeps the data visible.

Do not call `destroy()` between the two steps in this test, since the goal is to demonstrate reusing the same backing store. If the application needs to reuse a store after an old adapter is destroyed, verify `destroy()` side effects in the exact running version and design explicit store ownership.

## 8. JVM Restart Differs from Recreating an ApplicationContext

Closing and recreating a context within the same JVM is a Spring lifecycle test. Restarting the process is a different boundary:

- **Creating a new context:** the JVM heap still exists; old Map objects may survive if referenced elsewhere, or data can be reused if the application retains and passes the same store object.
- **Creating a new default adapter:** the adapter gets a new Map, so it does not see the old adapter's data.
- **Starting a new JVM:** every object in the old process's heap is gone. An in-memory Map cannot restore data merely by constructing a new adapter.

Even if the application calls `destroy()` gracefully, that callback does not turn a Map into durable storage. On a forced shutdown, crash, or power loss, destruction callbacks might not even run. Whether shutdown is graceful or not, data living solely in the heap is lost when the process ends.

To survive process restarts, a genuinely persistent backend is required, such as a database or an out-of-process key-value store with durable writes. Passing a pre-populated `Map` to the constructor only shares data currently in memory; it does not write the Map to a file or recover it from disk.

## 9. Testing clear and destroy Behavior Separately

If an application needs to know how `clear()` and `destroy()` affect the store in the active version, write two independent tests:

```java
@Test
void clearRemovesAllEntries() {
    MapKeyValueAdapter adapter = new MapKeyValueAdapter();
    adapter.put("p-1", "Tea", "products");
    adapter.put("c-1", "An", "customers");

    adapter.clear();

    assertFalse(adapter.contains("p-1", "products"));
    assertFalse(adapter.contains("c-1", "customers"));
}
```

Testing `clear()` verifies the contract of removing all objects. For `destroy()`, first verify the callback is invoked when the context closes; if application requirements also depend on the backing store being wiped, add a test using an externally supplied store to pin version-specific behavior. Do not substitute a `clear()` test for a `destroy()` lifecycle test.

## 10. Isolating Tests to Prevent Data Leaks Between Runs

Spring Test can cache and reuse `ApplicationContext` instances across tests. If repositories share a singleton Map adapter, data written by an earlier test may remain when a subsequent test runs.

Ways to control this:

- Use a fresh store per test fixture whenever possible.
- Clear keyspaces or call `clear()` in setup/teardown when the test owns the entire store.
- Use a dedicated context when testing lifecycle behavior, and close the context after the test.
- Use `@DirtiesContext` when evicting a context from cache to get a fresh one; note that this annotation does not automatically wipe external backing stores or static stores.
- Do not run tests writing to a shared Map in parallel without an isolation mechanism.

A new test context only gets a fresh store if the configuration actually creates a new backing store. If the configuration passes the same static Map or external singleton into each adapter, the new context will still see stale data.

## 11. Common Mistakes

| Misconception | Reality | How to Verify |
|---|---|---|
| `destroy()` is guaranteed identical to `clear()` | `clear()` has an object-removal contract; `destroy()` is a lifecycle callback | Test the callback and side effects of your active version separately. |
| Closing the context means the JVM stopped | A context can close while the process keeps running | Distinguish context lifecycle tests from process restarts. |
| Creating a new adapter always loses data | If the new adapter receives the same store object, data may be shared | Inspect constructor arguments and backing store identity. |
| Using the Map constructor means data is written to disk | A passed Map is still an in-memory object | Durability requires a persistent backend. |
| `@DirtiesContext` clears all test data | It closes/evicts the context from cache; stores outside the context may remain | Check static/shared stores and clean up explicitly. |
| Process crashes still invoke destroy | Forced shutdowns can skip callbacks | Never rely on destroy to protect data. |

## 12. Exercises and Checklist

**Exercise 1 — New adapter:** create two `MapKeyValueAdapter` instances via the default constructor. Save an entry in the first adapter and verify the second adapter does not see it.

**Exercise 2 — Destroy callback:** register the adapter as a bean in `AnnotationConfigApplicationContext`, close the context, and verify `destroy()` is invoked.

**Exercise 3 — Context restart:** save data in a first context, close it, create a second context with a new default adapter, and verify the entry is gone.

**Exercise 4 — Shared store:** pass the same `Map<String, Map<Object, Object>>` into two adapters; verify the second adapter can read data written by the first.

**Exercise 5 — Destroy side effects:** if the application relies on destroy clearing the store, write a dedicated test with an external backing Map to verify your exact library version. Do not infer from the method name.

**Exercise 6 — Process restart:** run the application in two separate processes, write data in the first process, and try reading it in the second. Observe that the default Map does not recover data; compare against a persistent backend if available.

- [ ] I know `MapKeyValueAdapter` implements `DisposableBean`.
- [ ] I can distinguish `destroy()`, `clear()`, and `deleteAllOf()`.
- [ ] I know the default constructor creates a fresh backing Map.
- [ ] I understand the Map-accepting constructor enables sharing a store within the same JVM.
- [ ] I can test that Spring calls destroy when a context closes normally.
- [ ] I distinguish creating a new context from starting a new process.
- [ ] I do not treat an in-memory Map as durable data.
- [ ] I isolate stores to prevent tests from depending on execution order.

When testing Map storage lifecycle, separately observe the `destroy()` callback, backing store identity, and process boundaries. A new adapter with a new Map will not contain old data; a new adapter reusing the same Map inside the JVM can continue seeing data; and when the JVM terminates, heap-only data is lost. These tests clarify adapter behavior and prevent confusing lifecycle cleanup with persistence.

## References

- [Spring Data KeyValue — MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
