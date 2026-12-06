# Applying Converters Explicitly and Automatically in JPA

When mapping entity attributes, the Java Persistence API (JPA) handles basic types like `String`, `Integer`, `BigDecimal`, or `LocalDate` directly. Real-world applications, however, also use **value types** expressing domain rules: product codes, warehouse codes, units of measure, email addresses, or identifiers encapsulated in dedicated classes. An SQL column can store these values as `VARCHAR` or another basic type, while Java code operates on meaningful objects.

**Attribute converters** are JPA's standard mechanism for converting between Java attribute types and database storage types. There are two main ways to apply them:

- **Explicitly:** specify the converter on a particular attribute using `@Convert(converter = ...)`.
- **Automatically:** mark the converter class with `@Converter(autoApply = true)` so JPA applies it to eligible attributes of the matching type across the persistence unit.

Both approaches use the same `AttributeConverter<X, Y>` interface. The difference lies in **who picks where the converter applies**: the developer specifies each attribute explicitly, or the provider discovers attributes with the matching Java type automatically.

## 1. Where Do Converters Fit in the Persistence Pipeline?

Suppose an entity has a Java attribute of type `ProductCode`, while the `product` table has column `product_code VARCHAR(40)`.

~~~text
                     JAVA LAYER
             Product entity
                 |
                 |  product.code : ProductCode
                 v
           AttributeConverter
      ProductCode <----> String
                 |
                 v
             JPA Provider
                 |
                 |  JDBC parameter / result
                 v
                     SQL LAYER
         product.product_code VARCHAR(40)
~~~

Both directions are handled by the converter:

1. **Java → database:** converts `ProductCode` into `String` so the provider persists it into the corresponding SQL column.
2. **Database → Java:** takes the string from a query result and converts it back into `ProductCode` when materializing the entity.

JPA still manages entity lifecycle, dirty checking, querying, and transactions. The converter is responsible solely for **converting the value of an attribute**; it does not open JDBC connections or commit transactions itself.

Typical use cases:

| Desired Java Type | Database Storage Form | Reason for Using a Converter |
|---|---|---|
| `ProductCode` | `VARCHAR(40)` | Encapsulate product code validation/normalization |
| `WarehouseCode` | `VARCHAR(20)` | Avoid arbitrary `String` values for warehouse codes |
| `Percentage` | `DECIMAL(7,4)` | Represent percentages with a dedicated domain type |
| `ColorCode` | `VARCHAR(7)` | Encapsulate color code formatting |
| `MoneyInCents` | `BIGINT` | Store integer minor units to avoid floating-point drift |

These examples illustrate choosing storage types; for money, you must explicitly design units, rounding, value bounds, and currency information. A converter does not replace those decisions.

## 2. The `AttributeConverter<X, Y>` Interface

In Jakarta Persistence 3.x, the API resides in package `jakarta.persistence`:

~~~java
package jakarta.persistence;

public interface AttributeConverter<X, Y> {
    Y convertToDatabaseColumn(X attribute);

    X convertToEntityAttribute(Y dbData);
}
~~~

Where:

- **`X`:** type of the entity attribute in Java, e.g., `ProductCode`.
- **`Y`:** Java type representing the value passed to/retrieved from storage, e.g., `String`. The provider maps `Y` to the appropriate JDBC/SQL type.
- **`convertToDatabaseColumn(X)`:** transforms the value before writing to the database.
- **`convertToEntityAttribute(Y)`:** transforms data read from the database into the target Java type.

Example declaration:

~~~java
public class ProductCodeConverter
        implements AttributeConverter<ProductCode, String> {
    // ...
}
~~~

There is no method to "convert SQL into bytes." JDBC and the provider remain responsible for translating between Java `String` and SQL column types. The converter is a layer mapping **between a Java domain value and a storage-compatible Java value**.

### 2.1. Converter Invocation Lifecycle

~~~text
persist / flush
    ProductCode("SP-001")
          |
          v
convertToDatabaseColumn(...)
          |
          v
       "SP-001"
          |
          v
    INSERT / UPDATE via JDBC

find / query
    SELECT product_code via JDBC
          |
          v
       "SP-001"
          |
          v
convertToEntityAttribute(...)
          |
          v
    ProductCode("SP-001")
~~~

The provider may optimize or defer SQL depending on flush mode and entity state, so do not assume every setter immediately triggers the converter or an `UPDATE`. A converter can be invoked multiple times depending on internal provider operations; keep both methods pure in logic and free of side effects.

### 2.2. Null and Invalid Data

Converters should handle `null` explicitly:

~~~java
@Override
public String convertToDatabaseColumn(ProductCode code) {
    return code == null ? null : code.value();
}

@Override
public ProductCode convertToEntityAttribute(String value) {
    return value == null ? null : new ProductCode(value);
}
~~~

