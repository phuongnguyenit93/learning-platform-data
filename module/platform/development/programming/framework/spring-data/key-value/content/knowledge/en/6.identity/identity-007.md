# Reconciling Passed-In IDs with Object IDs

In Spring Data KeyValue, **an entity's ID determines the key used to locate the record in a keyspace**. When an application receives an ID from a URL, message, or service parameter, that ID must point to the exact entity the application intends to update. If a request passes `SKU-01` while the object carries `SKU-02`, operations relying on two different values can read or overwrite the wrong record.

This lesson focuses on verifying consistency between an external ID and the entity's ID before executing operations. Reconciliation is typically the responsibility of the service or request-handling layer. `KeyValueTemplate` can extract the ID from entity metadata to access the data store, but it has no knowledge of the URL ID's meaning or the business rules relating the URL and payload.

## Objectives

After this lesson, you will be able to:

- Explain the role of `@Id` in locating an entity.
- Distinguish the ID passed to an operation from the ID held on the Java object.
- Reconcile the ID from the request, the ID used for reading, and the entity's ID.
- Detect cases where a request targets one record while the payload carries a different ID.
- Compare IDs using the right data type and normalization rules.
- Understand why changing an ID changes the storage address rather than merely editing a descriptive property.

## 1. An Entity's ID Is Its Logical Address in the Keyspace

A KeyValue entity typically has two important pieces of addressing information:

- **Keyspace:** the logical namespace for the entity type.
- **ID:** the key identifying an entity within that keyspace.

Example:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private final String id;

    private String name;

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

    public void rename(String name) {
        this.name = name;
    }
}
~~~

With the object:

~~~java
Product product = new Product("SKU-01", "Keyboard");
~~~

the metadata indicates the keyspace is `products` and the ID is `SKU-01`. The logical address of the entity is:

\[
(\text{keyspace}, \text{ID}) = (\text{products}, \text{SKU-01})
\]

A `Customer` entity can use the same ID string `SKU-01` in the `customers` keyspace; the two addresses remain distinct because their keyspaces differ.

### IDs vs. Regular Properties

An ID locates the record. Properties such as `name`, `price`, or `description` describe the entity's state. Editing a product's name does not change its storage address; editing its ID can change the key the adapter uses.

Therefore, choose a stable ID and avoid allowing requests to update it arbitrarily.

## 2. Passed-In ID and Object ID Are Two Separate Values

An operation may receive an ID from an external source while the entity carries its own ID:

| Value | Source | Meaning |
|---|---|---|
| `requestedId` | URL, message, or service parameter | The record the caller intends to operate on |
| `entity.getId()` | Property annotated with `@Id` | The logical address attached to the object |
| ID passed to `findById` | Read operation parameter | Key used to look up in the entity type's keyspace |
| ID read by template on write | Entity metadata | Key used for the entity write operation |

In a product update request, for example:

~~~http
PUT /products/SKU-01
Content-Type: application/json

{
  "id": "SKU-02",
  "name": "Mechanical Keyboard"
}
~~~

The caller asks to update `SKU-01`, yet the payload describes an object with ID `SKU-02`. This data is inconsistent. If the service loads by the URL ID and then replaces the ID or creates an entity using the body ID, the operation can affect a different address from the one the caller requested.

Do not silently pick one of the two IDs without a clear rule. Establish the authoritative ID source and reject inconsistent requests according to the application's API contract.

## 3. How Does KeyValueTemplate Use IDs?

For read operations, the ID is passed directly alongside the entity class:

~~~java
Product product = operations.findById("SKU-01", Product.class);
~~~

The template uses `Product.class` to obtain metadata, resolve the `products` keyspace, and then look up the value by key `SKU-01`.

For entity insert or update operations, the template can read the ID from the object's own metadata:

~~~java
operations.insert(product);
operations.update(product);
~~~

In these calls, the caller passes the object. The template reads the keyspace and ID from entity metadata to locate the record. Therefore, if a service also receives an ID from a URL or message, the service itself must verify the relationship between that ID and the object's ID before invoking the operation.

`KeyValueTemplate` cannot infer on its own that a URL ID must match a body ID. That rule belongs to the application's business workflow.

## 4. Reconciling IDs Before Updating

Suppose an API accepts an ID in the URL and the payload also contains an ID. A service should verify both values before loading or modifying the entity.

~~~java
import java.util.Objects;

public record ProductUpdateRequest(String id, String name) {
}
~~~

Service:

~~~java
import java.util.Objects;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final KeyValueOperations operations;

    public ProductService(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product update(
            String requestedId,
            ProductUpdateRequest request) {

        if (!Objects.equals(requestedId, request.id())) {
            throw new IllegalArgumentException(
                "Payload ID does not match URL ID"
            );
        }

        Product current =
            operations.findById(requestedId, Product.class);

        if (current == null) {
            throw new IllegalArgumentException(
                "Product not found: " + requestedId
            );
        }

        if (!Objects.equals(requestedId, current.getId())) {
            throw new IllegalStateException(
                "Entity ID does not match the looked-up key"
            );
        }

        current.rename(request.name());

        return operations.update(current);
    }
}
~~~

There are three ID checks or uses, each with a specific purpose:

1. **URL ID and payload ID:** confirms the caller is referring to the same product.
2. **ID passed to `findById` and ID returned on the entity:** confirms the retrieved data carries the expected identifier.
3. **ID on the entity when calling `update`:** the template uses entity metadata to determine the key for the write operation.

After verification, the example only updates the name on the retrieved entity. The ID does not need to be reassigned from the payload, keeping the record's address unchanged.

If the API contract does not require an ID in the payload, you can omit that field from the request DTO. Then the URL ID is the single source of identity; the service loads the entity using that ID and updates the allowed properties.

