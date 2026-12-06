# AttributeConverter for Value Objects and Its Limitations

In Java, many business concepts deserve to be modeled as **value objects** rather than using raw `String`, `Long`, or `BigDecimal`. For instance, `Sku` represents a valid product code, `EmailAddress` represents a validated email address, and `CurrencyCode` represents a currency code. These types place business rules right at value construction and prevent mixing up strings that carry different meanings.

Relational databases, however, typically store such values in simple columns like `VARCHAR`, `BIGINT`, or `DECIMAL`. In JPA/Hibernate, **`AttributeConverter<X, Y>`** solves the case where a Java attribute of type `X` needs to be represented as a stored value of type `Y`. Hibernate invokes the converter when reading and writing the mapped attribute, allowing business code to work with `X` while the database holds a simple column value.

This lesson uses **Jakarta Persistence** (`jakarta.persistence.*`) and Hibernate ORM. Older JPA projects using `javax.persistence.*` share similar concepts, though namespaces and library versions must align.

## 1. Why Not Use `String` for Everything?

Consider a product entity:

~~~java
@Entity
public class Product {
    @Id
    private Long id;

    private String sku;
    private String name;

    protected Product() {}
}
~~~

Here both `sku` and `name` are `String`. The compiler cannot stop a developer from assigning a product name into the SKU field. Every place accepting `String sku` must also remember how to validate it: length limits, whether spaces are allowed, and how casing is handled.

We can encapsulate those rules in a Java type:

~~~java
Sku sku = Sku.of(" sp-001 ");
System.out.println(sku.value()); // SP-001
~~~

A `Sku` value can enforce rules: after normalization, the code contains only uppercase Latin letters, digits, and hyphens, with a length of 3 to 32 characters. Business methods can then accept `Sku` rather than an arbitrary string:

~~~java
public void changeSku(Sku newSku) {
    this.sku = Objects.requireNonNull(newSku);
}
~~~

To store `Sku` in a `VARCHAR(32)` column, however, the ORM must know how to **convert between the two types**. That is the role of `AttributeConverter`.

### How Does a Value Object Differ from an Entity?

| Criterion | Value Object like `Sku` | Entity like `Product` |
| --- | --- | --- |
| Identity | Typically identified by its value itself | Has an entity ID, usually a primary key |
| Equality semantics | Two `Sku` instances with the same code represent the same value | Two entities may represent the same record even if they are distinct Java instances |
| Lifecycle | Typically created/replaced as a value | Managed by JPA through new, managed, detached, removed states |
| Storage location | Can reside in one or more columns of another entity | Has entity mapping and typically its own records |
| Required annotations | Does not need `@Entity` when using an appropriate converter | Requires valid entity mapping, including an identifier |

**Value objects do not always require a converter.** If one has multiple components needing separate querying, `@Embeddable` may fit better. A converter is especially suited when a Java value maps to **a single basic column value**.

## 2. The Contract of `AttributeConverter<X, Y>`

JPA defines the interface:

~~~java
package jakarta.persistence;

public interface AttributeConverter<X, Y> {
    Y convertToDatabaseColumn(X attribute);
    X convertToEntityAttribute(Y dbData);
}
~~~

The two type parameters mean:

- **`X`:** the Java-side attribute type, e.g., `Sku`.
- **`Y`:** the intermediate type used for storage via JDBC, e.g., `String`.

The two methods convert in opposite directions:

~~~text
Java Application                     JPA/Hibernate                        Database
Product.sku: Sku("SP-001")  --convertToDatabaseColumn-->  VARCHAR: "SP-001"
Product.sku: Sku("SP-001")  <--convertToEntityAttribute---  VARCHAR: "SP-001"
~~~

On **write**, the provider reads the Java attribute and calls `convertToDatabaseColumn` to obtain the database-side value. On **read**, the provider retrieves the column value and calls `convertToEntityAttribute` to reconstruct the entity attribute.

Type `Y` should be a basic type that the provider can map cleanly to JDBC, such as `String`, `Integer`, `Long`, `BigDecimal`, or a supported Java temporal type. `AttributeConverter` **does not invent arbitrary JDBC mechanisms** for complex `Y` types.

### A Converter Is Not an Entity Lifecycle Manager

`AttributeConverter` only converts **an attribute value**; it does not provide:

- A new entity ID.
- A separate `EntityManager` or transaction.
- Foreign-key relationships between entities.
- Multi-table reading/writing.
- Custom object change-tracking mechanisms.

Those belong to entity mapping, the persistence context, transactions, and other ORM mechanisms.

## 3. Building an Immutable `Sku` Value Object

First, create a plain Java value class. It needs no `@Entity`, no `@Id`, and no JPA no-arg constructor.

**`Sku.java`:**

~~~java
package com.example.catalog.domain;

