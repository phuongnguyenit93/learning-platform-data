# Converting Values with `AttributeConverter` in JPA

## 1. The Problem: Domain Values Do Not Always Match SQL Column Types

In Java applications using **Jakarta Persistence (JPA)**, many attributes have simple types such as `String`, `Integer`, `BigDecimal`, or `LocalDate`. A JPA provider can map these types to database columns without manual conversion code.

However, a well-crafted domain model often uses **value types** (*value objects*) rather than scattering primitive types:

- `EmailAddress` represents a valid email, instead of an arbitrary `String`.
- `CountryCode` encapsulates country-code rules, rather than an unconstrained `String`.
- `OrderStatus` uses an enum with stable storage codes, rather than depending on enum ordinal positions.
- `Percentage` or `Amount` enforces domain bounds, units, and rounding rules.

For example, a `Customer` class declares:

```java
private EmailAddress email;
```

In the database, we simply want to store:

```sql
email VARCHAR(254)
```

The architectural question is: **how does JPA store `EmailAddress` in a `VARCHAR` column and reconstruct `EmailAddress` on read?**

JPA provides the **`AttributeConverter<X, Y>`** interface along with the **`@Converter`** and **`@Convert`** annotations to describe this transformation.

This is the mechanism for **mapping an entity attribute value to a single-column representation**. It lets the entity preserve domain language and invariants while the database continues using standard SQL data types.

## 2. What Is `AttributeConverter<X, Y>`?

The interface lives in the `jakarta.persistence` package:

```java
package jakarta.persistence;

public interface AttributeConverter<X, Y> {
    Y convertToDatabaseColumn(X attribute);

    X convertToEntityAttribute(Y dbData);
}
```

The two type parameters mean:

| Parameter | Meaning | Example |
|---|---|---|
| `X` | Type of the **attribute in the entity** or domain value type. | `EmailAddress` |
| `Y` | Java type of the **value passed to/read from JDBC** for storage in a database column. | `String` |

The two methods operate symmetrically:

- `convertToDatabaseColumn(X attribute)`: converts **Java entity value → database column value**.
- `convertToEntityAttribute(Y dbData)`: converts **database column value → Java entity value**.

Diagram:

```text
        Domain Class and Entity
        Customer.email: EmailAddress
                    |
                    | convertToDatabaseColumn(...)
                    v
        JDBC Value: String
                    |
              JPA provider
                    |
                    v
         SQL Column: VARCHAR(254)

         SQL Column: VARCHAR(254)
                    |
              JPA provider
                    |
                    v
         JDBC Value: String
                    |
                    | convertToEntityAttribute(...)
                    v
        Customer.email: EmailAddress
```

**Distinction:** `Y` is the **Java type used to exchange data with the provider/JDBC**, not the SQL type name. When `Y = String`, the column may be `VARCHAR`, `CHAR`, or another suitable text type depending on metadata, provider, and SQL dialect. To control column size or name, you still use `@Column`.

A typical `AttributeConverter` **is not an entity**, **needs no `@Id`**, and does not manage transactions. It solely defines value conversion rules.

## 3. Complete Example: Storing `EmailAddress` as a String

### 3.1. Defining an Immutable Value Type

First create an `EmailAddress` class wrapping the string and protecting basic domain rules:

```java
package com.example.customer;

import java.util.Objects;

public final class EmailAddress {
    private final String value;

    private EmailAddress(String value) {
        this.value = value;
    }

    public static EmailAddress of(String raw) {
        if (raw == null) {
            throw new IllegalArgumentException("Email must not be null");
        }

        String normalized = raw.trim();

        // Minimal check to illustrate a value object.
        // Production systems can apply a specialized validator.
        int at = normalized.indexOf('@');
        if (at <= 0 || at == normalized.length() - 1) {
            throw new IllegalArgumentException("Invalid email");
        }
        if (normalized.length() > 254) {
            throw new IllegalArgumentException("Email too long");
        }

        return new EmailAddress(normalized);
    }

    public String value() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof EmailAddress email)) {
            return false;
        }
        return Objects.equals(value, email.value);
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
```

`EmailAddress` is a **value object**, not an entity. It needs no no-arg constructor, no `@Entity`, and no primary key. `final` is suitable for value objects, even though `final` must not be used on **entity** classes under portable JPA rules.

The `of` method creates valid values and performs allowed normalization. Calling `trim()` here is only an example; letter-casing rules for email addresses must be decided by business requirements—do not automatically assume every email can be lowercased entirely without changing meaning.

