# Role of AbstractKeyValueAdapter and the KeyValueAdapter Contract

Spring Data KeyValue separates data operations from how a storage engine performs reads and writes. **KeyValueAdapter** is the contract at the storage boundary: it describes the operations over a keyspace and ID that **KeyValueTemplate** needs to use. **AbstractKeyValueAdapter** provides shared implementation logic, notably delegating queries and counts to a **QueryEngine**. Concrete adapters such as **MapKeyValueAdapter** implement the remaining backend-specific operations.

When reading this architecture, distinguish three responsibilities:

- **Template and mapping context** resolve the domain type, ID, and keyspace, then call the adapter.
- **Abstract adapter and query engine** provide a common way to execute queries over the adapter's data.
- **Concrete adapter** maps primitive operations onto a Map, Redis, or another storage system.

Because of this boundary, repositories and services do not need to know whether data lives in a ConcurrentHashMap, a database, or a remote key/value store.

## 1. Where the Adapter Fits in the Architecture

A typical access flow looks like this:

~~~text
Service / application
       |
       v
ProductRepository or KeyValueTemplate
       |
       v
KeyValueOperations
       |
       +---- MappingContext / KeySpaceResolver
       |        | resolves ID and keyspace
       |        v
       |    (keyspace, id)
       |
       v
KeyValueAdapter
       |
       v
Concrete backend
  Map / Redis / custom store
~~~

Repository is a domain-typed API. KeyValueTemplate provides a template-level operations API. When receiving an entity, the template uses mapping metadata to obtain the corresponding ID and keyspace and passes the operation down to KeyValueAdapter.

The adapter receives an already-resolved keyspace and ID. It does not need to parse Id or KeySpace annotations on each domain class itself. Metadata resolution belongs to the mapping layer; data access belongs to the adapter layer.

For example, with the entity:

~~~java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}
~~~

When the template stores a Product with ID P-100, the adapter receives information equivalent to:

~~~java
put("P-100", product, "products");
~~~

The adapter only needs to fulfill that contract on its backend.

## 2. KeyValueAdapter Is the Storage Access Contract

org.springframework.data.keyvalue.core.KeyValueAdapter is the unified interface for accessing a key/value store. This interface extends DisposableBean, so adapters also have the destroy() lifecycle hook to release resources when the container destroys the bean.

The contract can be divided into operation groups:

| Group | Method | Meaning |
|---|---|---|
| Write | put(id, item, keyspace) | Writes the object at ID within keyspace; returns previous value if present |
| Check | contains(id, keyspace) | Checks whether ID exists in keyspace |
| Read one record | get(id, keyspace) | Reads value; returns null if absent |
| Delete one record | delete(id, keyspace) | Deletes and returns the deleted value; returns null if not found |
| Read all | getAllOf(keyspace) | Retrieves values in the keyspace |
| Iterate entries | entries(keyspace) | Iterates ID-and-object pairs via CloseableIterator |
| Scoped delete | deleteAllOf(keyspace) | Deletes all entries in a keyspace |
| Clear all | clear() | Deletes data across all keyspaces |
| Count | count(keyspace) | Counts entries in the keyspace |
| Query | find(query, keyspace) | Finds entries matching query |
| Query count | count(query, keyspace) | Counts entries matching query |
| Query existence | exists(query, keyspace) | Determines whether query has at least one result |
| Lifecycle | destroy() | Releases resources owned by the adapter when the bean is destroyed |

Several methods have overloads taking Class<T> to return a concrete type. The interface also provides default methods such as exists(query, keyspace), getAllOf(keyspace, type), and entries(keyspace, type).

The id and keyspace arguments must be non-null values. For read or delete operations on a non-existent ID, the contract represents "not found" as null. For getAllOf or find with no matches, the result is an empty collection/iterable.

### Distinguishing put and insert

The adapter only defines `put` as the primitive write operation. It has no separate `insert` method in the contract. Insert rules and duplicate-key checks belong to the KeyValueTemplate/KeyValueOperations layer, which can check `contains` before calling `put`.

