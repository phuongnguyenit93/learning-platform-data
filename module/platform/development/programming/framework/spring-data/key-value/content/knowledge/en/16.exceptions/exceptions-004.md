# Handling Duplicate Key Inserts and Updates on Non-Existent Objects

Spring Data KeyValue distinguishes **insert** operations from **update** operations. When inserting an entity at an already-existing `(keyspace, id)` address, `KeyValueTemplate` throws `DuplicateKeyException`. With `MapKeyValueAdapter`, the update operation uses `Map.put`; if the key does not exist yet, the Map creates a new entry. Therefore, calling `update` does not automatically mean "modify only an existing record."

Applications need to define their business contract clearly: creation must reject duplicate IDs; strict updates must return an error when an entity is not found; whereas an upsert operation allows creation when the key does not exist yet. Choosing the right API and handling outcomes properly prevents unintended data overwrites.

## Objectives

After this lesson, you will be able to:

- Identify what constitutes a duplicate key within a keyspace.
- Explain when `KeyValueTemplate.insert` throws `DuplicateKeyException`.
- Catch and translate duplicate key errors into appropriate business errors.
- Distinguish update-only from upsert.
- Explain why `update` on the Map adapter can create a new entry.
- Verify that an entity exists before updating when business rules require update-only.
- Recognize the race condition limits of a check-then-update workflow.
- Understand how `CrudRepository.save` chooses between insert and update.

## 1. Key Address and Duplicate Conditions

Spring Data KeyValue stores entities by a **keyspace and ID** pair:

\[
\text{Address} = (\text{keyspace}, \text{id})
\]

Example:

| Keyspace | ID | Meaning |
|---|---|---|
| `products` | `P-100` | Product P-100 |
| `products` | `P-101` | Product P-101 |
| `customers` | `P-100` | Customer with the same ID string P-100 |

A key is duplicated when the same keyspace already contains the same ID. The same ID string in two different keyspaces is not the same address.

Entity example:

~~~java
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

    public void setName(String name) {
        this.name = name;
    }
}
~~~

With `@KeySpace("products")` and `@Id = "P-100"`, the entity's logical address is `(products, P-100)`.

## 2. Inserting and DuplicateKeyException

`KeyValueOperations.insert` has two common overloads:

~~~java
// Uses the ID on the entity; if needed, the template can generate an ID.
Product inserted = operations.insert(product);

// Passes the ID explicitly: the ID parameter comes before the entity.
Product insertedWithKey = operations.insert("P-100", product);
~~~

The single-argument overload requires the entity to have an identifier property recognized by the mapping. If no ID is present yet, `KeyValueTemplate` can use an `IdentifierGenerator` to generate and assign a value. The two-argument overload uses the passed ID as the key; ensure this value matches `@Id` on the entity so the data does not carry two differing identifiers.

The ID argument of `insert(id, entity)` specifies the key for the save operation. Do not assume the template will write that ID back into the object's `@Id` property. If the two values diverge, reading by key may return an object carrying a different ID; subsequent operations taking the ID from the entity may target a different address.

When inserting with an ID that already exists in the same keyspace, `KeyValueTemplate` checks the adapter and throws:

```java
org.springframework.dao.DuplicateKeyException
```

Example:

~~~java
Product first = new Product("P-100", "Keyboard");
operations.insert(first);

// Same keyspace products and same ID P-100.
Product duplicate = new Product("P-100", "Another keyboard");
operations.insert(duplicate); // DuplicateKeyException
~~~

The second insert must be rejected so the previous entity is not overwritten. `DuplicateKeyException` belongs to the Spring DAO exception hierarchy and is a type of `DataIntegrityViolationException`.

### Catching Duplicate Key Errors

The service can translate the storage-layer exception into a business exception:

~~~java
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(Product product) {
        try {
            return operations.insert(product);
        } catch (DuplicateKeyException ex) {
            throw new ProductAlreadyExistsException(
                product.getId(),
                ex
            );
        }
    }
}
~~~

