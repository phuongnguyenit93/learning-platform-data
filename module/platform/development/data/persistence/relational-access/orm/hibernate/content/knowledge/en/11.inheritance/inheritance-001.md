# @MappedSuperclass and Shared Mapping in Hibernate

In a Java application using Hibernate/Jakarta Persistence, multiple entities may share technical attributes such as `id`, `version`, `createdAt`, and `updatedAt`. If `@Id`, `@Column`, `@Version` annotations or timestamp update logic are repeated across dozens of entities, any change to mapping conventions becomes difficult to control.

**`@MappedSuperclass` allows defining shared mapping in a Java parent class and letting child entities inherit it.** Hibernate treats the mapped attributes of the parent class as part of each child entity. The parent class itself **is not a standalone entity**, has no separate table, and cannot be the polymorphic query target of JPQL/HQL.

For example, `Article` and `Product` both inherit from `AuditedRecord`:

```mermaid
classDiagram
    class AuditedRecord {
        <<MappedSuperclass>>
        -Long id
        -long version
        -Instant createdAt
        -Instant updatedAt
    }
    class Article {
        <<Entity>>
        -String title
    }
    class Product {
        <<Entity>>
        -String sku
        -BigDecimal price
    }
    AuditedRecord <|-- Article
    AuditedRecord <|-- Product
```

In the database, only the actual tables for `Article` and `Product` exist; the columns mapped from `AuditedRecord` are placed into **each child table**. No `audited_record` table is automatically created just because `@MappedSuperclass` is used.

This lesson clarifies how Hibernate inherits mapping metadata, the boundaries of a mapped superclass, how to use `@AttributeOverride`/`@AssociationOverride`, the differences compared to `@Entity` + `@Inheritance` and `@Embeddable`, and how to choose a design in a real project.

## 1. What Problem Does @MappedSuperclass Solve?

Suppose a system has two types of data: articles and products. Both require a primary key, a version to detect overwrites, and creation/update timestamps.

Without a shared class, one might have to repeat:

```java
@Entity
@Table(name = "articles")
public class Article {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version")
    private long version;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    @Column(name = "title", nullable = false)
    private String title;

    // Constructor, getters, and lifecycle logic...
}
```

`Product` then has nearly identical declarations. This duplication easily causes inconsistencies: entity A uses column name `created_at` while entity B uses `creation_time`; one class has `@Version` while another forgets it; callbacks setting creation timestamps are inconsistent.

A mapped parent class helps:

- **Reuse mapping declarations**: `@Id`, `@GeneratedValue`, `@Version`, `@Column`, converters, callbacks, and suitable associations.
- **Standardize data conventions**: audit column names, Java data types, ID strategies, and lifecycle logic.
- **Reduce Java code duplication**: shared getters and helpers do not have to be rewritten in each entity.
- **Keep child entities independent**: each entity has its own table, primary key, and domain-specific queries.
- **Allow certain mappings to be overridden in child entities**: for example, renaming an inherited column with `@AttributeOverride`.

This is **mapping metadata inheritance** (*mapping inheritance*), not automatically creating an entity inheritance model for polymorphic queries.

## 2. How Does @MappedSuperclass Work?

Jakarta Persistence provides the annotation:

```java
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class AuditedRecord {
    // Shared mapped attributes.
}
```

A class annotated with `@MappedSuperclass`:

1. Is a **regular Java class** that can contain fields, getters, methods, constructors, and shared logic.
2. Can declare **persistent attributes** and mapping annotations inherited by child entities.
3. Can define `@Id`, `@Version`, basic attributes, embeddables, and suitable relationship mappings.
4. **Is not a standalone managed entity type**: there is no separate table solely due to this annotation.
5. Cannot be used as an entity root for JPQL/HQL, `EntityManager.find`, or an entity relationship pointing to a “parent class record” as an entity.
6. Can be `abstract` or concrete; using `abstract` usually makes it clear that it should not be instantiated directly.
7. Can be inherited by an entity, or by another mapped superclass and ultimately an entity.

When `Article extends AuditedRecord`, Hibernate determines the mapping of `Article` from **the declarations in Article plus the declarations inherited from AuditedRecord**.

```text
Java:
AuditedRecord   (@MappedSuperclass)
├── Article     (@Entity)
└── Product     (@Entity)

Database:
articles: id, row_version, created_at, updated_at, title
products: id, row_version, created_at, updated_at, sku, price

No AuditedRecord table is generated.
```

### 2.1. What Is Inherited and What Does Not Exist

| Component | Result in Child Entity |
|---|---|
| Persistent fields declared in the mapped superclass | Included in the child entity's mapping |
| `@Id` and generated ID strategy in the parent class | Can serve as the ID mapping of each child entity |
| `@Version` | Can be used for optimistic locking for each child entity |
| `@Column` and converters | Mapping metadata is inherited, can be overridden where permitted |
| Validly declared lifecycle callbacks | Can be invoked when the child entity participates in the corresponding lifecycle event |
| Regular Java methods | Inherited according to Java rules |
| Table for the mapped superclass | **Does not exist automatically** |
| Entity name and JPQL root for the mapped superclass | **Does not exist automatically** |
| A shared global identifier across all child entities | **Does not exist automatically** |
| A polymorphic relationship to all child types via the mapped superclass | **Does not exist solely via @MappedSuperclass** |

A regular Java method on the parent class can still be used with all child objects. However, Java supporting `List<AuditedRecord>` does not mean Hibernate supports `select r from AuditedRecord r`.

## 3. Complete Example: Parent Class Sharing ID, Version, and Audit

