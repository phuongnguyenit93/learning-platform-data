# Implementing put, get, contains, and delete by Key and Keyspace

A `KeyValueAdapter` is the bridge between the Spring Data KeyValue abstraction and a specific storage mechanism. When building a custom adapter, the four foundational operations that must be clearly defined are `put`, `get`, `contains`, and `delete`. Each operation receives an ID along with a keyspace name to locate an entry. Thus, the logical address of data is the **(keyspace, ID)** pair, not the ID alone.

For example, a product with ID `42` in the `products` keyspace and a customer with ID `42` in the `customers` keyspace are two independent entries. The adapter must maintain this separation, consistently define the result when a key does not exist, and handle concurrent multi-threaded access safely.

## 1. Role of KeyValueAdapter

Spring Data KeyValue separates responsibilities into layers:

- **Entity and mapping metadata:** determines the object type, `@Id` property, and keyspace.
- **`KeyValueTemplate`:** provides an object-level API and coordinates KeyValue components.
- **`KeyValueAdapter`:** executes storage operations at the ID, value, and keyspace level.
- **Backend:** where data resides, such as an in-memory Map or an application-integrated store.

The adapter is a low-level abstraction. It should not enforce business rules for `Product`, `Customer`, or other entities on its own. Its job is to fulfill the storage contract for the keyspace and ID passed to it.

The core operations of `KeyValueAdapter` have the form:

```java
Object put(Object id, Object item, String keyspace);
Object get(Object id, String keyspace);
boolean contains(Object id, String keyspace);
Object delete(Object id, String keyspace);
```

The interface also includes collection-management operations such as `getAllOf`, `deleteAllOf`, `clear`, and `destroy`. When implementing the interface, you must satisfy the entire contract of the Spring Data KeyValue version used by your project.

## 2. Data Model by Keyspace and ID

A simple way to implement this is using nested Maps:

```text
store
├── products
│   ├── 42 -> Product(...)
│   └── 43 -> Product(...)
└── customers
    └── 42 -> Customer(...)
```

The outer Map maps a keyspace name to an inner Map. The inner Map maps an ID to a value. This organization keeps the two identifier dimensions separate without concatenating keyspace and ID into a single string.

| Keyspace | ID | Value | Entry |
|---|---|---|---|
| `products` | `42` | Product A | `(products, 42)` |
| `products` | `43` | Product B | `(products, 43)` |
| `customers` | `42` | Customer A | `(customers, 42)` |

If combining keyspace and ID into a string, such as `keyspace + ":" + id`, explicit escaping or encoding rules are required. Otherwise, a delimiter appearing inside an ID can cause collisions. Nested Maps keep the two components separate and are therefore easier to control.

## 3. Contract of the Four Operations

### 3.1. put — Insert or Replace a Value

`put(id, item, keyspace)` stores the value at the entry identified by keyspace and ID. With `Map.put`-like semantics, if the entry already exists, the new value replaces the old value and the previous value is returned. If the entry does not exist yet, the value is added and the return value is `null`.

Example:

```java
adapter.put("42", product, "products");
```

This operation affects only `(products, 42)`. An entry `(customers, 42)` remains unchanged.

### 3.2. get — Read a Value

`get(id, keyspace)` returns the value currently stored at the corresponding entry. If the keyspace or ID does not exist, the adapter returns `null` according to standard KeyValue adapter semantics.

```java
Object value = adapter.get("42", "products");
```

Because `null` is commonly used to represent "not found", the implementation should clearly define whether null values are allowed to be stored. The example below rejects null values so that the result of `get` is never ambiguous between "entry absent" and "entry with null value".

### 3.3. contains — Check Presence

`contains(id, keyspace)` returns `true` if the entry exists, even if the value may have a special backend representation. For an implementation that rejects null values, `contains` is an explicit presence check without reading and processing the object.

```java
boolean exists = adapter.contains("42", "products");
```

`contains` checks only within the supplied keyspace. The same ID in another keyspace does not make this query return `true`.

### 3.4. delete — Remove an Entry

`delete(id, keyspace)` removes the corresponding entry and returns the removed value. If the entry does not exist, the return value is `null`.

```java
Object removed = adapter.delete("42", "products");
```

This operation does not delete entries with the same ID in other keyspaces. Deleting an entire keyspace is the responsibility of a separate operation such as `deleteAllOf(keyspace)`.

## 4. Implementing an Adapter Based on ConcurrentHashMap

The following example implements the four main operations and the remaining store-management methods. Using `ConcurrentHashMap` protects individual operations on each Map under the concurrent structure's contract; it does not create transactions across multiple combined operations.

