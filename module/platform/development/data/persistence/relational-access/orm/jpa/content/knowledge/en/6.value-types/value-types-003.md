# Embedding the Same Type Multiple Times and Using AttributeOverride in JPA

In **Jakarta Persistence (JPA)**, not every data type stored in the database needs its own table and identifier. Many values belonging to an entity—such as addresses, date ranges, dimensions, or monetary amounts—can be encapsulated as **value types** with `@Embeddable` and embedded into an entity with `@Embedded`.

A common issue arises when an entity has **two or more attributes of the same embeddable type**, such as an order having both a **billing address** and a **shipping address**. Both Java attributes use `Address`, yet their data must reside in **different columns** within the same table. `@AttributeOverride` and `@AttributeOverrides` allow specifying separate column mappings for each embedding site.

This lesson focuses on how a value type can be reused, how to map repeated attributes without column collisions, and what to watch out for when querying, updating, or changing database structure.

## 1. Why Embed the Same Type Multiple Times?

Suppose an e-commerce system has a `purchase_orders` table, and each order must store two addresses:

- **Billing address:** the address used on the invoice.
- **Shipping address:** the destination address for delivery.

Both addresses consist of street, city, postal code, and country code. Writing flat attributes directly in the entity leads to code duplication:

~~~java
// Non-embeddable form, shown only to illustrate duplication.
private String billingStreet;
private String billingCity;
private String billingPostalCode;
private String billingCountryCode;

private String shippingStreet;
private String shippingCity;
private String shippingPostalCode;
private String shippingCountryCode;
~~~

Each address is a **domain-meaningful group of values**, so it can be unified into an `Address` type:

~~~text
                          PurchaseOrder
                         /             \
                        /               \
               billingAddress        shippingAddress
                   Address               Address
                   - street              - street
                   - city                - city
                   - postalCode          - postalCode
                   - countryCode         - countryCode
                        \               /
                         \             /
                  purchase_orders (one table)
                  billing_* and shipping_* columns
~~~

The entity holds two distinct `Address` objects, yet both map to column groups in **the same row** of `purchase_orders`.

This is **value-type composition**:

- `PurchaseOrder` is an entity, with `@Id` and a persistence lifecycle.
- `Address` is an embeddable, with no independent entity identity.
- An `Address` instance derives its meaning from the entity and field holding it.
- No `address` table or `address_id` foreign key is created solely because of `@Embedded`.

## 2. Defining a Value Type with @Embeddable

Create the `Address` class:

~~~java
package com.example.shop.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class Address {

    @Column(name = "street", length = 160, nullable = false)
    private String street;

    @Column(name = "city", length = 100, nullable = false)
    private String city;

    @Column(name = "postal_code", length = 20, nullable = false)
    private String postalCode;

    @Column(name = "country_code", length = 2, nullable = false)
    private String countryCode;

    protected Address() {
        // No-arg constructor for JPA.
    }

    public Address(
            String street,
            String city,
            String postalCode,
            String countryCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
        this.countryCode = countryCode;
    }

    public String getStreet() {
        return street;
    }

    public String getCity() {
        return city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public String getCountryCode() {
        return countryCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof Address that)) {
            return false;
        }
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(postalCode, that.postalCode)
            && Objects.equals(countryCode, that.countryCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode, countryCode);
    }
}
~~~

Details to understand:

| Declaration | Purpose |
| --- | --- |
| `@Embeddable` | Declares a Java type to be embedded as a value component of another entity/embeddable |
| `@Column` | Declares default column mappings for attributes of the value type |
| No-arg constructor | Allows the JPA provider to instantiate objects when reading data |
| No `@Id` | `Address` has no separate entity identity in this model |
| Field-based `equals()` and `hashCode()` | Expresses **value equality**: two addresses with the same values are equal |

The code above uses **field access**, because mapping annotations are placed on fields. JPA accesses these fields when materializing and tracking values. Externally, the API exposes only getters and a constructor; when modifying an address, the application can construct a new `Address` and replace the entire value object.

