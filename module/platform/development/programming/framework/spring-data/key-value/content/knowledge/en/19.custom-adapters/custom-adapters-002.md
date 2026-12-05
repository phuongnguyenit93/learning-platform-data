# Choosing Direct Implementation or Extending AbstractKeyValueAdapter

When connecting Spring Data KeyValue to a new storage engine, the application needs a **KeyValueAdapter** class to hide that store's proprietary API. There are two primary ways to implement it: **implements KeyValueAdapter** directly or **extends AbstractKeyValueAdapter**.

Direct implementation gives full control over the entire data access contract, including how queries are executed. Extending AbstractKeyValueAdapter lets you reuse query handling via QueryEngine along with several utility operations, while the subclass focuses on basic storage operations. If the data store can be represented as a per-keyspace Map, consider leveraging MapKeyValueAdapter together with KeySpaceStore before writing a completely new adapter.

## Objectives

After this lesson, you will be able to:

- Explain the role of KeyValueAdapter in the Spring Data KeyValue architecture.
- List the groups of operations an adapter needs to provide.
- Distinguish between directly implementing KeyValueAdapter and extending AbstractKeyValueAdapter.
- Understand the work AbstractKeyValueAdapter performs through QueryEngine.
- Build an illustrative adapter by extending AbstractKeyValueAdapter.
- Register the adapter as a Spring bean and wire it to KeyValueTemplate.
- Identify keyspace, concurrency, iterator, exception, and lifecycle requirements when integrating real storage.

## 1. Where Does KeyValueAdapter Fit?

Spring Data KeyValue separates the business API from the specific storage structure:

- **KeyValueOperations** is the high-level operations contract.
- **KeyValueTemplate** implements KeyValueOperations and handles entity metadata.
- **KeyValueAdapter** hides the storage API and performs operations by keyspace and key.
- **Storage backend** is the actual system, such as a Map, Redis, or an internal store.

When a service calls the template to save or read an entity, the template determines the keyspace and ID from metadata and invokes the adapter. The adapter translates that operation into commands appropriate for the storage backend.

~~~mermaid
flowchart TD
    A["Service / Repository"] --> B["KeyValueOperations"]
    B --> C["KeyValueTemplate"]
    C --> D["KeyValueAdapter"]
    D --> E["Storage backend"]
    E --> F["Map / Redis / custom store"]
~~~

The adapter does not decide which keyspace an entity belongs to from a business perspective. Spring Data's metadata and keyspace resolver provide the locating information; the adapter is responsible for storing and retrieving by the keyspace and ID it receives.

## 2. The Contract Provided by KeyValueAdapter

KeyValueAdapter is an interface in the `org.springframework.data.keyvalue.core` package. This interface extends `DisposableBean`, so the resource-release lifecycle is also part of the contract.

Main operation groups:

| Group | Representative methods | Responsibility |
|---|---|---|
| Write | `put(id, item, keyspace)` | Store the value at key in keyspace; return the previous value if present |
| Read single record | `get(id, keyspace)` and `get(id, keyspace, type)` | Read value by ID; the typed overload also accepts the entity Class |
| Delete single record | `delete(id, keyspace)` and `delete(id, keyspace, type)` | Delete and return the old value; the typed overload also accepts the entity Class |
| Check | `contains(id, keyspace)` | Check whether the key exists |
| Count | `count(keyspace)` | Count the number of records in the keyspace |
| Read collection | `getAllOf(keyspace)`, `entries(keyspace)` | Read values or key/value pairs in the keyspace |
| Delete collection | `deleteAllOf(keyspace)`, `clear()` | Delete a single keyspace or all data |
| Query | `find(query, keyspace, type)`, `count(query, keyspace)` | Find and count by KeyValueQuery |
| Lifecycle | `destroy()` | Release resources owned by the adapter |

Several convenience overloads such as `exists(query, keyspace)`, `find(query, keyspace)`, `entries(keyspace, type)`, and `getAllOf(keyspace, type)` are default methods in the current API. The remaining methods must be implemented according to the contract of the Spring Data version used by the project.

### Meaning of the Basic Operations

**put** takes three values: ID, object, and keyspace. The result is the previous object associated with the same ID, or null if none existed. You must clearly determine whether writes overwrite or reject duplicate keys according to the semantics expected by the template.

**get** and **delete** return null when no record exists. The template and repository layer can convert this result into an Optional or behavior suited to the high-level API.

**entries** returns a `CloseableIterator<Map.Entry<Object, Object>>`. For remote stores, the iterator may hold a cursor, connection, or other resources; calling `close()` must release them.

