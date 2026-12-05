# Identifier Errors, Duplicate Keys, and Saved Data Not Found

When an entity has been saved but cannot be found when read back, the cause usually lies in the identifier contract or the storage scope. Spring Data KeyValue locates an entry by the pair **keyspace + ID**. If the ID is not mapped properly, the ID value changes, the keyspace at write time differs from the keyspace at read time, or two entities share the same key pair, the result can be an overwrite, a duplicate key error, or `Optional.empty()`.

A key point to understand is that `repository.save(entity)` is not always an insert operation. Spring Data checks whether the entity is new and then chooses `insert` or `update`. When diagnosing, inspect the ID, keyspace, and save branch before concluding that the adapter lost data.

## 1. The Keyspace and ID Pair Locates the Entity

Spring Data KeyValue groups data by keyspace. Each entity inside a keyspace is located by its ID:

~~~text
products
├── p-100 -> Product
└── p-200 -> Product

customers
└── p-100 -> Customer
~~~

ID `p-100` can appear in both `products` and `customers` because the two entries belong to different keyspaces. However, if two entities both write to the `products` keyspace with ID `p-100`, they are competing for the same slot.

The default keyspace is derived from the entity type if not declared explicitly. You can specify a name explicitly using `@KeySpace`:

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

    public void setId(String id) {
        this.id = id;
    }
}
~~~

Here:

- `@KeySpace("products")` specifies the storage region for `Product`.
- `@Id` marks the property as the ID.
- The ID must have a stable value that is unique within that keyspace.
- The ID type in the repository must match the type of the ID property.

With Spring Data KeyValue, use `org.springframework.data.annotation.Id` to declare the ID for Spring Data mapping. Do not rely on an identically named annotation from another persistence API if the KeyValue mapping context does not recognize that annotation.

## 2. Repository Generic Must Match the Entity's ID Type

If the ID property is `String`, the repository should declare `KeyValueRepository<Product, String>`:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

If the entity uses `UUID`, the corresponding repository must declare `KeyValueRepository<Product, UUID>`. Do not declare `String` just because HTTP requests pass IDs as strings and assume the Map adapter will automatically convert every value.

Maps use Java's key equality rules. The following values are distinct keys:

~~~java
Object first = "42";
Object second = 42L;

System.out.println(first.equals(second)); // false
~~~

Therefore, `findById("42")` will not find an entry written with a `Long` ID of value 42. Convert the ID once at the application boundary and use the same type across all write, read, update, and delete paths.

## 3. Checking How Spring Data Detects New Entities

When `save(entity)` is called, the repository implementation uses `EntityInformation.isNew(entity)` to decide which operation to run:

- New entity: calls `KeyValueOperations.insert(entity)`.
- Existing entity according to the detection strategy: calls `KeyValueOperations.update(id, entity)`.

Spring Data supports the following new-entity detection strategies:

| Strategy | Condition Considered a New Entity |
|---|---|
| `@Version` inspection | Wrapper version property is `null`; primitive type has default value 0 |
| `@Id` inspection | If no version property exists, wrapper ID is `null`; primitive ID has default value 0 |
| `Persistable.isNew()` | Entity supplies the result itself via the `isNew()` method |

If an entity has `@Version`, Spring Data checks the version before the ID. Thus an entity with a pre-assigned ID whose version is still `null` can be considered a new entity. Conversely, an entity with a non-null ID and no version is typically considered existing.

If an entity implements `Persistable`, Spring Data delegates the decision to the entity's `isNew()`. In that case, ensure the new/existing state returned by the application matches the entity's actual lifecycle; a wrong return value can send `save()` down the wrong insert or update branch.

This is why `save()` cannot simply be assumed to mean "if ID is present, insert" or "if ID is not yet in the Map, auto-insert". Inspect the entity detection strategy of the model in use.

## 4. Distinguishing save, insert, and update

The three operations serve different purposes:

| API | Role | Behavior to Remember |
|---|---|---|
| `repository.save(entity)` | Save according to entity state | Chooses insert or update based on `isNew` |
| `operations.insert(entity)` | Insert a new entity | Can generate an ID if needed and mapping has a suitable ID property |
| `operations.insert(id, entity)` | Insert with specified ID | ID must not be null; if the key already exists in the keyspace, a duplicate key error is thrown |
| `operations.update(id, entity)` | Write update under specified ID | Uses the supplied ID to locate the entry |

Repository example with a pre-assigned ID:

~~~java
Product product = new Product("p-100", "Keyboard");
Product saved = productRepository.save(product);
~~~

If the entity has no version property and the ID is already non-null, the default strategy usually treats the entity as existing and takes the update branch. If the business requirement is create-only and must reject an already-used ID, call an insert-only operation at the appropriate layer instead of relying on `save()`:

~~~java
operations.insert("p-100", new Product("p-100", "Keyboard"));
~~~

In `KeyValueTemplate`, insert checks whether the ID already exists in the keyspace before writing; if an entry is already present, the insert operation throws `DuplicateKeyException`. This behavior differs from `save()`, which can enter the update branch when the entity is recognized as not new.

Do not use `save()` as a create-only guarantee. If the business logic needs duplicate prevention, choose insert-only and still handle concurrency errors at the adapter/backend because a separate existence check before insert does not replace an atomic insert operation.

## 5. Auto-Generated IDs and Ignoring the Return Value

`KeyValueOperations.insert(entity)` requires the entity to have an ID property to which `IdentifierGenerator` can assign a value if the ID is not yet set. The method returns the inserted entity; retain the return value, especially when the entity model is immutable or mapping creates a new instance:

~~~java
Product draft = new Product(null, "Keyboard");

Product saved = operations.insert(draft);

if (saved.getId() == null) {
    throw new IllegalStateException("Entity does not have an ID after insert");
}

Product loaded = productRepository.findById(saved.getId())
    .orElseThrow();
~~~

ID generation capability depends on the property type and the configured `IdentifierGenerator`. If using a custom ID type, check that the generator can produce that type or provide a suitable implementation.

A common mistake is ignoring the returned entity and then continuing to read with a null ID:

~~~java
operations.insert(draft);

// Wrong: draft may not be the instance carrying the generated ID
productRepository.findById(draft.getId());
~~~

Use the entity returned from `insert` or `save` as the source of the ID. If the ID is assigned explicitly, verify the value before writing and use that exact value for subsequent reads.

## 6. Why Can insert Throw a Duplicate Key Error?

A `DuplicateKeyException` on an insert operation indicates that the keyspace already contains an entry with that ID. Common causes:

- Two requests generate the same ID concurrently.
- A fixed ID is assigned in a fixture or seed data and tests re-run against the same store.
- The ID generator does not guarantee uniqueness within the keyspace scope.
- Two entity types share the same `@KeySpace` without a shared ID scheme.
- Old data was not cleaned up when re-running an initialization job.

Example of two entity types sharing a keyspace:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
class Product {
    @Id
    private String id;
}

@KeySpace("catalog")
class ServicePlan {
    @Id
    private String id;
}
~~~

If `Product` and `ServicePlan` both use ID `item-1`, they can collide on the same slot in the `catalog` keyspace. Separate their keyspaces if they have independent lifecycles, or generate globally unique IDs across the entire keyspace if sharing is intentional.

Do not catch `DuplicateKeyException` and silently fall back to update. Doing so can overwrite another request's data. If the business logic allows upsert, express those semantics explicitly in the service and check update permissions.

## 7. Why Does findById Fail Immediately After Saving?

If `save` or `insert` does not throw an error but querying finds nothing, inspect the following cause groups:

| Cause | Symptom | How to Check |
|---|---|---|
| ID was generated, but caller uses old/null ID | Returned entity has a different ID from the input object | Use the entity returned from save/insert |
| ID has a different type | Displayed value looks the same, but runtime type differs | Log the value and `id.getClass()`; align ID types |
| Different keyspace | Written with one entity type, read with another type having a different keyspace | Check `@KeySpace` and the passed-in type |
| Passed ID differs from entity's ID | Template writes with external ID while `@Id` property holds another value | Ensure passed ID and entity ID match |
| ID mutated after saving | Entry remains under the old key while caller reads under the new key | Treat ID as immutable after insert |
| Repository uses a different adapter | Write and read go through two different template/store instances | Check wiring and repository/template beans |
| Data overwritten or deleted | `findById` returns empty after another operation | Check duplicate IDs, updates, deletes, and lifecycle events |

`findById(id, type)` uses both the ID and the entity type to resolve the keyspace. Therefore, checking only the ID string in logs is not enough. You must verify the exact runtime type of the ID, the exact entity type, and the exact keyspace.

Write and read examples should use the same repository:

~~~java
Product saved = productRepository.save(
    new Product("p-200", "Wireless Mouse")
);

Product loaded = productRepository.findById(saved.getId())
    .orElseThrow(() -> new IllegalStateException(
        "Saved product not found: " + saved.getId()
    ));

System.out.println(loaded.getName());
~~~

If this minimal snippet works while the real application fails to find the entity, trace the services, mappers, adapters, and repository beans injected along each call path.

## 8. Mismatch Between Adapter Keyspace and Template Entity Type

At the adapter level, operations typically accept a keyspace as a `String`. At the `KeyValueOperations` level, operations accept `Class<?>` and the template resolves the keyspace from metadata.

Example:

~~~java
operations.insert(new Product("p-300", "Monitor"));

Optional<Product> found =
    operations.findById("p-300", Product.class);
~~~

Both calls use the same entity type, so the template resolves the same keyspace. If you call:

~~~java
operations.findById("p-300", Customer.class);
~~~

the template searches in the `Customer` keyspace rather than inferring from the ID that it should look up a `Product`. An empty result in this case does not prove `Product` data was lost.

When sharing `@KeySpace` across a superclass and subclass, the template API also applies assignability rules. `findAll(BaseType.class)` can return subtype instances in that keyspace; `findAll(SubType.class)` only returns instances assignable to the requested subtype. Check the actual runtime class of the entity when querying across a hierarchy.

## 9. Step-by-Step Diagnosis

When newly saved data cannot be found, follow this sequence:

1. **Retain the returned entity:** log the ID from the result of `save` or `insert`, not only the input object.
2. **Verify ID type:** record the value, runtime class, and ID normalization rules.
3. **Check mapping:** confirm `@Id` is recognized by Spring Data and there is only one intended identifier property.
4. **Check entity state:** determine `isNew` based on version, ID, or `Persistable`.
5. **Check keyspace:** determine the keyspace of the entity type on both write and read operations.
6. **Check save branch:** identify whether the operation took the insert or update path; check for `DuplicateKeyException` if inserting.
7. **Read back through the same repository:** try `existsById`, `findById`, `count`, and `findAll` within the same application context.
8. **Inspect adapter/template:** ensure the writer repository and reader use the same store instance or same backend.
9. **Check post-write operations:** look for updates, deletes, clears, cleanup jobs, or event listeners that may have modified the data.
10. **Create an isolated test:** use a fresh adapter, deterministic IDs, and an explicit keyspace to reproduce the bug.

You can write structured diagnostic logs:

~~~java
log.debug(
    "Saving entityType={}, id={}, idType={}, keyspace={}",
    product.getClass().getName(),
    product.getId(),
    product.getId() == null ? "null" : product.getId().getClass().getName(),
    "products"
);
~~~

The keyspace name in the log should come from metadata or the entity's actual configuration rather than hard-coding a value if the entity uses dynamic keyspaces.

## 10. Notes When Upgrading or Changing the Identifier Model

Changing an entity's class name, package, or `@KeySpace` value can cause the keyspace to resolve differently than before. Changing the ID type or normalization rules can also cause new code to look up a different key than the one previously written.

Example:

- Previously the entity used the default keyspace derived from the class name.
- After an upgrade, the class was renamed or switched to `@KeySpace("products-v2")`.
- Old data remains in the old keyspace if the adapter/backend has no automatic migration.
- The new repository reads the new keyspace and returns `Optional.empty()`.

Similarly, switching an ID from `Long` to `String` can make `42L` and `"42"` two distinct keys. Plan a migration instead of assuming Spring Data will automatically rename keyspaces or convert all stored IDs.

A safe upgrade procedure should include:

1. Finalize the new keyspace and ID rules.
2. Read data from the old keyspace/ID.
3. Convert and check for collisions before writing.
4. Write to the new keyspace or ID.
5. Reconcile record counts and sample records.
6. Switch readers to the new format.
7. Delete old data only after confirming rollback capability or having a suitable backup.

For a pure in-memory Map adapter, data does not survive restarts without a separate persistence mechanism; migration can only process data still in the process's store or from another preserved data source.

## 11. Testing IDs and Duplicate Keys

A basic test should confirm that the returned ID can be read back:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductIdentityTest {

    @Autowired
    private ProductRepository products;

    @Test
    void savesAndReadsByTheSameId() {
        Product saved = products.save(
            new Product("p-500", "Webcam")
        );

        assertThat(saved.getId()).isEqualTo("p-500");
        assertThat(products.findById(saved.getId())).isPresent();
    }
}
~~~

If you need to test insert-only behavior and duplicate IDs, use template/operations:

~~~java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.dao.DuplicateKeyException;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@SpringBootTest
class DuplicateProductIdTest {

    @Autowired
    private KeyValueOperations operations;

    @Test
    void insertRejectsAnExistingKey() {
        operations.insert("p-501", new Product("p-501", "Speaker"));

        assertThatThrownBy(() ->
            operations.insert("p-501", new Product("p-501", "Headphones"))
        ).isInstanceOf(DuplicateKeyException.class);
    }
}
~~~

These tests need an isolated store or data cleaned between runs. Add test cases for two entities in the same keyspace, two different keyspaces, IDs with different runtime types, generated IDs, and keyspaces changed after migration.

## 12. Checklist Before Concluding a Bug

- [ ] Entity has the proper `org.springframework.data.annotation.Id`.
- [ ] Entity ID type matches the repository's generic ID type.
- [ ] ID is stable, non-null after insert, and not mutated after saving.
- [ ] The entity returned from `save` or `insert` is used when IDs can be generated.
- [ ] `isNew` selection of insert/update via `@Version`, `@Id`, or `Persistable` is understood.
- [ ] Insert-only is used when business logic requires rejecting existing keys.
- [ ] It is not assumed that `save` always checks for duplicates like insert does.
- [ ] The keyspace + ID pair and entities sharing a keyspace are verified.
- [ ] The same keyspace and entity type are used when reading back.
- [ ] The repository/template is verified to use the same adapter/store.
- [ ] Updates, deletes, clears, or cleanup jobs running after writes are checked.
- [ ] A migration plan exists when changing keyspace, ID type, or normalization rules.
- [ ] Integration tests cover save/read, generated IDs, and duplicate inserts.

By properly diagnosing the keyspace and ID pair while understanding the insert/update branches of `save()`, you can distinguish mapping errors, duplicate keys, wrong-scope reads, and overwritten data. Keep IDs stable, use the same data type across every operation, and explicitly test create-only behavior if business rules disallow overwriting.

## References

- [Spring Data KeyValue — Core Concepts](https://docs.spring.io/spring-data/keyvalue/reference/repositories/core-concepts.html)
- [Spring Data KeyValue — KeyValue Operations](https://docs.spring.io/spring-data/keyvalue/reference/keyvalue.html)
- [KeyValueTemplate API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueTemplate.html)
- [KeyValueOperations API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/KeyValueOperations.html)
- [SimpleKeyValueRepository API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/repository/support/SimpleKeyValueRepository.html)
- [IdentifierGenerator API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/IdentifierGenerator.html)
