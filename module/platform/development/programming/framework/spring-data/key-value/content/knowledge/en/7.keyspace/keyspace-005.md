# Inheriting `@KeySpace` and Filtering Results by Object Type

In Spring Data KeyValue, a keyspace is the logical storage region used by an entity type. An entity is typically identified within a keyspace by its ID. When a model has multiple related object types, you must decide whether they share a keyspace or use separate ones, as well as determine how to query the right object type.

`@KeySpace` assigns a keyspace name to an entity. When placed on a base class, inheriting entity classes can share the storage space according to Spring Data's keyspace resolution mechanism. When a subclass needs to be separated, that class can declare its own keyspace. When querying, the entity type passed to `KeyValueTemplate` or `KeyValueOperations` specifies which object type the operation targets; the adapter must properly perform type mapping and filtering.

## 1. Keyspace, ID, and Object Type Are Three Distinct Concepts

A record in the KeyValue model can be visualized through three pieces of information:

- **Keyspace:** the data group the entity belongs to, such as `catalog`.
- **ID:** the key identifying the record within the keyspace, such as `book-100`.
- **Object type:** the Java class describing the data's structure and behavior, such as `Book` or `Device`.

The keyspace and ID determine the storage location. The object type indicates which entity type the data should be mapped to and can be used to restrict the result set.

If two classes share a keyspace, their IDs must be managed within the same identification scope. For example, if `Book` and `Device` both use the `catalog` keyspace, two objects should not both use ID `100` if the adapter stores by `(keyspace, ID)` pair, because they can overwrite the same entry.

Conversely, if `Book` uses the `books` keyspace and `Device` uses the `devices` keyspace, each keyspace can have ID `100` without colliding with the other keyspace.

## 2. Placing `@KeySpace` on a Base Class

Suppose a store has multiple catalog item types: books and devices. Both types have an ID, a name, and an active status. You can create a base class holding the shared data:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("catalog")
public abstract class CatalogEntry {

    @Id
    private String id;

    private String name;
    private boolean active;

    protected CatalogEntry() {
    }

