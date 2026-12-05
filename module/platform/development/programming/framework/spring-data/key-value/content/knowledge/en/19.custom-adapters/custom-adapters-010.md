# Building a Contract Test Suite for a New Adapter

When implementing a new `KeyValueAdapter`, you must prove that the adapter conforms to the same behavioral contract expected by `KeyValueTemplate` and repositories. A contract test suite gathers those checks into a reusable abstract test class. Each concrete adapter only needs to supply an adapter factory and query configuration matching its backend; all CRUD, keyspace, counting, entry iteration, querying, and cleanup tests will then run against the new implementation.

Contract tests catch behavioral discrepancies before the adapter is used in an application. For example, a backend might read correctly by ID yet accidentally leak data between two keyspaces, return the wrong previous value on overwrite, or fail to close iterators. Such bugs often stay hidden if you only test a simple `save()`/`findById()` flow.

## 1. The Contract Published by `KeyValueAdapter`

`KeyValueAdapter` in package `org.springframework.data.keyvalue.core` is the abstraction hiding specific storage details. This interface extends `DisposableBean` and defines keyspace/key-level operations:

| Method | Behavior to verify |
| --- | --- |
| `put(id, item, keyspace)` | Write the item by ID in the keyspace and return the item previously associated with that ID. |
| `get(id, keyspace)` | Read the item by ID; return `null` when no entry exists. |
| `contains(id, keyspace)` | Indicate whether the ID exists in the keyspace. |
| `delete(id, keyspace)` | Delete the entry and return the removed item; return `null` if not found. |
| `getAllOf(keyspace)` | Retrieve every item in the keyspace; return an empty collection when the keyspace has no items. |
| `entries(keyspace)` | Iterate key/value pairs via `CloseableIterator`. |
| `deleteAllOf(keyspace)` | Delete all items in the exact specified keyspace. |
| `clear()` | Delete all items managed by the adapter across all keyspaces. |
| `count(keyspace)` | Count the number of items in the keyspace. |
| `find(query, keyspace)` | Return items matching `KeyValueQuery` in the keyspace. |
| `count(query, keyspace)` | Count items matching the query in the keyspace. |
| `exists(query, keyspace)` | Indicate whether the query has at least one match; this is an interface default method. |

The interface also provides typed overloads such as `get(id, keyspace, type)`, `delete(id, keyspace, type)`, `getAllOf(keyspace, type)`, and `entries(keyspace, type)`. They help callers receive results in the expected type. When using `AbstractKeyValueAdapter`, several operations such as `find`, `count(query, ...)`, `get(..., type)`, and `delete(..., type)` are provided based on the query engine.

The `id`, `keyspace`, `query`, and `type` parameters are specified as non-null in their respective methods. The Javadoc for `put` explicitly states that `id` and `keyspace` must be non-null; the policy for `item == null` must be defined per concrete adapter/backend. The test suite should verify that the adapter rejects invalid inputs, but only assert an exact exception type if the project explicitly mandates that type.

## 2. Separating Contract Tests from Backend Details

A contract suite should test shared behavior, while fixtures and adapter creation belong to each implementation. Typical structure:

```text
src/test/java
└── ...
    ├── contract
    │   └── AbstractKeyValueAdapterContractTests.java
    └── adapter
        ├── MapKeyValueAdapterContractTest.java
        └── RedisKeyValueAdapterContractTest.java
```

`AbstractKeyValueAdapterContractTests` contains tests that can run against every adapter. Each concrete test class extends it and provides:

- A factory creating a fresh test adapter or an adapter pointing to a test-dedicated database/schema.
- A query factory creating `KeyValueQuery` in the language supported by the adapter's query engine.
- Resource and lifecycle configuration required by the backend, such as containers, database schemas, or clients.

Do not hardcode Redis-specific, SpEL-specific, or database-specific query syntax in the shared contract. The shared contract is that `find` and `count` must apply queries according to the semantics published by the adapter; how criteria are expressed can differ across query engines.

## 3. Creating an Abstract Contract Test with JUnit 5

