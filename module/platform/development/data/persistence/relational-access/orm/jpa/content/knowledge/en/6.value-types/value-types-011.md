# Converter Limitations with Identifiers, Versions, and Special Mappings in JPA

In the Jakarta Persistence API (JPA), `AttributeConverter<X, Y>` converts **the value of a Java attribute** into a form suitable for database storage, and converts it back on read. This is especially convenient when a domain model uses value types such as `EmailAddress`, `CurrencyCode`, `PhoneNumber`, or an enum with custom storage codes.

However, **converters are not a universal mapping mechanism**. Identifier attributes (`@Id`, `@EmbeddedId`), version attributes (`@Version`), entity associations, and attributes using specialized mappings like `@Enumerated` or `@Temporal` follow separate rules in JPA. Attaching `@Convert` to them does not guarantee portable behavior, even if a particular Hibernate version or database happens to run it.

This lesson explains converter boundaries, why these limits exist, how to handle special data types, and safe design alternatives when a value needs conversion yet cannot receive a converter directly.

## 1. Reviewing the `AttributeConverter` Mechanism

A converter is a class implementing:

```java
package jakarta.persistence;

public interface AttributeConverter<X, Y> {
    Y convertToDatabaseColumn(X attribute);

    X convertToEntityAttribute(Y dbData);
}
```

Where:

- `X` is **the attribute type in Java/domain**, e.g., `EmailAddress`.
- `Y` is **the intermediate Java type handled by JPA/JDBC to store in the database**, e.g., `String`.
- `convertToDatabaseColumn` converts from `X` to `Y` on write.
- `convertToEntityAttribute` converts from `Y` to `X` on read.

`Y` is not an SQL type name. For example, returning `String` does not guarantee the column is `VARCHAR(255)` on every DBMS. The JPA provider, JDBC driver, dialect, and mapping annotations determine the exact SQL type.

### 1.1. Valid Example on a Basic Attribute

Suppose the application defines an email value:

```java
package com.example.domain;

public record EmailAddress(String value) {
    public EmailAddress {
        if (value == null || value.isBlank() || !value.contains("@")) {
            throw new IllegalArgumentException("Invalid email");
        }
    }
}
```

This is a **value object**, not an entity. It has no separate JPA lifecycle and is identified by `value`.

Write the converter:

```java
package com.example.persistence;

import com.example.domain.EmailAddress;
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress value) {
        return value == null ? null : value.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : new EmailAddress(dbValue);
    }
}
```

Use it in an entity:

```java
import com.example.domain.EmailAddress;
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue
    private Long id;

    @Convert(converter = EmailAddressConverter.class)
    @Column(name = "email", nullable = false, length = 254)
    private EmailAddress email;

    protected Customer() {
    }

    public Customer(EmailAddress email) {
        this.email = email;
    }

    public Long getId() {
        return id;
    }

    public EmailAddress getEmail() {
        return email;
    }
}
```

Conceptual row:

| id | email |
|---:|---|
| 7 | `an@example.com` |

When `Customer` is loaded, the converter turns the string in the `email` column into `EmailAddress`. When the managed entity is persisted or updated, JPA converts `EmailAddress` back into a string.

This is where converters operate as intended: **converting the value of a basic attribute**, without altering how JPA identifies entities, tracks versions, or manages relationships.

### 1.2. Position of the Converter in the ORM Flow

```text
             Java Application / Domain
                       |
                       v
          Customer.email : EmailAddress
                       |
                       | AttributeConverter<X, Y>
                       v
                  Java String
                       |
                       | JPA + JDBC + SQL type mapping
                       v
              Column customer.email
                       |
                       | Read data from database
                       v
                  Java String
                       |
                       | convertToEntityAttribute(...)
                       v
                   EmailAddress
```

The converter transforms **the value of a single attribute**. It does not replace `EntityManager`, SQL transactions, relationship mappings, lazy loading, or the dedicated rules of identifiers and optimistic locking.

## 2. Overview Table: Where Are Converters Supported?

| Position / Attribute Kind | Standard JPA Converter | Key Notes |
|---|---|---|
| Regular basic attribute | **Yes** | Primary fit for `@Convert` / `@Converter` |
| Basic attribute in `@MappedSuperclass` | **Yes** | Respects access type and inheritance configuration |
| Basic attribute inside non-ID `@Embeddable` | **Yes** | Configurable on attribute or via path in `@Convert` |
| Basic element of `@ElementCollection` | **Yes** | Maps element value, not entity relationship |
| `@Id` | **Not guaranteed by standard JPA** | Identifiers have dedicated mapping rules; do not rely on converters for portable ID types |
| `@EmbeddedId` and composite key components | **Should not rely on converters** | Part of identity space; use JPA/provider-supported ID mappings |
| `@Version` | **Not guaranteed by standard JPA** | Provider manages versions for optimistic locking checks |
| `@ManyToOne`, `@OneToOne`, `@OneToMany`, `@ManyToMany` | **No** | Association mappings, not basic values |
| Attributes with `@Enumerated` | **Not combined per standard** | Deliberately choose either enum mapping or converter |
| Attributes with `@Temporal` | **Not combined per standard** | Choose temporal mapping or an appropriate Java time type |
| `@Embedded` as a whole monolithic object | **Not a basic value** | Converts inner basic fields, does not convert an entire embedded object to one column by default |
| `@Lob` on a basic attribute | **Evaluate alongside JDBC type/provider** | Do not equate `@Lob` with converter; check SQL type and LOB loading |
| JSON, SQL array, geometry, DB-specific types | **Not all types can be created by converters alone** | May need custom JDBC type / provider extension / specialized mapping |

**Core principle:** Converters should only be used where JPA treats the attribute as a **convertible basic persistent attribute**. An `@Convert` annotation does not remove constraints imposed by `@Id`, `@Version`, or relationship mappings.

Some providers offer non-standard extensions. "Not guaranteed by the standard" means an application relying on a provider/version may work in one environment yet fail to port to another; not every provider will necessarily throw an error immediately.

## 3. First Limitation: Identifier Attributes `@Id`

### 3.1. Why Identifiers Are Not Regular Basic Attributes