### 3.2. Writing the Converter

```java
package com.example.customer;

import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbData) {
        return dbData == null ? null : EmailAddress.of(dbData);
    }
}
```

Here:

- `@Converter` tells JPA this class is a converter.
- `EmailAddress` is the entity attribute type (`X`).
- `String` is the JDBC/provider storage type (`Y`).
- Both methods handle `null` explicitly.
- When reading a string from the database, `EmailAddress.of(dbData)` reapplies value object creation rules; invalid legacy data can cause reads to fail.

**A converter does not choose the schema.** It describes data transformation; `@Column` and provider/schema settings define the column as required.

### 3.3. Applying the Converter to an Entity Attribute

```java
package com.example.customer;

import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = EmailAddressConverter.class)
    @Column(name = "email", nullable = false, length = 254)
    private EmailAddress email;

    @Column(name = "display_name", nullable = false, length = 120)
    private String displayName;

    protected Customer() {
        // Constructor for JPA.
    }

    public Customer(String displayName, EmailAddress email) {
        if (displayName == null || displayName.isBlank()) {
            throw new IllegalArgumentException("Invalid name");
        }
        if (email == null) {
            throw new IllegalArgumentException("Email must not be null");
        }

        this.displayName = displayName;
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public EmailAddress getEmail() {
        return email;
    }

    public void changeEmail(EmailAddress newEmail) {
        if (newEmail == null) {
            throw new IllegalArgumentException("Email must not be null");
        }
        this.email = newEmail;
    }

    public String getDisplayName() {
        return displayName;
    }
}
```

The entity uses **field access** because `@Id` is placed on the field. Accordingly, `@Convert` and `@Column` are also placed on the `email` field.

In the `customers` table, a typical SQL structure is:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    display_name VARCHAR(120) NOT NULL
);
```

This DDL is **illustrative**. ID type names, auto-increment syntax, and string types can differ across DBMSs; `length = 254` also depends on the provider's schema generation rules.

### 3.4. What Happens When Persisting and Reading Data?

Assume the project uses a `RESOURCE_LOCAL` persistence unit. The following code persists an entity:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Customer customer = new Customer(
                "Lan",
                EmailAddress.of("lan@example.com")
        );

        em.persist(customer);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

When the JPA provider synchronizes changes, it uses the converter to obtain `"lan@example.com"` and binds that string to the `email` column.

When reading a record via a new `EntityManager`:

```java
EntityManager readEm = emf.createEntityManager();

try {
    Customer customer = readEm.find(Customer.class, customerId);

    if (customer != null) {
        EmailAddress email = customer.getEmail();
        System.out.println(email.value());
    }
} finally {
    readEm.close();
}
```

The provider reads the string value from the database and invokes the corresponding conversion to reconstruct `EmailAddress`. No extra type-conversion helper is needed in the repository after calling `find()`.

**Do not depend on how many times a converter is invoked.** The provider may invoke conversions on read/write, flush, snapshot capture for dirty checking, or other internal steps. A `find()` call may also return an entity already cached in the persistence context without querying the database; in that case no new conversion necessarily runs.

## 4. Configuring Converters in a Persistence Unit

To run the example standalone in a Java SE project, you need the JPA API, a Jakarta Persistence provider implementation, and the database JDBC driver.

`src/main/resources/META-INF/persistence.xml` can be declared as:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="customerPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.customer.Customer</class>
        <class>com.example.customer.EmailAddressConverter</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:customers;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Converter classes can be discovered via the provider/container metadata scanning mechanism, or registered explicitly as shown above. Package and classpath scanning behavior depends on Jakarta EE, Spring, or Java SE environments. Simply having a `@Converter` file in source code does not guarantee every provider finds it if the persistence unit configuration excludes unlisted classes.

`drop-and-create` is **only suitable for practice**, as it can wipe existing data. Real data requires controlled schema migrations.

A plain Java SE application bootstrapping JPA can use:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("customerPU");

try {
    // Create EntityManager and execute units of work.
} finally {
    emf.close();
}
```

In Jakarta EE or Spring, the container/framework usually manages bootstrapping and persistence unit lifecycles. Converters still use the exact same `AttributeConverter` interface.

## 5. How Do `@Convert` and `@Converter` Differ?

These two easily confused annotations serve **two distinct roles**.

| Annotation | Where Placed? | Role |
|---|---|---|
| `@Converter` | On the class implementing `AttributeConverter<X,Y>`. | Marks the class as a converter; can enable `autoApply`. |
| `@Convert` | On an entity/embeddable attribute, or supported mapping site. | Requests a specific converter, or adjusts automatic converter application. |