The example below uses JUnit 5 and AssertJ. Each test gets its own keyspaces to avoid data dependencies from other tests. The factory must produce an isolated adapter; if the backend is a shared service, allocate a dedicated schema/database for the contract test run.

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.util.UUID;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

abstract class AbstractKeyValueAdapterContractTests {

    protected KeyValueAdapter adapter;
    protected String keyspace;
    protected String otherKeyspace;

    @BeforeEach
    void setUp() {
        adapter = createAdapter();

        String suffix = UUID.randomUUID().toString();
        keyspace = "adapter-contract-" + suffix;
        otherKeyspace = keyspace + "-other";
    }

    @AfterEach
    void tearDown() throws Exception {
        try {
            adapter.deleteAllOf(keyspace);
            adapter.deleteAllOf(otherKeyspace);
        } finally {
            adapter.destroy();
        }
    }

    protected abstract KeyValueAdapter createAdapter();

    protected abstract KeyValueQuery<?> queryByStatus(String status);
}
```

`destroy()` is called in `finally` to close adapter resources even if data cleanup fails. For adapters with clients/connection pools, the `destroy()` implementation must release the exact resources owned by the adapter. If the test backend is managed externally, let the test fixture close the backend on its own lifecycle.

Do not call `clear()` in `@AfterEach` on a shared backend because that wipes every keyspace in the adapter. Use unique per-test keyspaces and call `deleteAllOf` to clean up within scope. Store-wide `clear()` tests are kept separate and run only against a dedicated test backend.

## 4. Entity Fixture for Query Testing

The contract suite needs a simple value that can be serialized by the backend and queried by the query engine. Use a JavaBean instead of assuming every query engine accesses record accessors the same way:

```java
import java.io.Serializable;

public class ContractValue implements Serializable {

    private String status;
    private String label;

    public ContractValue() {
    }

    public ContractValue(String status, String label) {
        this.status = status;
        this.label = label;
    }

    public String getStatus() {
        return status;
    }

    public void setStatus(String status) {
        this.status = status;
    }

    public String getLabel() {
        return label;
    }

    public void setLabel(String label) {
        this.label = label;
    }
}
```

`KeyValueAdapter` stores `Object`, so the adapter does not necessarily need to know the `ContractValue` class. However, query engines or serializers may require metadata/JavaBean properties. For backends requiring specific constructors, mapping annotations, or serialization markers, the fixture can be adjusted inside the adapter's test module.

## 5. Testing `put`, `get`, `contains`, and Key Overwrites

`put` must return the old value if the ID already exists. The first write to a new ID typically returns `null`; subsequent writes return the previously associated value. Tests also verify that `get` and `contains` both reflect the new state:

```java
@Test
void putReturnsPreviousValueAndGetReturnsCurrentValue() {
    ContractValue first = new ContractValue("ACTIVE", "first");
    ContractValue second = new ContractValue("PAUSED", "second");

    assertThat(adapter.put("id-1", first, keyspace)).isNull();
    assertThat(adapter.contains("id-1", keyspace)).isTrue();
    assertThat(((ContractValue) adapter.get("id-1", keyspace)).getLabel())
            .isEqualTo("first");

    Object previous = adapter.put("id-1", second, keyspace);

    assertThat(((ContractValue) previous).getLabel()).isEqualTo("first");
    assertThat(((ContractValue) adapter.get("id-1", keyspace)).getLabel())
            .isEqualTo("second");
}

