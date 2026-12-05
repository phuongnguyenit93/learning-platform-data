# Distinguishing Insert Behavior Between New and Existing Keys

In Spring Data KeyValue, `KeyValueTemplate.insert(...)` is used when the application wants to add an object to a keyspace with an unused ID. If the `(keyspace, id)` pair already exists, the insert operation throws a duplicate key error instead of silently replacing the existing data. When you want to write a new value to a known ID, use `update(...)` or choose a repository's `save(...)` according to the intended business semantics.

The key point is to distinguish three common APIs:

- `KeyValueOperations.insert(...)` / `KeyValueTemplate.insert(...)`: inserts a new entry and rejects an already-existing key.
- `KeyValueOperations.update(...)` / `KeyValueTemplate.update(...)`: writes a value at the specified ID through the adapter.
- `KeyValueRepository.save(...)`: chooses insert or update based on whether Spring Data evaluates the entity as new or existing according to entity metadata.

These APIs serve different purposes. If misused, the application may overwrite data that should have been rejected or encounter duplicate key errors during a normal update flow.

## 1. Keys Are Checked Within a Keyspace Scope

Spring Data KeyValue locates an object by the `(keyspace, id)` pair. The keyspace identifies the data group; the ID identifies an entry within that group.

```text
products
├── P-100 -> Product(id=P-100, name="Keyboard")
└── P-200 -> Product(id=P-200, name="Mouse")

customers
└── P-100 -> Customer(id=P-100, name="An")
```

In this example, the ID `P-100` appears in both `products` and `customers`, yet there is no key collision because the two entries belong to different keyspaces. Duplicate checking during insert is performed within the keyspace of the domain type resolved by the template from mapping metadata.

If the `Product` entity uses `@KeySpace("products")`, inserting a product with ID `P-100` checks the `P-100` entry in the `products` keyspace. A `Customer` with the same ID in the `customers` keyspace does not block that operation.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
```

`@Id` provides the object's identifier. `@KeySpace` specifies the storage scope. If no keyspace is declared explicitly, Spring Data uses the mapping context's keyspace resolution mechanism; do not assume a default name when the application configures a custom resolver.

## 2. `insert` with a Non-Existent Key

`KeyValueOperations` provides two forms of insert:

```java
<T> T insert(T objectToInsert);
<T> T insert(Object id, T objectToInsert);
```

The first form reads the identifier from entity metadata and can use a configured `IdentifierGenerator` to issue an ID when needed. The second form accepts an explicit ID; the passed ID must not be null. In both cases, the template resolves the keyspace from the object type and checks the corresponding slot.

Example using an application-supplied ID:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class ProductCatalog {

    private final KeyValueOperations keyValues;

    public ProductCatalog(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);
        return keyValues.insert(id, product);
    }
}
```

When the `products` keyspace does not yet contain ID `P-100`, insert writes the object at that location and returns the inserted object:

```text
Before:
products = {}

insert("P-100", Product("P-100", "Keyboard"))

After:
products
└── P-100 -> Product(id=P-100, name="Keyboard")
```

With the overload taking an explicit ID, ensure the passed ID value matches the object's `@Id` property. If the two values differ, the address used by the template and the identifier seen by the application inside the object will be inconsistent.

## 3. `insert` When the Key Already Exists

If the keyspace already contains an entry with the same ID, `KeyValueTemplate.insert(...)` throws `org.springframework.dao.DuplicateKeyException`. The old value is preserved; insert does not use the new value to overwrite the existing entry.

```java
Product first = new Product("P-100", "Mechanical keyboard");
keyValues.insert("P-100", first);

Product second = new Product("P-100", "Wireless keyboard");
keyValues.insert("P-100", second); // DuplicateKeyException
```

State after the two calls:

```text
products
└── P-100 -> Product(id=P-100, name="Mechanical keyboard")
```

The second call does not change the product name to `Wireless keyboard`. This is the required behavior when IDs must be unique and creation operations must detect existing data.