This prevents `NullPointerException` when the column permits `NULL`. If database data violates the value object's rules, the constructor or converter can raise an error; the JPA provider may wrap it in a corresponding persistence exception.

Do not silently turn invalid values into default values, as that masks corrupted data. If a column must never be empty, declare explicit constraints/validation such as `@Column(nullable = false)` and an appropriate Bean Validation rule.

## 3. Explicit Converter Application with `@Convert`

When only one or a few attributes need conversion, choose `@Convert(converter = ...)`. This makes the dependency visible right at the attribute declaration.

### 3.1. Step 1: Create the `ProductCode` Value Type

Java 17+ example using an immutable class:

~~~java
package com.example.shop.domain;

import java.util.Locale;
import java.util.Objects;

public final class ProductCode {
    private final String value;

    public ProductCode(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Product code is required");
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);

        if (!normalized.matches("[A-Z0-9-]{1,40}")) {
            throw new IllegalArgumentException(
                "Invalid product code: " + raw
            );
        }

        this.value = normalized;
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object obj) {
        if (this == obj) {
            return true;
        }
        if (!(obj instanceof ProductCode other)) {
            return false;
        }
        return value.equals(other.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }

    @Override
    public String toString() {
        return value;
    }
}
~~~

`ProductCode` is a *value object*: two instances with the same code are treated as the same value. The example targets Java 17 to use pattern-matching `instanceof ProductCode other`. If your project uses an older Java version, rewrite the comparison with a traditional cast.

The rule permitting up to 40 uppercase ASCII letters, digits, and hyphens is purely a domain example. If product codes need Unicode, other characters, or custom normalization policies, adjust the rule rather than treating it as a JPA requirement.

### 3.2. Step 2: Write the Converter

~~~java
package com.example.shop.persistence;

import com.example.shop.domain.ProductCode;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class ProductCodeConverter
        implements AttributeConverter<ProductCode, String> {

    @Override
    public String convertToDatabaseColumn(ProductCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public ProductCode convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new ProductCode(dbData);
    }
}
~~~

`@Converter(autoApply = false)` registers the converter while **not requesting automatic application to all `ProductCode` attributes**. `false` is also the default value of `autoApply`, so `@Converter` can be written concisely.

For the converter to take effect, there must be an explicit usage site such as `@Convert(converter = ProductCodeConverter.class)`.

### 3.3. Step 3: Attach `@Convert` to the Entity Field

~~~java
package com.example.shop.domain;

import com.example.shop.persistence.ProductCodeConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = ProductCodeConverter.class)
    @Column(name = "product_code", length = 40, nullable = false)
    private ProductCode code;

    @Column(name = "title", length = 200, nullable = false)
    private String title;

    protected Product() {
    }

    public Product(ProductCode code, String title) {
        this.code = code;
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public ProductCode getCode() {
        return code;
    }

    public String getTitle() {
        return title;
    }
}
~~~

Distinguishing the annotations:

| Annotation | Role |
|---|---|
| `@Entity` | Declares an object type managed by JPA |
| `@Id` | Identifies the primary key of the entity |
| `@Convert(converter = ...)` | Selects the converter for attribute `code` |
| `@Column(name = "product_code")` | Selects the SQL column holding the code |
| `@Column(length = 40)` | String column length metadata if the provider generates DDL |
| `@Converter` on the converter class | Registers the converter and its auto-apply setting |

In this example, `code` is a persistent attribute mapped to a single column; `ProductCode` needs neither `@Entity` nor `@Embeddable`. JPA uses the converter to persist its contained value.

### 3.4. Step 4: Corresponding Database Schema

PostgreSQL example:

~~~sql
CREATE TABLE product (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    product_code VARCHAR(40) NOT NULL,
    title VARCHAR(200) NOT NULL
);
~~~

Thanks to the converter, the application works with `ProductCode` while the table holds `product_code` strings. Actual table creation must be managed through schema generation or proper migrations. `@Convert` itself does not create schemas.

### 3.5. Step 5: Persisting and Reading the Entity

Inside a Spring-managed transaction, a service can write:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class ProductService {
    private final EntityManager entityManager;

    public ProductService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public Long createProduct() {
        Product product = new Product(
            new ProductCode("sp-001"),
            "Notebook"
        );

        entityManager.persist(product);
        return product.getId();
    }

    @Transactional(readOnly = true)
    public Product findProduct(Long id) {
        return entityManager.find(Product.class, id);
    }
}
~~~

At the Java layer, the product code is `ProductCode("SP-001")`. In the table, the stored value is string `SP-001`. When reading the record, the converter reconstructs `ProductCode` for the `code` attribute.

`@Transactional` in the snippet comes from Spring. In plain JPA with `RESOURCE_LOCAL`, explicitly begin/commit/rollback transactions via `EntityTransaction` or use another transaction manager.