**destroy** belongs to the bean lifecycle. For adapters using a client or connection pool, this is where resources owned by the adapter are closed. Persistent data should not be deleted just to release the bean.

## 3. Option 1: Implementing KeyValueAdapter Directly

A direct implementation class declaration looks like the following. This is a signature outline; method bodies are omitted:

~~~java
public class NativeKeyValueAdapter implements KeyValueAdapter {
    // Implement all abstract methods of KeyValueAdapter
    // and DisposableBean yourself.
}
~~~

The class must take responsibility for both parts:

1. **Storage operations:** put, get, delete, contains, count, iterating a keyspace, deleting data, and releasing resources.
2. **Query operations:** executing `KeyValueQuery` and returning properly typed results; counting results matching the query.

With the current API, query methods such as `find(query, keyspace, type)` and `count(query, keyspace)` are also part of the contract that must be fulfilled when implementing directly. Some other overloads are provided as default methods.

In addition to untyped storage operations, a direct implementation must also handle the typed overloads `get(id, keyspace, type)` and `delete(id, keyspace, type)`, along with the two query operations `find(query, keyspace, type)` and `count(query, keyspace)`. Check the list of abstract/default methods in the Javadoc for your exact dependency version; do not rely on a list copied from another version.

### When Should You Implement Directly?

This approach makes sense when:

- The storage engine already has its own query API and the adapter wants to push queries down to the engine natively.
- Query semantics do not fit the generic QueryEngine.
- The adapter needs full control over how reads, writes, sorting, paging, and counting work.
- The implementation needs deep integration with the client's lifecycle or transactions.
- The development team accepts managing the entire KeyValueAdapter contract and testing every operation.

### Cost of Direct Implementation

You must guarantee that single-item operations and query operations are consistent with one another. For example, `get(id, keyspace)` and `find(query, keyspace, type)` must see the same dataset; `count(query, keyspace)` must match the number of elements returned by find; `deleteAllOf` must affect the exact keyspace.

If implementing queries yourself, you must clearly define how to handle:

- Comparison conditions and AND/OR logic.
- Sorting and tie-breaking order when multiple elements are equal.
- Offsets, row limits, and pagination.
- Null values, data types, and conversion.
- Missing data, connection errors, and write errors.
- Iterator/cursor resources and cleanup.

Direct implementation grants control, but it also makes the adapter own more logic and require more contract testing.

## 4. Option 2: Extending AbstractKeyValueAdapter

`AbstractKeyValueAdapter` is a base class that partially implements KeyValueAdapter. It holds a **QueryEngine** to delegate search and count operations based on `KeyValueQuery`.

The base class provides key behaviors:

- Executes `find(query, keyspace)` and `find(query, keyspace, type)` via QueryEngine.
- Executes `count(query, keyspace)` via QueryEngine.
- Provides typed overloads for `get(id, keyspace, type)` and `delete(id, keyspace, type)`.
- Allows subclasses to access the QueryEngine via `getQueryEngine()`.

The subclass must still implement specific storage operations such as put, get, delete, contains, count by keyspace, getAllOf, entries, deleteAllOf, clear, and lifecycle destroy according to the contract of the version in use.

### Default QueryEngine

The no-arg constructor of AbstractKeyValueAdapter uses the default QueryEngine. In the basic configuration of Spring Data KeyValue, the default engine is `SpELQueryEngine`. You can pass a custom QueryEngine into the constructor when the storage needs to leverage native query capabilities or requires different semantics.

QueryEngine receives a KeyValueQuery, extracts criteria, sort, offset, and result limits, and executes them over the data supplied by the adapter. Therefore, the chosen QueryEngine must understand the query forms generated by the application.

### When Should You Extend AbstractKeyValueAdapter?

This is usually the right choice when:

- The storage backend primarily provides basic key/value operations.
- The existing QueryEngine can be used to execute queries.
- You want to reduce boilerplate code for find, count, and typed overloads.
- You want the subclass to focus on keyspace mapping, storage, and lifecycle.
- You do not need to replace Spring Data KeyValue's entire query mechanism.

## 5. Example Adapter Extending AbstractKeyValueAdapter

The following example builds an in-memory adapter storing each keyspace in a ConcurrentHashMap. This is an illustrative example of storage operations; a production adapter must choose an appropriate backend, persistence policy, and resource management strategy.

~~~java
import java.util.AbstractMap;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.data.keyvalue.core.AbstractKeyValueAdapter;
import org.springframework.data.util.CloseableIterator;

