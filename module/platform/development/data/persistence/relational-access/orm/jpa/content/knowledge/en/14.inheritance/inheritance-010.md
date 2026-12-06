# Choosing Inheritance or Composition Based on Business Requirements in JPA

In the Java Persistence API (JPA), a relationship between business concepts can be expressed via **inheritance** or **composition**. This choice affects not only Java class design, but also determines how JPA maps objects to relational tables, manages identity, generates queries, handles lifecycles, and deploys schema changes.

For example, a system has two product kinds:

- **Physical products** have weight, packaging info, and require shipping.
- **Digital products** have downloadable resources, access permissions, and require no physical shipping.

You could define `PhysicalProduct extends Product` and `DigitalProduct extends Product`. Yet if one product has **both a print edition and a downloadable edition**, or delivery options can be toggled on/off over time, this hierarchy design runs into trouble. In that case, a `Product` having multiple `FulfillmentOption`s may reflect business reality better.

**Central principle:** Do not start with "which `@Inheritance` should I use?", start with "**is this object a kind of** the other object, or **does it have a component/capability**?".

## 1. Distinguishing *is-a* and *has-a* relationships

### 1.1. Inheritance expresses *is-a*

~~~text
                  Product
                 /       \
                /         \
       PhysicalProduct   DigitalProduct
~~~

A `PhysicalProduct` **is a** `Product`. If shared Product behaviors apply meaningfully to every subtype, the superclass can define a common contract and subclasses implement specialized parts.

Example:

~~~java
public abstract class Product {
    public abstract String fulfillmentDescription();
}

public class PhysicalProduct extends Product {
    @Override
    public String fulfillmentDescription() {
        return "Physical shipping";
    }
}

public class DigitalProduct extends Product {
    @Override
    public String fulfillmentDescription() {
        return "Grant download access";
    }
}
~~~

When using a `List<Product>`, code can call `fulfillmentDescription()` without knowing the specific subtype. This is an expression of **polymorphism**.

However, if most subtypes cannot fulfill the shared contract or must constantly throw `UnsupportedOperationException`, the hierarchy may be modeling an *is-a* relationship that does not truly exist.

### 1.2. Composition expresses *has-a*

~~~text
                   Product
                      |
                      +-- FulfillmentOption(SHIPPING)
                      |
                      +-- FulfillmentOption(DOWNLOAD)
                      |
                      +-- FulfillmentOption(PICKUP)
~~~

In this model, Product **has fulfillment options**. One product can support multiple options simultaneously; adding or removing an option does not necessarily change the product's Java class.

Composition can be implemented using:

- A **value object** embedded into the entity via `@Embeddable`/`@Embedded`.
- A **dependent entity** via `@OneToOne` or `@OneToMany`.
- An **independent referenced entity** via `@ManyToOne`.
- A **strategy object** at the Java/service layer, not necessarily a JPA entity.

Composition does not mean every component must live in its own table or be an entity.

### 1.3. Initial selection criteria

| Question | Signals leaning toward inheritance | Signals leaning toward composition |
|---|---|---|
| Are the kinds mutually exclusive? | Yes, each entity belongs to one stable subtype | No, an entity can hold multiple traits at once |
| Does the "kind" change during the lifecycle? | Almost never | Can be toggled, added/removed, or changed |
| Is there a shared behavioral contract? | Yes, and every subtype fulfills it | Differences are data, policies, or capabilities |
| Need to query all subtypes as parent entities? | Clear polymorphism need | Can use one main entity and components |
| Are subtype attributes numerous with distinct constraints? | Can be a subtype | Can also be a component entity |
| Can multiple classification axes combine? | Easily explodes into too many subclasses | Components usually express combinations better |
| Need to track history/effective dates of traits? | Poor fit for fixed subclasses | Linked entity with metadata usually fits |

Do not apply this table like a rigid algorithm. These are questions to uncover **business invariants** before deciding on mappings.

## 2. How do Java inheritance and JPA entity inheritance differ?

In Java, `extends` only declares a relationship between classes. JPA also needs to know:

- Which classes are managed as entities?
- Is the superclass a queryable entity?
- Which tables do inherited fields map to?
- How do primary keys of superclass and subclass relate?
- When querying the superclass, must the provider return subtype instances?

JPA usually has three models to distinguish:

| Model | Key annotations | Is there a queryable parent entity? |
|---|---|---|
| Entity inheritance | `@Entity` on root and subtypes; `@Inheritance` on root | Yes |
| Mapped superclass | `@MappedSuperclass` | No, superclass is not an entity |
| Composition | `@Embedded`, `@OneToOne`, `@OneToMany`... | Does not create subtypes; object relations are mapped separately |

Entity inheritance example:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Product {
    // ...
}

@Entity
public class PhysicalProduct extends Product {
    // ...
}

@Entity
public class DigitalProduct extends Product {
    // ...
}
~~~

In this model, JPQL can query the entire hierarchy via the root entity:

~~~java
List<Product> products = entityManager.createQuery(
    "SELECT p FROM Product p", Product.class
).getResultList();
~~~

Results can contain `PhysicalProduct` and `DigitalProduct`. This is a **polymorphic query**: one root entity represents multiple concrete types.

## 3. The three JPA inheritance strategies

The JPA specification provides three main values of `InheritanceType`:

1. `SINGLE_TABLE`: entire hierarchy in one table.
2. `JOINED`: shared table plus tables for subclasses.
3. `TABLE_PER_CLASS`: each concrete entity has its own table containing inherited fields too.

If there is an entity hierarchy without `@Inheritance` on the root, the default strategy is **`SINGLE_TABLE`**.

### 3.1. `SINGLE_TABLE` — One table for all subtypes

Example annotations:

~~~java
@Entity
@Table(name = "product")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "product_kind",
    discriminatorType = DiscriminatorType.STRING
)
public abstract class Product {
}

@Entity
@DiscriminatorValue("PHYSICAL")
public class PhysicalProduct extends Product {
}

