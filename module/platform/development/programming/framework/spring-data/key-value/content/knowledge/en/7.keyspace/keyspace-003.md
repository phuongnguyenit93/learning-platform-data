# Naming Keyspaces Explicitly with `@KeySpace`

In Spring Data KeyValue, a keyspace is a logical region that groups data items sharing the same storage purpose. An item is located by a `(keyspace, key)` pair: the keyspace identifies the data region, while the key is typically taken from the entity's ID property. Naming keyspaces explicitly makes the storage model stable, readable, and less coupled to Java class names.

The `@KeySpace` annotation allows declaring the keyspace name directly on the persistent entity. When using `KeyValueRepository` or `KeyValueTemplate`, Spring Data reads the entity's metadata to determine the corresponding keyspace. The adapter then maps operations to a concrete storage structure, such as an in-memory Map or another backend.

## 1. What Problem Does a Keyspace Solve?

A key-value store needs to distinguish data groups. For example, an application may store customers, orders, and products:

```text
customers
  cus-101 -> Customer(...)
  cus-102 -> Customer(...)

orders
  ord-201 -> Order(...)
  ord-202 -> Order(...)

products
  prd-301 -> Product(...)
  prd-302 -> Product(...)
```

In this example, `customers`, `orders`, and `products` are keyspaces. `cus-101`, `ord-201`, and `prd-301` are keys within each region. Two objects can use the same ID string if they reside in two different keyspaces, because the full address of a data item includes both the keyspace and the key.

A keyspace provides a logical boundary:

- Groups entities of the same type or access purpose.
- Avoids ID collisions between independent data groups.
- Tells repositories and templates which data region to operate on.
- Establishes clear conventions when testing, observing, and maintaining the adapter.

A keyspace is a logical concept of Spring Data KeyValue. Do not assume it equates to a table in a relational database, a collection in a specific product, or a physical file. How a keyspace is represented depends on the adapter.

## 2. Declaring an Explicit Name with `@KeySpace`

Place `@KeySpace` on the entity class and pass the keyspace name you want to use:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;
    private String email;

    protected Customer() {
    }

    public Customer(String id, String name, String email) {
        this.id = id;
        this.name = name;
        this.email = email;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public String getEmail() {
        return email;
    }
}
```

`@KeySpace("customers")` specifies the keyspace name as `customers`. `@Id` marks the `id` property used to identify each customer in that region. The two annotations serve different roles: `@KeySpace` selects the storage region, while `@Id` selects the data item within the region.

Another entity can declare its own keyspace:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;

    // Constructor, getters, and domain behavior.
}
```

In that case, `Customer("101", ...)` and `Order("101", ...)` do not collide in address because they reside in two different keyspaces: `(customers, 101)` and `(orders, 101)`.

## 3. Why Name Explicitly?

If no keyspace name is declared, Spring Data KeyValue uses the keyspace resolution mechanism based on metadata and the configured `KeySpaceResolver`. The default resolution typically ties the keyspace to the entity type. This is convenient when getting started, but can make the data region name dependent on the class name or mapping configuration.

Declaring explicitly with `@KeySpace` offers several benefits:

**Stability when renaming classes.** If you rename `Customer` to `AccountHolder` while keeping `@KeySpace("customers")`, the logical keyspace name does not need to change with the class name.

**Readability when inspecting the model.** Readers can identify the storage region directly at the entity declaration without tracing through a resolver.

**Consistent conventions across modules.** Modules can share keyspace naming conventions aligned with the business domain, reducing the risk of inconsistent names.

**Reduced confusion when configuring adapters.** When testing or inspecting the store, the keyspace name reflects the data's purpose rather than package or class naming details.

Explicit naming does not by itself add durability, indexes, transactions, or physical partitioning. It only defines the logical namespace used when Spring Data operates on the entity.

## 4. Keyspace Naming Conventions

A keyspace name should be short, stable, and convey the meaning of the data. A practical convention can use lowercase letters, digits, and hyphens:

| Suggested Name | Meaning |
|---|---|
| `customers` | Customer records |
| `orders` | Orders |
| `catalog-products` | Products in the catalog |
| `shopping-carts` | Shopping carts |
| `payment-attempts` | Payment attempts |

When choosing a name, keep in mind:

1. **Use business-domain nouns.** `orders` is clearer than a generic name like `data` or `objects`.
2. **Keep conventions consistent.** If you use plural form for one group, apply the same rule to other groups.
3. **Avoid environment-dependent names.** Do not use names like `orders-dev` or `orders-prod` in the entity if environments are managed by backend configuration.
4. **Avoid embedding versions in names unnecessarily.** Schema versions are typically managed via metadata or migration processes; create a new keyspace only when a separate data region is required.
5. **Check adapter limits.** A backend may restrict characters, length, or name normalization. Choosing a conservative character set makes switching between adapters easier.

Example:

```java
@KeySpace("catalog-products")
public class Product {
    @Id
    private String id;

    private String sku;
    private String displayName;
}
```

`catalog-products` represents the catalog products data group. This name can remain stable even if the Java class is renamed or moved to another package.

## 5. Using Keyspaces with Repositories

A repository uses entity metadata to determine the type of data to operate on:

```java
import java.util.List;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {

    List<Customer> findByName(String name);
}
```

When calling the repository, the application works with the `Customer` entity; Spring Data uses the entity's mapping metadata to determine the `customers` keyspace and the `String` ID type:

```java
Customer customer = new Customer(
    "cus-101",
    "Nguyen An",
    "an@example.test"
);

customerRepository.save(customer);

Customer loaded = customerRepository.findById("cus-101")
    .orElseThrow();

List<Customer> matches = customerRepository.findByName("Nguyen An");
```

The repository does not need to receive the keyspace name on every call. The keyspace is inferred from the metadata of the entity type managed by the repository. The `findByName` method is a derived query; query capabilities and performance depend on the query engine and adapter in use.

## 6. Using Keyspaces with `KeyValueTemplate`

`KeyValueTemplate` is suitable when the application needs to operate directly on entities without declaring a repository for every type:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class CustomerStore {

    private final KeyValueTemplate template;

    public CustomerStore(KeyValueTemplate template) {
        this.template = template;
    }

    public void save(Customer customer) {
        template.insert(customer);
    }

    public Customer find(String id) {
        return template.findById(id, Customer.class);
    }

    public void update(Customer customer) {
        template.update(customer);
    }

    public void delete(String id) {
        template.delete(id, Customer.class);
    }
}
```

These operations accept an entity or an entity type as input. Through metadata, the template can determine the corresponding keyspace and ID. Therefore, when `@KeySpace` changes, template operations based on that entity also move to the new namespace.

The examples above assume `KeyValueTemplate` has been configured with an appropriate adapter and mapping context. Bean names and how the template and adapter are initialized depend on the application configuration.

## 7. Multiple Entities Sharing One Keyspace

You can assign the same keyspace name to multiple entities if they are designed to share a namespace:

```java
@KeySpace("catalog-items")
public class Book {
    @Id
    private String id;
    private String title;
}
```

```java
@KeySpace("catalog-items")
public class Device {
    @Id
    private String id;
    private String manufacturer;
}
```

When sharing a keyspace, IDs must be unique across the entire `catalog-items` region. For example, a `Book` with ID `item-101` and a `Device` with ID `item-101` will share the same logical address `(catalog-items, item-101)`. A write operation may overwrite the previous entry or cause unintended behavior depending on the adapter.

If the data types do not need to share a namespace, choose separate keyspace names such as `books` and `devices`. Having separate repositories per type does not automatically create separate keyspaces; the `@KeySpace` name is what defines the logical namespace.

When sharing a keyspace among multiple types, also verify how the adapter preserves runtime types, how the query engine filters results, and how the repository converts values on read. Do not assume that a repository for `Book` automatically filters out all values belonging to `Device` on every adapter.

## 8. Renaming Keyspaces and Data Compatibility

The keyspace name is part of the data address. Suppose an entity initially uses:

```java
@KeySpace("customers")
public class Customer {
    @Id
    private String id;
}
```

Later it is changed to:

```java
@KeySpace("client-profiles")
public class Customer {
    @Id
    private String id;
}
```

Read and write operations through the new metadata will use the `client-profiles` keyspace. Old data still residing in `customers` is not automatically moved to the new name. With a persistent storage adapter, the application may fail to find old data even though the ID remains unchanged.

Before renaming a keyspace in an environment with existing data, create a migration plan:

1. Identify the adapter in use and how to list or read all data in the old keyspace.
2. Back up data if the backend supports it and define the cutover window.
3. Read each item from the old namespace and write it to the new namespace, preserving IDs and required properties.
4. Verify item counts, contents, and readability using the new application version.
5. Switch read/write traffic to the new keyspace; only clean up the old region once confirmed that no consumers still need it.

With an in-memory-only Map adapter, restarting the process typically loses data so migration may be unnecessary for temporary data. However, if the application preloads initial data or has its own snapshot mechanism, you still need to update the seed source and corresponding recovery steps.

## 9. Keyspaces Are Not Security Boundaries

Keyspace names help organize data, but they do not by themselves provide access control. Placing sensitive data in a separate keyspace does not mean other users cannot access that data. Access permissions must be enforced at the application layer, adapter, or a backend with security support.

Similarly, do not use static `@KeySpace` to create dynamic namespaces per user or tenant. Annotations describe entity metadata and typically have fixed values in source code. For multi-tenant applications, design an explicit tenant partitioning mechanism, such as including the tenant ID in the key under a consistent rule or using a store/adapter that supports tenant namespaces. Ensure authorization checks on every operation to prevent cross-tenant access.

## 10. Relationship Between Keyspace and the Map Adapter

With the Map adapter, a keyspace is typically represented as a Map holding key-value pairs. You can visualize it as:

```text
MapKeyValueAdapter
  ├── customers -> Map<String, Customer>
  ├── orders    -> Map<String, Order>
  └── products  -> Map<String, Product>