A JPA identifier is how the persistence context knows **which entity is which**:

```text
Persistence context
    |
    +-- (Customer.class, id=7)   -> one managed Customer
    +-- (Customer.class, id=12)  -> another managed Customer
```

JPA relies on identifiers in operations such as:

- `EntityManager.find(EntityClass.class, id)`.
- Managing the persistence context's identity map.
- `persist`, `merge`, `remove`, and detecting managed/detached entities.
- Foreign keys and inter-entity mappings.
- Second-level cache, proxies, and relationship handling depending on provider.
- Key generation via `@GeneratedValue`, `@SequenceGenerator`, or other mechanisms.

Therefore, arbitrarily converting identifiers to database types can affect ORM mechanics well beyond writing a single column.

Under Jakarta Persistence limits, **attribute converters are not applied portably to ID attributes**. A configuration like the following should not be treated as standard JPA mapping, even if a specific provider permits it:

```java
@Converter
public class CustomerIdConverter
        implements AttributeConverter<CustomerId, Long> {
    @Override
    public Long convertToDatabaseColumn(CustomerId id) {
        return id == null ? null : id.value();
    }

    @Override
    public CustomerId convertToEntityAttribute(Long value) {
        return value == null ? null : new CustomerId(value);
    }
}

@Entity
public class Customer {
    @Id
    @Convert(converter = CustomerIdConverter.class)
    private CustomerId id; // DO NOT assume this mapping is portable.
}
```

The snippet above only illustrates **a configuration to avoid**. Beyond converter restrictions, ID types must also satisfy JPA/provider identifier rules.

### 3.2. Portable Solution: Keep Supported Persistent ID Types

One design lets JPA manage the ID using a common scalar type, while the domain uses a value object at application boundaries:

```java
package com.example.domain;

public record CustomerId(Long value) {
    public CustomerId {
        if (value == null || value <= 0L) {
            throw new IllegalArgumentException("ID must be positive");
        }
    }
}
```

```java
package com.example.persistence;

import com.example.domain.CustomerId;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id; // JPA manages ID as Long.

    private String name;

    protected Customer() {
    }

    public Customer(String name) {
        this.name = name;
    }

    public Long getPersistentId() {
        return id;
    }

    public CustomerId getDomainId() {
        return id == null ? null : new CustomerId(id);
    }
}
```

When looking up an entity:

```java
CustomerId customerId = new CustomerId(7L);

Customer customer =
    entityManager.find(Customer.class, customerId.value());
```

Here, `CustomerId` provides type clarity at the domain/application layer. JPA continues using `Long` as the persistent identifier, needing no converter on `@Id`.

A complex DDD system can separate domain models and persistence models into distinct classes so database types never leak into the domain. That is an architectural choice, not mandatory for every small application.

### 3.3. If the ID Is a String Business Code

Suppose a product is identified by a stable SKU:

```java
@Entity
public class CatalogProduct {

    @Id
    @Column(name = "sku", length = 64)
    private String sku; // Valid storage key in this example.

    private String displayName;

    protected CatalogProduct() {
    }

    public CatalogProduct(String sku, String displayName) {
        this.sku = sku;
        this.displayName = displayName;
    }
}
```

No converter is needed just to store a `String` in a text column. If the domain has an `SkuCode` value object, you can wrap the string in service/domain APIs while keeping the persistent ID mapping as `String`.

Distinguish **business keys** from **surrogate keys**. Names or codes that can change or carry reuse risks should not be used casually as `@Id`. Key selection must rest on long-term identity requirements, not on whether a converter could be attached.

### 3.4. `@EmbeddedId` and Composite Key Components

A composite key can be described via an `@Embeddable`:

```java
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class OrderLineId implements Serializable {

    private Long orderId;
    private Integer lineNo;

    protected OrderLineId() {
    }

    public OrderLineId(Long orderId, Integer lineNo) {
        this.orderId = orderId;
        this.lineNo = lineNo;
    }

    public Long getOrderId() {
        return orderId;
    }

    public Integer getLineNo() {
        return lineNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof OrderLineId that)) return false;
        return Objects.equals(orderId, that.orderId)
            && Objects.equals(lineNo, that.lineNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(orderId, lineNo);
    }
}
```

```java
@Entity
public class OrderLine {

    @EmbeddedId
    private OrderLineId id;

    private String sku;

    protected OrderLine() {
    }
}
```

Fields `orderId` and `lineNo` contribute to **the entity's primary key**. Therefore, never assume that "being inside `@Embeddable`" means every field automatically supports converters like ordinary embeddables. For composite keys, follow JPA ID mappings and verify provider capabilities if considering value objects or custom conversions inside key components.

This also applies when using `@IdClass`: attributes annotated with `@Id` remain identifiers; converters on them are not guaranteed by the standard.

### 3.5. `@MapsId` Is Not a Workaround for Converter Limits

`@MapsId` can be used when an entity derives all or part of its key from an association to another entity, common in shared primary keys or derived identity models:

```java
@Entity
public class CustomerProfile {

    @Id
    private Long id;

    @OneToOne
    @MapsId
    @JoinColumn(name = "customer_id")
    private Customer customer;

    protected CustomerProfile() {
    }
}
```

`@MapsId` and `@JoinColumn` tell JPA how to map the derived-identity relationship. **Do not put a converter on `customer` to force an entity reference into a `Long`**. To go from `Customer` to a foreign key, JPA already has association mapping.

## 4. Second Limitation: Version Attributes `@Version`

### 4.1. Version Belongs to Optimistic Locking

JPA uses `@Version` to detect when two transactions update the same entity based on stale state:

```java
@Entity
public class InventoryItem {

    @Id
    private Long id;

    private int quantity;

    @Version
    private Long version;

    protected InventoryItem() {
    }
}
```

Suppose initially:

| id | quantity | version |
|---:|---:|---:|
| 41 | 20 | 3 |

Transactions A and B both read `version = 3`:

```text
A reads (quantity=20, version=3)
B reads (quantity=20, version=3)

A updates quantity=19
    -> UPDATE ... WHERE id=41 AND version=3
    -> version increments to 4

B attempts to update quantity=18 from version=3
    -> old version check no longer matches
    -> optimistic lock conflict
```

