# Choosing an ID Type and Keeping Consistency Between Entity and Repository

In the **SPRING_DATA_KEY_VALUE** module, each entity is stored via a keyspace and retrieved by its identifier. The `@Id` field determines the key value for an object; the ID type in the repository declaration tells Spring Data the identifier type accepted by operations such as `findById`, `existsById`, and `deleteById`.

Therefore, choosing an ID should be decided simultaneously on both the entity and the repository. An appropriate ID type must represent a stable identifier, avoid collisions within the storage scope, and be compatible with the adapter in use. When switching adapters or scaling the application across multiple instances, ID generation and ID conversion also need to be considered.

## 1. What Role Does an ID Play in Spring Data KeyValue?

Spring Data KeyValue maps an entity to a keyspace. You can think of a record as a **keyspace + ID** pair:

```text
KeyValue store
└── keyspace "customers"
    ├── "cus-1001" -> Customer
    └── "cus-1002" -> Customer
```

In this example, `customers` identifies the data group, while `cus-1001` is the key of a `Customer` within that group. The ID must distinguish entities within the same keyspace. Two different keyspaces can share the same ID value because they belong to different data scopes.

Spring Data identifies the identifier property through Spring Data's `@Id` annotation:

```java
import org.springframework.data.annotation.Id;

public class Customer {

    @Id
    private String id;

    private String name;
}
```

`@Id` marks the property as the entity's identifier. This is a Spring Data annotation, not a database-specific `@Id` annotation. When using Spring Data KeyValue, the mapping context and adapter rely on entity metadata to perform ID-based operations.

The repository declares the ID type in its second generic type parameter:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

Here, `Customer` is the entity type and `String` is the ID type. Both declarations must be consistent: the `Customer.id` field is `String`, and the repository also uses `String`.

## 2. Common ID Types

There is no single ID type that fits every application. Choose based on the source of the identifier, integration requirements, and the adapter.

| ID Type | When It Fits | What to Watch Out For |
|---|---|---|
| `String` | Business codes, IDs from external systems, or UUIDs represented as strings | Easy to read and exchange; requires format normalization and collision avoidance |
| `UUID` | Wanting to generate unique identifiers on the application side without a centralized counter | Verify the adapter and backend conversion mechanism when storing or querying |
| `Long` | Systems needing sequential numeric IDs or compatibility with an existing data source | Requires a safe number allocator; the Map adapter does not automatically provide a database sequence |
| `Integer` | Small datasets with a controlled identifier domain | Finite value range; must manage the risk of exhaustion and ID collisions |
| Custom value type | Models with complex domain identifiers | Must ensure mapping, conversion, equality comparison, and adapter support |

### Using String

`String` is a flexible choice when IDs come from another system, business codes, or UUIDs converted to strings. It is also convenient for displaying, logging, or passing IDs across APIs.

```java
@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String name;

    protected Customer() {
    }

    public Customer(String id, String name) {
        this.id = id;
        this.name = name;
    }

    public String getId() {
        return id;
    }
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

If you want to generate a UUID-style ID while keeping the repository type as `String`, you can generate the string before saving:

```java
String customerId = UUID.randomUUID().toString();
Customer customer = new Customer(customerId, "Lan");

customerRepository.save(customer);
Customer loaded = customerRepository.findById(customerId)
        .orElseThrow();
```

In this example, the data type remains `String` throughout: the entity property, the ID variable, and the repository generic parameter all share the same type.

### Using UUID

If you want to keep the `UUID` type in the Java model, declare `UUID` in both the entity and the repository:

```java
@KeySpace("orders")
public class Order {

    @Id
    private UUID id;

    private String description;

    protected Order() {
    }

    public Order(String description) {
        this.id = UUID.randomUUID();
        this.description = description;
    }

    public UUID getId() {
        return id;
    }
}

public interface OrderRepository
        extends KeyValueRepository<Order, UUID> {
}
```

The application generates the UUID before calling `save`, so the ID is already present when the entity is passed to the repository. This approach avoids depending on a centralized sequence generator. However, when changing adapters, you must verify whether the backend can store and query `UUID` properly or needs a converter to a string or another type.

### Using Long or Integer

Numeric IDs fit when the system already has a numbering rule or needs compatibility with a data source that uses numeric keys.

```java
@KeySpace("inventory-items")
public class InventoryItem {

    @Id
    private Long id;

    private String sku;

    protected InventoryItem() {
    }