The example uses the Jakarta Persistence API in Hibernate 6+ projects, with a database supporting identity columns. Column/table names are for illustration only and must be created via corresponding migrations in a real system.

### 3.1. Defining the @MappedSuperclass Parent Class

```java
import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.PrePersist;
import jakarta.persistence.PreUpdate;
import jakarta.persistence.Version;
import java.time.Instant;

@MappedSuperclass
public abstract class AuditedRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Column(
        name = "created_at",
        nullable = false,
        updatable = false
    )
    private Instant createdAt;

    @Column(name = "updated_at", nullable = false)
    private Instant updatedAt;

    protected AuditedRecord() {
        // Used by constructors of child entities.
    }

    @PrePersist
    protected void beforeInsert() {
        Instant now = Instant.now();
        if (createdAt == null) {
            createdAt = now;
        }
        updatedAt = now;
    }

    @PreUpdate
    protected void beforeUpdate() {
        updatedAt = Instant.now();
    }

    public Long getId() {
        return id;
    }

    public long getVersion() {
        return version;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public Instant getUpdatedAt() {
        return updatedAt;
    }
}
```

Roles of the components:

- `@MappedSuperclass`: tells JPA/Hibernate that persistent attributes in this class are used when mapping child entities.
- `@Id`: each child entity inherits an ID attribute. This is the **ID of each entity table**, not a shared table for the entire hierarchy.
- `@GeneratedValue(strategy = IDENTITY)`: the database generates IDs using an identity mechanism. This is only one option; systems using sequences may consider `SEQUENCE` depending on DBMS capabilities.
- `@Version`: each child entity record has its version managed to support optimistic locking. Two child entities do not share a single global version.
- `@Column`: declares the column name and certain mapping requirements; the actual schema and database constraints still need to be managed.
- `@PrePersist`/`@PreUpdate`: callbacks executed during the corresponding JPA/Hibernate lifecycle. Here, timestamps are taken from the **JVM clock**, not a database default or trigger.
- Read-only getters: prevent external APIs from arbitrarily overwriting ID, version, and creation timestamp.

The `@PreUpdate` callback does not necessarily run if there is no entity update operation through the ORM; nor does it automatically run for bulk JPQL/native SQL or for writers outside Hibernate. If audit timestamps must be guaranteed for every writer, design an appropriate database or auditing mechanism instead of relying solely on callbacks.

In the example, `id` and the fields have mapping annotations placed **on the fields**. This is a *field access* choice: Hibernate reads/writes fields directly according to the persistence mechanism, while getters primarily serve the domain API.

### 3.2. Article Entity Inheriting Shared Mapping

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.util.Objects;

@Entity
@Table(name = "articles")
public class Article extends AuditedRecord {

    @Column(name = "title", nullable = false, length = 180)
    private String title;

    protected Article() {
        // JPA constructor.
    }

    public Article(String title) {
        rename(title);
    }

    public String getTitle() {
        return title;
    }

    public void rename(String newTitle) {
        if (newTitle == null || newTitle.isBlank()) {
            throw new IllegalArgumentException(
                "Title must not be blank");
        }
        this.title = newTitle;
    }
}
```

`Article` does not need to redeclare `id`, `version`, `createdAt`, or `updatedAt`. Hibernate combines the inherited mapping of the parent class with `Article.title` to build the mapping for the `articles` table.

### 3.3. Product Entity Inheriting the Same Parent Class

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "products")
public class Product extends AuditedRecord {

    @Column(name = "sku", nullable = false, length = 40, unique = true)
    private String sku;

    @Column(
        name = "price",
        nullable = false,
        precision = 19,
        scale = 2
    )
    private BigDecimal price;

    protected Product() {
        // JPA constructor.
    }

    public Product(String sku, BigDecimal price) {
        this.sku = Objects.requireNonNull(sku);
        changePrice(price);
    }

    public String getSku() {
        return sku;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void changePrice(BigDecimal newPrice) {
        if (newPrice == null || newPrice.signum() < 0) {
            throw new IllegalArgumentException(
                "Price must be non-negative");
        }
        this.price = newPrice;
    }
}
```

`Product` has its own non-negative price business rule, while sharing the ID/version/audit mapping from `AuditedRecord`. A mapped superclass should contain mechanisms that are genuinely shared; do not put rules that apply only to `Product` into the parent class.

### 3.4. Corresponding Database Tables

To visualize the mapping, with a DBMS supporting identity syntax such as PostgreSQL, the schema may look like:

```sql
CREATE TABLE articles (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    title VARCHAR(180) NOT NULL
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    row_version BIGINT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE NOT NULL,
    sku VARCHAR(40) NOT NULL UNIQUE,
    price NUMERIC(19, 2) NOT NULL
);
```

The DDL syntax is a PostgreSQL example; SQL types generated by Hibernate or migrations may differ depending on Dialect/version. Ensure that `Instant` mapping and timezone policy are compatible with the database being used.

**There is no** `audited_records` table. The `articles` and `products` tables exist independently; both having an `id` column does not make equal IDs in the two tables represent the same record.

### 3.5. Persist, Update, and Query

Example of a transactional application service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import java.math.BigDecimal;

@Service
public class CatalogService {

    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void createExamples() {
        Article article = new Article("Hibernate basics");

        Product product = new Product(
            "BOOK-001",
            new BigDecimal("199.00")
        );

        entityManager.persist(article);
        entityManager.persist(product);
    }

