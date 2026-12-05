# Keyspaces and Identifier Uniqueness Scope

In a key–value data store, a record is typically located by a key. However, when an application stores multiple types of objects, simply saying "the record with key `42`" is not enough to determine which record is meant. Which data group does key `42` belong to? Is it a product, a customer, or a session? Spring Data KeyValue addresses this logical partitioning with the concept of a **keyspace**.

When designing a model, think of a record's identifier as the pair **(keyspace, id)**. `id` identifies a record within the keyspace; the keyspace defines the scope in which `id` has meaning. Therefore, two objects can share the same `id` value if they belong to different keyspaces. Conversely, two objects in the same keyspace must have different identifiers if they need to exist independently.

## 1. What Is a Keyspace?

A keyspace is the name of a logical storage region containing records with the same semantics or type. You can picture the data store as consisting of multiple groups, each mapping an identifier to an object:

```text
KeyValue Store
├── products
│   ├── "42" -> Product(id="42", name="Keyboard")
│   └── "43" -> Product(id="43", name="Mouse")
└── customers
    ├── "42" -> Customer(id="42", name="An")
    └── "51" -> Customer(id="51", name="Binh")
```

In this example, `products` and `customers` are two keyspaces. Both can contain key `42`, because those two keys live in different scopes. When reading data, the application must specify both the keyspace and the identifier correctly.

A keyspace is a logical concept at the KeyValue layer. Depending on the adapter, it may be implemented as a nested map, a collection, a key-name prefix, or an equivalent storage structure. Do not assume that a keyspace is always a physical schema, database, or table. The adapter decides how to map this concept onto a specific storage system.

In Spring Data KeyValue, `KeyValueTemplate` and repositories work with the domain type's metadata to determine which data region to access. `KeyValueAdapter` handles operations at the storage layer. With a Map-based adapter, each keyspace can be envisioned as its own map, where keys are identifiers and values are the stored objects.

## 2. Within What Scope Is an Identifier Unique?

An identifier does not need to be unique across the entire KeyValue store. What matters is that it is unique within the keyspace to which the record belongs.

Suppose the system has two domain types:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
}

@KeySpace("customers")
public class Customer {

    @Id
    private String id;

    private String fullName;
}
```

`@Id` marks the property used as the object's identifier. `@KeySpace` declares the keyspace name for the domain type. The two classes can both have `id = "42"` without conflict because one object belongs to `products` and the other belongs to `customers`.

Identifier scope can be described by the following table:

| Keyspace | ID | Object | Meaning |
|---|---|---|---|
| `products` | `42` | `Product` | Product with code 42 |
| `customers` | `42` | `Customer` | Customer with code 42 |
| `products` | `43` | `Product` | Product with code 43 |

The first two rows are two distinct records. If another object is also written to `products` with ID `42`, it competes for the same identifier slot in that keyspace. The adapter and write operation determine how duplicate writes are handled, such as updating the existing value or rejecting the operation. Application design should ensure uniqueness before writing rather than relying on incidental adapter behavior.

This model has three practical consequences:

1. **Same ID, different keyspaces:** they can be two independent records.
2. **Different IDs, same keyspace:** they occupy two distinct record locations.
3. **Same ID, same keyspace:** they point to the same identifier slot; they cannot be treated as two independent records in the same scope.

Therefore, the statement "the ID must be unique" should be understood in full as "the ID must be unique within its corresponding keyspace".

## 3. Declaring a Keyspace in the Domain Model

Spring Data provides the `@KeySpace` annotation in the `org.springframework.data.keyvalue.annotation` package to associate a keyspace name with a domain type. The `@Id` annotation belongs to Spring Data's common mapping system, located in the `org.springframework.data.annotation` package.

Example of declaring two domain types:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-products")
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
```

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("crm-customers")
public class Customer {

    @Id
    private String id;

    private String fullName;

    protected Customer() {
    }

    public Customer(String id, String fullName) {
        this.id = id;
        this.fullName = fullName;
    }

    public String getId() {
        return id;
    }

    public String getFullName() {
        return fullName;
    }
}
```

Keyspace names should be stable and reflect their storage purpose. For example, `catalog-products` is easier to understand than a name tied to a UI screen or a variable name in code. When multiple teams share one store, you can add a bounded-context prefix such as `catalog-`, `crm-`, or `session-` to reduce naming collisions.

If a domain type does not declare `@KeySpace`, the keyspace is determined by the keyspace resolution mechanism of the mapping configuration in use. The default mechanism and customization options may depend on the Spring Data version and adapter configuration. When the keyspace is an important part of the data contract, declare it explicitly or check the configured `KeySpaceResolver`; do not assume the physical name the framework will generate.

`@KeySpace` binds a keyspace to a domain type. It does not automatically create a separate keyspace per object instance, nor does it turn an arbitrary property into a tenant scope. If partitioning by tenant or per record is needed, the application must design an appropriate identifier and partitioning strategy.

## 4. How Keyspaces Are Used in Repository Operations

A Spring Data KeyValue repository works with a specific domain type and identifier type. For example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

When a repository saves or looks up an object, the domain type's metadata helps Spring Data determine the keyspace; the `@Id` property provides the identifier. As a result, two repositories can handle the same ID string while still accessing two separate data regions:

```java
productRepository.save(new Product("42", "Keyboard"));
customerRepository.save(new Customer("42", "An"));

