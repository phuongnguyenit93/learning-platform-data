# Deleting with deleteById, delete, and deleteAll

Repositories in Spring Data KeyValue provide entity-level delete operations through the familiar methods of `CrudRepository`. The three commonly used groups are deleting by ID (`deleteById`), deleting an existing entity (`delete`), and deleting multiple or all records (`deleteAll`). The method names look similar, but their input scopes and how records are identified differ.

An important point when using a KeyValue repository is that entities are located by the pair `(keyspace, key)`. The repository uses the domain type to determine metadata and the keyspace, and then uses the entity's ID as the key. Therefore, a delete-all operation can affect the keyspace scope to which the entity type is mapped. If multiple entity types share a keyspace, verify the scope before calling `deleteAll()`.

## Declaring the Repository

Suppose an application manages products:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    public Product(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }

    // Other getters and setters omitted.
}
```

The repository can extend `KeyValueRepository`:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

The first parameter is the entity type; the second parameter is the ID type. For `Product`, Spring Data uses metadata to determine the `products` keyspace and the ID property annotated with `@Id`.

The following examples assume the repository has been enabled with an appropriate Map repository configuration and that the template/adapter beans are registered in the application context.

## Deleting by ID with deleteById

`deleteById(ID id)` fits when the application only has the entity's identifier and does not need to load the entire object before deleting:

```java
public void removeProduct(String productId) {
    productRepository.deleteById(productId);
}
```

The repository combines the ID with the `Product` domain type to locate the key in the corresponding keyspace. Logically, the call targets `(products, productId)`.

Under Spring Data's standard CRUD contract, if the ID does not exist, the delete operation is skipped. The passed ID must not be null; validate input at the service or controller boundary to return a clear business error when the ID is invalid.

Deleting by ID typically suits endpoints like `DELETE /products/{id}`, tasks cleaning up a known record, or flows that already received the ID from a message. It also avoids loading an entity solely to extract its ID and delete it.

## Deleting an Entity with delete

`delete(T entity)` accepts a domain object:

```java
public void removeProduct(Product product) {
    productRepository.delete(product);
}
```

The repository extracts the ID from the entity's metadata and performs the delete operation for the corresponding key. Therefore, the entity must have a valid ID. A new object with no ID assigned cannot identify the record to delete.

Deleting by entity is convenient when the business flow already holds a retrieved object:

```java
Product product = productRepository.findById(productId)
        .orElseThrow(() -> new ProductNotFoundException(productId));