    @Transactional
    public void updateProduct(Long productId) {
        Product product =
            entityManager.find(Product.class, productId);

        if (product == null) {
            throw new IllegalArgumentException(
                "Product not found");
        }

        product.changePrice(new BigDecimal("179.00"));
        // Hibernate dirty checking and version on flush.
    }
}
```

When persisting `Article`, Hibernate uses the `articles` table; when persisting `Product`, it uses the `products` table. `@PrePersist` on the mapped superclass can be invoked for child entities during their respective lifecycles. `@Version` is used in conflict checking for the **record belonging to that entity itself**.

Valid queries:

```java
List<Article> articles = entityManager.createQuery(
        "select a from Article a order by a.id",
        Article.class)
    .getResultList();

List<Product> products = entityManager.createQuery(
        "select p from Product p where p.price > :min",
        Product.class)
    .setParameter("min", new BigDecimal("100.00"))
    .getResultList();
```

Do not treat the following query as a valid entity query just because Java has a parent class:

```java
// Invalid for a parent class with only @MappedSuperclass:
entityManager.createQuery(
    "select r from AuditedRecord r",
    AuditedRecord.class
);
```

`AuditedRecord` is not a managed named entity root in the query model. If the business requirement needs “retrieve all Article and Product records in a single polymorphic query,” a true entity inheritance root, an appropriate view/query, or another aggregated query design may be needed.

## 4. Which Mappings Should Go into @MappedSuperclass?

Good candidates are **durable conventions with equivalent meaning** across multiple entities.

| Information Group | Example | Suitable to Share? |
|---|---|---|
| Identifier key | `@Id`, `@GeneratedValue` | Yes, if the entities truly share the same ID strategy |
| Optimistic lock | `@Version` | Yes, if the entities all require record-level versioning |
| Technical audit | `createdAt`, `updatedAt`, callbacks | Yes, if using the same time source and semantics |
| Soft-delete state | `deletedAt`, `isDeleted` | Only if all entities share the same rules, queries, and retention |
| Tenant identifier | `tenantId` | Field can be shared, but filtering and authorization must be designed separately |
| Data access rules | Permission checks, security policies | Not automatically guaranteed just by inheriting a field |
| Domain-specific fields | `price` for Product, `title` for Article | Usually placed on child entities |
| Relationship to a common entity | `owner`, `createdBy` | Can be used if cardinality, ownership, and semantics are identical |
| Different lifecycles | Cascade delete, auto-publish, state transition conditions | Avoid putting in the parent class when not uniformly applicable |

A common mistake is turning a mapped superclass into a **“god base entity”** with too many columns where each child entity only uses a subset. Every persistent attribute in the superclass is included in the mapping of child entities, which can force unrelated tables to carry unnecessary columns.

If only *Java logic* needs to be shared without sharing columns, a plain Java parent class or interface may be more suitable.

## 5. @AttributeOverride: Changing Columns of Inherited Attributes

By default, `@Column` metadata on the mapped superclass is inherited. However, legacy tables may use different column names.

For example, the new system uses `created_at`, while a historical table still uses `registered_at`. There is no need to duplicate the entire base class just for one different column name.

### 5.1. Overriding a Column Name in a Child Entity

```java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "legacy_registrations")
@AttributeOverride(
    name = "createdAt",
    column = @Column(
        name = "registered_at",
        nullable = false,
        updatable = false
    )
)
public class LegacyRegistration extends AuditedRecord {

    @Column(name = "reference_code", nullable = false)
    private String referenceCode;

    protected LegacyRegistration() {}
}
```

When mapping `LegacyRegistration`, Hibernate maps the inherited Java attribute `createdAt` to the `registered_at` column instead of `created_at`. Other attributes (`id`, `version`, `updatedAt`) still use the mapping declared in the parent class unless overridden.

Points to remember:

- `name = "createdAt"` is the **inherited Java attribute name**, not the original column name.
- `column = @Column(...)` defines the replacement column mapping. If the original mapping has important constraints such as `nullable`, `updatable`, `length`, or `precision`, redeclare the appropriate settings in the override.
- The actual schema must have the `registered_at` column with the right type; `@AttributeOverride` does not replace migrations.
- Do not arbitrarily override ID or version when entities do not genuinely share the same semantics. If ID strategies differ significantly, consider splitting the parent class.

### 5.2. Overriding Multiple Attributes

```java
@Entity
@Table(name = "external_events")
@AttributeOverrides({
    @AttributeOverride(
        name = "createdAt",
        column = @Column(
            name = "created_on",
            nullable = false,
            updatable = false
        )
    ),
    @AttributeOverride(
        name = "updatedAt",
        column = @Column(
            name = "modified_on",
            nullable = false
        )
    )
})
public class ExternalEvent extends AuditedRecord {
    // Specific attributes...
}
```

`@AttributeOverrides` groups multiple override rules. In Java/Jakarta Persistence versions that support repeatable annotations, repeating `@AttributeOverride` may be available; choose a style consistent with your project version.

### 5.3. Overriding Nested Attributes Inside an Embeddable

If a mapped superclass contains an `@Embedded` attribute and a child entity needs to rename a nested attribute's column, `@AttributeOverride` can use an appropriate attribute path, such as `"address.city"`. However, you must understand the actual mapping of `Address` and the override placement; valid paths depend on the embedded structure and JPA version. Do not guess column names by arbitrary string concatenation.

## 6. @AssociationOverride: Changing Join Columns of Inherited Relationships

A mapped superclass can also provide shared associations. For example, many record types have a **creator**:

```java
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class OwnedRecord extends AuditedRecord {

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "owner_id", nullable = false)
    private AppUser owner;

    protected OwnedRecord() {}

    protected OwnedRecord(AppUser owner) {
        this.owner = java.util.Objects.requireNonNull(owner);
    }

    public AppUser getOwner() {
        return owner;
    }
}
```

Here, `AppUser` must be a **real entity** with `@Id`, not a mapped superclass, unless the target mapping is defined by a valid entity. For example:

```java
@Entity
@Table(name = "app_users")
public class AppUser {
    @Id
    private Long id;