For example:

```java
@Converter
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {
    // ...
}
```

And on the entity:

```java
@Convert(converter = EmailAddressConverter.class)
private EmailAddress email;
```

The usage above is **explicit application**. By default `@Converter` does not set `autoApply = true`, so the converter does not automatically apply to every attribute of type `X`.

### 5.1. Explicit Application with `@Convert`

If a converter is only used for certain columns, explicit declaration fits well:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @Convert(converter = EmailAddressConverter.class)
    private EmailAddress contactEmail;

    protected Customer() {}
}
```

The advantage is seeing right on the entity which converter an attribute uses. If one value type requires different representations in different columns, each site can specify its own converter, provided it does not conflict with the mapping type.

### 5.2. Automatic Application with `autoApply = true`

If **all eligible attributes of type `EmailAddress`** should be stored as `String`, update the declaration:

```java
@Converter(autoApply = true)
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {
    // ...
}
```

Once the converter is discovered in the persistence unit, the provider automatically applies it to eligible basic attributes of type `EmailAddress`, even without writing `@Convert` on each field:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @Column(name = "email", length = 254)
    private EmailAddress email; // Converter applies automatically.

    protected Customer() {}
}
```

Distinguish:

- **`autoApply = false` or omitted:** must apply the converter explicitly where needed.
- **`autoApply = true`:** the converter applies automatically to eligible mappings of type `X` within the persistence unit.
- **Explicit `@Convert(converter = ...)`:** selects a converter for a specific attribute per JPA metadata rules.
- **`@Convert(disableConversion = true)`:** disables automatic conversion at supported mapping sites.

For a domain type that **exists only through a converter** like `EmailAddress`, disabling conversion without supplying another mapping leaves the provider unable to persist that attribute. Thus `disableConversion` is usually only useful when the attribute type already has another basic mapping.

Example of an auto-applied converter handling strings (uppercasing all strings) while excluding one column:

```java
@Converter(autoApply = true)
public class UppercaseConverter
        implements AttributeConverter<String, String> {

    @Override
    public String convertToDatabaseColumn(String value) {
        return value == null ? null : value.toUpperCase(java.util.Locale.ROOT);
    }

    @Override
    public String convertToEntityAttribute(String value) {
        return value;
    }
}
```

```java
@Entity
public class Category {
    @Id
    private Long id;

    private String label; // UppercaseConverter applies.

    @Convert(disableConversion = true)
    private String externalCode; // Keeps standard String mapping.

    protected Category() {}
}
```

This is a technical illustration of `disableConversion`; in practice, **do not enable `autoApply` on a common type like `String` without clear intent**, because vast numbers of attributes across the persistence unit will be affected.

### 5.3. Converter on Field or Getter?

The rule matches other JPA annotations:

- With **field access**, place `@Convert` on the field.
- With **property access**, place `@Convert` on the corresponding JavaBeans getter.
- When using `@Access` to adjust access mode, place mapping annotations in the location matching that access type.

Property access example:

```java
@Entity
@Access(AccessType.PROPERTY)
public class Customer {
    private Long id;
    private EmailAddress email;

    protected Customer() {}

    @Id
    public Long getId() {
        return id;
    }

    public void setId(Long id) {
        this.id = id;
    }

    @Convert(converter = EmailAddressConverter.class)
    @Column(name = "email")
    public EmailAddress getEmail() {
        return email;
    }

    public void setEmail(EmailAddress email) {
        this.email = email;
    }
}
```

Mixing field access and property access without `@Access` can cause the provider to skip applying the converter where you expected.

## 6. Another Example: Enum with Stable Storage Codes

A practical requirement is persisting enums using **stable domain codes**. Consider statuses:

```java
public enum OrderStatus {
    NEW("N"),
    PAID("P"),
    CANCELLED("C");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException(
                "Unsupported status code: " + code
        );
    }
}
```