Exact provider-generated SQL may vary, yet the core idea is that **version is managed by JPA and included in update predicates to detect conflicts**.

### 4.2. Do Not Use a Converter to Replace the Version Type

Example to avoid:

```java
public record Revision(long value) { }

@Converter
public class RevisionConverter
        implements AttributeConverter<Revision, Long> {
    @Override
    public Long convertToDatabaseColumn(Revision revision) {
        return revision == null ? null : revision.value();
    }

    @Override
    public Revision convertToEntityAttribute(Long value) {
        return value == null ? null : new Revision(value);
    }
}

@Entity
public class IncorrectDocument {

    @Id
    private Long id;

    @Version
    @Convert(converter = RevisionConverter.class)
    private Revision version; // Not portable in JPA.
}
```

`@Version` is governed by the persistence provider's optimistic locking rules. Converters are not a mechanism to arbitrarily extend the version types JPA accepts. Instead, use **a specification/provider-supported version type**, such as a supported integer type, and let JPA manage that attribute.

```java
@Version
@Column(name = "version", nullable = false)
private Long version;
```

If the API layer needs to expose the revision as a string or value object, convert it when building the DTO:

```java
public record DocumentResponse(Long id, String revision) { }

// Example building response after loading entity:
DocumentResponse response = new DocumentResponse(
    document.getId(),
    String.valueOf(document.getVersion())
);
```

DTOs can use a different representation from persistent fields. Constructing a DTO does not alter `@Version` mapping rules.

### 4.3. Do Not Manually Mutate Version Arbitrarily

Another mistake:

```java
document.setVersion(document.getVersion() + 1L);
```

In principle, version must be controlled by the provider under optimistic locking rules. Manually incrementing version in business code can cause mismatches or unintended conflicts. Protect transactions, place `@Version` properly, and let JPA detect contention.

## 5. Third Limitation: Entity Association Attributes

### 5.1. Associations Are Not Basic Values

Annotations:

- `@ManyToOne`
- `@OneToOne`
- `@OneToMany`
- `@ManyToMany`

describe **links between entities**, distinct from `@Basic` or default basic fields.

For example:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id")
    private Customer customer;

    protected PurchaseOrder() {
    }
}
```

JPA manages the `PurchaseOrder.customer` relationship tied to foreign key `customer_id`. Do not apply a converter to turn the `Customer` reference into a key:

```java
@ManyToOne
@Convert(converter = CustomerToLongConverter.class)
private Customer customer; // Not a standard converter mapping.
```

Reasons:

- Associations must preserve the target entity's identity.
- Providers may create proxies or lazy-load the linked entity.
- Associations participate in cascades, joins, flush ordering, foreign keys, and consistency checks.
- A converter only transforms two values X↔Y; it does not replace the full association mapping contract.

### 5.2. What If Only a Reference Code Is Needed?

A design can store a **scalar value** instead of an association:

```java
@Entity
public class ImportRecord {

    @Id
    private Long id;

    @Column(name = "external_customer_code", length = 50)
    private String externalCustomerCode;

    protected ImportRecord() {
    }
}
```

This is an ordinary basic attribute. If the application wants a value object for that reference code, a converter can fit **provided the attribute is not `@Id`, `@Version`, or another excluded mapping**.

However, storing a reference code string does not create a `@ManyToOne`. If the system requires a real association, foreign key constraints, and entity joins, use association mapping rather than expecting a converter to recover relationship semantics.

### 5.3. Entity Collections vs. Value Collections

Compare:

```java
@OneToMany(mappedBy = "customer")
private List<PurchaseOrder> orders;
```

and:

```java
@ElementCollection
private Set<String> tags;
```

`orders` is a collection of **entity relationships**, not basic elements using converters. By contrast, `tags` is a collection of basic values; JPA can map basic elements using a converter if needed.

## 6. Fourth Limitation: `@Enumerated` and Enum Converters

### 6.1. Two Different Strategies for Enums

A Java enum:

```java
public enum PaymentStatus {
    CREATED,
    AUTHORIZED,
    SETTLED,
    CANCELLED
}
```

can be mapped using JPA's built-in enum mechanism:

```java
@Enumerated(EnumType.STRING)
@Column(name = "payment_status", nullable = false)
private PaymentStatus status;
```

JPA stores the enum name via an appropriate representation, e.g., string `SETTLED`. `EnumType.ORDINAL` relies on ordinal positions; adding or reordering enum constants can corrupt stored data without careful migrations.

If you want to store domain-stable codes, e.g., `CREATED -> "C"`, `SETTLED -> "S"`, you can **use a converter instead of `@Enumerated`**:

```java
public enum PaymentStatus {
    CREATED("C"),
    AUTHORIZED("A"),
    SETTLED("S"),
    CANCELLED("X");

    private final String code;

    PaymentStatus(String code) {
        this.code = code;
    }

    public String code() {
        return code;
    }

    public static PaymentStatus fromCode(String code) {
        for (PaymentStatus status : values()) {
            if (status.code.equals(code)) {
                return status;
            }
        }
        throw new IllegalArgumentException(
            "Invalid PaymentStatus code: " + code
        );
    }
}
```

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class PaymentStatusConverter
        implements AttributeConverter<PaymentStatus, String> {

    @Override
    public String convertToDatabaseColumn(PaymentStatus status) {
        return status == null ? null : status.code();
    }

    @Override
    public PaymentStatus convertToEntityAttribute(String code) {
        return code == null ? null : PaymentStatus.fromCode(code);
    }
}
```

In the entity:

```java
@Convert(converter = PaymentStatusConverter.class)
@Column(name = "payment_status", nullable = false, length = 1)
private PaymentStatus status;
```

In the second approach, **do not add `@Enumerated`**. The converter represents the enum using custom codes; `@Enumerated` has its own separate enum mapping mechanism.

### 6.2. Do Not Combine `@Enumerated` and `@Convert`

An ambiguous configuration:

```java
@Enumerated(EnumType.STRING)
@Convert(converter = PaymentStatusConverter.class)
private PaymentStatus status; // Not a portable combination.
```

