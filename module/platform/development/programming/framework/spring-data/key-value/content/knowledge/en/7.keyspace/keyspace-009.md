# Impact of Renaming a Class or Keyspace on Existing Data

In Spring Data KeyValue, a record is located by its **keyspace** and **key**. The keyspace identifies the data region of an entity type; the key is typically derived from the property annotated with `@Id`. When an entity class or a keyspace is renamed, the address the application uses to locate data can change. If the application begins reading at the new address while data still resides at the old address, read operations will fail to find the record.

The key point to check is how the application resolves keyspaces. If the keyspace is configured explicitly with `@KeySpace`, renaming the Java class may leave the keyspace unchanged. If the resolver derives the keyspace from the class name, renaming the class or moving its package can change the address. Changing the `@KeySpace` value always changes the namespace that entity metadata requests.

## Objectives

After this lesson, you can:

- Explain that a keyspace is part of a record's address.
- Distinguish renaming an entity class from changing a keyspace value.
- Identify when renaming a class alters the keyspace under the resolver's rules.
- Explain why changing a keyspace can prevent the application from reading old data.
- Design a workflow to migrate data from an old keyspace to a new keyspace.
- Plan compatibility when deploying entity metadata changes.

## 1. Keyspace Is Part of the Record Address

In Spring Data KeyValue, a keyspace creates a logical namespace for an entity type. The ID identifies a record within that region.

The logical address can be expressed as:

\[
\text{Record address} = (\text{keyspace}, \text{key})
\]

Example:

| Keyspace | Key | Meaning |
|---|---|---|
| `products` | `SKU-01` | Product with code SKU-01 |
| `products` | `SKU-02` | Product with code SKU-02 |
| `customers` | `SKU-01` | A customer whose ID is the same string SKU-01 |

Two records with the same key but different keyspaces are still two distinct addresses. Therefore, changing a keyspace can affect the entire way the application locates records belonging to that entity.

### Metadata Determines the Keyspace

An entity can declare its keyspace explicitly:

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
}
~~~

In this example, the keyspace is `products`, and each entity's ID is taken from the `id` property. The address of product `SKU-01` is `(products, SKU-01)`.

If an entity does not declare a keyspace explicitly, how the keyspace is determined depends on the configured `KeySpaceResolver`. The resolver may use the class name or another rule. Therefore, when assessing the impact of a rename, inspect the application's actual resolver rather than assuming every application follows the same rule.

## 2. How Does Renaming an Entity Class Affect Data?

Renaming a Java class falls into two main cases.

### Case A: Keyspace Is Explicitly Declared

Suppose before refactoring, the class is named `Product`:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

After renaming the class to `CatalogItem`, the annotation stays the same:

~~~java
@KeySpace("products")
public class CatalogItem {
    @Id
    private String id;
}
~~~

The keyspace remains `products`. If the ID is still `SKU-01`, the logical address remains `(products, SKU-01)`.

Thus, renaming a class does not necessarily change the keyspace. Keeping the `@KeySpace` value stable decouples class names in source code from storage namespaces.

However, you must still check other dependencies on the Java type. Repository generics, mappers, converters, scan configurations, serializers, or stored data containing class type information may need updates. With a Map adapter holding Java objects directly, old objects in memory remain instances of the previously created type; renaming the class does not turn those existing instances into the new type.

### Case B: Keyspace Is Derived from the Class Name

If the application's `KeySpaceResolver` uses the class name as the keyspace, renaming the class can change the namespace.

Example before refactoring:

~~~java
public class Product {
    @Id
    private String id;
}
~~~

The resolver may resolve the entity to a keyspace based on the name `Product`. After renaming the class to `CatalogItem`, the resolver may return a new keyspace based on the name `CatalogItem`.

In that situation, data saved in the old keyspace may still sit intact in the adapter, yet queries using the new metadata search in the new keyspace. The application may receive not-found results even though the old records still exist.

Diagram:

~~~mermaid
flowchart TD
    A["Before refactor: Product"] --> B["Resolver produces old keyspace"]
    B --> C["(old keyspace, SKU-01)"]
    D["After refactor: CatalogItem"] --> E["Resolver produces new keyspace"]
    E --> F["(new keyspace, SKU-01)"]
    C -. "Two different addresses" .- F
