# Passing Explicit IDs When Working with KeyValueTemplate

In Spring Data KeyValue, an entity is located by a key within a keyspace. When using repositories or template operations that infer metadata automatically, Spring Data retrieves the keyspace from the entity configuration and the ID from the property annotated with `@Id`. However, some workflows require explicitly specifying the keyspace and ID at write time. `KeyValueOperations`, implemented by `KeyValueTemplate`, provides overloads that accept these values explicitly.

Explicit IDs are useful when the application already has an identifier from another system, needs a stable key governed by business rules, or wants to make the storage location explicit at the call site. When using this approach, keep the ID inside the entity, the key passed to the template, and the keyspace used by read/delete operations consistent.

## ID, Key, and Keyspace

These three concepts are closely related yet serve distinct roles:

| Concept | Meaning |
|---|---|
| Entity ID | The identifier property in the object model, usually annotated with `@Id` |
| Key | The value used by the adapter to locate a value within a keyspace |
| Keyspace | The namespace grouping values of the same type or storage scope |

The logical address of an entity is the pair `(keyspace, key)`. For example, a product with ID `p-100` in the `products` keyspace is located by `(products, p-100)`. Two entities with the same key in two different keyspaces can be two separate records; two entities in the same keyspace with the same key target the same storage slot.

In typical configurations, metadata lets Spring Data infer the keyspace and ID. When calling an overload with an explicit ID, application code specifies the key used for the write operation directly. Therefore, treat the supplied ID value as part of the storage contract and manage it as a stable identifier.

## Entity and Identifier Metadata

Example of a product entity declaring its keyspace and ID:

```java
import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    // Getters and setters for the remaining properties omitted.
}
```

`@Id` marks the entity's identifier property. `@KeySpace("products")` supplies the keyspace for the entity when operations rely on metadata. This example uses `String` as the ID type to clearly represent keys like `p-100`; the application can also choose another type if the adapter and mapping rules support it.

The ID should remain stable throughout the record's lifecycle. Do not use a frequently changing property such as a display name as the ID, because changing that value may cause the application to write under a different key and leave stale data under the old key.

## Declaring KeyValueOperations

`KeyValueTemplate` implements the `KeyValueOperations` interface. A service can depend on the interface to use key–value operations:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductStore {

    private final KeyValueOperations operations;

    public ProductStore(KeyValueOperations operations) {
        this.operations = operations;
    }
}
```

The `KeyValueOperations` bean must be configured with the adapter the application uses. For example, a Map configuration can provide a `KeyValueTemplate` backed by `MapKeyValueAdapter`. Passing an explicit ID does not change the adapter or make data in a Map durable; it only specifies the key used in the operation.

## Writing Entities with Explicit Keyspace and ID

`KeyValueOperations` provides the `insert(object, keyspace, id)` and `update(object, keyspace, id)` overloads. The keyspace parameter identifies the namespace, and the ID parameter identifies the key within that namespace.

```java
import java.math.BigDecimal;

import org.springframework.stereotype.Service;
import org.springframework.data.keyvalue.core.KeyValueOperations;

@Service
public class ProductStore {

    private static final String PRODUCT_KEYSPACE = "products";

    private final KeyValueOperations operations;

    public ProductStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product create(String id, String name, BigDecimal price) {
        Product product = new Product(id, name, price);

        return operations.insert(product, PRODUCT_KEYSPACE, id);
    }

    public Product change(Product product) {
        return operations.update(
                product,
                PRODUCT_KEYSPACE,
                product.getId()
        );
    }
}
```

In the `insert` call, the application passes the object, keyspace, and ID. The `update` call also specifies the same keyspace and ID so the operation targets the same location. Defining a constant for the keyspace avoids typos across multiple call sites.

The names `insert` and `update` express the application's intent. How the adapter handles existing or missing keys depends on the adapter's contract and implementation. Do not assume every adapter enforces uniqueness constraints like a relational database. If the business requires rejecting duplicate IDs, verify backend behavior or implement checks/synchronization suited to your application's concurrency level.

## Reading and Deleting by ID

When reading an entity, `findById` accepts the ID and the entity class. The keyspace is resolved from the entity type's metadata, so the keyspace passed during an explicit write must match the keyspace provided by the entity's metadata or resolver.

```java
public Product find(String id) {
    return operations.findById(id, Product.class);
}