import java.util.Locale;
import java.util.Objects;

public final class Sku {
    private final String value;

    private Sku(String value) {
        this.value = value;
    }

    public static Sku of(String raw) {
        String normalized = Objects.requireNonNull(raw, "sku")
            .trim()
            .toUpperCase(Locale.ROOT);

        if (!normalized.matches("[A-Z0-9-]{3,32}")) {
            throw new IllegalArgumentException(
                "SKU must consist of 3-32 characters A-Z, 0-9, or -"
            );
        }

        return new Sku(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        return other instanceof Sku sku
            && value.equals(sku.value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
~~~

Notable design traits:

1. **`final` class and `final` field:** once created, a `Sku` cannot be mutated in place.
2. **Factory `of(...)`:** all values pass through the same validation and normalization rules.
3. **`Locale.ROOT`:** prevents locale-dependent uppercase conversion differences across machines.
4. **Value-based `equals`/`hashCode`:** `Sku.of("sp-001")` and `Sku.of("SP-001")` are equal in business meaning.
5. **No Hibernate dependency:** the class works in the domain layer, plain Java tests, and other business layers.

Uppercase normalization here is an **illustrative SKU rule**. For other data—such as email addresses or case-sensitive codes—do not apply the same rule automatically without checking business requirements.

## 4. Writing `SkuConverter`

Create a class implementing `AttributeConverter<Sku, String>` annotated with `@Converter`.

**`SkuConverter.java`:**

~~~java
package com.example.catalog.persistence;

import com.example.catalog.domain.Sku;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class SkuConverter implements AttributeConverter<Sku, String> {

    @Override
    public String convertToDatabaseColumn(Sku attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public Sku convertToEntityAttribute(String dbData) {
        return dbData == null ? null : Sku.of(dbData);
    }
}
~~~

On write, `Sku("SP-001")` becomes `"SP-001"`. On read, the database string `"SP-001"` passes through `Sku.of(...)` to return a validated value object.

`@Converter(autoApply = false)` means the converter is declared but **not automatically applied to every `Sku` attribute**. Attributes wanting the converter must opt in with `@Convert` or an equivalent mapping.

### Handling `null`

In the example, both directions map `null` to `null`. This works well when an attribute is optional. However:

- A converter does not determine whether a column allows `NULL`; that belongs to the schema and column metadata.
- For required attributes such as a product SKU, combine domain checks with `@Column(nullable = false)` and an actual `NOT NULL` database constraint.
- You can design a converter that maps `null` to a substitute value, but exercise extreme caution to avoid blurring "missing value" with "default value."

A converter can also encounter invalid legacy data on read: if `dbData = "invalid sku!"`, `Sku.of(dbData)` throws an exception. That can be desirable for catching corrupted data, though deploying into an existing system requires planning data cleanup or schema migration beforehand.

## 5. Using the Converter on an Entity Attribute

Annotate the attribute with `@Convert(converter = SkuConverter.class)`:

**`Product.java`:**

~~~java
package com.example.catalog.domain;

import com.example.catalog.persistence.SkuConverter;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = SkuConverter.class)
    @Column(name = "sku", nullable = false, unique = true, length = 32)
    private Sku sku;

    @Column(name = "name", nullable = false, length = 160)
    private String name;

    @Column(name = "price", nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    protected Product() {
        // JPA uses the no-arg constructor.
    }

    public Product(Sku sku, String name, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        this.name = Objects.requireNonNull(name);
        this.price = Objects.requireNonNull(price);
        if (name.isBlank() || name.length() > 160 || price.signum() < 0) {
            throw new IllegalArgumentException("Invalid product details");
        }
    }

    public Long getId() {
        return id;
    }

    public Sku getSku() {
        return sku;
    }

    public void changeSku(Sku sku) {
        this.sku = Objects.requireNonNull(sku);
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }
}
~~~

Suppose PostgreSQL already has the schema:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(32) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    price NUMERIC(15, 2) NOT NULL CHECK (price >= 0)
);
~~~

| Java Component | SQL Mapping |
| --- | --- |
| `Product` | Table `products` |
| `Product.id: Long` | `id BIGINT PRIMARY KEY` |
| `Product.sku: Sku` | `sku VARCHAR(32)`, via `SkuConverter` |
| `Product.name: String` | `name VARCHAR(160)` |
| `Product.price: BigDecimal` | `price NUMERIC(15,2)` |

**There is no column of type `Sku` in the table.** The database stores the string `SP-001`. The `Sku` object exists only in Java; Hibernate uses the converter to bridge the two representations.

When writing business rules such as validating a SKU, we work with `Sku`; when optimizing indexes, enforcing uniqueness, or running SQL, we look at `VARCHAR(32)` and actual database constraints.

## 6. Write and Read Flow Through Hibernate

Assume the application has initialized `EntityManagerFactory emf` with a matching connection and table.

### Writing a Product

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;
import java.math.BigDecimal;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = new Product(
        Sku.of("sp-001"),
        "Notebook",
        new BigDecimal("75000.00")
    );

    em.persist(product);
    tx.commit();
} catch (RuntimeException e) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw e;
} finally {
    em.close();
}
~~~

When Hibernate performs the insert, conceptually it reads `product.getSku()`, calls `convertToDatabaseColumn`, and passes `"SP-001"` down to JDBC. Illustrative SQL:

~~~sql
INSERT INTO products (sku, name, price)
VALUES ('SP-001', 'Notebook', 75000.00);
~~~

Actual SQL may use `?` or named parameter binding, include ID retrieval, and execute at different times depending on key generation and flush strategy. A converter does not replace a transaction; the write is finalized only when the transaction commits successfully.

### Reading Back from the Database

~~~java
EntityManager em = emf.createEntityManager();

try {
    Product product = em.find(Product.class, productId);

    if (product != null) {
        Sku sku = product.getSku();
        System.out.println(sku.value()); // e.g., SP-001
    }
} finally {
    em.close();
}
~~~

Assuming the SQL row holds `SP-001`, Hibernate materializes the entity by converting `String` to `Sku` via `convertToEntityAttribute`. If a read is served from the persistence context or cache, execution does not necessarily invoke the converter on every getter call; the mapping semantics remain a Java attribute of type `Sku`.

### Updating the Attribute

~~~java
Product product = em.find(Product.class, productId);
product.changeSku(Sku.of("sp-002"));
~~~

Within an active transaction, Hibernate can detect the change via *dirty checking*, invoke the converter for the new value, and send an `UPDATE` to the database on flush. Exact SQL timing depends on the persistence context and flush mode.

With an **immutable** value object like `Sku`, replacing the entire instance with a new value is generally easier to reason about than mutating a mutable object inside the entity.

## 7. Explicit Declaration vs. Automatic Application

Two common ways to apply a converter are **`@Convert` on the attribute** and **`@Converter(autoApply = true)` on the converter class**.

### Option A — Explicit on the Attribute

~~~java
@Converter(autoApply = false)
public class SkuConverter implements AttributeConverter<Sku, String> {
    // Two conversion methods.
}
~~~

~~~java
@Convert(converter = SkuConverter.class)
private Sku sku;
~~~

**Advantage:** looking at the entity immediately shows which conversion rule applies; ideal when only a few fields need conversion or one Java type has multiple database representations.

**Limitation:** requires adding `@Convert` on every mapped attribute; forgetting it can cause JDBC type resolution errors at bootstrap.

### Option B — Automatic for Compatible Attributes

~~~java
@Converter(autoApply = true)
public class SkuConverter implements AttributeConverter<Sku, String> {
    // Two conversion methods.
}
~~~

Once the converter is discovered/registered by the provider, it can automatically apply to eligible **basic attributes** of type `Sku` in the same persistence unit:

~~~java
@Column(name = "sku", length = 32)
private Sku sku;
~~~

You do not necessarily need `@Convert` if auto-apply works as expected.

**Advantage:** convenient for value types that have one consistent storage format used across many entities.

**Limitation:** wide blast radius. Accidentally enabling auto-apply for common types like `String` or `Long` can convert unintended attributes. If multiple auto-apply converters exist for the same type, resolve the conflict explicitly rather than assuming the provider picks the desired one.

A `@Converter` class must also be included in metadata through discovery or explicit registration matching your JPA/Hibernate bootstrap setup. Do not assume a converter class placed in an arbitrary package on the classpath is scanned automatically by every provider configuration.

### Disabling Automatic Conversion on a Field

`@Convert(disableConversion = true)` requests disabling converter application on a specific attribute:

~~~java
@Convert(disableConversion = true)
@Column(name = "raw_note")
private String rawNote;
~~~

This example is useful when an auto-apply converter exists for `String` and `rawNote` should use the default mapping. **If applied to `Sku` when the provider has no other mapping for `Sku`, disabling the converter may render the attribute unmappable**. Disabling conversion does not make Hibernate magically know how to persist an arbitrary value object.

### Converter on an `@Embeddable` Attribute

When an embeddable contains a basic attribute needing conversion, `@Convert` can be placed directly on that attribute:

~~~java
@Embeddable
public class ProductLabel {
    @Convert(converter = SkuConverter.class)
    @Column(name = "label_sku", length = 32)
    private Sku labelSku;

