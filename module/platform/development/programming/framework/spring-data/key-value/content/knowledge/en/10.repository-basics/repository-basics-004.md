# Saving with save and How SimpleKeyValueRepository Chooses insert or update

`KeyValueRepository.save(entity)` is the familiar API for saving a domain object. However, `save` does not simply mean "try insert, and if duplicate, update". In Spring Data KeyValue's standard repository implementation, `SimpleKeyValueRepository` queries metadata to check whether the entity is new through `EntityInformation.isNew(entity)`. If the entity is new, the repository calls `KeyValueOperations.insert(entity)`; if the entity already exists according to that detection strategy, the repository calls `KeyValueOperations.update(id, entity)`.

Therefore, the outcome of `save` depends on how Spring Data determines the newness state of an entity. With manually assigned IDs, an object with a non-`null` ID is typically treated as already having an identifier and takes the update branch, even if the application has never saved it before. Understanding this rule helps avoid using `save` as a duplicate-ID detection mechanism.

## 1. Role of SimpleKeyValueRepository

In an application using Spring Data KeyValue, the repository provides a domain-typed API and delegates storage operations to `KeyValueOperations` (typically supplied by `KeyValueTemplate`). The basic save flow:

```text
ProductRepository.save(product)
          |
          v
SimpleKeyValueRepository
          |
          v
EntityInformation.isNew(product)
          |
      +---+---+
      |       |
    true    false
      |       |
      v       v
 operations.insert(entity)
              operations.update(id, entity)
```

`SimpleKeyValueRepository` does not maintain an in-memory list of saved IDs inside the repository itself. It relies on `EntityInformation`, a Spring Data abstraction describing entity metadata and ID extraction, to decide which branch to execute.

The two branches have different semantics:

- `insert(entity)` requests creating a new entry. If the ID already exists in the keyspace, the template may throw `DuplicateKeyException`.
- `update(id, entity)` writes the entity at the specified ID through the adapter. With the Map adapter, the write operation uses `put` semantics, so it may create an entry if the ID does not yet exist.

This means `save` is not an upsert with identical behavior for every entity state. It selects one of two operations based on metadata.

## 2. Declaring the Entity and Repository

Example using `Product` with a `String` ID and its own keyspace:

```java
package com.example.keyvalue.product;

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

Repository:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

`@Id` marks the property used as the identifier; `@KeySpace` specifies the storage scope. The ID type declared in `KeyValueRepository<Product, String>` must match the type of the `id` property.

## 3. How Does Spring Data Determine Whether an Entity Is New?

For repositories based on Spring Data metadata, the newness detection strategy typically checks in the following order:

1. If the entity implements `Persistable`, Spring Data uses the `isNew()` method provided by the entity.
2. If the entity does not implement `Persistable` but has a `@Version` property, metadata may use the version value to detect newness.
3. If there is no version property, Spring Data inspects the ID property.

The default ID-based rules are:

- Reference-type ID is `null`: the entity is considered new.
- Primitive-type ID has the default value `0`: the entity is considered new.
- Non-`null` reference ID or non-`0` primitive ID: the entity is typically considered already existing.

This is a metadata-based state determination, not a query checking whether the entry actually exists in the Map. `isNew` answers the question "is this entity marked as new according to the persistence strategy?", not "does the keyspace currently contain this entry?".

## 4. When the ID Is Auto-Generated or Unassigned

If an entity has a reference ID that is currently `null`, the default strategy treats the entity as new. When calling `save`, `SimpleKeyValueRepository` follows the insert branch.

```java
Product draft = new Product(null, "Mechanical Keyboard");
Product saved = products.save(draft);
```

This example illustrates the new-entity branch based on a `null` ID. For the operation to succeed, the application must have a suitable ID-provisioning mechanism if the adapter/template does not accept `null` IDs. Spring Data KeyValue can use a configured `IdentifierGenerator` when insert needs to generate an identifier; if the application supplies IDs itself, assign the ID before calling the repository.

Do not assume that every adapter generates IDs in the same way. Check your application's generator and mapping configuration. If the ID remains `null` when insert requires a concrete key, the operation may fail.

## 5. When the ID Is Assigned Manually

An entity with a pre-assigned ID is typically not considered new under the default ID-only strategy:

```java
Product product = new Product("P-100", "Mechanical Keyboard");
products.save(product);
```

Because `id` is not `null`, `EntityInformation.isNew(product)` typically returns `false`. `SimpleKeyValueRepository` therefore calls `update("P-100", product)`.

With the Map adapter, `update` maps down to a write operation by ID. If `P-100` does not exist yet, the Map operation can create an entry at that slot; if it already exists, the old value is replaced by the new value. Consequently, the example above is not guaranteed to throw `DuplicateKeyException` when `P-100` already exists.

This usually fits flows that "store the latest state of an object by ID". However, if the business requirement is "create only, and existing IDs must report a conflict", call `KeyValueOperations.insert(...)` explicitly or define a dedicated creation service.

## 6. Illustrating the Two Branches of save

Assume `Product` has no version property and does not implement `Persistable`:

| ID State When Calling `save` | Default `isNew` | Repository Branch | Typical Map Behavior |
|---|---:|---|---|
| `null` | `true` | `insert(entity)` | Creates a new entry if a valid ID or suitable generator exists |
| `P-100` | `false` | `update(P-100, entity)` | Writes value at ID; may create new or replace |
| `0L` with `Long` ID | `false` | `update(0L, entity)` | Writes under key `0L` |
| `0` with `long` ID | `true` | `insert(entity)` | Follows the insert branch per primitive ID rules |

The final behavior still depends on the adapter and ID generator configuration. The table focuses on how Spring Data branches based on metadata, not on atomicity or durability guarantees of the data store.

## 7. Using @Version to Detect Newness

If an entity has a property annotated with `@Version`, the detection strategy can prioritize the version before the ID. An unset version value usually indicates a new entity; for a primitive version property, the default value `0` may also be treated as new.

Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class VersionedProduct {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;

    protected VersionedProduct() {
    }

    public VersionedProduct(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    public Long getVersion() {
        return version;
    }

    public String getName() {
        return name;
    }
}
```