In JPA, converters do not apply per the standard to attributes annotated with `@Enumerated`. Even with `@Converter(autoApply = true)` for the enum, an attribute with `@Enumerated` remains excluded from automatic conversion under JPA rules.

**How to choose:**

| Requirement | Mapping Approach |
|---|---|
| Store enum names like `CREATED`, `SETTLED` | `@Enumerated(EnumType.STRING)` |
| Store ordinals for specialized requirements with controlled migrations | `@Enumerated(EnumType.ORDINAL)` (weigh risks) |
| Store fixed domain codes like `C`, `S` | `@Convert` with an enum converter; omit `@Enumerated` |
| Want native database enum types or specialized enum support | Check dialect/provider mechanisms and migrations; do not assume converters create native enums |

Recent Jakarta Persistence versions introduce additional enum representation capabilities; when using those features, verify **both specification version and provider**. The overarching rule is never mixing mapping mechanisms with conflicting semantics arbitrarily.

## 7. Fifth Limitation: `@Temporal` and Date/Time Types

### 7.1. `@Temporal` Has Its Own Purpose

In traditional JPA, `@Temporal` specifies the temporal type for `java.util.Date` and `java.util.Calendar`:

```java
@Temporal(TemporalType.DATE)
@Column(name = "birth_date")
private java.util.Date birthDate;

@Temporal(TemporalType.TIMESTAMP)
@Column(name = "created_at")
private java.util.Date createdAt;
```

JPA uses temporal mappings to select date, time, or timestamp representations. An attribute declared with `@Temporal` is not a portable target for converters.

Example not to rely on:

```java
@Temporal(TemporalType.TIMESTAMP)
@Convert(converter = LegacyDateConverter.class)
private java.util.Date createdAt;
```

This is not a standard way to ask JPA to apply both conversion mechanisms simultaneously.

### 7.2. With `java.time`, `@Temporal` Is Usually Unnecessary

Modern Java provides:

- `LocalDate` for dates without time.
- `LocalTime` for local time of day.
- `LocalDateTime` for local date and time.
- `Instant` for absolute points on the timeline.
- `OffsetDateTime` for date-time with offset.

Many `java.time` types already have basic mappings in modern JPA versions, so you can write:

```java
@Column(name = "business_day")
private java.time.LocalDate businessDay;
```

Do not add `@Temporal` on `LocalDate`. If the application wants a value object representing a business day:

```java
public record BusinessDay(java.time.LocalDate value) {
    public BusinessDay {
        if (value == null) {
            throw new IllegalArgumentException("Business day is required");
        }
    }
}
```

You can create a converter **for this basic attribute** provided neither `@Temporal` nor another excluded mapping is used:

```java
@Converter
public class BusinessDayConverter
        implements AttributeConverter<BusinessDay, java.time.LocalDate> {

    @Override
    public java.time.LocalDate convertToDatabaseColumn(
            BusinessDay businessDay) {
        return businessDay == null ? null : businessDay.value();
    }

    @Override
    public BusinessDay convertToEntityAttribute(
            java.time.LocalDate value) {
        return value == null ? null : new BusinessDay(value);
    }
}
```

```java
@Convert(converter = BusinessDayConverter.class)
@Column(name = "business_day")
private BusinessDay businessDay;
```

Distinguish **data semantics**: `LocalDateTime` carries no timezone, whereas `Instant` denotes a global instant on the timeline. Converters do not solve timezone selection, offsets, daylight saving rules, or database conventions automatically. Choose the Java type matching business semantics before writing a converter.

## 8. Special Mappings: When Are Converters Insufficient?

Not everything beyond `String`, `Long`, and `LocalDate` is off-limits to conversion. However, for mappings carrying special semantics, identify precisely at which layer the converter operates.

### 8.1. `@Embedded`: Converts Inner Attributes, Does Not Collapse the Whole Object

An embeddable groups multiple columns:

```java
@Embeddable
public class ContactDetails {

    @Convert(converter = EmailAddressConverter.class)
    @Column(name = "email")
    private EmailAddress email;

    @Column(name = "phone")
    private String phone;

    protected ContactDetails() {
    }
}
```

```java
@Entity
public class ContactOwner {

    @Id
    private Long id;

    @Embedded
    private ContactDetails details;

    protected ContactOwner() {
    }
}
```

Here, `email` is a **basic field inside the embeddable**, so the converter works as intended. However, `details` annotated with `@Embedded` is **a group of attributes**, not a single basic field onto which you can slap `AttributeConverter<ContactDetails, String>` and expect JPA to collapse a multi-column mapping into one column.

If you want a value object stored in a single column, design it as an appropriate basic converted attribute and do not use `@Embedded` on that attribute. If you want multiple columns, use `@Embeddable` with component mappings.

### 8.2. Overriding a Converter on a Field Inside an Embeddable

An entity can override a converter by path:

```java
@Embedded
@Convert(
    attributeName = "email",
    converter = EmailAddressConverter.class
)
private ContactDetails details;
```

Meaning of `attributeName = "email"`: the `email` attribute **inside** `details` gets the converter. This differs from converting the whole `details` object.

Deeper paths or keys/values of map collections have special `attributeName` rules. For complex mappings, follow the exact annotation syntax of your Jakarta Persistence version instead of guessing from Java field names without inspecting embeddable/collection structures.

### 8.3. `@EmbeddedId` Differs from `@Embedded`

Two superficially similar declarations:

```java
@Embedded
private ShippingAddress shippingAddress;
```

and:

```java
@EmbeddedId
private OrderLineId id;
```

With `@Embedded`, the object is a value component of the entity, and converters can apply to eligible basic attributes inside.

With `@EmbeddedId`, the entire object serves as **the entity's identifier**. Identity restrictions still apply; never infer that converters are portable on key components simply because they sit inside an embeddable.

### 8.4. `@ElementCollection`: Value Elements Can Be Converted

Example of a value object used as a tag:

```java
public record TagCode(String value) {
    public TagCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty tag");
        }
    }
}
```

