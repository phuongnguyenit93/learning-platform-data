# Deleting by Object or by ID and Data Type

Spring Data KeyValue provides two ways to delete data through `KeyValueOperations` (implemented by `KeyValueTemplate`): passing the target object directly or passing the **ID together with the entity type**. Both calls aim to identify a single entry, yet they supply different inputs. When deleting by object, the template reads the identifier and data type from the entity. When deleting by ID, you must pass the entity type so Spring Data can resolve the metadata and corresponding keyspace.

The crucial point is that an ID is not necessarily unique across the entire store. The same ID can appear in multiple keyspaces. Therefore, passing only the ID is not enough to identify the entry to delete; the data type identifies the namespace to which the entry belongs. This lesson covers how to choose the API, common mistakes that lead to deleting the wrong entry, and how to test delete behavior with the Map adapter.

## 1. Two Ways to Delete in KeyValueOperations

`KeyValueTemplate` exposes the `KeyValueOperations` API. The two operation forms to distinguish are:

```java
operations.delete(entity);

operations.delete(id, EntityType.class);
```

| Call | Input Information | How the Entry Is Identified |
|---|---|---|
| `delete(entity)` | An entity object | Based on the entity type and the mapped ID property of that object. |
| `delete(id, EntityType.class)` | ID and entity class | Based on the supplied ID combined with the entity type's metadata to resolve the keyspace. |

These two calls are not two different deletion policies. They are two ways of providing information for the template to resolve the entry's logical address. In the KeyValue model, that address is tied to a keyspace and an ID.

## 2. Deleting by Object

When you already hold the entity to delete, you can pass the object directly to the template:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

void removeProduct(KeyValueOperations operations, Product product) {
    operations.delete(product);
}
```

Assume the entity is mapped as follows:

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

When receiving a `Product`, the template can use `Product`'s metadata to determine the `products` keyspace while reading the `@Id` property to obtain the ID. If the object represents the product with ID `p-42`, the targeted entry is:

```text
(products, p-42)
```

The passed object does not have to be the exact same instance currently held in the Map. What matters is that its entity type and identifier value are sufficient to identify the right entry under the mapping. Thus, an object reconstructed from a request or read elsewhere that carries the same ID can still target that entry.

### 2.1. Other Property Values Are Not Matching Criteria

Do not interpret `delete(entity)` as searching for an object whose fields all match the passed object before deleting it. In the KeyValue model, the delete operation locates the entry by keyspace and ID. Fields such as `name`, `quantity`, or `description` do not replace the role of `@Id`.

For example, the passed object might hold an old name yet share the same ID as the current entry. If the template resolves the same keyspace/ID pair, that entry is still the deletion target. Therefore, always verify the ID before calling `delete(entity)`.

## 3. Deleting by ID and Data Type

If you do not have the entity in hand, you can delete directly by ID and class:

```java
void removeProduct(KeyValueOperations operations, String productId) {
    operations.delete(productId, Product.class);
}
```

With `productId = "p-42"`, the template uses `Product` metadata to resolve the keyspace, then removes the entry corresponding to ID `p-42`.

This is useful when a service receives only an ID from a request or business event and does not need to read the entity before deleting. It avoids an unnecessary read when the workflow only requires deletion by identifier.

The `Class` parameter is semantically required because IDs can overlap across keyspaces. For example:

```text
(products, 42)  -> Product
(customers, 42) -> Customer
```

Calling `delete("42", Product.class)` targets the `Product` namespace. Calling `delete("42", Customer.class)` targets the `Customer` namespace. The two calls target two different entries even though the ID is identical.

With only the string `"42"` and no entity type, the template lacks enough information to safely infer the keyspace. Keep the data type in the service contract or pass the ID together with the entity type across function boundaries.

## 4. Comparing with Deletion via Repository

A repository is bound to a specific entity type, so its delete methods do not require an extra class parameter:

```java
import org.springframework.data.repository.CrudRepository;

public interface ProductRepository
        extends CrudRepository<Product, String> {
}
```

```java
productRepository.delete(product);
productRepository.deleteById("p-42");
```

| API | How the Entity Type Is Determined | When Suitable |
|---|---|---|
| `operations.delete(entity)` | From the object's type | You already have the entity and want to operate through the template. |
| `operations.delete(id, Product.class)` | Class passed explicitly | You only have the ID and need to delete via the template. |
| `repository.delete(entity)` | From the entity type managed by the repository | Service uses a repository for a specific domain. |
| `repository.deleteById(id)` | From the repository's entity type | You only have the ID and already know the corresponding repository. |

Repositories encapsulate the entity type within a domain-oriented abstraction. The template is more flexible when a component needs to work with multiple entity types or use the KeyValue API directly.

## 5. Choosing the Right Keyspace When IDs Overlap

Suppose the application has two entities:

```java
@KeySpace("products")
class Product {
    @Id
    private String id;
}

