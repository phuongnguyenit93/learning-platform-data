# Keyspace-Based Map Structure Inside MapKeyValueAdapter

`MapKeyValueAdapter` is Spring Data KeyValue's storage adapter based on an in-memory Map structure. Data is organized into two levels: the outer Map partitions by **keyspace**, while the inner Map locates objects by **ID**. Each entry in the inner Map holds a domain object corresponding to the `(keyspace, id)` pair.

The logical structure can be visualized as follows:

```text
MapKeyValueAdapter
└── store: Map<String, Map<Object, Object>>
    ├── "products"
    │   ├── "P-100" -> Product(...)
    │   └── "P-200" -> Product(...)
    └── "customers"
        ├── "C-100" -> Customer(...)
        └── "C-200" -> Customer(...)
```

The outer Map uses the keyspace name as its key. The corresponding value is another Map, where the key is the ID and the value is the stored object. This organization allows two keyspaces to have the same ID without competing for the same slot, while helping the adapter perform read, write, existence check, and delete operations within the right data scope.

## 1. Role of MapKeyValueAdapter in Spring Data KeyValue

Spring Data KeyValue separates the data-manipulation API from the specific storage implementation. In an application using Map repositories, components typically collaborate along this flow:

```text
Application / Service
       |
       v
ProductRepository
       |
       v
KeyValueTemplate (KeyValueOperations)
       |
       v
MapKeyValueAdapter
       |
       v
Map by keyspace and ID
```

Each component has a distinct responsibility:

- **Entity/POJO** describes business data, identified with `@Id` and optionally declaring a keyspace with `@KeySpace`.
- **Repository** provides a domain-style API, such as `save`, `findById`, `findAll`, and `deleteById`.
- **`KeyValueTemplate`** provides the template-layer API and coordinates metadata and queries with the adapter.
- **`MapKeyValueAdapter`** implements the `KeyValueAdapter` contract by operating on an in-memory Map structure.
- **Map store** holds the actual entries as long as the storage area remains alive.

The repository does not need to know about the nested Map structure. It works through Spring Data KeyValue's abstraction. Consequently, the application can use the same entity model and repository API when switching to another adapter, provided the new adapter supports the required data types and operations.

In a Map repositories configuration, Spring Data can create the repository infrastructure and adapter via the `@EnableMapRepositories` configuration. When you need explicit control over adapter creation or want to use an application-provided Map store, you can configure the KeyValue layer separately according to the API of the version in use.

## 2. Two Map Levels: Keyspace and ID

The structure commonly used to illustrate the store is:

```java
Map<String, Map<Object, Object>> store;
```

The two levels have different meanings:

| Level | Key Type | Value | Role |
|---|---|---|---|
| Outer Map | `String` | Inner Map | Selects the keyspace |
| Inner Map | `Object` | Domain object | Selects the record by ID |

Example of a store with two keyspaces:

```java
store.get("products").get("P-100");
store.get("customers").get("C-100");
```

The first call looks up the product with ID `P-100` in the `products` keyspace. The second call looks up the customer with ID `C-100` in the `customers` keyspace.

The full address of a record is the `(keyspace, id)` pair. The ID alone is not sufficient to distinguish data if multiple keyspaces contain that same value.

```text
store
├── "products"
│   └── "42" -> Product(id="42")
└── "customers"
    └── "42" -> Customer(id="42")
```

The two entries above are independent because they reside in two different inner Maps. If both `Product` and `Customer` use the `records` keyspace and the same ID `42`, they will contend for the same entry. In the Map model, the key of the inner Map identifies a single slot; a Map cannot hold two independent values under the same key at the same time.

## 3. How the Outer Map Stores Keyspaces

A keyspace is the name of a logical data region. In the two-level model, the outer Map maps the keyspace name to the Map containing the records of that region.

For example:

```text
"products"  -> Map<ID, Product>
"customers" -> Map<ID, Customer>
"sessions"  -> Map<ID, Session>
```

When operating on a domain type, Spring Data obtains the keyspace from mapping metadata, such as the `@KeySpace` annotation, or from the configured keyspace resolution mechanism. The adapter receives the keyspace name during the storage operation and accesses the corresponding Map.

You should not confuse a keyspace with a Java class name. A keyspace can be named after the business domain and can differ from the class name. For example, a `CatalogItem` class can use the `products` keyspace. Explicit naming prevents renaming a class from inadvertently changing the data region if the application relies on a type-based default mechanism.

