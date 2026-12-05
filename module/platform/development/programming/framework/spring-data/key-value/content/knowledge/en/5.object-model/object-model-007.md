# Type Inheritance and Organizing Objects Within the Same Keyspace

In Spring Data KeyValue, a keyspace is a logical region holding key-value pairs. Multiple Java classes can be organized within the same keyspace if the domain model and adapter are designed for that storage layout. When using inheritance, distinguish two decisions: the type relationship among Java classes and the storage location each class maps to. Inheritance does not automatically create separate keyspaces, and sharing a keyspace does not automatically create an inheritance relationship among classes.

This lesson uses a catalog containing multiple item types to illustrate sharing properties and behavior, assigning keyspaces, avoiding ID collisions, reading polymorphic data, and deciding when to prefer separate keyspaces or composition. Examples stay within Spring Data KeyValue using entities, `@KeySpace`, `@Id`, `KeyValueRepository`, and the in-memory storage adapter.

## 1. Distinguishing Data Type, Keyspace, and Key

An object is located in a key-value store by keyspace and key:

```text
(keyspace, key) -> value
```

Three concepts must be kept separate:

| Concept | Question Answered | Example |
|---|---|---|
| Java type | Which class does the object belong to? | `Book`, `Device` |
| Keyspace | Which logical region is the object stored in? | `catalog-items` |
| Key / ID | Which specific object is it within that region? | `book-101`, `device-205` |

Two classes, `Book` and `Device`, can both map to the `catalog-items` keyspace. In that case, the keyspace is the shared storage region, while the ID distinguishes individual items. If two objects in the same keyspace share an ID, they share the same storage address and may overwrite or collide with each other, depending on the adapter.

`@KeySpace` specifies the persistent entity's keyspace. `@Id` marks the property used as the identifier. These annotations do not express inheritance relationships; inheritance remains defined in Java with `extends`.

## 2. Using a Base Class to Share Properties

Suppose a system manages books and devices in a catalog. Both item types have an ID, a name, and an active status. You can place the shared properties in a base class:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public abstract class CatalogItem {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected CatalogItem() {
    }

    protected CatalogItem(String id, String name, boolean active) {
        this.id = id;
        this.name = name;
        this.active = active;
    }

    public String getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public boolean isActive() {
        return active;
    }
}
```

The base class declares the ID and shared properties. Placing `@Id` on the superclass avoids repeating the identifier declaration in every subclass. Spring Data mapping metadata can recognize persistent properties inherited from the superclass; still verify with mapping tests for your application's specific version and configuration.

Two subclasses add type-specific data:

```java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public class Book extends CatalogItem {

    private String isbn;

    protected Book() {
    }

    public Book(String id, String name, boolean active, String isbn) {
        super(id, name, active);
        this.isbn = isbn;
    }

    public String getIsbn() {
        return isbn;
    }
}
```

```java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog-items")
public class Device extends CatalogItem {

    private String manufacturer;

    protected Device() {
    }

    public Device(String id, String name, boolean active, String manufacturer) {
        super(id, name, active);
        this.manufacturer = manufacturer;
    }

    public String getManufacturer() {
        return manufacturer;
    }
}
```

The concrete classes each declare the same `@KeySpace("catalog-items")` value. Declaring it explicitly on each entity keeps the keyspace configuration readable and avoids depending on assumptions about whether the annotation is inherited under Java rules. The base class also carries the annotation to express the intent of the shared model; repositories and adapters should be tested with the exact concrete types being stored.

## 3. Visualizing Objects in the Same Keyspace

With distinct IDs, objects can be organized as follows:

```text
keyspace: catalog-items

book-101   -> Book {
                id: "book-101",
                name: "Spring in Practice",
                active: true,
                isbn: "978-..."
              }

device-205 -> Device {
                id: "device-205",
                name: "Development Laptop",
                active: true,
                manufacturer: "Example Corp"
              }
```

```mermaid
flowchart TB
    K["Keyspace: catalog-items"]
    K --> B["book-101"]
    K --> D["device-205"]
    B --> BV["Book value"]
    D --> DV["Device value"]
    BV --> BA["CatalogItem properties"]
    BV --> BB["isbn"]
    DV --> DA["CatalogItem properties"]
    DV --> DB["manufacturer"]
