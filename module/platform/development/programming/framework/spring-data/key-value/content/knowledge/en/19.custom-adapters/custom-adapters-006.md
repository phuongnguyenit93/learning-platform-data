# Distinguishing Store-Wide `clear` from Deleting One Keyspace

In Spring Data KeyValue, `KeyValueAdapter.clear()` and `KeyValueAdapter.deleteAllOf(keyspace)` have different deletion scopes. `clear()` deletes all objects managed by the adapter, including data across every keyspace. `deleteAllOf(keyspace)` deletes only the objects inside the specified keyspace. If you only want to delete a single entity, use `delete(id, keyspace)` on the adapter or the ID-based delete API on `KeyValueTemplate`/repository.

This distinction matters when one adapter serves multiple entity types. Accidentally calling `clear()` in a business flow can wipe out sessions, customers, feature flags, and data from other modules sharing the adapter. Choose the API that matches the exact scope of data to clean up.

## 1. Multi-Keyspace Model in a Single Adapter

A `KeyValueAdapter` hides the underlying storage structure. With `MapKeyValueAdapter`, the store is a Map structure holding nested sub-Maps by keyspace. You can picture it as:

```text
MapKeyValueAdapter
└── backing store
    ├── "sessions"
    │   ├── "session-101" -> Session(...)
    │   └── "session-102" -> Session(...)
    ├── "customers"
    │   ├── "customer-201" -> Customer(...)
    │   └── "customer-202" -> Customer(...)
    └── "feature-flags"
        ├── "checkout-v2" -> FeatureFlag(...)
        └── "new-search" -> FeatureFlag(...)
```

A keyspace is a logical region for grouping entries. An ID identifies a single entry inside that region. Therefore, the same adapter can manage multiple keyspaces and multiple repositories sharing a single backing store.

The two delete operations have the following scopes:

```text
deleteAllOf("sessions")
    -> deletes every entry in "sessions"
    -> preserves "customers" and "feature-flags"

clear()
    -> deletes every entry in every keyspace
    -> "sessions", "customers", "feature-flags" are all empty
```

## 2. `KeyValueAdapter.clear()` Deletes All Objects

`KeyValueAdapter` defines:

```java
void clear();
```

The method's contract is to delete all objects managed by the adapter. It takes no keyspace, ID, or entity type parameter, so the caller cannot narrow its scope via arguments. With `MapKeyValueAdapter`, this operation applies to the adapter's backing store and removes contents across every keyspace managed by that store.

Example using the adapter directly:

```java
import org.springframework.data.map.MapKeyValueAdapter;

MapKeyValueAdapter adapter = new MapKeyValueAdapter();

adapter.put("session-101", session, "sessions");
adapter.put("customer-201", customer, "customers");
adapter.put("checkout-v2", featureFlag, "feature-flags");

// Delete all objects managed by this adapter.
adapter.clear();
```

After `clear()`, no entries remain in the keyspaces. When the application writes new data, the adapter can create or obtain Maps for the keyspaces and store new entries according to the implementation's mechanism.

`clear()` is an adapter-level API. `KeyValueOperations`/`KeyValueTemplate` does not expose an equivalent `clear()` method in its standard contract. This keeps the business layer operating by entity or keyspace through higher-level APIs, while full-store cleanup stays in the adapter abstraction.

## 3. `KeyValueAdapter.deleteAllOf(keyspace)` Deletes One Keyspace

`KeyValueAdapter` also defines:

```java
void deleteAllOf(String keyspace);
```

This method deletes all objects belonging to the passed keyspace. Other keyspaces in the same adapter fall outside the call's scope.

Example:

```java
adapter.put("session-101", session1, "sessions");
adapter.put("session-102", session2, "sessions");
adapter.put("customer-201", customer, "customers");

adapter.deleteAllOf("sessions");

boolean sessionExists = adapter.contains("session-101", "sessions");
boolean customerExists = adapter.contains("customer-201", "customers");
```

After this operation, `sessionExists` is `false`, while `customerExists` remains `true`. The keyspace name must be passed consistently with mapping metadata or backend configuration. If an entity uses `@KeySpace("user-sessions")`, do not guess the keyspace name from the `Session` class name.