    protected AppUser() {}

    public Long getId() {
        return id;
    }
}
```

A child entity with a legacy table using `created_by_user_id` instead of `owner_id` can override the association:

```java
import jakarta.persistence.AssociationOverride;
import jakarta.persistence.Entity;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "reports")
@AssociationOverride(
    name = "owner",
    joinColumns = @JoinColumn(
        name = "created_by_user_id",
        nullable = false
    )
)
public class Report extends OwnedRecord {
    protected Report() {}

    public Report(AppUser owner) {
        super(owner);
    }
}
```

Explanation:

- `name = "owner"` is the name of the **inherited association attribute**.
- `joinColumns` overrides the foreign key column in the `reports` table; in this example, it references the `app_users.id` primary key under the default mapping.
- `@AssociationOverride` is used for **relationship mappings**; `@AttributeOverride` is used for **basic/embedded attributes**. Do not swap them arbitrarily.
- When a relationship has multiple join columns or a join table, the override mapping must describe the corresponding full structure.
- If child entities have different relationship meanings—for example, one is the author and another is the approver—do not force them to inherit the same association just because both point to `AppUser`.

With bidirectional relationships and inverse collections, `mappedBy`, owning side, lifecycle, and portability can become complex when lifting shared mappings to a parent class. Keep shared associations **clear in meaning and simple enough**, and verify against the requirements of Jakarta Persistence and the capabilities of the Hibernate release in use. Do not assume a mapped superclass is a polymorphic entity target that can be freely used in `@ManyToOne`.

## 7. How Does @MappedSuperclass Differ from @Entity + @Inheritance?

Both use Java inheritance, but they express **very different** meanings in the relational model.

### 7.1. @MappedSuperclass Shares Mapping, Without Creating an Entity Root

```java
@MappedSuperclass
public abstract class BusinessRecord {
    @Id
    private Long id;
}

@Entity
public class Invoice extends BusinessRecord {
    private String number;
}

@Entity
public class Shipment extends BusinessRecord {
    private String trackingCode;
}
```

`Invoice` and `Shipment` are two independent entities. Each can be queried individually, but `BusinessRecord` cannot be used as an entity root for polymorphic queries based solely on that inheritance relationship.

### 7.2. @Entity + @Inheritance Creates a True Entity Hierarchy

If the domain has a parent concept that needs to be **stored, identified, and queried polymorphically**, the parent class may require `@Entity` along with an inheritance strategy:

```java
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;

@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "document_type")
public abstract class Document {
    @Id
    @GeneratedValue
    private Long id;
}

@Entity
public class InvoiceDocument extends Document {
    private String invoiceNumber;
}

@Entity
public class ShippingDocument extends Document {
    private String trackingCode;
}
```

In this case, `Document` is a true entity root. With `SINGLE_TABLE`, child types are stored in the same hierarchy table and distinguished by a discriminator; Hibernate can query polymorphically:

```java
List<Document> documents = entityManager.createQuery(
    "select d from Document d",
    Document.class
).getResultList();
```

This example only illustrates the mapping; in a real system, table names, generated IDs, constraints, and which columns are nullable across subtypes must be specified.

### 7.3. Comparing the Models

| Criterion | `@MappedSuperclass` | `@Entity` + `@Inheritance` | `@Embeddable` |
|---|---|---|---|
| Is the parent type itself a managed entity? | No | Yes, for the entity root | No |
| Does a separate table exist for the “parent type”? | No | Depends on `SINGLE_TABLE`, `JOINED`, `TABLE_PER_CLASS` | No |
| Do child entities inherit shared columns? | Yes | Yes, according to the inheritance strategy | Not via `extends`; uses `@Embedded` |
| JPQL polymorphic root for parent type | No | Yes | No |
| Can call `find(Base.class, id)` | No | Yes, if Base is an entity with an identifier | No |
| Sharing ID/version mapping | Convenient | Yes, within the entity hierarchy | Usually not the purpose of a value embeddable |
| When is it suitable? | Independent entities sharing metadata | Subtypes that are variations of the same business entity type | Multiple entities containing a group of value attributes |
| Relationship to parent type as an entity | No | Yes, to a valid entity root | No, because an embeddable is not an entity |

### 7.4. Entity Inheritance Strategies

Once `@Entity` is chosen for the root and polymorphic queries are needed, Hibernate/JPA offers common strategies:

- **`SINGLE_TABLE`:** the entire hierarchy shares one table and typically has a discriminator. Polymorphic queries are straightforward, though there may be many nullable subtype-specific columns.
- **`JOINED`:** the root table holds shared columns, and subtype tables hold specific columns linked via key. Subtype queries may require joins.
- **`TABLE_PER_CLASS`:** each concrete class has a corresponding table containing inherited attributes as well. Polymorphic queries may require union or an equivalent mechanism and carry their own performance/ID constraints.

`@MappedSuperclass` differs from all three strategies in terms of **entity hierarchy and query capability**. Even though `TABLE_PER_CLASS` can create multiple tables containing shared columns, the root of an entity inheritance hierarchy is still a managed entity, whereas a mapped superclass is not.

### 7.5. When Should @MappedSuperclass Be Chosen?

Choose `@MappedSuperclass` when:

1. Entities such as `Article`, `Product`, and `Shipment` have **independent lifecycles and queries**.
2. What is shared consists mainly of technical attributes such as ID/version/audit.
3. There is no need to query `select x from BaseType x` to fetch all subtypes.
4. No polymorphic association to all subtypes via the parent class is needed.
5. You want to reuse metadata without forcing domain-unrelated entities into the same entity hierarchy.

If subclasses are genuinely variants of **the same domain object type** and the system needs to operate on them polymorphically in the database, consider entity inheritance.

## 8. How Does @MappedSuperclass Differ from @Embeddable?

Suppose `Article` and `Product` both have **shipping address information**. An address is a value with independent meaning in the data model, not necessarily a parent class of Article or Product.

Instead of:

```java
@MappedSuperclass
public abstract class AddressFields {
    private String street;
    private String city;
}
```

and forcing every entity to `extends AddressFields`, it can be modeled as a **value object**:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Address {

    @Column(name = "street")
    private String street;

    @Column(name = "city")
    private String city;

    protected Address() {}

    public Address(String street, String city) {
        this.street = street;
        this.city = city;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
}
```