```

The crucial point is that each `(keyspace, key)` pair must uniquely identify a single stored entry. IDs can use type prefixes such as `book-` and `device-`, UUIDs, or a shared ID allocator. Prefixes are purely an application convention; the adapter does not necessarily interpret those prefixes on its own.

If `Book` and `Device` both use ID `101` inside `catalog-items`, they contend for the exact same address. Thus, when multiple entity types share a keyspace, ID uniqueness rules must be enforced across the entire keyspace, not merely within each Java class.

## 4. Choosing Repositories According to Model Boundaries

When subclasses are variants of the same domain concept and genuinely need to be accessed as a unified collection, you can declare a repository on the root type:

```java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface CatalogItemRepository
        extends KeyValueRepository<CatalogItem, String> {
}
```

The application layer can save concrete subtypes through the root type:

```java
public class CatalogService {

    private final CatalogItemRepository repository;

    public CatalogService(CatalogItemRepository repository) {
        this.repository = repository;
    }

    public void registerExamples() {
        repository.save(new Book(
            "book-101", "Spring in Practice", true, "978-0000000000"
        ));

        repository.save(new Device(
            "device-205", "Development Laptop", true, "Example Corp"
        ));
    }
}
```

This expresses the intent that `Book` and `Device` are forms of `CatalogItem`. However, the ability to save and read back subclasses through a root-type repository depends on how `KeyValueTemplate`, the mapping context, and the adapter retain or convert values. The Map adapter can retain Java objects in memory, whereas a serializing adapter needs a mechanism to preserve the concrete runtime type. Test both saving subclasses and reading them back via the parent type before relying on polymorphic behavior.

Another option is to declare a separate repository for each concrete class:

```java
public interface BookRepository extends KeyValueRepository<Book, String> {
}

public interface DeviceRepository extends KeyValueRepository<Device, String> {
}
```

If both entities use the `catalog-items` keyspace, the two repositories still point to the same logical region. Separate repositories do not automatically create separate physical namespaces and do not prevent ID collisions. Moreover, do not assume a subtype repository's `findAll()` always filters values by runtime type across all adapters. Verify the behavior of the adapter and query engine in use; if strict separation is required, use separate keyspaces or an explicitly supported type-filtering mechanism.

## 5. Preserving Type Information During Storage

When an adapter holds Java objects directly in a Map, the runtime object still retains its concrete class such as `Book` or `Device`. When an adapter converts objects into another format, such as JSON or an external storage structure, reading them back requires knowing which class to instantiate.

Two concepts are often confused:

- **Business discriminator:** a property of the model, such as `kind = "BOOK"` or `kind = "DEVICE"`. The application can use it to categorize, filter, or apply business rules.
- **Type metadata:** mapping information used to restore the exact Java class when reading polymorphic data. It belongs to the adapter's conversion and storage mechanism.

If your application's converter supports Spring Data type metadata, `@TypeAlias` can provide a short, stable name for the persisted type:

```java
import org.springframework.data.annotation.TypeAlias;
import org.springframework.data.keyvalue.annotation.KeySpace;

@TypeAlias("catalog-book")
@KeySpace("catalog-items")
public class Book extends CatalogItem {
    // Book-specific properties.
}
```

`@TypeAlias` does not create a new keyspace, nor does it guarantee that every adapter writes or reads type metadata. It is meaningful only when the mapping converter in use supports aliases and type information is stored alongside the data. If the adapter does not store type metadata, configure a serializer/converter or store an explicit discriminator and write appropriate type-resolution logic.

For existing data, renaming a Java class or changing an alias can break reading legacy records. When changing type identifiers, have a compatibility or data migration plan.

## 6. Querying in a Multi-Type Keyspace

When multiple classes share a keyspace, clearly distinguish whether queries filter by shared properties or type-specific properties.

**Querying by shared properties:** fields such as `name` or `active` can reside in the root class. A `CatalogItem` repository can express domain queries over those properties if the adapter's query engine supports the corresponding expressions.

**Querying by type-specific properties:** `isbn` exists only on `Book`, while `manufacturer` exists only on `Device`. Such queries must be designed against the concrete type, a type-filtering query engine, or application logic after retrieval. Do not assume a query method on the parent-type repository can access a property that exists only on a subclass.

If filtering by type is frequent, you can add a business discriminator to the root class:

```java
public enum CatalogItemKind {
    BOOK,
    DEVICE
}
```

```java
public abstract class CatalogItem {

    @Id
    private String id;

    private CatalogItemKind kind;

