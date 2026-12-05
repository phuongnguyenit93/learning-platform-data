# Inserting Objects Using insert with Self-Determined or Explicit IDs

Spring Data KeyValue provides two ways to insert an entity via **KeyValueOperations** or **KeyValueTemplate**: calling `insert(entity)` so the template reads the ID from entity metadata, or calling `insert(entity, id)` to pass the key explicitly. Both approaches write the value into the keyspace resolved from the entity type.

You must distinguish between the template **reading an ID already present on the entity** and **generating a new ID**. Calling `insert(entity)` does not automatically generate a business identifier. The application must prepare the ID beforehand, or pass the ID into the second overload. If the entity has an `@Id` property and an explicit ID is also passed, keep both values consistent to avoid storing an object under one key while its internal ID holds another value.

## Objectives

After this lesson, you can:

- Explain the two overloads `insert(entity)` and `insert(entity, id)`.
- Describe how KeyValueTemplate resolves the keyspace and ID when inserting an entity.
- Distinguish between an ID read from entity metadata and an explicitly passed ID.
- Generate IDs at the application layer when an entity needs a new identifier.
- Recognize duplicate key errors and cases where the ID inside an object does not match the stored key.
- Choose the appropriate insert or update operation for your intent.

## 1. Storage Address Consists of Keyspace and Key

Spring Data KeyValue locates a record using the **(keyspace, key)** pair. The keyspace identifies the data region for the entity type; the key identifies the record within that region.

Example Product entity:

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

For an entity with ID **SKU-01** and keyspace **products**, the logical address is:

\[
(\text{keyspace}, \text{key}) = (\text{products}, \text{SKU-01})
\]

The ID **SKU-01** can appear in another keyspace without conflicting with the Product record, because the keyspace is part of the address.

## 2. Inserting with the Entity's ID: insert(entity)

When calling the single-parameter overload:

~~~java
Product product = new Product("SKU-01", "Keyboard");

Product inserted = operations.insert(product);
~~~

KeyValueTemplate reads the entity type's metadata, resolves the keyspace, and then retrieves the ID value from the identifier property recognized by the mapping metadata. In the example above:

- The keyspace comes from **@KeySpace("products")**.
- The key comes from the **id** property annotated with **@Id**.
- The value is the Product object being inserted.

Conceptual processing flow:

~~~mermaid
flowchart TD
    A["insert(product)"] --> B["Read Product metadata"]
    B --> C["Resolve keyspace: products"]
    B --> D["Read ID: SKU-01"]
    C --> E["Call KeyValueAdapter"]
    D --> E
    E --> F["Insert value at (products, SKU-01)"]
    F --> G["Return inserted entity"]
~~~

### The ID Must Exist Before Calling insert

This overload requires the entity to have a valid ID. If the ID has not been assigned, the template has no key to locate the record. Spring Data KeyValue should not be assumed to auto-generate IDs for every entity. If the application needs a new ID, generate the ID using the application's mechanism before calling insert.

Example using UUID:

~~~java
import java.util.UUID;

String id = UUID.randomUUID().toString();

Product product = new Product(id, "Keyboard");
operations.insert(product);
~~~

The ID generation strategy should fit the business domain. You can use a UUID, a system-issued code, or an ID from an external data source. What matters is that the ID is unique within the keyspace and remains stable after the entity is stored.

## 3. Inserting with an Explicit ID: insert(entity, id)

The two-parameter overload allows the caller to supply a separate key:

~~~java
Product product = new Product("SKU-01", "Keyboard");

Product inserted =
    operations.insert(product, "SKU-01");
~~~

The template still resolves the keyspace from the Product type's metadata, but uses the second argument as the key for the insert operation. This approach is useful when the ID comes from an external source or when the storage model uses service-managed keys.

Another example is receiving a code from a catalog system:

~~~java
String catalogCode = "CAT-2026-0042";

Product product = new Product(catalogCode, "Mechanical keyboard");

operations.insert(product, catalogCode);
~~~

### Does the Explicit ID Automatically Update the @Id Property?

Do not assume that the ID argument will automatically be written back into the object's **@Id** property. That argument specifies the key used for the storage operation. Therefore, if the entity has its own ID, pass the same value:

~~~java
String id = "SKU-01";
Product product = new Product(id, "Keyboard");

operations.insert(product, id);
~~~

If you pass a different ID:

~~~java
Product product = new Product("SKU-01", "Keyboard");

operations.insert(product, "SKU-99");
~~~

then the stored key may be **SKU-99**, while **product.getId()** still returns **SKU-01**. This makes the object and its storage address inconsistent. When reading by the key **SKU-99**, the returned entity may still carry the ID **SKU-01**. If you later call the update overload that reads the ID from the entity itself, the operation may target the key **SKU-01**.

Only use an explicit ID different from the object's ID when this is an intentional design with clearly defined read, update, and delete handling. For entities with **@Id**, you should normally keep both values identical.

## 4. When Should Each Overload Be Used?

| Scenario | Call | Key Source |
|---|---|---|
| Entity already has a mapped ID property | `insert(entity)` | ID read from entity metadata |
| ID is generated in the service before creating the entity | `insert(entity)` | ID already assigned to the entity |
| ID comes from an external system and is not inside the entity | `insert(entity, externalId)` | Explicit ID argument |
| Entity has an ID and the storage key must be specified explicitly | `insert(entity, id)` | ID argument; should match the ID on the entity |
| Want to modify an existing record | Use the appropriate update operation | Entity key or explicitly passed ID |