public final class MemoryKeyValueAdapter extends AbstractKeyValueAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>> keyspaces =
        new ConcurrentHashMap<>();

    private ConcurrentMap<Object, Object> existingKeyspace(String keyspace) {
        return keyspaces.get(keyspace);
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        return keyspaces
            .computeIfAbsent(keyspace, ignored -> new ConcurrentHashMap<>())
            .put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? null : values.get(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? null : values.remove(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values != null && values.containsKey(id);
    }

    @Override
    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null ? 0 : values.size();
    }

    @Override
    public Iterable<Object> getAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        return values == null
            ? List.of()
            : new ArrayList<>(values.values());
    }

    @Override
    public CloseableIterator<Map.Entry<Object, Object>> entries(
            String keyspace) {

        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = existingKeyspace(keyspace);
        List<Map.Entry<Object, Object>> snapshot = new ArrayList<>();

        if (values != null) {
            values.forEach((id, item) ->
                snapshot.add(new AbstractMap.SimpleImmutableEntry<>(id, item))
            );
        }

        Iterator<Map.Entry<Object, Object>> delegate = snapshot.iterator();

        return new CloseableIterator<>() {

            @Override
            public boolean hasNext() {
                return delegate.hasNext();
            }

            @Override
            public Map.Entry<Object, Object> next() {
                return delegate.next();
            }

            @Override
            public void close() {
                // In-memory snapshot does not hold external resources.
            }
        };
    }

    @Override
    public void deleteAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");
        keyspaces.remove(keyspace);
    }

    @Override
    public void clear() {
        keyspaces.clear();
    }

    @Override
    public void destroy() {
        clear();
    }
}
~~~

### Reading the Example by Responsibility

- `keyspaces` keeps a separate Map for each keyspace.
- `put` creates the keyspace Map when needed and writes the value by ID.
- `get` returns null if the keyspace or ID does not exist yet.
- `delete` removes the entry and returns the old value.
- `contains` checks whether the key exists.
- `count` counts the entries in a keyspace.
- `getAllOf` returns a snapshot of the values in the keyspace.
- `entries` returns a CloseableIterator over a snapshot of the key/value pairs.
- `deleteAllOf` removes one keyspace, while `clear` removes everything.
- `destroy` frees the in-memory state of the illustrative adapter.

Because the class extends AbstractKeyValueAdapter, find and count operations accepting KeyValueQuery are delegated to the base class's QueryEngine. The example uses the default constructor, so it uses Spring Data KeyValue's default engine.

This example uses ConcurrentHashMap, so it does not accept null keys or values. If a real backend has different rules, the adapter must explicitly define how null values are represented and validated.

## 6. Registering the Adapter and Creating KeyValueTemplate

Once you have an adapter, register it as a Spring bean and then create a KeyValueTemplate from that bean:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class CustomKeyValueConfiguration {

    @Bean
    public KeyValueAdapter customKeyValueAdapter() {
        return new MemoryKeyValueAdapter();
    }

    @Bean
    public KeyValueOperations customKeyValueTemplate(
            KeyValueAdapter customKeyValueAdapter) {
        return new KeyValueTemplate(customKeyValueAdapter);
    }
}
~~~

A service can depend on KeyValueOperations:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations operations;

    public ProductCatalog(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void save(Product product) {
        operations.insert(product);
    }

    public Product find(String id) {
        return operations.findById(id, Product.class).orElse(null);
    }
}
~~~

If the repository abstraction is needed, configure the corresponding repository infrastructure and point `keyValueTemplateRef` to the created KeyValueOperations bean. For generic configuration, `@EnableKeyValueRepositories` can be used; `@EnableMapRepositories` is for Map repository configuration.

~~~java
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.repository.config.EnableKeyValueRepositories;

@Configuration
@EnableKeyValueRepositories(
    basePackages = "com.example.catalog",
    keyValueTemplateRef = "customKeyValueTemplate"
)
public class CustomRepositoryConfiguration {
}
~~~

Do not register multiple templates simultaneously without explicitly configuring which repository uses which template. When an application has multiple stores, separate package scans or configure bean references to prevent repositories from being wired to the wrong adapter.

## 7. Choosing the Right QueryEngine

When extending AbstractKeyValueAdapter, you can use the default QueryEngine or pass a custom engine into the constructor.

Choose the default engine when:

- Criteria and Sort are already supported.
- The storage can supply data for the engine to evaluate.
- The cost of filtering and sorting meets application requirements.