## 4. Automatic Application with `@Converter(autoApply = true)`

When **all attributes of a given value type** should share the same conversion, declaring an auto-apply converter avoids repeating `@Convert` on every field.

### 4.1. Create the `WarehouseCode` Value Type

~~~java
package com.example.shop.domain;

import java.util.Locale;
import java.util.Objects;

public final class WarehouseCode {
    private final String value;

    public WarehouseCode(String raw) {
        if (raw == null || raw.isBlank()) {
            throw new IllegalArgumentException("Warehouse code is required");
        }

        String normalized = raw.trim().toUpperCase(Locale.ROOT);

        if (!normalized.matches("[A-Z0-9-]{1,20}")) {
            throw new IllegalArgumentException(
                "Invalid warehouse code: " + raw
            );
        }

        this.value = normalized;
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object value) {
        return value instanceof WarehouseCode other
            && this.value.equals(other.value);
    }

    @Override
    public int hashCode() {
        return Objects.hash(value);
    }
}
~~~

### 4.2. Declare the Auto-Apply Converter

~~~java
package com.example.shop.persistence;

import com.example.shop.domain.WarehouseCode;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = true)
public class WarehouseCodeConverter
        implements AttributeConverter<WarehouseCode, String> {

    @Override
    public String convertToDatabaseColumn(WarehouseCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public WarehouseCode convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new WarehouseCode(dbData);
    }
}
~~~

The decisive setting is `autoApply = true`: when the provider detects this converter in the persistence unit, it applies it to **eligible persistent attributes of type `WarehouseCode`**, without needing `@Convert` on each attribute.

### 4.3. Entities Need Not Mention the Converter

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "inventory_stock")
public class InventoryStock {

    @Id
    private Long id;

    @Column(name = "warehouse_code", length = 20, nullable = false)
    private WarehouseCode warehouseCode;

    @Column(name = "backup_warehouse_code", length = 20)
    private WarehouseCode backupWarehouseCode;

    protected InventoryStock() {
    }

    // Constructor, getters, and other domain logic...
}
~~~

Both `warehouseCode` and `backupWarehouseCode` are of type `WarehouseCode`, so the same auto-apply converter applies to both (assuming no override or exclusion is declared).

If another entity also uses `WarehouseCode`:

~~~java
@Entity
public class Shipment {

    @Id
    private Long id;

    private WarehouseCode originWarehouse;
    private WarehouseCode destinationWarehouse;

    protected Shipment() {
    }
}
~~~

Eligible attributes in `Shipment` are automatically converted as well. There is no need to copy converter annotations across every entity.

### 4.4. Scope of Automatic Application

`autoApply` operates within the **persistence unit managing/discovering the converter**. With `persistence.xml`-based bootstrapping, classes must be scanned or listed within the appropriate managed scope. If `exclude-unlisted-classes` or custom scanning is configured, ensure the provider discovers the converter class.

In Spring Boot/Hibernate projects, converters are typically discovered via entity scanning or appropriate package scanning. Still, the mere presence of a `.java` file in source code does not guarantee the converter is registered in the active persistence unit.

An important aspect of the specification is that auto-apply converters are matched by the **Java attribute type `X`**. Therefore:

- `WarehouseCode` converts automatically if the converter is registered.
- `String` does not automatically use `WarehouseCodeConverter`, even though the resulting column type is a string.
- Another type such as `ProductCode` does not use `WarehouseCodeConverter`.
- If multiple auto-apply converters target the same type `X`, resolve the ambiguity explicitly; never rely on classpath scan order to pick one arbitrarily.

## 5. Comparing Explicit and Automatic Converters

| Criterion | `@Convert(converter = ...)` | `@Converter(autoApply = true)` |
|---|---|---|
| Trigger point | Annotation on the attribute / mapping site | Annotation on the converter class |
| Scope | Specific declared site | Eligible attributes of type `X` in the PU |
| Clarity on entity | Very clear which converter is selected | Entity stays concise; requires knowing provider configuration |
| Repetition | Can repeat across many attributes | Minimal repetition for widely used value types |
| Best fit | Per-attribute exceptions, non-uniform conversions | One value type with one consistent default representation |
| When changing converters | Edit the corresponding declared sites | Editing one converter can impact many entities |
| Risks to watch | Forgetting an annotation or picking the wrong converter | Unintended wide impact if type `X` is overly broad |
| Provider dependency | Both are standard JPA mechanisms | Both are standard JPA mechanisms; scanning must be configured properly |

### Selection Rule of Thumb

Choose **explicit** when an attribute has special rules or multiple valid representations exist for the same value type. Choose **automatic** when the project agrees uniformly that "every `WarehouseCode` is stored as `VARCHAR` in the exact same format."