Note: the sample class does not mark stored fields as `final` in order to stay broadly compatible and portable across JPA providers. "Value object" here refers to its **domain role**; not every embeddable has to be a Java record or strictly immutable at the implementation layer.

## 3. Why Declaring Two @Embedded Fields Is Not Enough

Suppose the entity initially looks like:

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    private Long id;

    @Embedded
    private Address billingAddress;

    @Embedded
    private Address shippingAddress;
}
~~~

At the Java level, `billingAddress` and `shippingAddress` are completely separate fields. However, per `Address`'s mapping, each instance has attributes `street`, `city`, `postalCode`, and `countryCode` with default column names:

~~~text
Address:
    street       -> street
    city         -> city
    postalCode   -> postal_code
    countryCode  -> country_code
~~~

If both embedding sites use those same column names, the provider can encounter **duplicate column mappings** in the same table:

~~~text
billingAddress.street  ----\
                            >---- column street     (duplicate)
shippingAddress.street ----/

billingAddress.city    ----\
                            >---- column city       (duplicate)
shippingAddress.city   ----/
~~~

Some ORMs have default naming strategies that prepend component paths to reduce collisions, but you should not let mapping results implicitly depend on provider-specific naming strategies. For portable JPA and explicit schemas, **declare distinct column names using `@AttributeOverride`** at each embedding site.

## 4. Using @AttributeOverrides for Each Embedding Site

Complete declaration of `PurchaseOrder`:

~~~java
package com.example.shop.domain;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "billing_street",
                length = 160,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "billing_city",
                length = 100,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(
                name = "billing_postal_code",
                length = 20,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(
                name = "billing_country_code",
                length = 2,
                nullable = false
            )
        )
    })
    private Address billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "shipping_street",
                length = 160,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "shipping_city",
                length = 100,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(
                name = "shipping_postal_code",
                length = 20,
                nullable = false
            )
        ),
        @AttributeOverride(
            name = "countryCode",
            column = @Column(
                name = "shipping_country_code",
                length = 2,
                nullable = false
            )
        )
    })
    private Address shippingAddress;

    protected PurchaseOrder() {
    }

    public PurchaseOrder(
            Address billingAddress,
            Address shippingAddress) {
        this.billingAddress = billingAddress;
        this.shippingAddress = shippingAddress;
    }

    public Long getId() {
        return id;
    }

    public Address getBillingAddress() {
        return billingAddress;
    }

    public Address getShippingAddress() {
        return shippingAddress;
    }

    public void changeShippingAddress(Address newAddress) {
        this.shippingAddress = newAddress;
    }
}
~~~

Now the same `Address` type is **embedded twice**, while each embedding maps to its own columns:

| Attribute in `Address` | `billingAddress` site | `shippingAddress` site |
| --- | --- | --- |
| `street` | `billing_street` | `shipping_street` |
| `city` | `billing_city` | `shipping_city` |
| `postalCode` | `billing_postal_code` | `shipping_postal_code` |
| `countryCode` | `billing_country_code` | `shipping_country_code` |

Syntax notes:

- `@Embedded` marks the site embedding a value type into the entity.
- `@AttributeOverride(name = "street", ...)` selects the **Java attribute named `street`** inside `Address`.
- `column = @Column(name = "billing_street", ...)` specifies the dedicated physical column at this embedding site.
- `@AttributeOverrides({ ... })` groups multiple `@AttributeOverride` annotations.
- The two override blocks are independent because they are placed on **two different embedded fields**.

**The value in `name` is the Java attribute name, not the SQL column name.** In this example, you must write `name = "postalCode"`, not `name = "postal_code"`. The SQL column name belongs in `@Column(name = "...")`.

### 4.1. No Need to Redeclare the Address Class

There is only **one** `Address` definition. There is no need to create `BillingAddress` and `ShippingAddress` classes if they share the same structure and value rules. Differences in **storage location** are expressed via metadata on the containing entity.

When should you split into two classes? When billing address and shipping address truly have **different business rules**, attributes, or behaviors rather than merely differing column prefixes. In that case, splitting types can express the domain model more clearly. `@AttributeOverride` solves column mapping, not hiding significant domain differences.

