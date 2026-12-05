# Default Keyspace Derived from Class Name

## Context

In Spring Data KeyValue, data is organized into logical groups called keyspaces. Each entity is stored in a keyspace and located by a key, typically the value of the property annotated with `@Id`. When an entity does not explicitly declare a keyspace, Spring Data KeyValue needs a rule to determine which data group the entity belongs to.

With the default configuration, the keyspace is derived from the entity class name through the keyspace resolution mechanism. Therefore, the class name does not only affect how source code is organized; it can also become part of the data namespace. Understanding this rule helps avoid confusion when reading data, renaming classes, or organizing multiple entity types within the same application.

The `SPRING_DATA_KEY_VALUE` module uses entities, keyspaces, `KeyValueTemplate`, and repositories to work with key-value data. This article focuses on the default keyspace, how it is used when performing data operations, and how to pin the keyspace name when you want a stable namespace across refactorings.

## 1. How Do Keyspace and Key Differ?

A keyspace is the name of a logical space containing elements of the same type or purpose. A key is the identifier of an element within that keyspace. A value is the object stored at the corresponding location.

You can visualize the structure as follows:

```text
Keyspace: Customer
    Key: customer-42  -> Value: Customer(id=customer-42, ...)
    Key: customer-43  -> Value: Customer(id=customer-43, ...)

Keyspace: PurchaseOrder
    Key: order-9001   -> Value: PurchaseOrder(id=order-9001, ...)
```

Keyspaces separate data groups. Therefore, the same key string can appear in two different keyspaces while still representing two different elements. For example, `customer-42` in `Customer` and `customer-42` in `PurchaseOrder` do not point to the same data location.

| Component | Question Answered | Example |
| --- | --- | --- |
| Keyspace | Which group does the data belong to? | `Customer` |
| Key | Which element within the group? | `customer-42` |
| Value | What content is stored? | `Customer` object |

A keyspace is neither the `id` property nor the Java package name. It is a namespace used by the mapping layer and the adapter to group data.

## 2. Default Keyspace Rule

When an entity does not declare `@KeySpace`, Spring Data KeyValue uses the default resolver based on the class name. In the default class-name-based resolution, the keyspace is typically the simple name of the entity class (`Class.getSimpleName()`), preserving its capitalization.

Example:

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private String id;

    private String fullName;

    // Constructor, getters, and setters omitted.
}
```

For the `Customer` entity without `@KeySpace`, the derived default keyspace is `Customer`. Another entity named `PurchaseOrder` will have the default keyspace `PurchaseOrder`.

```java
import org.springframework.data.annotation.Id;

public class PurchaseOrder {

    @Id
    private String id;

    private String status;

    // Constructor, getters, and setters omitted.
}
```

The keyspace name is determined from the entity type, not from the ID value. Changing `customer-42` to `customer-99` only changes the record's key; renaming the `Customer` class to `Client` can change the default keyspace.

The exact rule belongs to the `KeySpaceResolver` used by the mapping context. If the application replaces the default resolver with a custom resolver, the resolved result may differ. When you need to understand the exact namespace in a specific configuration, check the resolver configured alongside the adapter and the Spring Data version in use.

## 3. When Is the Default Keyspace Used?

When a repository operates on an entity, Spring Data knows the domain type from the repository declaration. From the entity metadata, the framework determines the keyspace and then uses the ID to read or write the value.

Repository example:

```java
import org.springframework.data.repository.CrudRepository;

public interface CustomerRepository
        extends CrudRepository<Customer, String> {
}
```

When calling:

```java
customerRepository.save(customer);
customerRepository.findById("customer-42");
```

the repository uses `Customer` metadata to determine the default keyspace `Customer`, and then uses the entity's ID as the key. Code calling the repository does not need to pass the keyspace name in each CRUD operation.

With `KeyValueTemplate` or `KeyValueOperations`, the entity type is also passed to operations that need to identify the data type:

```java
import org.springframework.data.keyvalue.core.KeyValueOperations;

public class CustomerStore {

    private final KeyValueOperations operations;

    public CustomerStore(KeyValueOperations operations) {
        this.operations = operations;
    }