Never place an auto-apply converter on an overly common type such as `String` or `Integer` when your goal is only to adjust a few fields. A `String` auto-apply converter can unintentionally alter customer names, transaction codes, product descriptions, and many other columns across the entire persistence unit.

## 6. Precedence: Explicit, Automatic, and Disabling Conversion

How JPA chooses a converter for an eligible basic attribute can be visualized as follows:

~~~text
Persistent attribute
       |
       v
Has @Convert(converter = SomeConverter.class)?
       |                         |
      Yes                        No
       |                         |
       v                         v
Use specified converter     Has @Convert(disableConversion = true)?
                                 |                    |
                                Yes                   No
                                 |                    |
                                 v                    v
                           Do not apply         Is an autoApply converter
                           converter            matching type X available?
                                                  |          |
                                                 Yes         No
                                                  |          |
                                                  v          v
                                            Apply auto    Default mapping
~~~

This is a mental model for common cases. Exact rules also cover which attribute kinds JPA permits converting, annotation placement under the active access strategy, and converter declarations on embedded types/mapped superclasses. Do not assume every Java field is automatically eligible for conversion.

### 6.1. Overriding an Auto-Apply Converter with an Explicit Converter

Suppose the application has an auto-apply converter for `WarehouseCode`, yet one legacy column must use a different format. Where appropriate, declare an explicit converter specifically for that column:

~~~java
@Convert(converter = LegacyWarehouseCodeConverter.class)
@Column(name = "legacy_warehouse_code", length = 25)
private WarehouseCode legacyWarehouseCode;
~~~

`LegacyWarehouseCodeConverter` must also implement `AttributeConverter<WarehouseCode, Y>` with an appropriate storage type. The converter specified explicitly on this field overrides the automatic choice. Other `WarehouseCode` fields continue using the auto-apply converter.

Minimal example:

~~~java
@Converter
public class LegacyWarehouseCodeConverter
        implements AttributeConverter<WarehouseCode, String> {

    @Override
    public String convertToDatabaseColumn(WarehouseCode code) {
        return code == null ? null : "WH:" + code.value();
    }

    @Override
    public WarehouseCode convertToEntityAttribute(String value) {
        if (value == null) {
            return null;
        }
        if (!value.startsWith("WH:")) {
            throw new IllegalArgumentException(
                "Unsupported legacy warehouse code: " + value
            );
        }
        return new WarehouseCode(value.substring(3));
    }
}
~~~

The purpose here is illustrating how one column can store `WH:HN-01` while other columns store `HN-01`. Never change the data format of a real column without preparing migrations and backward-read support.

### 6.2. Disabling Conversion with `disableConversion`

JPA provides:

~~~java
@Convert(disableConversion = true)
private String rawText;
~~~

This is useful when an auto-apply converter targets `String` and a specific field **wants to keep the default basic mapping** of `String`.

Standalone scenario example:

~~~java
@Converter(autoApply = true)
public class TrimmedStringConverter
        implements AttributeConverter<String, String> {

    @Override
    public String convertToDatabaseColumn(String value) {
        return value == null ? null : value.trim();
    }

    @Override
    public String convertToEntityAttribute(String value) {
        return value;
    }
}
~~~

If this converter is registered, an entity can exclude a field that must preserve whitespace verbatim:

~~~java
@Column(name = "summary")
private String summary; // auto conversion may trim on write

@Convert(disableConversion = true)
@Column(name = "verbatim_text")
private String verbatimText; // persisted via regular String mapping
~~~

This example **illustrates the mechanism**, not a recommendation to enable trimming on every `String`. Silently altering text content can be inappropriate for proper names, digitally signed payloads, user messages, and domains requiring exact data preservation.

**Important note:** if you disable conversion on a custom-typed field like `WarehouseCode` for which the provider has no built-in basic mapping, bootstrapping or reading/writing may fail. `disableConversion = true` only turns off conversion; it does not supply an alternative storage mapping for an unsupported Java type.

### 6.3. Do Not Define Ambiguous Duplicate Auto-Apply Converters for the Same Type

For example, having two classes:

~~~java
@Converter(autoApply = true)
class WarehouseCodeConverterA
        implements AttributeConverter<WarehouseCode, String> {
    // ...
}

@Converter(autoApply = true)
class WarehouseCodeConverterB
        implements AttributeConverter<WarehouseCode, String> {
    // ...
}
~~~

When the same `WarehouseCode` type has multiple eligible auto-apply converters, configuration becomes ambiguous and the provider may fail or rely on proprietary tie-breaking rules. A stable design picks **one default converter per value type**, then uses `@Convert(converter = ...)` at exception sites. Do not rely on classpath scan order to pick a winner.

## 7. Placement of `@Convert` and Access Strategy

JPA supports two persistent state access strategies:

- **Field access:** mapping annotations sit on fields, e.g., `@Id` on a field; JPA accesses field values according to the mapping strategy.
- **Property access:** annotations sit on JavaBean getters; JPA accesses values through properties per corresponding rules.

If the entity uses field access:

~~~java
@Entity
public class Product {

    @Id
    private Long id;

    @Convert(converter = ProductCodeConverter.class)
    private ProductCode code;
}
~~~

If the entity uses property access, place the converter annotation on the getter:

~~~java
@Entity
public class Product {

    private Long id;
    private ProductCode code;

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @Convert(converter = ProductCodeConverter.class)
    public ProductCode getCode() {
        return code;
    }

    public void setCode(ProductCode code) {
        this.code = code;
    }
}
~~~

Placing `@Id` on the getter in the second example switches the entity to property access by default. Do not mix annotations across fields and getters arbitrarily; when needing a different access type for part of the model, declare `@Access` appropriately.

**Best practice:** place `@Convert` right alongside `@Column`, `@Basic`, and the other mapping annotations of that same attribute, consistent with the entity's access strategy.

## 8. Converters with Embeddables and Collections

Converters also apply to basic attributes inside more complex models such as `@Embeddable` or element collections. In some situations, `@Convert(attributeName = "...")` lets you target a specific attribute inside an embedded value.

### 8.1. Converter Directly on an Embeddable's Field

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Embeddable;

@Embeddable
public class ShipmentInfo {

    @Convert(converter = ProductCodeConverter.class)
    @Column(name = "tracking_code", length = 40)
    private ProductCode trackingCode;

    protected ShipmentInfo() {
    }
}
~~~

With an entity:

~~~java
@Entity
public class Shipment {

    @Id
    private Long id;

    @Embedded
    private ShipmentInfo info;
}
~~~

Here `ShipmentInfo` is an embedded object, not a standalone entity with a primary key. Its `trackingCode` attribute is converted as declared.

### 8.2. Specifying by Path via `attributeName`

When configuring conversion at the embedded attribute declaration site, specify the field name inside the embeddable:

~~~java
@Embedded
@Convert(
    attributeName = "trackingCode",
    converter = ProductCodeConverter.class
)
private ShipmentInfo info;
~~~

This is useful when an embeddable is reused in multiple places yet only one site needs a different converter. With nested embeddings, `attributeName` can be a dot-separated attribute path per JPA rules.

**Do not keep overlapping `@Convert` configurations in multiple places unintentionally.** Pick one clear place to declare the override. When targeting specific providers/versions, test the actual collection/Map mapping because path names and detailed support depend on mapping structure.

### 8.3. `@ElementCollection` and Map

A collection of basic/value types can use a converter for elements or embedded attributes per JPA rules. For example, storing warehouse codes in a collection table:

~~~java
@Entity
public class StockGroup {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "stock_group_warehouse",
        joinColumns = @JoinColumn(name = "group_id")
    )
    @Column(name = "warehouse_code", length = 20)
    private Set<WarehouseCode> warehouses = new HashSet<>();
}
~~~

If `WarehouseCodeConverter` is registered with `autoApply = true` and the element type is eligible, the provider can apply the converter to element values. For Maps or deeper embeddables, distinguish **keys, values, and nested attributes** before choosing `attributeName`, and check your specific specification/provider.

The converter here only transforms values; it does not determine the collection table name, foreign keys, or relationship structure—the collection mapping annotations retain that responsibility.

## 9. Attributes Where Converters Should Not / Cannot Apply by Default

The JPA specification restricts converter application at certain positions. Cases normally outside standard automatic application include:

| Case | Why Attention Is Needed |
|---|---|
| `@Id` and `@EmbeddedId` | Entity identifiers have their own mapping and identity rules; converters on IDs are not a portable guarantee of the specification |
| `@Version` | Version attributes serve optimistic locking and have specialized type/comparison rules |
| `@ManyToOne`, `@OneToMany`, `@OneToOne`, `@ManyToMany` relationships | These map entity associations, not basic values converted to one column |
| Attributes with `@Enumerated` | JPA already uses the declared enum mapping mechanism; do not mix arbitrarily with converters |
| Attributes with `@Temporal` | JPA already applies the corresponding temporal mapping; do not assume converters will apply |
| Non-persistent / `@Transient` attributes | There is no persistent column for JPA to convert |

For positions not guaranteed by the specification, a provider may offer proprietary extensions; code relying on such extensions **is no longer portable across standard JPA**.

### 9.1. Enums: `@Enumerated` Differs from Converters

Familiar enum mapping:

~~~java
public enum OrderStatus {
    NEW, PAID, CANCELLED
}

@Enumerated(EnumType.STRING)
@Column(name = "status", length = 20)
private OrderStatus status;
~~~