@Entity
@DiscriminatorValue("DIGITAL")
public class DigitalProduct extends Product {
}
~~~

Illustrative schema:

~~~sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    product_kind VARCHAR(30) NOT NULL,
    sku VARCHAR(40) NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(14,2) NOT NULL,
    shipping_weight_grams BIGINT,
    download_location VARCHAR(500)
);
~~~

Data:

~~~text
id | product_kind | sku      | shipping_weight_grams | download_location
---+--------------+----------+-----------------------+----------------------
 1 | PHYSICAL     | BOOK-01  | 600                   | NULL
 2 | DIGITAL      | EBOOK-01 | NULL                  | /downloads/book.epub
~~~

`@DiscriminatorColumn` helps the provider identify entity types in the hierarchy. `@DiscriminatorValue` sets the subtype-identifying value. The discriminator serves ORM entity classification, not as a primary key.

**Pros:**

- Simple schema, one table.
- General Product queries usually need no JOINs to subtype tables.
- FK relationships from other tables pointing to Product are convenient because all IDs live in one table.
- Suitable for small hierarchies or when subtype-specific fields are not excessive.

**Limitations:**

- One table can have many nullable columns since each subtype uses only certain columns.
- Not easy to place unconditional `NOT NULL` on a column required only by a certain subtype.
- Adding a subtype may require adding columns and updating discriminator constraints.
- If multiple kinds have very different field sets, the table becomes wide and hard to manage.

For instance, `shipping_weight_grams` is required for PHYSICAL yet meaningless for DIGITAL. A conditional DB constraint can help protect data:

~~~sql
ALTER TABLE product
ADD CONSTRAINT ck_product_subtype
CHECK (
    (product_kind = 'PHYSICAL'
        AND shipping_weight_grams IS NOT NULL)
    OR
    (product_kind = 'DIGITAL'
        AND download_location IS NOT NULL)
);
~~~

Syntax and applicability depend on the database; when adding a subtype, update the corresponding constraint. JPA annotations on subclasses are not always sufficient to generate all conditional business constraints.

### 3.2. `JOINED` — One root table and separate tables for subtypes

~~~java
@Entity
@Table(name = "product")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Product {
}

@Entity
@Table(name = "physical_product")
@PrimaryKeyJoinColumn(name = "product_id")
public class PhysicalProduct extends Product {
}

@Entity
@Table(name = "digital_product")
@PrimaryKeyJoinColumn(name = "product_id")
public class DigitalProduct extends Product {
}
~~~

Illustrative schema:

~~~sql
CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(14,2) NOT NULL
);

CREATE TABLE physical_product (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    shipping_weight_grams BIGINT NOT NULL
);

CREATE TABLE digital_product (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    download_location VARCHAR(500) NOT NULL
);
~~~

A `PhysicalProduct` is represented by a data row in `product` and a row in `physical_product` sharing the same ID. Yet on the Java/JPA side, they are **one entity of subtype PhysicalProduct**, not two different entities linked by `@OneToOne`.

**Pros:**

- Shared fields sit in the root table; subtype-specific fields sit in subtype tables.
- Can place distinct constraints such as `NOT NULL` on subtype tables.
- Avoids adding too many nullable columns for every type into one table.
- Provides a shared Product table for relationships outside the hierarchy to reference.

**Limitations:**

- Polymorphic queries may need JOINs to multiple child tables.
- Inserting/removing a subtype entity may touch multiple tables.
- Migrations adding a subtype usually require a new table and foreign key.
- FKs from child tables to the parent table alone are not enough for the DB to automatically enforce every invariant that each root row belongs to strictly one subtype; inspect the full write mechanism and constraints.

Choose JOINED when the system needs a true hierarchy yet subtype data differs considerably and requires a clean schema.

### 3.3. `TABLE_PER_CLASS` — One table per concrete class

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Product {
}

@Entity
@Table(name = "physical_product")
public class PhysicalProduct extends Product {
}

@Entity
@Table(name = "digital_product")
public class DigitalProduct extends Product {
}
~~~

Conceptual schema:

~~~text
physical_product
    id
    sku
    name
    price
    shipping_weight_grams

digital_product
    id
    sku
    name
    price
    download_location
~~~

Shared fields are repeated in each concrete table.

**Pros:** each subtype's table is relatively independent, and querying one subtype alone may need no JOIN to a root table.

**Limitations:**

- `SELECT p FROM Product p` queries may require UNION or multi-table aggregation techniques.
- Hard to have a standard FK pointing to "any Product" since no shared Product table exists holding all records.
- Shared columns are duplicated, and migrations changing a shared field must modify multiple tables.
- ID generation must fit hierarchy identity; some providers restrict IDENTITY for TABLE_PER_CLASS.
- Increasing subtype counts can make polymorphic queries more complex and costly.

Do not confuse TABLE_PER_CLASS with JOINED: JOINED stores shared fields **once in the parent table**; TABLE_PER_CLASS **repeats shared fields in each child table**.

### 3.4. Comparing the three strategies

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Shared root table | Yes, holds all subtypes | Yes, holds shared part | No physical root table required for abstract root |
| Shared columns | Once | Once | Repeated in concrete tables |
| Subtype-specific columns | In shared table | In subtype table | In concrete table |
| Polymorphic queries | Usually simple | Potentially many JOINs | Potentially UNION |
| FK pointing to generic Product | Easier | Easier | Harder |
| Subtype-specific constraints | Harder, usually conditional | Natural on child table | Natural on concrete table |
| Adding a subtype | Add columns/discriminator | Add subtype table | Add concrete table |
| Main trade-off | Wide table, nullable columns | JOINs and multi-table SQL | Duplicated structure, polymorphic queries |

You cannot pick a strategy merely by a rule like "JOINED is always cleaner" or "SINGLE_TABLE is always faster". You must consider data volume, primary query types, indexes, subtype counts, and the specific database.

## 4. Complete JPA inheritance example: PhysicalProduct and DigitalProduct

Suppose after analysis, the business confirms:

- Every Product is **strictly one kind**, physical or digital.
- That classification is stable and does not change arbitrarily after creation.
- Every Product has SKU, name, price.
- Physical products require weight.
- Digital products require resource download path.
- General screens frequently query Product regardless of kind.
- Distinct attributes differ enough to consider JOINED.

### 4.1. Root entity

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.math.BigDecimal;

@Entity
@Table(name = "product")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_generator"
    )
    @SequenceGenerator(
        name = "product_id_generator",
        sequenceName = "product_seq",
        allocationSize = 1
    )
    private Long id;

    @Version
    private long version;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @Column(name = "name", nullable = false, length = 200)
    private String name;

    @Column(name = "price", nullable = false, precision = 14, scale = 2)
    private BigDecimal price;

    protected Product() {
        // Constructor for JPA.
    }

    protected Product(String sku, String name, BigDecimal price) {
        if (sku == null || sku.isBlank()) {
            throw new IllegalArgumentException("SKU is required");
        }
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name is required");
        }
        if (price == null || price.signum() < 0) {
            throw new IllegalArgumentException("Invalid price");
        }

        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public abstract String fulfillmentDescription();
}
~~~

`Product` is an `@Entity` despite the `abstract` keyword. `@Id` sits at the root; all subtypes share this key model. `@Version` is JPA metadata for optimistic locking, while `price` is validated in the constructor as an example; real applications must protect invariants when modifying prices in other methods too.

`SEQUENCE` in the example fits sequence-capable DBs like PostgreSQL. When deploying on other DBs, select a compatible generator and migration.

### 4.2. Subclass PhysicalProduct

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "physical_product")
@PrimaryKeyJoinColumn(name = "product_id")
public class PhysicalProduct extends Product {

    @Column(name = "shipping_weight_grams", nullable = false)
    private long shippingWeightGrams;

    protected PhysicalProduct() {
    }

    public PhysicalProduct(
            String sku, String name, BigDecimal price,
            long shippingWeightGrams) {

        super(sku, name, price);

        if (shippingWeightGrams <= 0) {
            throw new IllegalArgumentException(
                "Shipping weight must be positive"
            );
        }

        this.shippingWeightGrams = shippingWeightGrams;
    }

    @Override
    public String fulfillmentDescription() {
        return "Physical shipment";
    }

    public long getShippingWeightGrams() {
        return shippingWeightGrams;
    }
}
~~~

### 4.3. Subclass DigitalProduct

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "digital_product")
@PrimaryKeyJoinColumn(name = "product_id")
public class DigitalProduct extends Product {

    @Column(name = "download_location", nullable = false, length = 500)
    private String downloadLocation;

    protected DigitalProduct() {
    }

    public DigitalProduct(
            String sku, String name, BigDecimal price,
            String downloadLocation) {

        super(sku, name, price);

        if (downloadLocation == null || downloadLocation.isBlank()) {
            throw new IllegalArgumentException(
                "Download location is required"
            );
        }

        this.downloadLocation = downloadLocation;
    }

    @Override
    public String fulfillmentDescription() {
        return "Digital download";
    }
}
~~~

Neither subclass needs a new `@Id`. `@PrimaryKeyJoinColumn(name = "product_id")` specifies the primary key column in the subtype table used to join to the root entity's key.

### 4.4. SQL and persistence

Illustrative schema:

~~~sql
CREATE SEQUENCE product_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    sku VARCHAR(40) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(14,2) NOT NULL
);

CREATE TABLE physical_product (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    shipping_weight_grams BIGINT NOT NULL
);

CREATE TABLE digital_product (
    product_id BIGINT PRIMARY KEY REFERENCES product(id),
    download_location VARCHAR(500) NOT NULL
);
~~~

Creating a subtype:

~~~java
PhysicalProduct keyboard = new PhysicalProduct(
    "KEYBOARD-01",
    "Mechanical Keyboard",
    new BigDecimal("1250000.00"),
    950
);

entityManager.persist(keyboard);
~~~

The provider writes shared data into `product` and specific data into `physical_product` within the transaction. You do not create a Product object and then add another PhysicalProduct object: a `PhysicalProduct` is already a Product in Java/JPA.

### 4.5. Polymorphic queries

~~~java
List<Product> products = entityManager.createQuery(
    "SELECT p FROM Product p ORDER BY p.name",
    Product.class
).getResultList();

for (Product product : products) {
    System.out.println(
        product.getName() + " - " +
        product.fulfillmentDescription()
    );
}
~~~

No `instanceof` is needed just to call behavior shared by all Products. JPQL can also filter by entity type:

~~~java
List<Product> physical = entityManager.createQuery(
    "SELECT p FROM Product p " +
    "WHERE TYPE(p) = PhysicalProduct",
    Product.class
).getResultList();
~~~

Or query the subtype directly:

~~~java
List<PhysicalProduct> heavyProducts =
    entityManager.createQuery(
        "SELECT p FROM PhysicalProduct p " +
        "WHERE p.shippingWeightGrams > :grams",
        PhysicalProduct.class
    )
    .setParameter("grams", 1000L)
    .getResultList();
~~~

Whether root queries need to JOIN subtype tables depends on the provider and mapping strategy. For large lists needing only name/price, use a projection/DTO instead of always loading full entities.

## 5. When requirements can combine: Composition fits better

Now consider a different requirement:

> A course can be sold as an ebook, a printed material package, or both. Distribution formats can be enabled and disabled independently.

If using mutually exclusive subclasses, you would have to invent `HybridProduct`. As other options are added—such as store pickup, renewal, subscription—the number of subtype combinations explodes:

~~~text
PhysicalProduct
DigitalProduct
HybridProduct
DigitalPickupProduct
PhysicalSubscriptionProduct
...
~~~

This is a sign the hierarchy is representing **multiple independent feature axes**. A single Product holding a collection of fulfillment options is usually clearer:

~~~text
Product
   |
   +-- FulfillmentOption(SHIPPING)
   +-- FulfillmentOption(DOWNLOAD)
   +-- FulfillmentOption(PICKUP)