    public Customer find(String id) {
        return operations.findById(id, Customer.class).orElse(null);
    }

    public Customer insert(Customer customer) {
        return operations.insert(customer.getId(), customer);
    }
}
```

In these calls, `Customer.class` provides the entity type so Spring Data can determine the metadata and keyspace. The ID is the key of the value. If you call the same API with `PurchaseOrder.class`, the framework will use the keyspace corresponding to `PurchaseOrder`.

## 4. Keyspace Resolution Diagram

Overview of the flow when saving an entity without an explicit keyspace declaration:

```mermaid
flowchart TD
    A[Repository or KeyValueTemplate] --> B[Receive entity type]
    B --> C[Read entity metadata]
    C --> D{Has @KeySpace?}
    D -->|Yes| E[Get keyspace name from annotation]
    D -->|No| F[Default KeySpaceResolver]
    F --> G[Derive from entity class name]
    E --> H[Determine keyspace]
    G --> H
    H --> I[Use ID as key]
    I --> J[Adapter reads or writes value]
```

This is a conceptual flow. The actual adapter is responsible for storing and retrieving data; the keyspace is simply the namespace passed through the data access layer.

## 5. Benefits of the Default Keyspace

Deriving the keyspace from the class name makes it quick to get started because the entity does not need an extra namespace declaration. For small applications or learning examples, this rule reduces configuration and makes the relationship between the entity type and the data group clear.

Some specific benefits:

- **Minimal initial setup:** creating an entity and annotating `@Id` is enough to use the default keyspace rule.
- **Easy to recognize:** the keyspace name is tied to the entity type, which is convenient when reading logs or inspecting the adapter's data structure.
- **Type consistency:** repository operations for the same entity type share the same keyspace metadata.
- **Suitable for prototyping:** no need to decide on a separate namespace for every entity in small examples.

However, this convenience comes with a dependency on the class name. When the class name changes during refactoring, the namespace can change along with it.

## 6. Impact of Renaming a Class

Suppose an application initially has an entity:

```java
public class Customer {
    @Id
    private String id;
}
```

With the default resolver, data is stored in the `Customer` keyspace. Later, the development team renames the class to `Client`:

```java
public class Client {
    @Id
    private String id;
}
```

Without an explicit keyspace configuration, the default resolver may create a new namespace `Client`. Old data may still remain in the `Customer` keyspace, while new operations search in `Client`. As a result, the application cannot find previously saved records even though the ID has not changed.

This is a significant risk when using the default keyspace for long-lived data. Refactoring a class name should be treated as a change that can affect namespace identity, not merely a syntactic change in source code.

Before renaming an entity, determine:

1. What name the current keyspace resolves to via the resolver.
2. Whether existing data is still stored under the old namespace.
3. Whether other applications or code versions are reading from that namespace.
4. Whether to keep the old namespace, migrate data to the new namespace, or support reading from both during the transition period.

Do not rename a class and expect data to be migrated automatically. Migration requires a dedicated process that verifies record counts and readability after writing.

## 7. Pinning the Keyspace with `@KeySpace`

If you want the namespace to remain stable when renaming a class, you can declare the keyspace name explicitly using `@KeySpace`:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;

    // Constructor, getters, and setters omitted.
}
```

In this example, the keyspace is `customers`. If the class is renamed to `Client` and the annotation remains `@KeySpace("customers")`, the namespace stays `customers` according to the declared metadata.

Explicit naming is appropriate when:

- Data has a long lifecycle and the namespace name must remain stable across refactorings.
- Multiple entities need to follow the business domain's namespace naming conventions.
- Collisions between entities sharing the same simple class name must be avoided.
- You want the namespace in code to be more readable and closer to the business concept than a Java class name.

An explicit annotation also brings naming management responsibility. Avoid changing the `@KeySpace` value arbitrarily after data already exists. If a change is necessary, plan a migration just as you would when changing the default keyspace.

## 8. Risk of Class Name Collisions

Suppose an application has two entities in two different packages:

```java
package com.example.crm.model;

public class Customer {
    @Id
    private String id;
}
```