Entity using composition:

```java
@Entity
@Table(name = "warehouses")
public class Warehouse {

    @Id
    private Long id;

    @Embedded
    private Address address;

    protected Warehouse() {}
}
```

`@Embeddable` and `@Embedded` fit when multiple entities **have a group of attributes** (*has-a*), while `@MappedSuperclass` fits when entities **are Java variants inheriting the same technical mapping characteristics** (*is-a* at the code level, though not necessarily is-a at the database entity level).

An embeddable typically has no separate table/identity; its columns are placed in the owning entity's table according to the mapping. It can be used multiple times in the same entity via `@AttributeOverride` to distinguish column names, such as `billingAddress` and `shippingAddress`.

### 8.1. Do Not Overuse extends Just to Share Two Fields

Java has only **one direct superclass**, so if an entity extends a base class solely to get `street`/`city`, it may lose the ability to inherit from another domain hierarchy. Composition via `@Embeddable` is more flexible when a group of attributes is not truly part of a parent class's identity.

Conversely, ID/version and certain lifecycle conventions are natural candidates for a mapped superclass, as they essentially form a common technical contract for entities.

## 9. Field Access, Property Access, and Inherited Mapping

JPA has two fundamental access modes:

- **Field access:** mapping annotations such as `@Id` are placed on fields; Hibernate works directly with persistent fields.
- **Property access:** mapping annotations are placed on getters; Hibernate accesses properties via getters/setters and valid mappings.

The placement of `@Id` in the hierarchy often determines the default access mode; therefore, the strategy should be consistent between the mapped superclass and child entities.

### 9.1. Consistent Field Access Example

```java
@MappedSuperclass
public abstract class BaseEntity {
    @Id
    @GeneratedValue
    private Long id;

    public Long getId() {
        return id;
    }
}

@Entity
public class NewsItem extends BaseEntity {
    @Column(name = "headline")
    private String headline;
}
```

`@Id` and `@Column` are both on fields, avoiding ambiguity.

### 9.2. When Property Access Is Desired

```java
@MappedSuperclass
@Access(AccessType.PROPERTY)
public abstract class PropertyAccessBase {

    private Long id;

    @Id
    @GeneratedValue
    public Long getId() {
        return id;
    }

    protected void setId(Long id) {
        this.id = id;
    }
}
```

In practice, decide on a consistent access mode across the entire hierarchy or explicitly annotate `@Access` in the necessary scope when mixing. Do not place `@Column` on both a field and a getter of the same name hoping Hibernate will choose correctly: this can lead to duplicate mappings or access-strategy-dependent behavior.

With property access, getters/setters used for persistence must satisfy the provider's requirements; with field access, restricting public setters for ID/version still works well because Hibernate accesses the fields directly.

## 10. Sharing @Id and Key Generation Strategies: Conditions and Limitations

Putting `@Id` in a mapped superclass is convenient, but **choosing an ID strategy is a separate decision that must be consistent with the database**.

### 10.1. IDENTITY

```java
@MappedSuperclass
public abstract class IdentityBase {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
}
```

When each concrete entity table has an identity column, inheriting this mapping may be suitable. The ID of an `Article` and the ID of a `Product` can both be `1` while identifying records in **two different tables**. Do not treat a standalone ID as a global identity without accompanying entity type context.

The `IDENTITY` strategy typically requires executing an insert to obtain the ID, which can affect insert batching. If the DBMS performs better with sequences, evaluate the corresponding solution.

### 10.2. SEQUENCE

```java
@MappedSuperclass
public abstract class SequenceBase {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "global_record_sequence"
    )
    @SequenceGenerator(
        name = "global_record_sequence",
        sequenceName = "global_record_sequence",
        allocationSize = 50
    )
    private Long id;
}
```

This example uses **a shared sequence** for child entities. This may be suitable when the intent is to allocate IDs from the same source; however, the tables remain independent, and sharing a sequence **does not automatically create** a polymorphic entity root.

Placing a generator in a mapped superclass can affect generator/sequence names in subclasses; check generator name scope, allocation/optimizer mechanisms, and corresponding schemas according to your Hibernate/JPA version. If each table needs its own sequence or a different ID strategy, do not force every entity into a base class sharing an unsuitable generator.

### 10.3. Do Not Declare @Id Twice