## 5. Comparing IDs Properly

### Using the ID Type's Equality

For `String` IDs, you can use:

~~~java
Objects.equals(requestedId, entity.getId())
~~~

This handles cases where one or both values are `null`. If both values are `null`, the result is equal, so blank or null IDs should still be rejected by a dedicated validation check.

Do not use:

~~~java
requestedId == entity.getId()
~~~

The `==` operator on objects checks whether two variables point to the same object instance. Two strings with identical content can still be two distinct `String` objects. Comparing IDs must check value equality, not object reference identity.

### Converting to the Same Type Before Comparing

Suppose the entity uses a `Long` ID while the URL always provides a string:

~~~java
Long requestedId = Long.valueOf(rawId);
Long entityId = product.getId();

if (!Objects.equals(requestedId, entityId)) {
    throw new IllegalArgumentException("ID mismatch");
}
~~~

Do not compare `"42"` directly against `42L` or convert all IDs to strings arbitrarily. Parse and validate the format first, then compare two values of the same type.

### Rule-Based Normalization

If IDs are strings, the application must decide explicitly on case sensitivity, whitespace, and formatting. For example, if product codes are case-insensitive, normalize them at a consistent boundary before storing and looking up. If IDs are case-sensitive, do not transform them arbitrarily.

For UUIDs, parse into `UUID` before comparing UUID values. For numeric IDs, parse into the matching numeric type. Normalization must be part of the identity contract, not an ad-hoc operation inside individual services.

## 6. What Happens If IDs Do Not Match?

Consider this scenario:

- The URL points to `SKU-01`.
- The object in the payload carries ID `SKU-02`.
- The service calls `operations.update(object)`.

The template reads the ID from the object to execute the write operation. Therefore, the write targets the ID on the object, not automatically the URL ID. Depending on the adapter, data at the old key may remain; do not assume changing the ID automatically deletes or moves the old record.

Common risks:

| Mistake | Possible Consequence |
|---|---|
| Not comparing URL ID with payload ID | Caller requests editing one record, yet service writes under a different ID. |
| Overwriting the retrieved entity's ID with the payload ID | Entity may be written under a new key. |
| Modifying an entity's ID after saving | Logical address changes; the record under the old key may remain. |
| Using `==` to compare String IDs | Two IDs with identical text may be treated as different. |
| Comparing raw strings against numeric or UUID IDs | Incorrect comparison due to type or format differences. |
| Checking only the payload ID without checking the retrieved entity | Can miss inconsistent data in the store or custom adapters. |

If an ID mismatch is detected, halt the write operation and return a validation error matching your API contract. Do not silently rewrite the ID to make an invalid request look valid.

## 7. Changing an ID Is an Address-Migration Workflow

Renaming a product is a property change. Changing an ID from `SKU-01` to `SKU-NEW` is changing the entity's logical address.

If the business truly requires changing an ID, execute a deliberate workflow:

1. Read the current entity using the old ID.
2. Verify the entity exists and the object's ID matches the old ID.
3. Check that the new ID is not already in use within the same keyspace.
4. Create or update the entity under the new ID using an operation appropriate for the adapter.
5. Verify the new record has been written successfully.
6. Delete the record under the old ID once data migration policy permits.

The ordering and atomicity of this workflow depend on the adapter's capabilities. The in-memory Map adapter does not provide database-style transactional guarantees; if an ID change workflow can fail partway through, the application must design an appropriate recovery strategy.

If the ID serves as the entity's stable identifier, the better choice is usually keeping the ID unchanged and modifying only editable business properties.

## 8. Validating at Application Boundaries

ID reconciliation should occur where the application receives data from an external source:

- **REST controller:** compare the path ID with the body ID if both are sent.
- **Message consumer:** compare the aggregate ID in the message header or key with the payload ID.
- **Service:** verify the ID before invoking update, delete, or state-transition operations.
- **Custom adapter:** ensure the ID passed for persistence matches the ID on the entity if the adapter API accepts both separately.

There is no need to repeat the exact same check on every line of code. Place the check at the boundary where two independent ID sources meet, then pass the verified entity downstream.

For delete operations, also ensure the ID passed to `delete(id, Product.class)` is the exact ID the caller is authorized to delete. For read operations, if the returned object carries an ID that does not match the requested key, treat it as a sign of data inconsistency and investigate before proceeding with updates.

## 9. Self-Check

1. A request sends `PUT /products/SKU-01` while the payload has `id = SKU-02`. What should the service do before updating?
2. Why does `operations.update(product)` use the ID on the entity instead of the ID in the URL?
3. Why is `Objects.equals(idFromPath, product.getId())` more appropriate than `idFromPath == product.getId()` when IDs are Strings?
4. If an entity has a `UUID` ID while the URL contains a `String`, what must be done before comparing?
5. Is changing `@Id` after saving the same as changing the `name` property?
6. When should you check the ID passed to `findById` against the ID on the returned object?

**Suggested answers:** reject inconsistent requests; the template reads the ID from entity metadata during writes; `Objects.equals` compares value equality; parse the string into `UUID` before comparing; changing the ID changes the logical address; check the retrieved entity when safeguarding data integrity or when an adapter could store mismatched keys and objects.

## Conclusion

The passed-in ID and the object's ID must point to the same entity before the application performs an update or deletion. In Spring Data KeyValue, `findById(id, Type.class)` uses the supplied ID to look up within the entity type's keyspace, whereas entity write operations rely on the ID in the object's metadata. Compare IDs by value and matching data type, validate at request boundaries, keep IDs stable, and treat ID changes as deliberate address-migration workflows.