@Test
void missingIdIsNotPresentAndGetReturnsNull() {
    assertThat(adapter.contains("missing", keyspace)).isFalse();
    assertThat(adapter.get("missing", keyspace)).isNull();
}
```

These test methods are placed directly inside `AbstractKeyValueAdapterContractTests`, alongside `setUp()` and `tearDown()` from the previous section. Every concrete adapter class extending the abstract class will run them. If a backend deserializes objects into new instances, compare fields/contents instead of using `isSameAs` to demand the exact same object reference.

## 6. Testing Keyspace Isolation

The same ID can be used in two different keyspaces without overwriting data in the other keyspace. This is one of the most important checks because the adapter must partition keys by keyspace:

```java
@Test
void sameIdInDifferentKeyspacesIsIndependent() {
    adapter.put("shared-id", new ContractValue("ACTIVE", "session"), keyspace);
    adapter.put("shared-id", new ContractValue("PAUSED", "customer"), otherKeyspace);

    ContractValue first = (ContractValue) adapter.get("shared-id", keyspace);
    ContractValue second = (ContractValue) adapter.get("shared-id", otherKeyspace);

    assertThat(first.getLabel()).isEqualTo("session");
    assertThat(second.getLabel()).isEqualTo("customer");
    assertThat(adapter.count(keyspace)).isEqualTo(1);
    assertThat(adapter.count(otherKeyspace)).isEqualTo(1);
}
```

If the backend combines keyspace and ID into a single physical key, verify that the concatenation scheme cannot collide. For example, the string `a:b` must not accidentally collide across keyspace `a`/ID `b` and an empty keyspace/ID `a:b`. Use unambiguous delimiter encoding or a safe composite key structure.

## 7. Testing `delete` and Return Values

`delete(id, keyspace)` must return the removed item so callers can inspect or use it if needed. When the ID does not exist, the contract specifies returning `null`:

```java
@Test
void deleteReturnsRemovedValueAndMissingDeleteReturnsNull() {
    adapter.put("id-1", new ContractValue("ACTIVE", "to-delete"), keyspace);

    Object removed = adapter.delete("id-1", keyspace);

    assertThat(((ContractValue) removed).getLabel()).isEqualTo("to-delete");
    assertThat(adapter.contains("id-1", keyspace)).isFalse();
    assertThat(adapter.delete("id-1", keyspace)).isNull();
}
```

This test verifies both the return value and post-operation state. An adapter that only returns `true/false` or always returns `null` even after a successful deletion fails to satisfy the signature/behavior templates may rely on.

## 8. Testing `getAllOf`, `count`, and `entries`

Listing APIs must reflect the exact same dataset within a keyspace:

```java
import java.util.HashMap;
import java.util.Map;
import java.util.stream.StreamSupport;

import org.springframework.data.util.CloseableIterator;

@Test
void getAllOfCountAndEntriesDescribeTheSameKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("PAUSED", "two"), keyspace);

    assertThat(adapter.count(keyspace)).isEqualTo(2);
    assertThat(StreamSupport.stream(adapter.getAllOf(keyspace).spliterator(), false))
            .hasSize(2);

    Map<Object, String> labelsById = new HashMap<>();

    try (CloseableIterator<Map.Entry<Object, Object>> entries =
            adapter.entries(keyspace)) {
        while (entries.hasNext()) {
            Map.Entry<Object, Object> entry = entries.next();
            labelsById.put(entry.getKey(),
                    ((ContractValue) entry.getValue()).getLabel());
        }
    }

    assertThat(labelsById)
            .containsEntry("id-1", "one")
            .containsEntry("id-2", "two");
}
```

`entries` returns a `CloseableIterator`, so always close the iterator using try-with-resources. This is especially important for adapters reading database cursors or holding resources during iteration. Never assume the iterator is already closed simply because the loop finished.

When a keyspace is empty, `getAllOf` must return an empty collection, `count` must return `0`, `entries` must yield no elements, and `contains` must return `false`. Contract tests should verify both empty and populated states.

## 9. Testing Keyspace Deletion and Store-Wide Clearing

`deleteAllOf(keyspace)` must delete only entries in the specified keyspace; other keyspaces must remain intact. `clear()` deletes all objects managed by the adapter:

```java
@Test
void deleteAllOfRemovesOnlyTheRequestedKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), keyspace);
    adapter.put("id-3", new ContractValue("ACTIVE", "other"), otherKeyspace);

    adapter.deleteAllOf(keyspace);

    assertThat(adapter.count(keyspace)).isZero();
    assertThat(adapter.contains("id-3", otherKeyspace)).isTrue();
}