Write the converter:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus attribute) {
        return attribute == null ? null : attribute.code();
    }

    @Override
    public OrderStatus convertToEntityAttribute(String dbData) {
        return dbData == null ? null : OrderStatus.fromCode(dbData);
    }
}
```

Use it in the entity:

```java
@Entity
public class CustomerOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = OrderStatusConverter.class)
    @Column(name = "status_code", length = 1, nullable = false)
    private OrderStatus status;

    protected CustomerOrder() {}

    public CustomerOrder(OrderStatus status) {
        this.status = status;
    }
}
```

When persisting `OrderStatus.PAID`, the `status_code` column holds `"P"`. When reading `"C"`, JPA reconstructs `OrderStatus.CANCELLED`. If the database contains an unknown code like `"X"`, the current conversion throws an exception to signal invalid data.

**Do not add `@Enumerated` to an attribute already using `AttributeConverter`.** `@Enumerated(EnumType.STRING)` and `@Enumerated(EnumType.ORDINAL)` are built-in enum mapping mechanisms separate from custom converters; per JPA rules, conversion does not apply to attributes annotated with `@Enumerated`.

### 6.1. Why Not Always Use `@Enumerated`?

| Storage Approach | Example SQL Value | Advantages | Risks / Limitations |
|---|---|---|---|
| `@Enumerated(EnumType.ORDINAL)` | `0`, `1`, `2` | Simple, compact. | Reordering enum constants can corrupt the meaning of existing data. |
| `@Enumerated(EnumType.STRING)` | `"NEW"`, `"PAID"` | Readable, independent of order. | Renaming an enum constant can break existing data. |
| `AttributeConverter` to fixed codes | `"N"`, `"P"`, `"C"` | Tight control over stored codes, independent of enum order/name. | Requires writing and maintaining a bidirectional mapping table. |

If long-term database compatibility with the application or external systems is required, a converter using domain codes is often a sound choice. However, no converter is needed when `@Enumerated` already meets requirements.

## 7. How Do Converters Participate in the Persistence Lifecycle?

Sequence of a unit of work with `Customer`:

```text
Application                    JPA provider / database
    |                                      |
    | new Customer(..., EmailAddress)      |
    |                                      |
    | em.persist(customer)                 |
    |------------------------------------->|
    |                                      |
    |                        When writing SQL:
    |                        convertToDatabaseColumn(email)
    |                                      |
    |                        JDBC bind String -> VARCHAR
    |                                      |
    | tx.commit() / flush                  |
    |------------------------------------->|
    |                                      |
    | em.find(Customer.class, id)          |
    |------------------------------------->|
    |                                      |
    |                        JDBC reads String
    |                        convertToEntityAttribute(dbData)
    |                                      |
    |<--------- Customer(email: EmailAddress)
```

Within a transaction, the converter **is not responsible** for calling `commit()` or `rollback()`. It does not emit SQL on its own and does not decide when to flush. Those duties belong to `EntityManager`, the provider, and the transaction manager.

With a **managed entity**, when the application replaces the attribute:

```java
Customer customer = em.find(Customer.class, id);
customer.changeEmail(EmailAddress.of("new@example.com"));
```

The provider can detect the change via dirty checking, then convert the attribute into its column form when writing `UPDATE`. Manual converter calls are unnecessary.

Once the entity becomes **detached** (e.g., the entity manager is closed), modifying `Customer.email` does not automatically update the database. Converters only translate values **when an appropriate persistence operation runs**; they do not replace managed/detached lifecycles or transactions.

## 8. Queries and Parameters on Converted Attributes

### 8.1. JPQL Uses the Java Type of the Attribute

On `Customer`, the `email` attribute has type `EmailAddress`. A JPQL query can bind a parameter of that same type:

```java
EmailAddress wanted =
        EmailAddress.of("lan@example.com");

Customer result = em.createQuery(
        "SELECT c FROM Customer c WHERE c.email = :email",
        Customer.class
    )
    .setParameter("email", wanted)
    .getResultStream()
    .findFirst()
    .orElse(null);
```

Where this comparison is supported on the mapping, the provider translates the `EmailAddress` parameter to its database representation via the converter and compares the `email` column against the corresponding string value.

Key point: **JPQL operates on entity attributes and Java types**, whereas native SQL operates on database columns/values. Do not write `c.email.value` in JPQL simply because `EmailAddress` has a `value()` method; `value` is not an independent persistent attribute in this single-column converter mapping.

### 8.2. Criteria API

Criteria for finding a `Customer` by email can also be constructed using the Criteria API:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Customer> query =
        cb.createQuery(Customer.class);

Root<Customer> root = query.from(Customer.class);
ParameterExpression<EmailAddress> emailParam =
        cb.parameter(EmailAddress.class, "email");

query.select(root).where(
        cb.equal(root.get("email"), emailParam)
);

List<Customer> matches = em.createQuery(query)
        .setParameter("email", EmailAddress.of("lan@example.com"))
        .getResultList();
```

For stronger type safety, projects can use the JPA static metamodel instead of string-based `root.get("email")`.