~~~

Benefits:

- One Product can have multiple options concurrently.
- Disabling DOWNLOAD is a data update, not converting Product from one subclass to another.
- Metadata can be added per option: status, effective period, region, surcharge.
- Product's identity stays stable.

Composition does not mean "migrations are never needed"; if a new option introduces specialized data, the schema may still change. Still, the model avoids turning every feature combination into a Product subclass.

## 6. Composition with value objects: `@Embeddable`

A component holding only data and needing no identity can be embedded into an entity.

For example, a parcel has dimensions:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class Dimensions {

    @Column(name = "length_mm")
    private Integer lengthMm;

    @Column(name = "width_mm")
    private Integer widthMm;

    @Column(name = "height_mm")
    private Integer heightMm;

    protected Dimensions() {
    }

    public Dimensions(
            Integer lengthMm,
            Integer widthMm,
            Integer heightMm) {

        if (lengthMm == null || widthMm == null || heightMm == null
                || lengthMm <= 0 || widthMm <= 0 || heightMm <= 0) {
            throw new IllegalArgumentException(
                "All dimensions must be positive"
            );
        }

        this.lengthMm = lengthMm;
        this.widthMm = widthMm;
        this.heightMm = heightMm;
    }
}
~~~

Inside the entity:

~~~java
@Entity
@Table(name = "parcel")
public class Parcel {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    private Dimensions dimensions;

    protected Parcel() {
    }
}
~~~

The schema can contain:

~~~sql
CREATE TABLE parcel (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    length_mm INTEGER,
    width_mm INTEGER,
    height_mm INTEGER
);
~~~

`Dimensions` is not a separate entity, has no `@Id`, and is not queried as an entity root. It is a value belonging to Parcel. This is much more natural than `Parcel extends Dimensions`, because a parcel **has dimensions**, it **is not dimensions**.

### 6.1. Using the same embeddable multiple times

A parcel has dimensions before and after packing:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "lengthMm",
        column = @Column(name = "original_length_mm")
    ),
    @AttributeOverride(
        name = "widthMm",
        column = @Column(name = "original_width_mm")
    ),
    @AttributeOverride(
        name = "heightMm",
        column = @Column(name = "original_height_mm")
    )
})
private Dimensions originalDimensions;

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "lengthMm",
        column = @Column(name = "packed_length_mm")
    ),
    @AttributeOverride(
        name = "widthMm",
        column = @Column(name = "packed_width_mm")
    ),
    @AttributeOverride(
        name = "heightMm",
        column = @Column(name = "packed_height_mm")
    )
})
private Dimensions packedDimensions;
~~~

`@AttributeOverride` renames columns so the two embeddings do not write to the same columns. This is how composition reuses a value concept without class inheritance.

### 6.2. When is an embeddable not enough?

When the component needs to:

- Have its own identity to be referenced by other entities.
- Have independent access controls or lifecycle rules.
- Have multiple records over time.
- Be managed/updated independently.
- Reside in a separate table due to the relational model, not just field count.

In those cases, an associated entity can fit better than an embedded value object.

## 7. Composition via `@OneToOne`: An extension entity

Suppose physical specifications are a separate extension of Product:

~~~text
product                       physical_details
-----------------------       -------------------------------
id (PK)               <-----  product_id (PK and FK)
sku                             shipping_weight_grams
name                            package_description
~~~

If each Product has at most one PhysicalDetails, a one-to-one link can fit.

### 7.1. Parent entity

~~~java
@Entity
@Table(name = "product")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String sku;

    @OneToOne(
        mappedBy = "product",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    private PhysicalDetails physicalDetails;

    protected Product() {
    }

    public void addPhysicalDetails(long weightGrams) {
        if (physicalDetails != null) {
            throw new IllegalStateException(
                "Physical details already exist"
            );
        }
        physicalDetails = new PhysicalDetails(this, weightGrams);
    }
}
~~~

### 7.2. Extension entity using shared PK

~~~java
@Entity
@Table(name = "physical_details")
public class PhysicalDetails {

    @Id
    private Long id;

    @MapsId
    @OneToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Column(name = "shipping_weight_grams", nullable = false)
    private long shippingWeightGrams;

    protected PhysicalDetails() {
    }

    PhysicalDetails(Product product, long weightGrams) {
        if (product == null || weightGrams <= 0) {
            throw new IllegalArgumentException(
                "Invalid physical details"
            );
        }
        this.product = product;
        this.shippingWeightGrams = weightGrams;
    }
}
~~~

`@MapsId` lets the child entity take its ID from Product. The `physical_details.product_id` key is both PK and FK, yet **Product and PhysicalDetails are two entities**, unlike `Product` and `PhysicalProduct` in a JOINED hierarchy.

### 7.3. Differences from JOINED inheritance

| Criterion | `PhysicalProduct extends Product` + JOINED | `Product` with `PhysicalDetails` |
|---|---|---|
| Number of Java entities | One entity of subtype | Two distinct entities |
| Class relationship | *is-a* | *has-a* |
| PK/FK between the two tables | Part of inheritance strategy | Part of association |
| Can details be removed while Product keeps its type? | Not a normal subtype-change operation | Yes, via lifecycle/orphanRemoval |
| Shared Product query | Polymorphic entity hierarchy | Single Product entity with association |
| ID generator | On root entity | Product has ID; Details can `@MapsId` |
| Cascade between objects | No parent–subclass association | Can configure cascade/orphanRemoval |

**Similar schema does not mean identical domain model.** Both have a root table and a table holding PK/FK, yet inheritance is one entity with subtypes, whereas composition is linked entities.

### 7.4. What if the component needs no separate table?

Consider `@Embedded`. If you only want to split one entity across multiple physical tables without needing a component entity with its own lifecycle, consider `@SecondaryTable`. Creating two entities just to "split columns" can add unnecessary complexity.

## 8. Composition via `@OneToMany`: One product with multiple capabilities