    public InventoryItem(Long id, String sku) {
        this.id = id;
        this.sku = sku;
    }
}

public interface InventoryItemRepository
        extends KeyValueRepository<InventoryItem, Long> {
}
```

This example assumes the application already receives the ID from a numbering source. With the Map adapter, do not assume that declaring `Long` will automatically generate incremental values like an identity column or sequence in a relational database. If you use an in-process counter, you must handle initialization, concurrency, and collision risks when running multiple instances. With multiple instances, the ID allocator must use a proper coordination mechanism or choose `UUID` instead.

For numeric IDs that may not yet be assigned, wrapper types `Long` or `Integer` usually express the unassigned state more clearly than primitive `long` or `int`, which always default to `0`.

## 3. Keeping the ID Type Consistent Between Entity and Repository

The basic rule is that the type of the `@Id` property must match the ID type declared on the repository:

| Property in Entity | Repository | Assessment |
|---|---|---|
| `String id` | `KeyValueRepository<Customer, String>` | Consistent |
| `UUID id` | `KeyValueRepository<Order, UUID>` | Consistent |
| `Long id` | `KeyValueRepository<InventoryItem, Long>` | Consistent |
| `String id` | `KeyValueRepository<Customer, Long>` | Inconsistent |
| `UUID id` | `KeyValueRepository<Order, String>` | Inconsistent without an explicit conversion design |

When ID types do not match, repository calls may fail to compile or force callers into ad-hoc conversions. Even if an adapter can convert certain types, you should not rely on implicit conversions that are not specified in the model.

Common operations accept the ID type from the repository's generic parameter:

```java
String id = "cus-1001";

customerRepository.findById(id);
customerRepository.existsById(id);
customerRepository.deleteById(id);
```

When the repository is declared with `String`, use `String` consistently across services, controllers, DTOs, and exchange messages. If an API receives an ID from a URL, convert and validate the data at the application boundary before calling the repository.

## 4. Choosing a Stable ID That Does Not Change After Saving

An ID is the identifier of a record, so it must remain stable throughout the entity's lifecycle. If you change the ID of an already saved entity, a subsequent save may create a new key while the old record remains under the previous key. Exact behavior depends on the adapter and repository operation, so do not use modifying the ID as a way to rename a record.

If a business identifier needs to change, keep the storage ID stable and update the business property separately. For example, `customerId` can be an immutable UUID while the email or display name is allowed to change.

Avoid the following ways of generating IDs:

- Using the entity's `hashCode()` as the ID. A hash code is not a unique identifier and can change when properties change.
- Using the raw current timestamp, because multiple operations can occur within the same time unit or clocks across machines may not be synchronized.
- Using mutable emails or names as IDs if the domain does not guarantee they are immutable and unique.
- Using locally incrementing numbers across multiple instances without a coordinated allocator.

A good ID should be generated according to a clear rule, independent of editable properties, and unchanged when the entity is updated.

## 5. Distinguishing Storage IDs from Business Codes

Business codes help humans and business systems identify an object. Storage IDs help the adapter locate the entity. The two values can be identical if the business code is genuinely immutable and unique, but they do not have to be the same.

For example, a product can have an internal UUID as its ID and an SKU managed by the business team:

```java
@KeySpace("products")
public class Product {

    @Id
    private UUID id;

    private String sku;
    private String name;
}

public interface ProductRepository
        extends KeyValueRepository<Product, UUID> {
}
```

Here, the repository looks up records by UUID. The SKU is a business property and can be used in property-based queries if the adapter supports the corresponding query. Do not assume that marking `sku` with `@Id` automatically enforces a uniqueness constraint like a database unique index.

If you choose SKU as the ID, the application must enforce normalization rules and SKU uniqueness within the keyspace. For example, you must decide whether case sensitivity applies, whether whitespace is trimmed, and what happens when an SKU changes.

## 6. ID Uniqueness Scope and Keyspaces

In the key-value model, an ID is interpreted within the entity's keyspace. For example, the two groups `customers` and `orders` can both contain the string `1001` without conflict because they are two separate keyspaces:

```text
KeyValue store
├── keyspace "customers"
│   └── "1001" -> Customer
└── keyspace "orders"
    └── "1001" -> Order