Accordingly, the adapter's `put` typically carries the semantics of placing a value at a key and returning the previous value if present. Do not assume calling `adapter.put` directly will reject an already-existing ID.

## 3. Contract Scoped by Keyspace and ID

A record is addressed by the pair (keyspace, id). The same ID can appear in different keyspaces:

~~~text
products
└── P-100 -> Product

customers
└── P-100 -> Customer
~~~

The adapter must maintain this scope across every operation. `get(P-100, products)` must not return the Customer record in customers; `deleteAllOf(products)` must not remove data from other keyspaces.

Treat keyspace as part of the data address, not optional metadata that an adapter implementation can ignore. If the physical backend has no native keyspace concept, the adapter can map it to a prefix, collection, table, partition, or namespace.

For example, a tabular backend might map:

~~~text
keyspace  -> namespace column
id        -> record_key column
item      -> payload or data columns
~~~

A document backend can use one collection per keyspace. A Redis backend can combine keyspace and ID into one physical key. The mapping strategy varies by adapter, but the logical scope must be preserved.

## 4. What Does AbstractKeyValueAdapter Provide?

AbstractKeyValueAdapter is the base class implementing KeyValueAdapter. It holds a QueryEngine to delegate execution of `find(query, keyspace)` and `count(query, keyspace)`. It also provides typed overloads for `get` and `delete`, as well as typed query methods.

This class is not a storage backend. It does not decide whether data is written to a Map or Redis. Primitive operations such as `put`, `contains`, `get`, `delete`, `getAllOf`, `entries`, `deleteAllOf`, `clear`, and `count(keyspace)` still need to be implemented by the concrete adapter.

The boundary can be summarized as follows:

| Component | Responsibility |
|---|---|
| KeyValueAdapter | Defines the storage operations contract |
| AbstractKeyValueAdapter | Uses QueryEngine for query/count and provides shared overloads |
| MapKeyValueAdapter | Implements primitive operations with a Map and inherits query handling from the base class |
| Custom adapter | Maps the contract to a custom backend; can extend the base class to reuse the query engine |

### QueryEngine in the Base Class

The default constructor of AbstractKeyValueAdapter uses a default query engine. The constructor taking a QueryEngine lets you pass a different engine; if null is passed, the base class defaults to SpelQueryEngine.

The base class also provides a constructor accepting `SortAccessor<Comparator<?>>` to configure how comparators are accessed for sorting. This constructor has been available since Spring Data KeyValue 3.1.10.

QueryEngine is responsible for evaluating queries over the adapter's data. The adapter must provide the foundational operations for the engine to retrieve and iterate over data in a keyspace. The query engine and adapter must be compatible: an engine can only execute queries it understands and for which the backend can supply data to evaluate.

## 5. MapKeyValueAdapter Is a Concrete Implementation

MapKeyValueAdapter resides in the `org.springframework.data.map` package and extends AbstractKeyValueAdapter. It is the implementation that stores data in an in-memory Map.

Its default constructor uses ConcurrentHashMap as the underlying Map type. You can pass a different Map class, an existing Map store, or a KeySpaceStore. The adapter organizes data by keyspace; each keyspace has a Map mapping IDs to objects:

~~~text
MapKeyValueAdapter
└── KeySpaceStore
    ├── "products"  -> Map<ID, Product>
    ├── "customers" -> Map<ID, Customer>
    └── "sessions"  -> Map<ID, Session>
~~~

Primitive operations map onto the Map:

| Contract | Corresponding Map Behavior |
|---|---|
| put | map.put(id, item) |
| contains | map.containsKey(id) |
| get | map.get(id) |
| delete | map.remove(id) |
| getAllOf | Retrieves the Map's values |
| entries | Iterates entries |
| count | Retrieves the Map's size |
| deleteAllOf | Clears/removes the Map of a keyspace |
| clear | Clears the entire store |

