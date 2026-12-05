# Keyspace Mismatch Due to Annotations, Inheritance, or Class Renaming

In Spring Data KeyValue, a keyspace is the logical storage area that the adapter uses to group entities. An entity may be written successfully yet subsequent reads still return empty if the write and read operations resolve to two different keyspaces. This error often surfaces after changing the `@KeySpace` value, changing entity inheritance, renaming a class or package when using a class-name-based resolver, or configuring a custom `KeySpaceResolver`.

When diagnosing, compare the actual resolved keyspace for that exact entity type on both the write path and the read path. Do not rely solely on repository names or assumed table names. With the Map adapter, each keyspace corresponds to a separate Map region; data in the old keyspace does not automatically move to the new keyspace when metadata changes.

## 1. Keyspace Determines Where an Entity Is Stored

Spring Data KeyValue maps an entity to a locating pair consisting of a keyspace and an ID:

~~~text
Entity Product
    |
    +-- keyspace: products
    |
    +-- id: P-100
            |
            v
       Adapter / Store
            |
            v
       products["P-100"] = Product
~~~

The ID identifies an entity within a keyspace. The keyspace identifies the data group containing that entity. Two entities with the same ID but in two different keyspaces can exist independently; two entities with the same keyspace and same ID will compete for the same storage slot.

In Spring Data KeyValue, the keyspace is typically determined through entity metadata and the `KeySpaceResolver` mechanism. The `@KeySpace` annotation lets you declare an explicit keyspace name on the entity type. If omitted, the result depends on the configured resolver; some configurations use the class name as a basis. When a custom resolver is used, that resolver's rules are the authoritative source.

What matters is that the same entity type resolves consistently across operations:

- Insert or update.
- Find by ID.
- Query by property.
- Count and exists.
- Delete by ID or by entity type.

If one operation path uses `products` while another uses `Product` or `catalog-products`, the two paths are accessing two different data regions.

## 2. Declaring a Stable Keyspace with @KeySpace

Example of an entity declaring an explicit keyspace:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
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
~~~

Repository:

~~~java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
~~~

In this example, the keyspace name is chosen based on the data concept `catalog-products`. If the Java class is renamed from `Product` to `ProductRecord`, the keyspace name remains unchanged as long as the annotation and current resolver continue to use this value.

You should use a constant or consistent convention for keyspace names if multiple components need to reference them. Avoid duplicating strings in multiple places and accidentally producing different values due to typos or letter casing.

### Distinguishing Class Name from Keyspace Name

| Component | Example | Role |
|---|---|---|
| Java class name | `Product` | Entity type in code |
| Package | `com.example.catalog` | Class namespace |
| Repository name | `ProductRepository` | Data access API |
| Keyspace | `catalog-products` | Logical data group in adapter |
| ID | `P-100` | Entity identifier within keyspace |

Renaming the repository usually does not change the keyspace automatically. Renaming the entity can affect it if the resolver is based on the class name. Changing the `@KeySpace` value directly affects the data region to which the entity resolves.

## 3. Common Symptoms of Keyspace Mismatch

Several symptoms help narrow down the issue:

| Symptom | Possibility to Check |
|---|---|
| Insert succeeds but `findById` returns empty | Read path resolves a different keyspace than write path |
| Repository count is 0 even though store has data | Repository is looking at a different keyspace |
| Old data disappears after renaming a class | Resolver may use class name as keyspace |
| Only subclass can read data; base type cannot | Metadata or resolver differs by concrete type |
| Two entity types write the same ID and one disappears | Both entities share the same keyspace and ID |
| Fails in only one environment | Different resolver config, package scan, or dependency version |
| Old data remains in adapter but application cannot see it | Old keyspace was not migrated or no entity type resolves to it anymore |

Not every empty result is caused by keyspace mismatch. You must also check the ID, ID type, mapping, adapter instance, and store lifecycle. With the Map adapter, restarting the JVM also clears in-memory data; that is a different cause from resolving the wrong keyspace.

## 4. Keyspace Mismatch from Changing Annotations

Suppose the initial version declares:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

The application writes an entity with ID `P-100` to the `products` keyspace. Later an unintended change edits the annotation:

~~~java
@KeySpace("product")
public class Product {
    @Id
    private String id;
}
~~~

The values `products` and `product` are two different names. When running the new version:

- Insert/update commands use the new metadata and write to `product`.
- `findById` also resolves using the new metadata and searches inside `product`.
- Data remaining in `products` does not automatically move to `product`.
- A tool or code reading the old keyspace directly can still see old data if the adapter still holds it.