    protected CatalogEntry(String id, String name, boolean active) {
        if (id == null || id.isBlank()) {
            throw new IllegalArgumentException("ID must not be blank");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }

        this.id = id.trim();
        this.name = name.trim();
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
~~~

The `Book` class inherits the shared fields:

~~~java
public class Book extends CatalogEntry {

    private String author;

    protected Book() {
    }

    public Book(String id, String name, boolean active, String author) {
        super(id, name, active);
        this.author = author;
    }

    public String getAuthor() {
        return author;
    }
}
~~~

The `Device` class also inherits from `CatalogEntry`:

~~~java
public class Device extends CatalogEntry {

    private String manufacturer;

    protected Device() {
    }

    public Device(
            String id,
            String name,
            boolean active,
            String manufacturer) {
        super(id, name, active);
        this.manufacturer = manufacturer;
    }

    public String getManufacturer() {
        return manufacturer;
    }
}
~~~

With this organization, the `catalog` keyspace describes a data group sharing a common management purpose. Subclass entities hold properties specific to each type. Using a base class avoids repeating keyspace metadata across classes while expressing the relationship among the entity types.

When using annotation inheritance, pay attention to Spring Data's annotation resolution mechanism and how the resolver is configured. Placing `@KeySpace` on a base class suits class inheritance models; if using interfaces, proxies, or a custom resolver, verify the actual resolution result rather than assuming every form of inheritance behaves identically.

## 3. Overriding the Keyspace on a Subclass When Separating Data

Not every subclass needs to share the same keyspace. For example, if books need to be managed in a separate region, you can declare a keyspace directly on the subclass:

~~~java
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("books")
public class Book extends CatalogEntry {
    // Book-specific fields and methods
}
~~~

When a subclass has its own keyspace annotation, this direct configuration expresses the intent to separate that data type. Verify whether the resolver in use prioritizes the annotation on the concrete class over superclass metadata; with the standard annotation-based resolver, the concrete entity's metadata is the first place to check when determining the keyspace.

There are two common patterns:

| Pattern | How to Declare | Consequence |
|---|---|---|
| Shared keyspace | Place `@KeySpace("catalog")` on the base class | Subclasses belong to the same storage group; IDs must be managed jointly |
| Separate keyspaces | Each subclass declares its own name | Data types have independent storage regions; IDs may overlap across keyspaces |

Choose based on data boundaries and query patterns. If the object types are always managed as a single collection and require cross-type queries, a shared keyspace may be suitable. If they have different lifecycles, access permissions, or storage policies, separating keyspaces is usually easier to control.

## 4. Declaring Repositories per Entity Type

You can create a separate repository for each subclass even when they share a single keyspace:

~~~java
import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface BookRepository extends KeyValueRepository<Book, String> {
}

public interface DeviceRepository extends KeyValueRepository<Device, String> {
}
~~~

In a real project, place each public interface in its own Java file matching the interface name.

The first generic type parameter of `KeyValueRepository` is the entity managed by the repository; the second is the ID type. Thanks to this declaration, methods such as `findById`, `save`, and `deleteById` work with the concrete type.

~~~java
Book book = new Book(
    "book-100",
    "Spring Data Fundamentals",
    true,
    "Nguyen An"
);

Device device = new Device(
    "device-200",
    "Mechanical Keyboard",
    true,
    "KeyWorks"
);

bookRepository.save(book);
deviceRepository.save(device);
~~~

If both repositories resolve to the `catalog` keyspace, they operate on the same logical storage region. Therefore, ID collisions between entity types must be avoided unless the adapter or key design provides an explicit distinguishing mechanism.

A simple approach is to use type-based prefixes such as `book-100` and `device-200`. In multi-tenant systems, the ID may include the tenant or a globally unique identifier, though key generation must be standardized so every write path follows the same rule.

## 5. Filtering Results by Object Type When Querying

`KeyValueOperations` and `KeyValueTemplate` provide query operations that accept an entity type parameter. For example, to retrieve active books in the keyspace resolved from `Book.class`, you can construct a query and pass the target type:

~~~java
import org.springframework.data.keyvalue.core.KeyValueOperations;
import org.springframework.data.keyvalue.core.query.Criteria;
import org.springframework.data.keyvalue.core.query.KeyValueQuery;

import java.util.List;

public class CatalogReader {

    private final KeyValueOperations operations;

    public CatalogReader(KeyValueOperations operations) {
        this.operations = operations;
    }

    public List<Book> findActiveBooks() {
        KeyValueQuery<?> query = new KeyValueQuery<>(
            Criteria.where("active").is(true)
        );

        Iterable<Book> results = operations.find(query, Book.class);

        return toList(results);
    }

    private List<Book> toList(Iterable<Book> results) {
        java.util.ArrayList<Book> books = new java.util.ArrayList<>();
        results.forEach(books::add);
        return books;
    }
}
~~~

In the call `find(query, Book.class)`, `Book.class` identifies the entity type targeted by the query operation. The template uses the type information to resolve the keyspace and convert results according to the entity model. For a keyspace containing multiple object types, the adapter must support filtering or mapping results by the requested type. Do not assume a custom adapter will filter properly if its implementation contract simply returns all values in the keyspace.

To retrieve devices, use the same query approach while passing `Device.class`. Specifying the type at the call site ensures callers receive strongly typed results and avoids manual casting after fetching all objects.

## 6. Why Is Type Filtering Needed?

Suppose the `catalog` keyspace contains both `Book` and `Device`. If an operation returns all values without type checking, consuming code can encounter problems:

- The caller expects a `Book` but receives a `Device`.
- Calling code must perform manual `instanceof` checks and casting.
- A model change can cause casting errors in unrelated places.
- It becomes difficult to constrain queries and conversions using the metadata of the right entity.

An adapter that supports type filtering must ensure returned results are compatible with the requested type. If using the Map adapter, verify behavior with the Spring Data version in use and write tests containing both classes in the same keyspace. If writing a custom adapter, check types before converting or returning results; never return an object incompatible with the generic type declared by the API.

Behavioral test example:

~~~java
Book book = new Book("book-1", "Book A", true, "Author A");
Device device = new Device("device-1", "Device B", true, "Maker B");

bookRepository.save(book);
deviceRepository.save(device);

// Querying by type Book returns only Book results.
List<Book> books = catalogReader.findActiveBooks();
~~~

Tests should verify that results contain only `Book`, do not contain `Device`, and that queries still return accurate data when multiple entity types exist in the same keyspace. You should also test the case where a subclass overrides the keyspace to confirm queries are routed to the right storage region.

## 7. Shared Keyspace in Multi-Tenant Models

In multi-tenant applications, you can choose one keyspace per tenant or share a keyspace and embed the tenant into the ID. Both approaches have different trade-offs.

| Organization Approach | Example | Considerations |
|---|---|---|
| Separate keyspace per tenant | `catalog_tenant_a`, `catalog_tenant_b` | Easy to isolate logical storage regions, but keyspace count grows with tenant count |
| Shared keyspace, tenant in ID | `catalog` with ID `tenant-a:book-100` | Fewer keyspaces, but every query path must restrict by tenant |
| Separate keyspace per type and tenant | `books_tenant_a`, `devices_tenant_a` | Clear separation, but requires consistent naming and count management |

Whichever approach you choose, the tenant must be determined from the authenticated context—never directly trust an arbitrary tenant value from a request. The service layer must enforce tenant scope on reads, updates, and deletes alike. A keyspace or ID containing a tenant does not replace access control checks.

With the local Map adapter, tenant separation is only an organizational convention within a single process. It does not create a security boundary or physical isolation between tenants. If strict isolation is required, design an adapter and storage backend that support the corresponding mechanisms.

## 8. Common Design Pitfalls

**Sharing a keyspace with colliding IDs.** Two subclasses writing the same ID into one keyspace can overwrite the same slot. Use IDs unique within the keyspace or separate the keyspaces.

**Assuming the class name always determines the keyspace.** If an entity has `@KeySpace` or uses a custom resolver, the keyspace name is resolved according to that configuration. Check the actual resolved result rather than inferring it from the Java class name.

**Assuming every adapter automatically filters subtypes.** The type parameter in the query API specifies the target type, but custom adapters must enforce the proper filtering and conversion contract. Write tests with multiple object types in the same keyspace.

**Using untrusted tenant IDs.** Every query must bind the tenant from the principal or authenticated context; never use client-supplied data as the sole authorization basis.

**Changing a keyspace without migrating data.** Renaming a keyspace causes the application to read from the new region while old data remains in the old region. If data must be retained, have a migration plan or phased dual-read/conversion strategy.

## 9. Design and Testing Checklist

- [ ] Identify which entities share a common data boundary.
- [ ] Place `@KeySpace` on the base class when subclasses genuinely share a keyspace.
- [ ] Declare a separate keyspace on a subclass when lifecycle or storage policies need to be separated.
- [ ] Verify how the resolver resolves annotations for inherited and overriding classes.
- [ ] Ensure IDs are unique within any shared keyspace.
- [ ] Declare repositories for concrete entity types.
- [ ] Pass the correct entity type when calling `KeyValueOperations.find(query, type)`.
- [ ] Test result filtering with multiple entity types in the same keyspace.
- [ ] Enforce tenant binding at the service layer for all read/write/delete operations.
- [ ] Prepare a migration plan when renaming or repartitioning keyspaces.

Good keyspace design groups data to accurately reflect domain boundaries, avoids ID collisions, and supports clear entity-typed queries. By combining inherited keyspaces with type filtering in query operations, an application can organize multiple related entity types in the same storage region while preserving type contracts at the consuming layer.