Business exception:

~~~java
public class ProductAlreadyExistsException extends RuntimeException {

    public ProductAlreadyExistsException(String id, Throwable cause) {
        super("Product already exists with ID: " + id, cause);
    }
}
~~~

At the HTTP layer, duplicate errors are typically mapped to **409 Conflict** because the creation request conflicts with an existing resource. Do not return stack traces or internal adapter details to clients.

### Do Not Rely Solely on existsById Before Insert

You can check beforehand to provide a user-friendly message:

~~~java
if (repository.existsById(id)) {
    throw new ProductAlreadyExistsException(id, null);
}

repository.save(product);
~~~

However, checking first and writing afterward are two separate operations. Another request could insert the same ID after the check step and before the write step. Therefore, pre-checking does not replace handling `DuplicateKeyException` on the insert operation.

If uniqueness must be guaranteed under concurrent load, the adapter or store must provide an atomic conditional write such as insert-if-absent/put-if-absent or a corresponding unique constraint. Do not assume a `contains` followed by `put` sequence is automatically atomic.

## 3. Update Behavior When the Key Does Not Exist

The `KeyValueOperations.update` contract accepts the entity to update:

~~~java
operations.update(product);
~~~

Or accepts an explicit ID before the entity:

~~~java
operations.update("P-100", product);
~~~

With the overload without an ID parameter, the template extracts the ID from entity metadata. With the overload that takes an ID, the passed ID is the key used for the save operation. Both values should match if the entity has an `@Id` property.

The key point is that `KeyValueTemplate.update` delegates the write operation to `KeyValueAdapter.put`. In `MapKeyValueAdapter`, this corresponds to `Map.put`:

- If the key already exists, the old value is replaced with the new value.
- If the key does not exist yet, a new entry is created.

Consequently, with the Map adapter, updating a non-existent key exhibits **upsert-like** behavior. It does not by default throw `EmptyResultDataAccessException` or `ProductNotFoundException`.

Example:

~~~java
Product missing = new Product("P-404", "New product");

operations.update("P-404", missing);

Product loaded = operations.findById("P-404", Product.class)
    .orElseThrow();

System.out.println(loaded.getName()); // New product
~~~

Even though the method is named `update`, the Map adapter created the `P-404` entry when the key did not exist. This behavior may differ on other adapters; verify the semantics of the implementation in use.

## 4. Distinguishing Update-Only from Upsert

Two business requirements should be defined separately:

| Behavior | Key Exists | Key Does Not Exist |
|---|---|---|
| Insert | Reject, typically DuplicateKeyException | Create new |
| Update-only | Modify entity | Return not-found error |
| Upsert | Modify entity | Create new |

If business rules allow upsert, you can use `update` with an adapter that supports those semantics. If business rules require update-only, the service must verify that the entity exists before writing and throw a business error when not found.

### Strict Update When the Entity Must Exist

Example service that loads the entity first, then modifies and writes it:

~~~java
public Product renameExisting(String id, String newName) {
    Product current = operations.findById(id, Product.class)
        .orElseThrow(() -> new ProductNotFoundException(id));

    // Create a new object to avoid directly mutating the value referenced by the Map.
    Product updated = new Product(current.getId(), newName);

    return operations.update(id, updated);
}
~~~

Not-found exception:

~~~java
public class ProductNotFoundException extends RuntimeException {

    public ProductNotFoundException(String id) {
        super("Product not found with ID: " + id);
    }
}
~~~

With this flow:

1. `findById` searches the `products` keyspace by ID.
2. If the entity is absent, the service stops and throws `ProductNotFoundException`.
3. If present, the service updates the permitted attributes.
4. The service calls `update` to persist the entity.

With the Map adapter, `findById` may return the exact object held in the Map. If you directly mutate that mutable object, the state inside the Map can change even before calling `update`. Creating a new object as shown above makes the write boundary clearer; for entities with nested mutable properties, apply appropriate defensive copies.