For multiple fulfillment options, create a `FulfillmentOption` entity:

~~~java
public enum FulfillmentType {
    SHIPPING,
    DOWNLOAD,
    PICKUP
}
~~~

~~~java
@Entity
@Table(
    name = "fulfillment_option",
    uniqueConstraints = @UniqueConstraint(
        columnNames = {"product_id", "fulfillment_type"}
    )
)
public class FulfillmentOption {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "product_id", nullable = false)
    private Product product;

    @Enumerated(EnumType.STRING)
    @Column(
        name = "fulfillment_type",
        nullable = false,
        length = 20
    )
    private FulfillmentType type;

    @Column(nullable = false)
    private boolean active;

    protected FulfillmentOption() {
    }

    FulfillmentOption(Product product, FulfillmentType type) {
        if (product == null || type == null) {
            throw new IllegalArgumentException(
                "Product and type are required"
            );
        }
        this.product = product;
        this.type = type;
        this.active = true;
    }

    public FulfillmentType getType() {
        return type;
    }

    public void deactivate() {
        this.active = false;
    }
}
~~~

On the Product side:

~~~java
@OneToMany(
    mappedBy = "product",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private List<FulfillmentOption> fulfillmentOptions =
    new ArrayList<>();

public void addFulfillmentOption(FulfillmentType type) {
    boolean exists = fulfillmentOptions.stream()
        .anyMatch(option -> option.getType() == type);

    if (exists) {
        throw new IllegalStateException(
            "Fulfillment type already exists"
        );
    }

    fulfillmentOptions.add(new FulfillmentOption(this, type));
}
~~~

Advantages of this model:

- One Product can have multiple options concurrently.
- Disabling DOWNLOAD does not change Product's class.
- The rule "each Product has at most one option per type" is additionally protected by a UNIQUE constraint in the DB.
- If options gain distinct metadata over time, the dependent entity can be extended.

`CascadeType.ALL` and `orphanRemoval = true` are only illustrative choices when FulfillmentOption depends on Product's lifecycle. For shared entities, do not automatically cascade REMOVE. Do not interpret composition as always needing to cascade every operation.

## 9. `@MappedSuperclass`: Reusing fields does not mean classifying entities

A parent class intended only to share metadata and fields does not have to be an entity root.

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.Version;

import java.time.Instant;

@MappedSuperclass
public abstract class AuditedRecord {

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    @Version
    private long version;

    protected AuditedRecord() {
    }
}
~~~

Two completely different entities can inherit those fields:

~~~java
@Entity
@Table(name = "product")
public class Product extends AuditedRecord {

    @Id
    private Long id;
}
~~~

~~~java
@Entity
@Table(name = "warehouse")
public class Warehouse extends AuditedRecord {

    @Id
    private Long id;
}
~~~

Both Product and Warehouse have mappings for the audit columns in their own tables. However, `AuditedRecord` **is not an entity** and **does not have a separate table** just because it is annotated with `@MappedSuperclass`.

The following JPQL is invalid in that model:

~~~java
// AuditedRecord is @MappedSuperclass, not an entity root:
entityManager.createQuery(
    "SELECT x FROM AuditedRecord x", AuditedRecord.class
);
~~~

### 9.1. Entity superclass vs. mapped superclass

| Characteristic | `@Entity` root | `@MappedSuperclass` |
|---|---|---|
| Is itself a managed entity type | Yes | No |
| Can act as a JPQL entity root | Yes | No |
| Can have associations pointing to superclass | Yes, if association target is an entity | Not as an entity target |
| Subclasses inherit field mappings | Yes | Yes |
| Has entity inheritance strategy | Can use `@Inheritance` | Not an entity hierarchy root |
| Has its own table | Per inheritance strategy | No |
| Goal | Business classification/polymorphism | Reusing metadata and fields |

If two entities share only `createdAt` and `updatedAt`, creating a parent entity with polymorphic queries may lack domain meaning. `@MappedSuperclass` usually fits better.

However, a value object like `Address`, `Money`, or `Dimensions` should probably use `@Embeddable` rather than field inheritance, because "Product has dimensions" expresses domain meaning more clearly than "Product extends Dimensions".

## 10. Roles changing over time: Do not force them into entity subclasses

Requirement:

> A UserAccount can be both Buyer and Seller; later it can be granted or revoked Admin rights.

Initial subclass design:

~~~text
UserAccount
    +-- BuyerAccount
    +-- SellerAccount
    +-- AdminAccount
~~~

struggles to express an account holding multiple roles simultaneously, or roles changing while user identity stays unchanged.

Composition fits better:

~~~text
UserAccount 1 ----- N UserRole N ----- 1 Role
                            |
                            +-- grantedAt
                            +-- expiresAt
                            +-- grantedBy
~~~

Example link entity:

~~~java
@Entity
@Table(name = "user_role")
public class UserRole {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "user_id", nullable = false)
    private UserAccount user;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "role_id", nullable = false)
    private Role role;

    @Column(name = "granted_at", nullable = false)
    private Instant grantedAt;

    protected UserRole() {
    }
}
~~~

This is an association carrying metadata specific to the role grant. If no metadata or separate Role entity is needed, an enum set of roles can also suffice; the decision depends on the domain.

**Roles, workflow statuses, and toggleable features usually change during an entity's lifecycle.** Do not turn them into subclasses by default.

## 11. Differing only by a type value: Inheritance may not be needed yet

A notification system has three channels: EMAIL, SMS, PUSH. If all three share the same storage structure and have no specialized persistence behavior, an enum on the entity can suffice:

~~~java
public enum NotificationChannel {
    EMAIL,
    SMS,
    PUSH
}
~~~

~~~java
@Entity
@Table(name = "notification")
public class Notification {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "channel", nullable = false, length = 20)
    private NotificationChannel channel;

    @Column(name = "message", nullable = false, length = 500)
    private String message;

    protected Notification() {
    }
}
~~~