@KeySpace("customers")
class Customer {
    @Id
    private String id;
}
```

The following two entries can coexist:

```text
(products, 42)
(customers, 42)
```

To delete the product:

```java
operations.delete("42", Product.class);
```

To delete the customer:

```java
operations.delete("42", Customer.class);
```

Do not substitute `Customer.class` for `Product.class` just because the ID has the same value. The wrong entity type can direct the operation at a different keyspace and leave behind the entry you actually intended to delete. This is why the class parameter is part of the operation's addressing, not an auxiliary parameter for Java return-type inference.

## 6. Conditions for Deleting by Object to Succeed

When using `delete(entity)`, check:

- The object is non-null and its type matches the mapping metadata.
- The property annotated with `@Id` holds a valid value.
- The entity is mapped to the right keyspace.
- The ID has the same type and representation as the ID used when storing.
- The object is not confused with another entity type that has its own keyspace or ID rules.

If the ID is missing, the template cannot reliably identify the entry to delete. How the system responds when the ID is `null`, the entity is unmapped, or the entry does not exist can depend on the version and adapter. Verify actual behavior with tests rather than assuming every adapter throws the same exception or fails silently.

## 7. Risks of Deleting with an Old or Stale Object

An entity read earlier can become a stale object if the data was updated elsewhere. However, if deletion relies solely on keyspace and ID, stale field contents do not protect the newer entry from being deleted.

For example:

1. Service A reads Product with ID `p-42`, name `Coffee`.
2. Service B updates the same ID to name `Premium Coffee`.
3. Service A still holds the old object and calls `operations.delete(staleProduct)`.
4. If the operation locates the entry by the same keyspace/ID, the current entry may be deleted even though A's object holds stale data.

Therefore, do not treat an old object as proof that the record has not changed. If business logic requires conditional deletion, such as deleting only when the version is still `3` or the status is still `DRAFT`, read/verify the condition and execute a controlled operation suited to the backend's atomicity capabilities. Basic delete APIs do not automatically provide optimistic locking or compare-and-delete.

## 8. Deleting Does Not Mean Physical Deletion on Every Backend

`delete` expresses the intent to remove an entry via the KeyValue abstraction. How the backend implements it can vary:

- The Map adapter can remove the entry from the in-memory Map structure.
- A remote backend can issue a delete command to a storage service.
- Another system can use tombstones, soft deletes, or a deletion marker depending on adapter design.

Do not assume calling `delete` wipes every replica, cache, backup, or data history. The adapter and backend contract determine the actual scope. If the application must delete data for retention or compliance policies, inspect the entire data path and backend mechanisms.

With the Map adapter, deleting an entry only alters state in the process's memory. It is not a durable write and does not affect another Map or an independent ApplicationContext holding its own store.

## 9. Behavior When the Entry Does Not Exist

A delete operation may be called with an ID that was never stored or was already deleted earlier. This case should be defined in the application contract:

- If the API is used idempotently, calling delete multiple times can be treated as yielding the same final outcome: the entry does not exist.
- An adapter or backend may raise an error or return a different result when the entry is not found.
- If you need to distinguish "deleted" from "did not exist," the application needs an existence check or an appropriate operation result, while accounting for race conditions between checking and deleting.

Do not write business logic assuming every `KeyValueOperations` implementation handles missing IDs identically. Read the API contract and test the adapter in use.

## 10. Service Example with Both Delete Options

The service below illustrates both ways of accepting input. Constructor injection keeps dependencies explicit:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
class ProductRemovalService {

    private final KeyValueOperations operations;

    ProductRemovalService(KeyValueOperations operations) {
        this.operations = operations;
    }

    void remove(Product product) {
        operations.delete(product);
    }

    void removeById(String productId) {
        operations.delete(productId, Product.class);
    }
}
```

In an application with multiple `KeyValueOperations` beans, use `@Qualifier` to inject the right template. For a service operating exclusively on `Product`, a repository may express domain intent more clearly; use the template directly when generic operations or infrastructure-level control of the KeyValue API are needed.

