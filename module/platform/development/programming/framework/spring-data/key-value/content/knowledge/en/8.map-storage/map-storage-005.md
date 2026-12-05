# Distinguishing Between the Outer Map and Per-Keyspace Data Maps

Spring Data KeyValue's Map adapter organizes data in a nested Map model. The outer Map is used to locate a data region by keyspace name; each value in the outer Map is an inner Map where ID and object pairs are stored. Distinguishing between these two Map layers helps you understand how entities are located, why two keyspaces can share the same ID, and what the limitations of an in-memory data store are.

In Spring Data KeyValue, an entity is mapped to a keyspace and an ID. `@KeySpace` identifies the keyspace name, while `@Id` identifies the entity's key within that keyspace. `MapKeyValueAdapter` uses the Map structure to carry out storage operations. `KeyValueTemplate` and repositories operate at the entity level, while the adapter handles the underlying Map structure.

## 1. Two Map Layers with Two Distinct Roles

The data structure of the Map adapter can be represented by the following general type:

```java
Map<Object, Map<Object, Object>> store;
```

This is a conceptual model for explaining how data is partitioned. It consists of two levels:

- **Outer Map (`store`)**: maps a keyspace name to the Map containing that keyspace's data.
- **Inner Map**: maps an entity's ID to its corresponding value.

For example, an application with two keyspaces `customers` and `orders`:

```text
Outer Map: store
│
├── "customers" ──> Inner Map of customers
│                   ├── "cus-101" -> Customer(...)
│                   └── "cus-102" -> Customer(...)
│
└── "orders" ─────> Inner Map of orders
                    ├── "ord-201" -> Order(...)
                    └── "ord-202" -> Order(...)
```

The outer Map does not directly store individual `Customer` or `Order` instances. It serves as an index to locate the right inner Map. The inner Map is where a keyspace's data items actually live: the inner Map's key is the ID, and its value is the object or data representation received by the adapter.

## 2. The Outer Map: Partitioning by Keyspace

Each key in the outer Map represents a keyspace. For example:

```java
Map<Object, Map<Object, Object>> store = new ConcurrentHashMap<>();

store.put("customers", new ConcurrentHashMap<>());
store.put("orders", new ConcurrentHashMap<>());
```

When operating on a `Customer` entity, the adapter determines the `customers` keyspace from mapping metadata, then looks up the corresponding inner Map in the outer Map. For `Order`, the adapter looks up the `orders` inner Map.

The keyspace name usually comes from entity metadata, such as `@KeySpace("customers")`, or from the default keyspace resolution mechanism if the entity does not specify an explicit name. Thus, the keyspace name is a critical part of the storage address.

The outer Map lets independent data regions coexist within a single adapter. Two different keyspaces can contain the same ID without address collisions:

```text
store["customers"]["101"] -> Customer(id="101")
store["orders"]["101"]    -> Order(id="101")
```

The two entries above reside in two different inner Maps. The full address is `(keyspace, id)`, not just the ID alone.

## 3. The Inner Map: Storing Entries by ID

Each inner Map is responsible for storing the data of a single keyspace. The inner Map's key is the ID obtained from the property marked with `@Id`; the value is the entity's content.

```java
Map<Object, Object> customers = new ConcurrentHashMap<>();

customers.put("cus-101", new Customer(
    "cus-101", "Nguyen An", "an@example.test"
));

customers.put("cus-102", new Customer(
    "cus-102", "Tran Mai", "mai@example.test"
));
```

Here, `customers` is the inner Map. It does not need to know about other keyspaces; it manages only the IDs within the `customers` region.

If a different value is written under the same ID in the same inner Map, the entry with that ID is replaced according to `Map.put` semantics. Therefore, IDs must be unique within a keyspace. If two entity types share the same keyspace, the ID uniqueness rule must be enforced across the entire keyspace, not just per class.

## 4. Mapping an Entity into the Two Map Layers