MapKeyValueAdapter inherits query execution from AbstractKeyValueAdapter; it does not need to reimplement SpEL query evaluation and query counting itself.

### KeySpaceStore Is the Extension Point of the Map Adapter

Since Spring Data KeyValue 4.0, KeySpaceStore provides a strategy interface to obtain the Map for a keyspace. This interface defines `getKeySpace(String keyspace)` and `clear()`. It allows customizing how each keyspace's Map is created or retrieved.

For example, you can create a default store:

~~~java
KeySpaceStore store = KeySpaceStore.create();
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
~~~

Or pick the Map type for each keyspace:

~~~java
KeySpaceStore store = KeySpaceStore.of(ConcurrentHashMap.class);
MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
~~~

KeySpaceStore can be used to connect the Map adapter to another map-backed structure such as MapDB or Infinispan. However, when the store is deployed in multi-threaded environments, both the store object and the Maps it returns must meet the corresponding thread-safety requirements.

Do not confuse KeySpaceStore with KeyValueAdapter: KeySpaceStore only supplies keyspace Maps to MapKeyValueAdapter; KeyValueAdapter is the full contract covering reads, writes, deletes, counts, and queries.

## 6. Example Calling the Adapter at a Low Level

In normal applications, prefer calling KeyValueTemplate or a repository so mapping metadata is applied consistently. When a low-level adapter operation is genuinely needed, `KeyValueTemplate.execute(KeyValueCallback)` lets you run a callback with the configured adapter.

Example counting entries directly in a keyspace:

~~~java
long productCount = template.execute(
        adapter -> adapter.count("products")
);
~~~

Example iterating entries while ensuring the iterator is closed:

~~~java
template.execute(adapter -> {
    try (CloseableIterator<Map.Entry<Object, Object>> entries =
                 adapter.entries("products")) {
        while (entries.hasNext()) {
            Map.Entry<Object, Object> entry = entries.next();
            System.out.println(entry.getKey() + " -> " + entry.getValue());
        }
    }
    return null;
});
~~~

`entries` returns a CloseableIterator because an adapter may hold a cursor or resource that needs to be released. With an in-memory Map adapter, closing is trivial; with a remote backend, closing the iterator can release an active cursor or connection.

This is a low-level API. When you simply need to find entities by ID, save entities, or run queries, prefer KeyValueOperations methods such as `findById`, `insert`, `update`, `find`, `count`, or the corresponding repository.

## 7. Extending an Adapter for a Custom Backend

When a new backend is not a Map, you can implement KeyValueAdapter directly or extend AbstractKeyValueAdapter. Extending the base class is generally helpful when you want to reuse Spring Data KeyValue's shared query engine.

A custom adapter needs to define clearly how to map:

1. **Keyspace:** which collection, namespace, prefix, or partition represents each keyspace in the backend?
2. **ID:** how is the ID type converted into a physical key? What are the comparison and normalization rules?
3. **Value:** is the object kept as-is, converted into a document, byte array, or another storage format?
4. **Put:** does writing a duplicate ID overwrite the old value? Is a dedicated insert-if-absent operation supported?
5. **Get/delete:** is a missing record properly represented as null per the contract?
6. **Entries/getAllOf:** can the entire keyspace be iterated and resources closed properly?
7. **Count/find:** is data exposed sufficiently for QueryEngine to execute queries? Can queries be pushed down to the backend or must they be filtered in the adapter layer?
8. **Lifecycle:** does the adapter own a client, cursor, or connection that must be closed in `destroy()`?

The example below illustrates only a partial `put` implementation; the remaining methods of the contract must still be implemented:

~~~java
public final class ExampleKeyValueAdapter extends AbstractKeyValueAdapter {

    private final ExampleStore store;

    public ExampleKeyValueAdapter(
            ExampleStore store,
            QueryEngine<? extends KeyValueAdapter, ?, ?> queryEngine) {
        super(queryEngine);
        this.store = store;
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        return store.put(keyspace, id, item);
    }
}
~~~