    protected ProductLabel() {}
}
~~~

An entity containing `@Embedded ProductLabel label` stores `labelSku` using the converter and corresponding mapping. JPA also supports `@Convert(attributeName = "...")` for overriding conversions on nested embeddable attributes; the path must match the exact attribute structure. Placing `@Convert` directly on the field is clearest in simple cases.

## 8. One Converter Maps One Basic Attribute: The Most Important Limitation

`AttributeConverter<X, Y>` produces **one database value corresponding to one mapped basic attribute**. It does not automatically split an object across multiple SQL columns.

Consider a `Money` value with:

~~~java
public final class Money {
    private final BigDecimal amount;
    private final Currency currency;

    // Constructor, getters, and business rules...
}
~~~

To store **amount** and **currency code** independently as two columns:

~~~text
amount          NUMERIC(15, 2)
currency_code   VARCHAR(3)
~~~

an `AttributeConverter<Money, String>` cannot generate these two columns automatically. If the converter encodes `Money` into a string like `"75000|VND"`, to the database it is still **one column**, making numeric queries, sorting, and indexing by amount much harder.

For two independent columns, `@Embeddable` is usually more suitable:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
public class MonetaryAmount {
    @Column(name = "amount", nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", nullable = false, length = 3)
    private String currencyCode;

    protected MonetaryAmount() {
    }

    public MonetaryAmount(BigDecimal amount, String currencyCode) {
        this.amount = Objects.requireNonNull(amount);
        this.currencyCode = Objects.requireNonNull(currencyCode);
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrencyCode() {
        return currencyCode;
    }
}
~~~

In an entity:

~~~java
@Entity
public class Invoice {
    @Id
    private Long id;

    @Embedded
    private MonetaryAmount total;

    protected Invoice() {
    }
}
~~~

Key distinctions:

| Goal | `AttributeConverter` | `@Embeddable` |
| --- | --- | --- |
| Wrap a `String` code as a `Sku` type | Very suitable | Usually unnecessary |
| Store a value object as a single column value | Suitable | Also possible depending on model |
| Store a value object across multiple separate columns | Not supported automatically | Suitable |
| Query on individual components of a value object | Limited once encoded into one column | Natural thanks to separate columns |
| Enforce constraints and indexes per component | Difficult with a combined string | Straightforward |
| Define entity relationships via foreign keys | No | Also does not directly replace `@ManyToOne` |
| Create records with independent identity | No | No; requires `@Entity` |

## 9. Storing Enums with Business Codes

A common use case is storing an enum using stable codes like `N`, `P`, `C` instead of enum names or ordinals.

~~~java
public enum OrderStatus {
    NEW,
    PAID,
    CANCELLED
}
~~~

If storing enum names suffices, `@Enumerated(EnumType.STRING)` is usually enough:

~~~java
@Enumerated(EnumType.STRING)
private OrderStatus status;
~~~

When the database must store custom codes, a converter works well:

~~~java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus value) {
        if (value == null) {
            return null;
        }

        return switch (value) {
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
                "Unknown status code: " + code
            );
        };
    }
}
~~~