Do not immediately create `EmailNotification`, `SmsNotification`, and `PushNotification` just because there are multiple enum values. If in the future individual channels develop significantly different data/behavior, re-evaluate inheritance or composition at the right layer.

**Distinction:** an enum field `channel` is business data. `@DiscriminatorColumn` in inheritance is metadata used to determine the subtype when the provider loads an entity. The two mechanisms may look similar in a table, yet their ORM meanings differ.

## 12. Composition with Strategy Pattern when differences are behavioral

Not every behavioral difference is a persistent entity kind. For example, shipping fee policies change by campaign or carrier.

~~~java
public interface ShippingFeePolicy {

    BigDecimal calculateFee(
        BigDecimal orderValue,
        long weightGrams
    );
}
~~~

~~~java
public final class StandardShippingFeePolicy
        implements ShippingFeePolicy {

    @Override
    public BigDecimal calculateFee(
            BigDecimal orderValue, long weightGrams) {

        if (weightGrams <= 0) {
            throw new IllegalArgumentException(
                "Weight must be positive"
            );
        }

        return new BigDecimal("30000.00");
    }
}
~~~

~~~java
public final class FreeShippingPolicy
        implements ShippingFeePolicy {

    private final BigDecimal threshold;

    public FreeShippingPolicy(BigDecimal threshold) {
        this.threshold = threshold;
    }

    @Override
    public BigDecimal calculateFee(
            BigDecimal orderValue, long weightGrams) {

        return orderValue.compareTo(threshold) >= 0
            ? BigDecimal.ZERO
            : new BigDecimal("30000.00");
    }
}
~~~

The application can choose the right implementation via dependency injection, configuration, or a dedicated service. Product or Order entities do not need to switch subclasses when shipping policies change.

If policy config must be stored in the DB, identify which config data is an entity or value object; the object executing the algorithm does not have to be a JPA entity.

## 13. Lifecycle and identity: Fundamental differences between the two models

### 13.1. Inheritance: One entity, possibly multiple tables

With `PhysicalProduct extends Product` and JOINED:

- `PhysicalProduct` is one entity with one identity.
- Its data can span the `product` and `physical_product` tables.
- There is no JPA cascade between the two classes as if they were two associated entities.
- Root query `Product` can return `PhysicalProduct` instances.
- Changing the subtype of a managed entity cannot be handled like a simple setter.

If a PhysicalProduct must become a DigitalProduct in a frequent workflow, that is a signal to revisit the model. Changing discriminators or moving rows across tables via manual SQL can affect the persistence context, identity, constraints, and history.

### 13.2. Composition: Multiple related entities

With Product and PhysicalDetails:

- Product and PhysicalDetails are two entities, even if sharing a PK via `@MapsId`.
- Adding/removing a component changes a relationship and component lifecycle.
- Cascade, orphanRemoval, and fetch modes can be defined.
- Product keeps its Java class when adding physical details.
- Component metadata can be changed in appropriate transactions.

If a component is shared across multiple aggregates, re-examine ownership: deleting Product must not necessarily delete that shared entity.

### 13.3. Cascade cannot be inferred merely from "having a relationship"

For example:

~~~java
@OneToOne(
    mappedBy = "product",
    cascade = CascadeType.ALL,
    orphanRemoval = true
)
private PhysicalDetails physicalDetails;
~~~

Can be suitable when PhysicalDetails depends completely on Product.

However:

~~~java
@ManyToOne
private Supplier supplier;
~~~

should not default to `cascade = REMOVE` just because Product "has a Supplier". Supplier has an independent lifecycle and may be referenced by many Products.

## 14. Queries and performance when choosing inheritance or composition

### 14.1. Polymorphic queries

~~~java
List<Product> products = entityManager.createQuery(
    "SELECT p FROM Product p",
    Product.class
).getResultList();
~~~

Depending on strategy, the provider may:

- Read one table with a discriminator (`SINGLE_TABLE`).
- JOIN root table and subtype tables (`JOINED`).
- UNION multiple tables (`TABLE_PER_CLASS`).

If a report only needs SKU and price, loading full subtype entities can incur unnecessary cost. Use DTO projections, subtype-specific queries, or queries tailored to the screen.

### 14.2. Composition and lazy loading

A Product has a `fulfillmentOptions` collection:

~~~java
@OneToMany(mappedBy = "product", fetch = FetchType.LAZY)
private List<FulfillmentOption> fulfillmentOptions;
~~~

In many cases, querying Product does not need to load all options immediately. Yet iterating over hundreds of Products and accessing options on each can cause N+1 queries.

When a screen needs options too:

~~~java
List<Product> products = entityManager.createQuery(
    "SELECT DISTINCT p " +
    "FROM Product p LEFT JOIN FETCH p.fulfillmentOptions",
    Product.class
).getResultList();
~~~

Collection fetch joins can multiply SQL rows and are unsuitable for directly paginating a large Product set. Two-step queries or use-case-specific projections are needed. Do not set every association to EAGER just to avoid one N+1, as that pulls unneeded data in other use cases.

### 14.3. DTOs for APIs

A product API can return:

~~~java
public record ProductSummaryDto(
    Long id,
    String sku,
    String name,
    BigDecimal price,
    List<String> supportedFulfillmentTypes
) {}
~~~

API contracts do not need to expose the JPA hierarchy or entire association graph. This reduces risks of JSON loops, lazy loading outside transactions, and oversized payloads.

## 15. DB constraints must accompany the model

### 15.1. SINGLE_TABLE and subtype-specific NOT NULL

`PhysicalProduct.shippingWeightGrams` is required yet `DigitalProduct` has no such value. If all subtypes share one table, you cannot place table-wide `NOT NULL` on a column meaningful to only one subtype.

Use domain validation and discriminator-conditional constraints. If strict schema-level `NOT NULL` on subtype columns is required, JOINED can be more convenient.

### 15.2. JOINED and parent–child integrity