```java
@Converter
public class TagCodeConverter
        implements AttributeConverter<TagCode, String> {

    @Override
    public String convertToDatabaseColumn(TagCode tag) {
        return tag == null ? null : tag.value();
    }

    @Override
    public TagCode convertToEntityAttribute(String value) {
        return value == null ? null : new TagCode(value);
    }
}
```

```java
@Entity
public class Note {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "note_tag",
        joinColumns = @JoinColumn(name = "note_id")
    )
    @Column(name = "tag_code")
    @Convert(converter = TagCodeConverter.class)
    private Set<TagCode> tags = new HashSet<>();

    protected Note() {
    }
}
```

In this example, `Note` is an entity; `TagCode` is a basic value mapped by the converter into strings in the collection table. These annotations require imports such as `jakarta.persistence.ElementCollection`, `CollectionTable`, `JoinColumn`, `Column`, `Convert`, and `java.util.Set`/`HashSet`.

Key distinctions:

- `@ElementCollection Set<TagCode>`: elements are **values**, convertible via appropriate basic mappings.
- `@OneToMany List<NoteTagEntity>`: elements are **entities**, belonging to relationship mapping and never replaced by converters.
- Map collections with complex keys/values have specific `@Convert.attributeName` rules; do not apply "every collection can be converted" to entity associations.

### 8.5. `@Lob`: Converters Do Not Guarantee Desired BLOB/CLOB Types

`@Lob` indicates large-object data, such as:

```java
@Lob
private byte[] documentBytes;

@Lob
private String articleBody;
```

Distinguish:

- `@Lob` describes **large-object semantics** at the persistence layer.
- `AttributeConverter` describes **conversion between Java type X and intermediate type Y**.
- The JDBC driver and dialect determine exact binary, character, and SQL type mappings.
- `@Basic(fetch = FetchType.LAZY)` on a basic LOB is only a hint; providers may load it eagerly.

If combining a converter with a basic `@Lob` attribute, confirm the post-conversion data shape, provider support, and resulting column type. For instance, a converter encoding strings to byte arrays **does not guarantee** JPA creates the right compatible BLOB column across all databases. Some providers also distinguish ordinary binary columns from locator-based LOBs.

Depending on needs, use `@Lob byte[]`/`@Lob String` directly, or provider/JDBC type mechanisms to control DDL and binding. Converters also do not turn `byte[]` into streaming I/O or manage cryptography automatically.

### 8.6. JSON, SQL Arrays, and Specialized Column Types

A converter can serialize a value object into a `String`:

```java
@Converter
public class PreferencesConverter
        implements AttributeConverter<Preferences, String> {

    @Override
    public String convertToDatabaseColumn(Preferences value) {
        return value == null ? null : value.toJson();
    }

    @Override
    public Preferences convertToEntityAttribute(String value) {
        return value == null ? null : Preferences.fromJson(value);
    }
}
```

Yet doing so **does not force** the database to use a native JSON column. If you need JSON-path querying, JSON indexing, SQL arrays, geometry, native DB enums, custom binary types, or vendor features, an X↔String converter alone may not suffice.

You may need:

- Suitable dialect/schema migration configuration.
- JSON/array mapping mechanisms per JPA provider version.
- Custom JDBC types or provider type descriptors.
- Database-specific SQL features.

For example, `@JdbcTypeCode` is a Hibernate-specific annotation, **not a portable Jakarta Persistence annotation**. When using such features, document provider and version dependencies explicitly in the project.

## 9. `autoApply` Does Not Bypass Limitations

`@Converter(autoApply = true)` tells the provider to automatically apply the converter to type-matching basic attributes:

```java
@Converter(autoApply = true)
public class EmailAddressConverter
        implements AttributeConverter<EmailAddress, String> {

    @Override
    public String convertToDatabaseColumn(EmailAddress value) {
        return value == null ? null : value.value();
    }

    @Override
    public EmailAddress convertToEntityAttribute(String value) {
        return value == null ? null : new EmailAddress(value);
    }
}
```

If an entity has:

```java
private EmailAddress primaryEmail;
private EmailAddress backupEmail;
```

both eligible basic attributes can use the converter automatically without placing `@Convert` on each field.

**Yet `autoApply` does not legitimize excluded positions.** Auto-apply converters should not be relied upon to map:

- `@Id` or `@EmbeddedId`.
- `@Version`.
- Entity associations.
- Attributes with `@Enumerated`.
- Attributes with `@Temporal`.

If a codebase uses the same domain type across multiple roles, examine every usage site. For example, `CustomerCode` might be a **basic non-ID attribute** in an import log table while serving as an **ID attribute** in the customer entity; standard converter behavior can only be expected at eligible sites.

### 9.1. Precedence of Explicit Converters and Disabling Automatic Conversion

When an auto-apply converter exists for `EmailAddress`, you can disable it on a specific basic attribute:

```java
@Convert(disableConversion = true)
private EmailAddress rawEmail;
```

However, disabling conversion means the provider must still have a valid basic mapping for **type `EmailAddress`**. If that is a custom Java type the provider cannot persist natively, turning off the converter does not generate a fallback mapping. Thus `disableConversion = true` only fits when another valid storage mapping is defined.

Or select an explicit converter:

```java
@Convert(converter = EmailAddressConverter.class)
private EmailAddress email;
```

Explicit configuration shows code readers precisely how an attribute is converted, especially when multiple converters exist for the same domain type.

### 9.2. One Converter Should Not Hide Unrelated Behaviors

Suppose a `String` converter uppercases every string and sets `autoApply = true`. Its effect can ripple across hundreds of attributes—proper names, API keys, tokens, or user text—corrupting data semantics.

Prefer **specialized domain types** (`EmailAddress`, `CurrencyCode`, `CountryCode`) or explicit `@Convert` for transformations with clear business meaning.

## 10. Conversion Rules Must Align with the JPA Lifecycle

### 10.1. Do Not Assume Each Transaction Invokes the Converter Exactly Once

A converter can be called by the JPA provider at moments such as:

- Hydrating data from query results.
- Preparing values to write to the database.
- Synchronizing managed entity state.
- Binding JPQL or Criteria parameters for mapped attributes.
- Other internal operations depending on provider and dirty-checking strategy.

Never rely on **invocation count or exact call ordering** of a converter to execute business logic.

