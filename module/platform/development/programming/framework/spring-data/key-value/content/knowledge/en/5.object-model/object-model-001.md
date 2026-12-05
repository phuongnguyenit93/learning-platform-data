# Designing POJOs for Key-Value Data

In Spring Data KeyValue, a domain object is the value that an application stores under an identifier within a keyspace. Therefore, a good POJO should clearly represent business data, have a stable identifier, and follow a structure that Spring Data and the adapter in use can read and write. Domain class design should start from the meaning of the data and its lifecycle, and only then choose an appropriate mapping approach.

A simple model can be represented as follows:

```text
KeyValue store
└── keyspace: products
    ├── id: P-100 -> Product
    └── id: P-200 -> Product

Product
├── id
├── name
├── price
├── status
├── tags
└── details
```

In this model, `products` defines the data scope, `id` locates a product within that scope, and the remaining properties describe the product's state. We will build the `Product` POJO following this approach and explore the design decisions that affect mapping, querying, and adapter portability.

## 1. POJOs in Spring Data KeyValue

A POJO (Plain Old Java Object) is an ordinary Java class used to represent data. A domain POJO does not need to extend a special Spring Data base class. Spring Data recognizes the class's properties and metadata through the mapping context and the annotations declared by the application.

With Spring Data KeyValue, the commonly used annotations in a basic model are:

| Annotation | Package | Purpose |
|---|---|---|
| `@Id` | `org.springframework.data.annotation` | Marks the identifier property of the object |
| `@KeySpace` | `org.springframework.data.keyvalue.annotation` | Declares the keyspace associated with the domain type |
| `@Transient` | `org.springframework.data.annotation` | Marks a property that does not participate in persistence mapping |

`@Id` and `@KeySpace` belong to Spring Data's annotation system. You do not need `@Entity`, `@Table`, `@Column`, or JPA relationship annotations to describe a pure KeyValue object. JPA annotations belong to a different persistence model and do not automatically define a keyspace for Spring Data KeyValue.

A basic POJO typically has the following components:

- A stable ID property to identify the record.
- Properties describing the business state.
- Constructors and accessors suited to the object instantiation, property reading, and property writing strategy.
- Clear data types that can be supported or converted by the adapter.
- Validation rules so the object does not enter an invalid state.

## 2. Defining the ID and Keyspace

The logical address of a KeyValue object can be viewed as the pair `(keyspace, id)`. The keyspace indicates the group of data; the ID identifies the record within that group. Accordingly, the ID only needs to be unique within its corresponding keyspace, while different keyspaces can use the same ID value.

For example:

| Keyspace | ID | Object |
|---|---|---|
| `products` | `P-100` | Keyboard product |
| `products` | `P-200` | Mouse product |
| `customers` | `P-100` | Customer with code `P-100` |

Two records with ID `P-100` in two different keyspaces are not at the same data location. However, if two products are both written to the `products` keyspace with ID `P-100`, they target the same identifier slot.

Declaring the keyspace explicitly helps readers immediately understand which data area the domain type belongs to:

```java
import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    // Other properties...
}
```

Choose an ID according to the following criteria:

- **Stable:** The ID does not change when the object's name, price, or status changes.
- **Non-empty:** A stored object needs a valid ID according to the application's and adapter's rules.
- **Clearly typed:** `String`, `UUID`, or numeric types are usually easy to use and test.
- **Scoped:** Define which keyspace the ID is unique within, especially when data comes from multiple systems.

In the hands-on example, the application assigns codes such as `P-100` itself. In real-world systems, IDs may be generated from a UUID, a business code, or a sequence/numbering service. Whichever approach you choose, standardize the ID generation rule at the business layer instead of letting each write site invent a different format.

Avoid using the product name or an editable property as the ID if that property is not truly a stable identifier. Renaming a product would then be equivalent to changing the record's address, forcing the application to handle migrating or deleting the old data.

## 3. Designing a Complete Product POJO

Suppose the application manages a product catalog. A product has a code, name, price, status, tags, and detailed information. We use meaningful Java data types to represent these fields.

Create `ProductStatus.java`:

```java
package com.example.keyvalue.product;

public enum ProductStatus {
    DRAFT,
    ACTIVE,
    DISCONTINUED
}
```

Create `ProductDetails.java`:

```java
package com.example.keyvalue.product;

public class ProductDetails {

    private String manufacturer;
    private String description;

    protected ProductDetails() {
    }

    public ProductDetails(String manufacturer, String description) {
        this.manufacturer = manufacturer;
        this.description = description;
    }

    public String getManufacturer() {
        return manufacturer;
    }

    public void setManufacturer(String manufacturer) {
        this.manufacturer = manufacturer;
    }

    public String getDescription() {
        return description;
    }

    public void setDescription(String description) {
        this.description = description;
    }
}
```

Create `Product.java`:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;
import java.util.ArrayList;
import java.util.List;
import java.util.Objects;

import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Transient;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public class Product {

    @Id
    private String id;

    private String name;
    private BigDecimal price;
    private ProductStatus status;
    private List<String> tags = new ArrayList<>();
    private ProductDetails details;

    @Transient
    private String displayLabel;

    protected Product() {
    }

    public Product(String id, String name, BigDecimal price,
                   ProductStatus status, ProductDetails details) {
        this.id = requireText(id, "id");
        this.name = requireText(name, "name");
        this.price = Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.status = Objects.requireNonNull(status, "status");
        this.details = details;
    }

    private static String requireText(String value, String field) {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException(field + " must not be blank");
        }
        return value;
    }

    public String getId() {
        return id;
    }

    public void setId(String id) {
        this.id = requireText(id, "id");
    }

    public String getName() {
        return name;
    }

    public void setName(String name) {
        this.name = requireText(name, "name");
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void setPrice(BigDecimal price) {
        Objects.requireNonNull(price, "price");
        if (price.signum() < 0) {
            throw new IllegalArgumentException("price must not be negative");
        }
        this.price = price;
    }

    public ProductStatus getStatus() {
        return status;
    }

    public void setStatus(ProductStatus status) {
        this.status = Objects.requireNonNull(status, "status");
    }

    public List<String> getTags() {
        return tags;
    }

    public void setTags(List<String> tags) {
        this.tags = tags == null ? new ArrayList<>() : new ArrayList<>(tags);
    }

    public ProductDetails getDetails() {
        return details;
    }

    public void setDetails(ProductDetails details) {
        this.details = details;
    }

    public String getDisplayLabel() {
        return displayLabel;
    }

    public void setDisplayLabel(String displayLabel) {
        this.displayLabel = displayLabel;
    }

    public String formattedLabel() {
        return name + " (" + id + ")";
    }
}
```

This class demonstrates a JavaBean with a no-arg constructor and getters/setters. This is an easy-to-understand style, compatible with many mapping approaches, and convenient for hands-on exercises. Validation rules are placed in both the constructor and setters so that all paths for creating or updating the object follow the same baseline constraints.

`displayLabel` is auxiliary data that does not need to be stored. `@Transient` marks this property so it does not participate in Spring Data mapping. The `formattedLabel()` method builds a label from the business fields when needed, while `displayLabel` is merely a temporary field if the UI wants to hold a formatted value.

The example uses `String.isBlank()`, an API available since Java 11. If the project uses an older Java version, replace it with a `trim().isEmpty()` check or a validation helper suitable for that Java version.

## 4. Choosing Data Types for Properties

Data types affect how data is represented, converted, and queried. Choose types that accurately express the business meaning, while checking whether the adapter supports those types or requires converters.

| Need | Commonly Used Type | Notes |
|---|---|---|
| Identifier | `String`, `UUID` | Keep stable throughout the record's lifecycle |
| Quantity | `int`, `long`, `Integer`, `Long` | Choose the type based on value range and nullability |
| Monetary price | `BigDecimal` | Avoids binary floating-point rounding errors |
| Instant in time | `Instant` | Represents a consistent point in time in UTC |
| Business date | `LocalDate` | Do not tie a calendar date to a time zone unless business rules require it |
| Finite states | `enum` | Have clear migration rules when state names change |
| Tag list | `List<String>` or `Set<String>` | Determine whether ordering or deduplication is needed |
| Grouped information | Nested POJO | Keep fields that share the same meaning in a value object |

For numeric values that may be absent, wrapper types like `Integer` or `Long` can express a `null` state; primitive types like `int` or `long` always have a default value. Choose based on business rules, not mere habit.

With `enum`, consider the stability of constant names. If the adapter converts enums to strings, renaming a constant can affect already-stored data. When data has a long lifecycle, you can use a converter or a stable storage code to decouple the Java display name from the stored value.

## 5. Using Value Objects and Nested Structures

Not every property needs to live directly on the entity. When a group of fields always describes the same concept, group them into a value object. For example, `ProductDetails` holds the manufacturer and product description.

```java
Product product = new Product(
        "P-100",
        "Mechanical keyboard",
        new BigDecimal("1290000.00"),
        ProductStatus.ACTIVE,
        new ProductDetails("KeyLab", "USB-C mechanical keyboard")
);