At the `KeyValueAdapter` level, `deleteAllOf` accepts a `String` keyspace name. The adapter does not interpret entity class names in this call; the caller must supply the exact mapped keyspace.

## 4. Comparing Single-Entry, Single-Keyspace, and Full-Store Deletion

| API | Layer | Deletion scope |
| --- | --- | --- |
| `delete(id, keyspace)` | `KeyValueAdapter` | One entry by ID in one keyspace. |
| `deleteAllOf(keyspace)` | `KeyValueAdapter` | All entries of one keyspace. |
| `clear()` | `KeyValueAdapter` | All entries across every keyspace of the adapter. |
| `delete(id, type)` | `KeyValueOperations` / `KeyValueTemplate` | One entity by ID and entity type. |
| `delete(entity)` | `KeyValueOperations` / `KeyValueTemplate` | The entity instance passed in. |
| `delete(type)` | `KeyValueOperations` / `KeyValueTemplate` | Entities of the specified type, based on metadata/keyspace. |
| `deleteAll()` | `CrudRepository` | All entities managed by the repository. |

Do not treat the APIs above as different spellings of the same operation. They belong to different abstraction layers and have different scopes of impact.

## 5. Using the High-Level `KeyValueTemplate.delete(type)` API

At the application layer, you should usually use `KeyValueOperations` instead of calling the adapter directly. `KeyValueTemplate` implements `KeyValueOperations` and provides deletion by entity type:

```java
void delete(Class<?> type);
```

Example:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class SessionMaintenanceService {

    private final KeyValueOperations keyValues;

    public SessionMaintenanceService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public void removeAllSessions() {
        keyValues.delete(Session.class);
    }
}
```

The Javadoc describes `delete(type)` as deleting all elements of the entity type and respecting `@KeySpace` when present. For entities using the default keyspace, the mapping context determines the keyspace from the entity type. For entities annotated with `@KeySpace`, the template uses the keyspace declared in metadata.

When types have an inheritance relationship and share a keyspace, type-based semantics also consider elements assignable to the requested type. For example, if `AdminSession` extends `Session` and both are stored in the `sessions` keyspace, deleting by `Session.class` can include `AdminSession` elements because they are assignable to `Session`. Design keyspaces and hierarchies clearly when multiple types share a data region.

Do not replace `keyValues.delete(Session.class)` with `adapter.deleteAllOf("sessions")` when a keyspace may hold multiple unrelated types. The adapter API only takes a keyspace and deletes all entries in that region; the high-level API incorporates entity type metadata.

## 6. Deleting a Single Entity via the Template

When you only need to delete a single entity, use one of the following overloads:

```java
// Delete by ID and entity type.
Session deletedById = keyValues.delete("session-101", Session.class);

// Delete by the entity instance passed in.
Session deleted = keyValues.delete(session);
```

The ID overload returns the deleted entity or `null` if not found. The entity overload lets the template extract both the ID and keyspace from entity metadata. This is the appropriate way for business operations that delete a single record.

If you need to delete by ID through a repository:

```java
sessionRepository.deleteById("session-101");
```

Do not call `deleteAllOf("sessions")` or `clear()` when the requirement is only to remove a single specific session.

## 7. Does `CrudRepository.deleteAll()` Wipe the Entire Adapter?

No. `CrudRepository.deleteAll()` deletes all entities managed by that repository. In the `SimpleKeyValueRepository` implementation, this method delegates to `operations.delete(entityInformation.getJavaType())`.

Example:

```java
public interface SessionRepository extends CrudRepository<Session, String> {
}