Before invoking either method above, the business layer should verify deletion permissions and check required preconditions. Do not let clients arbitrarily choose the entity class or keyspace, especially in multi-tenant applications.

## 11. Testing Deletion Scope

With the Map adapter, test both overloads and the case of overlapping IDs across keyspaces:

| Case | Initial Data | Operation | Result to Verify |
|---|---|---|---|
| Delete by object | `Product` at `(products, 42)` | `delete(product)` | Product is no longer found. |
| Delete by ID/type | `Product` at `(products, 42)` | `delete("42", Product.class)` | Product is no longer found. |
| Overlapping ID across keyspaces | Product and Customer both have ID `42` | Delete `Product.class` | Customer in the other keyspace remains intact. |
| Wrong type | Product and Customer both have ID `42` | Delete with `Customer.class` | Only the entry in the Customer keyspace is targeted. |
| Entity missing ID | Product object without a valid ID | `delete(product)` | Verify error or adapter behavior without assuming. |
| Non-existent | No entry for the ID | Delete by ID/type | Verify contract when entry is absent. |
| Stale object | Entity read, then data updated | Delete with stale object | Verify whether operation locates only by ID or checks version. |

Skeleton test example:

```java
@Test
void deleteByIdAndTypeOnlyRemovesTheSelectedKeyspace() {
    Product product = new Product("42", "Coffee");
    Customer customer = new Customer("42", "An");

    operations.insert(product);
    operations.insert(customer);

    operations.delete("42", Product.class);

    assertNull(operations.findById("42", Product.class));
    assertNotNull(operations.findById("42", Customer.class));
}
```

This is an illustrative skeleton; you must create a shared context and adapter for the write, delete, and read operations. Depending on the API version, how a missing result is represented may be `null` or a repository-layer wrapper type; adjust assertions to match the actual signature. The goal of the test is to demonstrate that the entity type selects the right keyspace.

## 12. Common Mistakes

| Mistake | Consequence | Resolution |
|---|---|---|
| Passing only ID without entity type | Insufficient information to resolve keyspace when using template | Use `delete(id, Entity.class)` or a repository bound to the entity type. |
| Passing the wrong class | Deletes an entry in another keyspace or fails to delete the intended entry | Check entity type and mapping metadata. |
| Using a stale object to delete | May delete a newer version of the same ID | Check version/status or use backend-supported conditional operations. |
| Assuming template compares all fields | Misjudges the scope of the delete operation | Identify entries by keyspace and ID. |
| Failing to check for null ID | Cannot reliably identify the entry | Validate the ID before calling delete. |
| Assuming delete is always a hard delete | Misunderstands backend or cache behavior | Check adapter contract and storage policy. |
| Assuming deleting a missing entry always succeeds silently | May miss backend errors or implementation differences | Test missing-entry behavior and handle results explicitly. |

## 13. Exercises and Checklist

**Exercise 1 — Delete by object:** save a Product, read it back, then call `operations.delete(product)`. Confirm the entry is no longer in the `products` keyspace.

**Exercise 2 — Delete by ID/type:** delete the same Product with `operations.delete("p-42", Product.class)`. Compare the number of reads and required inputs between the two approaches.

**Exercise 3 — Overlapping ID across keyspaces:** save a Product and a Customer with the same ID `42`; delete Product using its corresponding class and verify Customer still remains.

**Exercise 4 — Stale object:** read a Product, update it through another flow, then attempt to delete using the old object. Record the behavior and propose a safeguard if version checking is required.

**Exercise 5 — Repository:** compare `repository.delete(entity)` and `repository.deleteById(id)` with the two template methods. Explain why the repository does not require an additional class parameter.

- [ ] I can explain the difference between `delete(entity)` and `delete(id, Entity.class)`.
- [ ] I understand that the entity type resolves the keyspace.
- [ ] I know the same ID can still belong to different entries in different keyspaces.
- [ ] I understand deleting by object does not necessarily compare all properties.
- [ ] I recognize the risk of deleting with a stale object.
- [ ] I have verified behavior when the ID is null or the entry does not exist.
- [ ] I distinguish deletion through the abstraction from hard deletion and data durability.
- [ ] I have tested both delete approaches against the actual adapter.

Choose the overload based on the data you hold: use `delete(entity)` when you already have a valid entity; use `delete(id, Entity.class)` when you only have the ID but clearly know the data type. In both cases, verify the right keyspace and ID before deleting. This is especially important when an application has multiple entities or multiple tenants that may share the same ID value.