product.setTags(List.of("keyboard", "accessory"));
```

This structure helps the entity preserve business meaning and reduces the number of scattered properties. A value object usually does not need its own ID if it exists only as part of the parent entity and has no independent lifecycle.

However, distinguish a nested object from an independent entity. If a customer can be updated and accessed independently of an order, the customer may need its own keyspace and ID. If a shipping address is merely a snapshot at the time the order was placed, the address can be a value object embedded inside the order to preserve history.

Avoid creating overly deep object graphs or circular references such as `Product` containing `Category` while `Category` contains a list of `Product`. A circular structure can cause difficulties for converters, serializers, object comparison, and data rendering. For adapters that convert the object graph into a serialized format, circular references can even cause conversion errors. Prefer a clearly directed structure or store reference IDs pointing to independent entities.

## 6. Mutable POJOs and Immutable Objects

A POJO with setters is mutable: its state can change after creation. This approach is easy to start with and fits JavaBean examples. However, multiple parts of the application may hold the same reference to the object, causing a mutation in one place to affect another.

An immutable object does not allow its state to change after initialization. It typically uses `final` fields, has no setters, and receives its data via a constructor. This makes the object easier to reason about, especially when shared across components or processed concurrently.

Spring Data supports object instantiation via constructor mapping in modern versions. When choosing an immutable model, ensure constructor metadata is properly recognized for the Spring Data version in use, such as through an appropriate constructor and compiler configuration that preserves parameter names. For older projects or adapters with specific requirements, test both reading and writing before standardizing the entire model as immutable.

A simple immutable example using a Java record:

```java
package com.example.keyvalue.product;

import java.math.BigDecimal;

import org.springframework.data.annotation.Id;
import org.springframework.data.keyvalue.annotation.KeySpace;

@KeySpace("products")
public record ProductSnapshot(
        @Id String id,
        String name,
        BigDecimal price
) {
}
```

Records work well for snapshot-style data when the Java and Spring Data versions in use support record mapping. This is a design choice; do not replace all existing POJOs with records before verifying toolchain and adapter compatibility.

### Notes When Using the Map Adapter

The Map adapter stores data in memory. When working with this adapter, check the object reference behavior: whether the adapter returns the same instance, copies the data, or performs any conversion step. Do not assume that `save` creates an independent copy or that `findById` returns a new object.

If the same mutable object is held in multiple places, modifying a field after saving can alter the data observed through existing references. A test should confirm the actual behavior of the adapter in use. Using immutable objects or creating copies at appropriate boundaries can reduce bugs caused by shared references.

## 7. Rules for Properties and Accessors

Spring Data mapping can work with fields or properties depending on metadata and how the class is declared. To keep POJOs easy to understand and free of surprises:

- Use field names that express business meaning; avoid overly short or UI-coupled names.
- Keep getter return types consistent with field types.
- If setters exist, place validation in a shared place so constructors and setters do not apply different rules.
- Do not put network calls, queries to other stores, or expensive computations inside getters that mapping reads.
- Mark auxiliary properties with `@Transient` when you do not want Spring Data to persist them.
- Do not rely on field declaration order in the class to infer data order in the adapter.

Not every Java field needs a public getter and setter. You can use field access or constructor mapping as needed. However, verify entity instantiation and retrieval with the real adapter, especially when using `final` fields, private constructors, or nested classes.

Spring Data's `@Transient` differs from Java's `transient` keyword. The Spring Data annotation directly expresses the intent to exclude the property from Spring Data mapping. The Java keyword relates to Java serialization; it should not be treated as a universal replacement for the mapping annotation.

## 8. Entities Are Neither DTOs Nor Physical Storage Structures

An entity represents persisted business state. A DTO represents data exchanged at the application boundary, such as REST API requests and responses. The physical storage structure is determined by the adapter or underlying store.

| Object Type | Responsibility | Example |
|---|---|---|
| Domain Entity/POJO | Represents business state and identity | `Product` |
| DTO | Shapes API input/output data | `CreateProductRequest` |
| Value object | Groups meaningful data, usually without an independent ID | `ProductDetails` |
| Adapter structure | Maps data down to a specific store | Nested Map or adapter-managed structure |

Do not let entities depend directly on JSON formatting, database column names, or internal adapter details without a clear reason. When an API format differs from the domain model, use DTOs and mappers at the application boundary.

For example, a DTO can omit certain internal fields:

```java
public record ProductResponse(
        String id,
        String name,
        BigDecimal price,
        String status
) {
}
```

A service can convert `Product` to `ProductResponse` before returning it to the controller. As a result, storage structure changes do not necessarily break the API contract.

## 9. Avoiding Adapter Coupling

Spring Data KeyValue provides a common abstraction, yet the adapter still determines concrete characteristics such as type conversion, durability, transactions, concurrency, and how object graphs are stored. POJOs should maintain high independence so adapters can be switched with minimal changes.

Useful practices include:

1. Use standard Java types or provide explicit converters for specialized types.
2. Do not store open resources such as `InputStream`, sockets, threads, or OS handles directly inside an entity.
3. Do not depend on object identity or Map iteration order unless business logic requires it.
4. Avoid using mutable objects as keys in a self-managed Map; if `equals` or `hashCode` changes after insertion, lookups may fail.
5. Do not assume every adapter persists data across restarts.
6. Verify converter, collection, and nested object behavior with tests against the target adapter.

With the in-memory Map adapter, data is generally tied to the process lifecycle and does not inherently survive application shutdown. When moving to a durable adapter, additionally check which data types are supported, how collections and value objects are stored, and what migration policy applies to existing data.

## 10. Using the POJO with KeyValueRepository

After defining the entity, you can declare a repository with the corresponding domain type and ID type:

```java
package com.example.keyvalue.product;