### 4.2. Only Writing the Needed Overrides?

Syntactically, `@AttributeOverride` can be applied to just one or a few attributes; attributes not overridden keep the mappings declared inside the embeddable or default mappings.

However, if embedding an embeddable **twice** into **the same table**, each group of attributes must map to non-conflicting columns. Therefore, in this example we override **all four attributes at both sites** so the outcome is transparent and independent of implicit ORM naming rules.

## 5. Corresponding Relational Schema

With PostgreSQL, the corresponding table can be prepared as follows:

~~~sql
CREATE TABLE purchase_orders (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,

    billing_street VARCHAR(160) NOT NULL,
    billing_city VARCHAR(100) NOT NULL,
    billing_postal_code VARCHAR(20) NOT NULL,
    billing_country_code VARCHAR(2) NOT NULL,

    shipping_street VARCHAR(160) NOT NULL,
    shipping_city VARCHAR(100) NOT NULL,
    shipping_postal_code VARCHAR(20) NOT NULL,
    shipping_country_code VARCHAR(2) NOT NULL
);
~~~

A specific row can be read as two groups:

~~~text
purchase_orders
+----+----------------------+--------------+---------------------+
| id | billing_city         | shipping_city| ...                 |
+----+----------------------+--------------+---------------------+
|  1 | Ho Chi Minh City     | Da Nang      | remaining columns   |
+----+----------------------+--------------+---------------------+
             |                     |
             v                     v
      billingAddress          shippingAddress
      Address(...)            Address(...)
~~~

Here:

1. **One `purchase_orders` row** corresponds to one `PurchaseOrder` with an ID.
2. Each column group is used to construct an **`Address` value**.
3. No primary key exists for each individual address.
4. No separate table or foreign key from the order to an address table is needed.

When using migrations, renaming a column in an annotation does not automatically alter a deployed database. If the table previously used different names, you must update the migration/schema accordingly. `@AttributeOverride` only changes how **the ORM reads and writes a column**; it is not a data-migration command.

## 6. Persisting and Reading an Entity with Two Embedded Values

The following code illustrates a Java SE application with a `RESOURCE_LOCAL` persistence unit; it assumes the JPA provider, DataSource/JDBC, and schema are properly configured:

~~~java
Address billing = new Address(
    "12 Nguyen Trai",
    "Ho Chi Minh City",
    "700000",
    "VN"
);

Address shipping = new Address(
    "45 Hai Ba Trung",
    "Da Nang",
    "550000",
    "VN"
);

EntityManager em = emf.createEntityManager();
try {
    em.getTransaction().begin();

    PurchaseOrder order = new PurchaseOrder(billing, shipping);
    em.persist(order);

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

The provider uses the `@AttributeOverride` metadata to generate an insert statement targeting the right columns. Illustrative SQL (actual column order is determined by the provider):

~~~sql
INSERT INTO purchase_orders (
    billing_street,
    billing_city,
    billing_postal_code,
    billing_country_code,
    shipping_street,
    shipping_city,
    shipping_postal_code,
    shipping_country_code
) VALUES (
    '12 Nguyen Trai',
    'Ho Chi Minh City',
    '700000',
    'VN',
    '45 Hai Ba Trung',
    'Da Nang',
    '550000',
    'VN'
);
~~~

With `GenerationType.IDENTITY`, the primary key may be generated at INSERT time as required by the database. Exact SQL execution timing does not necessarily match the exact `em.persist()` call across all providers.

When reading it back:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 1L);

if (order != null) {
    String billingCity = order.getBillingAddress().getCity();
    String shippingCity = order.getShippingAddress().getCity();

    System.out.println(billingCity);
    System.out.println(shippingCity);
}
~~~

The two `city` values come from **two different columns**, even though both getters belong to the `Address` class.

### 6.1. Updating Only One Embedded Value

Inside an active transaction:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, 1L);

Address replacement = new Address(
    "99 Bach Dang",
    "Da Nang",
    "550000",
    "VN"
);

order.changeShippingAddress(replacement);