Example to avoid:

```java
@Override
public String convertToDatabaseColumn(EmailAddress value) {
    auditService.recordEmailChanged(value); // Dangerous side effect.
    return value == null ? null : value.value();
}
```

A converter is not an extension point for emitting audit events, sending emails, or calling HTTP services. JPA calling a converter during flush, load, or query binding does not mean a user just performed an "email changed" business action.

If auditing or domain events are needed, use explicit service/domain events or controlled lifecycle callbacks per requirements.

### 10.2. Conversions Should Preserve Round-Trip Meaning

For a valid value `x`:

```text
X domain
   |
   | convertToDatabaseColumn(x)
   v
Y database representation
   |
   | convertToEntityAttribute(y)
   v
X' domain
```

The general expectation is that `X'` has **the same business meaning** as `x`. It need not be the same Java object reference, yet equality or equivalence should be clearly defined.

Example of a converter that rounds monetary values:

```java
@Override
public BigDecimal convertToDatabaseColumn(MoneyAmount value) {
    return value.amount().setScale(0, RoundingMode.HALF_UP);
}
```

If fractional digits matter, this conversion loses information. Define precision, length, timezone, charset, and null representation requirements before choosing a converter.

### 10.3. Converters Must Handle Null Explicitly

Both methods can receive `null` values in practice. For example:

```java
@Override
public String convertToDatabaseColumn(EmailAddress value) {
    return value == null ? null : value.value();
}

@Override
public EmailAddress convertToEntityAttribute(String value) {
    return value == null ? null : new EmailAddress(value);
}
```

Do not rely on assumptions about whether the provider always or never passes `null` to a converter. Coercing `null` into a "default value" also needs careful consideration because it blurs the difference between "no data yet" and "a valid value exists."

### 10.4. Exceptions When Converting Legacy Data

If the database already holds legacy enum codes or invalid values, `convertToEntityAttribute` may throw when loading entities:

```java
throw new IllegalArgumentException("Unsupported code: " + code);
```

This can cause queries to fail. When changing representations or introducing new converters, plan legacy data migrations or backward-compatible reading strategies aligned with business requirements.

### 10.5. `equals` and Dirty Checking

Immutable value objects with component-based `equals`/`hashCode` are generally easier to work with in persistence than complex mutable types. If a domain type is mutated internally without the entity noticing, the provider may need snapshot comparison or custom mutability handling to detect dirty state.

`AttributeConverter` **does not solve all mutable-type and dirty-checking issues**. When handling JSON objects, custom collections, or byte arrays, verify your provider's snapshot/mutability behavior; prefer constructing new values and reassigning the attribute when appropriate for the domain.

## 11. JPQL, Criteria, and Native SQL: Where Do Converters Apply?

### 11.1. JPQL Operates on Mapped Java Attributes

Suppose `Payment.status` is a basic enum mapped with `PaymentStatusConverter`:

```java
List<Payment> results = entityManager
    .createQuery(
        "select p from Payment p where p.status = :status",
        Payment.class
    )
    .setParameter("status", PaymentStatus.SETTLED)
    .getResultList();
```

Here `p.status` has a converter mapping. The JPA provider can translate the `PaymentStatus.SETTLED` parameter into its column representation, e.g., `"S"`, because the parameter is bound to a mapped persistent attribute.

### 11.2. Native SQL Lacks Full Mapped-Attribute Context

With raw SQL:

```java
List<?> rows = entityManager.createNativeQuery(
    "select id from payment where payment_status = :code"
)
.setParameter("code", "S")
.getResultList();
```

Here, bind values matching the actual SQL column. Do not assume a native SQL parameter named `:status` lets JPA infer which converter to run, because native queries do not necessarily tie parameters to JPA attributes.

If native SQL results need mapping into domain value objects, configure result mappings or convert at the application layer using provider-supported mechanisms.

### 11.3. Converters Do Not Replace Validation and Constraints

A converter can normalize codes on write, yet it does not replace:

- Database unique constraints and foreign keys.
- Authorization checks and business rules.
- Check constraints on value ranges.
- Transaction management.
- Schema and historical data migrations.

Especially for IDs and versions, no converter replaces JPA's identity and locking mechanisms.

## 12. Complete Example: Valid and Invalid Mappings in the Same Domain

Suppose a payment application has:

- Database-generated ID.
- Version for optimistic locking.
- Association to customer.
- Payment status using single-character codes.
- External partner code as a value object.
- Creation timestamp.
- Long text note.

Proposed entity:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Lob;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Version;
import java.time.Instant;

@Entity
public class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    @Convert(converter = PaymentStatusConverter.class)
    @Column(name = "status_code", nullable = false, length = 1)
    private PaymentStatus status;

    @Convert(converter = PartnerCodeConverter.class)
    @Column(name = "partner_code", length = 40)
    private PartnerCode partnerCode;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Lob
    @Column(name = "note")
    private String note;

    protected Payment() {
    }

    // Constructors and domain methods added as needed.
}
```

Assuming `PartnerCode` is a value object and `PartnerCodeConverter` converts it to `String`, this converter works because `partnerCode` is a **regular basic attribute**, not an ID or association.

Diagram:

```text
                      Payment entity
                            |
      +---------------------+----------------------+
      |                     |                      |
   @Id Long id         @Version Long         @ManyToOne Customer
      |                     |                      |
      v                     v                      v
 Identity mapping     Version mapping        Association / FK
      |                     |                      |
      +---------------------+----------------------+
                            |
             Remaining basic attributes
                 /                     \
                v                       v
     PaymentStatus + @Convert    PartnerCode + @Convert
                |                       |
                v                       v
             String "S"             String "PARTNER-42"
                \                       /
                 +---------------------+
                            |
                            v
                 SQL columns in payment