Example `Customer` entity:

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
}
```

The two annotations participate in two distinct lookup steps:

1. `@KeySpace("customers")` specifies which inner Map to access in the outer Map.
2. `@Id` on `id` specifies which key to read, write, or delete inside that inner Map.

For an `Order` entity:

```java
@KeySpace("orders")
public class Order {

    @Id
    private String id;

    private String customerId;
    private OrderStatus status;
}
```

The address of an entity can be described as follows:

| Entity | Keyspace (Outer Map) | ID (Inner Map) | Logical Address |
|---|---|---|---|
| Customer | `customers` | `cus-101` | `(customers, cus-101)` |
| Order | `orders` | `ord-201` | `(orders, ord-201)` |
| Product | `products` | `prd-301` | `(products, prd-301)` |

## 5. Flow of Saving an Entity

When an application saves a `Customer`, the logical steps proceed as follows:

1. The repository or `KeyValueTemplate` receives the entity.
2. Mapping metadata determines the entity's keyspace and reads the ID value.
3. The adapter looks up the keyspace's inner Map in the outer Map.
4. If the inner Map does not exist yet, the adapter creates or initializes the Map for the keyspace according to its implementation mechanism.
5. The adapter writes the value into the inner Map under the key equal to the ID.

The core part can be simulated in plain Java:

```java
Map<Object, Map<Object, Object>> store = new ConcurrentHashMap<>();

void put(String keyspace, Object id, Object value) {
    Map<Object, Object> entries = store.computeIfAbsent(
        keyspace,
        ignored -> new ConcurrentHashMap<>()
    );

    entries.put(id, value);
}
```

This snippet only illustrates the nested Map structure. In a Spring Data application, `MapKeyValueAdapter` performs this work and receives the keyspace and ID from the template/mapping layer; normally you do not write a `put` method like this yourself.

Example using a repository:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CustomerRepository
        extends KeyValueRepository<Customer, String> {
}
```

```java
Customer customer = new Customer(
    "cus-101", "Nguyen An", "an@example.test"
);

customerRepository.save(customer);
```

The repository works with `Customer`; the adapter is responsible for selecting the `customers` outer entry and the inner Map key `cus-101`.

## 6. Flows for Reading, Updating, and Deleting

All operations pass through both Map levels:

| Operation | Outer Map | Inner Map |
|---|---|---|
| Find by ID | Look up the keyspace's Map | Get value by ID |
| Save new | Look up or create the keyspace's Map | Put the ID–value pair |
| Update | Look up the keyspace's Map | Replace the value at the corresponding ID |
| Delete | Look up the keyspace's Map | Remove the entry with the corresponding ID |
| Count entries in keyspace | Look up the keyspace's Map | Get the entry count of the inner Map |
| List entries | Look up the keyspace's Map | Iterate values in the inner Map |

Example of finding a customer:

```java
Customer customer = customerRepository.findById("cus-101")
    .orElseThrow();
```

Structurally, the adapter looks up `store.get("customers")`, then looks up `entries.get("cus-101")`. The repository layer returns the result as the entity type requested by the application.

When deleting:

```java
customerRepository.deleteById("cus-101");
```

The adapter locates the `customers` inner Map and removes the entry with key `cus-101`. Whether an empty inner Map is retained or removed from the outer Map depends on the implementation; do not rely on a keyspace automatically disappearing after its last entry is deleted without checking the specific behavior.

## 7. Why Not Put All Entities into a Single Map?

If there were only a single Map holding all entities, the application would need a global key scheme to prevent ID collisions across data types. For example, a customer with ID `101` and an order also with ID `101` would compete for the same key.

Nested Maps solve that partitioning via keyspaces:

```text
Single flat Map:
  "101" -> Customer(...)
  "101" -> Order(...)       // same key, collision

Nested Map:
  "customers" -> { "101" -> Customer(...) }
  "orders"    -> { "101" -> Order(...) }
```