Product product = productRepository.findById("42").orElseThrow();
Customer customer = customerRepository.findById("42").orElseThrow();
```

The example assumes both repositories have been configured and wired into the application. Calling `findById("42")` on the product repository searches within the scope of `Product`; the corresponding call on the customer repository searches within the scope of `Customer`. The domain type and mapping metadata are part of the access context, not just the ID string alone.

This also explains why `findById(id)` should not be viewed as a global search across all data types. The method belongs to a specific repository, so its search scope is bound to the domain type that the repository manages.

## 5. Keyspaces in a Map-Based Adapter

A Map-based adapter makes it easy to observe the relationship between keyspace and ID. Conceptually, its internal structure can be pictured as:

```java
Map<String, Map<Object, Object>> store;
```

The outer map is looked up by keyspace name. The inner map is looked up by ID. This is an illustrative model of how data is organized; do not depend on the specific internal implementation structure of a particular adapter version.

```text
store
  ├── "catalog-products"
  │     ├── "42" -> Product
  │     └── "43" -> Product
  └── "crm-customers"
        └── "42" -> Customer
```

When accessing product `42`, the storage layer needs both `catalog-products` and `42`. If only the ID `42` is supplied without specifying a keyspace, the system lacks sufficient context to know whether to fetch a product or a customer.

The adapter is the component that implements the storage contract. Different adapters may organize keyspaces differently and have different rules for key comparison, overwriting, deletion, or durable storage. Therefore, keep business logic at the keyspace and ID level provided by mapping, while verifying the concrete behavior of the chosen adapter.

With an in-memory Map adapter, data typically exists only for the lifetime of the process or adapter instance. Keyspaces organize data into groups in memory; they do not automatically provide backup, multi-instance synchronization, or durability across application restarts.

## 6. Choosing an Appropriate Keyspace Scope

A good keyspace helps readers recognize the kind of data stored and bounds where an ID has meaning. When designing, you can apply the following principles:

- **Group by storage semantics:** products, customers, sessions, and background jobs should generally have separate keyspaces if they are independent record sets.
- **Choose stable names:** the keyspace name is part of how data is addressed. Avoid names tied to UI screens, display languages, or volatile implementation details.
- **Maintain consistent conventions:** standardize casing, separators, and prefixes across groups.
- **Choose stable IDs:** an ID should not change while a record exists. With a Map, keys are also affected by the `equals` and `hashCode` rules of the object used as the key; immutable ID types such as `String`, `UUID`, or numeric types are generally easier to control than mutable objects.
- **Define duplicate-write policies:** clearly decide whether writing a duplicate ID should update, reject, or follow specific adapter rules. Do not let two business flows accidentally write to the same slot.
- **Avoid using keyspaces as an access-control mechanism:** a keyspace name only organizes data. It does not replace authentication, authorization checks, or data isolation between customers.

There is no single optimal number of keyspaces for every application. When each independent domain type has its own keyspace, ID scoping is usually easy to reason about. If multiple domain types are intentionally stored in one shared keyspace, the application must ensure IDs do not collide and establish clear rules to distinguish types. This decision should stem from access patterns and data lifecycles, not merely from the number of Java classes.

## 7. Common Design Pitfalls

### Sharing One Keyspace for Unrelated Data Types

Suppose both `Product` and `Customer` are mapped to the `records` keyspace, and both have ID `42`. In that case, the two objects compete for the same slot. Depending on the adapter and write operation, one record may replace the other or make it inaccessible.

Separate keyspaces by data type, or design IDs with distinguishing prefixes if sharing a keyspace is intentional. For example, `product:42` and `customer:42` are two distinct IDs within the same keyspace.

### Assuming IDs Are Automatically System-Wide Unique

An ID issued by a sales system may collide with an ID issued by a CRM system. If two data sources write into the same keyspace, the application must establish a shared ID space or add a source namespace to the ID. Even if two independent systems both use UUIDs as IDs, that does not eliminate the need to specify a keyspace; it only lowers the probability of ID collisions.

### Renaming a Keyspace Without Migrating Data

Changing `products` to `catalog-products` changes the logical location that mapping uses to access records. Data previously written to the old keyspace does not automatically move to the new keyspace. If the application needs to rename a keyspace, plan to read the old data, write it to the new region, verify counts and contents, and only then switch read/write traffic.

### Using Keyspaces as Tenant Partitions Without Controlling Context

A fixed keyspace name on a domain class does not automatically change per logged-in user. In a multi-tenant application, you must decide whether the tenant goes into the keyspace, the ID, or another partitioning layer, and ensure every read, write, and delete operation obtains the tenant from an authenticated context. Never take an arbitrary tenant name from a request and concatenate it into a keyspace without checking permissions.

### Using Mutable IDs as Map Keys

If an object is used directly as a Map key and the fields participating in `equals`/`hashCode` change after saving, find or delete operations may no longer locate the element as expected. Using immutable IDs makes lookup behavior more reliable.

## 8. Changing Keyspaces and Migrating Data

The keyspace is part of a record's address. The logical address can be viewed as:

```text
address = (keyspace, id)
```

Changing either component can cause the application to access a different location. When renaming a keyspace or moving a domain type to a new keyspace, treat it as a data change that requires migration.

A controlled migration process typically includes these steps:

1. Identify the old keyspace, the new keyspace, and the rules for preserving IDs.
2. Read records from the old keyspace using the appropriate adapter or API.
3. Write records to the new keyspace, checking the policy when an ID already exists.
4. Reconcile counts, IDs, and important fields between both regions.
5. Switch read/write flows to the new keyspace after verification.
6. Delete the old data only after a rollback plan is in place and no application flows depend on it.

With an in-memory Map store, remember that data can be lost when the process stops. A migration procedure relying solely on data in RAM cannot replace a durable storage mechanism. If data must survive restarts, choose an adapter or storage system with appropriate durability guarantees.

## 9. Testing Identifier Scope

Tests should prove that the application locates records using the right keyspace and ID pair. With the Map adapter, you can write integration tests at the repository layer to verify key scenarios:

| Scenario | Expected result |
|---|---|
| Save `Product` ID `42`, save `Customer` ID `42` | Both repositories read back two independent objects correctly |
| Save two `Product`s with the same ID `42` | Duplicate-ID behavior matches the chosen policy and is explicitly tested |
| Look up a non-existent `Product` ID | Does not return a record from another keyspace merely because the ID matches |
| Rename a keyspace in mapping | Test detects that old data does not automatically appear in the new keyspace |
| Delete a record in one keyspace | Does not remove a record with the same ID in another keyspace |

The example below illustrates the repository test idea; how the adapter and repositories are initialized specifically depends on the application configuration:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    productRepository.save(new Product("42", "Keyboard"));
    customerRepository.save(new Customer("42", "An"));

    assertThat(productRepository.findById("42"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Keyboard");

    assertThat(customerRepository.findById("42"))
            .get()
            .extracting(Customer::getFullName)
            .isEqualTo("An");
}
```