If the parent class already has `@Id`, a normal child entity **should not declare another independent @Id** just because a different field name is preferred. This can cause the ORM to misinterpret the ID strategy or accidentally create a composite key mapping. If a child entity has a special natural/composite key, consider splitting out a parent class that only holds audit fields, letting the child entity define its own ID.

## 11. Inheriting @Version and Optimistic Locking

A mapped superclass can contain:

```java
@Version
@Column(name = "row_version")
private long version;
```

Each child entity has a version column in **its own table**. When a managed entity is modified, Hibernate can use the version to detect concurrent updates. An illustrative SQL update:

```sql
UPDATE products
SET price = ?, row_version = ?
WHERE id = ? AND row_version = ?;
```

If two transactions read the same old version and both modify it, one transaction may fail when the version no longer matches. The application must decide how to handle conflicts (for example, returning a concurrent update error or prompting the user to reload).

**Inheriting `@Version` does not guarantee all concurrency constraints.** It primarily protects against conflicts per entity/version and operations going through the corresponding locking mechanism. Bulk updates, native SQL, or multi-table rules may require separate design.

Do not manually assign `version++` in business code. Version is managed by the ORM according to its contract. If an entity actually does not need optimistic locking or uses a different strategy, consider whether it should inherit from this specific parent class.

## 12. Lifecycle Callbacks in @MappedSuperclass

JPA callbacks such as `@PrePersist` and `@PreUpdate` can be declared in a mapped superclass, allowing child entities to share persistence-related behavior.

### 12.1. Timestamps from the JVM

As in the `AuditedRecord` example:

```java
@PrePersist
protected void beforeInsert() {
    Instant now = Instant.now();
    createdAt = now;
    updatedAt = now;
}

@PreUpdate
protected void beforeUpdate() {
    updatedAt = Instant.now();
}
```

This is one implementation choice. Systems needing a unified time source may use an application-managed clock, an audit listener solution, Hibernate-generated timestamps, or database defaults/triggers.

Callbacks should be designed so they do not depend on querying other data or calling persistence APIs that cause complex side effects during the lifecycle. When using multiple callbacks across a hierarchy/entity listeners, understand the invocation order and override/exclude behavior per the specification.

### 12.2. Hibernate-Specific Timestamps

Hibernate provides annotations such as:

```java
@CreationTimestamp
private Instant createdAt;

@UpdateTimestamp
private Instant updatedAt;
```

These annotations let Hibernate set timestamps on insert/update; the time source (VM or DB) and how values are retrieved depend on version/configuration. **Do not simultaneously use a manual timestamp callback and a self-generating annotation on the same field without clearly defining which one is responsible for generating the value.**

For audits requiring guarantees across all write paths, JPA callbacks do not cover:

- Bulk JPQL/HQL updates/deletes operating directly against the DB.
- Native SQL bypassing the managed entity lifecycle.
- Writers outside Hibernate.
- Asynchronous post-transaction tasks.

Therefore, compliance audit requirements may need audit tables, database triggers, CDC, outbox, or other mechanisms suited to system needs.

### 12.3. Entity Listeners and Inheritance

A parent class can also participate in configuring appropriate entity listeners via `@EntityListeners`. Before sharing listeners, decide which callbacks apply to every entity and when a subtype needs to exclude superclass callbacks via Jakarta Persistence mechanisms such as `@ExcludeSuperclassListeners`.

Do not hide differing business logic across multiple entities inside a shared callback just to reduce code. Callbacks should perform lifecycle tasks with clear responsibilities.

## 13. Relationship Mappings in @MappedSuperclass: Use Selectively

A mapped superclass can share associations such as `@ManyToOne` to a common entity. However, before placing an association in a parent class, consider:

1. Is the **cardinality** identical? For example, every child entity has exactly one owner.
2. Is the **business meaning** identical? `owner`, `creator`, and `approver` may be three distinct concepts even though all point to `AppUser`.
3. Is the **foreign key location** right? Each child entity table will have the FK according to the mapping, unless overridden.
4. Is **cascade** dangerous? Using `CascadeType.REMOVE` from a record type to a shared user can lead to unintended data deletion.
5. Is **fetching** appropriate? An association inherited by hundreds of entities affects how they are loaded.
6. Is **bidirectional mapping** truly needed? A mapped superclass is not an entity root usable as a polymorphic target; an inverse side with `mappedBy` tightly coupled to a specific subtype can be hard to share portably.

If an association is used by only a subset of entities, consider creating **a dedicated intermediate mapped superclass** instead of placing it in the most general base class.

```mermaid
classDiagram
    class AuditedRecord {
      <<MappedSuperclass>>
      -Long id
      -Instant createdAt
    }
    class OwnedRecord {
      <<MappedSuperclass>>
      -AppUser owner
    }
    class Report {
      <<Entity>>
      -String name
    }
    class Product {
      <<Entity>>
      -BigDecimal price
    }
    AuditedRecord <|-- OwnedRecord
    OwnedRecord <|-- Report
    AuditedRecord <|-- Product
```

`Report` can inherit ID/audit and owner; `Product` only inherits ID/audit. This reduces unnecessary columns and relationships in the `products` table.

## 14. @MappedSuperclass and Repository Architecture

A common source of confusion: `AuditedRecord` can serve as a **generic bound in Java**, but it is not an entity with a repository query root.

A valid Java abstraction:

```java
public interface Identified {
    Long getId();
}

@MappedSuperclass
public abstract class IdentifiedRecord implements Identified {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Override
    public Long getId() {
        return id;
    }
}
```

Utility code can accept various child entities:

```java
public static boolean hasDatabaseId(Identified record) {
    return record.getId() != null;
}
```