Entity usage:

~~~java
@Convert(converter = OrderStatusConverter.class)
@Column(name = "status_code", nullable = false, length = 1)
private OrderStatus status;
~~~

**Do not also place `@Enumerated` on the `status` field using the converter.** Under JPA rules, attributes annotated with `@Enumerated` are not normal targets for `AttributeConverter`; combining both mechanisms on the same attribute invites conflicts or non-portable behavior.

Additionally, avoid `EnumType.ORDINAL` for enums whose declaration order may change: inserting/adding constants can cause old integers to map to different states. A converter with custom codes helps keep database values stable across Java enum renames, provided the code mapping table is maintained intentionally.

## 10. Places Where `AttributeConverter` Is Not Guaranteed by JPA

Not every entity attribute can take a converter and behave in a standard, portable manner. Key cases:

| Location or Mapping Type | Converter Applicability Under JPA | Typically Appropriate Approach |
| --- | --- | --- |
| Basic attribute without special mapping | Primary supported case | `@Convert` or `autoApply` |
| Basic attribute inside an embeddable | Supported under appropriate mapping rules | `@Convert` on field or via appropriate override |
| `@Id` / `@EmbeddedId` attribute | Not guaranteed by JPA for standard conversion | Choose a supported ID type or intentional provider-specific solution |
| `@Version` attribute | Not guaranteed by JPA | Use a provider-supported version type |
| `@ManyToOne`, `@OneToOne`, and relationships | No | Use relationship mapping and foreign keys |
| Attribute with `@Enumerated` | Standard conversion does not apply | Choose `@Enumerated` **or** a converter |
| Attribute with `@Temporal` | Standard conversion does not apply | Use temporal mapping or redesign attribute type |
| Object needing multiple columns | Cannot split multi-column automatically | `@Embeddable` or custom mapping |
| Object needing multiple tables/rows | No | Entity, association, or collection mapping |
| SQL bypassing JPA attribute mapping | Not applied by default | Manual conversion or appropriate result mapping |