At the HTTP layer, `ProductNotFoundException` is typically mapped to **404 Not Found**.

### Do Not Use update as an Existence Check

The return value of `update` is not a uniform contract for concluding whether an old key previously existed. An adapter may return the previous value, or have no previous value if the key did not exist. Use `findById` or `existsById` when checking existence; do not infer existence solely from the return value of `update`.

## 5. Notes When Using CrudRepository.save

Repository `save(entity)` does not simply call `insert` in every case. The `SimpleKeyValueRepository` implementation uses `EntityInformation.isNew(entity)` to choose the operation:

- If the entity is considered new, the repository calls `KeyValueOperations.insert(entity)`.
- If the entity is considered existing, the repository calls `KeyValueOperations.update(id, entity)`.

Thus, `isNew` is a decision based on metadata and the new-entity detection strategy; it does not equate to a query confirming that the key currently exists in the store.

With the Map adapter, an entity that already has an ID while its key is absent from the store can still enter the update branch and get created by `Map.put`. If you need update-only semantics, do not rely on `save` alone as a guarantee that the entity already exists. Verify existence in the service and apply a synchronization mechanism suited to concurrency requirements.

## 6. Exception Handling at Application Boundaries

The service should translate storage errors into business-meaningful errors:

~~~java
try {
    return operations.insert(product);
} catch (DuplicateKeyException ex) {
    throw new ProductAlreadyExistsException(product.getId(), ex);
}
~~~

At the web layer, `@RestControllerAdvice` can be used to map exceptions:

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice
public class ProductExceptionHandler {

    @ExceptionHandler(ProductAlreadyExistsException.class)
    public ResponseEntity<String> handleDuplicate(
            ProductAlreadyExistsException ex) {
        return ResponseEntity.status(HttpStatus.CONFLICT)
            .body(ex.getMessage());
    }

    @ExceptionHandler(ProductNotFoundException.class)
    public ResponseEntity<String> handleNotFound(
            ProductNotFoundException ex) {
        return ResponseEntity.status(HttpStatus.NOT_FOUND)
            .body(ex.getMessage());
    }
}
~~~

Do not catch every `RuntimeException` and return 409 or 404. Only translate exceptions that the service clearly understands; other system errors should flow through the general error-handling mechanism and be logged appropriately.

### DuplicateKeyException and DataIntegrityViolationException

`DuplicateKeyException` is a subclass of `DataIntegrityViolationException`. If a custom adapter or translator returns the more general exception, the application may need to handle `DataIntegrityViolationException` at the storage boundary. However, do not treat every data integrity error as a duplicate-ID error: they can represent other violations.

In default KeyValue behavior, a duplicate key encountered during `insert` is represented by DuplicateKeyException. A duplicate property such as `name` does not automatically trigger this error unless the adapter implements a specific uniqueness constraint for that property.

## 7. Race Conditions in Check-Then-Update

The update-only flow above performs two operations:

~~~text
findById(id)
update(id, entity)
~~~

Changes can happen between those two operations:

1. Request A finds the entity.
2. Request B deletes the entity.
3. Request A calls `update`.
4. With the Map adapter, `update` may recreate the just-deleted entry.

This is a check-then-act race condition. `ConcurrentHashMap` protects individual Map operations per its contract, but does not turn a `get` followed by `put` pair into a single atomic operation.

If update-only must remain accurate under concurrent access, you need an atomic conditional mechanism in the adapter/store, a transaction, or appropriate locking. Locking inside a single service instance only protects threads sharing that lock; it does not synchronize across multiple processes or multiple application instances.

With a Map adapter used for practice, you can simulate existence checks in a simple service. For multi-instance systems or strict consistency requirements, use an adapter supporting conditional updates/transactions and verify its specific contract.

## 8. Testing Key Scenarios

JUnit can be used to verify the core scenarios against the same `KeyValueOperations` configured with `MapKeyValueAdapter`:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;
import org.springframework.dao.DuplicateKeyException;