// On flush/commit, the provider synchronizes necessary changes
// for the shipping_* group in the same purchase_orders row.
~~~

Calling `changeShippingAddress` replaces a value type on a managed entity. There is no need to call `em.persist(replacement)` because `Address` is **an embeddable, not an entity**.

In this model, an address is not managed as an independent entity. If you want a shared address repository where updating one address affects multiple referencing objects, or you need to query/identify individual addresses separately, consider an **`Address` entity with `@ManyToOne` or `@OneToMany`** instead of an embeddable.

## 7. Querying Using Java Attribute Paths

JPA Query Language (JPQL) works with **entity names and Java attribute names**, not directly with the physical column names declared by `@AttributeOverride`.

For example, finding orders whose shipping address is in Da Nang:

~~~java
List<PurchaseOrder> orders = em.createQuery(
    """
    SELECT o
    FROM PurchaseOrder o
    WHERE o.shippingAddress.city = :city
    ORDER BY o.id
    """,
    PurchaseOrder.class
).setParameter("city", "Da Nang")
 .getResultList();
~~~

The expression `o.shippingAddress.city` is mapped by the provider to the `shipping_city` column. Similarly, `o.billingAddress.city` corresponds to `billing_city`:

~~~jpql
SELECT o
FROM PurchaseOrder o
WHERE o.billingAddress.countryCode = :country
  AND o.shippingAddress.countryCode = :country
~~~

The path `billingAddress.countryCode` is resolved via **property names in the object model**, even though SQL may use the name `billing_country_code`.

The Criteria API also traverses attributes by path:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> query =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> root = query.from(PurchaseOrder.class);

query.select(root)
     .where(cb.equal(
         root.get("shippingAddress").get("city"),
         "Da Nang"
     ));

List<PurchaseOrder> orders =
    em.createQuery(query).getResultList();
~~~

If the JPA static metamodel is generated, metamodel attributes can be used instead of strings for compile-time type safety. Whether written in JPQL or Criteria, the actual SQL is built by the provider from the mapping metadata.

## 8. Nested Embedding: Using Dot-Separated Paths

`@AttributeOverride` applies not only to direct attributes. If an embeddable contains **another embeddable**, you can override nested attributes using **dot-separated attribute paths**.