Here JPA uses enum constant names like `PAID` as stored strings, following `EnumType.STRING` rules.

If custom SQL codes such as `"N"`, `"P"`, `"C"` are desired, consider a dedicated enum converter, **but do not attach `@Enumerated` at the same time on the converted field**. Converters are especially helpful when the database format differs from constant names and backward compatibility must be controlled.

For example:

~~~java
@Converter
public class OrderStatusCodeConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus status) {
        if (status == null) {
            return null;
        }
        return switch (status) {
            case NEW -> "N";
            case PAID -> "P";
            case CANCELLED -> "C";
        };
    }

    @Override
    public OrderStatus convertToEntityAttribute(String code) {
        if (code == null) {
            return null;
        }
        return switch (code) {
            case "N" -> OrderStatus.NEW;
            case "P" -> OrderStatus.PAID;
            case "C" -> OrderStatus.CANCELLED;
            default -> throw new IllegalArgumentException(
                "Unknown order status code: " + code
            );
        };
    }
}
~~~

Usage:

~~~java
@Convert(converter = OrderStatusCodeConverter.class)
@Column(name = "status", length = 1, nullable = false)
private OrderStatus status;
~~~

The `switch` expression requires a Java version supporting it; this example targets Java 17. With custom enum converters, account for historical data when changing codes, because changing from `PAID` to `P` does not update already stored rows automatically.

### 9.2. Do Not Confuse Converters with Associations or Embeddables

If an object has multiple attributes needing storage in multiple columns, `@Embeddable`/`@Embedded` is usually better than a single-column converter. If an object is an entity with its own identity and associations to other objects, use `@ManyToOne`, `@OneToOne`, etc., instead of flattening an entity into a string via a converter.

Converters fit best when **one Java-layer value has one basic representation at the database layer**.

## 10. Converters in JPQL and Native SQL

### 10.1. JPQL Queries on Converted Attributes

Entity `Product` has a `code` attribute of type `ProductCode`:

~~~java
List<Product> products = entityManager.createQuery(
        "SELECT p FROM Product p WHERE p.code = :code",
        Product.class)
    .setParameter("code", new ProductCode("SP-001"))
    .getResultList();
~~~

At the JPQL level, `p.code` is the **Java attribute `ProductCode`**. When the provider generates SQL and binds the parameter for comparing the converted attribute, it has mapping context to convert the value using the corresponding converter.

Conceptually, the SQL could look like:

~~~sql
SELECT id, product_code, title
FROM product
WHERE product_code = ?;
-- Actual parameter: "SP-001"
~~~

Do not mistake `ProductCode` for a column name. JPQL works with entities and properties; SQL works with tables, columns, and JDBC values.

Complex JPQL operations, database functions, and literals do not always carry clear enough context to convert a custom value type. If parameter binding runs into issues, check parameter types and provider metadata rather than concatenating values into JPQL strings.

### 10.2. Native SQL Does Not Automatically Convert Every Value Object Parameter

In `createNativeQuery` or plain JDBC, raw SQL does not necessarily carry mapping context for `ProductCode` on every parameter. For example:

~~~java
entityManager.createNativeQuery(
    "SELECT * FROM product WHERE product_code = ?"
).setParameter(1, "SP-001").getResultList();
~~~

Here the stored `String` value is passed explicitly. If you need to convert a `ProductCode` into its column form in native query code, use an explicit conversion helper or strongly typed provider APIs; do not assume a `new ProductCode(...)` parameter will always be recognized automatically in native SQL.

If returning full entities via JPA mapping:

~~~java
List<Product> products = entityManager.createNativeQuery(
    "SELECT id, product_code, title FROM product WHERE product_code = ?",
    Product.class
).setParameter(1, "SP-001")
 .getResultList();
~~~

The provider can materialize entities and apply `Product.code`'s mapping/converter on the result side. Native query results must return all columns needed to map the entity.

### 10.3. JPQL UPDATE, Caching, and Domain Logic

With managed entities, replacing a value object is seen by the provider as an attribute change during dirty checking whenever the values differ. However, a converter does not magically turn an object into a tracked mutable value object.

If `ProductCode` were mutable and code modified its internals without replacing the field reference, change detection would depend on the provider's dirty-checking/snapshot mechanism. **Prefer immutable value objects**, create a new instance when changing values, and implement consistent `equals()/hashCode()`.

When using JPQL bulk updates or direct JDBC operations, changes can bypass managed entity state cached in the persistence context. Converters do not replace the need to keep context and transactions synchronized.

## 11. Limitations to Design For Up Front

### 11.1. Converters Are Not Schema Migrations

From:

~~~java
@Convert(converter = ProductCodeConverter.class)
@Column(name = "product_code", length = 40)
private ProductCode code;
~~~

