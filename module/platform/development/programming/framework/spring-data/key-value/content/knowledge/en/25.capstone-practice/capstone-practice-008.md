# Implementing a Minimal Adapter and Verifying the Storage Contract

A Spring Data KeyValue adapter bridges the `KeyValueTemplate`/repository abstraction and the underlying storage structure. The adapter accepts a keyspace, ID, and value, then translates them into backend operations. To implement a minimal adapter, you must uphold the contracts for reading, writing, deleting, iterating entries, counting data, and releasing resources, then test those operations both directly and through `KeyValueTemplate`.

This practice exercise builds `MemoryKeyValueAdapter` on `ConcurrentHashMap` to illustrate the contract. This implementation is intended for learning and single-JVM testing. When connecting Redis, a database, or a custom store, keep the same contract while replacing Map operations with the corresponding client/backend, and add semantics for serialization, errors, querying, concurrency, and lifecycle.

## 1. Where the Adapter Fits in the Architecture

Spring Data KeyValue provides an abstraction for key-value data structures. `KeyValueTemplate` interacts with `KeyValueAdapter`, while the adapter hides storage implementation details. Data is partitioned by keyspace; each entity is identified by an ID within that keyspace.

```mermaid
flowchart TB
    APP[Service / Application] --> TEMPLATE[KeyValueTemplate]
    REPO[Repository] --> TEMPLATE
    TEMPLATE --> ADAPTER[KeyValueAdapter]
    ADAPTER --> STORE[Native Store / Client]
    STORE --> DATA[(Keyspace + ID + Value)]
```

An operation such as `template.insert(session)` goes through the mapping context to resolve the ID and keyspace, then calls the adapter to write the value. On reads, the template obtains the ID/keyspace from metadata and asks the adapter for the value. The adapter should not enforce business rules such as whether a session has expired or whether a customer has access permission; those rules belong in the service/domain layer.

## 2. Reading the `KeyValueAdapter` Contract

`KeyValueAdapter` lives in package `org.springframework.data.keyvalue.core` and extends `DisposableBean`. This contract defines basic storage operations:

| Method | Meaning | Key Return Value |
| --- | --- | --- |
| `put(id, item, keyspace)` | Insert or replace value at ID in keyspace | Returns the previous value if it existed; `null` if absent. |
| `get(id, keyspace)` | Read value by ID | Returns `null` if no entry exists. |
| `contains(id, keyspace)` | Check if ID exists in keyspace | Returns `true` or `false`. |
| `delete(id, keyspace)` | Remove an entry | Returns the deleted value or `null` if not found. |
| `getAllOf(keyspace)` | Retrieve all values in keyspace | Returns an empty iterable if the keyspace has no data. |
| `entries(keyspace)` | Iterate ID/value pairs in keyspace | Returns `CloseableIterator<Map.Entry<Object,Object>>`. |
| `count(keyspace)` | Count entries in keyspace | Returns the count as a `long`. |
| `deleteAllOf(keyspace)` | Delete all entries in one keyspace | Does not delete other keyspaces. |
| `clear()` | Delete all data managed by the adapter | Scoped to all keyspaces in the adapter. |
| `destroy()` | End adapter lifecycle | Inherited from `DisposableBean`; used to release resources. |

The `id` and `keyspace` parameters must be non-null. `put` returns the old value; `get` and `delete` return `null` if not found. `entries` must provide a closeable iterator because backend adapters may hold cursors, connections, or resources during iteration.

## 3. Why Extend `AbstractKeyValueAdapter`?

`AbstractKeyValueAdapter` is a base class implementing part of the contract and holding a `QueryEngine` to execute criteria-based queries and counts. It already provides typed overloads such as `get(id, keyspace, type)`, `delete(id, keyspace, type)`, `find(query, keyspace, type)`, and `count(query, keyspace)`.

The default constructor uses the base class's default query engine. When no engine is passed, the Javadoc states it defaults to `SpelQueryEngine`. Consequently, a subclass adapter only needs to focus on foundational storage operations, while filtering/sorting for `KeyValueQuery` is delegated by the base class to the query engine.

The storage operations a subclass adapter needs to implement are:

- `put`, `get`, `delete`, and `contains` by ID/keyspace.
- `getAllOf` and `entries` to read data within a keyspace.
- `count(keyspace)` and `deleteAllOf(keyspace)`.
- `clear()` and `destroy()` for adapter-wide cleanup and lifecycle.

If the backend has a native query API, you can pass a suitable `QueryEngine` to `AbstractKeyValueAdapter`'s constructor. In that case, the query engine must understand the criteria created by the repository query creator or `KeyValueQuery`. Never pair a `QueryCreator` producing one criteria type with a `QueryEngine` that only understands another.