Choose a custom QueryEngine when:

- The backend has a native query language.
- Filtering, sorting, or paging needs to be pushed down to the server.
- You need to optimize read round-trips or leverage indexes.
- The default engine's query semantics do not fit.

QueryCreator and QueryEngine must be compatible with each other. QueryCreator builds the query structure; QueryEngine must know how to interpret that structure. If a custom engine receives an expression different from what QueryCreator produces, queries may fail or return incorrect results.

For the default SpELQueryEngine, Spring Data documentation notes that properties need getters and setters to be queried and sorted using SpEL. When replacing the engine or using custom mapping, verify that engine's property access requirements.

## 8. Adapter Design Rules for Real Storage

### Representing Keyspace and ID

The adapter needs to map the `(keyspace, id)` pair into an address the backend understands. If the backend only has a flat namespace, you must create a collision-free rule for combining keyspace and ID.

For example, do not concatenate strings with an arbitrary delimiter if the ID might contain that delimiter itself. Encoding, length-prefixing, or the backend's native key structure can be used instead.

### Write and Duplicate Key Rules

`put` returns the previous value if one existed. Determine whether the backend overwrites or needs a duplicate check before writing. If business logic requires atomic insert-if-absent, do not simulate it with two commands (contains then put) when the backend can receive concurrent operations. Use the store's atomic conditional primitive.

### Mapping and Serialization

The adapter can store objects directly or convert them into bytes/documents before writing. If serializing, you need rules for schema compatibility, versioning, encoding, data types, and handling legacy data. Do not allow Java class changes to inadvertently render existing data unreadable.

### Exception Translation

Connection errors, timeouts, serialization failures, uniqueness violations, or corrupted data should be translated into appropriate exceptions in the Spring DAO hierarchy whenever possible. KeyValueTemplate can use a configured PersistenceExceptionTranslator to translate runtime errors from the adapter. Do not surface raw backend errors to the business layer if a clearer error type can be provided.

### Concurrency and Atomicity

Thread-safety of a client or Map structure does not automatically guarantee that an entire business workflow is atomic. You must determine:

- Is each put/get/delete operation atomic?
- Can contains followed by put suffer from a race condition?
- Do find/count read a consistent snapshot?
- Do multiple application instances share the same store?
- Can updating an entity overwrite changes from another request?

These guarantees must come from the backend and how the adapter uses it, not merely from implementing the interface.

### Iterators and Resource Cleanup

If `entries` opens a cursor or stream from the backend, `CloseableIterator.close()` must close the cursor and release related connections/resources. If returning an in-memory snapshot like the example, close may be a no-op.

`destroy()` should close clients, connections, or executors owned by the adapter. For persistent storage, do not delete data in destroy merely because Spring is closing the application context.

## 9. Comparing the Two Implementation Approaches

| Criterion | Implements KeyValueAdapter | Extends AbstractKeyValueAdapter |
|---|---|---|
| Control | Full control over operations and queries | Storage primitives; queries use QueryEngine |
| Code volume | More | Less |
| Find/count by query | Implemented yourself | Base class delegates to QueryEngine |
| Typed get/delete | Handled yourself per contract | Reusable implementation provided |
| Native queries | Full control | Can pass a custom QueryEngine |
| Best fit | Stores with a native query engine or special semantics | Stores with basic key/value operations that can use QueryEngine |
| Testing effort | Must test the entire contract | Focus on primitives, engine, and integration |

### Selection Guidelines

- Choose **implements KeyValueAdapter** if the adapter needs full control over query execution or the contract has special semantics.
- Choose **extends AbstractKeyValueAdapter** if you only need to map basic operations to the backend and can use QueryEngine.
- If the backend can be represented as a per-keyspace Map, check whether `KeySpaceStore` together with `MapKeyValueAdapter` already meets the need. This can be a shorter path than a new adapter.
- If you only need to change how queries work, consider a custom QueryEngine before rewriting the entire KeyValueAdapter.

## 10. Contract-Testing the Adapter

An adapter must be tested independently of repositories as well as through KeyValueTemplate. Important test groups:

| Group | Cases to verify |
|---|---|
| Put/Get | Write then read back the same ID and keyspace |
| Put returns old value | Write twice to the same key and verify the previous value |
| Delete | Delete an existing key and a non-existent key |
| Contains | Key present, key absent, empty keyspace |
| Keyspace | Same ID across two keyspaces does not collide |
| Count | Empty keyspace, populated keyspace, and after deletion |
| Entries | Iterate all entries, close iterator, and handle read errors |
| DeleteAllOf/Clear | Delete the exact scope and retain no stale entries |
| Query | Criteria, Sort, offset, limit, and count consistency |
| Lifecycle | destroy closes resources without unintentionally deleting persistent data |
| Concurrency | Concurrent writes, writes to the same ID, and reads during updates |

