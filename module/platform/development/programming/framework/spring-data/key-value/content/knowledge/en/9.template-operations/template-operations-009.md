# Deleting All Data by Type and Associated Keyspace Scope

Spring Data KeyValue provides multiple levels of delete operations through `KeyValueOperations`, implemented by `KeyValueTemplate`. Applications can delete a single entity by ID, delete all data belonging to the keyspace inferred from an entity type, or delete all data in a directly specified keyspace. Choosing the right scope level is important because the keyspace is part of the storage address and may be shared by multiple entity types.

Remember that the Java type passed to an operation does not necessarily create an independent deletion boundary. For keyspace-based key-value adapters, deleting all by type usually resolves the keyspace from the type's metadata and asks the adapter to clear that keyspace's contents. If multiple entity types share a keyspace, data for all types in the namespace may be affected.

## Three Deletion Scope Levels

A key-value storage address is identified by the `(keyspace, key)` pair. From this model, three needs can be distinguished:

| Need | Common API | Scope |
|---|---|---|
| Delete a single entity | `delete(id, type)` or `delete(object)` | A single key within the entity's keyspace |
| Delete all by entity type | `deleteAll(type)` | The keyspace resolved from the type's metadata |
| Delete an entire specified keyspace | `deleteAllOf(keyspace)` | All contents of the passed-in namespace |

For example, a product entity with the `products` keyspace:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    // Constructors, getters, and setters omitted.
}
```

With this entity, the product with ID `p-100` is located at `(products, p-100)`. Deleting by ID targets only that key; deleting all by type uses the `products` keyspace; deleting an entire keyspace also targets the `products` namespace, but takes the namespace name directly from calling code.

## Deleting One Entity by ID or Object

When you only want to delete a single record, use the operation by ID and entity type:

```java
public void removeProduct(String id) {
    operations.delete(id, Product.class);
}
```

The `Product.class` type lets the template resolve the keyspace via metadata. If you already hold the object, you can use the object-taking overload:

```java
public void removeProduct(Product product) {
    operations.delete(product);
}
```

The object-taking operation must extract the identifier from the entity's metadata. Therefore, the object must carry a valid ID. If the ID is null or the entity lacks valid identifier metadata, the operation cannot accurately determine which key to delete.

Deleting by ID suits cases where the application already knows the identifier and wants to name the target record explicitly. Deleting by object suits cases where the business flow already holds the entity to be removed. Both approaches are scoped to one key within the keyspace resolved from the entity type.

## Deleting All Data by Entity Type

`KeyValueOperations.deleteAll(Class<?> type)` accepts an entity type and uses metadata to resolve the corresponding keyspace. Example:

```java
public void clearProducts() {
    operations.deleteAll(Product.class);
}
```

With `Product` declaring `@KeySpace("products")`, the call above requests removing the entire contents of the `products` keyspace using the adapter's mechanism.

A method name taking an entity type parameter easily leads readers to think the operation only deletes objects of that exact class. Yet the boundary the key-value adapter receives for bulk deletion is the keyspace. Therefore, if `Product` and `Customer` share the `records` keyspace, calling `deleteAll(Product.class)` can also delete `Customer` data in the same namespace. Do not use this method as a Java-type filter when multiple entity types share a keyspace.

Before calling it, inspect the entity's metadata and the configured resolver to know exactly which keyspace will be cleared. Do not rely solely on the class name or method name.

## Deleting All by Keyspace Name

`KeyValueOperations.deleteAllOf(String keyspace)` lets you specify the namespace directly:

```java
public void clearProductKeyspace() {
    operations.deleteAllOf("products");
}
```

This operation removes all data in the `products` keyspace, regardless of which repository or service wrote data using the same namespace. This is the right choice when the business intent is to wipe an entire keyspace, such as resetting a temporary data store or clearing all data for a separately managed group.

With a shared keyspace, `deleteAllOf` affects every entity type in that namespace. It does not accept an entity type parameter, so it has no basis for preserving values of other types. Call it only when the namespace scope has been confirmed and all data inside it may be deleted.

## Difference Between deleteAll(type) and deleteAllOf(keyspace)

The two APIs specify scope differently:

| Criterion | `deleteAll(type)` | `deleteAllOf(keyspace)` |
|---|---|---|
| Input | Entity Java class | Keyspace name |
| How namespace is resolved | Entity type metadata/resolver | Keyspace string passed directly |
| Adapter-layer scope | Entire resolved keyspace | Entire specified keyspace |
| Risk when multiple types share a keyspace | Can delete data of sibling types in the namespace | Intentionally deletes all types in the namespace |
| Suitable when | Wanting to clear the namespace bound to an entity type after verifying mapping | Wanting to clear a specific namespace completely |

The difference lies mainly in how the keyspace is determined. Do not interpret `deleteAll(type)` as filtering and deleting objects one by one by class if the adapter only receives a request to clear the entire keyspace.

## Why Sharing a Keyspace Increases Risk

Suppose two entities share the `records` keyspace:

```java
@KeySpace("records")
public class Product {
    @Id
    private String id;
    private String name;
}