For IDs, versions, relationships, `@Enumerated` enums, and `@Temporal` fields, if a specific provider happens to accept a converter, treat it as **provider-specific or non-portable behavior** and check documentation for that exact version; never design assuming every JPA provider behaves identically.

### Converters Do Not Directly Replace `@ManyToOne`

Do not treat a relationship to another entity as a value a converter can turn into a foreign key:

~~~java
@ManyToOne
@JoinColumn(name = "customer_id")
private Customer customer;
~~~

This is an **association**, part of the relational model managed by JPA. Storing just a customer ID as a plain value in a table without a relationship is a different model where you must manage referential consistency yourself.

### Converters Do Not Define Keys or Versions

Using `ProductId` instead of `Long` on `@Id` can be tempting. However, `@Convert(converter = ProductIdConverter.class)` on an ID is not a portable capability guaranteed by JPA. Typed ID requirements may require compatible basic types, provider-supported identifier mechanisms, or Hibernate-specific mappings; evaluate before adopting.

Similarly, `@Version` drives ORM optimistic locking and requires a compatible type. Never use a converter to alter version representation arbitrarily without explicit support.

## 11. Queries in JPQL, Criteria, and Native SQL

For `Product.sku` mapped with a converter, **JPQL operates on the entity's Java type**, not directly on the SQL column string.

Typed JPQL query example:

~~~java
Sku requestedSku = Sku.of("sp-001");

Product product = em.createQuery(
        "select p from Product p where p.sku = :sku",
        Product.class
    )
    .setParameter("sku", requestedSku)
    .getSingleResult();
~~~

Here `:sku` has logical type `Sku`; because the comparison references mapped attribute `p.sku`, Hibernate has converter metadata to bind the parameter to the matching JDBC type. If no row matches, `getSingleResult()` throws `NoResultException` (unless the query API/version provides an alternative result method); handle missing results per business needs.

Written with the Criteria API:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Product> query = cb.createQuery(Product.class);
Root<Product> root = query.from(Product.class);

query.select(root).where(
    cb.equal(root.get("sku"), Sku.of("SP-001"))
);

List<Product> matches = em.createQuery(query).getResultList();
~~~

In real code, import `jakarta.persistence.criteria.CriteriaBuilder`, `CriteriaQuery`, and `Root`. When querying through a mapped attribute path, the provider has the context to apply conversion.

### Distinguishing Native SQL Queries

With a native query:

~~~java
List<?> rows = em.createNativeQuery(
        "select id from products where sku = :sku"
    )
    .setParameter("sku", "SP-001")
    .getResultList();
~~~

Native SQL references **database columns and types**. Do not assume the provider will locate `SkuConverter` and automatically convert every native SQL parameter; the example above passes a `String` matching the `VARCHAR` column. When operating through an API/query lacking mapped attribute path metadata, the application may need explicit conversion or provider-specific type configuration.

**Nor does a converter turn SQL into queries over object properties.** If a SKU is combined, encrypted, or hashed, SQL operators like `LIKE`, `ORDER BY`, and column indexes operate on the **converted value**, which may behave completely differently from Java object comparisons.

## 12. Conversion Rules Must Fit Data Characteristics

A good converter is **predictable, stable, and consistent**. Write and read conversions must round-trip the necessary business information.

For `Sku`:

~~~text
Sku.of(" sp-001 ") → Sku("SP-001")
convertToDatabaseColumn → "SP-001"
convertToEntityAttribute → Sku("SP-001")
~~~

Normalization happens before or during `Sku` creation, so the object never holds two distinct representations for the same code.

For more complex value objects, ask:

1. Is the data **one logical value** suited for storage in one column?
2. After writing and reading back, is all required information preserved?
3. Are the column's name, type, length, precision, and `NULL` semantics adequate?
4. Will the database format stay compatible across application upgrades?
5. Does the database need to filter, sort, join, or index on sub-parts of the value?
6. Can existing database rows be read by the new converter?

### Be Especially Careful with Monetary Amounts

Never store `BigDecimal` via:

~~~java
return amount.toString() + " VND";
~~~

and expect the database to perform exact arithmetic, numeric comparisons, numeric indexing, or currency conversion. When numeric operations are needed, use a `DECIMAL/NUMERIC` column for the amount and a separate column for the currency code where appropriate. For a simple wrapper around `BigDecimal`, converting to `BigDecimal` is usually better than converting to `String`.

### Be Especially Careful with Dates and Times

An `Instant`, a local `LocalDateTime`, a time zone `ZoneId`, and a calendar `LocalDate` are distinct concepts. Before writing a converter to serialize them as strings, check whether Hibernate/JDBC already supports direct mapping and whether the database needs range queries.