you cannot conclude the database actually has `VARCHAR(40)`. The schema might currently use `CHAR(20)`, `VARCHAR(10)`, or another type. Check the real DDL and apply controlled migrations when changing storage layout.

Switching a converter from storing `"SP-001"` to `"P:SP-001"` is also a **data format** change. If the database already contains old values, the new converter needs backward-compatible reading or a data migration.

### 11.2. Converters Do Not Replace Validation

`ProductCode`'s constructor can check validity when code creates new objects, yet data from both the database and APIs must still be handled rigorously.

- `@Column(nullable = false)` describes NULL metadata/constraints.
- `@Column(length = 40)` describes column length during schema generation.
- The converter translates values between two types.
- Bean Validation or domain validation enforces business rules.
- Database constraints protect data integrity at the storage layer.

These responsibilities reinforce each other; do not cram all of them into `convertToDatabaseColumn`.

### 11.3. Converters Do Not Solve Encryption and Security on Their Own

You may see converters that "encrypt" strings before storage. Protecting sensitive data, however, also involves key management, algorithms, key rotation, querying/indexing, threat modeling, and access policies.

Do not implement a simplistic encryption converter and assume security requirements are met. If encryption at rest or field-level encryption is required, use a properly designed, audited security solution with sound key management.

### 11.4. Cost When Converters Have Side Effects

A converter may run during flush, load, query binding, or internal provider checks. Avoid:

- Making network/HTTP calls or extra database queries inside a converter.
- Reading current time or randomness to produce varying results across calls.
- Mutating input objects unexpectedly.
- Logging sensitive values.
- Depending on a new transaction or beans with unclear lifecycles.

An ideal converter is a deterministic transformation function: given the same valid input, it returns the same value, handles nulls explicitly, and has no external dependencies.

## 12. When to Use a Converter vs. Another Mapping?

| Need | Typically Appropriate Approach |
|---|---|
| Single-value domain object stored in one column | `AttributeConverter<X,Y>` |
| Multi-component value object stored in multiple columns | `@Embeddable` + `@Embedded` |
| Object with independent identity and lifecycle | `@Entity` and JPA associations |
| Enum storing constant names | `@Enumerated(EnumType.STRING)` |
| Enum storing custom codes | Explicit converter without `@Enumerated` |
| Column using specialized DB type beyond basic JPA/JDBC mapping | Provider mapping/extension or appropriate JDBC configuration |
| Only renaming a column or changing length | `@Column`, no converter needed |
| Computed value not persisted | `@Transient` or domain method |
| Transforming payload format solely for API output | Handle in API/domain layer instead of forcing into a persistence converter |

Having a custom Java class does not automatically make a converter the right choice. Evaluate whether the object represents **a single value** or a multi-component structure/relationship/aggregate.

## 13. Common Errors and Fixes

### Error 1: `No basic type mapping` or Mapping Failure for Custom Class

~~~java
private ProductCode code; // no @Convert, no autoApply
~~~

If the provider does not know how to map `ProductCode`, bootstrapping may fail or persistence operations may error out. Declare `@Convert(converter = ProductCodeConverter.class)` or register an appropriate auto-apply converter.

### Error 2: Set `autoApply=true` Yet Converter Does Not Run

Check:

1. Is the converter included in scanning/registration for the active persistence unit?
2. Does type `X` match the attribute type exactly?
3. Does the attribute belong to a group excluded from auto-apply, such as `@Id`, `@Version`, associations, or fields with `@Enumerated`?
4. Is `@Convert(disableConversion = true)` or an explicit converter declared at a related mapping site?
5. Are you using JPA mappings rather than native SQL lacking conversion metadata?

### Error 3: Auto-Apply Converter Affects Too Many Attributes

~~~java
@Converter(autoApply = true)
public class UppercaseConverter
        implements AttributeConverter<String, String> {
    // ...
}
~~~

Such a converter can apply broadly to `String` across the PU, altering data unintentionally. If you only need to normalize domain codes, introduce a dedicated value type like `ProductCode` and target the converter at that type.

### Error 4: Reading Legacy Data Throws an Exception

~~~java
@Override
public ProductCode convertToEntityAttribute(String value) {
    return new ProductCode(value);
}
~~~

If the DB holds values invalid under new rules, the constructor throws an error. Decide how to handle legacy rows via migrations, backward-compatible parsing, or data-cleansing workflows. Do not swallow exceptions and return `null`, as that hides corrupted data.

### Error 5: Combining `@Enumerated` and `@Convert`

~~~java
@Enumerated(EnumType.STRING)
@Convert(converter = OrderStatusCodeConverter.class)
private OrderStatus status;
~~~

This configuration conflicts with portable converter usage specified by JPA. Pick one strategy: persist enum names with `@Enumerated` or custom codes with a converter.

### Error 6: Using a Converter on `@Id` or Relations and Expecting Universal Provider Support