In addition to repository tests, test mapping metadata or the resolver if the application customizes how keyspaces are determined. A test that only verifies `findById` returns the right object in a simple case may miss bugs when two domain types accidentally share a keyspace.

## 10. Distinguishing Keyspaces from Related Concepts

| Concept | Role | Relationship to keyspace |
|---|---|---|
| `@Id` | Marks the identifier property of an object | Provides the ID component inside the keyspace |
| `@KeySpace` | Declares the logical data region for a domain type | Determines the ID lookup scope |
| Repository | Provides a domain-type-specific operations API | Uses domain-type mapping to determine the data region |
| `KeyValueTemplate` | Provides template-level KeyValue operations API | Coordinates metadata and adapter to execute operations |
| `KeyValueAdapter` | Connects the KeyValue model to a concrete store | Implements storage and retrieval by keyspace and ID |
| Database/schema/table | Physical or logical structure of a specific DBMS | May be how an adapter maps a keyspace, but is not synonymous with keyspace |

This distinction helps avoid confusing an object's identifier with its storage location. `@Id` answers "which record in the current scope?", whereas keyspace answers "which scope is being accessed?".

## 11. Self-Check Exercises

1. Two classes `Order` and `Invoice` both have `@Id String id`. Under what condition can they both use ID `100` without conflict?
2. If two domain types are mapped to the same keyspace and share the same ID, why should the application not assume they are two independent records?
3. When renaming a keyspace, why is changing the annotation not enough to move already-stored data?
4. With the Map adapter, why is an immutable ID generally safer than a mutable object used as a key?
5. Can a keyspace replace multi-tenant data access-control checks? Explain.

**Hint:** Answer by identifying the `(keyspace, id)` pair for each record, then examine the adapter in use to understand how that pair is mapped into the underlying store.
