# Impact Scope of Deleting a Single Key, Deleting a Keyspace, and Clearing the Entire Adapter

With Spring Data KeyValue, a delete operation can operate at three distinct scopes: a single record by ID, the entire keyspace of an entity type, or all data managed by the adapter. These three scopes are not equivalent. Choosing the wrong scope can wipe out data belonging to other entity types sharing the same keyspace or the same adapter.

In a Map-backed store, data is typically organized into per-keyspace Maps. Each keyspace holds entries identified by ID. Therefore, before deleting, you must know which keyspace the entity resolves to and which adapter handles the operation.

## 1. Storage Scope Model

Suppose an application has two entity types:

- `Book` stored in the `catalog` keyspace.
- `Device` also stored in the `catalog` keyspace.

The store can be visualized as follows:

~~~text
MapKeyValueAdapter
└── catalog
    ├── book-100   -> Book
    ├── book-200   -> Book
    ├── device-100 -> Device
    └── device-200 -> Device
~~~

The two sample entities can be declared with the same keyspace as follows:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
class Book {

    @Id
    private String id;

    private String name;

    protected Book() {
    }

    Book(String id, String name) {
        this.id = id;
        this.name = name;
    }
}

@KeySpace("catalog")
class Device {

    @Id
    private String id;

    private String name;

    protected Device() {
    }

    Device(String id, String name) {
        this.id = id;
        this.name = name;
    }
}
~~~

A keyspace is a logical data region; an ID identifies a single entry within that region. If two entity types share a keyspace, they share the same ID space. Consequently, do not use the same ID for two objects of different types when the adapter stores entries by `(keyspace, ID)` pair.

Delete operations correspond to three levels:

| Scope | Typical API | Data Affected |
|---|---|---|
| Single record | `delete(id, type)`, `repository.deleteById(id)` | One ID within the keyspace resolved from the entity type |
| Single keyspace | `deleteAllOf(type)`, `repository.deleteAll()` | The entire keyspace resolved from the entity type |
| Entire adapter | `deleteAll()` on `KeyValueOperations` | All keyspaces managed by that adapter |

Method names may look similar between repositories and templates, yet their scope depends on the abstraction being called. Be clear on whether an operation runs on a repository, `KeyValueOperations`, or the adapter.

## 2. Deleting a Single Record by ID