```

Decision table:

| Attribute | Annotation | Converter? | Reason |
|---|---|---|---|
| `id` | `@Id` | **No** | ID managed by JPA |
| `version` | `@Version` | **No** | Optimistic locking |
| `customer` | `@ManyToOne` | **No** | Association mapping |
| `status` | `@Convert`, no `@Enumerated` | **Yes** | Enum encoded via domain codes |
| `partnerCode` | `@Convert` | **Yes** | Custom basic value |
| `createdAt` | Basic `Instant` | Usually **not needed** | Built-in basic mapping for temporal types |
| `note` | `@Lob` `String` | **Not needed** | Character LOB needs no value converter |

The takeaway is that **a custom Java type does not automatically mandate a converter**, and **having a converter does not mean it works on every attribute position of an entity**.

## 13. Provider-Specific Exceptions in Hibernate or Other Providers

Hibernate, EclipseLink, or other JPA providers may support mappings beyond the standard scope. For example, a provider might permit conversion on IDs or offer custom types for enums, JSON, arrays, or specialized keys.

When deciding to use such capabilities, distinguish three levels:

| Level | Example | Consequence |
|---|---|---|
| **Standard JPA** | Converter on basic field `EmailAddress` | High portability across providers |
| **Standard JPA + DB/dialect config** | Converter `EmailAddress -> String` with specific column length | Converter logic portable; schema remains DB-dependent |
| **Provider extension** | Custom Hibernate type, vendor SQL/JDBC annotations, converters on non-guaranteed sites | Tied to provider, version, and driver |

Provider extensions can be used when the benefits justify them, provided you document:

1. Exact provider version and dialect in use.
2. Actual SQL/JDBC types bound and read.
3. Behavior with query parameters, `find`, `merge`, caches, and dirty checking.
4. Compatibility with schemas, migrations, and existing data.
5. Behavior under optimistic locking or composite keys if applicable.

The fact that code "works on current Hibernate" does not prove it is a portable Jakarta Persistence requirement. This lesson prioritizes standard rules while allowing **deliberate** extensions when architecture calls for them.

## 14. Common Mistakes and Fixes

### Mistake 1: Using `@Convert` on an ID Because the ID Is a Value Object

```java
@Id
@Convert(converter = CustomerIdConverter.class)
private CustomerId id;
```

**Issue:** IDs belong to the group not guaranteed by the standard for converters.

**Fix:** use a valid persistent ID type such as `Long` or `String`; translate between persistent IDs and domain wrappers in services/mappers, or use a well-controlled provider-specific design.

### Mistake 2: Converting a Version Type Instead of Standard `@Version`

```java
@Version
@Convert(converter = RevisionConverter.class)
private Revision revision;
```

**Issue:** `@Version` is provider-managed and does not support arbitrary type customization via portable converters.

**Fix:** use a supported version type such as `Long`, and convert into a separate DTO/domain representation when needed.

### Mistake 3: Using a Converter on `@ManyToOne`

```java
@ManyToOne
@Convert(converter = CustomerConverter.class)
private Customer customer;
```

**Issue:** Associations are not basic attributes.

**Fix:** map using `@JoinColumn`, `@JoinTable`, and appropriate relationship annotations; use converters only for reference codes if they are truly basic values.

### Mistake 4: Combining `@Enumerated` and an Enum Converter

```java
@Enumerated(EnumType.STRING)
@Convert(converter = StatusConverter.class)
private Status status;
```

**Issue:** Two competing enum strategies; non-portable.

**Fix:** choose either `@Enumerated` or a converter, never both simultaneously.

### Mistake 5: Combining `@Temporal` and an Arbitrary Converter

```java
@Temporal(TemporalType.DATE)
@Convert(converter = CustomDateConverter.class)
private java.util.Date date;
```

**Issue:** Property already has a dedicated temporal mapping.

**Fix:** choose an appropriate Java temporal model; if a custom value object is needed, use a basic field without `@Temporal` and a valid converter.

### Mistake 6: Assuming Every Field Inside `@EmbeddedId` Is a Regular Value Field

```java
@Embeddable
class OrderId {
    @Convert(converter = OrderNumberConverter.class)
    private OrderNumber number;
}

@EmbeddedId
private OrderId id;
```

**Issue:** Composite key mapping remains inside identity space. Rules for non-ID embeddables cannot be assumed to apply automatically to IDs.

**Fix:** use key components with JPA/provider-supported ID mappings, or explicitly verify extensions if special types are needed.

### Mistake 7: Using a Converter as an SQL Type Selector

```java
// X -> String does not mean the column becomes JSONB or CLOB.
@Convert(converter = ObjectToJsonStringConverter.class)
private Preferences preferences;
```

**Issue:** Converters only convert Java types; the SQL type may remain an ordinary text type.

**Fix:** use schema/JDBC mappings matching the desired SQL type, potentially using provider extensions for native JSON.

### Mistake 8: Assuming `autoApply = true` Applies to IDs and Versions Too

**Issue:** `autoApply` remains subject to converter exclusion rules.

**Fix:** organize domain types and mappings explicitly, pick JPA-supported types for IDs/versions, and rely on `autoApply` only for eligible basic attributes.

### Mistake 9: Mixing Converters with Stateful Encryption

An encryption converter using random IVs or fetching keys from arbitrary services can produce different stored values for the same domain value, impacting equality searches, snapshot comparisons, keys, caches, and key rotation migrations. When encryption at rest is needed, design dedicated storage, key rotation, and query strategies. Converters do not solve all cryptographic and security requirements.

### Mistake 10: Using Converters to Replace Business Validation

Converters can reject invalid representations on read, yet incoming values must still be validated at domain boundaries, and the database still needs appropriate constraints. Do not wait until the first table load to discover an invalid value that the application could have blocked up front.

## 15. Practice Scenarios

### Exercise 1: Identifying Eligible Attributes

Consider the class:

```java
@Entity
public class Device {

    @Id
    private String serialNo;

    @Version
    private Long version;

    @Enumerated(EnumType.STRING)
    private DeviceState state;

    @ManyToOne
    private Warehouse warehouse;

    private FirmwareCode firmwareCode;