However, to query, you must work with actual entity types, for example:

```java
Article article =
    entityManager.find(Article.class, articleId);

Product product =
    entityManager.find(Product.class, productId);
```

Do not assume a Spring Data repository can be declared directly on `AuditedRecord` as if `AuditedRecord` were a concrete managed entity:

```java
// Not a valid entity repository if AuditedRecord
// is only annotated with @MappedSuperclass.
interface BaseRecordRepository
    extends JpaRepository<AuditedRecord, Long> {
}
```

In Spring Data JPA, a shared repository interface can be used solely to **inherit method declarations**:

```java
@NoRepositoryBean
public interface BaseRepository<T extends AuditedRecord>
        extends JpaRepository<T, Long> {
}

public interface ArticleRepository
        extends BaseRepository<Article> {
}

public interface ProductRepository
        extends BaseRepository<Product> {
}
```

This means `BaseRepository` **is not instantiated as a repository for AuditedRecord**; concrete repositories are bound to actual entity types. `@NoRepositoryBean` is a Spring Data annotation, not part of Jakarta Persistence. Defining a generic base repository is simply a code organization choice, not required every time `@MappedSuperclass` is used.

## 15. Table Names, Schemas, and Migrations

`@MappedSuperclass` shares **mapping metadata**; it does not manage migrations automatically and does not create a parent table. If a new field is added to a mapped superclass inherited by 15 entities, all corresponding tables may need the new column added.

For example, adding:

```java
@Column(name = "last_modified_by", length = 64)
private String lastModifiedBy;
```

If all 15 child entities inherit that field without overrides or exclusions, Hibernate will expect the `last_modified_by` column in each entity's mapping. A migration updating only the `articles` table will not suffice if `products` also needs this field.

A schema change workflow should include:

1. Identify the **set of child entities** inheriting from the mapped superclass.
2. Identify the corresponding tables and column names after applying overrides.
3. Design migrations for all tables actually affected.
4. Account for existing data when adding a `NOT NULL` column or changing types.
5. Check compatibility during partial/rolling deployments.
6. Verify mapping against the actual schema per project testing procedures.

Hibernate can assist with schema generation/validation, but casually using `ddl-auto=update` in production does not replace a migration strategy. In particular, changing mappings in a parent class has a **wider blast radius than a single entity**.

### 15.1. Do Not Place @Table on a Mapped Superclass Expecting a Shared Table

`@Table` applies to entity table mapping, whereas a mapped superclass itself has no separate table. The purpose of the parent class is to provide column/association mappings for child entities. If a shared root table is truly needed, design entity inheritance instead of relying on `@MappedSuperclass`.

### 15.2. Data Types and Dialects Can Introduce Differences

A shared `Instant`, `UUID`, enum, or JSON column may be mapped differently across PostgreSQL, MySQL, Oracle, or SQL Server. The same `@MappedSuperclass` does not guarantee identical DDL and JDBC behavior across all DBMSs.

Dialect selection, driver, DB version, and integration tests still need independent evaluation. In multi-DBMS systems, an overly vendor-specific base mapping can reduce portability.

## 16. Common Design Mistakes

### 16.1. Confusing @MappedSuperclass with @Entity

```java
@MappedSuperclass
public abstract class PaymentRecord {
    @Id
    private Long id;
}
```

If writing JPQL:

```sql
select p from PaymentRecord p
```

Hibernate has no `PaymentRecord` entity root to query under this mapping. The fix depends on the goal: if only reusing attributes, query concrete entities; if polymorphic queries across all subtypes are needed, design an `@Entity` root with an inheritance strategy.

### 16.2. Creating an Overly Broad Parent Class

If `User`, `Order`, `Country`, and `AuditEvent` all extend a base containing `tenantId`, `ownerId`, `deletedAt`, `approvedBy`, `publishedAt`, and `priceCurrency`, many tables will be burdened with meaningless columns.

Share only genuinely common components and separate other parts into intermediate mapped superclasses, embeddables, or appropriate services/libraries.

### 16.3. Mistaking Java Inheritance for a Foreign Key Relationship

`Article extends AuditedRecord` does not create a foreign key from `articles` to an `audited_records` table. This is code/mapping inheritance, not an association between two tables.

### 16.4. Expecting Inherited IDs to Be Global IDs

If two tables use separate identities, `Article(id=1)` and `Product(id=1)` normally coexist. When storing external references or emitting events, explicitly identify the entity type or business identifier; do not pass a bare ID lacking context.

### 16.5. Overriding the Wrong Attribute Name

`@AttributeOverride(name = "created_at", ...)` is usually wrong if the Java property name is `createdAt`. `name` uses the **property name in the Java model**, not the SQL column name. The same applies to associations: `@AssociationOverride(name = "owner", ...)` uses the `owner` property.

### 16.6. Duplicating @Id or Mixing Conflicting ID Strategies

A child entity redeclaring an ID when the parent class already has `@Id` can lead to incorrect mappings or maintenance headaches. If the system has entities using sequences and others using composite keys, do not force all of them to share a base class defining IDENTITY.

### 16.7. Sharing @Version While Forgetting Concurrency Semantics

`@Version` supports optimistic locking per entity. It does not automatically lock rows in other tables, resolve aggregate operations, or catch native/bulk updates. The application must still design transactions and conflict handling.

### 16.8. Assuming Callbacks Audit Every Write Path

`@PrePersist`/`@PreUpdate` only apply within the proper entity lifecycle via the ORM. A migration, stored procedure, or update from another service will not execute those Java callbacks. If auditing across all sources is required, design it at the corresponding data/infrastructure level.