class ProductStorageTests {

    @Test
    void insertDuplicateIdThrowsDuplicateKeyException() {
        Product first = new Product("P-100", "Keyboard");
        Product duplicate = new Product("P-100", "Another keyboard");

        operations.insert(first);

        assertThrows(
            DuplicateKeyException.class,
            () -> operations.insert(duplicate)
        );
    }

    @Test
    void updateMissingIdCreatesEntryWithMapAdapter() {
        Product product = new Product("P-404", "New product");

        operations.update("P-404", product);

        Product stored = operations.findById("P-404", Product.class)
            .orElseThrow();

        assertEquals("New product", stored.getName());
    }
}
~~~

In real tests, inject `KeyValueOperations` from the test application context or create a separate `KeyValueTemplate` backed by `MapKeyValueAdapter` per test. Clean up data between tests so outcomes do not depend on execution order.

For an update-only service, add tests for:

- A non-existent ID must throw `ProductNotFoundException`.
- An existing ID must update the entity properly.
- Update must not silently create a new entity in the update-only business flow.
- Two concurrent requests creating the same ID must produce a conflict outcome handled according to the adapter's atomicity guarantees.

## 9. Operation Selection Checklist

| Business Question | How to Handle |
|---|---|
| Am I creating a new entity and must reject an already-used ID? | Use `insert`, catch `DuplicateKeyException`. |
| Do I want to generate an ID if the entity lacks one? | Use `insert(entity)` with mapping containing an ID property and an appropriate identifier generator. |
| Do I want to overwrite or create new if the key is absent? | Use upsert/update according to verified adapter semantics. |
| Do I allow modifying only an existing entity? | Look up the entity first, throw a not-found error if missing, then update. |
| Might multiple requests update/delete concurrently? | Use conditional updates, transactions, or atomic synchronization supported by the store. |
| Am I using repository `save`? | Understand how `isNew` chooses insert/update; do not treat it as an existence check. |

## 10. Self-Check

1. When are two entities considered to have a duplicate key in Spring Data KeyValue?
2. Under what condition does `DuplicateKeyException` occur when calling `insert`?
3. With `MapKeyValueAdapter`, why can updating a non-existent ID create a new entry?
4. What is the difference between update-only and upsert?
5. Why does `repository.save(entity)` not guarantee that an entity already exists before updating?
6. Why can checking `findById` followed by calling `update` still suffer from a race condition?
7. Which HTTP status should a duplicate ID error map to in a creation API?
8. If a custom adapter throws `DataIntegrityViolationException` instead of `DuplicateKeyException`, where should the application handle it?

**Answer hints:** duplicate when in the same keyspace with the same ID; `insert` checks existing keys and throws `DuplicateKeyException`; `Map.put` creates an entry if the key is absent; update-only rejects missing records while upsert creates them; `save` relies on `isNew` rather than querying the store to verify existence; the entity can be deleted between the read and write steps; conflict errors are typically 409; handle translator/exceptions at the persistence or service boundary.

## References

- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [MapKeyValueAdapter API](https://docs.spring.io/spring-data/keyvalue/docs/current/api/org/springframework/data/map/MapKeyValueAdapter.html)
- [SimpleKeyValueRepository source](https://github.com/spring-projects/spring-data-keyvalue/blob/main/src/main/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.java)
- [DuplicateKeyException API](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/dao/DuplicateKeyException.html)

## Conclusion

When inserting into an already-existing address, Spring Data KeyValue reports `DuplicateKeyException` to protect the existing record. With `MapKeyValueAdapter`, `update` uses a `put` operation so a non-existent key can be newly created; that is upsert-like behavior rather than update-only. If business rules require the entity to exist, the service must verify existence and report a not-found error, while accounting for race conditions between checking and writing. Choose insert, update, or upsert according to your business contract, understand your adapter's semantics, and translate storage exceptions into clear responses at the application boundary.