Because the two inner Maps are separate, they can use the same ID string. This organization also lets the adapter perform operations such as counting or listing within a single keyspace without mixing all entity types together.

However, if multiple entities intentionally share a keyspace, they also share the same inner Map. In that case, IDs must be unique across those entities, and the application must consider how to query, filter by type, and restore the right value types.

## 8. Map Type Used for the Store

The Map adapter can be configured with an appropriate Map type. In the default configuration, the Map implementation typically used is `ConcurrentHashMap`. When enabling Map repositories, you can specify `mapType`:

```java
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Configuration;
import org.springframework.data.map.repository.config.EnableMapRepositories;

@Configuration
@EnableMapRepositories(
    basePackages = "com.example.catalog.repository",
    mapType = ConcurrentHashMap.class
)
public class MapRepositoryConfiguration {
}
```

`mapType` lets you choose the Map implementation used by the adapter. You should pick a type compatible with how the adapter operates on the store. For instance, `ConcurrentHashMap` supports concurrent access at the Map structure level; a plain `HashMap` does not provide thread-safety guarantees when multiple threads read and write concurrently.

Do not look only at the name `ConcurrentHashMap` and conclude that every business operation is automatically thread-safe. An operation like reading an entity, changing multiple fields, and writing it back is a multi-step sequence; a thread-safe Map does not automatically turn this sequence into an atomic transaction.

## 9. Do the Outer Map and Inner Maps Have the Same Type?

Conceptually, the two Map layers have different roles, though the implementation may use the same Map class for both levels. For example, both the outer Map and the inner Maps can be `ConcurrentHashMap` instances.

```text
ConcurrentHashMap (outer)
  ├── "customers" -> ConcurrentHashMap (inner)
  ├── "orders"    -> ConcurrentHashMap (inner)
  └── "products"  -> ConcurrentHashMap (inner)
```

This does not mean they are a single Map. Each Map has its own set of keys and values:

- The outer Map has keyspace names as keys and other Maps as values.
- Each inner Map has IDs as keys and entity data as values.

When changing the Map type, inspect the documentation and implementation of the Spring Data KeyValue version in use to see how the adapter applies that type to the store and inner Maps. Do not assume an arbitrary `mapType` will have identical performance or concurrency characteristics at every level.

## 10. Data Lifecycle in the Map Adapter

The Map adapter stores data in the process's memory. The outer Map and inner Maps typically live for the lifetime of the adapter or the application context that created them.

Important implications:

- **Application startup:** a fresh store normally starts empty unless the application explicitly loads initial data.
- **During runtime:** saves and updates mutate the Maps in memory.
- **Process shutdown:** data in the Maps is not automatically written to disk.
- **Restart:** a fresh store does not automatically restore entries from the previous process.
- **Multiple instances:** each JVM normally has its own outer Map and inner Maps; data does not automatically synchronize across instances.

Therefore, the Map adapter is suited for demos, testing, caches, or temporary data that can be reconstructed. If data needs to persist long-term, be shared across instances, or recover after failures, choose an appropriate durable backend.

## 11. Concurrency and Consistency Limitations

Using `ConcurrentHashMap` enables concurrent support for operations on the Map structure according to that class's contract. However, you must distinguish three levels:

1. **Structural safety:** the Map can be accessed from multiple threads according to the implementation's guarantees.
2. **Single-operation atomicity:** a single Map call such as `put`, `get`, or `remove` has the concurrency properties defined by the implementation.
3. **Business atomicity:** multiple read–check–modify–write steps together forming a consistent unit. This does not come automatically just because the Map is concurrent.

For example, two requests that concurrently read an order, decrease its quantity, and write it back can suffer a lost update if there is no synchronization or version control at the application/adapter layer. The Map adapter should not be treated as a transaction manager merely because it uses `ConcurrentHashMap`.

Moreover, two different inner Maps can be manipulated independently at the structural level, yet a business operation updating both a customer and an order is still a multi-keyspace operation. Do not assume the adapter provides cross-keyspace transactions.