Exceptions can be handled at the service layer to translate technical errors into clear business errors:

```java
import org.springframework.dao.DuplicateKeyException;

public Product create(String id, String name) {
    Product product = new Product(id, name);

    try {
        return keyValues.insert(id, product);
    } catch (DuplicateKeyException ex) {
        throw new ProductAlreadyExistsException(id, ex);
    }
}
```

`ProductAlreadyExistsException` is an application-defined business exception. Depending on the API, the web layer can translate it into an HTTP `409 Conflict` response, or an equivalent protocol response if invoked through another interface.

Do not catch `DuplicateKeyException` and ignore it without a business decision. If the caller requested creation, an already-existing ID may be a conflict that needs to be reported. If the request is an update, switch explicitly to the update flow.

## 4. `update` Writes to a Known Key

`KeyValueTemplate.update(...)` uses the ID and keyspace to write the object through `KeyValueAdapter`. With the Map adapter, the write is performed via `put` at the corresponding location. If the entry already exists, the new value replaces the old value.

```java
Product changed = new Product("P-100", "Wireless keyboard");
keyValues.update("P-100", changed);

Product loaded = keyValues.findById("P-100", Product.class)
        .orElseThrow();
```

After the operation, `loaded.getName()` is `Wireless keyboard`.

An important point to understand: `KeyValueTemplate`'s `update` is not always an "update only if it already exists" command. In the Map-backed implementation, the template delegates the operation to `adapter.put`; that operation can create an entry if the ID does not yet exist. Therefore, at the adapter layer, `update` can behave as writing to a slot (upsert) rather than checking existence before writing.

If business rules require updating only an existing record, the application must check state before writing or use a conditional mechanism provided by the adapter:

```java
public Product renameExisting(String id, String newName) {
    Product current = keyValues.findById(id, Product.class)
            .orElseThrow(() -> new ProductNotFoundException(id));

    Product changed = new Product(current.getId(), newName);
    return keyValues.update(id, changed);
}
```

The snippet above expresses the business rule, but the `findById` followed by `update` sequence is not atomic. If multiple threads operate on the same ID concurrently, another thread could delete or modify the data after the read step. For strict concurrency requirements, synchronization, optimistic locking, or conditional features supported by the actual adapter are required.

## 5. Comparing `insert`, `update`, and `save`

| API | When key does not exist | When key already exists | Primary Purpose |
|---|---|---|---|
| `KeyValueTemplate.insert` | Writes new entry | Throws `DuplicateKeyException` | Create new, reject duplicate IDs |
| `KeyValueTemplate.update` | Can create entry via adapter's `put` | Writes new value to entry | Write data at a specific ID |
| `KeyValueRepository.save` | Chooses insert or update based on entity's newness state | Usually follows update branch if entity is evaluated as existing | Save entity per repository strategy |

`save` is not simply an alias for `insert`. The standard repository implementation checks `EntityInformation.isNew(entity)`. If the entity is considered new, the repository calls `KeyValueOperations.insert(entity)`. Otherwise, the repository calls `KeyValueOperations.update(id, entity)`.

For an entity with only a manually assigned ID and no version property, a non-null ID typically causes the entity to be treated as already having an identifier and follow the update branch. Therefore, calling `repository.save(new Product("P-100", ...))` should not be relied upon as a guaranteed way to detect duplicate IDs. The details of determining "new" also depend on version metadata or a `Persistable` strategy used by the entity.

Repository example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

If business logic needs to reject an existing ID, call `KeyValueOperations.insert(...)` explicitly or build a creation method with explicit rules. Do not rely on `save` as a substitute for a uniqueness policy.

## 6. Complete Operation Scenario

A service can clearly separate creation and update operations:

```java
import java.util.Optional;

import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations keyValues;

    public ProductService(KeyValueOperations keyValues) {
        this.keyValues = keyValues;
    }

    public Product create(String id, String name) {
        Product product = new Product(id, name);
        try {
            return keyValues.insert(id, product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(id, ex);
        }
    }

    public Product updateName(String id, String newName) {
        Product current = keyValues.findById(id, Product.class)
                .orElseThrow(() -> new ProductNotFoundException(id));

        Product changed = new Product(current.getId(), newName);
        return keyValues.update(id, changed);
    }

    public Optional<Product> find(String id) {
        return keyValues.findById(id, Product.class);
    }
}
```

In this service, `create` expresses a creation request: an existing ID is a conflict. `updateName` expresses an update request: the ID must be found before changing the name. Both operations have distinct business rules, are easy to test, and map cleanly to appropriate API responses.

The example omits constructors, package declarations, and business exception definitions to focus on the template usage. In a real project, use full entities and preserve unrelated properties when constructing the updated object.

## 7. Do Not Use Existence Checks Before Insert as a Substitute for Conflict Handling

A common pattern is:

```java
if (keyValues.findById(id, Product.class).isEmpty()) {
    keyValues.insert(id, product);
}
```

This snippet may help surface an early message in a simple flow, but it does not eliminate race conditions:

```text
Request A: read P-100 -> does not exist
Request B: read P-100 -> does not exist
Request A: insert P-100 -> succeeded
Request B: insert P-100 -> conflict
```

Therefore, the result of the insert operation still must be handled. A pre-check is just an extra read; it does not reserve the ID.

In the template implementation, checking `adapter.contains(id, keyspace)` and then calling `adapter.put(...)` are two separate operations. Even though the default Map may use `ConcurrentHashMap`, the thread safety of individual Map operations does not automatically make the check-then-write sequence atomic. When multiple requests create the same ID concurrently, verify the adapter's conditional write capabilities, apply appropriate synchronization, or use a store with atomic unique constraints.

This characteristic is especially important when migrating from the Map adapter to another adapter. One storage system may offer an insert-if-absent command or unique constraint, whereas another adapter may follow its own workflow. Verify the adapter's guarantees before relying on it for uniqueness in multi-threaded or multi-instance environments.

## 8. Keyspace-Scoped Behavior

Duplicate checks do not apply globally across all entity types. They apply within the keyspace resolved by the template from the domain type.

Example:

```java
keyValues.insert("42", new Product("42", "Keyboard"));
keyValues.insert("42", new Customer("42", "An"));
```

Both operations can succeed together if `Product` and `Customer` belong to two different keyspaces. If both classes are configured with the same keyspace, ID `42` will collide at the same slot and the second insert operation will be rejected.

When sharing a keyspace across multiple domain types, design non-colliding IDs and consider how the template filters types on read. If two datasets are independent, separate keyspaces usually make identifier scope easier to reason about.

## 9. Testing Insert and Update Behavior

Tests should verify both the write result and the remaining value after a conflict. Example with an injected Map-backed `KeyValueOperations`:

```java
import static org.assertj.core.api.Assertions.assertThat;
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class ProductInsertTest {

    @Autowired
    private KeyValueOperations keyValues;

    @BeforeEach
    void clearProducts() {
        keyValues.delete(Product.class);
    }

    @Test
    void insertRejectsAnExistingIdAndKeepsOriginalValue() {
        keyValues.insert("P-100", new Product("P-100", "Mechanical keyboard"));

        assertThatThrownBy(() -> keyValues.insert(
                "P-100",
                new Product("P-100", "Wireless keyboard")
        )).isInstanceOf(DuplicateKeyException.class);

        Product stored = keyValues.findById("P-100", Product.class).orElseThrow();
        assertThat(stored.getName()).isEqualTo("Mechanical keyboard");
    }

    @Test
    void updateReplacesValueAtTheSameId() {
        keyValues.insert("P-100", new Product("P-100", "Mechanical keyboard"));

        keyValues.update("P-100", new Product("P-100", "Wireless keyboard"));

        Product stored = keyValues.findById("P-100", Product.class).orElseThrow();
        assertThat(stored.getName()).isEqualTo("Wireless keyboard");
    }
}
```

