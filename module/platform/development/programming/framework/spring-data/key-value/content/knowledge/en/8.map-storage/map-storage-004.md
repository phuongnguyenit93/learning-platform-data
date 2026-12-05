# Initializing the Adapter with a Pre-Populated Map Structure

Spring Data KeyValue can use `MapKeyValueAdapter` to store entities in application memory. Instead of starting with an empty store, you can pass a Map structure that already contains initial data to the adapter. This approach is useful for setting up sample data, building a demo environment, preparing lookup data, or testing a business workflow without starting a separate storage server.

The key point is that the Map structure has two levels: the outer level maps a **keyspace** to an inner Map; the inner Map maps an **ID** to an entity. When initializing data, the keyspace name and ID in the Map must match the entity metadata. Once the adapter is created, `KeyValueTemplate` or a repository can read and modify data within that same Map region.

## 1. The Data Structure Used by the Map Adapter

Conceptually, the storage region has the following shape:

```text
store
└── products                  (keyspace)
    ├── p-100                 (ID) -> Product("p-100", "Keyboard", 890000)
    └── p-200                 (ID) -> Product("p-200", "Mouse", 350000)
```

In Java, the corresponding data type is `Map<String, Map<Object, Object>>`:

- The outer Map uses the keyspace name as the key.
- The inner Map holds the entities belonging to that keyspace.
- The key of the inner Map is the entity's ID.
- The value of the inner Map is the stored object.

For example, a flat Map of type `Map<String, Product>` cannot represent multiple keyspaces separately. The two-level structure allows the adapter to manage multiple entity types in the same storage area without mixing their keys.

## 2. Declaring the Entity and Explicit Keyspace

To give initial data a deterministic keyspace, you can annotate the entity with `@KeySpace`. At the same time, use `@Id` on the property acting as the key:

```java
package com.example.keyvalue.product;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private long price;

    protected Product() {
    }

    public Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public long getPrice() {
        return price;
    }
}
```

`@KeySpace("products")` sets the keyspace name for `Product`; `@Id` identifies the key within that keyspace. When no explicit keyspace is declared, Spring Data uses the keyspace resolution rule of the mapping context. In examples with pre-populated data, naming it explicitly helps the outer Map match the keyspace that the adapter will look up.

The keyspace name must be used consistently on both sides. If the initial Map stores data under `product` while the entity maps to `products`, lookups for `Product.class` will not find items in the prepared data region.

## 3. Creating the Map and Loading Initial Data

Create a mutable outer Map and inner Map. Use `ConcurrentHashMap` for both levels for safer behavior when multiple threads access them concurrently:

```java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public Map<String, Map<Object, Object>> initialStore() {
    Map<Object, Object> products = new ConcurrentHashMap<>();
    products.put("p-100", new Product("p-100", "Keyboard", 890000));
    products.put("p-200", new Product("p-200", "Mouse", 350000));

    Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
    store.put("products", products);

    return store;
}
```

Each `put` call in the inner Map uses the ID as the key and the entity as the value. The ID in the Map must match the `id` property value inside the entity. If the two values differ, the adapter may find the entry by the Map key while the entity carries a different ID, causing confusion during updates or deletes.

Multiple keyspaces can be added to the same outer Map. For example, if the application has `Customer` with keyspace `customers`, create a separate inner Map and place it into `store` under the `customers` key. Do not put `Customer` entities into the `products` Map merely because both entities share the same ID type.

## 4. Initializing MapKeyValueAdapter and KeyValueTemplate

`MapKeyValueAdapter` accepts the Map structure as its backing storage area. Then, create a `KeyValueTemplate` from the adapter to work with entities using Spring Data metadata:

```java
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.keyvalue.core.KeyValueTemplate;

Map<String, Map<Object, Object>> store = initialStore();

MapKeyValueAdapter adapter = new MapKeyValueAdapter(store);
KeyValueTemplate template = new KeyValueTemplate(adapter);
```