With the Map adapter, these are typically two distinct Maps in the same store. Changing the annotation is not a keyspace rename operation with migration.

### Typos and Letter Casing

The keyspace is a name passed down to the adapter. With a Map using String keys, values differing in case or characters are distinct keys:

~~~text
catalog-products
Catalog-Products
catalog-product
catalog_products
~~~

Do not rely on a backend normalizing names according to its own rules. Treat the keyspace name as an exact identifier and keep its spelling identical across all environments.

### How to Prevent

- Choose keyspace names after the data concept, not transient class names.
- Explicitly place `@KeySpace` on important entities.
- Centralize keyspace names in a shared convention or constant.
- Add tests confirming the keyspace does not change unintentionally.
- Treat changing an annotation value as a schema change requiring a migration plan.

## 5. Keyspace Mismatch from Entity Inheritance

Inheritance makes keyspace resolution more complex because an entity may take metadata from a parent class or declare its own metadata on the subclass.

Example of a model with a base class:

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.annotation.Id;

public abstract class CatalogItem {

    @Id
    private String id;

    private String title;

    protected CatalogItem() {
    }

    protected CatalogItem(String id, String title) {
        this.id = id;
        this.title = title;
    }

    public String getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
~~~

Two concrete types can choose two separate keyspaces:

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-books")
public class Book extends CatalogItem {

    private String isbn;

    protected Book() {
    }

    public Book(String id, String title, String isbn) {
        super(id, title);
        this.isbn = isbn;
    }
}
~~~

~~~java
package com.example.keyvalue.catalog;

import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-devices")
public class Device extends CatalogItem {

    private String manufacturer;

    protected Device() {
    }