This is an integration test example. `Product` needs the corresponding keyspace, ID, and constructor/getter; the test context needs to configure Map repositories or `KeyValueTemplate`. `delete(Product.class)` deletes data belonging to the keyspace mapped for `Product`, so it is used to isolate state before each test. If multiple domain types intentionally share a keyspace, consider the impact of cleanup operations and design fixtures accordingly.

In addition to the two main cases, you should test:

| Case | Expected Result |
|---|---|
| Insert with a non-existent ID | Entry is created |
| Repeated insert with the same keyspace and ID | `DuplicateKeyException`, old value remains intact |
| Insert with the same ID in a different keyspace | Can create an independent entry |
| Update an existing entry | Value at ID is replaced by the new object |
| Update a non-existent ID | Verify adapter behavior; Map-backed implementation may create an entry via `put` |
| Insert with a null ID on the ID-taking overload | Rejected because ID is required |
| Two concurrent insert requests | Verify actual uniqueness and conflict handling mechanism |
| Repository `save` with a pre-assigned ID | Verify insert/update branch per `EntityInformation.isNew` |

## 10. Common Mistakes

### Using `insert` for update operations

When the ID already exists, insert reports a duplicate key. If the goal is to change the current value, use update or repository save with an appropriate newness strategy.

### Using `update` expecting it to always reject non-existent IDs

With the Map adapter, update writes using `put`; a missing entry may be created anew. If business logic requires update-only semantics, check existence and handle concurrency with an appropriate mechanism.

### Assuming `repository.save` always detects duplicate IDs

`save` chooses insert or update according to `EntityInformation.isNew`. An entity with a pre-assigned ID is typically treated as already having an identifier and takes the update branch unless a different version/newness strategy is configured. To enforce duplicate checks with insert semantics, use explicit template operations.

### Only calling `exists` before inserting

Another request can write the same ID right after the check. Always handle the result of insert and do not treat a prior read as a uniqueness guarantee.

### Catching every exception and converting it into a duplicate key error

Only translate `DuplicateKeyException` into an "already exists" business error. Other errors such as null ID, mapping errors, or adapter failures must be handled separately; do not mask them with duplicate ID messages.

### Ignoring the keyspace when analyzing duplicate keys

IDs only collide within a keyspace scope. When investigating, log both the keyspace and the ID rather than logging only the ID.

## 11. Operation Selection Checklist

- [ ] Is the requirement to create a new record or update an existing one?
- [ ] Is the keyspace resolved accurately from entity metadata?
- [ ] Does the passed ID match the object's `@Id` property?
- [ ] If using `insert`, does the application handle `DuplicateKeyException`?
- [ ] If using `update`, does the application need to verify the record exists before writing?
- [ ] If using `repository.save`, is the entity's `EntityInformation.isNew` strategy understood?
- [ ] Are there tests for duplicate IDs, IDs in different keyspaces, and non-existent IDs?
- [ ] Have race conditions been considered when multiple requests create the same ID?
- [ ] Does the actual adapter provide the atomicity or uniqueness constraints required by the business logic?

## 12. Self-Check Exercises

1. When `KeyValueTemplate.insert(id, object)` encounters an ID that already exists in the same keyspace, is the old data overwritten? Which exception is thrown?
2. Why can two entities in different keyspaces share the ID `42`?
3. How does `update` differ from `insert` when operating on the Map adapter?
4. Why can you not assume `repository.save` always throws an error when an entity has a duplicate ID?
5. Why does `findById` followed by `insert` still have a race condition?
6. Is a Map backed by `ConcurrentHashMap` sufficient to make the `contains` then `put` sequence atomic?
7. If business logic only permits updating existing records, what check or mechanism needs to be added?

**Hint:** For each call, identify the keyspace, ID, entry state before the operation, and the API being used. Then predict the return value, possible exceptions, and remaining value in the store.