FK from `physical_product.product_id` to `product.id` prevents subtype rows from referencing a non-existent root. Yet child→parent FKs alone do not guarantee every root row has strictly one subtype row across all SQL write paths. The provider manages the hierarchy when using JPA; if the database is written to directly by other systems, consider additional constraints and write permissions.

### 15.3. TABLE_PER_CLASS and hierarchy-wide identity

Lacking a shared root table complicates referencing any Product. Separate ID generation may need coordination to avoid identity-semantics collisions in polymorphic queries depending on provider. Do not assume separate identity generators per table always fit.

### 15.4. Composition and FK/UNIQUE

A one-to-one using a separate FK needs UNIQUE to enforce at most one component per parent. A one-to-many needs a FK. If each Product has at most one FulfillmentOption of each type:

~~~sql
UNIQUE (product_id, fulfillment_type)
~~~

is the constraint protecting the invariant when concurrent requests run. A `Set` in Java or checking a list before adding does not replace database constraints.

## 16. Schema evolution and migrations

The inheritance vs. composition decision is usually hard to reverse once data has been persisted long-term.

### 16.1. Adding a subtype in SINGLE_TABLE

You may have to:

1. Add a discriminator value.
2. Add columns dedicated to the new subtype.
3. Update conditional constraints.
4. Update queries/DTOs and business logic.
5. Check older app code if deployment spans multiple steps.

### 16.2. Adding a subtype in JOINED

Usually requires creating a new subtype table with PK/FK to the root, then adding the subtype to the persistence unit. Superclass queries and reports need to recognize the new type. Polymorphic SQL SELECTs can become more complex.

### 16.3. Adding a subtype in TABLE_PER_CLASS

Requires adding a new concrete table and checking effects on aggregate/UNION queries, ID assignment, global uniqueness constraints, and referencing foreign keys.

### 16.4. Switching from inheritance to composition

You cannot simply delete `extends`, add `@OneToOne`, and assume data moves automatically. A plan is needed:

- Inventory PKs, FKs, discriminators, and subtype tables.
- Design new component/association tables.
- Backfill existing data.
- Update Java mappings, repositories, JPQL queries, and DTOs.
- Handle optimistic locking, auditing, and history.
- Check compatibility while multiple application versions run concurrently.
- Execute controlled migrations with rollback plans on failure.

### 16.5. Composition also has change costs

If FulfillmentOption adds a type needing dozens of specialized fields, you may need to add detail entities or separate mappings. Composition does not guarantee eliminating all migrations, yet avoids creating subclasses for every feature combination.

## 17. Signs a hierarchy is problematic

### 17.1. Having to throw exceptions in a subtype for superclass behavior

~~~java
public abstract class Product {
    public abstract void shipPhysicalPackage();
}

public class DigitalProduct extends Product {
    @Override
    public void shipPhysicalPackage() {
        throw new UnsupportedOperationException(
            "Digital product cannot be shipped physically"
        );
    }
}
~~~

If not every Product can be shipped physically, the superclass contract may be wrong. Separate a `Shippable` capability or use composition with FulfillmentOption.

### 17.2. Class names formed by combining multiple flags

~~~text
PremiumPhysicalDiscountedProduct
PremiumDigitalDiscountedProduct
RegularPhysicalDiscountedProduct
RegularDigitalFullPriceProduct
~~~

Premium, physical/digital, and discount are potentially independent classification axes. Combining them into classes leads to subtype explosion. Some axes should become properties/components/strategies.

### 17.3. Repeating `instanceof` checks in every service

~~~java
if (product instanceof PhysicalProduct physical) {
    // ...
} else if (product instanceof DigitalProduct digital) {
    // ...
}
~~~

Some subtype checks are normal. Yet if every service repeats the same cast chain, examine whether suitable polymorphic behavior, a strategy, or moving the trait to an association makes sense.

Do not stuff API calls, email sending, or payment connections into entities just to eliminate `instanceof`; boundaries between domain and infrastructure must stay clear.

### 17.4. A status field expressed as subclasses

For instance, an order transitions from DRAFT to CONFIRMED to SHIPPED. Using subclasses `DraftOrder`, `ConfirmedOrder`, and `ShippedOrder` turns state transitions into trying to change the runtime class of a managed entity. An `Order` with an enum status and state transition rules is usually far more natural.

## 18. Combining both inheritance and composition in one system

The two approaches are not mutually exclusive.

~~~text
                      InsurancePolicy
                         /       \
                        /         \
                  LifePolicy    VehiclePolicy
                      |              |
                      | has-many     | has-many
                      v              v
                 Beneficiary     CoveredVehicle
~~~

If LifePolicy and VehiclePolicy genuinely have stable differences in nature, contracts, and constraints, entity inheritance can make sense. Each subtype then uses composition for distinct components with their own lifecycles, data, or mutability.

The goal is using **inheritance for genuine business type axes**, and **composition for constituent parts or combinable capabilities**.

## 19. Practical decision workflow

### Step 1: Write business sentences without annotations

For example: "An order has a shipping method that can change before confirmation." Do not jump straight to `ExpressOrder extends Order`.

### Step 2: Check *is-a* and substitutability

Are child types genuinely variants of the parent entity with a shared contract? Can a subtype substitute the superclass in shared business operations?

### Step 3: Check combinable and mutable traits

If an object can hold multiple capabilities concurrently or change kind over time, composition or state usually fits better than subclasses.

### Step 4: Check whether components need their own identity

- No ID needed: `@Embeddable`.
- Dependent 1:1 entity needed: `@OneToOne`, possibly `@MapsId`.
- Multiple child entities needed: `@OneToMany`.
- Reference to independent entity needed: `@ManyToOne`.
- Only reusing shared fields: `@MappedSuperclass`.

### Step 5: If using inheritance, pick strategy via schema/queries

- `SINGLE_TABLE`: fewer JOINs, yet many subtype-dependent columns can be NULL.
- `JOINED`: subtype data in child tables, easy subtype constraints, JOIN cost.
- `TABLE_PER_CLASS`: independent concrete tables, potential polymorphic query costs.