Standalone variant example of `Address` adding coordinates:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class GeoPoint {
    @Column(precision = 10, scale = 7)
    private java.math.BigDecimal latitude;

    @Column(precision = 10, scale = 7)
    private java.math.BigDecimal longitude;

    protected GeoPoint() {
    }

    public GeoPoint(
            java.math.BigDecimal latitude,
            java.math.BigDecimal longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}
~~~

Suppose `Address` additionally declares:

~~~java
@Embedded
private GeoPoint location;
~~~

Then, on the entity field holding `billingAddress`, two more overrides can be added into the same `@AttributeOverrides` block:

~~~java
@AttributeOverride(
    name = "location.latitude",
    column = @Column(
        name = "billing_latitude",
        precision = 10,
        scale = 7
    )
),
@AttributeOverride(
    name = "location.longitude",
    column = @Column(
        name = "billing_longitude",
        precision = 10,
        scale = 7
    )
)
~~~

On `shippingAddress`, use the exact same Java path with different column names:

~~~java
@AttributeOverride(
    name = "location.latitude",
    column = @Column(
        name = "shipping_latitude",
        precision = 10,
        scale = 7
    )
),
@AttributeOverride(
    name = "location.longitude",
    column = @Column(
        name = "shipping_longitude",
        precision = 10,
        scale = 7
    )
)
~~~

The snippets above are **additions to the earlier example**, not a complete standalone replacement for the `Address` class in section 2. If adding `location` to a real model, you must also add `@Embedded`, appropriate constructors/getters, and the coordinate columns in the schema.

The path is interpreted as follows:

~~~text
billingAddress              (property of PurchaseOrder)
  -> location               (@Embedded property of Address)
      -> latitude           (property of GeoPoint)

@AttributeOverride(name = "location.latitude", ...)
                              |
                              v
                     billing_latitude
~~~

When `@AttributeOverride` is placed **directly on the `billingAddress` attribute**, the path starts **inside the `Address` type**, hence `"location.latitude"`. If the override is placed at the **entity class** level, the path must include the entity's embedded attribute name, e.g., `"billingAddress.location.latitude"`.

Key point: dots separate **nested Java attribute names**, not SQL schemas/tables.

## 9. Placing Overrides on the Attribute or on the Class?

Usually, placing overrides directly on the **`@Embedded` attribute** is clearer because each mapping group sits right next to where it is used. JPA also supports declaring overrides at the entity class level using full paths.

Short example:

~~~java
@Entity
@Table(name = "customer_profiles")
@AttributeOverrides({
    @AttributeOverride(
        name = "homeAddress.city",
        column = @Column(name = "home_city")
    ),
    @AttributeOverride(
        name = "workAddress.city",
        column = @Column(name = "work_city")
    )
})
public class CustomerProfile {

    @Id
    private Long id;

    @Embedded
    private Address homeAddress;

    @Embedded
    private Address workAddress;

    // Remaining attributes must also be mapped appropriately.
}
~~~

This example only demonstrates **class-level path syntax**; if reusing the `Address` class from section 2 twice, the remaining attributes must also be overridden to avoid column collisions. Do not treat this as a complete mapping for the `customer_profiles` table.

Comparison:

| Declaration Location | `name` Value | Interpretation |
| --- | --- | --- |
| On `billingAddress` field | `"city"` | `city` attribute inside `Address` |
| On `PurchaseOrder` class | `"billingAddress.city"` | From entity through `billingAddress` field to `city` |
| On `billingAddress` field with nested embeddable | `"location.latitude"` | From `Address` through `location` to `latitude` |
| On `PurchaseOrder` class with nested embeddable | `"billingAddress.location.latitude"` | Full path starting from the entity |

Avoid declaring conflicting overrides for the same mapping at different locations; pick one consistent style per entity.

## 10. @AttributeOverride Does Not Replace @AssociationOverride

`@AttributeOverride` is used to change the **column mapping of basic attributes** or basic attributes nested inside embedded values. If an embeddable contains an **association to another entity** via `@ManyToOne` or `@OneToOne`, changing its join column requires **`@AssociationOverride`**.

Separate example:

~~~java
@Embeddable
public class ContactLocation {
    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_id")
    private Country country;

    protected ContactLocation() {
    }
}
~~~

If an entity embeds `ContactLocation` at two sites and each needs its own foreign key:

~~~java
@Embedded
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "billing_country_id")
)
private ContactLocation billingLocation;

@Embedded
@AssociationOverride(
    name = "country",
    joinColumns = @JoinColumn(name = "shipping_country_id")
)
private ContactLocation shippingLocation;
~~~

In this case, `Country` is an entity with an identifier, while `ContactLocation` is an embeddable. `billing_country_id` and `shipping_country_id` are the **foreign-key columns** used by the entity association.

| Need | Appropriate Annotation |
| --- | --- |
| Rename `Address.city` column | `@AttributeOverride` + `@Column` |
| Rename nested `Address.location.latitude` column | `@AttributeOverride` with dot-path `name` |
| Change join column for `ContactLocation.country` | `@AssociationOverride` + `@JoinColumn` |
| Rename table for `Country` entity | See entity's `@Table` mapping, not `@AttributeOverride` |

## 11. Precedence Between Default Mapping and Overrides

Suppose `Address` has:

~~~java
@Column(name = "postal_code", length = 20, nullable = false)
private String postalCode;
~~~

At the embedding site:

~~~java
@AttributeOverride(
    name = "postalCode",
    column = @Column(
        name = "shipping_zip",
        length = 16,
        nullable = false
    )
)
~~~