@Test
void clearRemovesEntriesFromEveryKeyspace() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), otherKeyspace);

    adapter.clear();

    assertThat(adapter.count(keyspace)).isZero();
    assertThat(adapter.count(otherKeyspace)).isZero();
}
```

The `clear()` test must run on a dedicated test adapter/database because it wipes all data visible to the adapter, not just the current test's keyspace. If the contract suite runs in parallel or shares an external database, provision a separate database/schema/container for this suite or disable parallel execution for destructive tests.

## 10. Testing the Query Engine and `exists`

`KeyValueAdapter` provides `find(query, keyspace)` and `count(query, keyspace)`. `exists(query, keyspace)` is a default method answering whether a query produces at least one match. Query grammar depends on `QueryEngine`, so the contract suite should ask implementations to supply a matching query fixture:

```java
@Test
void findCountAndExistsUseTheSameQueryCriteria() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);
    adapter.put("id-2", new ContractValue("ACTIVE", "two"), keyspace);
    adapter.put("id-3", new ContractValue("PAUSED", "three"), keyspace);

    KeyValueQuery<?> activeQuery = queryByStatus("ACTIVE");
    KeyValueQuery<?> missingQuery = queryByStatus("MISSING");

    assertThat(StreamSupport.stream(
            adapter.find(activeQuery, keyspace).spliterator(), false))
            .hasSize(2);
    assertThat(adapter.count(activeQuery, keyspace)).isEqualTo(2);
    assertThat(adapter.exists(activeQuery, keyspace)).isTrue();
    assertThat(adapter.exists(missingQuery, keyspace)).isFalse();
}
```

For adapters extending `AbstractKeyValueAdapter`, the query engine can handle `find` and `count(query, ...)`. If implementing `KeyValueAdapter` directly, ensure these two methods share consistent semantics: the count returned by `count(query, keyspace)` must equal the number of elements returned by `find(query, keyspace)` over unchanged data.

Example Map adapter using SpEL:

```java
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;
import org.springframework.data.map.MapKeyValueAdapter;

class MapKeyValueAdapterContractTest extends AbstractKeyValueAdapterContractTests {

    @Override
    protected KeyValueAdapter createAdapter() {
        return new MapKeyValueAdapter();
    }

    @Override
    protected KeyValueQuery<?> queryByStatus(String status) {
        return new KeyValueQuery<>("status == '" + status + "'");
    }
}
```

For backends using SQL, Redis commands, or a custom DSL, simply override `queryByStatus` to return the corresponding query. If a query engine does not support a feature, separate a capability test for that feature and document the limitation; never weaken the contract of core operations to hide an unsupported feature.

## 11. Testing Typed Overloads

In the current API, `KeyValueAdapter` provides default overloads to read/delete by `Class<T>` and list entries/values by type:

```java
@Test
void typedOverloadsReturnTheRequestedType() {
    adapter.put("id-1", new ContractValue("ACTIVE", "one"), keyspace);

    assertThat(adapter.get("id-1", keyspace, ContractValue.class))
            .isInstanceOf(ContractValue.class);
    assertThat(adapter.getAllOf(keyspace, ContractValue.class))
            .allMatch(ContractValue.class::isInstance);

    try (CloseableIterator<Map.Entry<Object, ContractValue>> entries =
            adapter.entries(keyspace, ContractValue.class)) {
        assertThat(entries.hasNext()).isTrue();
        assertThat(entries.next().getValue()).isInstanceOf(ContractValue.class);
    }

    ContractValue deleted = adapter.delete("id-1", keyspace, ContractValue.class);
    assertThat(deleted.getLabel()).isEqualTo("one");
}
```

These overloads do not replace `KeyValueTemplate` mapping tests; they only verify casting/return types at the adapter boundary. If a backend can store multiple types in the same keyspace, also test how the adapter filters or converts data by `type` according to the implementation's published contract.

## 12. Testing Invalid Inputs

The Javadoc specifies that arguments such as ID, keyspace, query, and type must not be null in their respective methods. Null-value policy must be defined per backend; for example, `ConcurrentHashMap` does not accept null values. The test suite should include precondition checks for required inputs:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

@Test
void rejectsNullIdentifier() {
    assertThatThrownBy(() -> adapter.get(null, keyspace))
            .isInstanceOf(RuntimeException.class);
}
```