~~~

Renaming a package can also have an impact if the resolver uses the fully qualified class name. Verify the exact rule before moving classes.

## 3. How Does Changing the `@KeySpace` Value Affect Data?

Unlike renaming a class, changing the annotation value is a direct change to the namespace.

Before the change:

~~~java
@KeySpace("products")
public class Product {
    @Id
    private String id;
}
~~~

After the change:

~~~java
@KeySpace("catalog-items")
public class Product {
    @Id
    private String id;
}
~~~

An entity with ID `SKU-01` was previously located by:

~~~text
(products, SKU-01)
~~~

The new metadata searches by:

~~~text
(catalog-items, SKU-01)
~~~

The key did not change, but the keyspace did. The template uses current metadata, so it will not automatically look back in the old namespace. Changing the annotation also does not move, copy, or delete data in the adapter.

### Common Symptoms

After changing a keyspace, the application may show symptoms such as:

- `findById(id, Product.class)` returns not found.
- Repositories reading entities do not see data created before the change.
- Old data still appears when accessed via a class or resolver using the old keyspace.
- The application unintentionally creates a new record in the new keyspace with the same ID, while the old record remains in the old keyspace.

Do not conclude data is lost solely because querying via new metadata finds nothing. Inspect the old namespace and the adapter's storage mechanism.

## 4. Distinguishing Class Rename, Keyspace Rename, and ID Change

The following changes affect different parts of the address:

| Change | Changed Component | Potential Impact |
|---|---|---|
| Renaming class | Java type | Keyspace changes if resolver relies on class name; mapping or serializers may also be affected |
| Changing `@KeySpace` | Keyspace | Template searches in the new namespace; old data does not move automatically |
| Changing `@Id` property | Key | Entity is located by a new key; old key may still remain |
| Changing regular property such as `name` | Value | Logical address does not change if keyspace and ID stay the same |

For example, changing a product's name from `Keyboard` to `Mechanical Keyboard` does not change the address `(products, SKU-01)`. However, changing the ID to `SKU-02` or changing the keyspace to `catalog-items` changes the address.

This is why keyspace and ID should be treated as the data's identification contract. Changing this contract must be planned as a data migration.

## 5. Procedure for Migrating to a New Keyspace

If changing a keyspace is necessary, the application must have a plan for reading, transforming, and verifying old data. A general procedure includes the following steps:

1. **Identify the old and new namespaces.** Record the keyspace values, resolver rules, and entity types in use.
2. **Inventory old data.** Determine record counts, ID formats, schema versions, and related references.
3. **Define a compatibility strategy.** Decide whether both namespaces must be readable during the transition period.
4. **Read data from the old keyspace.** Use metadata or a compatibility class pointing to the old namespace.
5. **Transform and write new data.** Map to the new entity and write into the target keyspace.
6. **Verify target data.** Check record counts, IDs, key properties, and readability with the new metadata.
7. **Switch read/write traffic to the new namespace.** Do this only after verification passes.
8. **Delete old data according to policy.** Retain old records for as long as needed for rollback or reconciliation.

Do not delete the old keyspace immediately after changing the annotation. If the application can write to both places during transition, define how to handle duplicate writes, partial failures, and update conflicts.

### Illustrating Two Entity Types During Transition

A compatibility class can point to the old keyspace:

~~~java
@KeySpace("products")
public class LegacyProduct {

    @Id
    private String id;

    private String name;

    protected LegacyProduct() {
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }
}
~~~

The target entity uses the new keyspace:

~~~java
@KeySpace("catalog-items")
public class CatalogItem {

    @Id
    private String id;

    private String displayName;

    protected CatalogItem() {
    }

    public CatalogItem(String id, String displayName) {
        this.id = id;
        this.displayName = displayName;
    }

    public String getId() {
        return id;
    }

    public String getDisplayName() {
        return displayName;
    }
}
~~~

For a specific ID, the conversion flow can be illustrated as follows:

~~~java
LegacyProduct oldProduct =
    operations.findById("SKU-01", LegacyProduct.class);