### Step 6: Design constraints in the database

Sketch needed PK, FK, UNIQUE, NOT NULL, and CHECKs. Do not rely solely on Java setters or annotations to protect invariants under concurrency.

### Step 7: Determine cascade, orphanRemoval, and transactions

Do components exist independently? Should deleting parent delete child? Which entity owns the FK? In which transaction must updates occur?

### Step 8: Identify read use cases

Subtype reads, shared reads, pagination, filtering by subtype fields, or accessing many components? Measure actual SQL/provider behavior rather than guessing from Java diagrams.

### Step 9: Evaluate cost of change

Will types, capabilities, roles, states, or cross-system migrations happen often? The more frequently the model evolves, the more valuable data-driven/composition flexibility becomes.

## 20. Applied exercises

### Exercise 1. User with multiple roles

Requirement: an account is both Seller and Buyer, and Admin rights can be granted/revoked.

**Question:** Should you create `SellerUser extends UserAccount`, `BuyerUser extends UserAccount`, and `AdminUser extends UserAccount`?

**Suggested answer:** Composition with role/`RoleAssignment` usually fits better, since roles can coexist and change while account identity remains unchanged.

### Exercise 2. Parcel dimensions

Requirement: Parcel has length, width, height; the dimensions do not need independent querying.

**Question:** `Parcel extends Dimensions` or `Parcel has-a Dimensions`?

**Suggested answer:** `@Embeddable Dimensions` with `@Embedded` on Parcel. A Parcel **has dimensions**, it **is not dimensions**.

### Exercise 3. Choosing `SINGLE_TABLE` or `JOINED`

Two subtypes each have 30 required distinct fields and only 5 shared fields. The system has both subtype-specific queries and shared reports.

**Suggested answer:** JOINED is worth considering due to numerous distinct fields and subtype constraints. SINGLE_TABLE may require many nullable columns and CHECKs. Final decision depends on query profile, data volume, and JOIN cost.

### Exercise 4. Product with multiple distribution formats

One Product has both ebook and print editions. Administrators can disable one format.

**Suggested answer:** Composition with FulfillmentOption is usually more natural than creating `HybridProduct`. Adding/removing options does not change Product's subtype.

### Exercise 5. Can a mapped superclass be queried?

~~~java
@MappedSuperclass
abstract class AuditedRecord {
    Instant createdAt;
}

@Entity
class Product extends AuditedRecord {
    @Id Long id;
}
~~~

**Question:** Is JPQL `SELECT x FROM AuditedRecord x` valid?

**Answer:** No in this model, because AuditedRecord is not an entity. Product still inherits field mappings from AuditedRecord.

### Exercise 6. JOINED and shared-PK One-to-One

A DB has `product(id)` and `physical_details(product_id PRIMARY KEY REFERENCES product(id))`.

**Question:** Looking only at the schema, can you assert this is JOINED inheritance?

**Answer:** No. A similar schema can be used for a JOINED subtype or a component entity via `@OneToOne`/`@MapsId`. Meanings differ: **one entity with subtypes** vs. **two linked entities**.

### Exercise 7. Changing order status

Order progresses DRAFT → PAID → SHIPPED. Should you create three entity subtypes and "convert" from one subclass to another?

**Suggested answer:** Usually no. These are lifecycle status changes of the same Order. A status field and transition rules fit better; changing a managed entity's subtype is not a normal setter.

### Exercise 8. NOT NULL columns in SINGLE_TABLE

The Product table has `shipping_weight_grams` for PHYSICAL and `download_location` for DIGITAL.

**Question:** Should both be set to NOT NULL across the entire table?

**Answer:** No, because a single row normally uses only one group of fields. Discriminator-conditional validation/constraints are needed, or consider JOINED for separate constraints on subtype tables.

## 21. Guiding principles to remember

~~~text
Business requirement
        |
        v
Is it genuinely a stable "is-a" relationship?
        |
        +-- Yes --> Polymorphic queries & handling needed?
        |             |
        |             +-- Yes --> @Entity inheritance
        |             |            |
        |             |            +-- SINGLE_TABLE
        |             |            +-- JOINED
        |             |            +-- TABLE_PER_CLASS
        |             |
        |             +-- No  --> Revisit inheritance purpose:
        |                          may just be sharing mappings
        |
        +-- No  --> Is it a component/capability?
                        |
                        +-- Value object --> @Embeddable
                        +-- 1:1 entity   --> @OneToOne
                        +-- Multiple parts --> @OneToMany
                        +-- Swappable behavior --> Strategy/service
                        +-- Merely status --> Enum/field

Only want to share field mappings without a business parent entity?
        --> @MappedSuperclass.
~~~

Key principles:

1. **Inheritance expresses *is-a***, while **composition expresses *has-a* or *uses-a***. Neither should substitute the other just for code reuse.
2. **Subtypes should represent stable kinds with a shared contract**, not temporary statuses or combinable sets of roles.
3. **JPA entity inheritance** uses `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS`; every strategy impacts tables, constraints, and SQL.
4. **`@MappedSuperclass` reuses field mappings yet creates no entity root** for polymorphic queries.
5. **`@Embeddable` fits value objects**, while `@OneToOne`/`@OneToMany` fit component entities with managed identities/lifecycles.
6. **JOINED differs from shared-PK One-to-One:** both have PK/FK between tables, yet one is a single entity with subtypes while the other is two linked entities.
7. **Cascade, orphanRemoval, fetching, and transactions must match real lifecycles**, not be inferred merely from Java syntax.
8. **Do not forget DB constraints and migrations.** A valid annotation does not guarantee data written by other systems obeys invariants.
9. **Inheritance and composition can be combined**, using inheritance for true classification axes and composition for addable/removable data or capabilities.
10. **Inspect queries and change costs** before locking in a model for long-lived data.

A good JPA model is not the one with the most subclasses or the fewest tables, but the one that preserves domain meaning, protects data integrity, and lets the system evolve without constantly having to "change the type" of already persisted entities.