`ExampleStore` is a hypothetical abstraction of a custom backend, not a Spring Data class. When completing the adapter, implement the remaining methods such as `contains`, `get`, `delete`, `getAllOf`, `entries`, `deleteAllOf`, `clear`, `count(keyspace)`, and `destroy()`. If you do not extend AbstractKeyValueAdapter, the implementation must also provide the query/count methods required by the contract itself.

### Choosing a Query Engine

If the backend supports native querying, you can supply a suitable QueryEngine to take advantage of backend-side filtering or sorting. If using SpelQueryEngine, ensure the adapter provides the data and iteration capabilities the engine needs to evaluate expressions.

Do not swap the query engine without checking what expressions QueryCreator emits. With repository query derivation, the query creator and query engine must understand the same query model; otherwise, a method name may parse into a query that the adapter cannot execute properly.

## 8. Guarantees the Contract Does Not Provide Automatically

KeyValueAdapter standardizes the invocation API, but does not automatically enforce operational properties of the backend. When writing or choosing an adapter, evaluate separately:

- **Durability:** does data survive process or server restarts?
- **Transactions:** is a sequence of writes/deletes atomic?
- **Concurrency:** how are concurrent writes/updates to the same ID across threads or instances handled?
- **Uniqueness:** does the backend provide unique constraints or atomic insert-if-absent?
- **Consistency:** do reads immediately after writes observe the new value?
- **Query capability:** are queries pushed down to the backend or must the whole keyspace be scanned?
- **Pagination and sorting:** performed on the backend or in memory?
- **Resource lifecycle:** when are cursors and connections closed?

For example, ConcurrentHashMap supports thread-safe Map operations at the single-method level, but that does not turn a sequence of `contains(id)` followed by `put(id, value)` into an atomic insert. Likewise, a Redis or database adapter may leverage atomic backend commands or constraints, but must explicitly implement those semantics.

`destroy()` is the lifecycle hook from DisposableBean. An adapter managing its own clients or resources must release them at the right time. If a client is shared and managed by another bean, the adapter should not close a resource it does not own.

With the default MapKeyValueAdapter, data lives in the process's Map. The adapter does not provide disk persistence, backups, replication, or recovery after the JVM stops. Another backend may offer those characteristics, but they come from the implementation and storage system, not from the KeyValueAdapter contract.

## 9. Testing the Adapter Contract

A new adapter should be tested against KeyValueAdapter's behavioral contract, not merely whether the application starts up. Tests can be organized into groups:

| Test Group | Required Test Cases |
|---|---|
| Write and read | `put` followed by `get` returns the right object |
| Overwrite | `put` with same ID returns old value and stores new value per chosen semantics |
| Existence | `contains` is accurate before and after writes/deletes |
| Delete | `delete` returns deleted object; missing ID returns null |
| Keyspace scope | Same ID in two keyspaces does not interfere |
| Iteration | `getAllOf` and `entries` return only entries from the requested keyspace |
| Cleanup | `deleteAllOf` clears only one keyspace; `clear` clears everything |
| Count | `count(keyspace)` and `count(query, keyspace)` match data |
| Query | `find` and `exists` return expected results per query engine |
| Lifecycle | `destroy()` releases adapter-owned resources |
| Concurrency | Concurrent reads and writes satisfy the guarantees declared by the adapter |

Simple example tests for the contract:

~~~java
@Test
void storesAndReadsValueWithinItsKeyspace() {
    adapter.put("P-100", product, "products");

    assertThat(adapter.contains("P-100", "products")).isTrue();
    assertThat(adapter.get("P-100", "products")).isSameAs(product);
}

@Test
void sameIdInDifferentKeyspacesIsIndependent() {
    adapter.put("42", product, "products");
    adapter.put("42", customer, "customers");

    assertThat(adapter.get("42", "products")).isSameAs(product);
    assertThat(adapter.get("42", "customers")).isSameAs(customer);
}
~~~