In this example, `version` is a `Long` and initially `null`, so metadata can recognize the entity as new even though `id` has already been assigned. After the entity is saved and the version is populated by the system's mapping mechanism, subsequent saves can follow the update branch.

With the Map adapter, do not assume the version will auto-increment or be checked as an optimistic lock. If the adapter does not set the version after insert, the `Long version` property may remain `null`; in that case, the newness strategy continues to view the entity as new and the next `save` follows insert again. Verify the adapter's behavior and add an appropriate versioning mechanism if needed.

Two roles must be distinguished:

- **Newness detection:** the version can help Spring Data decide whether an entity is new or existing.
- **Optimistic locking:** checking the version on update to prevent overwriting changes from another thread.

Having `@Version` and using it for newness detection does not by itself prove the adapter supports optimistic locking. Verify the versioning, version increment, and conflict detection capabilities of the specific adapter. Do not rely on `@Version` as a concurrency guarantee without verifying it.

## 8. Using Persistable When IDs Are Assigned Manually

Some models always assign an ID before saving, such as a UUID generated in the constructor or a code supplied by an upstream system. In that case, a non-`null` ID does not mean the entity has been persisted. You can implement `Persistable<ID>` to supply the newness state yourself via `isNew()`.

Abbreviated example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class AssignedIdProduct implements Persistable<String> {

    @Id
    private String id;

    private String name;

    @Transient
    private boolean newEntity = true;

    protected AssignedIdProduct() {
    }

    public AssignedIdProduct(String id, String name) {
        this.id = id;
        this.name = name;
        this.newEntity = true;
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public String getName() {
        return name;
    }

    public void markPersisted() {
        this.newEntity = false;
    }
}
```

The corresponding repository must declare the exact entity and ID types:

```java
public interface AssignedIdProductRepository
        extends KeyValueRepository<AssignedIdProduct, String> {
}
```

When `isNew()` returns `true`, `save` chooses insert even if the ID is already assigned. After insert succeeds, the application must transition the entity to the persisted state. The field is annotated with `@Transient` so it does not become domain data stored alongside the entity.

With the example above, the call flow can be expressed as:

```java
AssignedIdProduct saved = assignedProducts.save(product);
saved.markPersisted();
```

This snippet only illustrates updating the flag after a successful insert. Make sure the marked instance is the instance the application continues to use; if the adapter creates a copy or reconstructs the entity on read, you must synchronize the `isNew` state according to the corresponding lifecycle.

This is an illustrative example of the mechanism, not a complete lifecycle implementation for every adapter. With the Map adapter keeping the same object reference, the flag may remain on the instance after calling `markPersisted()`. With an adapter that reconstructs objects on read, the transient field may revert to its default value; the application needs callbacks or an appropriate persisted-state initialization mechanism. If `isNew()` state is inaccurate, the repository may choose the wrong insert or update branch.

Do not implement `Persistable` just to force `save` onto a desired branch without defining how the `isNew` flag is updated after insert and after load. If you use this mechanism, test both newly created entities in the application and entities read back from the adapter.

## 9. Choosing insert/update Is Not an Existence Check

`EntityInformation.isNew(entity)` is a decision based on metadata or the `Persistable` contract. It is not an `existsById` call.

This produces cases to watch out for:

- Entity with a pre-assigned ID and no version or `Persistable`: typically treated as existing and routed to update.
- Entity with a `null` ID: typically treated as new and routed to insert.
- Entity implementing `Persistable` returning `true`: routed to insert, even if the ID is non-`null`.
- Entity implementing `Persistable` returning `false`: routed to update, even if no entry exists for the ID yet, which depending on the adapter may create a new entry.

Therefore, do not use `save` as a general duplicate-ID check. If creation-only rules are needed, use `insert` to express the requirement explicitly and handle `DuplicateKeyException`.

## 10. Updating an Existing Entity

When an entity is determined to be existing, `SimpleKeyValueRepository` calls `update(id, entity)`. Example:

```java
Product current = products.findById("P-100").orElseThrow();

Product changed = new Product(
        current.getId(),
        "Wireless Keyboard"
);

Product saved = products.save(changed);
```

The ID is still `P-100`, so the entity is typically evaluated as existing under the default strategy and follows the update branch. The Map adapter writes the new value at the same slot. If using another adapter, check update semantics and guarantees around transactions, versioning, or conditional updates.

The example creates a new object from the read data retaining only the two fields in the illustrative class. In a real application, preserve other domain properties when creating an updated copy, or mutate the object through appropriate domain methods.

## 11. Testing the insert and update Branches of save

An integration test can verify behavior according to the entity's newness strategy. The example below assumes the repository is configured with the Map adapter and `Product` has a `String` ID:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductRepositorySaveTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clearStore() {
        products.deleteAll();
    }

    @Test
    void saveWithAssignedIdStoresTheEntity() {
        Product product = new Product("P-100", "Keyboard");

        products.save(product);

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
    }

    @Test
    void saveAgainWithSameIdReplacesTheStoredValue() {
        products.save(new Product("P-100", "Keyboard"));

        products.save(new Product("P-100", "Wireless Keyboard"));

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Wireless Keyboard");
    }
}
```

These two tests illustrate the behavior of an entity with a manually assigned ID and no version property or `Persistable`. They do not prove that `save` rejects duplicate IDs; on the contrary, they show that the update branch can replace the value at the same ID in the Map adapter.

Separate tests should be added for:

| Case | What to Verify |
|---|---|
| `null` ID | `isNew` chooses insert and the ID generator/configuration works properly |
| Pre-assigned ID, no version | The entity is evaluated by ID and follows the corresponding branch |
| `null` version | Version metadata identifies a new entity if supported by the active strategy |
| `Persistable.isNew() == true` | Repository chooses insert |
| `Persistable.isNew() == false` | Repository chooses update |
| Duplicate ID on insert branch | Template detects duplicates by keyspace if supported by the adapter |
| Update with non-existent ID | Verify adapter behavior, especially that Map `put` may create an entry |
| Load entity then save again | Newness state is not misconfigured after mapping |

## 12. Common Mistakes

### Thinking save Always Inserts First

`SimpleKeyValueRepository` checks `isNew` first. An entity with a pre-assigned ID can go straight to update without calling insert.

### Using save to Detect Duplicate IDs

If the ID is already assigned and the entity is treated as existing, the update branch may overwrite the old value. Use `KeyValueOperations.insert` when creation semantics and duplicate rejection are required.

### Assuming a Non-null ID Means Data Is Definitely Saved

A non-`null` ID is only a signal in the default newness strategy. It is not proof that the keyspace currently holds that entry.

### Implementing Persistable but Forgetting to Update isNew

If `isNew()` always returns `true`, every save tries to insert and may encounter duplicates. If it always returns `false`, new entities may go through update and bypass creation policies. Manage this state across the entity lifecycle.

### Treating @Version as an Optimistic Locking Guarantee

Version can affect how new entities are detected, but version checking on write depends on the adapter. Verify adapter semantics before relying on version to prevent lost updates.

### Ignoring Differences Between Template and Repository

`KeyValueTemplate.insert` and `KeyValueRepository.save` have different contracts. When explicit control over creation vs. update is needed, choose the API whose semantics match the requirement.

## 13. Checklist Before Using save

- [ ] The entity has an `@Id` property whose type matches the repository's ID type.
- [ ] The keyspace is properly defined for the domain type.
- [ ] You know whether the entity's newness is detected by ID, version, or `Persistable`.
- [ ] If IDs are assigned manually, you have determined what `isNew` returns.
- [ ] If using `@Version`, both newness detection and adapter version support have been verified.
- [ ] If using `Persistable`, the `isNew` state is updated after insert and after load.
- [ ] `insert` has been chosen if business logic requires rejecting existing IDs.
- [ ] It is understood that adapter updates may create an entry if the ID does not exist yet.
- [ ] Tests exist for the insert and update branches under the actual configuration.

## 14. Self-Check Exercises

1. Which component does `SimpleKeyValueRepository.save` rely on to choose insert or update?
2. Why can an entity with a manually assigned ID `P-100` follow the update branch even on its very first save?
3. Is `EntityInformation.isNew` the same as `existsById`? Explain.
4. How can `@Version` affect new-entity detection?
5. When should you implement `Persistable`?
6. Why is `repository.save` not the right choice if the requirement is to create new records and reject duplicate IDs?
7. Why must you test a `Persistable` entity after reading it back from the adapter?

**Hint:** For each example, write down the ID value, version, and `isNew()` result before calling `save`. From there determine whether the repository will call `insert` or `update`, and then consider how the adapter handles that operation.