The snippet above only illustrates asserting a failure; if you want a truly stable cross-adapter contract, standardize the exception type across your project's adapters and assert that exact type. The Javadoc `must not be null` specifies a precondition, without necessarily mandating that every implementation throw the exact same exception subtype. Do not force a backend to throw `IllegalArgumentException` if a valid implementation uses `Assert.notNull` and throws `IllegalArgumentException` or `NullPointerException` differently from the test's assumption.

Beyond null, you can test IDs of types unsupported by the backend, malformed keyspaces, unserializable values, or syntactically invalid queries. These tests belong to the extended contract of the concrete adapter; document the expected exception and recovery path.

## 13. Testing the `destroy()` Lifecycle

`KeyValueAdapter` extends `DisposableBean`, so the adapter has a `destroy()` callback to release resources. For adapters using a dedicated client, socket, cursor manager, executor, or connection pool, verify that this callback closes the exact resources owned by the adapter.

Example test using a resource spy/test double:

```java
@Test
void destroyClosesTheOwnedClient() throws Exception {
    RecordingStoreClient client = new RecordingStoreClient();
    KeyValueAdapter adapter = new CustomKeyValueAdapter(client);

    adapter.destroy();

    assertThat(client.isClosed()).isTrue();
}
```

`RecordingStoreClient` and the `CustomKeyValueAdapter(client)` constructor are hypothetical project fixtures. Replace them with a real client or appropriate test double. Do not assert that `destroy()` must delete persistent data; the lifecycle responsibility is releasing implementation resources, while backend data may still persist after the client closes.

If the adapter is Spring-managed, you can also test lifecycle behavior by closing an `ApplicationContext`. Avoid calling `destroy()` manually a second time after Spring has destroyed the bean unless the implementation explicitly documents that the callback is idempotent.

## 14. Testing Concurrency as a Separate Capability

`KeyValueAdapter` does not claim that every implementation is thread-safe. Therefore, do not put speculative concurrency tests into the shared contract if the backend does not publish that guarantee.

If an adapter promises that multiple threads can read/write concurrently, add a dedicated capability suite to test:

- Multiple threads writing distinct IDs without losing entries.
- Multiple threads reading the same ID during updates.
- Multiple threads writing the same ID under the published policy (last-writer-wins, compare-and-set, or optimistic locking).
- Whether increment/decrement or read-modify-write operations are atomic.
- What semantics iterators/queries have during concurrent writes.

Do not infer atomicity of a multi-step workflow merely because the backend uses a concurrent map or a thread-safe client. Tests must reflect the exact guarantees promised by the adapter, such as per-key atomicity, multi-key transactions, or eventual consistency.

## 15. Integration Testing Through `KeyValueTemplate` and Repositories

Contract tests directly on `KeyValueAdapter` do not verify that the full Spring Data stack works properly. Once adapter primitives pass, add a set of integration tests using `KeyValueTemplate` and repositories to verify:

- Entities with `@Id` and `@KeySpace` map properly.
- `insert`, `update`, `findById`, `findAll`, and `delete` pass the right ID/keyspace to the adapter.
- `IdentifierGenerator` is used when an entity lacks an ID if the template is configured with a generator.
- Query methods and `KeyValueQuery` translate to the query engine/backend.
- `KeyValueEvent`s are published properly when event types are enabled.
- The exception translator converts native backend errors into `DataAccessException` as configured.
- Repositories are registered in the right packages and use the intended `KeyValueTemplate` bean.

These checks belong in adapter/module integration tests rather than mixed into the `KeyValueAdapter`-level abstract contract test, because they depend on mapping context, template, repository registrar, event publisher, and translator.

## 16. Pre-Release Adapter Test Matrix