## 4. Designing the Store for a Minimal Adapter

We need an outer Map to look up keyspaces and an inner Map to look up entries by ID:

```java
ConcurrentMap<String, ConcurrentMap<Object, Object>> keyspaces;
```

Each keyspace has its own Map:

```text
keyspaces
├── "sessions" -> { "s-101" -> Session, "s-102" -> Session }
└── "carts"    -> { "c-201" -> Cart }
```

The example uses `ConcurrentHashMap` at both levels so basic Map operations can be called concurrently by multiple threads within the same JVM. That does not turn read-modify-write sequences into transactions and does not share data across multiple JVMs.

## 5. Implementing `MemoryKeyValueAdapter`

The code below implements the storage contract using Maps. `getAllOf` and `entries` create in-memory snapshots so the iterator does not depend on the lifecycle of an external cursor. For large backends, avoid copying all data; return a streaming iterator and release the cursor in `close()`.

```java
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

    private ConcurrentMap<Object, Object> keyspace(String name) {
        Objects.requireNonNull(name, "keyspace must not be null");
        return keyspaces.computeIfAbsent(name, ignored -> new ConcurrentHashMap<>());
    }

    @Override
    public Object put(Object id, Object item, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(item, "item must not be null");
        return keyspace(keyspace).put(id, item);
    }

    @Override
    public Object get(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? null : values.get(id);
    }

    @Override
    public Object delete(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? null : values.remove(id);
    }

    @Override
    public boolean contains(Object id, String keyspace) {
        Objects.requireNonNull(id, "id must not be null");
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values != null && values.containsKey(id);
    }

    @Override
    public Iterable<Object> getAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? List.of() : new ArrayList<>(values.values());
    }

    @Override
    public CloseableIterator<Map.Entry<Object, Object>> entries(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        List<Map.Entry<Object, Object>> snapshot = new ArrayList<>();

        if (values != null) {
            values.forEach((id, value) -> snapshot.add(
                    new AbstractMap.SimpleImmutableEntry<>(id, value)));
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
                // In-heap snapshot holds no external connection or cursor.
            }
        };
    }

    @Override
    public long count(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        return values == null ? 0L : values.size();
    }

    @Override
    public void deleteAllOf(String keyspace) {
        Objects.requireNonNull(keyspace, "keyspace must not be null");

        Map<Object, Object> values = keyspaces.get(keyspace);
        if (values != null) {
            values.clear();
        }
    }

    @Override
    public void clear() {
        keyspaces.values().forEach(Map::clear);
        keyspaces.clear();
    }

    @Override
    public void destroy() {
        clear();
    }
}
```

This adapter chooses a policy of disallowing `null` values because `ConcurrentHashMap` does not permit null. This is a limitation of this specific implementation; when writing an adapter for another backend, explicitly specify whether null means deletion, an empty value, or an input error, and map it consistently.

## 6. Understanding the Implementation Decisions

**Creating keyspaces on demand.** `computeIfAbsent` creates a Map for a keyspace on the first write. This avoids pre-creating every keyspace and ensures threads requesting the same keyspace get the same Map stored in the registry.

**`put` returns the old value.** The contract requires returning the previous object associated with the ID. Do not return the newly written object because callers may need to know whether existing data was overwritten.

**`get` and `delete` return null when missing.** Callers can distinguish missing entries from valid values. The implementation rejects null values to prevent ambiguity between missing and null value.

**`getAllOf` returns a snapshot.** A snapshot decouples caller iteration from the internal Map and prevents callers from mutating the backing store directly via the returned collection. In return, memory cost grows with the number of entries in the keyspace.

**`entries` returns a `CloseableIterator`.** A snapshot iterator holds no external resources, so `close()` is a no-op. Adapters connected to a database or server should hold the cursor/statement inside the iterator and close it in `close()`, even if the caller stops iterating early.

**`deleteAllOf` affects only one keyspace.** The method must not delete other data regions. Only `clear()` has adapter-wide scope.

**`destroy` releases adapter-owned resources.** The in-memory example calls `clear()` to free its own Maps. Adapters using external clients or connection pools should close resources they own; if a client is shared and managed by another bean, do not close borrowed resources.

The snapshot in `getAllOf`/`entries` is shallow: the list and `Map.Entry` instances do not change with the Map after creation, yet value objects still point to the same references. The implementation also has atomicity only for per-key Map operations provided by `ConcurrentHashMap`. `deleteAllOf` and `clear` do not create transactions or atomic barriers across concurrent writes; if multiple threads write and delete concurrently, the outcome depends on actual operation order.