### 16.9. Mixing Field and Property Access Inconsistently

A parent class placing `@Id` on a field while a child entity places `@Column` on a getter without explicit `@Access` can produce unpredictable behavior or duplicate mappings. Choose one access strategy across the hierarchy, or explicitly document/annotate exceptions.

### 16.10. Using a Mapped Superclass as a Polymorphic Association Target

An attribute `@ManyToOne AuditedRecord record` does not become a valid polymorphic relationship just because `Article` and `Product` both extend `AuditedRecord`. Entity associations must point to a valid target entity with managed identity/mapping. If a single FK to multiple target types is required, design a different domain/DB model, or an entity inheritance root if appropriate.

### 16.11. Equating Mapping Reuse with Business Reuse

`@MappedSuperclass` is a mapping reuse mechanism; a parent class packed with unrelated business methods can violate aggregate boundaries. Only inherit behavior when the rule genuinely holds for every subclass.

## 17. Decision Method: @MappedSuperclass, @Embeddable, @Entity, or Interface?

Start from **the purpose of sharing**:

| Question | Suggestion |
|---|---|
| Only want independent entities to share `id/version/audit`? | `@MappedSuperclass` |
| Want multiple entities to contain a group of value fields like address, money, or date range? | `@Embeddable` + `@Embedded` |
| Want polymorphic queries, relationships to root, and modeling subtypes of the same entity kind? | `@Entity` + `@Inheritance` |
| Only want classes to share a Java API without sharing persistence mapping? | Interface or plain Java superclass |
| Entities only share an association within a small group? | Intermediate mapped superclass or appropriate composition structure |
| One subtype has a completely different ID from others? | Split out a base containing only audit fields, letting each entity declare `@Id` separately |
| Tables do not share the same lifecycle/columns? | Avoid an overly broad mapped superclass |
| Database schemas differ significantly? | Overrides can help, but too many overrides are a sign to reconsider the abstraction |

### 17.1. Step-by-Step Design Process

1. **List attributes that are truly shared** by name, data type, and business meaning.
2. **Determine whether entities are independent in lifecycle/queries.** If a polymorphic root is needed, consider entity inheritance instead of a mapped superclass.
3. **Choose the sharing mechanism:** superclass for technical mapping; embeddable for value components; interface for Java APIs.
4. **Decide the ID/version strategy** suitable for all entities expected to inherit.
5. **Check existing column/schema names.** If differences are minor, `@AttributeOverride`/`@AssociationOverride` can help; if they differ too much, do not force it.
6. **Design constructors/access/lifecycle callbacks** consistently with JPA.
7. **Assess schema change scope:** adding a field to the base will impact which tables?
8. **Keep specialized business logic in child entities or appropriate services**, avoiding turning the base into a dumping ground for all logic.
9. **Only use repositories/queries for real entities**, clearly stating when database polymorphism is desired.

## 18. Example of a Multi-Level yet Appropriately Sized Design

A project can split its base into two levels:

```java
@MappedSuperclass
public abstract class IdentifiedRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    public Long getId() {
        return id;
    }
}

@MappedSuperclass
public abstract class VersionedRecord
        extends IdentifiedRecord {

    @Version
    @Column(name = "row_version")
    private long version;

    public long getVersion() {
        return version;
    }
}

@Entity
@Table(name = "inventory_items")
public class InventoryItem extends VersionedRecord {

    @Column(name = "sku", nullable = false)
    private String sku;

    protected InventoryItem() {}
}

@Entity
@Table(name = "import_runs")
public class ImportRun extends IdentifiedRecord {

    @Column(name = "source_file", nullable = false)
    private String sourceFile;

    protected ImportRun() {}
}
```

`InventoryItem` has an ID and optimistic version; `ImportRun` only has an ID because this example does not yet require versioning. Not every entity must inherit a base containing all technical mechanisms.

However, an overly deep hierarchy also makes mappings hard to follow. Prefer one or a few classes with clear purposes over creating many abstraction layers for minor differences.

## 19. Conclusion

**`@MappedSuperclass` is a mapping inheritance tool, not a root entity type.** Shared persistent attributes and metadata are applied to each child entity; each child entity has its own table, its own table-scoped ID, and can be queried/persisted like a real entity. The mapped superclass itself has no table and is not a target for JPQL/HQL or polymorphic associations solely via Java inheritance.

An effective design uses mapped superclasses for **ID, version, audit, and genuinely identical mappings**, uses `@AttributeOverride`/`@AssociationOverride` when some columns or join columns must differ, and keeps specialized domain decisions in child entities. When a reusable value component is needed, choose `@Embeddable`; when polymorphic queries through an entity root are needed, choose `@Entity` with an appropriate `@Inheritance` strategy.

With any change to the parent class, remember that it is a mapping change across **all inheriting child entities**. Manage schemas, transactions, locking, and data access rules accordingly so that code reuse does not introduce false assumptions about the database.

### References

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — sections on mapped superclass, entity inheritance, attribute/association override, access type, and lifecycle callbacks.
- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — sections on inheritance, mapped superclass, identifiers, optimistic locking, and embeddable.
- [Hibernate ORM Javadocs](https://docs.jboss.org/hibernate/orm/current/javadocs/) — reference for `@MappedSuperclass`, `@AttributeOverride`, `@AssociationOverride`, and Hibernate-specific APIs.

The links above are for technical reference. When implementing in a project, verify against the **exact Hibernate/Jakarta Persistence version** and database that the application actually uses.