@KeySpace("records")
public class Customer {
    @Id
    private String id;
    private String email;
}
```

If the application stores `Product("p-10")` and `Customer("c-20")`, the two keys differ yet still belong to the same keyspace. When calling:

```java
operations.deleteAll(Product.class);
```

the template resolves the `records` keyspace from `Product`'s metadata. The adapter receives a request to clear the entire `records` namespace, so the `Customer("c-20")` record may also be deleted. Having two classes with different properties or separate repositories does not automatically create a deletion boundary at the adapter layer.

This is why keyspaces should reflect data groups that share a common lifecycle and administrative scope. If products and customers must be cleared independently, use separate keyspaces such as `products` and `customers`.

## If You Need to Delete One Type Inside a Shared Keyspace

Do not call `deleteAll(Product.class)` assuming it only deletes Products if Product and Customer share a namespace. Several design options exist:

1. **Separate keyspaces:** the simplest choice when each type has its own lifecycle or cleanup policy.
2. **Use type-prefixed IDs:** such as `product:p-10` and `customer:c-20`, while storing that exact ID in the identifier property.
3. **Use a discriminator and explicit filtering:** if the backend supports querying by data type, fetch the exact IDs to delete and delete each record individually.
4. **Create a dedicated namespace management layer:** centralize key construction, filtering, and type-scoped deletion rules in a testable component.

With shared-keyspace approaches, selective deletion depends on the query engine and adapter. Verify that queries truly distinguish data types and that per-ID deletes target the right keyspace. A `type` field on the object does not make the adapter filter by that field automatically.

For example, once you have a safely identified list of Product IDs, you can delete each ID using the type-scoped operation:

```java
public void removeProducts(Collection<String> productIds) {
    for (String id : productIds) {
        operations.delete(id, Product.class);
    }
}
```

In this example, each delete targets only one key, while the keyspace is still resolved from `Product.class`. Ensure the ID list contains only Product IDs and does not collide with IDs of other types sharing the namespace. If that cannot be guaranteed, separating keyspaces is the clearer option.

## Caution with Bulk Deletion

Clearing an entire keyspace is a high-impact operation. Before executing it in a real application, verify:

- The resolved or passed keyspace name is exact.
- Which entity types share the keyspace.
- Whether any data must be retained, including data written by other components.
- Whether the adapter has transactions, backups, snapshots, or an appropriate recovery mechanism.
- Whether the application is actively reading/writing the same keyspace during deletion.
- Whether the workflow can be safely re-run.

Not every adapter offers transactions or rollback for bulk deletions. Once deletion completes on a backend without recovery support, the application cannot restore the data merely by calling repository or template methods.

For critical data, include a pre-deletion scope check: log the keyspace and operation type, count or list data via supported APIs, confirm business preconditions, and only then execute. Pre-counting is only an inspection aid; if concurrent writes occur, counts can change between the check and the delete.

## Service Example Managing Deletion Scope

You can place delete operations behind a service whose method names clarify the scope:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCleanupService {

    private final KeyValueOperations operations;

    public ProductCleanupService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public void deleteOne(String productId) {
        operations.delete(productId, Product.class);
    }

    public void deleteAllProducts() {
        operations.deleteAll(Product.class);
    }

    public void deleteEntireProductKeyspace() {
        operations.deleteAllOf("products");
    }
}
```

Distinct method names help callers tell single-record deletion apart from clearing an entire namespace. However, service method names do not change adapter semantics. If `Product` shares a keyspace with another entity, `deleteAllProducts()` can still wipe all data in the shared namespace. Keep keyspaces separate if you want bulk deletion scope to match a single entity type.

## Testing Deletion Scope

Test with data representing your actual entity types and keyspaces:

| Scenario | What to Verify |
|---|---|
| Delete one Product by ID | Only the corresponding key is removed |
| Delete Product by object | ID is extracted properly from entity metadata |
| `deleteAll(Product.class)` with dedicated keyspace | All data in the Product keyspace is removed |
| Product and Customer share a keyspace, then `deleteAll(Product.class)` is called | Verify whether Customer data is also deleted |
| Call `deleteAllOf("records")` | All contents of the `records` namespace are removed |
| Pass an incorrect keyspace | Verify the operation does not affect unintended namespaces |
| Concurrent write operations occur | Verify the contract under which the adapter handles concurrent writes and deletes |

Testing against the Map adapter is helpful for understanding keyspace scope within a single process. For other backends, run integration tests against the actual adapter because transaction, concurrency, and recovery capabilities may differ.

## Conclusion

`delete(id, type)` and `delete(object)` target a single entity; `deleteAll(type)` clears the entire keyspace resolved from the type's metadata; `deleteAllOf(keyspace)` clears the entire directly specified namespace. If multiple entity types share a keyspace, bulk deletion by one type can affect every type in the namespace. Design keyspaces around data lifecycles, confirm scope before bulk deletes, and test against your actual adapter.