A keyspace is also not synonymous with a physical database, schema, or table. The Map adapter represents a keyspace as a nested Map; another adapter may map the same concept to a collection, namespace, prefix, or custom structure.

## 4. The Inner Map Stores IDs and Objects

The inner Map maps an ID to a domain object. For example, the `products` keyspace might contain:

```text
products
├── "P-100" -> Product(id="P-100", name="Mechanical keyboard")
├── "P-200" -> Product(id="P-200", name="Wireless mouse")
└── "P-300" -> Product(id="P-300", name="Monitor")
```

The ID key type is declared generically as `Object` so the adapter can work with different identifier types, such as `String`, `Long`, or `UUID`. In each repository, the ID type should be declared concretely and match the entity's `@Id` property:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

In this example, the ID of `Product` is `String`, so repository calls pass IDs of the same type:

```java
products.save(new Product("P-100", "KB-100", "Keyboard", "ACTIVE"));

Product product = products.findById("P-100").orElseThrow();
```

The Map uses the key-comparison rules of its specific implementation. For Maps based on `equals` and `hashCode`, two IDs are the same key when they are considered equal according to those rules. Using immutable ID types such as `String`, `UUID`, or numeric wrappers keeps lookups stable and predictable.

If you use a custom object as an ID, you must implement `equals` and `hashCode` consistently. Do not mutate the fields participating in these two methods after the object has been used as a Map key; otherwise, the Map may fail to find the entry in the bucket where it was previously stored.

## 5. Basic Operations Mapped to the Map

Conceptually, adapter operations correspond to standard Map operations. The following code illustrates the processing idea, not an exact copy of the source code or required API signatures of a specific Spring Data version:

```java
Map<String, Map<Object, Object>> store = new HashMap<>();

// Create or get the Map for the keyspace.
Map<Object, Object> products = store.computeIfAbsent(
        "products",
        key -> new HashMap<>()
);

// Write an object by ID.
products.put("P-100", product);

// Read by ID.
Object loaded = products.get("P-100");

// Check existence.
boolean exists = products.containsKey("P-100");

// Delete an object by ID.
products.remove("P-100");
```

These operations can be related to the adapter's responsibilities:

| Logical Operation | Meaning in the Map |
|---|---|
| Put/save | Get the keyspace's Map and place the value at the ID |
| Get/find by ID | Get the keyspace's Map and read the value at the ID |
| Contains/exists | Check whether the inner Map contains the ID key |
| Delete by ID | Remove the entry with the ID from the inner Map |
| Get all of keyspace | Retrieve the values in the keyspace's inner Map |
| Count keyspace | Count the number of entries in the inner Map |
| Clear store | Remove data from the storage area according to the scope of the provided API |

When writing a value to the same keyspace and same ID, the Map holds a single entry for that key. Under standard `put` semantics, the new value replaces the old value at the same slot. Therefore, if two threads write the same ID concurrently, the final outcome may depend on operation ordering. If business rules require rejecting duplicate IDs, the application needs checks and synchronization, or an adapter that supports conditional writes.

Deleting an ID affects only the Map of the specified keyspace. Deleting `P-100` in `products` has no reason to delete `P-100` in `customers`.

## 6. Keyspace Is Determined from Entity Metadata

An entity can declare its keyspace explicitly using `@KeySpace` and its ID using `@Id`:

```java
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
```

When the repository saves a `Product`, mapping metadata determines the `products` keyspace and extracts the ID from the `id` property. The final operation can be thought of as writing `Product` into the corresponding entry in the Map of the `products` keyspace.

If `@KeySpace` is not declared, Spring Data uses the keyspace resolution mechanism of the mapping context or configured resolver. The default keyspace name and customization behavior may depend on the version. For data that must remain stable over time, declare it explicitly or verify the actual resolver rather than relying on assumptions about the generated name.

## 7. Querying and Iterating Over Data in a Keyspace

The inner Map provides the collection of values in a keyspace. A repository or `KeyValueTemplate` can use this dataset for appropriate lookup operations. Example of a basic repository:

```java
public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Commonly used operations:

```java
products.findById("P-100");
products.findAll();
products.count();
products.existsById("P-100");
```

`findById` can look up directly by ID within the repository's keyspace scope. `findAll` returns the objects of the domain type in that keyspace. `count` counts the records within the repository's scope.

For queries on non-ID properties, the Map adapter is not equivalent to a database with arbitrary indexes. Depending on the query method and query engine, the system may have to inspect the objects in the keyspace to filter results. Therefore, query cost can grow with the number of entries. You should not assume that a finder method on `name` will have the same complexity as a direct Map key lookup.

Example illustrating filtering active products after retrieving the data:

```java
List<Product> activeProducts = StreamSupport.stream(
                products.findAll().spliterator(), false)
        .filter(product -> "ACTIVE".equals(product.getStatus()))
        .collect(Collectors.toList());