```

However, two `Customer` entities in the same `customers` keyspace cannot share an ID if they need to be stored as two independent records. Saving another entity with the same keyspace and ID pair may overwrite or replace the existing record depending on the adapter.

If multi-tenant data shares a single keyspace, include the tenant in the identifier rule or choose a partitioning approach supported by the backend. For instance, a string ID might look like `tenant-42:customer-1001`. When concatenating into a string, define how delimiters are escaped and components are normalized so two different combinations cannot produce the same string.

ID scoping does not replace access control. Even if the ID contains the tenant, the application must still authenticate the current tenant and verify permissions before reading or modifying data.

## 7. Composite IDs and Custom Identifier Types

Some models require multi-part identifiers, such as a tenant code combined with a record code. Before using a custom ID type, check the adapter's mapping and conversion capabilities. Repository operations need to use the same ID type and the same equality rules (`equals`/`hashCode`) for consistent lookups.

For small applications, a normalized string can be a simple choice:

```java
String id = tenantId + ":" + customerNumber;
```

The snippet above is safe only if neither component can contain `:` or clear escaping rules are in place. If components can contain the delimiter, use a reversible encoding or an immutable ID type with a configured and tested converter.

Do not introduce a custom ID class into a repository assuming every adapter understands it. When switching adapters, verify how the backend represents keys, how external values are converted to Java types, and how keys are compared on read-back.

## 8. Generating IDs Before Saving and Checking Entity Lifecycle

With the Map adapter, the easiest approach to control is generating the ID on the application side before calling the repository. The following example uses UUID strings:

```java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("notes")
public class Note {

    @Id
    private String id;

    private String content;

    protected Note() {
    }

    public static Note create(String content) {
        Note note = new Note();
        note.id = UUID.randomUUID().toString();
        note.content = content;
        return note;
    }

    public String getId() {
        return id;
    }
}

public interface NoteRepository
        extends KeyValueRepository<Note, String> {
}
```

Usage:

```java
Note note = Note.create("Content to remember");
noteRepository.save(note);

String id = note.getId();
Note loaded = noteRepository.findById(id)
        .orElseThrow();

noteRepository.deleteById(id);
```

In this flow, the ID is created exactly once when creating the entity. When updating the content, keep the ID unchanged and save the entity again. When deleting, pass the exact ID type declared by the repository.

Do not assume the Map adapter automatically generates IDs like a database with sequences. If the application needs an automatic ID generation mechanism shared across multiple adapter types, design a dedicated ID generation service or strategy and test it against the actual backend.

## 9. Testing ID Consistency

A repository test should verify at least the following behaviors:

1. The entity is created with a non-null ID of the chosen type.
2. `save` stores the entity in the expected keyspace.
3. `findById` with the matching ID type retrieves the entity.
4. `existsById` returns the expected result before and after deletion.
5. Two different entities in the same keyspace do not share an ID.
6. Entities in different keyspaces can have the same ID value if the model allows it.
7. If IDs are generated from UUIDs or an allocator, test the ID generation rules under concurrent operations.

Simple repository test example:

```java
@Test
void savesAndFindsCustomerByStringId() {
    Customer customer = new Customer("cus-1001", "Lan");

    customerRepository.save(customer);

    Customer loaded = customerRepository.findById("cus-1001")
            .orElseThrow();

    assertEquals("cus-1001", loaded.getId());
    assertTrue(customerRepository.existsById("cus-1001"));
}
```

When using an adapter other than Map, re-run the tests against that backend. In particular, verify that IDs are converted identically on write and read, and that differently formatted values are not accidentally treated as two separate keys.

## 10. ID Selection Checklist

Before finalizing the entity and repository, answer the following questions:

| Question | Decision Needed |
|---|---|
| Who generates the ID? | The application, an external system, or a centralized numbering service |
| What is the Java type? | `String`, `UUID`, `Long`, `Integer`, or a supported value type |
| Do the entity and repository types match? | The same ID type in `@Id` and the repository's second generic parameter |
| Is the ID stable? | Does not change when business properties are updated |
| Where is the uniqueness scope? | Within a keyspace, tenant, or defined business scope |
| Does the adapter support it? | Check mapping, converters, and how the backend represents keys |
| Will multiple instances generate IDs concurrently? | Use a collision-free generation mechanism or a coordinated allocator |
| Is there a plan to change the ID type? | Define conversion, legacy data compatibility, and migration tests |

With Spring Data KeyValue, a solid ID choice keeps entities and repositories working consistently while reducing coupling to adapter details. Determine the ID type, generation rules, and uniqueness scope as soon as you design the entity; then keep those decisions consistent across repositories, services, and every backend the application uses.