Never add `@Temporal` to modern `java.time` types out of old habit. `@Temporal` was meant for legacy temporal types like `java.util.Date`/`Calendar` in JPA. On attributes marked `@Temporal`, a converter is not a standard companion mechanism.

## 13. Immutability and Change Detection

Hibernate tracks changes on managed entities via snapshot/dirty checking or bytecode enhancement, depending on configuration.

When a converter works with an **immutable** value object such as `Sku`, the application replaces the entire object:

~~~java
product.changeSku(Sku.of("SP-002"));
~~~

This is unambiguous: before and after attribute values differ according to `equals`; Hibernate detects the change and writes the new column value when synchronizing the persistence context.

If using a **mutable** value object:

~~~java
product.getSomeValue().setPart("new value");
~~~

whether Hibernate detects the change reliably depends on the data type, snapshot comparison strategy, converter mapping, mutability settings, and internal mechanisms. When a converter produces a mutable collection, array, or complex object, pay close attention to snapshot copying and equality.

Therefore, for value objects mapped with `AttributeConverter`, **prefer immutability**, define value-based `equals`/`hashCode`, and update by replacing the instance. Mutable types are not unconditionally forbidden, but they may require Hibernate-specific mutability control/mapping for dirty checking and caching to work as expected.

## 14. Performance and Converter Design

Hibernate may invoke a converter across many rows on reads and writes. A converter running over 100,000 rows that performs expensive work will noticeably impact throughput.

Prefer converters that are:

- **Stateless across calls:** avoid sharing mutable counters or state from previous entities between conversions.
- **Thread-safe:** the provider may manage and reuse a converter instance across concurrent operations/sessions.
- **Free of database queries:** a converter should never open a new `EntityManager`.
- **Free of per-value HTTP or network I/O:** reading a large list could trigger many unintended remote calls.
- **Never silently dropping data:** malformed inputs should fail or be handled explicitly.
- **Consistent in error rules:** exceptions reading an invalid row should be handled at an appropriate boundary rather than silently mutating data.

A common mistake is putting heavy encryption, complex JSON parsing, or external service lookups inside a converter and assuming the cost is negligible because the method looks small. In queries scanning many rows, that cost multiplies quickly.

If a converter needs dependencies from a DI container, injection support and converter lifecycle depend on how JPA integrates with the runtime environment. Never assume converters are always instantiated like Spring `@Component` beans or can access arbitrary services in plain Java SE setups.

## 15. A Converter Does Not Replace Schema and Data Constraints

`AttributeConverter` helps format values when Hibernate operates, but **the database knows nothing about the `Sku` class's rules**. If a direct SQL client inserts `"bad sku"` and the database only enforces `VARCHAR(32)`, the bare type constraint will allow that value.

For example, combine layers:

~~~sql
ALTER TABLE products
ADD CONSTRAINT products_sku_format
CHECK (sku ~ '^[A-Z0-9-]{3,32}$');
~~~

The `~` operator is PostgreSQL regular expression syntax. Other DBMSs have different syntax or require alternative checks.

The `sku` column may also need:

~~~sql
ALTER TABLE products
ADD CONSTRAINT products_sku_unique UNIQUE (sku);
~~~

If the table already declares `UNIQUE` in `CREATE TABLE`, do not add it again; the statements above simply illustrate database-level constraints.

Distinguish the three layers:

| Layer | Check Example | What It Protects |
| --- | --- | --- |
| Java value object | `Sku.of(...)` | Ensures valid business values inside Java code |
| JPA mapping | `@Column(nullable = false, length = 32)` | Declares column constraints/metadata for the provider and DDL generation |
| Database schema | `NOT NULL`, `UNIQUE`, `CHECK` | Protects data across every write path into the database |

In particular, `@Column(length=32)` is not an automatic Java validator for every operation. If the system uses migrations like Flyway/Liquibase, ensure the deployed schema actually includes the desired constraints.

## 16. JSON, Encryption, and Custom Data Formats

Converters are sometimes used to represent JSON data or encrypted strings:

~~~text
Java value object
    → JSON String
    → VARCHAR/TEXT/JSON column
~~~

In principle, a converter can serialize an object to `String` and deserialize it on read; however:

- If `Y` is `String`, to the provider it remains a String value. Physical `JSON`/`JSONB` SQL columns may require dedicated JDBC mapping.
- When serializing multiple fields into one column, standard SQL no longer treats each field as an independent column; filtering/indexing depends on the database's JSON features.
- To maintain JSON formats sustainably, design a versioning strategy for legacy payloads and deserialization error handling.
- Hibernate provides built-in JSON support and type APIs in specific versions; using those APIs is **a Hibernate-specific mapping choice**, not something provided automatically by `AttributeConverter`.

Similarly, a converter used for **encryption** must also address key management, rotation, IV/nonce handling, integrity, querying, and logging. Putting an encryption algorithm inside a converter's two methods is **not enough** for a complete security design. Non-deterministic (randomized) encryption also breaks standard plaintext equality lookups via `WHERE column = ?`.