productRepository.delete(product);
```

However, loading the entity first and then deleting it adds an extra read. If the goal is simply to delete by ID, `deleteById` expresses it more directly. Also note that a stale entity with the same ID still resolves to the same key; unless a versioning/locking mechanism is supported and configured by the adapter, do not treat the passed object as a version check before deletion.

## Deleting a Collection of Entities with deleteAll(Iterable)

`deleteAll(Iterable<? extends T> entities)` accepts a specific set of entities that the application wants to delete:

```java
public void removeSelectedProducts(Collection<Product> products) {
    productRepository.deleteAll(products);
}
```

This is the choice when the list of objects has already been determined, such as the result of a business query or a set of records selected by a user. The deletion scope is limited to the entities in the iterable; the repository extracts each entity's ID to locate the corresponding keys.

Do not confuse this overload with the no-argument `deleteAll()`. An empty iterable does not request deleting the entire repository. In common repository implementations, entities are processed sequentially; do not assume the entire iterable executes as an atomic transaction. If a deletion fails partway through, check the adapter contract and actual state to know which records were deleted.

Inputs should be validated before deleting: the iterable must be non-null, its elements non-null, and each entity must have a valid ID. If the list comes from untrusted input or might contain entities belonging to another flow, verify deletion permissions and domain scope before calling the repository.

## Deleting Everything with deleteAll()

`deleteAll()` takes neither an ID nor a list of entities:

```java
public void clearProducts() {
    productRepository.deleteAll();
}
```

In a KeyValue repository, this operation is executed according to the repository's domain type. The KeyValue infrastructure uses metadata to resolve the keyspace and then instructs the adapter to delete all data in that keyspace. With `Product` declaring `@KeySpace("products")`, the scope is typically the `products` keyspace.

This is a broad-scope operation. It is appropriate when you need to reset the entire group of data managed by the repository, such as test data or a temporary store with its own lifecycle. Do not use it as a substitute for deleting a few selected entities.

In particular, if both `Product` and `Customer` declare `@KeySpace("records")`, `productRepository.deleteAll()` may wipe the entire `records` keyspace, including values written by `Customer`. Separately declared repositories per Java type do not automatically create separate physical namespaces.

If you need to delete all data of one type while another type shares the same keyspace, separate the keyspaces or implement a filtered query and delete by individual IDs using a verified type-discrimination mechanism. Do not assume `deleteAll()` automatically filters by discriminator or deletes only objects of the matching class.

## Comparing the Methods

| Method | Input | Deletion Scope | When to Use |
|---|---|---|---|
| `deleteById(id)` | One ID | One key in the domain type's keyspace | ID is already known, no need to load the entity |
| `delete(entity)` | One entity | Key extracted from the entity's ID | Already holding the domain object to delete |
| `deleteAll(entities)` | Iterable of entities | Keys corresponding to the passed entities | A specific set of records has been identified |
| `deleteAll()` | No parameters | Entire keyspace resolved for the domain type | Intentionally clearing the whole data group |

You can view the operations by widening scope:

```text
deleteById(id)      -> one key
delete(entity)      -> one key extracted from the entity
deleteAll(entities) -> multiple specified keys
deleteAll()         -> entire keyspace of the domain type
```

The actual effective scope still depends on metadata, the keyspace resolver, and the adapter in use. Verify configuration if an entity does not use a fixed keyspace via `@KeySpace`.

## Relationship to KeyValueTemplate

A repository is a domain-level API. Underlying operations are coordinated through the KeyValue infrastructure, where `KeyValueTemplate` implements `KeyValueOperations` and invokes `KeyValueAdapter`.

When `deleteById(id)` is called, the repository already knows the domain type so it can pass both the ID and entity type down to operations. When `deleteAll()` is called, the repository likewise uses the domain type to resolve the keyspace. The template itself does not know the business meaning of "selected products" or "customers to keep"; it executes operations against the keyspace/key provided by metadata and the invocation.

This layering lets services use repositories without constructing keyspaces and calling adapters manually. However, it also means adapter limitations still apply: transactions, atomicity, concurrency, durability, and namespace deletion semantics are not guaranteed merely because the operation was invoked through a repository.

## Common Mistakes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Wrong record deleted | Wrong ID extracted from entity or incorrect keyspace metadata | Check `@Id`, `@KeySpace`, and the resolver |
| Calling `delete(entity)` with a new object | Object does not yet have an ID | Assign a valid ID or use a verified ID-based deletion flow |
| `deleteAll(entities)` deletes more than expected | Iterable contains entities outside the business scope | Filter and validate the list before calling |
| `deleteAll()` wipes data of another type | Multiple entity types share the same keyspace | Separate keyspaces or delete selectively by ID |
| Assuming batch deletion is always atomic | Inferring transaction guarantees from the API name | Check the adapter and design partial-failure handling |
| Record reappears after deletion | Another thread rewrote the same key or replica not yet synced | Inspect writers, concurrency, and backend semantics |

## Designing Scope-Clear Deletion Services

Placing delete operations in a service with method names that express scope makes behavior clear to callers:

```java
import java.util.Collection;

import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public void deleteOne(String id) {
        repository.deleteById(id);
    }

    public void deleteSelected(Collection<Product> products) {
        repository.deleteAll(products);
    }

    public void clearProductStore() {
        repository.deleteAll();
    }
}
```

The name `clearProductStore` indicates this clears the repository's entire store. Before exposing it via an API or administrative task, ensure the `products` keyspace only holds data that can safely be deleted together. If the service is deployed in a real system, enforce authorization checks, record the actor, and log the requested scope.

## Testing Deletion Behavior

A repository test suite should set up data before each scenario and verify both the records expected to be deleted and those expected to remain:

1. Save two `Product` instances, call `deleteById` for one ID, and verify only that record disappears.
2. Find a `Product`, call `delete(entity)`, and verify the corresponding key is gone.
3. Pass an iterable of two `Product` instances to `deleteAll(entities)`; verify the IDs in the iterable are deleted and records outside the list remain.
4. Call `deleteAll()` with a dedicated keyspace; verify all data in that scope is deleted.
5. Create two entity types sharing a keyspace and check the impact of `deleteAll()` to uncover cross-deletion risk.
6. Test `null` ID, `null` entity, non-existent ID, and empty iterable according to the active API contract.
7. Test behavior under concurrent writes or adapter failure mid-way through deleting multiple entities.

With the Map adapter, tests verify behavior within the same application context and process. With other backends, run integration tests against the corresponding adapter; do not infer transactions, durability, or distributed consistency from Map adapter results.

## Conclusion

`deleteById` deletes a key by ID, `delete(entity)` extracts the ID from the object, `deleteAll(entities)` deletes the passed set of entities, and `deleteAll()` clears the keyspace resolved for the domain type. In Spring Data KeyValue, the keyspace is the critical boundary for delete-all operations. Separate keyspaces for types with independent lifecycles, validate lists before deleting multiple entities, and only call `deleteAll()` when the entire namespace can be cleared.