```

This is a logical view of how data is partitioned; the exact internal structure depends on the adapter implementation. In a JVM-stored Map configuration:

- Entries in the Map live for the lifecycle of the store and the process.
- Data is typically lost when the process stops or restarts.
- Each application instance has its own Map unless another sharing mechanism exists.
- `ConcurrentHashMap` supports concurrent access at the Map structure level, but does not automatically guarantee atomic transactions for multi-key business operation sequences.

Clear keyspace naming helps in understanding and testing the data structure, but does not change the durability limits of the Map adapter. If data needs to persist long-term or be shared across multiple instances, choose a backend with appropriate guarantees.

## 11. Testing Keyspace Mapping

An integration test should verify that an entity is saved and read back through the declared keyspace. Example with a repository:

```java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;

@SpringBootTest
class CustomerRepositoryTest {

    @Autowired
    CustomerRepository repository;

    @Test
    void savesAndLoadsCustomerById() {
        Customer customer = new Customer(
            "cus-test-1", "Test User", "test@example.test"
        );

        repository.save(customer);

        assertThat(repository.findById("cus-test-1"))
            .contains(customer);
    }
}
```

This is an illustrative example; the test requires appropriate Spring and Map repository configuration. If the store is shared across tests, clean up data or use distinct IDs to avoid run-order dependencies.

Consider adding test cases for:

1. Saving two entities in two different keyspaces with the same ID and confirming they do not overwrite each other.
2. Saving two entities in the same keyspace with the same ID to verify the adapter's conflict behavior; the application should prevent violations.
3. Testing `findById`, `update`, and `delete` operations using the right entity type and keyspace.
4. If renaming a keyspace, testing the migration procedure or explicitly verifying how old data is handled.
5. Running tests against the real adapter that will be used in the deployment environment, as the Map adapter does not represent all characteristics of other backends.

## 12. Common Pitfalls

**Confusing `@KeySpace` with `@Id`.** `@KeySpace` selects the data region; `@Id` identifies the data item within the region. An entity typically needs both concepts for a clear storage address.

**Renaming a class and accidentally changing the namespace.** When relying on the default resolver, the class name can affect the keyspace. Use `@KeySpace` explicitly when you want to keep the namespace stable across refactorings.

**Sharing a keyspace when IDs are only unique per class.** When two entities share a keyspace, IDs must be unique across the entire region to avoid collisions.

**Assuming a keyspace is a physical table or collection.** It is a logical namespace; the adapter decides the actual representation.

**Changing the annotation value without migrating data.** A new keyspace creates a different logical address. Old data does not move automatically.

**Treating a keyspace as an authorization mechanism.** Namespace names do not replace authentication, authorization, or tenant isolation.

## 13. Checklist Before Finalizing Keyspace Names

- The keyspace name accurately describes the data group and follows shared conventions.
- The entity is annotated with `@KeySpace` explicitly when a stable namespace is required.
- The `@Id` property has a type matching the repository and produces stable ID values.
- If multiple entities share a keyspace, ID uniqueness rules are enforced across the entire region.
- The adapter supports the chosen keyspace name and desired query behavior.
- Keyspace name changes have a migration plan if data must be retained.
- Access permissions and tenant partitioning are controlled independently of keyspace names.
- Tests verify that repository/template operations target the correct data region.

Explicitly naming keyspaces with `@KeySpace` helps Spring Data KeyValue map entities to meaningful and stable namespaces. Combining clear keyspace names with appropriate IDs makes repositories easier to understand and storage model changes easier to evaluate.
