# Assigning IDs Before Saving and New-Entity Detection Rules

In the `SPRING_DATA_KEY_VALUE` module, we work with entities, keyspaces, `KeyValueTemplate`, and repositories for key-value data. Each entity is placed in a keyspace and accessed through an identifier key. The application needs to generate or receive an ID before saving, then keep that ID stable throughout the entity's lifecycle. The ID answers **which object** is being operated on; the new vs. existing state helps Spring Data decide **which branch to use when saving the entity**. The two concepts are related, though not identical.

Confusion often arises when the application assigns IDs manually, such as using UUIDs or business codes. A new entity may already carry a non-`null` ID, whereas Spring Data's default rule may treat it as an existing entity. This lesson explains how to assign IDs before saving, how Spring Data detects new entities, and how to express that state when the application manages IDs itself.

## 1. IDs Identify Entities Within a Keyspace

An entity needs a property marked with `@Id` so Spring Data recognizes the key:

```java
import org.springframework.data.annotation.Id;

public class Product {

    @Id
    private String id;

    private String name;
    private long price;
}
```

`id` is the identifier used to store and look up the entity in `Product`'s keyspace. `name` and `price` are descriptive properties; changing them does not change the product's identity. Within the same keyspace, two different entities should not share the same ID.

A keyspace defines the scope for keys. For example, ID `42` in the products keyspace and ID `42` in the customers keyspace can refer to two different entities. Therefore, an ID needs to be unique within its corresponding keyspace; not all entity types across the entire application have to share a single number range.

| Component | Role | Example |
|---|---|---|
| Entity | Object that is mapped and stored | `Product` |
| Keyspace | Scope holding entities of the same type | `products` |
| ID | Entity identifier within the keyspace | `prd-8f3a...` |
| Property | Data describing the entity | `name`, `price` |
| New/existing state | Helps the repository choose how to save | `isNew()` |

Do not use mutable properties such as product names as IDs if those names are not guaranteed to be unique and immutable. When an ID changes, the application may create a storage entry under the new key instead of updating the old entry; the data under the previous key may remain depending on how the adapter is implemented.

## 2. Assigning IDs Before Saving

For application-managed IDs, generate the ID before calling the repository. UUID is a common choice when you need to generate identifiers across multiple instances without consulting a centralized counter:

```java
import java.util.UUID;

String id = UUID.randomUUID().toString();
Product product = new Product(id, "Keyboard", 890000);
Product saved = productRepository.save(product);
```

Another approach is using a business code, such as `ORDER-2026-00042`, if the system has an allocation rule that prevents duplicates. Whether using a UUID or a business code, the ID should be generated once and kept unchanged when updating the entity.

Example of an entity with a constructor accepting the ID:

```java
import org.springframework.data.annotation.Id;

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

    public void setPrice(long price) {
        this.price = price;
    }
}
```

Passing the ID via the constructor makes it clear that an entity created for saving already has an identifier. You can encapsulate ID generation in a factory method so callers creating entities do not forget the ID assignment step:

```java
import java.util.UUID;

public static Product create(String name, long price) {
    String id = UUID.randomUUID().toString();
    return new Product(id, name, price);
}
```

Do not generate a new UUID on every update. If the ID changes on each `save` call, the application is asking to save a different identifier and may leave the old entity behind under the previous key. Keep the ID assigned at initial creation.

## 3. How Does Spring Data Detect a New Entity?

When calling `CrudRepository.save(entity)`, Spring Data needs to know whether the entity is new or already exists in order to choose the appropriate save operation. Spring Data Commons' state detection rules apply in the following order:

1. If the entity implements `Persistable`, Spring Data uses the result of `isNew()`.
2. If it does not implement `Persistable` and has a property annotated with `@Version`, the version value is used to determine newness. For reference types like `Long`, `null` denotes a new entity; for primitive numeric types, `0` is treated as new.
3. If there is neither `Persistable` nor a version property, Spring Data inspects the ID. A `null` ID denotes a new entity; a non-`null` ID is typically treated as an existing entity.

This creates an important distinction:

| Scenario | ID | State without `Persistable` or `@Version` |
|---|---|---|
| Entity without an assigned ID | `null` | New |
| Entity saved and read back | Has a value | Existing |
| New entity with an application-assigned UUID | Has a value | Treated as existing |

Therefore, if the application creates a new entity with a pre-assigned ID and calls `save`, the default ID-based strategy may classify that entity as existing. `save` will follow the update branch according to the state information the repository receives. Exact behavior when the key does not yet exist depends on the adapter; do not assume every adapter raises an error or handles it identically. What you must control is ensuring the entity state reflects the lifecycle the application expects.

## 4. Using Persistable When IDs Are Assigned Manually

Spring Data provides `Persistable<ID>` so an entity can declare its own new state via `isNew()`. This is useful when the ID is assigned before saving yet the entity is still a new object.

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.domain.Persistable;

public class Product implements Persistable<String> {

    @Id
    private String id;

    private String name;
    private long price;

    @Transient
    private boolean newEntity;

    protected Product() {
        // An entity mapped from the store is an existing entity.
        this.newEntity = false;
    }

    private Product(String id, String name, long price) {
        this.id = id;
        this.name = name;
        this.price = price;
        this.newEntity = true;
    }

    public static Product create(String id, String name, long price) {
        return new Product(id, name, price);
    }

    @Override
    public String getId() {
        return id;
    }

    @Override
    public boolean isNew() {
        return newEntity;
    }

    public void markPersisted() {
        this.newEntity = false;
    }

    public void setPrice(long price) {
        this.price = price;
    }
}
```

In this example:

- `Persistable<String>` tells Spring Data that the entity manages its own new state.
- `getId()` returns the value marked with `@Id`.
- `isNew()` returns `true` for objects newly created via the factory.
- Spring Data's `@Transient` marks `newEntity` as a temporary state flag, not a business property to be mapped.
- The no-arg constructor initializes the flag to `false`, fitting entities read back from the store.

After saving succeeds, the application switches the flag to the existing state:

```java
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Product create(String name, long price) {
        String id = UUID.randomUUID().toString();
        Product candidate = Product.create(id, name, price);

        Product saved = repository.save(candidate);
        saved.markPersisted();
        return saved;
    }

    public Product updatePrice(String id, long price) {
        Product product = repository.findById(id)
                .orElseThrow(() -> new IllegalArgumentException(
                        "Product not found: " + id
                ));

        product.setPrice(price);
        return repository.save(product);
    }
}
```

The service calls `markPersisted()` only after `save` returns successfully. If the save operation fails, the entity keeps its new state so the caller can handle the error. When reading an entity back from a store that reconstructs objects, the transient flag is not treated as persisted data; the constructor or entity instantiation mechanism must default the state to existing. With the Map adapter storing objects directly in memory, the flag belongs to the object instance sitting in the Map, so it must be switched to `false` after a successful save as shown above.

`Persistable` requires the application to manage the `isNew` flag's lifecycle properly. If the flag always stays `true`, the repository will continue treating the entity as new. Keep new entity creation behind a factory, mark it as persisted only after the operation succeeds, and ensure retrieved entities start in the existing state.

## 5. Using @Version When the Model Has Versioning

If the entity already has a version property compatible with the adapter, Spring Data can use the version to detect new entities. Example:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;

public class Product {

    @Id
    private String id;

    @Version
    private Long version;

    private String name;
}
```

With type `Long`, an initial version of `null` indicates a new entity under Spring Data's state-detection rules. With primitive numeric types, an initial value of `0` is treated as new. Upon a successful save, a store that supports versioning can update this value. `@Version` is also commonly used for optimistic locking, though concurrency control depends on the adapter. Do not add a version field solely to work around manually assigned IDs if the adapter in use does not support the version behavior the application expects.

If you do not need versioning or the adapter does not support it, `Persistable` is the explicit way for an entity to declare its new state. If the ID can remain empty until save and the application's ID generation mechanism fits, the default ID-based rule may suffice.

## 6. Assigning IDs When Using KeyValueTemplate

`KeyValueTemplate` provides direct operations on entities. When using the template, code can express intent explicitly via insert or update operations:

```java
import org.springframework.data.keyvalue.core.KeyValueTemplate;

public class ProductWriter {

    private final KeyValueTemplate template;

    public ProductWriter(KeyValueTemplate template) {
        this.template = template;
    }

    public Product insert(Product product) {
        return template.insert(product);
    }

    public Product update(Product product) {
        return template.update(product);
    }
}
```

The entity needs a valid ID before the operation so the adapter places the value under the right key in the keyspace. Unlike `repository.save`, when calling `insert` or `update` directly, application code has already chosen which operation to execute. Behavior when a key already exists or does not yet exist depends on the contract of the specific `KeyValueAdapter`; verify against the configured adapter.

With a repository, `save` combines new-entity detection with the adapter's save operation. With the template, the developer is responsible for choosing `insert` or `update` based on data state and business requirements. Regardless of which API is used, the ID must remain stable and bound to the right entity.

## 7. ID Design Rules

A good ID keeps data accessible reliably and reduces the risk of accidental overwrites:

1. **Unique within the keyspace:** do not assign the same ID to two different entities in the same keyspace.
2. **Stable:** do not change the ID during normal updates.
3. **Populated before saving:** if the application assigns IDs itself, generate the ID before calling `save` or `insert`.
4. **Independent of mutable data:** avoid using display names, statuses, or frequently edited properties as IDs.
5. **Has a collision strategy:** define how ID conflicts, retries, and idempotency of creation requests are handled.
6. **Suitable for multi-instance environments:** the allocation approach must minimize collision probability when multiple processes create data concurrently.

UUIDs are convenient when generating IDs across multiple instances. Business codes may be more readable, but require a safe allocation mechanism under concurrent requests. Sequential IDs are simple, yet typically require a centralized allocator or synchronization mechanism if multiple instances write concurrently.

Do not generate a fresh random ID when retrying a creation request that failed on the client side yet may have succeeded on the server. If each retry creates a new ID, the same request can create multiple entities. For workflows requiring idempotency, keep a stable request key and map it to the same entity creation result.

## 8. Common Mistakes

**Assigning an ID and assuming the entity is definitely new.** Under the default ID-based mechanism, a non-`null` ID usually causes the entity to be treated as existing. Use `Persistable` or an appropriate version strategy when you need to express the new state explicitly.

**Regenerating the ID on update.** A new ID causes the object to be identified under a different key. Load the entity by its old ID, modify properties, and keep the ID unchanged when saving.

**Leaving the `isNew` flag permanently `true`.** Even entities read from the store can be misclassified as new if the flag is not initialized properly. Use `@Transient`, initialize mapped entities as existing, and flip the flag after a successful save.

**Treating the state flag as business data.** The `isNew` flag only serves the repository's entity-detection mechanism. With the Map adapter storing objects directly in memory, the flag stays on the live instance and must be switched to `false` after a successful save.

**Using `@Version` without checking the adapter.** State detection and optimistic locking are related, but not every adapter supports the same version semantics. Verify the adapter's capabilities before relying on version for correctness.

**Assuming an ID is globally unique when it is only unique within a keyspace.** When multiple entity types can share a keyspace or an adapter uses custom partitioning, re-check the uniqueness scope against the actual configuration.

## 9. Pre-Save Checklist

When creating a new entity, check in this order:

1. Identify the keyspace where the entity will be stored.
2. Choose the ID allocation strategy: UUID, business code, or another ID mechanism.
3. Assign a stable ID to the `@Id`-annotated property.
4. Determine whether Spring Data will detect newness via `Persistable.isNew()`, `@Version`, or the ID.
5. If the ID is assigned manually and the entity is still new, implement `Persistable` state or an adapter-supported version strategy.
6. Call `repository.save()` or the appropriate `KeyValueTemplate` operation.
7. After saving succeeds, update the new/existing state if the entity manages `isNew` itself.
8. Verify reading back by the exact ID and confirm updates do not unexpectedly create new keys.

Assigning IDs before saving gives entities a clear identifier within the keyspace. Managing the new/existing state properly helps the repository pick the right save operation. Designing both parts together lets your application use self-assigned IDs while keeping the entity lifecycle consistent with Spring Data KeyValue.
