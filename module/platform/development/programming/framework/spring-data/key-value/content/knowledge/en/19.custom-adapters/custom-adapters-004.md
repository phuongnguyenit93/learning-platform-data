# Implementing count, getAllOf, and deleteAllOf by Keyspace

A `KeyValueAdapter` must manage data by keyspace and ID. In addition to reading and writing a single ID, the adapter must provide ways to count elements, retrieve all elements, and delete an entire keyspace. These three operations share the same scope: they accept a keyspace name and operate on data belonging to that keyspace.

In Spring Data KeyValue, the key methods are:

- `count(String keyspace)`: returns the number of elements in the keyspace.
- `getAllOf(String keyspace)`: returns the elements in the keyspace.
- `deleteAllOf(String keyspace)`: removes all elements in the keyspace.

It is important to distinguish the adapter-level API from the `KeyValueOperations`-level API. The adapter accepts the keyspace name directly; the template accepts the entity type, uses mapping metadata to resolve `@KeySpace`, and applies object-type rules.

## 1. Keyspace Is the Scope of These Three Operations

Suppose an adapter manages three keyspaces:

~~~text
catalog
├── p-100 -> Product
└── p-200 -> Product

customers
├── c-100 -> Customer
└── c-200 -> Customer

sessions
└── s-001 -> Session
~~~

When calling `count("catalog")`, the adapter counts two entries in the catalog keyspace. When calling `getAllOf("catalog")`, the adapter returns the values of those two entries. When calling `deleteAllOf("catalog")`, the adapter deletes the data in catalog while customers and sessions remain intact.

Keyspace and ID form the storage address. IDs may overlap across two different keyspaces, whereas two objects in the same keyspace must follow identifier rules so they do not overwrite the same entry.

## 2. The KeyValueAdapter API Contract

In the Spring Data KeyValue 4.1 API, the primary method signatures are as follows:

~~~java
long count(String keyspace);

Iterable<Object> getAllOf(String keyspace);

void deleteAllOf(String keyspace);
~~~

Meaning of each method:

| Method | Scope | Result |
|---|---|---|
| `count(keyspace)` | One keyspace | Entry count as a `long`; empty keyspace returns 0 |
| `getAllOf(keyspace)` | One keyspace | Iterable of values; empty collection if no data exists |
| `deleteAllOf(keyspace)` | One keyspace | Deletes all entries belonging to the keyspace; does not return the deleted list |

The `keyspace` parameter must not be null. The adapter should not return `null` instead of an empty collection from `getAllOf`, because callers need to distinguish "keyspace has no data" from "operation failed".

`getAllOf(String, Class<T>)` is a default overload available since Spring Data KeyValue 2.5. This overload allows requesting a specific result type; when implementing the basic method, the adapter still needs to provide `getAllOf(String)`.

## 3. Distinguishing the Adapter API from KeyValueOperations

At the adapter layer, the three methods take a keyspace name:

~~~java
long total = adapter.count("products");

Iterable<Object> allProducts =
    adapter.getAllOf("products");

adapter.deleteAllOf("products");
~~~

At the template layer, the application usually operates by entity type:

~~~java
long productCount = operations.count(Product.class);

Iterable<Product> products =
    operations.findAll(Product.class);

operations.delete(Product.class);
~~~

`KeyValueOperations`-level methods use `Class<?>` to resolve metadata. When an entity declares `@KeySpace`, the template uses the corresponding keyspace. The API documentation describes `count(Class)`, `findAll(Class)`, and `delete(Class)` in terms of entities assignable to the requested type.

Conversely, `KeyValueAdapter.deleteAllOf(String)` takes a single keyspace name and deletes all entries in that keyspace. If multiple entity types share the same keyspace, calling the adapter directly can delete data for all of those types. Do not use `deleteAllOf(keyspace)` when the intent is to delete only one subtype in a shared keyspace.

Similarly, `adapter.count(keyspace)` counts all entries in the keyspace and does not take an entity type parameter. If you need to count by type or by criteria, use the appropriate template-level API such as `operations.count(Product.class)` or `operations.count(query, Product.class)`.

## 4. Implementing count on a Map-Backed Adapter

A custom adapter can store each keyspace using a nested Map:

~~~java
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class MapBackedAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>>
        keyspaces = new ConcurrentHashMap<>();

    private ConcurrentMap<Object, Object> keyspaceForWrite(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        return keyspaces.computeIfAbsent(
            keyspace,
            ignored -> new ConcurrentHashMap<>()
        );
    }

    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> entries = keyspaces.get(keyspace);
        return entries == null ? 0L : entries.size();
    }
}
~~~

This snippet focuses on data organization and the `count` method; in a real adapter, the class must also implement the remaining `KeyValueAdapter` methods or extend `AbstractKeyValueAdapter` and complete the remaining abstract methods.

`count` must count entries belonging to the exact requested keyspace Map. Do not use the size of the outer Map, because that is the number of keyspaces rather than the number of entities. Also do not include data from other keyspaces.

If the backend has a native count command, leverage it. If entries must be scanned to count, the cost grows with the number of elements. The adapter documentation describes the result as the number of objects in the keyspace; accuracy and visibility of concurrent updates depend on backend semantics.

## 5. Implementing getAllOf and the Empty-Collection Contract

Place the following method in the same adapter that owns the `keyspaces` field from the `count` example. For a Map-backed store, `getAllOf` retrieves the values in a single keyspace's Map:

~~~java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public Iterable<Object> getAllOf(String keyspace) {
    Objects.requireNonNull(keyspace, "keyspace must not be null");

    Map<Object, Object> entries = keyspaces.get(keyspace);

    if (entries == null || entries.isEmpty()) {
        return List.of();
    }

    return new ArrayList<>(entries.values());
}
~~~

Key details to preserve:

- Read only the Map of the passed keyspace.
- A keyspace that has never been created or is empty must return an empty collection.
- Do not return `null` to represent missing data.
- Do not assume element ordering if the adapter/backend does not guarantee ordering.
- Consider copying the results so callers do not manipulate the store's internal collection directly.

For example, `getAllOf("catalog")` must not return a Customer or Session from another keyspace. If a keyspace contains multiple entity types, the typed overload `getAllOf(keyspace, Product.class)` can be used when type filtering is needed per the contract of the Spring Data version in use.

`getAllOf` returns all values, so for large keyspaces it can consume significant heap and time. If the backend supports iterating entry-by-entry, consider the `entries(keyspace)` API returning a `CloseableIterator`; callers must close the iterator per its resource contract.

## 6. Implementing deleteAllOf Without Deleting the Wrong Keyspace

Place the following method in the same adapter. With a nested Map structure, deleting an entire keyspace can be expressed by removing the corresponding Map:

~~~java
public void deleteAllOf(String keyspace) {
    Objects.requireNonNull(keyspace, "keyspace must not be null");

    keyspaces.remove(keyspace);
}
~~~

The method removes only the specified keyspace. Example:

~~~java
adapter.deleteAllOf("catalog");

assertThat(adapter.count("catalog")).isZero();
assertThat(adapter.count("customers")).isEqualTo(2L);
assertThat(adapter.count("sessions")).isEqualTo(1L);
~~~

On a remote backend, the equivalent approach may be deleting a namespace, dropping a partition, or deleting keys carrying the keyspace prefix. If the backend lacks an atomic namespace-delete operation, the adapter may need to scan and delete in batches.

Do not confuse `deleteAllOf(keyspace)` with `clear()`:

- `deleteAllOf("catalog")` deletes only one keyspace.
- `clear()` deletes all data managed by the adapter.

If a batch delete operation can fail partway through, the adapter must define and document partial-failure behavior. Do not report success when the backend has only deleted part of the data while the contract requires deleting all of it.

## 7. Handling Keyspaces with Multiple Entity Types

An application can allow multiple entity types to share a keyspace:

~~~java
@KeySpace("catalog")
class Product {
    @Id
    String id;
    String name;
}

@KeySpace("catalog")
class ServicePlan {
    @Id
    String id;
    String title;
}
~~~

At the adapter level:

~~~java
long allCatalogEntries = adapter.count("catalog");

Iterable<Object> allCatalogValues =
    adapter.getAllOf("catalog");

adapter.deleteAllOf("catalog");
~~~

These operations work across the entire catalog keyspace. `count` counts both Product and ServicePlan; `getAllOf` returns values of both types; `deleteAllOf` deletes all entries in catalog.

If you want to operate only on a specific entity type, use the template API taking a `Class` parameter:

~~~java
long productsOnly = operations.count(Product.class);

Iterable<Product> productsOnlyList =
    operations.findAll(Product.class);

operations.delete(Product.class);
~~~

The template API is documented as respecting `@KeySpace` and types assignable to the requested entity. Test this behavior on your actual adapter version, especially when entity inheritance or multiple subtypes share a keyspace.

## 8. Concurrency and Consistency for count/getAllOf/deleteAllOf

These three operations can run concurrently with other write operations. An adapter must define the semantics the backend provides:

- `count` during concurrent writes/deletes may reflect different observation points depending on the backend.
- `getAllOf` may be a snapshot or a weakly consistent iterator; do not assume it is a transactional snapshot.
- `deleteAllOf` running alongside `put` can leave behind new entries or entries written to a replaced namespace if there is no coordination.

For an in-JVM Map, `ConcurrentHashMap` protects individual Map operations, but does not automatically create a transaction spanning multiple keyspace operations. If deleting a keyspace must exclude concurrent writes as well, synchronize per keyspace or design an atomic namespace-replacement operation; all write paths must follow the same mechanism.

For distributed backends, prefer backend-provided namespace/partition delete commands or atomic transactions/scripts. In-JVM locks do not protect across other instances.

## 9. Contract-Testing the Three Operations

The adapter test suite should verify keyspace scoping and empty cases. The example below uses `MapKeyValueAdapter` to illustrate the contract; the same test suite can run against a custom adapter by swapping the fixture:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueAdapter;

class KeyspaceBulkOperationsTest {

    private final KeyValueAdapter adapter = new MapKeyValueAdapter();

    @Test
    void countAndGetAllOfAreScopedToKeyspace() {
        adapter.put("p-1", "Keyboard", "catalog");
        adapter.put("p-2", "Mouse", "catalog");
        adapter.put("c-1", "Customer A", "customers");

        assertThat(adapter.count("catalog")).isEqualTo(2L);
        assertThat(adapter.count("customers")).isEqualTo(1L);
        assertThat(adapter.count("missing")).isZero();

        assertThat(adapter.getAllOf("catalog"))
            .containsExactlyInAnyOrder("Keyboard", "Mouse");
        assertThat(adapter.getAllOf("missing")).isEmpty();
    }

    @Test
    void deleteAllOfRemovesOnlyRequestedKeyspace() {
        adapter.put("p-1", "Keyboard", "catalog");
        adapter.put("c-1", "Customer A", "customers");

        adapter.deleteAllOf("catalog");

        assertThat(adapter.count("catalog")).isZero();
        assertThat(adapter.getAllOf("catalog")).isEmpty();
        assertThat(adapter.count("customers")).isEqualTo(1L);
    }
}
~~~

Other important checks:

1. `count` returns 0 for an empty keyspace.
2. `getAllOf` returns an empty collection, not null.
3. Two keyspaces with identical IDs remain independent.
4. `deleteAllOf` does not affect other keyspaces.
5. Calling `deleteAllOf` on a non-existent keyspace does not corrupt other keyspaces.
6. Data written concurrently during deletion follows documented semantics.
7. Backend errors are propagated/translated into appropriate exceptions, never disguised as an empty collection or zero count.

## 10. Implementation Checklist

- [ ] `count(String)` counts entries in the exact keyspace and returns `long`.
- [ ] `getAllOf(String)` returns all values of the keyspace.
- [ ] Empty keyspaces return an empty collection, not null.
- [ ] `deleteAllOf(String)` deletes only the specified keyspace.
- [ ] Distinguish `deleteAllOf(keyspace)` from adapter-wide `clear()`.
- [ ] Do not confuse the keyspace-based adapter API with the entity-type template API.
- [ ] Explicitly define behavior when multiple subtypes share a keyspace.
- [ ] Evaluate the cost of counting, loading all items, and batch deletion.
- [ ] Define semantics under concurrent reads and writes.
- [ ] Include contract tests for empty keyspaces, multiple keyspaces, and isolated deletion.

`count`, `getAllOf`, and `deleteAllOf` are the three fundamental bulk operations a custom adapter must execute accurately within keyspace boundaries. When these boundaries are respected, templates and repositories can rely on the adapter to count, retrieve datasets, or clear a storage region without accidentally affecting other keyspaces.

## References

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