For sensitive data or complex formats, evaluate mapping, querying, data migration, and operations before introducing a converter.

## 17. Changing a Converter or Storage Format

Suppose version 1 stored SKUs as:

~~~text
SP-001
~~~

Later, a new release wants to change the format to:

~~~text
SKU:SP-001
~~~

If you only change:

~~~java
@Override
public String convertToDatabaseColumn(Sku attribute) {
    return "SKU:" + attribute.value();
}
~~~

without updating `convertToEntityAttribute` and handling rows in the old format, the application may fail to read existing data or produce mixed formats.

Changing a storage format requires evaluating:

1. **Reading old data:** the new converter must support both formats during a transition, or a migration must update existing rows first.
2. **Writing during multi-version deployments:** if two app versions run concurrently, can the old version read data written by the new version?
3. **Column constraints:** do column length, type, unique indexes, or `CHECK` constraints change?
4. **SQL/JPQL queries:** do conditions on the converted column need updates?
5. **Caching:** cached entries from the prior version may hold values incompatible with new metadata.
6. **Deployment rollback:** is there a backward-compatible rollback path?

Changing a converter is a **data contract change** whenever the database representation changes. Do not treat it as an internal Java refactor.

## 18. Use Cases Where a Converter Is a Good Choice

| Java Value Object Type | Suitable Stored Value | Remarks |
| --- | --- | --- |
| Normalized `Sku` | `VARCHAR(32)` | Wraps code with formatting rules |
| `CurrencyCode` | `CHAR(3)` or `VARCHAR(3)` | ISO codes fit cleanly in a single column |
| `CountryCode` | `CHAR(2)` | Wraps validated country codes |
| Formatted `PhoneNumber` | Appropriate `VARCHAR` | Needs explicit normalization rules |
| `Percentage` wrapping `BigDecimal` | `DECIMAL` | Preserves numeric calculation capability |
| Enum with custom stable code | `CHAR(1)`/`VARCHAR` | Use converter instead of `@Enumerated` |
| Value object with `amount` and `currency` queried separately | Two columns: `DECIMAL` and `CHAR(3)` | Usually prefer `@Embeddable` |
| Object needing multiple rows/tables | FK or join table | Requires entity/association/collection mapping |

Converters shine when delivering **Java type safety** while keeping a **clean relational schema**.

## 19. Example Testing Bidirectional Conversion

`SkuConverter` itself is an ordinary Java class implementing an interface, so its conversion logic can be unit-tested without starting a database.

Example using JUnit 5:

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class SkuConverterTest {
    private final SkuConverter converter = new SkuConverter();

    @Test
    void shouldWriteNormalizedSku() {
        Sku sku = Sku.of(" sp-001 ");

        assertEquals(
            "SP-001",
            converter.convertToDatabaseColumn(sku)
        );
    }

    @Test
    void shouldReadValueObject() {
        Sku result = converter.convertToEntityAttribute("SP-001");

        assertEquals(Sku.of("sp-001"), result);
    }

    @Test
    void shouldHandleNull() {
        assertNull(converter.convertToDatabaseColumn(null));
        assertNull(converter.convertToEntityAttribute(null));
    }

    @Test
    void shouldRejectInvalidDatabaseValue() {
        assertThrows(
            IllegalArgumentException.class,
            () -> converter.convertToEntityAttribute("bad sku!")
        );
    }
}
~~~

In the test class, import `Sku` and `SkuConverter` from their actual project packages if placed in different packages. Pure converter tests verify the `X → Y` and `Y → X` logic of the converter class itself.

To verify the **actual mapping**, run a separate JPA/Hibernate integration test against a real database or suitable test environment:

1. Initialize an `EntityManagerFactory` containing the `Product` entity and converter.
2. Persist a product with `Sku.of("sp-001")`, commit, and close the persistence context.
3. Read the `sku` column directly via SQL; expect the string `SP-001`.
4. Open a new persistence context, load the product via JPA; expect `product.getSku()` to be a `Sku` with value `SP-001`.
5. Update `Sku` in a transaction, commit, and read back; expect the DB to hold the new value.

Integration tests verify whether the provider actually registered the converter, mapped to the right column, bound query parameters, and handled transactions as designed. Pure converter logic and ORM wiring are two separate concerns.