## 7. Wiring the Adapter into `KeyValueTemplate`

`KeyValueTemplate` takes a `KeyValueAdapter` in its constructor. When the template is declared as a Spring bean, the container can also inject `ApplicationEventPublisher` through the `ApplicationEventPublisherAware` callback.

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

@Configuration
public class CustomKeyValueConfiguration {

    @Bean
    KeyValueAdapter memoryKeyValueAdapter() {
        return new MemoryKeyValueAdapter();
    }

    @Bean
    KeyValueOperations customKeyValueTemplate(KeyValueAdapter memoryKeyValueAdapter) {
        return new KeyValueTemplate(memoryKeyValueAdapter);
    }
}
```

A service can inject `KeyValueOperations` and operate through the template:

```java
import java.time.Instant;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String status;
    private Instant expiresAt;

    protected Session() {
    }

    public Session(String status, Instant expiresAt) {
        this.status = status;
        this.expiresAt = expiresAt;
    }

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }
    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }
    public Instant getExpiresAt() { return expiresAt; }
    public void setExpiresAt(Instant expiresAt) { this.expiresAt = expiresAt; }
}
```

```java
import java.time.Instant;
import java.util.Optional;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionStore {

    private final KeyValueOperations keyValues;

    public SessionStore(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Session create(Instant expiresAt) {
        return keyValues.insert(new Session("ACTIVE", expiresAt));
    }

    public Optional<Session> find(String id) {
        return keyValues.findById(id, Session.class);
    }

    public void update(Session session) {
        keyValues.update(session);
    }

    public void delete(String id) {
        keyValues.delete(id, Session.class);
    }
}
```

`insert` can assign an ID if the entity does not yet have one and the template has a suitable generator. `findById` returns `Optional`; `update` writes an entity that already has an identifier; `delete(id, type)` deletes by ID and entity metadata. The adapter receives only the keyspace/ID/value resolved by the template.

## 8. Queries and the Role of `QueryEngine`

`AbstractKeyValueAdapter` executes criteria-based queries and counts via `QueryEngine`. With the default constructor, the base class's default query engine is SpEL. The following example runs on `Session` because the class provides getters/setters for the `status` property:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");

Iterable<Session> activeSessions = keyValues.find(query, Session.class);
long activeCount = keyValues.count(query, Session.class);
```

With Maps or small adapters, scanning all values to evaluate SpEL works fine. With large backends, that approach can pull all data into the application and incur heavy network/memory cost. Production adapters should consider a custom `QueryEngine` to translate criteria into native queries, leveraging backend indexes and pagination.

When configuring repositories, make sure the query creator produces criteria understood by the query engine. For instance, `@EnableMapRepositories` is specifically configured for Map repositories and has its own default query creator; do not attach that annotation to a custom adapter and assume every query engine is compatible. Configure repository infrastructure and query creators to match the specific store.

## 9. Testing the Storage Contract Directly

Contract tests should verify each method at the adapter level independently of `KeyValueTemplate`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.Map;

import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.springframework.data.util.CloseableIterator;

class MemoryKeyValueAdapterTest {

    private final MemoryKeyValueAdapter adapter = new MemoryKeyValueAdapter();

    @AfterEach
    void cleanUp() throws Exception {
        adapter.destroy();
    }

    @Test
    void putGetContainsCountAndDeleteFollowTheContract() {
        assertThat(adapter.put("s-1", "ACTIVE", "sessions")).isNull();
        assertThat(adapter.get("s-1", "sessions")).isEqualTo("ACTIVE");
        assertThat(adapter.contains("s-1", "sessions")).isTrue();
        assertThat(adapter.count("sessions")).isEqualTo(1L);

        assertThat(adapter.put("s-1", "CLOSED", "sessions"))
                .isEqualTo("ACTIVE");
        assertThat(adapter.get("s-1", "sessions")).isEqualTo("CLOSED");

        assertThat(adapter.delete("s-1", "sessions")).isEqualTo("CLOSED");
        assertThat(adapter.get("s-1", "sessions")).isNull();
        assertThat(adapter.delete("missing", "sessions")).isNull();
        assertThat(adapter.count("sessions")).isZero();
    }

    @Test
    void deleteAllOfOnlyRemovesTheRequestedKeyspace() {
        adapter.put("s-1", "ACTIVE", "sessions");
        adapter.put("c-1", "OPEN", "carts");

        adapter.deleteAllOf("sessions");

        assertThat(adapter.count("sessions")).isZero();
        assertThat(adapter.get("c-1", "carts")).isEqualTo("OPEN");
    }

    @Test
    void entriesCanBeConsumedAndClosed() throws Exception {
        adapter.put("s-1", "ACTIVE", "sessions");

        try (CloseableIterator<Map.Entry<Object, Object>> entries =
                     adapter.entries("sessions")) {

            assertThat(entries.hasNext()).isTrue();
            assertThat(entries.next().getKey()).isEqualTo("s-1");
            assertThat(entries.hasNext()).isFalse();
        }
    }

    @Test
    void clearRemovesEveryKeyspace() {
        adapter.put("s-1", "ACTIVE", "sessions");
        adapter.put("c-1", "OPEN", "carts");

        adapter.clear();

        assertThat(adapter.count("sessions")).isZero();
        assertThat(adapter.count("carts")).isZero();
    }
}
```

These tests verify the sequential contract. If the adapter promises multi-thread support, add contention tests on the same key and across multiple keys; if the adapter connects to a remote backend, add tests for connection failures, timeouts, serialization, and retries. Concurrency tests should not assert transactions or atomicity unless the backend provides those semantics.

## 10. Testing the Contract Through `KeyValueTemplate`

An integration test verifies that the template can use the adapter to insert, read, query, and delete entities:

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Instant;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

class MemoryKeyValueTemplateTest {

    @Test
    void templateUsesTheCustomAdapterForEntityOperations() {
        MemoryKeyValueAdapter adapter = new MemoryKeyValueAdapter();
        KeyValueTemplate template = new KeyValueTemplate(adapter);

        try {
            Session inserted = template.insert(
                    new Session("ACTIVE", Instant.parse("2026-12-01T00:00:00Z")));

            assertThat(inserted.getId()).isNotBlank();
            assertThat(template.findById(inserted.getId(), Session.class))
                    .contains(inserted);

            KeyValueQuery<String> query = new KeyValueQuery<>("status == 'ACTIVE'");
            assertThat(template.find(query, Session.class)).hasSize(1);
            assertThat(template.count(query, Session.class)).isEqualTo(1L);

            assertThat(template.delete(inserted.getId(), Session.class))
                    .isNotNull();
            assertThat(template.findById(inserted.getId(), Session.class))
                    .isEmpty();
        } finally {
            adapter.destroy();
        }
    }
}
```

This test uses `AbstractKeyValueAdapter`'s default SpEL query engine. If switching to a native query engine, adapt criteria and tests to the new engine's contract. When the adapter is managed by a Spring container, let the container invoke lifecycle callbacks; tests that instantiate the adapter manually should clean up in `finally` or `@AfterEach`.

## 11. Contract Checklist Before Using an Adapter

| Check Area | Questions to Answer |
| --- | --- |
| Identity | Must IDs be non-null? Which ID types does the backend support? Are IDs scoped by keyspace? |
| Keyspace | Are keyspaces partitioned independently? Does deleting one keyspace leave others intact? |
| Writes | Does `put` return the old value properly? Is overwriting allowed or must duplicates be rejected? |
| Reads | Does not-found return null or Optional at the appropriate abstraction? Does it distinguish missing from null value? |
| Deletes | Does `delete` return the removed value? Is deleting a non-existent ID safe? |
| Iteration | Do `getAllOf` and `entries` handle empty keyspaces? Is the iterator closed on early exit? |
| Counting | Are `count(keyspace)` and `count(query,keyspace)` consistent with query semantics? |
| Queries | Does the query engine support criteria generated by repositories? Does it push filtering/sorting to the backend? |
| Concurrency | Are per-key operations atomic? Are multi-step flows transactional? |
| Lifecycle | Does `destroy()` close only adapter-owned resources? Could it accidentally wipe shared data? |
| Errors | Are backend exceptions translated into appropriate `DataAccessException` types preserving the cause? |
| Durability | Does data survive restarts? Are backup/restore and replication available? |

## 12. Common Mistakes When Writing a Custom Adapter

| Symptom | Cause | Fix |
| --- | --- | --- |
| Template query always returns empty even though `get` works | `getAllOf` returns wrong keyspace or query engine cannot inspect values | Verify keyspace mapping, `getAllOf`, and criteria types. |
| `put` fails to return old value | Implementation returns newly written item instead of previous `Map.put`/upsert result | Return the true previous value per backend contract. |
| `entries` leaks connections | Iterator holds a cursor but `close()` does not release resources | Close cursors/statements inside `CloseableIterator.close()`. |
| `deleteAllOf` wipes unrelated data | Implementation clears the entire store | Delete only the keyspace specified by the parameter. |
| `count(query)` disagrees with `find(query)` | Query engine and counting logic use different criteria/semantics | Share the same query engine or implement equivalent native count. |
| Repository starts up but queries fail | Query creator and query engine are incompatible | Configure a matching query creator/engine pair for the store. |
| Adapter works single-threaded but breaks under concurrent requests | Map/store is not thread-safe or read-modify-write is non-atomic | Define concurrency scope and use appropriate backend primitives. |
| Data vanishes when closing context | `destroy()` clears the store or backend is memory-only | Define lifecycle and persistence requirements clearly. |
| Native exceptions leak to service layer | Exception translation not configured | Use a `PersistenceExceptionTranslator` suited to the backend. |

## 13. From Illustrative Adapter to Production Adapter

`MemoryKeyValueAdapter` above illustrates the contract with an in-heap Map. When moving to a real backend, add the following:

1. **Key encoding:** define how keyspace and ID combine into a native key; avoid collisions between two keyspaces or IDs containing delimiter characters.
2. **Serialization:** define format, schema versioning, class mapping, and handling of incompatible data after upgrades.
3. **Query engine:** translate criteria to native queries or explicitly restrict supported queries; avoid fetching all data if the store supports server-side filtering.
4. **Pagination/sorting:** define stable sorting, limits, and cursor/offset semantics; do not assume the backend shares Map semantics.
5. **Atomicity:** document which operations are atomic per key and which support transactions or compare-and-set.
6. **TTL/lifecycle:** clarify whether TTL belongs to values, keyspaces, or the backend; do not conflate expiration with `destroy()`.
7. **Exception translation:** map timeout, connection, serialization, and constraint errors to `org.springframework.dao` exceptions while preserving the root cause.
8. **Observability:** measure latency, error counts, timeouts, retries, and entry counts without logging sensitive payloads.
9. **Resource ownership:** specify whether the adapter owns the client or borrows a Spring-managed client; close owned resources in `destroy()`.
10. **Durability:** verify persistence, replication, backup, restore, and failover behavior against business requirements.

Not every backend supports every capability. An adapter may implement the CRUD contract without supporting complex queries or transactions. Publish capability limits clearly so services do not rely on guarantees the backend cannot provide.

## 14. Layered Testing Plan

| Layer | Objective | Example Tests |
| --- | --- | --- |
| Adapter unit tests | Verify semantics of each method | Put/get/delete/contains/count/entries/clear/deleteAllOf. |
| Contract tests | Run the same test suite across multiple adapters | Same suite executed against Map adapter and backend adapter. |
| Template integration | Verify mapping and queries | Insert, generated ID, findById, query, count, delete. |
| Repository integration | Verify repository factory/query creator | CRUD, derived queries, sorting, and pagination declared as supported by the adapter. |
| Backend integration | Verify native behavior | Serialization, TTL, timeouts, reconnect, atomic updates, transactions. |
| Operational tests | Verify lifecycle and recovery | Restarts, failover, backup/restore, resource cleanup. |

A strong contract test suite verifies identical behavior across multiple implementations. Do not test an adapter class solely with mocks of itself; include at least one test going through `KeyValueTemplate` to confirm the adapter integrates properly with mapping and the query engine.

## 15. Capstone Completion Checklist

- Adapter properly implements `KeyValueAdapter` or extends `AbstractKeyValueAdapter`.
- ID and keyspace are validated before calling the backend.
- `put` returns the old value; `get`/`delete` return null when missing.
- `getAllOf` and `entries` handle empty keyspaces.
- `CloseableIterator` releases resources when closed by the caller.
- `count`, `deleteAllOf`, and `clear` operate with exact scope.
- `destroy` releases only resources owned by the adapter.
- Query engine understands criteria sent by template/repository.
- Both direct contract tests and `KeyValueTemplate` integration tests exist.
- Concurrency tests exist if the adapter advertises multi-thread support.
- Serialization, exception translation, and lifecycle tests exist for out-of-process backends.
- Adapter transaction, consistency, and durability limitations are documented.

A minimal adapter is more than a Map wrapper. It must honor `KeyValueAdapter` semantics so `KeyValueTemplate` can rely on a single contract when swapping backends. Extending `AbstractKeyValueAdapter` reuses the query engine; contract tests verify storage operations; integration tests via the template verify that mapping and queries actually work. When moving to a production backend, expand testing to native queries, errors, concurrency, lifecycle, and data durability.

## References

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `AbstractKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/AbstractKeyValueAdapter.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data Commons — `CloseableIterator` API](https://docs.spring.io/spring-data/commons/reference/api/java/org/springframework/data/util/CloseableIterator.html)
- [Spring Data KeyValue — Map Repositories](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/repository/map-repositories.html)