The mapping applied to this field at `shippingAddress` uses column name `shipping_zip` and the parameters declared in the new `@Column`. Another embedding site that does not override `postalCode` will continue using the mapping from `Address` (or the provider's default mechanism if no column annotation is present).

**Do not assume only the `name` attribute of `@Column` is changed while all other options are automatically inherited as expected.** When overriding a column, explicitly specify schema-critical attributes such as `nullable`, `length`, `precision`, `scale`, and insertable/updatable flags if the model requires them.

This matters when the same embeddable type is used across different tables or contexts, where each site has distinct column lengths or constraints. When domain meanings diverge too far, consider splitting into separate value object types.

## 12. Null, Validation, and Replacing Embedded Values

### 12.1. Can an Embedded Object Be Null?

`@Embedded` itself does not declare an `optional` attribute equivalent to `@ManyToOne(optional = ...)`. If an address is required, enforce invariants at the domain layer, apply appropriate validation, and set column constraints where needed.

For example:

~~~java
@Embedded
@jakarta.validation.Valid
@jakarta.validation.constraints.NotNull
private Address shippingAddress;
~~~

With Bean Validation, `@NotNull` checks the reference itself and `@Valid` cascades validation to constraints declared on components inside `Address`. This is a **complementary** validation layer, not a replacement for database `NOT NULL` constraints when data integrity must be guaranteed.

If all columns of an embedded value are `NULL`, how the provider materializes the embedded value should be considered during design and testing: some providers return `null` instead of an instance whose attributes are all `null`. Avoid relying on "an embedded object is always instantiated" if the column group can all be null.

### 12.2. Are Two Embedding Sites Completely Independent?

Within the same order, `billingAddress` and `shippingAddress` are **two separate attributes** that can hold two different value objects. They share the **Java type**, not **database columns**.

Do not build business logic depending on whether the two attributes hold the same Java reference in every scenario. If a value object is mutable, sharing a reference and mutating it directly can cause confusing side effects. A safer practice is to create a new value object and assign it specifically to the field being changed.

### 12.3. Replacing the Object and Updating Columns

With a managed entity:

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.changeShippingAddress(
    new Address("18 Le Loi", "Hue", "530000", "VN")
);
~~~

The provider tracks changes on the managed entity and can update the corresponding columns on flush/commit. The actual SQL may update a subset or all columns of the row depending on the provider, configuration, and dirty-checking strategy; do not assume every provider updates only the single modified column.

Do not call `em.merge(address)`, `em.persist(address)`, or `em.remove(address)` on `Address` because an embeddable is not an independent entity.

## 13. Typical Errors When Embedding Multiple Times

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| ORM reports repeated column or duplicated column mapping | Both embedded instances map to `street`, `city`, etc. | Declare `@AttributeOverrides` so each site uses distinct columns |
| Table has `billing_city` and `shipping_city`, but queries hit missing column | Mapping points to old names or naming-strategy-generated names | Check `@AttributeOverride`, schema, and migrations |
| Override has no effect | `name` uses the SQL column name instead of the Java attribute name | Change to `name="postalCode"`, not `"postal_code"` |
| Reading billing value returns shipping data | Both sites accidentally point to the same columns | Separate column names on each `@Embedded` |
| Adding a new field to `Address` fails at startup | The new field is not mapped distinctly for both embedding sites | Add overrides and migrations for the new columns |
| Using `@AttributeOverride` for a `@ManyToOne` association | Wrong mapping annotation type | Use `@AssociationOverride` / `@JoinColumn` |
| Null address throws errors when accessing getters | Null column group or unenforced invariants | Check validation, DB constraints, and null-handling rules |
| Editing address does not persist to DB | Entity is detached or operation runs outside a proper transaction | Retrieve a managed entity and perform changes inside a transaction |
| Added override, yet schema did not change | Annotations do not apply migrations to an already deployed database | Run a separate migration to add/rename columns |
| JPQL query writes `o.shipping_city` | Confused Java attribute with SQL column name | Use `o.shippingAddress.city` |

## 14. Extended Scenario: Embedding the Same Type Three Times

Suppose a **return address** (`returnAddress`) needs to be added to an order. There is no need to create a `ReturnAddress` class if its structure and semantics remain identical to `Address`.

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(
            name = "return_street",
            length = 160,
            nullable = false
        )
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(
            name = "return_city",
            length = 100,
            nullable = false
        )
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(
            name = "return_postal_code",
            length = 20,
            nullable = false
        )
    ),
    @AttributeOverride(
        name = "countryCode",
        column = @Column(
            name = "return_country_code",
            length = 2,
            nullable = false
        )
    )
})
private Address returnAddress;
~~~