To delete a specific object, pass the ID together with the entity type so Spring Data resolves the keyspace:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CatalogCleanup {

    private final KeyValueOperations operations;

    public CatalogCleanup(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void removeBook(String id) {
        operations.delete(id, Book.class);
    }
}
~~~

Calling `delete(id, Book.class)` specifies deleting the ID within the keyspace resolved from `Book.class`. With a repository, the corresponding operation is typically:

~~~java
bookRepository.deleteById("book-100");
~~~

If `Book` and `Device` share the `catalog` keyspace, deleting `book-100` removes only the entry with that ID. Other entries such as `device-100` remain intact because they have different IDs.

If an ID collides between two entity types in the same keyspace, a write can overwrite the older entry and deleting by ID cannot distinguish the data type either. The fix is to ensure IDs are unique across the keyspace or separate the entity types into distinct keyspaces.

Use `delete(id, type)` or `deleteById(id)` when business logic only needs to delete one specific record. Before calling it, the service layer should still verify ownership or tenant permissions if the data is scoped to a specific user.

## 3. Deleting an Entire Keyspace

When you need to remove all data in a keyspace, use `deleteAllOf(type)`:

~~~java
public void removeAllBooksInTheirKeyspace() {
    operations.deleteAllOf(Book.class);
}
~~~

The method takes an entity type and resolves the corresponding keyspace. With a Map-backed adapter, this operation clears the contents of that keyspace.

Point requiring special attention: `deleteAllOf(Book.class)` does not mean deleting only objects whose runtime type is `Book` if `Book` and `Device` are both mapped into the same keyspace. The deletion scope is the keyspace resolved from the supplied type. If both classes use `@KeySpace("catalog")`, the call above can also remove `Device` entries in the `catalog` keyspace.

Similarly, with a standard Map repository, `bookRepository.deleteAll()` typically delegates to deleting the entire keyspace resolved from the entity managed by that repository. Therefore, if multiple entity types share a keyspace, treat this as clearing the entire shared region and verify the behavior of the adapter version in use.

If you only want to delete `Book` objects while keeping `Device` objects in the shared keyspace, query for `Book` instances by type and delete each ID individually:

~~~java
public void removeBooksButKeepDevices() {
    Iterable<Book> books = operations.findAll(Book.class);

    for (Book book : books) {
        operations.delete(book.getId(), Book.class);
    }
}
~~~

This approach depends on the adapter's ability to query by type. With a custom adapter, test that `findAll(Book.class)` returns only matching objects. If the adapter does not support type filtering, add safe filtering logic or redesign keyspace boundaries before performing bulk deletes.

A simpler long-term option is separating `Book` and `Device` into two distinct keyspaces if they commonly have independent deletion policies or lifecycles.

## 4. Clearing the Entire Adapter

When you need to delete all data managed by an adapter, use the global delete operation on `KeyValueOperations`:

~~~java
public void clearEntireStore() {
    operations.deleteAll();
}
~~~

At the adapter level, the corresponding operation is `clear()`. With `MapKeyValueAdapter`, this operation removes the entire contents of the Map store held by the adapter, including all keyspaces.

For example, if the adapter currently holds:

~~~text
catalog
├── book-100
└── device-100

sessions
├── session-a
└── session-b

counters
└── orders
~~~

After clearing the adapter, the `catalog`, `sessions`, and `counters` keyspaces along with all entries inside them are removed from that store.

Distinguish adapter scope from application scope:

- If multiple repositories and templates share one adapter, `operations.deleteAll()` can affect data across all of those repositories.
- If an application has two independent adapters, clearing one adapter does not automatically remove data in the other adapter.
- If an adapter connects to an external data store, `clear` behavior depends on the adapter implementation; read its contract and test it before using.
- With a Map-backed adapter, the cleared data is only the in-memory data of that adapter. This operation does not delete configuration files or data in another store not managed by the adapter.

Do not expose an adapter-wide clear operation on an ordinary endpoint or run it automatically on application startup. If test cleanup is needed, restrict it with test configurations/profiles and use a dedicated test store.

## 5. Comparing the Three Operations

| Criterion | Delete single ID | Delete keyspace | Clear adapter |
|---|---|---|---|
| `KeyValueOperations` API | `delete(id, type)` | `deleteAllOf(type)` | `deleteAll()` |
| Repository API | `deleteById(id)` | `deleteAll()` | No dedicated adapter-wide operation on a single repository |
| Scope | One entry in a keyspace | All entries in one keyspace | All keyspaces in the adapter |
| Affects subtypes sharing keyspace? | Only if IDs collide or data was overwritten | Yes, because the entire keyspace is cleared | Yes, all types and keyspaces in the adapter |
| When to use | Delete one specific record | Clean up an independent data region | Reset the entire store |

Do not infer scope solely from the entity name in the call. `deleteAllOf(Book.class)` uses the `Book` type to look up the keyspace, while the final action is executed against that keyspace. If the keyspace is shared, the data scope is shared as well.

## 6. Designing Keyspaces to Limit Deletion Risk

How keyspaces are organized directly affects how safe deletion operations are. If two data types have different lifecycles, consider separating their keyspaces:

~~~java
@KeySpace("books")
public class Book {
    // ID and book properties
}

@KeySpace("devices")
public class Device {
    // ID and device properties
}
~~~

Then:

- `deleteAllOf(Book.class)` targets only the `books` keyspace.
- `deleteAllOf(Device.class)` targets only the `devices` keyspace.
- `deleteAll()` still deletes both if they belong to the same adapter.

If a shared keyspace is used for cross-type queries, enforce unique ID rules and define upfront who is permitted to run a full-keyspace delete command. Never use keyspace deletion as a way to filter by subtype.

In a multi-tenant system, keyspaces can be partitioned by tenant or use tenant-prefixed IDs. Whichever approach is chosen, deletions must resolve the tenant from the authenticated context. Clearing a shared keyspace containing multiple tenants can wipe out data beyond the intended scope.

## 7. Lifecycle and Properties of a Map-Backed Store

With `MapKeyValueAdapter`, delete operations occur on an in-memory Map structure within the process. This has several implications:

- **No automatic deletion history:** once an entry is removed from the Map, the adapter does not keep a backup copy for recovery by default.
- **No durability across restarts:** if the process stops or the adapter is recreated, all Map data can be lost.
- **Per-instance scope:** each application instance has its own store unless a shared backing store is used.
- **No default transactions:** a multi-item deletion loop should not be treated as an atomic operation with rollback like a database transaction.
- **Memory overhead:** deleting releases references in the Map, though when heap memory is reclaimed still depends on the garbage collector and any other remaining references.

If you need recovery, auditing, or retention-policy deletion, design appropriate backups, event logs, or a durable store. The Map adapter is suitable for temporary data, testing, or reconstructible state; it does not provide the operational features of a database on its own.

## 8. Testing the Exact Deletion Scope

A good test should assert both what must disappear and what must remain. For example, when testing single-key deletion:

~~~java
@Test
void deleteByIdRemovesOnlyTheRequestedEntry() {
    bookRepository.save(new Book("book-1", "Book A"));
    deviceRepository.save(new Device("device-1", "Device A"));

    operations.delete("book-1", Book.class);

    assertThat(bookRepository.findById("book-1")).isEmpty();
    assertThat(deviceRepository.findById("device-1")).isPresent();
}
~~~

For keyspace deletion, test the case where two entities share a keyspace so the impact on the remaining subtype is clear. For `deleteAll()`, populate data in at least two keyspaces and verify both are cleared. These tests should use an isolated adapter/store so they do not affect data in other environments.

Minimum scenarios to include:

1. Delete an existing ID: only that record disappears.
2. Delete a non-existent ID: verify idempotent behavior per the adapter/repository in use.
3. Delete an entire keyspace: confirm every entry in the keyspace is removed and other keyspaces remain untouched.
4. Delete a shared keyspace: confirm subtypes sharing the keyspace are affected as expected.
5. Clear the adapter: confirm all keyspaces in the adapter disappear.
6. Run two independent adapters: clearing one adapter does not alter the other adapter.

## 9. Checklist Before Running a Delete Operation

- [ ] Identify which adapter and store will receive the delete operation.
- [ ] Check which keyspace the entity resolves to.
- [ ] Confirm whether other entity types share the same keyspace.
- [ ] Confirm IDs are unique within the keyspace scope.
- [ ] Use `delete(id, type)` for a single specific record.
- [ ] Use `deleteAllOf(type)` only when it is safe to clear that entire keyspace.
- [ ] Use `deleteAll()` only when intentionally resetting the entire adapter.
- [ ] Test that unrelated data remains intact after each delete operation.
- [ ] Restrict clear operations to appropriate environments and permissions.
- [ ] Have a recovery strategy if data is deleted accidentally and needs to be preserved.

Once you understand these three scopes, you can choose the right delete API in Spring Data KeyValue. Treat the keyspace as the impact boundary of `deleteAllOf(type)` and the adapter as the impact boundary of `deleteAll()`; those are the two most important boundaries to avoid deleting beyond the intended data.