Both overloads share the same goal of inserting a value into a keyspace. The difference lies in the key source used by the template.

## 5. Handling Duplicate IDs

Insert is intended for creating a new record. If the key already exists in the same keyspace, the insert operation can throw **DuplicateKeyException** instead of silently replacing the existing record.

Example:

~~~java
operations.insert(new Product("SKU-01", "Keyboard"));

// Another insert with the same keyspace and key:
operations.insert(new Product("SKU-01", "Another keyboard"));
~~~

The second insert conflicts because both objects target the address **(products, SKU-01)**.

The same key string in two different keyspaces is not an address conflict:

- **(products, SKU-01)**
- **(customers, SKU-01)**

### Do Not Use insert as an Upsert Operation

If the goal is to change the value of an existing record, use the update operation per the adapter's contract, such as **update(entity)** or the overload taking an explicit ID if supported by the API in use. Insert and update express two different intents: creating a new record and modifying an existing record.

If the business logic requires upsert behavior, explicitly define how to handle cases where the key exists or does not exist. Do not rely on a side effect of a specific adapter to assume that insert always overwrites.

## 6. Choosing the ID Source and Validating Input

Before inserting, the service should ensure the ID:

1. Is not null and not blank.
2. Has the exact type expected by the entity or adapter.
3. Is normalized according to a consistent rule.
4. Is unique within the keyspace.
5. Does not change arbitrarily after the entity is stored.

Example validating a string ID before creating the entity:

~~~java
public Product createProduct(String id, String name) {
    if (id == null || id.isBlank()) {
        throw new IllegalArgumentException("Product ID must not be blank");
    }

    Product product = new Product(id, name);
    return operations.insert(product);
}
~~~

If IDs are auto-generated at the service layer, you can encapsulate ID generation in a factory or dedicated component. That helps ensure every entity creation path follows the same rule.

### ID from Request vs. ID in Object

When an API receives an ID from multiple sources, such as a URL path ID and a payload ID, verify their consistency before inserting or updating. Do not silently use one value for lookup and the other for writing.

For create operations, API contracts usually choose a single source of ID:

- The client supplies the ID and the service validates and assigns it to the entity.
- The service generates the ID itself and creates the entity.
- An external system issues the ID and the service passes that ID explicitly to the template.

Choosing one consistent rule avoids storing an entity under a key that does not correspond to its business identifier.

## 7. Service Example with Both Insert Approaches

Example of a service supporting two product creation flows: one using an ID already inside the entity, and one receiving an external ID.

~~~java
import java.util.UUID;

import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.stereotype.Service;

@Service
public class ProductCatalog {

    private final KeyValueOperations operations;

    public ProductCatalog(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Product createWithGeneratedId(String name) {
        String id = UUID.randomUUID().toString();

        Product product = new Product(id, name);

        return operations.insert(product);
    }

    public Product createWithExternalId(String externalId, String name) {
        if (externalId == null || externalId.isBlank()) {
            throw new IllegalArgumentException("Invalid external ID");
        }

        Product product = new Product(externalId, name);

        return operations.insert(product, externalId);
    }
}
~~~

In the first method, the service generates the ID and assigns it to the entity; the template retrieves the ID from entity metadata. In the second method, the service passes the ID explicitly to the two-parameter overload. Because the entity is also initialized with the same external ID, the stored key and the ID inside the object are consistent.

If the application does not need an ID in the payload, omit that field from the creation DTO and let the service manage ID generation. If an ID from an external system must be preserved, validate its format and usage authorization before writing.

## 8. Common Mistakes

**Calling insert when the ID is missing.** The `insert(entity)` overload needs to read the ID from the entity. Generate the ID beforehand or pass the ID explicitly.

**Assuming insert auto-generates IDs.** The template reads the ID from metadata; it does not replace the application's ID issuance mechanism.

**Passing an explicit ID different from the entity's ID.** The stored key and the ID when reading the object back may not match. Synchronize both values or explicitly design for external key usage.

**Using insert to overwrite.** Insert is for creating a new record; an existing key can lead to DuplicateKeyException. Use update or a defined upsert workflow when updating is needed.

**Checking only the entity ID while forgetting the keyspace.** An ID is only unique within a keyspace. The same ID in another keyspace is a different address.

**Changing the ID after insertion.** Changing the ID can cause a subsequent update operation to target a different key while the old record remains. Treat IDs as immutable or implement a verified migration workflow.

## 9. Self-Check

1. Where does `insert(product)` read the ID from?
2. Which value does `insert(product, "SKU-99")` use as the key?
3. Should the explicit ID argument be expected to automatically assign itself to the **@Id** property?
4. Why can two inserts with the same keyspace and key throw DuplicateKeyException?
5. If an entity has a null ID but the service already has an external ID, which overload can be used?
6. When should update be used instead of insert?

**Answer hints:** the single-parameter overload reads the ID from entity metadata; the two-parameter overload uses the passed-in ID; do not assume the template modifies the ID property on the object; insert creates a new record so duplicate keys conflict; use the insert(entity, id) overload; update is for records that need to be modified per the adapter contract.

## Conclusion

Spring Data KeyValue supports inserting entities using metadata-derived IDs via **insert(entity)** or explicitly supplied keys via **insert(entity, id)**. The template resolves the keyspace from the entity type and uses the corresponding ID source to locate the value. Calling insert does not replace application-level ID generation; prepare valid IDs, keep the entity's ID aligned with the passed key when **@Id** is present, handle duplicate keys, and use update when modifying existing records.