    // Shared properties and behavior.
}
```

Each subclass sets `kind` accordingly at construction time. This makes the model express item kinds explicitly, though querying by the discriminator still depends on the adapter's query capabilities. A business discriminator also does not replace the type metadata needed to reconstruct the exact Java class.

## 7. When Should You Share a Keyspace?

Sharing a keyspace is useful when object types:

- Belong to the same domain concept and are commonly processed as one collection.
- Share a unified identifier scheme and can guarantee non-colliding IDs.
- Have sufficiently clear common properties to support shared queries and handling.
- Share similar lifecycles and storage requirements.

For example, `Book` and `Device` are both `CatalogItem` types, can be listed in a single catalog, share an active status, and follow a common lifecycle policy. In that case, the `catalog-items` keyspace represents a cohesive data region.

Conversely, consider separate keyspaces if data types have significantly different lifecycles, access policies, scale, query patterns, or ID rules. For example:

```java
@KeySpace("books")
public class Book {
    @Id
    private String id;
    private String isbn;
}

@KeySpace("devices")
public class Device {
    @Id
    private String id;
    private String manufacturer;
}
```

Here, the same ID value can appear in both keyspaces without colliding in storage address because the keyspace is part of the address. This organization also makes per-type repositories cleaner to separate.

## 8. Inheritance or Composition?

Do not use inheritance merely to avoid duplicating a few fields. Inheritance fits when the relationship among types is truly "is-a": every `Book` and `Device` can reasonably be treated as a `CatalogItem`. If objects merely share a group of fields or a capability, composition usually expresses the model more clearly.

Example of a device with warranty details:

```java
public class Warranty {

    private int durationMonths;
    private String provider;

    // Constructors and getters.
}
```

```java
@KeySpace("catalog-items")
public class Device extends CatalogItem {

    private String manufacturer;
    private Warranty warranty;

    // Constructors and domain behavior.
}
```

`Warranty` does not need to extend `CatalogItem`; it is a component of `Device`. This keeps type boundaries clear and avoids creating an overly deep inheritance hierarchy.

| Criterion | Inheritance | Composition |
|---|---|---|
| Domain relationship | Subtype is a specialized form of the parent type | Object contains or uses another component |
| Shared properties | Placed in the root class | Encapsulated in a reusable component |
| Polymorphism | Subclasses can be handled through the root type | Accessed via component structure or interfaces |
| Model changes | Can affect the entire hierarchy | Typically localized to the component and containing object |
| Storage | Must define keyspace and how subtype identity is preserved | Must decide whether component is embedded or stored independently |

## 9. Risks to Check

**ID collisions in a shared keyspace.** Uniqueness within each class is insufficient if classes share a keyspace. Design globally unique IDs across the region or separate the keyspaces.

**Assuming separate repositories mean separate stores.** Two repositories pointing to the same keyspace still share the same data region. Interface names do not determine storage namespaces.

**Losing type information during conversion.** If an adapter serializes data without storing type metadata or a discriminator, reading back may fail to restore the subclass. Test round-trips for every concrete type.

**Querying the wrong type.** `findAll()` or queries on shared properties may return multiple types when a keyspace is shared. Check how the query engine and repository handle results on the real adapter.

**Base-class changes affecting stored data.** Adding, renaming, or changing the type of inherited properties can impact mapping and existing data. Perform compatibility tests when evolving the model.

**Overly deep hierarchies.** Many inheritance levels obscure which properties belong to which type and complicate mapping. Prefer a clear root class and use composition for independent extensions.

## 10. Testing a Polymorphic Model

Before adopting a multi-type model in a single keyspace, write integration tests against the actual adapter and verify the following cases:

1. Save each subclass with distinct IDs and verify they coexist in the expected keyspace.
2. Save two subclasses with the same ID to observe collision behavior explicitly; then verify that application ID rules prevent the invalid case.
3. Read each item back via both its concrete type and the root type; confirm that runtime type and subtype-specific properties are preserved.
4. Run `findAll`, `findById`, shared-property queries, and discriminator queries; confirm the result set has the right types and counts.
5. Test `deleteById` and `save` with multiple types in the same keyspace to ensure operations affect only the entry at the exact address.
6. If the adapter serializes data, test reading data after closing and reopening the store, including cases where aliases or class names change.

With the in-memory Map adapter, tests must run against the same adapter or application context when observing data across operations. Creating a fresh context with a fresh Map will not automatically bring back prior data.

When type and keyspace boundaries are chosen carefully, Spring Data KeyValue can store multiple object shapes in a single data region while keeping the domain model readable. The essential conditions are that IDs remain unique within the keyspace scope, repositories reflect the exact types they operate on, and the adapter preserves whatever information is required to reconstruct the objects on read.