## 12. Querying and Cost as Data Volume Grows

The inner Map stores entries by ID. Direct lookup by ID can use the Map's key lookup operation. Queries on other properties, such as `findByEmail`, depend on the query engine and adapter; without additional indexes, searching may require scanning across many values.

Nested Maps partition data by keyspace, but do not automatically create indexes for every property. When a keyspace contains many entities, evaluate:

- The number of entries in the inner Map.
- The frequency of ID lookups versus property-based queries.
- The cost of scanning and filtering values.
- The heap capacity required to hold the outer Map, inner Maps, and entities.
- The frequency of updates, deletes, and keyspace creations.

The Map adapter is generally suitable for small-to-medium datasets, temporary data, or exercises aimed at observing key-value mechanics. For large datasets or diverse query requirements, evaluate a backend with better indexing and storage capabilities.

## 13. Testing the Keyspace Structure

Tests should verify that the same ID in two keyspaces does not overwrite one another, and that the same ID within one keyspace is handled according to the expected rules.

Example of a scenario to test:

```java
@Test
void sameIdCanExistInDifferentKeyspaces() {
    customerRepository.save(new Customer(
        "101", "Nguyen An", "an@example.test"
    ));

    orderRepository.save(new Order(
        "101", "101", OrderStatus.NEW
    ));

    assertThat(customerRepository.findById("101")).isPresent();
    assertThat(orderRepository.findById("101")).isPresent();
}
```

This is an illustrative example with two entities having separate keyspaces and two configured repositories. Actual tests need to set up an application context with the corresponding Map adapter.

You should also test:

1. Saving multiple entities in the same keyspace and confirming each ID reads back the right value.
2. Saving the same ID in two keyspaces and confirming the two entities are independent.
3. Saving the same ID twice in the same keyspace to make replacement behavior explicit; the application must decide whether updates are allowed or duplicate IDs must be rejected.
4. Deleting one entry and confirming other entries in the same inner Map remain intact.
5. Deleting an entry in one keyspace and confirming another keyspace's inner Map is unaffected.
6. Creating a fresh context to confirm that in-memory data is not treated as durable storage.

## 14. Common Misconceptions

**Assuming the outer Map directly contains all entities.** The outer Map only maps keyspaces to inner Maps. Entity entries live in the Map corresponding to their keyspace.

**Assuming each repository always gets its own Map.** Inner Maps are determined by keyspace. Two repositories sharing the same keyspace can operate on the same data region.

**Assuming IDs are unique across the entire adapter.** An ID only needs to be unique within a keyspace when data addresses are identified by the `(keyspace, ID)` pair. Two different keyspaces can share the same ID.

**Assuming an inner Map is a physical table.** An inner Map is an in-memory structure inside the adapter. It is not equivalent to a durable table or collection in another backend.

**Assuming `ConcurrentHashMap` provides transactions.** It supports concurrent access at the Map level, not automatic protection of business invariants across multiple operations.

**Assuming Map data survives a restart.** Without a separate snapshot or data-loading mechanism, Maps in the JVM are lost when the process terminates.

## 15. Checklist When Reading the Map Adapter Structure

- The outer Map is understood as a mapping `keyspace -> inner Map`.
- Each inner Map is understood as a mapping `ID -> value`.
- `@KeySpace` or a resolver determines the key used to access the outer Map.
- `@Id` determines the key inside the inner Map.
- Matching IDs in different keyspaces do not collide in logical address.
- Duplicate IDs within the same keyspace require explicit handling rules.
- The Map type is configured to match concurrent access requirements.
- Do not assume a thread-safe Map equates to atomic business transactions.
- Do not treat an in-JVM Map as durable storage or shared across instances.

When you properly distinguish between the outer Map and per-keyspace data Maps, you can trace any operation from the entity down to the exact storage region: metadata identifies the keyspace, the ID identifies the entry in the inner Map, and the Map adapter executes the operation on the corresponding storage structure.