### 8.3. Native SQL

With native SQL, the `email` column stores a **string**, so SQL queries work with that representation:

```java
List<?> rows = em.createNativeQuery(
        "SELECT email FROM customers WHERE email = :email"
    )
    .setParameter("email", "lan@example.com")
    .getResultList();
```

Do not assume a scalar result from native SQL is always automatically converted to `EmailAddress`. When a native query maps results to a **managed entity** with mapping metadata applied, the provider handles attributes per the entity mapping; when requesting only a scalar column, the result is normally the corresponding JDBC/provider type.

### 8.4. Filtering and Sorting

A converter **does not make SQL understand the full API of the value object**. If a column stores code `"P"`, the database sorts and filters by that column value, not automatically by the domain order of `OrderStatus`.

Likewise, if a converter encrypts or packs values into a string, `ORDER BY`, `LIKE`, range comparisons, and column indexes may behave differently from the original domain values. Choose a naturally sortable/filterable representation whenever queries genuinely need those operations.

## 9. Which Attributes Should Not Arbitrarily Use Converters?

`AttributeConverter` targets **basic attributes** representable by a single column value. Under Jakarta Persistence rules, standard conversion **does not apply** to the following special mappings:

| Attribute / Mapping Type | Appropriate Approach |
|---|---|
| `@Id` / `@EmbeddedId` (identifier attributes) | Use key types and primary key mappings supported by JPA/provider. Do not rely on portable converters for IDs. |
| `@Version` | Use JPA-supported types for optimistic locking; do not rely on converters to manage versions. |
| `@ManyToOne`, `@OneToOne`, `@OneToMany`, `@ManyToMany` associations | Map relationships with association annotations and foreign keys / join tables. |
| Attributes with `@Enumerated` | Use that enum mapping mechanism, or drop `@Enumerated` and use a converter. |
| Attributes with `@Temporal` | Use the appropriate temporal mapping; do not combine with a converter as a portable expectation. |

The specification has detailed rules for converters inside **embeddables** and **element collections**. When applying a converter to an attribute inside an embeddable or collection element, `@Convert` supports specifying the target attribute via `attributeName` at permitted mapping sites. Identify the exact field/property according to access type and collection mapping.

Example of an embeddable containing an email address:

```java
@Embeddable
public class ContactInfo {
    private EmailAddress alternateEmail;

    protected ContactInfo() {}

    public ContactInfo(EmailAddress alternateEmail) {
        this.alternateEmail = alternateEmail;
    }
}
```

The entity can specify a converter for the attribute inside the embeddable:

```java
@Entity
public class Customer {
    @Id
    private Long id;

    @Embedded
    @Convert(
        attributeName = "alternateEmail",
        converter = EmailAddressConverter.class
    )
    private ContactInfo contactInfo;

    protected Customer() {}
}
```

This is a case where `attributeName` locates the attribute requiring conversion inside the embedded value. If `EmailAddressConverter` uses `autoApply = true` and is registered, conversion can apply automatically to eligible basic attributes inside embeddables without repeating annotations everywhere.

## 10. What `AttributeConverter` Can and Cannot Do

### 10.1. What It Can Do

A converter is suited for **explicitly ruled transformations between a domain value type and a single column value**, such as:

- `EmailAddress ↔ String`.
- `CountryCode ↔ String`.
- `OrderStatus ↔ String` using stable codes.
- `Percentage ↔ BigDecimal` once units and scale are agreed upon.
- A business identifier type that is not the entity's primary key, mapped to `String` or `Long`.
- A small value object to a canonical string representation, when the application genuinely needs only one column and has a clear migration strategy.

Example of a `Percentage` type storing a ratio from `0` to `1` in a `DECIMAL(7,6)` column:

```java
public final class Percentage {
    private final BigDecimal ratio;

    private Percentage(BigDecimal ratio) {
        this.ratio = ratio;
    }

    public static Percentage ofRatio(BigDecimal ratio) {
        if (ratio == null
                || ratio.compareTo(BigDecimal.ZERO) < 0
                || ratio.compareTo(BigDecimal.ONE) > 0) {
            throw new IllegalArgumentException(
                    "Ratio must be in [0, 1]"
            );
        }
        return new Percentage(ratio);
    }

    public BigDecimal ratio() {
        return ratio;
    }
}
```

Converter:

```java
@Converter
public class PercentageConverter
        implements AttributeConverter<Percentage, BigDecimal> {

    @Override
    public BigDecimal convertToDatabaseColumn(Percentage value) {
        return value == null ? null : value.ratio();
    }

    @Override
    public Percentage convertToEntityAttribute(BigDecimal data) {
        return data == null ? null : Percentage.ofRatio(data);
    }
}
```

Entity:

```java
@Convert(converter = PercentageConverter.class)
@Column(name = "discount_rate", precision = 7, scale = 6)
private Percentage discountRate;
```

Here the converter only changes the **surface Java type**; controlling column range and scale belongs to `@Column` metadata and other constraints/validations. If a `Percentage` value has a longer scale than allowed, decide whether to normalize or reject inputs before persisting.

### 10.2. Do Not Replace Entity Associations

Suppose `Customer` has many `Order`s. That is a one-to-many relationship with foreign keys and separate lifecycles. Do not use a converter to cram an entire list of `Order`s into one string just to avoid `@OneToMany`:

```java
@OneToMany(mappedBy = "customer")
private List<Order> orders;
```

JPA relationship mappings handle identity management, joins, lazy/eager fetching, cascades, and relational queries. Single-column converters provide none of those capabilities.

### 10.3. Do Not Replace `@Embeddable` When Multiple Columns Are Needed

An address with `street`, `city`, and `postalCode` should normally be mapped into **multiple columns**:

```java
@Embeddable
public class PostalAddress {
    private String street;
    private String city;
    private String postalCode;

    protected PostalAddress() {}
}
```

```java
@Embedded
private PostalAddress address;
```

This way, `street`, `city`, and `postalCode` can be filtered or indexed independently. Using a converter to turn the entire address into a single string column makes querying and validating individual components much harder in the database.

### 10.4. Does Not Automatically Become a Secure Encryption Layer

A converter can invoke a cryptography library, yet **`AttributeConverter` alone is insufficient for designing data security**. Encryption also involves key management, IV/nonce storage, data authentication, key rotation, queryability, and leakage through ciphertext patterns.

With randomized encryption, the same plaintext produces different ciphertexts, breaking SQL equality comparisons. With deterministic encryption, repeated-pattern leakage risks arise. If sensitive data needs encryption, adopt a dedicated security architecture rather than treating a converter as a complete solution.

### 10.5. Does Not Replace Schema or Data Migrations

Suppose the `status` column previously stored `"PAID"`, while a new converter reads single-letter code `"P"`. Simply replacing `@Convert` **does not automatically transform** historical rows from `"PAID"` to `"P"`.

You need a data migration or a converter that temporarily supports both old and new formats under a release plan. Otherwise, `convertToEntityAttribute("PAID")` will throw exceptions as soon as legacy rows are loaded.

## 11. Designing Reliable Converters

### 11.1. Handle `null` Explicitly

Both methods should define how `null` is handled:

```java
@Override
public String convertToDatabaseColumn(EmailAddress value) {
    return value == null ? null : value.value();
}

@Override
public EmailAddress convertToEntityAttribute(String dbData) {
    return dbData == null ? null : EmailAddress.of(dbData);
}
```

Providers may pass `null` in internal situations, so never write a converter assuming either method **will never** receive `null`. Null rules also depend on attribute semantics and `@Column(nullable = ...)`.

Avoid turning `null` into the string `"null"` or an empty string unless that is an **explicitly designed data convention**; doing so blurs real values and absent data.

### 11.2. Preserve Value and Readability

For transformations intended to be lossless, ensure:

```text
convertToEntityAttribute(
    convertToDatabaseColumn(x)
)
    ≈ x
```

The `≈` symbol means **equivalent in domain semantics**, not necessarily the exact same object reference in memory or byte-for-byte identical.

For example:

- `EmailAddress(" lan@example.com ")` is normalized to `"lan@example.com"` before creating the value object, so reloading still yields the same normalized address.
- `OrderStatus.PAID` must encode to `"P"` and reading `"P"` must restore `OrderStatus.PAID`.
- If a converter divides or rounds, precision loss can occur; document the rule explicitly and confirm whether it is acceptable.

### 11.3. Keep System-Wide Side Effects Out of Converters

A converter should perform **local value conversion**. It should not:

- Open/close transactions or call `EntityManager.persist()` from inside the converter.
- Make HTTP calls or database queries per attribute when loading thousands of rows.
- Depend on request state, the logged-in user, or shared mutable variables.
- Silently mutate other entities or emit business events.

The provider is free to call converters multiple times; a converter with side effects or external state dependencies easily creates hard-to-reproduce bugs. Writing converters to be **stateless, deterministic, and side-effect-free** is the most stable and readable approach.