| Group | Minimum test cases | Goal |
| --- | --- | --- |
| Key-based CRUD | put/get/contains/delete, overwrites, missing ID | Accurate key semantics and return values. |
| Keyspace | Same ID in two keyspaces, deleteAllOf | No data leakage between logical regions. |
| Listing | getAllOf, entries, iterator close | Complete entries, accurate key/value, and iterator release. |
| Counting | count(keyspace), count(query, keyspace) | Counts consistent with stored data. |
| Querying | find, exists, typed overloads | Queries applied properly per supported engine. |
| Broad deletion | clear | Clears whole store; run only on isolated test backends. |
| Preconditions | null, invalid key/value, malformed query | Clear, diagnosable errors. |
| Lifecycle | destroy, closing client/connections | No resource leaks. |
| Concurrency | Only guarantees published by the adapter | Verify exact promised atomicity/thread-safety level. |
| Spring integration | Template, repository, mapping, events, exception translation | Confirm the adapter works across the full stack. |

## 17. Workflow for Running the Contract Suite on a New Adapter

1. Create the adapter implementation and identify the backend/test resources it requires.
2. Write a test class extending `AbstractKeyValueAdapterContractTests`.
3. Provide an isolated test adapter and uniquely namespaced keyspaces per test.
4. Provide query fixtures matching the adapter's query engine.
5. Run the contract suite first; fix the implementation if any shared behavior fails.
6. Run dedicated capability tests for advanced querying, concurrency, transactions, TTL, or persistence if the adapter advertises those capabilities.
7. Run integration tests via `KeyValueTemplate` and repositories.
8. Verify post-test cleanup and ensure the test backend retains no leaked data or resources.

Do not mark an adapter as contract-compliant just because happy-path insert/findById tests pass. At a minimum, verify keyspace isolation, return-value semantics, delete, count, queries, iterators, and lifecycle. For `clear()`, use a dedicated test environment because its deletion scope spans beyond a single keyspace.

## 18. Common Mistakes When Writing Contract Tests

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Sharing a fixed keyspace across all tests | Tests depend on execution order and leftover data | Generate unique namespaces or use dedicated databases. |
| Calling `clear()` during cleanup on a shared backend | Deletes data outside test scope | Clean up dedicated keyspaces; test clear only on isolated stores. |
| Comparing objects by reference identity | Tests fail when the backend deserializes into new objects | Compare fields/values or implement appropriate equals/hashCode. |
| Assuming SpEL-like query syntax for every adapter | Contract becomes tied to one query engine | Use an implementation-provided query factory. |
| Failing to close `CloseableIterator` | Backend cursor/connection leaks | Use try-with-resources. |
| Requiring every adapter to match Map thread-safety | Over-constrains contract beyond API guarantees | Separate concurrency into a capability suite. |
| Asserting `destroy()` must delete data | Confuses resource cleanup with persistence deletion | Assert resources are closed; test persistence separately. |
| Testing only the adapter without template/repository | Misses mapping, event, or translation bugs | Add integration tests for the full stack. |

## 19. Adapter Acceptance Checklist

- [ ] Adapter adheres to `put`, `get`, `contains`, and `delete` semantics.
- [ ] `put` returns the previous value; `delete` returns the removed value or null when absent.
- [ ] Identical IDs in two keyspaces do not overwrite each other.
- [ ] `getAllOf`, `entries`, and `count` reflect the same dataset.
- [ ] Iterators are closed properly.
- [ ] `deleteAllOf` deletes only one keyspace; `clear` wipes the entire store.
- [ ] `find`, `count(query)`, and `exists` are consistent under the published query engine.
- [ ] Typed overloads return the requested entity type.
- [ ] Preconditions and backend errors are handled clearly.
- [ ] `destroy()` releases adapter-owned resources.
- [ ] Concurrency tests match the exact guarantees of the adapter.
- [ ] Integration tests confirm `KeyValueTemplate` and repositories work properly.

A good contract test suite turns `KeyValueAdapter` into a verifiable boundary: a new adapter must preserve key, keyspace, query, and lifecycle semantics before being swapped into or added to an application. The shared contract suite protects foundational behavior; capability and integration tests verify backend-specific commitments. This organization makes it possible to add new adapters without rewriting every expectation for each implementation.

## References

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `AbstractKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Framework — `DisposableBean` API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/beans/factory/DisposableBean.html)