    protected Device() {
    }
}
```

**Task:** Which attributes are appropriate for applying an `AttributeConverter`?

**Suggested Answer:**

- `serialNo`: no, because it is the ID.
- `version`: no, because it is `@Version`.
- `state`: not alongside `@Enumerated`; you may drop `@Enumerated` and use a converter if custom domain codes are desired.
- `warehouse`: no, because it is an association.
- `firmwareCode`: **yes**, if it is an eligible basic value type with an appropriate converter.

### Exercise 2: Changing Enum Representation

A table stores codes `"N"` and `"D"` for delivery states, while the Java enum constants are `NEW` and `DELIVERED`.

**Task:** Can `@Enumerated(EnumType.STRING)` read the legacy data?

**Suggested Answer:** No, because legacy data uses short codes differing from enum constant names. Choose an enum X↔String converter (without `@Enumerated`), or migrate the data to enum names if you want `EnumType.STRING`.

### Exercise 3: Using a Value Object for ID While Staying Portable

The domain wants `InvoiceId` as a record wrapping `Long`, while the JPA repository wants to use `EntityManager.find`.

**Task:** Design how to accept the ID from the API and query the entity.

**Suggested Answer:** Define `InvoiceId(Long value)` in domain/API layers, while keeping `@Id Long id` on the JPA entity. The repository unwraps `invoiceId.value()` when calling `find`. Avoid putting a converter on `@Id`.

### Exercise 4: Embedded Data vs. Embedded ID

Entity `Person` has `@Embedded Address`, where `postalCode` is a `PostalCode` value object. Entity `OrderLine` has `@EmbeddedId OrderLineId`, whose key has an `OrderNumber` component.

**Task:** Do converters for `PostalCode` and `OrderNumber` enjoy the same level of support?

**Suggested Answer:** No. A converter on basic field `Address.postalCode` is the standard case inside a non-ID embeddable. A component of `@EmbeddedId` belongs to key mapping and should not rely on portable converters.

### Exercise 5: JPQL and Native SQL

A `Payment.status` field uses a converter to store enum `SETTLED` as code `"S"`.

**Task:** Distinguish parameters for these two queries:

```java
// JPQL
"select p from Payment p where p.status = :status"

// Native SQL
"select id from payment where status_code = :statusCode"
```

**Suggested Answer:** In JPQL, `:status` binds to a mapped attribute with a converter, so pass the corresponding domain enum value. In native SQL, do not assume JPA infers a converter from the column name; bind the matching SQL representation, e.g., `"S"`, or use provider-specific result/parameter mappings.

### Exercise 6: Why `autoApply` Still Cannot Save It

A converter for `DocumentNumber` is configured with `autoApply = true`. That type appears in two places:

```java
@Id
private DocumentNumber number;

private DocumentNumber relatedNumber;
```

**Task:** Are these two fields equivalent?

**Suggested Answer:** No. `number` is an ID; converters are not guaranteed by standard JPA there. `relatedNumber` is a regular basic field, so the converter can apply automatically if eligible. Redesign the ID mapping rather than tweaking `autoApply`.

## 16. Guide to Choosing a Mapping Mechanism

When encountering a new Java type on an entity, walk through these questions:

```text
Is the attribute an ID (@Id / @EmbeddedId)?
  |
  +-- Yes --> Choose an ID mapping supported by JPA/provider.
  |
  +-- No
       |
       v
   Is it @Version?
       |
       +-- Yes --> Choose a valid version type, let the provider manage it.
       |
       +-- No
            |
            v
       Is it an entity relationship?
            |
            +-- Yes --> Use @ManyToOne/@OneToMany/... and join mappings.
            |
            +-- No
                 |
                 v
            Does it have @Enumerated or @Temporal?
                 |
                 +-- Yes --> Choose the specialized mapping,
                 |           or remove the specialized annotation
                 |           before using an appropriate converter.
                 |
                 +-- No
                      |
                      v
                Is it a basic value?
                      |
                      +-- Yes --> Consider AttributeConverter.
                      |
                      +-- No --> Consider @Embeddable,
                                   collection mappings,
                                   custom JDBC/provider types.
```

Summary selection table:

| Goal | Mechanism to Prefer |
|---|---|
| Domain value object ↔ basic string/number | `AttributeConverter<X, Y>` |
| Auto-generated ID | `@Id` + `@GeneratedValue` on a supported ID type |
| Domain ID wrapper ↔ JPA scalar ID | Map at service/repository boundary or separate domain/persistence models |
| Controlling concurrent update conflicts | `@Version` + transactions and optimistic locking |
| Entity relationships | `@ManyToOne`, `@OneToMany`, `@JoinColumn`, etc. |
| Enum storing names | `@Enumerated(EnumType.STRING)` |
| Enum storing custom codes | Enum converter on basic field, no `@Enumerated` |
| Modern Java dates/times | Appropriate `java.time` basic mapping |
| Multi-component / multi-column value object | `@Embeddable`/`@Embedded` |
| Collection of basic values | `@ElementCollection`, optionally with element converter |
| Large objects | `@Lob` or separate storage depending on requirements |
| JSON/array/geometry/native SQL types | Specialized JDBC/provider/database mappings when needed |

## 17. Key Takeaways When Working with Converters

- **`AttributeConverter` is for basic value attributes.** It is an X↔Y conversion point, not a replacement for all ORM mappings.
- **Identifiers and versions have their own contracts.** Never attach converters to `@Id`, `@EmbeddedId`, or `@Version` assuming standard behavior.
- **Entity associations are relationship mappings.** Do not convert entity references to foreign keys via converters.
- **`@Enumerated` and `@Temporal` exclude converters under the standard.** To use a custom converter, select the corresponding mapping strategy and remove conflicting annotations.
- **`@Embedded`, `@ElementCollection`, and `@Lob` require analyzing the right level.** Basic fields inside an embeddable or basic collection elements can convert; entire embedded objects, composite keys, and specialized SQL types are different matters.
- **`autoApply` does not remove limitations**, and `@Convert(disableConversion = true)` does not invent a fallback mapping for a Java type JPA cannot natively persist.
- **Converters should be pure, deterministic, and side-effect-free.** Avoid depending on call counts, transactions, network calls, or external mutable state.
- **Provider extensions can be used when truly necessary**, provided you explicitly manage version, dialect, JDBC, and migration dependencies.

Whenever you see `@Convert` on a JPA entity, first determine **whether that attribute is a basic value or a special mapping**. From that question, you will know whether to keep the converter, switch to another standard annotation, or choose a more specialized persistence mechanism.