### 11.4. Consider Thread Safety

Converter instances may be created, managed, and reused by the provider or container across an arbitrary lifecycle. Never assume a converter instance is accessed by only one thread at a time.

Pure converters using only local variables and immutable value objects are straightforwardly thread-safe. Avoid holding mutable `SimpleDateFormat` instances or shared mutable caches inside converters; for date/time conversion, prefer the `java.time` APIs where appropriate.

### 11.5. Preserve Meaningful Data Errors

When the database holds an unexpected code `"X"`, an enum converter can throw `IllegalArgumentException`:

```java
@Override
public OrderStatus convertToEntityAttribute(String dbData) {
    if (dbData == null) {
        return null;
    }
    return OrderStatus.fromCode(dbData);
}
```

The provider may wrap this exception in a persistence exception. The key is not to **silently coerce unknown codes into a valid state** unless explicitly mandated by business rules; doing so hides corrupted data.

When multiple application versions read the same data concurrently, design format compatibility proactively rather than hacking the converter to ignore unrecognized codes.

## 12. Comparing Converters with Other Mechanisms

| Mechanism | Primary Purpose | When to Use |
|---|---|---|
| `AttributeConverter<X,Y>` | Converts an application value type to a Java type stored in a single column. | Small value objects, enums with custom codes, normalizing stored representations. |
| `@Enumerated` | Maps enums by name or ordinal per JPA strategy. | Enums not needing custom codes. |
| `@Embeddable` + `@Embedded` | Maps a group of attributes into multiple columns on the owning entity. | Addresses, multi-part monetary amounts, value groups queried independently. |
| `@ManyToOne` / `@OneToMany` | Maps associations between entities with separate identities. | Domain relationships and foreign keys. |
| `@Column` | Configures column name, length, nullability, precision/scale, and metadata. | Customizing column schema, including columns fed by a converter. |
| Jakarta Bean Validation | Validates invariants like `@NotNull`, `@Size`, `@Pattern`, or custom constraints. | Catching invalid inputs or entity states. |
| Entity lifecycle callbacks (`@PrePersist`, `@PostLoad`, ...) | Executes entity lifecycle logic at JPA events. | Entity-lifecycle hooks; not a substitute for value-type mapping. |
| Provider-specific custom type | Customizes mapping or JDBC types at the provider level. | Cases requiring specialized SQL types that standard `AttributeConverter` cannot express. |

For example, a value comprising **an amount and a currency code** should usually map to two columns via `@Embeddable` when both must be queried independently. Encoding both into a single `VARCHAR` with a converter is a deliberate storage trade-off impacting queries, constraints, and migrations.

## 13. Common Pitfalls When Using `AttributeConverter`

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Provider reports it does not know how to map `EmailAddress` | Converter not discovered, not applied explicitly, or `autoApply` not enabled. | Register converter in persistence unit, check scanning and `@Convert`. |
| Data writes successfully yet fails to read back | `convertToEntityAttribute` does not handle all formats present in the column. | Inspect legacy data, parsing rules, and migration plan. |
| Converter is ignored on an enum | Attribute already uses `@Enumerated` or another excluded mapping. | Pick one mapping mechanism; drop `@Enumerated` if using a custom converter. |
| Comparison query returns unexpected results | Parameter uses wrong type or converter stores a form unsuitable for comparison. | Bind parameters of type `X` in JPQL/Criteria; inspect SQL representation. |
| Converter applies to too many columns | `autoApply = true` enabled on `String` or another broad type. | Switch to explicit `@Convert` or disable conversion where appropriate. |
| SQL reports column too short | Converter returns strings longer than declared column length. | Adjust `@Column(length=...)` and schema migrations; validate lengths. |
| `find` runs yet converter does not execute | Entity may already sit in the persistence context first-level cache. | Do not assume converter invocation count equals API call count. |
| Changing converter breaks legacy data | Storage format changed without a migration. | Support legacy formats during transition and run planned data migrations. |
| `@Convert` on getter has no effect | Entity uses field access. | Place annotations per access type or configure `@Access` properly. |
| Used converter on an association or identifier | Exceeds portable converter scope. | Use standard association/ID mappings instead. |
| Same input produces different outputs over time | Converter depends on external state or has side effects. | Write pure conversions; make dependencies deterministic. |
| Native SQL returns strings instead of value objects | Scalar native queries return database/JDBC types. | Map results to entities or convert explicitly at the data boundary. |

## 14. Applied Scenario: Updating Order Status Using Domain Codes