## 20. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| Adding `@Converter` makes Hibernate apply it everywhere | Depends on `autoApply`, `@Convert`, metadata discovery, and supported attribute types |
| A converter can produce two columns from one object | A converter maps one basic attribute to one stored value; for multiple columns, usually use `@Embeddable` |
| A converter replaces `@ManyToOne` | Relationships use association mapping and FKs, not basic attribute conversion |
| Converters apply to `@Id`/`@Version` like ordinary fields | Not guaranteed by Jakarta Persistence under standard conversion rules |
| `@Enumerated` and a converter can be combined on the same attribute | The two mechanisms can conflict; choose one mapping approach |
| `@Column(length=32)` guarantees strings are always valid | Value objects, validators, and database constraints enforce different layers |
| Native SQL queries automatically convert `Sku` to `String` | Native queries do not necessarily have mapped attribute metadata to apply converters |
| A converter is a good place for HTTP/DB calls on every field read | Converters should be lightweight, consistent, stateless, and thread-safe |
| Only the converter needs updating when changing DB format | Legacy data, migrations, constraints, queries, and concurrent app versions are all affected |
| `Sku` needs `@Entity` | `Sku` is a value object with no entity identity; only `Product` is an entity here |

### Troubleshooting Hints

- **Hibernate cannot determine JDBC type for `Sku`:** verify the converter is registered, implements `AttributeConverter<Sku, String>`, and is applied to the attribute.
- **Reads fail right after adding a converter:** check legacy formats, `null`s, invalid rows, and `convertToEntityAttribute`.
- **JPQL search by SKU returns no rows:** check how `Sku.of(...)` normalizes, which mapped attribute is referenced, actual DB values, and parameter type.
- **Native query with `Sku` parameter fails binding:** explicitly pass the converter's DB `String` value or configure provider-specific bind types.
- **Persisted mutable object modified internally emits no `UPDATE`:** review equality/mutability and dirty checking; consider immutable value objects and full field replacement.
- **Converter change causes schema error:** verify column type, length, precision/scale, and migrations rather than checking annotations alone.

## 21. Self-Practice Questions

**Question 1.** In `AttributeConverter<Sku, String>`, what do `X` and `Y` mean respectively?

**Answer:** `X = Sku` is the Java attribute type; `Y = String` is the value type stored/retrieved via JDBC mapping. The converter's two methods translate bidirectionally between them.

**Question 2.** Can `AttributeConverter<Money, String>` automatically generate two columns `amount` and `currency_code`?

**Answer:** No. It creates a single stored value from one basic attribute. For two independent columns, use a multi-attribute mapping like `@Embeddable`.

**Question 3.** When `@Converter(autoApply = false)`, how do you make the `Product` entity use the converter?

**Answer:** Place `@Convert(converter = SkuConverter.class)` on the `Sku sku` attribute or declare an equivalent mapping in supported metadata.

**Question 4.** Should `@Enumerated(EnumType.STRING)` be placed alongside `@Convert(converter = OrderStatusConverter.class)`?

**Answer:** No. Choose standard enum mapping or a business-code converter; avoid mixing both on the same attribute.

**Question 5.** Why can using a converter to encrypt a column make querying by the original value difficult?

**Answer:** The database sees the encrypted ciphertext, not the plaintext. If each encryption produces a different output, equality comparisons on ciphertext do not correspond directly to plaintext equality.

**Question 6.** Why might changing a converter from storing `SP-001` to `SKU:SP-001` require a migration?

**Answer:** Because existing rows still hold the earlier format. The new converter, older application versions, and DB queries/constraints must all be planned for compatible reads and writes during the transition.

**Question 7.** Does `@Convert(disableConversion=true)` automatically turn an arbitrary Java type like `Sku` into a Hibernate-supported JDBC type?

**Answer:** No. Without a converter and without another supported basic mapping, the provider may be unable to map that attribute.

## 22. Decision Flowchart for Choosing a Mapping Approach

~~~mermaid
flowchart TD
    A["Have a Java value type to persist?"] --> B{"Needs entity identity and own lifecycle?"}
    B -- "Yes" --> E["Use @Entity and appropriate relationships"]
    B -- "No" --> C{"How many independent columns does it need?"}
    C -- "Multiple columns" --> D["Consider @Embeddable"]
    C -- "Single column" --> F{"Does provider support basic mapping directly?"}
    F -- "Yes" --> G["Can use direct mapping"]
    F -- "No, or custom rules needed" --> H["Consider AttributeConverter<X,Y>"]
    H --> I{"Is attribute an ID, version, relationship, or special mapping?"}
    I -- "Yes" --> J["Do not assume converter is portable; pick proper mapping"]
    I -- "No" --> K["Use @Convert or autoApply"]
    K --> L["Align schema, queries, and data rules"]
~~~

**Core principle:** `AttributeConverter` bridges **a Java attribute with business semantics** and **a basic column representation supported by Hibernate/JDBC**. Use it to strengthen domain clarity while keeping clear boundaries around entities, relationships, identifiers, multi-column mappings, and transactions. Understanding those boundaries helps you choose accurately between converters, `@Embeddable`, and Hibernate-specific mappings when designing data types.