if (oldProduct != null) {
    CatalogItem newItem =
        new CatalogItem(oldProduct.getId(), oldProduct.getName());

    operations.insert(newItem);

    CatalogItem verified =
        operations.findById("SKU-01", CatalogItem.class);

    if (verified == null) {
        throw new IllegalStateException("Unable to verify new data");
    }

    // Delete the old record only after verification and when the migration policy permits.
    operations.delete("SKU-01", LegacyProduct.class);
}
~~~

This illustrates a single record and assumes the adapter supports the invoked operations. A real migration must handle pagination or full-dataset scanning, per-record errors, idempotent retries, conflicts, and resuming after process interruption. Do not use this sample snippet as a complete production migration.

## 6. Compatible Deployment Strategies

A keyspace change may require multiple application versions to run side by side for a period of time. Decide how old and new versions access data.

### One-Time Cutover with Writes Paused

Stop write traffic, back up or snapshot data if the adapter supports it, run the migration, verify, and deploy the version using the new keyspace. This approach is easier to reason about but requires a maintenance window.

### Phased Cutover

The new version can read the new keyspace first and fall back to the old keyspace during transition. When reading an old record, the application converts and writes it back into the new namespace. Clear rules are needed to prevent stale old data from overwriting newer data.

### Controlled Dual-Write

During transition, the application can write to both the old and new keyspaces. This keeps the old version able to read data, but requires handling cases where a write succeeds in one place and fails in the other. Without a shared transaction, you need retry, reconciliation, or migration logging mechanisms.

No single strategy fits every adapter. Consider data scale, transaction support, downtime tolerance, rollback capability, and whether application versions run concurrently.

## 7. Limitations When Using `MapKeyValueAdapter`

`MapKeyValueAdapter` stores data in the process's memory. This directly affects migration practice:

- Data in the Map does not automatically survive stopping or restarting the application.
- Two application contexts or two processes can have independent Map regions.
- Changing an annotation and restarting cannot be treated as a durable data migration; old Map data is already lost when the process terminates.
- You can test reading from the old keyspace and writing to the new keyspace within the same process, while both entity metadata definitions access the adapter holding the data.

When data must persist long-term, use an adapter connected to a store with appropriate durability and apply backup, migration, and verification strategies matching that store.

## 8. Checklist Before Renaming a Class or Keyspace

Before merging changes into a release, answer these questions:

- Does the current resolver obtain the keyspace from `@KeySpace`, the class name, or a custom rule?
- Will changing the package or class name change the resolver's result?
- Does the new `@KeySpace` value preserve the address of existing data?
- Which repositories, converters, serializers, or scan configurations depend on the class name?
- Which namespace holds existing data, and can it be read with the old metadata?
- Does the migration handle large datasets, mid-flight failures, and reruns?
- When will read/write traffic switch to the new namespace?
- How long must old data be retained for rollback or reconciliation?
- What durability and transaction capabilities does the current adapter provide?

If you only want to rename a class to make source code clearer, consider keeping `@KeySpace` explicit and unchanged. If you must change the namespace for business reasons, create a dedicated migration plan.

## 9. Self-Check

1. An entity has `@KeySpace("products")` and ID `SKU-01`. What is its logical address?
2. If you rename the `Product` class to `CatalogItem` while keeping `@KeySpace("products")`, does the keyspace change?
3. If the resolver uses the class name as the keyspace, how can changing the package affect it?
4. Why does changing `@KeySpace("products")` to `@KeySpace("catalog-items")` cause queries via the new metadata to miss old data?
5. Why should target data be verified before deleting the old keyspace?
6. Why is restarting an application using `MapKeyValueAdapter` not a way to preserve data for migration?

**Answer hints:** the address is the keyspace and ID pair; an explicit annotation keeps the namespace stable across class renames; a resolver based on the fully qualified name may return a different keyspace; new metadata looks in the new namespace; verification prevents data loss during cutover; the Map adapter has no durability across restarts.

## Conclusion

A keyspace is part of the logical address `(keyspace, key)`. Renaming a class changes the keyspace only when the resolution rule depends on the class name; declaring `@KeySpace` explicitly keeps the namespace stable when refactoring Java names. Changing the keyspace value changes where the template looks for data and does not automatically migrate old records. Always check the resolver, keep metadata stable during code-only refactorings, and execute a verified migration before switching fully to a new namespace.