The snippet above is an **additional field for the `PurchaseOrder` class** along with corresponding constructors/accessors as needed. On the database side, four matching `return_*` columns must be added.

Thus, **one value object type** can be used three times in a single entity, each with **an independent column group**:

~~~text
purchase_orders
|
+-- billing_street, billing_city, billing_postal_code, billing_country_code
|          ^
|          |
|      billingAddress: Address
|
+-- shipping_street, shipping_city, shipping_postal_code, shipping_country_code
|          ^
|          |
|      shippingAddress: Address
|
+-- return_street, return_city, return_postal_code, return_country_code
           ^
           |
       returnAddress: Address
~~~

If a `district` attribute is later added to `Address`, all three embedding sites must be reviewed. Type reuse reduces Java code duplication, yet **mapping schemas must remain complete at every site**.

## 15. Mapping Identification Exercises

### Exercise 1: Checking Column Names

An entity has:

~~~java
@Embedded
@AttributeOverride(
    name = "city",
    column = @Column(name = "office_city")
)
private Address officeAddress;
~~~

**Question:** How does JPQL access the office city?

**Answer:** `o.officeAddress.city` if the entity alias is `o`. The name `office_city` is used only at the SQL/physical mapping layer. If the entity has other embedded `Address` fields, the remaining columns must also be mapped consistently to avoid collisions.

### Exercise 2: Distinguishing Attribute and Column

~~~java
@AttributeOverride(
    name = "postal_code",
    column = @Column(name = "shipping_postal_code")
)
~~~

**Question:** Why is this snippet incorrect for the lesson's `Address` class?

**Answer:** The Java attribute is named `postalCode`, not `postal_code`. It must be written `name = "postalCode"`. The `name` attribute inside `@Column` holds the physical column name.

### Exercise 3: Are There Two Address Tables?

An entity has two `@Embedded Address` fields, one for billing and one for shipping.

**Answer:** Two tables are not created automatically. With the mapping in this lesson, both reside in the `purchase_orders` table in distinct column groups. If addresses need their own IDs and an independent table, a different entity/relationship design is required.

### Exercise 4: Overriding Nested Attributes

If `Address` contains `@Embedded GeoPoint location`, when placing the annotation directly on `billingAddress`, what `name` overrides latitude?

**Answer:** `name = "location.latitude"`. If placing the override on the entity class, use the path `"billingAddress.location.latitude"`.

### Exercise 5: Changing shippingAddress

A managed `PurchaseOrder` invokes `changeShippingAddress(new Address(...))` inside a transaction.

**Answer:** JPA can detect the change and synchronize it to the `shipping_*` column group on flush/commit. `Address` neither needs nor allows handling as a separate entity via `persist()`.

## 16. Key Takeaways

- `@Embeddable` creates a **reusable value type**; `@Embedded` places that value type into an entity attribute.
- An entity is allowed to embed **the same type multiple times**, such as `billingAddress` and `shippingAddress`.
- Because embedded components live **in the owning entity's table**, embedding the same type multiple times can cause column name collisions.
- `@AttributeOverride` specifies a dedicated column for **one Java attribute** at an embedding site; `@AttributeOverrides` groups multiple overrides.
- `name` references a **Java attribute name or property path** such as `"postalCode"` or `"location.latitude"`; `@Column(name = ...)` references the physical column name.
- When an embeddable contains an entity relationship whose join column must change, use `@AssociationOverride`.
- The entity still owns **the ID, transaction, and persistence lifecycle**. Embedded addresses are value objects stored in the same row, with no separate entity lifecycle.

The core design idea to keep in mind is: **reuse value object structure and behavior in Java, while explicitly mapping each usage site to an independent column group in the database**. `@AttributeOverride` is the tool for expressing that distinction.