```java
package com.example.billing.model;

public class Customer {
    @Id
    private String id;
}
```

If the default resolver uses only the simple class name, both types can resolve to the same `Customer` keyspace. In that case, identical keys risk colliding or data from both domains may be mixed in the same namespace, depending on the adapter.

To avoid this issue, assign distinct keyspace names:

```java
@KeySpace("crm-customers")
public class Customer {
    // ...
}
```

```java
@KeySpace("billing-customers")
public class Customer {
    // ...
}
```

The namespace name should reflect the domain that owns the data. The Java package is not necessarily used as part of the default namespace, so do not rely on two classes being in different packages to assume their keyspaces will differ.

## 9. Choosing Stable Keyspace Names

When using `@KeySpace`, apply a consistent naming convention. Some suggestions:

- Use plural nouns or domain nouns with a clear convention, such as `customers`, `orders`, `inventory-items`.
- Use the same casing and separator style across the entire module.
- Avoid generic names such as `data` or `items` if they could be confused with other namespaces.
- Do not include environment details such as `dev` or `prod` in the keyspace name if the adapter and environment configuration already manage that separation.
- Do not treat a Java class name as a long-term namespace contract if the class is likely to be renamed frequently.

Example of a model with explicit namespace names:

| Entity | Keyspace | Example Key |
| --- | --- | --- |
| `Customer` | `customers` | `customer-42` |
| `PurchaseOrder` | `orders` | `order-9001` |
| `InventoryItem` | `inventory-items` | `sku-1007` |

Naming conventions only help organize namespaces. They do not automatically enforce ID uniqueness beyond what the adapter provides, nor do they replace data validation at the business layer.

## 10. Keyspace and Data Lifecycle

A keyspace can be viewed as a logical boundary for managing values of an entity type. When deleting an entity by ID, the adapter deletes the value in the corresponding keyspace. When deleting or renaming a keyspace, the application needs to know exactly which operations the adapter supports and how the data is managed.

With the Map adapter, keyspaces are represented via in-memory Map structures. Data does not automatically persist after the process stops. A stable keyspace name does not make data durable; durability still depends on the backend.

If the application needs to change a namespace, a migration can be implemented along these lines:

1. Identify the source keyspace and target keyspace.
2. Read values from the source namespace using the mechanism supported by the adapter.
3. Write values to the target namespace, preserving or transforming keys according to defined rules.
4. Read back the target data and compare counts, IDs, and important fields.
5. Switch read/write traffic to the new namespace after verification.
6. Only clean up the old namespace once a rollback plan is in place and no consumers remain.

The steps above represent a general design workflow. Specific migration APIs depend on the adapter; not every adapter provides the same operations for listing or renaming keyspaces.

## 11. Verifying Keyspaces in the Application

When investigating missing data, check the keyspace before concluding that an ID was lost:

- Confirm the entity type passed to `findById` or declared in the repository.
- Check whether the entity has `@KeySpace`.
- If there is no annotation, determine which resolver is in use and what namespace the class name resolves to.
- If there is an annotation, verify that the annotation value matches the namespace used at write time.
- Check that the ID has the exact type and value that was saved.
- Confirm that the repository and `KeyValueTemplate` use the same adapter/store if the application uses both.

A common situation is when a repository reads data written by a template, but the two components were configured with two separate Map stores. In that case, both the keyspace and the ID may be correct, yet the data still does not appear because the two APIs do not share the same storage region.

## 12. Summary

When an entity does not declare `@KeySpace`, Spring Data KeyValue uses a default resolution mechanism based on the entity class name; with the default class-name-based resolver, the namespace is typically the simple name of the class. Repositories and `KeyValueTemplate` rely on entity type metadata to determine the keyspace, while `@Id` determines the key of each value.

The default rule is convenient for prototyping and small models, but it creates a coupling between class names and data namespaces. Renaming a class can cause the application to switch to a new keyspace and fail to read old data. For long-lived data, business namespaces, or cases where multiple entities might share the same simple name, declare `@KeySpace` explicitly and keep names stable. Always verify the actual resolver, adapter, and store before changing a namespace.