These tests illustrate an adapter that retains object references like a Map. An adapter with serialization or conversion may return a different object instance; in that case, compare content rather than using `isSameAs`.

For `entries`, verify that tests close the iterator even when a loop exits early or throws an exception. For remote backends, additional tests may be needed for timeouts, connection failures, and cursor cleanup.

## 10. Common Adapter Design Pitfalls

### Ignoring Keyspace

If an adapter uses only the ID as the physical key without incorporating the keyspace into the namespace, two domain types with the same ID can overwrite each other. Include the keyspace in the physical address or partition the backend into separate regions.

### Confusing put with insert

`KeyValueAdapter.put` writes a value and returns the previous value if one exists. Rejecting duplicate IDs belongs to the operation layer or backend-specific methods. Do not change `put` semantics unilaterally without ensuring compatibility with the template.

### Inconsistent find/count Implementations

If `find` uses the query engine while `count` uses a different filtering rule, counts and result lists may disagree. When extending AbstractKeyValueAdapter, use the same query engine for both operations.

### Returning null Instead of an Empty Iterable

For `get` or `delete`, null represents a missing record. For `getAllOf` and `find`, return an empty iterable/collection when there are no results, per the API contract.

### Failing to Close Iterators

An iterator backed by a cursor or connection must be closed. Returning a CloseableIterator without managing its lifecycle causes resource leaks when callers iterate multiple keyspaces or exit early.

### Using a Thread-Safe Map and Assuming Transactions

Thread-safety at the single-operation level does not mean multiple consecutive operations are atomic. Document and test the backend's actual concurrency guarantees accurately.

### Coupling the Adapter to Concrete Entities

The adapter should operate on IDs, keyspaces, and objects via the generic contract. Domain-specific logic for Product, Customer, or business rules belongs in the domain layer, template, or query mapping, unless the adapter truly needs a type-specific converter.

## 11. Checklist When Implementing or Choosing an Adapter

- [ ] Adapter fully implements all methods of KeyValueAdapter.
- [ ] Every operation preserves `(keyspace, id)` scope.
- [ ] `put`, `get`, `contains`, and `delete` have consistent semantics.
- [ ] Missing records are represented accurately per the contract.
- [ ] `getAllOf`, `entries`, `find`, and `count` do not leak out-of-scope results.
- [ ] Query engine is compatible with the query creator and backend data.
- [ ] Sorting, paging, and query cost have been evaluated.
- [ ] Thread-safety and uniqueness are clearly defined.
- [ ] Transactions and durability are verified against the backend.
- [ ] CloseableIterator and `destroy()` manage resources properly across their lifecycle.
- [ ] Contract tests cover colliding IDs across keyspaces and cleanup operations.

## 12. Self-Check Exercises

1. At which layer does KeyValueAdapter sit in the flow from repository to backend?
2. Why does KeyValueAdapter accept both `id` and `keyspace` in primitive operations?
3. What does AbstractKeyValueAdapter save a new adapter from implementing itself?
4. If AbstractKeyValueAdapter's constructor receives a null query engine, which default engine is used?
5. How do MapKeyValueAdapter and KeySpaceStore differ in responsibility?
6. Why can't KeySpaceStore replace the entire KeyValueAdapter contract?
7. Why is a ConcurrentHashMap insufficient to guarantee unique creation when code calls `contains` then `put`?
8. When a backend returns a cursor for `entries`, who must close the iterator and why?
9. If `find` and `count(query, keyspace)` use two different criteria evaluation paths, what issue can occur?

**Hint:** For each method, identify its inputs, keyspace scope, results when an entry is present versus absent, and pinpoint which component is responsible for executing it: template, abstract adapter, query engine, or backend adapter.

## References

- [Spring Data KeyValue 4.1 – KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue 4.1 – KeySpaceStore API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/KeySpaceStore.html)
- [Spring Data KeyValue – Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/4.1/keyvalue/repository/map-repositories.html)