import org.springframework.data.keyvalue.repository.KeyValueRepository;

public interface ProductRepository
        extends KeyValueRepository<Product, String> {
}
```

Create and save a product:

```java
Product product = new Product(
        "P-100",
        "Mechanical keyboard",
        new BigDecimal("1290000.00"),
        ProductStatus.ACTIVE,
        new ProductDetails("KeyLab", "USB-C keyboard")
);

product.setTags(List.of("keyboard", "accessory"));

products.save(product);

Product loaded = products.findById("P-100")
        .orElseThrow();
```

The repository uses `Product` metadata to determine the keyspace and the `@Id` property to locate the record. The repository's ID type parameter (`String`) must match the type of the `id` property.

Successfully saving and reading with the Map adapter confirms the basic repository flow. If the application later uses another adapter, keep the same POJO behavior tests to catch differences in mapping or conversion.

## 11. Testing the Object Model

POJO testing should cover both the business rules inside the class and mapping through the repository. A unit test for validation can verify blank IDs or negative prices:

```java
import static org.assertj.core.api.Assertions.assertThatThrownBy;

import java.math.BigDecimal;

import org.junit.jupiter.api.Test;

class ProductTest {

    @Test
    void rejectsBlankId() {
        assertThatThrownBy(() -> new Product(
                " ",
                "Keyboard",
                new BigDecimal("100.00"),
                ProductStatus.ACTIVE,
                null
        )).isInstanceOf(IllegalArgumentException.class);
    }