Suppose the database stores `order_status` as `VARCHAR(1)`. Convention:

| Stored Database Code | Java Status | Meaning |
|---|---|---|
| `N` | `OrderStatus.NEW` | Newly created order. |
| `P` | `OrderStatus.PAID` | Paid. |
| `C` | `OrderStatus.CANCELLED` | Cancelled. |

An entity using the converter:

```java
@Entity
@Table(name = "customer_orders")
public class CustomerOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Convert(converter = OrderStatusConverter.class)
    @Column(name = "order_status", nullable = false, length = 1)
    private OrderStatus status;

    public CustomerOrder() {
        this.status = OrderStatus.NEW;
    }

    public void markPaid() {
        if (status != OrderStatus.NEW) {
            throw new IllegalStateException(
                    "Only new orders can transition to paid");
        }
        this.status = OrderStatus.PAID;
    }

    public OrderStatus getStatus() {
        return status;
    }
}
```

When operating inside a transaction:

```java
CustomerOrder order = em.find(CustomerOrder.class, orderId);
order.markPaid();
// Provider converts OrderStatus.PAID to "P" when synchronizing changes.
```

`markPaid()` keeps **state-transition rules** in the entity/domain; the converter only translates between enum and SQL code. To disallow any value outside those three codes in the database, add `CHECK (order_status IN ('N', 'P', 'C'))` in an appropriate schema migration. The converter does not replace that constraint.

If the system later adds `OrderStatus.REFUNDED("R")`, the change must be coordinated across Java, the converter, business rules, database constraints, and running application versions. That is why converter representations should be treated as part of a **long-term storage data contract**.

## 15. Self-Practice Questions

**1. What does `AttributeConverter<EmailAddress, String>` mean?**  
`EmailAddress` is the attribute type in the Java entity, and `String` is the Java representation used to write/read the column value via the provider/JDBC.

**2. When must `@Convert` be used, and when can `@Converter(autoApply = true)` alone suffice?**  
Use `@Convert` to select a converter for a specific attribute. When an auto-apply converter is registered, the provider can automatically apply it to eligible basic attributes of the matching type across the persistence unit.

**3. Is placing `@Convert` on a `@ManyToOne` attribute the way to convert a foreign key to a string?**  
No. Entity associations are mapped using association mappings. Converters do not replace foreign key mappings or target entity lifecycles.

**4. Why can an enum converter using `"N"`, `"P"`, `"C"` be better than `EnumType.ORDINAL`?**  
Codes remain stable even when enum declaration order changes. Converters require maintaining an accurate bidirectional mapping and managing migrations if codes ever change.

**5. For an `EmailAddress` attribute converted to `String`, which parameter type should JPQL bind?**  
Normally `EmailAddress`—the entity attribute's Java type. The provider converts the parameter to the matching database representation when executing the query.

**6. Can a converter store a three-part `PostalAddress` into three columns?**  
A standard `AttributeConverter<X,Y>` maps to **one column value**. If you want three separate columns for `street`, `city`, and `postalCode`, use `@Embeddable`.

**7. Should `convertToDatabaseColumn` call `em.flush()`?**  
No. Converters do not manage the persistence context or transactions. The provider calls converters during mapping handling and is responsible for executing SQL.

**8. After changing encoding from `"PAID"` to `"P"`, is updating the converter enough?**  
No. You must inspect/migrate historical data and ensure still-running application versions can read the existing representation.

## 16. Usage Takeaways

`AttributeConverter` is **a bridge between a Java value type and single-column SQL storage**. A complete setup typically includes:

1. **Domain value type:** expresses meaning and invariants, e.g., `EmailAddress`.
2. **`@Converter` class:** implements both `convertToDatabaseColumn` and `convertToEntityAttribute`.
3. **Mapping applying the converter:** `@Convert(converter = ...)` or `@Converter(autoApply = true)` where automatic scope is genuinely appropriate.
4. **Column metadata:** `@Column` configuring name, length, nullability, or precision/scale of the stored value.
5. **Data maintenance plan:** null handling, legacy rows, invalid codes, query semantics, and migrations when representations evolve.

A good converter is **small, consistent, near-pure, and easy to read in both directions**. This lets entities use domain-meaningful value objects while the JPA provider stores them using standard relational types.

### References

- [Jakarta Persistence — Specification Page](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `AttributeConverter`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/attributeconverter)
- [Jakarta Persistence API — `@Converter`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/converter)
- [Jakarta Persistence API — `@Convert`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/convert)