```

This snippet requires the imports `java.util.List`, `java.util.stream.StreamSupport`, and `java.util.stream.Collectors`; it clearly shows iterating over the value set and filtering on the application side. For large datasets, consider an adapter with indexing or better-suited querying capabilities instead of relying on an in-memory Map as a general-purpose data store.

## 8. Relationship Between Keyspace and ID Uniqueness Scope

Two different keyspaces can contain the same ID:

```text
products
└── "42" -> Product

customers
└── "42" -> Customer
```

However, if two objects share the same keyspace and the same ID, they point to the same storage slot:

```text
records
└── "42" -> one value at a time
```

This is important when designing multiple domain types. If `Product` and `Customer` are both mapped into `records`, the application must design collision-free IDs and compatible type-representation rules. A simpler approach is usually to use a separate keyspace for each independent dataset.

Keyspaces should not be treated as an authorization mechanism. Separating data into different Maps does not replace authentication, authorization, or tenant isolation. In a multi-tenant application, every operation must determine the tenant from an authenticated context and verify permissions before selecting the data scope.

## 9. Lifecycle of the Map Store

The Map store lives in the process's memory. If the application uses a Spring-managed singleton adapter, repositories using the same adapter can access the same Map region during the lifetime of that application context.

This has several implications:

- Data is retained while the application is alive and the Map region has not been cleared or replaced.
- Restarting the process typically loses data because the Map does not automatically persist to disk.
- Multiple processes or multiple application instances normally have separate stores and do not automatically share data.
- Data can grow with the number of entries and consume JVM heap.
- When the application context is destroyed, the memory owned by the context can be reclaimed if no other references remain.

The Map adapter is suitable for learning, prototyping, temporary data, and testing basic operations. If you need durable data persistence, crash recovery, or sharing across multiple instances, choose a storage system with appropriate durability and coordination capabilities.

## 10. Concurrency and Consistency

A Map is an in-memory data structure. Thread safety depends on the Map implementation used by the adapter or supplied by the application. A concurrent implementation can support individual operations from multiple threads, but that does not automatically turn a sequence of read, check, and write operations into an atomic transaction.

Example of a race condition:

```text
Thread A: checks that ID P-100 does not exist yet
Thread B: checks that ID P-100 does not exist yet
Thread A: writes Product A to P-100
Thread B: writes Product B to P-100
```

If both threads succeed, the later write can overwrite the earlier value in a standard Map. This result can violate business rules if IDs must be uniquely created.

When you need to guarantee no overwriting, choose one of the following approaches depending on the adapter:

- Use an insert-if-absent or compare-and-set operation if the adapter provides one.
- Synchronize creation operations by keyspace and ID within an appropriate scope.
- Use a data store with unique constraints and transactions if the business logic requires stronger guarantees.
- Avoid using the Map adapter as a shared concurrent data source across multiple instances.

Do not assume the adapter always uses `HashMap` or `ConcurrentHashMap`; check the actual version and configuration. If the constructor allows passing a custom Map, the responsibility for choosing a concurrency-appropriate structure also belongs to the application.

## 11. Object References and Data Mutation

The Map can store direct references to objects. In that case, if the application holds the same reference and mutates the object after saving, the content observed through the Map may change without a new `save` call. Exact behavior should be verified against the adapter and mapping version in use, but you should not assume the Map adapter automatically serializes or deep-copies every object.

Example illustrating the reference issue:

```java
Product product = new Product("P-100", "Keyboard");
products.save(product);