The initialization order matters:

1. Create the inner Maps and populate the initial entities.
2. Put each inner Map into the outer Map under the exact keyspace name.
3. Pass the outer Map to `MapKeyValueAdapter`.
4. Create `KeyValueTemplate` to perform operations by entity type and ID.

The adapter uses the passed-in Map as its storage area. Consequently, write operations through the template update the exact same data structure that was preloaded. Keep the Map in a scope that lives long enough for the application; do not recreate `initialStore()` on every request if modified data must persist within the same process.

## 5. Registering the Adapter and Template as Spring Beans

In a Spring Boot application, you can initialize the Map region once when the context is created and register the template as a bean:

```java
package com.example.keyvalue.config;

import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.keyvalue.core.KeyValueTemplate;
import org.springframework.data.map.MapKeyValueAdapter;
import org.springframework.data.map.repository.config.EnableMapRepositories;

import com.example.keyvalue.product.Product;

@Configuration
@EnableMapRepositories(basePackages = "com.example.keyvalue.product")
public class KeyValueConfig {

    @Bean
    public MapKeyValueAdapter mapKeyValueAdapter() {
        Map<Object, Object> products = new ConcurrentHashMap<>();
        products.put("p-100", new Product("p-100", "Keyboard", 890000));
        products.put("p-200", new Product("p-200", "Mouse", 350000));

        Map<String, Map<Object, Object>> store = new ConcurrentHashMap<>();
        store.put("products", products);

        return new MapKeyValueAdapter(store);
    }

    @Bean
    public KeyValueTemplate keyValueTemplate(MapKeyValueAdapter adapter) {
        return new KeyValueTemplate(adapter);
    }
}
```

Spring manages the lifecycle of both beans. Services that receive `KeyValueTemplate` via constructor injection will use the same adapter and the same initialized Map. `@EnableMapRepositories` discovers repositories in the specified package; repositories use the declared `keyValueTemplate` bean so they see the seeded data in the same Map adapter. Do not register a second default template alongside the pre-populated template, as repositories could end up operating on a different adapter and fail to see the initial data.

## 6. Reading Preloaded Data

After creating the template, read an entity by its ID and entity type:

```java
Product keyboard = template.findById("p-100", Product.class);
Product mouse = template.findById("p-200", Product.class);

System.out.println(keyboard.getName()); // Keyboard
System.out.println(mouse.getName());   // Mouse
```

The `Product.class` type argument helps Spring Data resolve the `products` keyspace. If the ID does not exist, `findById` returns `null`; the service layer should handle this case:

```java
Product product = template.findById("p-999", Product.class);
if (product == null) {
    System.out.println("Product not found");
}
```

You can read all entities in the keyspace:

```java
Iterable<Product> products = template.findAll(Product.class);
products.forEach(product -> System.out.println(product.getName()));
```

The initial result includes `Keyboard` and `Mouse`. Element order should not be treated as business order unless the application explicitly requests sorting.

## 7. Writing and Updating Data After Initialization

The initial Map is simply the state at the moment the adapter is created. The application can continue adding or updating entities via the template:

```java
Product monitor = new Product("p-300", "Monitor", 3200000);
template.insert(monitor);

Product existing = template.findById("p-100", Product.class);
existing.setPrice(920000);
template.update(existing);
```

`insert` expresses the intent to add a new entity; `update` expresses the intent to modify an existing entity. ID rules and duplicate-key behavior should be verified against the adapter. When you need `save` semantics based on whether an entity is new or existing, you can use a repository configured with the same template.

To remove an entry, use the delete operation with the ID and entity type:

```java
template.delete("p-200", Product.class);
```

After deletion, `findById("p-200", Product.class)` no longer returns the entity. These modifications affect the underlying Map used by the adapter within the current process.

## 8. Initial Data Must Be Consistent

When preparing initial data, check the following conditions:

| Condition | Why It Is Needed |
|---|---|
| Outer Map key matches keyspace | The template must look up the right data region |
| Inner Map key matches entity ID | Reads, updates, and deletes must identify the same object |
| IDs are non-null and unique within the keyspace | Avoids invalid entries or overwriting data |
| Inner Maps are mutable | The adapter needs to add, modify, and remove entries at runtime |
| Values have the expected entity type | Template/repository maps according to the requested type |
| A single Map instance is shared | Services must observe the same data state |

A common mistake is loading an entity with ID `p-100` under the key `100`. When calling `findById("p-100", Product.class)`, the adapter looks up key `p-100`, while the Map only has key `100`. The data is still in the Map, yet it cannot be accessed by the identifier the application expects.

Another mistake is using `Map.of(...)` or `Collections.unmodifiableMap(...)` for the storage region. These structures do not support mutation, whereas the adapter needs to update the Map on insert, update, or delete. Use an appropriate mutable Map, such as `ConcurrentHashMap`.

## 9. Idempotent Sample Data Loading

If initialization can run multiple times, decide clearly whether sample data should be replaced or only added if absent. Using `put` replaces any existing value under the same key:

```java
products.put("p-100", new Product("p-100", "Keyboard", 890000));
```

When the Map is a `ConcurrentHashMap`, you can use `putIfAbsent` if you only want to add data when the key does not exist yet:

```java
products.putIfAbsent(
        "p-100",
        new Product("p-100", "Keyboard", 890000)
);
```

Choose the approach that matches the seeding goal:

- Demo data must stay fixed after each initialization: replace with `put` for predictable results.
- Runtime-modified data must be preserved: use `putIfAbsent` so existing entries are not overwritten.
- Environment-dependent sample data: place data-creation logic in the corresponding configuration or profile instead of mixing it into request-handling flows.

Do not re-seed the entire Map on every request while expecting user-updated data to remain intact. Seeding is a storage-initialization step and should run during application configuration or a dedicated preparation step.

## 10. Limitations of the Map Adapter

The Map adapter is suitable for examples, experimentation, and temporary data within a single process. Keep the following limitations in mind:

- **Not durable:** data in the Map is lost when the process terminates unless the application adds its own mechanism to write out and reload from another source.
- **Not automatically shared across instances:** two application instances have two separate Maps unless they share an external storage mechanism.
- **Memory bounded by the process:** all entities reside on the heap, so dataset size must stay within application memory limits.
- **Concurrency depends on Map type:** `ConcurrentHashMap` supports concurrent Map-level operations; using `HashMap` or an immutable Map can cause errors when multiple threads write.
- **Lacks distributed store features:** there is no built-in replication, backup, durability, transactions, or query indexing like in a dedicated storage system.
- **Objects may be held by reference:** avoid sharing mutable entities across multiple places and modifying them directly outside repository/template flows, because those changes can affect objects currently sitting in the Map.

When you need data to survive restarts, be shared across multiple instances, or support large-scale queries, choose an adapter backed by a store that meets those requirements. The entity model and parts of the Spring Data API may still be reused, but configuration, querying, and consistency guarantees must be re-evaluated.

## 11. Self-Checking the Initial Map Structure

Before using the adapter in an application, verify step by step:

1. The outer Map has the `products` key.
2. The `products` inner Map contains keys `p-100` and `p-200`.
3. Each value is a `Product` whose ID property matches the inner Map key.
4. `Product` is mapped to the `products` keyspace.
5. `template.findById("p-100", Product.class)` retrieves Keyboard.
6. `template.findAll(Product.class)` returns the seeded entities.
7. After insert, update, or delete via the template, subsequent reads reflect the new state in the same adapter.
8. Restart the application and confirm that data in the Map is not guaranteed to survive without a reload step.

When the keyspace → ID → entity structure is initialized consistently, `MapKeyValueAdapter` can start with sample data as soon as the application creates its context. `KeyValueTemplate` then provides entity access based on Spring Data metadata, while the underlying Map maintains data state in the process's memory.