```java
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

import org.springframework.data.keyvalue.core.KeyValueAdapter;

public final class ConcurrentMapKeyValueAdapter implements KeyValueAdapter {

    private final ConcurrentMap<String, ConcurrentMap<Object, Object>> store =
            new ConcurrentHashMap<>();

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        return keyspace(keyspace).put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? null : values.get(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values != null && values.containsKey(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? null : values.remove(id);
    }

    @Override
    public Collection<?> getAllOf(String keyspace) {
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        return values == null ? List.of() : List.copyOf(values.values());
    }

    @Override
    public void deleteAllOf(String keyspace) {
        ConcurrentMap<Object, Object> values = store.get(requireKeyspace(keyspace));
        if (values != null) {
            values.clear();
        }
    }

    @Override
    public void clear() {
        store.clear();
    }

    @Override
    public void destroy() {
        clear();
    }

    private ConcurrentMap<Object, Object> keyspace(String name) {
        return store.computeIfAbsent(
                requireKeyspace(name),
                ignored -> new ConcurrentHashMap<>()
        );
    }

    private String requireKeyspace(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");
        if (keyspace.isBlank()) {
            throw new IllegalArgumentException("keyspace must not be blank");
        }
        return keyspace;
    }
}
```

The implementation applies several intentional policies:

- Null or blank keyspaces are rejected.
- Null IDs and null values are rejected.
- Reading/deleting in an uncreated keyspace returns `null`; `contains` returns `false`.
- `getAllOf` returns a snapshot that does not expose internal store mutation.
- `deleteAllOf` clears entries in one keyspace; `clear` clears all keyspaces.
- `destroy` frees the in-memory data of this adapter.

This is an illustrative implementation for an in-memory store. When implementing a production adapter, check the interface signatures against your Spring Data KeyValue version and adapt the lifecycle policy to actual resource-ownership requirements.

## 5. Why Use Nested Maps Instead of a Single Map?

A single Map with composite keys can be used, but nested Maps clarify namespaces and simplify per-keyspace operations:

- `get` and `contains` access the keyspace's sub-Map first.
- `deleteAllOf` only needs to clear the corresponding sub-Map's contents.
- `getAllOf` returns only values in a single keyspace.
- Two entities with the same ID in different keyspaces never collide.

For off-heap or external backends, the physical representation may differ. The adapter may encode the keyspace into a prefix, column family, collection, or backend namespace. What matters is that observable semantics still distinguish keyspace and ID.

## 6. Testing the Four Core Operations

Tests should verify both return values and post-operation state:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

class ConcurrentMapKeyValueAdapterTest {

    private ConcurrentMapKeyValueAdapter adapter;

    @BeforeEach
    void setUp() {
        adapter = new ConcurrentMapKeyValueAdapter();
    }

    @Test
    void putsGetsChecksAndDeletesWithinKeyspace() {
        Object product = new Object();

        assertNull(adapter.put("42", product, "products"));
        assertTrue(adapter.contains("42", "products"));
        assertSame(product, adapter.get("42", "products"));
        assertSame(product, adapter.delete("42", "products"));
        assertFalse(adapter.contains("42", "products"));
        assertNull(adapter.get("42", "products"));
    }

    @Test
    void sameIdInDifferentKeyspacesIsIndependent() {
        Object product = new Object();
        Object customer = new Object();

        adapter.put("42", product, "products");
        adapter.put("42", customer, "customers");

        assertSame(product, adapter.get("42", "products"));
        assertSame(customer, adapter.get("42", "customers"));

        adapter.delete("42", "products");

        assertFalse(adapter.contains("42", "products"));
        assertTrue(adapter.contains("42", "customers"));
    }