### Testing via KeyValueTemplate

After testing the primitives directly, create a KeyValueTemplate using the adapter and verify the metadata flow:

~~~java
KeyValueOperations operations =
    new KeyValueTemplate(new MemoryKeyValueAdapter());

Product product = new Product("P-100", "Keyboard");

operations.insert(product);

Product loaded = operations.findById("P-100", Product.class)
    .orElseThrow();

assertEquals("Keyboard", loaded.getName());
~~~

This snippet illustrates how the template uses entity metadata to locate the keyspace and ID. In real tests, use a fresh adapter instance or clean up data between tests to avoid execution-order dependencies.

### Testing QueryEngine

If the adapter extends AbstractKeyValueAdapter, test at least the following:

- A query with no matches returns an empty iterable.
- Criteria return the right set of entities.
- Sort uses the right direction and property.
- Offset and rows select the right slice of results.
- Count query equals the number of items returned by find.
- Null values and data types are handled according to the chosen semantics.

If using a native QueryEngine, add tests for translating queries from KeyValueQuery into native statements and verify edge conditions.

## 11. Common Mistakes

**Implementing directly but missing an interface method.** KeyValueAdapter has multiple overloads and extends DisposableBean. Read the API for the version in use and let the compiler verify the entire contract.

**Extending AbstractKeyValueAdapter while thinking the base class stores data.** The base class assists with queries and some typed operations; the subclass must still implement the storage primitives.

**QueryEngine incompatible with generated queries.** The engine must properly understand criteria, sort, and other information inside KeyValueQuery.

**Failing to isolate keyspaces when building physical keys.** Two entity types with the same ID can overwrite each other if the adapter ignores the keyspace.

**Returning an iterator without closing the cursor.** Backend resources may remain held after the caller finishes iterating.

**destroy deleting persistent data.** Bean lifecycle cleanup should release clients and resources, not wipe the store.

**Assuming put is always business-atomic.** An atomic put operation does not automatically make a contains-then-put sequence atomic.

**Passing raw backend errors directly to services.** Use exception translation so the application layer handles errors through a stable contract.

**Writing a custom adapter when KeySpaceStore suffices.** If the backend only needs to provide a Map per keyspace, you can leverage MapKeyValueAdapter instead of reimplementing the entire contract.

## 12. Self-Check

1. What role does KeyValueAdapter play between KeyValueTemplate and the storage backend?
2. Why does implementing KeyValueAdapter directly require more code?
3. Which operations does AbstractKeyValueAdapter handle via QueryEngine?
4. When extending AbstractKeyValueAdapter, which groups of storage operations must the subclass still implement?
5. Why must QueryEngine be compatible with the generated KeyValueQuery?
6. When should a native QueryEngine be used instead of the default engine?
7. Why must entries return a CloseableIterator?
8. Which resources should destroy release?
9. When can KeySpaceStore be used with MapKeyValueAdapter instead of a new adapter?
10. Why does contains followed by put not guarantee insert-if-absent under concurrent access?

**Suggested answers:** the adapter hides the storage API; direct implementation must handle the query contract and lifecycle itself; AbstractKeyValueAdapter delegates find/count via QueryEngine and provides typed get/delete; the subclass still implements put/get/delete, contains, count, entries, getAllOf, clear/deleteAllOf, and destroy; the engine must understand criteria/sort/limit; use a native engine when the backend has its own query capability; CloseableIterator allows closing cursors; destroy closes clients/pools/executors; KeySpaceStore fits when the backend can be represented as a Map per keyspace; contains followed by put are two operations that can be interleaved by another request.

## References

- [KeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [AbstractKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [QueryEngine API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/QueryEngine.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Template API – Spring Data KeyValue](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)

## Conclusion

Implementing KeyValueAdapter directly gives full control over the entire contract, including queries and lifecycle, but requires implementing and testing more operations yourself. Extending AbstractKeyValueAdapter lets you reuse QueryEngine for find/count and typed overloads so the subclass can focus on storage primitives. Choose based on the backend's query capabilities, ensure keyspace and ID are mapped consistently, manage iterators and resources according to their lifecycle, and test the adapter through both the low-level contract and KeyValueTemplate.