public void remove(String id) {
    operations.delete(id, Product.class);
}
```

In this example, `Product` declares `@KeySpace("products")`, matching `PRODUCT_KEYSPACE` passed at write time. As a result, entity-typed read and delete operations locate the right keyspace. If you write to an arbitrary keyspace different from the one resolved from the entity, metadata-based read/delete operations will look in a different namespace. When dynamic or custom keyspaces are required, configure the corresponding resolver and access pattern rather than merely changing a string in a single write call.

## Explicit ID and Object ID Must Be Consistent

Suppose an entity has `product.getId() == "p-100"` yet the application calls:

```java
operations.insert(product, "products", "external-900");
```

Here, the key passed into the call is `external-900`. Do not assume the template will automatically mutate `product.id` to match that value. If the object still carries `p-100`, application code can encounter two different identifiers: the actual storage key and the ID read from the entity. This makes reading, updating, deleting, or returning data to clients unpredictable.

The safe rule is to use the same value for both the entity's ID and the explicit ID parameter:

```java
String id = product.getId();
operations.insert(product, "products", id);
Product loaded = operations.findById(id, Product.class);
```

If an external system assigns the identifier, set that identifier on the entity before saving and pass the same value to the template. If the application intentionally uses a storage key different from the domain ID, explicitly model the relationship between the two values, keep a single place responsible for mapping, and ensure every subsequent operation uses the right storage key.

## Choosing an ID Type and Creation Rules

An ID can be a string, a number, or another identifier type supported by the adapter. Choosing the type requires considering creation, serialization, and preserving the exact value on read-back.

- **Business-supplied ID:** human-readable and convenient for external integration, but uniqueness within the keyspace must be guaranteed.
- **UUID:** reduces collision probability when multiple instances generate IDs concurrently without a centralized counter.
- **Sequential ID:** easy to sort and compact, but requires a safe allocator when multiple instances exist.
- **Composite ID:** can represent multiple business components, but requires stable encoding rules to avoid collisions from ambiguous string concatenation.

For example, when combining a store code and a product code, the string `AB-12` can be ambiguous if either component is allowed to contain hyphens. You can use a format with clear delimiters/escaping or a stable encoding structure. Do not change the ID generation algorithm once data already exists without a key migration plan.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Newly written entity cannot be read back | Written to a different keyspace than the metadata uses on read | Align the explicit keyspace with `@KeySpace` or the resolver |
| Update creates an extra data slot | ID passed to update differs from ID used during insert | Use a single consistent source for the ID |
| Returned entity has an ID different from the storage key | Explicit ID parameter differs from the `@Id` property | Assign the ID to the entity before writing or manage a dedicated mapping |
| Two entities overwrite each other | Duplicate `(keyspace, id)` pair | Design unique ID rules within each keyspace |
| Changing ID breaks lookup of existing records | Using a mutable property as ID or changing the ID generation algorithm | Keep IDs stable and plan migrations |
| Assuming insert always rejects duplicate IDs | Inferring semantics solely from the method name | Check adapter/backend behavior and add necessary safeguards |

A `(keyspace, id)` pair is the unit that locates a record. When investigating overwritten or missing data, inspect both components rather than only checking the ID value.

## Testing Explicit ID Operations

An integration test should verify the full basic lifecycle against the adapter in use:

1. Create an entity with a known ID, such as `p-100`.
2. Call `insert(entity, "products", "p-100")`.
3. Read it back with `findById("p-100", Product.class)`.
4. Modify a property and call `update(entity, "products", "p-100")`.
5. Read it back to confirm the update is visible.
6. Delete by ID and confirm the record is gone.
7. Test duplicate IDs, an ID differing from the `@Id` property, a wrong keyspace, and non-existent IDs to observe the adapter's actual behavior.

With the Map adapter, these tests verify behavior within a single process. They do not prove that data survives application restarts or is shared across instances. Those requirements must be tested against a backend with matching persistence characteristics.

## Conclusion

Passing explicit IDs through `KeyValueTemplate` gives an application clear control over the keyspace and key used when writing entities. For write, read, and delete operations to remain consistent, the keyspace must match the metadata used to locate the entity, and the explicit ID should match the `@Id` property. Design stable IDs, verify the adapter's insert/update semantics, and test duplicate IDs, mismatched keyspaces, and identifier changes before putting the configuration into production.