public interface CustomerRepository extends CrudRepository<Customer, String> {
}
```

The call:

```java
sessionRepository.deleteAll();
```

targets `Session` data according to the repository's metadata. It is not a call to `KeyValueAdapter.clear()` and is not meant to delete `CustomerRepository` data simply because both repositories share an adapter.

Similarly:

- `deleteById(id)` deletes one entity.
- `deleteAllById(ids)` deletes the entities whose IDs are listed.
- `deleteAll(entities)` deletes the passed entities.
- `deleteAll()` deletes all entities belonging to the repository.

## 8. Complete Example with Two Keyspaces

Suppose an application has `Session` and `Customer`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("sessions")
public class Session {

    @Id
    private String id;

    private String userId;

    protected Session() {
    }

    public Session(String id, String userId) {
        this.id = id;
        this.userId = userId;
    }
}
```

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String email;

    protected Customer() {
    }

    public Customer(String id, String email) {
        this.id = id;
        this.email = email;
    }
}
```

With a `MapKeyValueAdapter`, you can write and delete data at each scope:

```java
MapKeyValueAdapter adapter = new MapKeyValueAdapter();

adapter.put("session-1", new Session("session-1", "user-1"), "sessions");
adapter.put("session-2", new Session("session-2", "user-2"), "sessions");
adapter.put("customer-1", new Customer("customer-1", "an@example.test"), "customers");

// Delete only the sessions keyspace.
adapter.deleteAllOf("sessions");

// customers still remain.
boolean customerStillExists = adapter.contains("customer-1", "customers");

// Call clear only when intentionally wiping all data.
adapter.clear();
```

The example uses the adapter directly to clarify the scope of each API. In a real Spring application, let Spring manage the adapter/template and use `KeyValueTemplate` or repositories for entity-level operations. Do not expose `clear()` to ordinary business endpoints.

## 9. Testing the Difference Between `clear()` and `deleteAllOf()`

You can test this standalone with `MapKeyValueAdapter`:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.map.MapKeyValueAdapter;

class MapAdapterClearTest {

    @Test
    void deleteAllOfRemovesOnlyTheSelectedKeyspace() throws Exception {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();

        try {
            adapter.put("session-1", "session-value", "sessions");
            adapter.put("customer-1", "customer-value", "customers");

            adapter.deleteAllOf("sessions");

            assertThat(adapter.contains("session-1", "sessions")).isFalse();
            assertThat(adapter.contains("customer-1", "customers")).isTrue();
        } finally {
            adapter.destroy();
        }
    }

    @Test
    void clearRemovesEntriesFromEveryKeyspace() throws Exception {
        MapKeyValueAdapter adapter = new MapKeyValueAdapter();

        try {
            adapter.put("session-1", "session-value", "sessions");
            adapter.put("customer-1", "customer-value", "customers");

            adapter.clear();

            assertThat(adapter.count("sessions")).isZero();
            assertThat(adapter.count("customers")).isZero();
        } finally {
            adapter.destroy();
        }
    }
}
```

The two tests create separate adapters so test data does not leak between tests. `destroy()` is called in `finally` to end the adapter lifecycle once the test finishes; this is test resource cleanup, not a keyspace deletion step of the test case.

## 10. Impact When Multiple Adapters Share a Backing Store

If two adapters are created from the same store object, they see the same store data. Consequently, calling `clear()` on one adapter affects the data used by the other adapter if both reference the same backing store.

```text
Adapter A ─┐
           ├── Shared KeySpaceStore
Adapter B ─┘

Adapter A.clear()
    -> data in Shared KeySpaceStore is deleted
    -> Adapter B also no longer sees the old entries
```

Conversely, if each adapter has its own store, `clear()` on adapter A does not wipe adapter B's store. The scope of impact is determined by the store object managed or shared by the adapter, not merely by the adapter variable name.

This is especially important when configuring multiple `KeyValueTemplate` instances or multiple repository groups. Determine clearly which template uses which adapter and which adapters share a store before exposing any data-cleanup operation.

## 11. How Does `clear()` Differ from `destroy()`?

`clear()` is a data operation on `KeyValueAdapter`: it removes all objects managed by the adapter. `destroy()` is a lifecycle callback because `KeyValueAdapter` implements `DisposableBean`. `MapKeyValueAdapter` provides its own cleanup implementation; `destroy()` should not be used as a business API substitute for deleting a keyspace.