    public Device(String id, String title, String manufacturer) {
        super(id, title);
        this.manufacturer = manufacturer;
    }
}
~~~

In this design, each concrete type declares its own keyspace. The ID metadata resides on the parent class, while the keyspace is explicitly chosen on the concrete entity class.

### Annotations on a Base Class Should Not Be Assumed to Always Apply as Expected

Java has its own annotation inheritance rules: an annotation is reflected via Java's inherited reflection mechanism only if the annotation has suitable metadata; those rules do not automatically include interfaces. Spring also has merged annotation lookup utilities and may inspect meta-annotations or hierarchies in its own way.

Therefore, when placing `@KeySpace` on a base class and using multiple subclasses, verify the behavior of the exact Spring Data KeyValue version in use. Determine:

1. Whether `@KeySpace` in your dependency version is marked with `@Inherited`.
2. Which annotation lookup approach `KeySpaceResolver` uses.
3. Whether the mapping context registers the base type or the concrete type as the persistent entity.
4. Whether a subclass has its own annotation that overrides or alters the resolution result.

Do not assume that "child class extends parent class" guarantees the child class uses the same keyspace. Nor assume the opposite that a subclass necessarily has its own keyspace. Verify via metadata and an integration test.

### Choosing Separate or Shared Keyspaces for Subclasses

There are two valid designs depending on the data model:

**Separate keyspace for each concrete type**

~~~text
catalog-books   -> Book ID -> Book
catalog-devices -> Device ID -> Device
~~~

Appropriate when each type has its own lifecycle, queries, or management rules. Both types can use the same ID without overwriting each other because their keyspaces differ.

**One shared keyspace for a polymorphic collection**

~~~text
catalog-items -> ID -> Book or Device
~~~

If choosing this design, explicitly declare the same keyspace value on the concrete entity types and guarantee unique IDs across the entire collection. For example, if a `Book` has ID `42`, a `Device` cannot simultaneously use ID `42` in the same keyspace if the adapter stores entries by the keyspace/ID pair.

Do not mix the two strategies unintentionally. If the parent class and child class resolve differently across operations, an entity can be written in one place and read in another.

## 6. ID Collisions When Multiple Entities Share a Keyspace

A shared keyspace means entities share the same ID namespace. Example:

~~~text
catalog-items
    |
    +-- "42" -> Book
    |
    +-- "42" -> Device   (later write may replace earlier entry)
~~~

If the adapter locates entries solely by keyspace and ID, the same pair of values cannot represent two independent entities. This can cause:

- Overwriting an entity of another type.
- Reading an object of an unexpected type.
- Conversion or type-casting errors when the repository reads data.
- Queries returning data from the wrong business set.

If sharing a keyspace is necessary, design namespaced IDs:

~~~text
book:42
device:42
~~~

Or use a global ID issued from a shared source. If entity types have different identification rules and do not need polymorphic queries, separate keyspaces are usually easier to manage.

## 7. Keyspace Mismatch After Renaming a Class or Package

Some configurations can resolve keyspaces based on the class name when no explicit annotation is present. In that case, refactoring the class name or package can change the value returned by the resolver.

Example before refactoring:

~~~java
package com.example.legacy;

public class Product {
    // Entity metadata
}
~~~

After refactoring:

~~~java
package com.example.catalog.domain;

public class ProductRecord {
    // Entity metadata
}
~~~

If the resolver uses the class name or fully qualified class name, the resolved result can change with the new name or package. Data already written under the old keyspace does not move automatically.

The impact depends on the resolver:

| Code Change | Class-Name-Based Resolver | Explicitly Declared Keyspace |
|---|---|---|
| Rename simple class name | May change | Unchanged if annotation stays the same |
| Change package | May change if fully qualified name is used | Unchanged if annotation stays the same |
| Rename repository | Usually no effect | No effect |
| Change `@KeySpace` value | Annotation-aware resolver may change | Changes directly |
| Change resolver implementation | May change many entities | May change if new resolver ignores annotation |

Renaming a class is not a data migration. If data must survive refactoring, stabilize the keyspace with an annotation or a resolver with compatible rules.

### Keeping the Keyspace Stable Before Refactoring

Before:

~~~java
public class Product {
    @Id
    private String id;
}
~~~

After standardization:

~~~java
@KeySpace("catalog-products")
public class ProductRecord {
    @Id
    private String id;
}
~~~

The keyspace name remains stable across the class rename, provided the previous version already used the same keyspace name or a migration moves data from the old name to the new name.

If the previous version wrote data to the default keyspace derived from the class name, simply adding a new annotation still creates a different keyspace. In that case, you must migrate the data or maintain a compatibility period to read the old region.

## 8. Role of KeySpaceResolver

`KeySpaceResolver` is the abstraction responsible for determining the keyspace name for an entity type. It decouples the namespace decision from CRUD operations.

When diagnosing, locate the resolver used by the mapping context and check the output for each concrete type:

~~~text
Book.class
   |
   v
KeySpaceResolver
   |
   v
catalog-books

Device.class
   |
   v
KeySpaceResolver
   |
   v
catalog-devices
~~~

A custom resolver may apply rules such as:

- Reading the value from `@KeySpace`.
- Using a shared namespace for entities in a group.
- Adding a prefix by tenant or bounded context.
- Deriving from class or package metadata.

The resolver must produce stable and predictable results. If the prefix depends on a tenant, the same read and write operations must use the same tenant context. If the tenant context is missing or differs, the application can access the wrong keyspace.

Do not implement a custom resolver without tests covering:

- All supported entities.
- Subclasses and base classes.
- Missing or empty annotation values.
- Renamed classes.
- Prefixes, tenants, or namespaces.
- Letter-casing rules.

If the resolver is a bean or exposed through application configuration, you can log resolved results at startup or in diagnostic mode. If the resolver cannot be accessed directly, set a breakpoint in the resolve method while invoking `insert` and `findById`.

## 9. Keyspace Mismatch Diagnostic Workflow

When an entity can be written but cannot be read back, proceed in order:

**Step 1: Identify the exact entity type**

Check the actual class passed into the repository/template. A base type and a subclass may resolve differently. Pay special attention to repository generics and the class argument in `findById` calls.

**Step 2: Read annotations on the concrete type**

Verify the import is `org.springframework.data.keyvalue.annotation.KeySpace`. Check the annotation value on the concrete entity class, not only on the base class.

**Step 3: Inspect the resolver**

Determine whether the default resolver or a custom resolver is active. Check the resolved result for the entity type on both the write path and the read path.

**Step 4: Compare keyspace strings exactly**

Compare the entire string, including prefixes, hyphens, whitespace, and letter case. Do not rely on visually comparing class names or repository names.

**Step 5: Compare IDs**

Check both the ID value and ID type. Same keyspace with different IDs still will not find the entity. A String ID `"42"` and a numeric ID `42` should not be assumed to be the same key either.

**Step 6: Verify the adapter/store**

Ensure read and write operations use the same adapter/store. Two application contexts or two separate Map adapters can hold two independent datasets even when keyspace and ID match.

**Step 7: Check recent changes**

Review changes to `@KeySpace`, class names, packages, base classes, resolvers, repository scan configuration, and dependency versions.

**Step 8: Determine whether old data still exists**

With the Map adapter, check within the same process and the same store. If the JVM has restarted, old in-memory data is gone; you cannot conclude it merely sits in another keyspace.

### Quick Isolation Table

| Observation | Check Next |
|---|---|
| Write and read with same class and same ID, but not found | Resolver, adapter instance, ID type |
| Written via subclass, read via base class | Keyspaces of both types and mapping metadata |
| Fails only after rename/refactor | Class-name-based resolver and old keyspace |
| Fails after changing annotation | Old/new values and data in old namespace |
| Two entity types replace each other's data | Same keyspace and colliding IDs |
| Works locally, fails in another environment | Resolver bean, profile, package scan, dependency version |

## 10. Example Test to Guard the Chosen Keyspace

A simple test should confirm that the repository can write and read back an entity through the same mapping:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class ProductKeySpaceIntegrationTest {

    @Autowired
    private ProductRepository products;

    @BeforeEach
    void clean() {
        products.deleteAll();
    }

    @Test
    void readsEntityFromTheConfiguredKeySpace() {
        Product product = new Product("P-100", "Keyboard");

        products.save(product);

        assertThat(products.findById("P-100"))
                .get()
                .extracting(Product::getName)
                .isEqualTo("Keyboard");
        assertThat(products.count()).isEqualTo(1);
    }
}
~~~

This test confirms that the repository's write and read paths use the same mapping in the current context. It does not yet prove the specific keyspace name matches the legacy data contract. To protect the namespace, add tests for the resolver or metadata according to the Spring Data version in use.

Example checking the annotation directly:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.data.keyvalue.annotation.KeySpace;

class ProductKeySpaceMetadataTest {