    @Test
    void rejectsNegativePrice() {
        assertThatThrownBy(() -> new Product(
                "P-100",
                "Keyboard",
                new BigDecimal("-1.00"),
                ProductStatus.ACTIVE,
                null
        )).isInstanceOf(IllegalArgumentException.class);
    }
}
```

Repository tests should verify that key properties are read back accurately:

```java
@Test
void storesProductWithNestedDetailsAndTags() {
    Product product = new Product(
            "P-200",
            "Wireless mouse",
            new BigDecimal("450000.00"),
            ProductStatus.ACTIVE,
            new ProductDetails("Pointer", "Bluetooth mouse")
    );
    product.setTags(List.of("mouse", "wireless"));

    products.save(product);

    Product loaded = products.findById("P-200").orElseThrow();

    assertThat(loaded.getName()).isEqualTo("Wireless mouse");
    assertThat(loaded.getPrice()).isEqualByComparingTo("450000.00");
    assertThat(loaded.getStatus()).isEqualTo(ProductStatus.ACTIVE);
    assertThat(loaded.getTags()).containsExactly("mouse", "wireless");
    assertThat(loaded.getDetails().getManufacturer()).isEqualTo("Pointer");
}
```

This is an integration test example; `products` needs to be injected from a Spring test context configured with a Map repository. For adapters with custom serialization or conversion, add tests that reinitialize the adapter or read data back after conversion to confirm that data can genuinely be recovered as promised by the adapter.

Cases that should be tested include:

| Case | What to Verify |
|---|---|
| Valid ID and blank ID | Validation enforces the rules properly |
| Two keyspaces with the same ID | The two data types remain independent |
| Empty or null collection | Default rules are applied consistently |
| Nested value object | Sub-fields are preserved according to adapter capabilities |
| `@Transient` property | Not treated as persisted data |
| Mutating object after `save` | Adapter reference or copy behavior is clearly understood |
| Reading back via another adapter | Data types and converters are compatible with the new configuration |

## 12. Common POJO Design Mistakes

### Omitting an ID or Using an Unstable ID

If an entity lacks a proper identifier property, the repository cannot perform ID-based operations as expected. If a mutable name or value is used as the ID, updating that property can turn into changing the record's address. Choose a dedicated, stable ID and declare it with `@Id`.

### Confusing Keyspace with ID

The keyspace identifies the group of data, while the ID locates an object within that group. Avoid arbitrarily prepending the data type name to the ID when a separate keyspace already exists. If you intentionally share a single keyspace across multiple object types, design clear ID namespacing and type-discrimination rules.

### Storing Everything in a Hand-Rolled JSON String

Packing the entire entity into JSON inside a single field reduces the ability to work with properties at the mapping and query layers. Only choose this approach when the adapter or data contract requires storing a monolithic payload and the application accepts responsibility for conversion, versioning, and validation.

### Putting Heavy Business Logic in Getters

Getters may be invoked during mapping or data rendering. A getter that performs queries, calls external services, or runs expensive computations makes entity reading behavior unpredictable. Keep accessors simple and place business logic that coordinates multiple components in an appropriate service or domain method.

### Reusing the Entity as Both Request and Response

Allowing controllers to accept entities directly can expose internal data or fields that must not be updated. Use DTOs to clearly define what the API accepts and returns.

### Assuming `Serializable` Is Mandatory

Not every KeyValue adapter stores objects using Java serialization. The Map adapter can hold objects in memory; other adapters may use converters or custom formats. Only implement `Serializable` when the actual storage mechanism requires it, and still verify versioning and data compatibility.

## 13. Pre-Release POJO Checklist

- [ ] The class represents a single business concept and has a clear name.
- [ ] There is an ID property annotated with `@Id` of a type matching the repository.
- [ ] The keyspace is set explicitly when a stable name is needed.
- [ ] The ID is non-empty, not changed arbitrarily, and unique within the keyspace scope.
- [ ] Field data types fit both the business domain and the adapter.
- [ ] Constructors, field access, or getters/setters are compatible with the chosen mapping strategy.
- [ ] Auxiliary properties are excluded from mapping with `@Transient` when needed.
- [ ] Value objects and collections have clear structures without creating problematic circular references.
- [ ] Validation protects object invariants.
- [ ] Tests cover saving, reading, nested objects, collections, and adapter-specific behavior.

## 14. Self-Check Exercises

1. Why should a `Product` have a stable ID instead of using `name` as the ID?
2. Under what circumstances can two entities, `Product` and `Customer`, share the same ID `P-100`?
3. When should a group of properties be extracted into a value object? When does it need to become an entity with its own keyspace and ID?
4. What is the role of Spring Data's `@Transient`? Why should you not assume Java's `transient` keyword has the same mapping meaning?
5. What issues can the in-memory Map adapter cause when multiple components hold references to a mutable POJO?
6. Why should you not assume every adapter requires entities to implement `Serializable`?
7. If you rename an `enum` constant that is being stored as a string, how can existing data be affected?

**Hint:** For each question, identify which part belongs to the business model, which part belongs to Spring Data metadata, and which part depends on the adapter. Distinguishing these three layers of responsibility keeps POJOs maintainable and easier to migrate when storage requirements change.