    @Test
    void putReplacesExistingValueAndReturnsPreviousValue() {
        Object first = new Object();
        Object second = new Object();

        assertNull(adapter.put("42", first, "products"));
        assertSame(first, adapter.put("42", second, "products"));
        assertSame(second, adapter.get("42", "products"));
    }
}
```

These tests target the adapter directly and do not require starting a full Spring context. When integrating with `KeyValueTemplate`, add integration tests to verify that the template passes the expected ID, keyspace, and entity value down to the adapter.

## 7. Integrating the Adapter with KeyValueTemplate

In a Spring application, register the adapter and template as beans so the container manages their lifecycles and dependencies:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter keyValueAdapter() {
        return new ConcurrentMapKeyValueAdapter();
    }

    @Bean
    KeyValueTemplate keyValueTemplate(KeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

`KeyValueTemplate` uses the adapter to execute operations according to entity metadata. From the service layer, prefer calling the template or repository rather than calling `put`/`delete` directly on the adapter; this keeps ID mapping, keyspace resolution, and the template's integration hooks at the proper boundary.

Enabling repositories for a custom adapter depends on the repository registrar/configuration extension the application uses. `@EnableMapRepositories` is for the built-in Map store; do not assume that annotation configures repositories for every custom adapter automatically. If building a complete store module, provide an appropriate repository configuration or use the template directly.

## 8. Key and Value Rules to Standardize

An adapter needs to clearly define the following rules:

**IDs must be stable.** If an ID is a custom object used as a Map key, `equals()` and `hashCode()` must be consistent. Do not mutate fields participating in `hashCode()` after the object has been stored as a key.

**ID types must be consistent.** `42` as `Integer`, `42L` as `Long`, and `"42"` as `String` can be distinct keys. Do not rely on implicit conversion to treat them as equivalent.

**Keyspaces must be normalized.** Decide whether keyspaces are case-sensitive, whether whitespace is allowed, and apply one consistent rule across all operations.

**Nulls need a clear policy.** If `get` returns null when no entry exists, rejecting null values avoids ambiguity. If the backend must store null, an extra presence state or a wrapper must be used to distinguish them clearly.

**Values may be mutable.** A Map adapter holds references to objects; mutating an object after `get` can alter state in the store without going through `put`. Serialized/copying backends can have different semantics. Decide explicitly whether the adapter stores references or snapshots.

## 9. Concurrency and Atomicity Limits

`ConcurrentHashMap` makes single operations like `get`, `put`, `containsKey`, and `remove` safer under multi-threaded access. However, it does not automatically make a sequence of operations atomic.

Example that does not guarantee uniqueness:

```java
if (!adapter.contains("42", "products")) {
    adapter.put("42", product, "products");
}
```

Two threads can both observe that the key does not yet exist before either thread executes `put`. If an insert-only-if-absent operation is required, the adapter should expose a dedicated atomic operation or rely on a corresponding backend primitive. The basic `contains` then `put` interface does not create check-and-set on its own.

Similarly, `deleteAllOf` and `clear` are not transactions. While clearing a keyspace, another thread may continue writing entries. If a consistent snapshot or blocking concurrent writes during clear is required, add synchronization appropriate for the requirements and multi-instance scope.

Map thread-safety also does not protect fields inside value objects. If multiple threads receive the same reference and mutate the entity, design immutable values, copy on read/write, or synchronize at the business layer.

## 10. Lifecycle and Data Durability

The example adapter keeps data in the JVM heap. When the context closes and the bean is destroyed, `destroy()` calls `clear()` to release data managed by the adapter. Data is also lost when the process stops or restarts.

If a custom adapter connects to an out-of-process backend, `destroy()` must close resources owned by the adapter such as clients or connection pools. Do not close a client managed by another bean or shared elsewhere if the adapter does not own it.

Implementing `KeyValueAdapter` does not provide transactions, persistence, replication, or backups by itself. Those are responsibilities of the backend and adapter configuration. When replacing the Map with a durable backend, verify the semantics of `put`, `delete`, connection errors, serialization, consistency, and durability.

## 11. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using only ID as a global key | Two entities in different keyspaces can overwrite each other | Address by both keyspace and ID. |
| Concatenating keyspace/ID without encoding | Can produce colliding composite keys | Use nested Maps or rule-based encoding. |
| `get` returns null while still allowing null values | Cannot distinguish absent entry from null value | Reject null or add presence state. |
| `contains` then `put` to enforce uniqueness | Race condition between the two operations | Use an atomic operation or backend constraint. |
| Returning the inner Map directly from `getAllOf` | Callers can mutate the store outside the contract | Return a snapshot or controlled view. |
| Assuming ConcurrentHashMap provides transactions | Multi-step sequences can still interleave | Add synchronization/atomic operations or backend transactions. |
| Failing to close clients in `destroy` | Connection resource leaks | Close the exact resources owned by the adapter. |

## 12. Exercises and Checklist

**Exercise 1 — Four operations:** implement `put`, `get`, `contains`, `delete` and write tests for existing keys, missing keys, value replacement, and deletion.

**Exercise 2 — Independent keyspaces:** store a Product and a Customer with the same ID `42` in two keyspaces. Delete the Product and verify the Customer remains intact.

**Exercise 3 — Null policy:** test a null ID, blank keyspace, and null value. Document whether the adapter rejects or accepts each case.

**Exercise 4 — ID types:** store ID `42` as Integer, Long, and String; observe equals/hashCode semantics and define the normalization rule to use.

**Exercise 5 — Concurrency:** run multiple threads calling `contains` then `put` on the same key. Observe the race condition and propose an atomic operation.

**Exercise 6 — Template integration:** register the adapter and `KeyValueTemplate` as beans, then verify that entity metadata maps ID/keyspace properly down to the adapter.

- [ ] I understand where `KeyValueAdapter` fits in the Spring Data KeyValue architecture.
- [ ] I properly implement `put`, `get`, `contains`, and `delete` by `(keyspace, ID)`.
- [ ] I isolate identical IDs across different keyspaces.
- [ ] I explicitly define behavior for missing keys and null values.
- [ ] I keep IDs with stable `equals()`/`hashCode()`.
- [ ] I do not confuse thread-safe operations with transactions.
- [ ] I manage `getAllOf`, `deleteAllOf`, `clear`, and `destroy`.
- [ ] I test the adapter both standalone and integrated with the template.

A well-designed custom adapter maintains clean boundaries between keyspaces and IDs, defines consistent results for every operation, and explicitly controls policies around nulls, concurrency, and lifecycle. Once the four foundational operations work properly, `KeyValueTemplate` can rely on the adapter to deliver an entity-level API without needing to know details of the underlying storage structure.