    @Test
    void productDeclaresStableKeySpace() {
        KeySpace annotation =
                Product.class.getAnnotation(KeySpace.class);

        assertThat(annotation).isNotNull();
        assertThat(annotation.value()).isEqualTo("catalog-products");
    }
}
~~~

This reflection test verifies the annotation is declared directly on `Product`. It does not replace resolver tests if the application uses meta-annotations or inheritance rules. For subclasses, write separate tests for each concrete type and verify the actual resolver output.

### Test for Subclass Keyspaces

~~~java
@Test
void concreteTypesDeclareTheirOwnNamespaces() {
    assertThat(Book.class.getAnnotation(KeySpace.class).value())
            .isEqualTo("catalog-books");
    assertThat(Device.class.getAnnotation(KeySpace.class).value())
            .isEqualTo("catalog-devices");
}
~~~

If the design intentionally shares a keyspace, the test must verify the shared name and add tests protecting ID uniqueness across entity types.

## 11. Migration When a Keyspace Has Changed

If the old keyspace already contains data that must be preserved, changing the annotation or resolver does not move entries automatically. Treat it as a data migration.

General workflow:

1. Record the old keyspace and new keyspace using the exact resolver of each corresponding version.
2. Determine whether the adapter has durable storage or is only an in-memory Map.
3. Choose the migration window and write policy during cutover.
4. Read data using a mapping that can access the old keyspace.
5. Transform the entity to the new type/schema if the class or fields changed.
6. Write to the new keyspace using a supported persistence API.
7. Reconcile counts, IDs, and critical values.
8. Switch readers/writers to the new keyspace.
9. Keep a rollback option during the verification period.
10. Clean up the old keyspace only after verification and appropriate backups.

### Migration Diagram

~~~text
Old keyspace
    |
    v
Read entity using old mapping
    |
    v
Convert type / fields if needed
    |
    v
Write entity using new mapping
    |
    v
Reconcile count, ID, data
    |
    v
Switch application to new keyspace
    |
    v
Keep rollback window then clean up old keyspace
~~~

If the application continues receiving writes during migration, choose a clear strategy:

- Pause writes during the migration window.
- Controlled dual-write with consistent error handling.
- Use a change log or synchronization mechanism to catch up on incoming updates.

Do not simply copy a snapshot and switch readers if data can still change; new writes may only appear in the old keyspace.

### Specific Notes for the Map Adapter

The Map adapter holds objects in process memory. It is not a durable datastore by default. If the JVM stops or the application restarts with a fresh store, old data is no longer there to migrate. Changing a keyspace in a running process can leave the old Map intact and create a new Map, but that state exists only for the lifetime of the store.

For durable adapters or custom-implemented adapters, use the export/import and backup capabilities of the respective backend. Do not directly access internal Map structures from the service layer to perform migrations.

## 12. Implementing Safe Class Renaming

When refactoring entities:

- First determine whether the current keyspace is explicitly declared or inferred from the class name.
- If data must be preserved, establish a stable keyspace name before or alongside the refactoring.
- Check type aliases and serialization metadata if the adapter stores type information.
- With durable data, test reading old records with a compatible mapping before deleting the old class.
- If the entity schema also changed, transform the data explicitly rather than just renaming the class.
- Add integration tests for old/new mappings during the compatibility window.

Do not keep old classes indefinitely just to mask a changed namespace. Set a compatibility deadline and plan to remove the old mapping once migration is complete.

## 13. Common Mistakes

### Changing @KeySpace Alone and Expecting Data to Move Automatically

The annotation only affects keyspace resolution. Old data remains in the old namespace until migrated or deleted.

### Placing @KeySpace on a Base Class Without Checking Subclasses

The outcome depends on annotation metadata and the resolver. Verify every concrete type with tests.

### Letting Multiple Subclasses Share a Keyspace Without Unique IDs

Entities of different types can overwrite the same keyspace/ID slot. Use separate namespaces or globally unique IDs.

### Changing Package and Forgetting Fully-Qualified-Name Resolvers

If the resolver uses the fully qualified class name, a new package can lead to a different keyspace. Stabilize the name with an annotation.

### Renaming the Repository to Fix Keyspace Errors

The repository name is not what determines the keyspace in all configurations. Inspect the resolver and entity metadata.

### Testing Only findById After insert

A round-trip test confirms the current mapping is consistent, but does not prove the mapping stays compatible with existing data. Add namespace and migration tests.

### Comparing Results Across Two Application Contexts

Two contexts can have two separate Map stores. Before concluding a keyspace mismatch, confirm they use the same adapter/store.

### Forgetting the Lifecycle Limits of In-Memory Data

Data lost after a restart is not a keyspace mismatch. Verify the adapter and store lifecycle before investigating migration.

## 14. Keyspace Diagnostic and Upgrade Checklist

- [ ] Identified the concrete entity type on both read and write paths.
- [ ] Identified the `@KeySpace` value on the concrete type.
- [ ] Identified the active `KeySpaceResolver` and fallback rules.
- [ ] Checked inheritance metadata instead of assuming subclasses use the base class keyspace.
- [ ] Checked the resolver after renaming a class or package.
- [ ] Stabilized keyspace names with annotations or explicit resolver rules.
- [ ] Checked IDs and ID types.
- [ ] Confirmed read/write operations use the same adapter and store.
- [ ] Determined whether multiple entity types share a keyspace.
- [ ] If shared, ensured IDs are unique across the entire keyspace.
- [ ] Added metadata, resolver, and repository round-trip tests.
- [ ] Treated keyspace changes as migrations when legacy data must be preserved.
- [ ] Prepared a dual-write, write-freeze, or change-sync strategy during migration.
- [ ] Verified whether the adapter is durable or heap-only.
- [ ] Deleted the old keyspace only after reconciliation and confirming the rollback window.

## 15. Self-Check Exercises

1. How do keyspace and ID work together to locate an entity?
2. Why can changing the `@KeySpace` value cause `findById` to miss old data?
3. When does renaming a Java class change the keyspace?
4. Why can't you assume an annotation on a base class applies identically to all subclasses?
5. What must two subclasses sharing a keyspace guarantee about their IDs?
6. What is `KeySpaceResolver` responsible for in mapping?
7. Why is the repository name usually not the first place to check during a keyspace mismatch?
8. What two different behaviors do round-trip tests and resolver tests protect?
9. What should be done if the old keyspace already contains durable data?
10. Why can't restarting a Map adapter be treated as a migration from the old keyspace to the new one?

**Hint:** Create two subclasses with the same ID, test a separate-keyspace configuration and then a shared-keyspace configuration. Observe the storage location and read results. Then rename a class while keeping `@KeySpace` unchanged to verify namespace stability.

## References

- [Spring Data KeyValue – Reference Documentation](https://docs.spring.io/spring-data/keyvalue/reference/)
- [Spring Data KeyValue – KeySpace annotation API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/annotation/KeySpace.html)
- [Spring Data KeyValue – KeySpaceResolver API](https://docs.spring.io/spring-data/keyvalue/reference/api/java/org/springframework/data/keyvalue/core/mapping/KeySpaceResolver.html)
- [Java @Inherited annotation](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/annotation/Inherited.html)