// If the adapter keeps the same object reference, this change may
// be observed on the next read without calling save again.
product.setName("Mechanical keyboard");
```

With a mutable model, define clear boundaries for where data is updated and avoid sharing references uncontrollably. You can use immutable objects, create copies, or allow mutations only through business-managed services.

The Map adapter does not automatically create historical snapshots for each update. If you need auditing, version history, or the ability to restore prior state, the application must add the corresponding mechanism or choose a store that supports those requirements.

## 12. Memory Management and Data Cleanup

Each entry in the Map consumes memory for the key, value, and internal management structures. As the number of records grows, heap usage increases as well. Because the Map does not automatically spill data to disk, a large dataset can cause memory pressure and increase garbage collection time.

Several ways to manage memory:

1. Store only necessary data in the Map adapter.
2. Delete entries when the data reaches the end of its business lifecycle.
3. Use a TTL or periodic cleanup mechanism at the application layer if data expires; the basic Map adapter should not be assumed to automatically expire entries.
4. Monitor entry counts and heap usage in the runtime environment.
5. Switch to an adapter with suitable storage and capacity management if the dataset exceeds process memory limits.

The scope of cleanup operations must be clear. Deleting one ID in one keyspace is different from clearing an entire keyspace or clearing the entire store. Use global clear operations only in well-defined contexts, such as initializing test data.

## 13. Configuring Map Repositories in an Application

A Spring Boot application can enable Map repositories with a configuration annotation:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@SpringBootApplication
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueApplication {

    public static void main(String[] args) {
        SpringApplication.run(KeyValueApplication.class, args);
    }
}
```

Repositories in the specified package will be detected by Spring Data. For example:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

With the entity:

```java
@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;

    protected Product() {
    }
}
```

Spring Data uses metadata to determine the keyspace and ID. The application calls the repository without directly manipulating the nested Maps. This is the benefit of the abstraction: business code does not have to manually manage `computeIfAbsent`, `put`, or `get` on individual Maps.

Specific package names, dependencies, and configurations may vary by Spring Data version. Use a dependency set compatible with your project's Spring Boot version and check the API of the installed version.

## 14. Testing the Keyspace and ID Structure

Repository tests should verify two important properties: the same ID in two different keyspaces can exist independently; the same keyspace and same ID represent a single storage slot.

Example with two repositories:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    products.save(new Product("42", "Keyboard"));
    customers.save(new Customer("42", "An"));

    assertThat(products.findById("42"))
            .get()
            .extracting(Product::getName)
            .isEqualTo("Keyboard");

    assertThat(customers.findById("42"))
            .get()
            .extracting(Customer::getName)
            .isEqualTo("An");
}
```

The example assumes `Product` and `Customer` have different keyspaces, both repositories are configured, and the test context uses the same Map repository infrastructure. Data should be cleaned up before each test if the context is reused.

Scenarios to test:

| Scenario | What to Verify |
|---|---|
| Same ID, different keyspace | Both entities are stored and read independently |
| Different ID, same keyspace | Both entries coexist |
| Same ID, same keyspace | Overwrite behavior matches the adapter and application policy |
| Delete one ID | Only the entry in the target keyspace is deleted |
| Empty keyspace | Listing and counting return appropriate results |
| Data after restart | Confirm the non-persistent limitation of the Map store |
| Concurrent writes | Confirm the application's conflict and synchronization policy |
| Mutable object after save | Confirm whether the adapter keeps a reference or makes a copy |

Do not just check the total count. Read back each keyspace and ID to catch cases where one domain type accidentally writes into another type's data region.

## 15. What Not to Assume About MapKeyValueAdapter

The Map adapter has a simple structure, yet differences exist across versions and configurations. Before relying on a specific behavior, inspect the API and implementation in use.

- Do not assume the default keyspace name if an entity does not declare `@KeySpace`.
- Do not assume the inner Map has a stable iteration order.
- Do not assume multi-step composite operations are atomic.
- Do not assume the Map store is shared across multiple processes.
- Do not assume data is serialized or deep-copied.
- Do not assume entries automatically expire by TTL.
- Do not assume the Map adapter provides transactions, durability, or backups.
- Do not assume property-based queries are indexed like in a database.

The Map adapter is an in-memory KeyValue implementation. Guarantees regarding storage, concurrency, and querying must be evaluated against the specific adapter rather than inferred solely from the repository API.

## 16. Self-Check Exercises

1. Why does `Map<String, Map<Object, Object>>` need two levels instead of just a single `Map<Object, Object>`?
2. If `products` and `customers` both have ID `42`, why do the two entries remain independent?
3. What happens if two entities with the same keyspace and same ID are written consecutively?
4. Why can a mutable ID object cause lookup failures when used as a Map key?
5. Why do property-based queries not necessarily perform like `findById`?
6. Does the Map adapter guarantee data survives a JVM restart? Explain.
7. Why does `ConcurrentMap` not automatically make an `exists`-then-`put` sequence an atomic operation?
8. When should you switch from the Map adapter to an adapter with persistent storage?

**Hint:** Trace an operation by identifying the outer Map, the inner Map, the key used at each level, and the affected entry. Tracing across both Map levels helps explain the exact scope of each operation.