Those positions carry dedicated mapping rules and lack the standard portable converter guarantees of basic attributes. If vendor mechanisms are unavoidable, read provider docs and test integration on your exact version.

### Error 7: Converter Returns a Type Incompatible with the Column

For example, a converter returns `String` `"SP-001"` while the schema declares `BIGINT`. Converters do not alter column types. Align type `Y`, JDBC mapping, and SQL type; manage schema changes separately.

### Error 8: Mutable Data Types Cause Surprising Dirty Checking

If a converter uses a custom mutable class without stable value comparison, the provider may struggle to detect changes or flush at unexpected times. Prefer immutable value objects with clear `equals()/hashCode()` and update by replacing with a new instance.

## 14. Practice Exercises

### Exercise 1: Choosing Application Mode

An application uses `WarehouseCode` across 12 entities. Every column stores uppercase strings like `"HN-01"` with no exceptions.

**Recommendation:** use a `WarehouseCodeConverter` with `@Converter(autoApply = true)` and ensure it is registered in the persistence unit. Entities simply declare `WarehouseCode` attributes; `@Column` can still specify column name, length, and nullability.

If one legacy column uses `"WH:HN-01"`, place `@Convert(converter = LegacyWarehouseCodeConverter.class)` explicitly on that column.

### Exercise 2: Predicting Data Types

~~~java
@Converter(autoApply = false)
public class PercentageConverter
        implements AttributeConverter<Percentage, BigDecimal> {

    @Override
    public BigDecimal convertToDatabaseColumn(Percentage value) {
        return value == null ? null : value.asDecimal();
    }

    @Override
    public Percentage convertToEntityAttribute(BigDecimal value) {
        return value == null ? null : Percentage.fromDecimal(value);
    }
}
~~~

Questions:

- What is `X`? **`Percentage`**.
- What is `Y`? **`BigDecimal`**.
- Does it apply automatically to every `Percentage`? **No**, because `autoApply = false`.
- To apply it to field `discount`, what do you declare? **`@Convert(converter = PercentageConverter.class)`**.
- Must the SQL column be `DECIMAL(7,4)`? **No**; choose appropriate precision/scale and schema based on actual values.

### Exercise 3: Determining Which Converter Is Selected

Suppose `WarehouseCodeConverter` has `autoApply = true`. In an entity:

~~~java
private WarehouseCode mainWarehouse;

@Convert(converter = LegacyWarehouseCodeConverter.class)
private WarehouseCode legacyWarehouse;

@Convert(disableConversion = true)
private String rawNote;
~~~

**Result:** `mainWarehouse` uses the auto-apply converter. `legacyWarehouse` uses the explicit converter. `rawNote` disables conversion; since it is `String`, it can continue using standard basic mapping. On a custom type like `WarehouseCode`, disabling conversion without an alternative mapping will likely cause persistence to fail.

### Exercise 4: Distinguishing Value Objects and Entities

A problem has `Address` containing `street`, `city`, and `postalCode`, each needing its own column in the customers table. Should you write a converter turning the whole `Address` into a string?

**Hint:** normally use `@Embeddable` and `@Embedded` so columns stay structured, queryable, and constrained. A single-column converter fits better when the explicit goal is storing a single normalized value.

### Exercise 5: Migration Thinking

The database holds status codes `"PAID"` and `"NEW"`. A new converter expects `"P"` and `"N"`. What happens if you only change the converter source code without updating legacy data?

**Answer:** the new converter may fail to recognize old values on read, causing errors. You need compatible reading during transition or controlled schema/data migrations; only afterward drop legacy reading paths if appropriate.

## 15. Core Takeaways

- **`AttributeConverter<X,Y>` converts between Java value type `X` and storage type `Y`** via `convertToDatabaseColumn` and `convertToEntityAttribute`.
- **`@Convert(converter = ...)` selects an explicit converter** for a specific attribute or mapping site.
- **`@Converter(autoApply = true)` enables automatic application** to eligible persistent attributes of type `X` within a persistence unit where the converter is registered.
- **Explicit converters can override automatic selection; `@Convert(disableConversion = true)` disables conversion**, though it is only viable when another valid data mapping exists.
- **Converters do not replace `@Column`, Bean Validation, migrations, or transaction management.** They convert values, while the database stores according to the actual schema.
- **Do not apply converters arbitrarily to `@Id`, `@Version`, associations, `@Enumerated`, or `@Temporal`** if you want specification-level portability.
- **Prefer immutable value objects, deterministic conversion logic, and explicit null rules** to avoid bugs during dirty checking and data loading.
- **When modifying a converter, check already stored data** and evaluate every entity affected by `autoApply`.

Understanding the difference between explicit and automatic conversion lets JPA models preserve rich domain value types in Java while managing relational database storage consistently.