| API | Purpose | When to use |
| --- | --- | --- |
| `delete(id, keyspace)` | Delete one entry | In business logic when deleting a single entity. |
| `deleteAllOf(keyspace)` | Clear one keyspace | When resetting a specific data region independently. |
| `clear()` | Clear the adapter's entire store | When intentionally deleting all data managed by the adapter, typically in tests or controlled reset tools. |
| `destroy()` | End adapter lifecycle | When Spring/container destroys the bean or self-managed code finishes using the adapter. |

If Spring manages the adapter, let the container invoke the lifecycle callback. Do not call `destroy()` in a service or request handler to clear temporary data.

## 12. Risks of Exposing Broad Delete Operations

An endpoint such as `/admin/cache/clear` may intentionally wipe an entire cache, but you must verify which adapter/store is affected. If the same adapter holds both session and customer data, a single clear operation can cause the application to lose temporary data across multiple features at once.

Before providing a reset feature, determine:

- Which adapter is invoked and which repositories/templates use that adapter.
- Whether the target keyspace contains entities of multiple types.
- Whether any other adapter shares the backing store.
- Whether the data can be regenerated or must be backed up before deletion.
- Whether the request requires auditing, authorization, and operation confirmation.
- Whether services continue using a stale cache/store after deletion.

For a reset feature targeting only a single entity type, prefer type/keyspace-level APIs. Use `clear()` only when store-wide deletion is explicitly required.

## 13. Common Mistakes

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Data across multiple modules disappears together | Calling `clear()` on a shared adapter | Use `deleteAllOf(keyspace)` or `delete(type)` matching the intended scope. |
| Another entity's data in the keyspace is deleted during a reset | Using `deleteAllOf` on a keyspace shared by multiple types | Check `@KeySpace` and use type-level APIs when appropriate; split keyspaces if independent lifecycles are needed. |
| `deleteAll()` deletes more data than expected | Repository entities share a keyspace or have assignable subtypes | Check mapping, inheritance, and type-based delete contracts. |
| Calling `clear()` leaves repository data intact | The repository uses a different adapter/store | Check `KeyValueOperations` beans, `keyValueTemplateRef`, and backing stores. |
| Another template also loses data | Two adapters/templates reference the same store | Clarify store ownership and sharing before cleanup. |
| Using `destroy()` to clear one keyspace | Confusing lifecycle cleanup with a data operation | Use ID/type deletion or `deleteAllOf(keyspace)`. |
| Tests interfere with one another | Sharing an adapter/store or skipping post-test cleanup | Create a dedicated store per test and run lifecycle cleanup in `finally`. |

## 14. Deletion API Selection Checklist

- Delete one entity: use `delete(id, keyspace)`, `delete(id, type)`, or `delete(entity)`.
- Delete all entities of a repository: use `repository.deleteAll()`.
- Delete data in a specific keyspace: use `adapter.deleteAllOf(keyspace)`.
- Delete all data managed by an adapter: use `adapter.clear()` only when intentionally resetting the whole store.
- End the adapter lifecycle: let the container call `destroy()` or invoke it from the owner of a manually created adapter.
- Check `@KeySpace`, inheritance hierarchies, and entity types sharing a keyspace.
- Verify whether an adapter is shared across multiple templates/repositories.
- Never expose store-wide clear to normal business flows.
- Write tests verifying that out-of-scope keyspaces remain intact after scoped deletions.

`clear()` and `deleteAllOf(keyspace)` differ in data scope: one wipes the entire store, while the other clears a single keyspace region. At the application layer, `KeyValueTemplate.delete(type)` and `CrudRepository.deleteAll()` express intent by entity. Choosing the right API layer and checking the relationships among adapter, store, and keyspace prevents accidentally deleting data belonging to other modules.

## References

- [Spring Data KeyValue — `KeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueAdapter.html)
- [Spring Data KeyValue — `MapKeyValueAdapter` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/map/MapKeyValueAdapter.html)
- [Spring Data KeyValue — `KeyValueOperations` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [Spring Data KeyValue — `KeyValueTemplate` API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [Spring Data KeyValue — Template API and Keyspaces](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue/template.html)
- [Spring Data KeyValue — `SimpleKeyValueRepository` implementation](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
