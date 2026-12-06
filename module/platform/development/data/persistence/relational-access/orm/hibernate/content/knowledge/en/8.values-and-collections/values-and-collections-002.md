# Overriding Column Names When Embedding the Same Type Multiple Times in Hibernate

In object-oriented modeling, a single value type may be reused multiple times within the same entity. For example, an order has a **billing address** and a **shipping address**, both using the Java type `PostalAddress`. If the address is modeled with `@Embeddable` and embedded with `@Embedded`, Hibernate needs to map the attributes of both addresses into separate columns of the table. By default, two embeddings of the same type may try to use the same column names such as `street`, `city`, and `postal_code`, causing duplicate mappings.

The Jakarta Persistence (JPA) solution is to use **`@AttributeOverride`** or **`@AttributeOverrides`** at each embedded site to specify the actual column names. This preserves the value object definition without needing to create two classes `BillingAddress` and `ShippingAddress` that only differ in column names, while letting Hibernate know where each attribute path is stored.

This lesson focuses on **overriding column names when the same `@Embeddable` appears multiple times**, covering syntax, mapping mechanics, read/write SQL, nested embedded attributes, `@ElementCollection`, associations inside embeddables, and common pitfalls.

> **Version:** Examples use `jakarta.persistence` and Hibernate ORM 6.x. If an application uses Hibernate 5 with legacy JPA, the annotation package is typically `javax.persistence`. `@AttributeOverride` is a standard JPA feature; some implicit naming conventions and Hibernate extensions may vary by version and `ImplicitNamingStrategy`/`PhysicalNamingStrategy`.

## 1. From a Java value type to SQL columns

Consider the `PostalAddress` type:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

@Embeddable
public class PostalAddress {
    @Column(name = "street", nullable = false, length = 200)
    private String street;

    @Column(name = "city", nullable = false, length = 100)
    private String city;

    @Column(name = "postal_code", length = 20)
    private String postalCode;

    protected PostalAddress() {
        // JPA requires a no-arg constructor with appropriate visibility.
    }

    public PostalAddress(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() { return street; }
    public String getCity() { return city; }
    public String getPostalCode() { return postalCode; }
}
~~~

`@Embeddable` describes a **value type stored as part of the owning entity**. `PostalAddress` has no `@Id`, no independent identity, and does not open a separate table merely by being annotated with `@Embeddable`.

If an entity embeds it only once:

~~~java
@Entity
@Table(name = "customer")
public class Customer {
    @Id
    private Long id;

    @Embedded
    private PostalAddress address;
}
~~~

A typical mapping is:

| Java path | Table | Column |
|---|---|---|
| `Customer.id` | `customer` | `id` |
| `Customer.address.street` | `customer` | `street` |
| `Customer.address.city` | `customer` | `city` |
| `Customer.address.postalCode` | `customer` | `postal_code` |

The attributes of the embeddable are "flattened" into columns of the owning entity. Hibernate manages the `PostalAddress` object as part of `Customer`'s state.

### When embedding the same type twice

~~~java
@Entity
@Table(name = "delivery_order")
public class DeliveryOrder {
    @Id
    private Long id;

    @Embedded
    private PostalAddress billingAddress;

    @Embedded
    private PostalAddress shippingAddress;
}
~~~

If each embedded usage relies on the internal column names of `PostalAddress`, both will try to map to:

~~~text
billingAddress.street   -> delivery_order.street
shippingAddress.street  -> delivery_order.street

billingAddress.city     -> delivery_order.city
shippingAddress.city    -> delivery_order.city

billingAddress.postalCode  -> delivery_order.postal_code
shippingAddress.postalCode -> delivery_order.postal_code
~~~

Two distinct address roles cannot be stored independently if they point to the exact same set of columns. Hibernate may report a duplicate column mapping error when initializing `SessionFactory` or apply a different implicit naming rule depending on configuration; in either case, **you should not rely on uncontrolled automatic naming** when the schema explicitly requires `billing_*` and `shipping_*`.

Desired schema:

~~~text
delivery_order
+--------------------------+
| id                       |
| billing_street           |
| billing_city             |
| billing_postal_code      |
| shipping_street          |
| shipping_city            |
| shipping_postal_code     |
+--------------------------+
~~~

## 2. `@AttributeOverride` and `@AttributeOverrides` resolve conflicts

`@AttributeOverride` overrides the **column mapping metadata of a persistent attribute** at the site where it is used. `@AttributeOverrides` is a container holding multiple `@AttributeOverride` entries.

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "billing_street")
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "billing_city")
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "billing_postal_code")
    )
})
private PostalAddress billingAddress;
~~~

Distinguish two easily confused parts of the annotation:

| Annotation component | Refers to | Example |
|---|---|---|
| `@AttributeOverride(name = "...")` | **Java attribute name** in the `@Embeddable`, according to the active access strategy | `street`, `city`, `postalCode` |
| `@Column(name = "...")` | **Physical/logical column name** for the attribute at that embedded site | `billing_street`, `billing_city`, `billing_postal_code` |

`name = "postalCode"` is correct because `PostalAddress` has the Java field `postalCode`. Writing `name = "postal_code"` confuses the column name with the attribute name, which can lead to an invalid mapping or an override that does not target the intended attribute.

`@AttributeOverride` does not create an object copy, does not create an association, does not change the Java data type, and does not give an embeddable an independent identity. It changes **how an attribute's column is mapped at a specific usage site**.

### Use a single `@AttributeOverride` for one attribute

If only one column name needs to differ:

~~~java
@Embedded
@AttributeOverride(
    name = "postalCode",
    column = @Column(name = "shipping_postal_code")
)
private PostalAddress shippingAddress;
~~~

However, when embedding the same type twice into a single table and **multiple default columns collide**, overriding just one column is not enough. You must handle the remaining columns with annotations or a verified consistent naming strategy.

## 3. Complete example: billing and shipping addresses

Suppose the business requirements are:

- An order has a single ID.
- Each order has a billing address and a shipping address.
- Both addresses share the same data structure, though their values may differ.
- The columns are stored directly in the `delivery_order` table.

Entity:

~~~java
import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.Column;
import jakarta.persistence.Embedded;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "delivery_order")
@SequenceGenerator(
    name = "delivery_order_gen",
    sequenceName = "delivery_order_seq",
    allocationSize = 1
)
public class DeliveryOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "delivery_order_gen"
    )
    private Long id;

    @Version
    private long version;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "billing_street", nullable = false, length = 200
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "billing_city", nullable = false, length = 100
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(
                name = "billing_postal_code", length = 20
            )
        )
    })
    private PostalAddress billingAddress;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "shipping_street", nullable = false, length = 200
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "shipping_city", nullable = false, length = 100
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(
                name = "shipping_postal_code", length = 20
            )
        )
    })
    private PostalAddress shippingAddress;

    protected DeliveryOrder() {}

    public DeliveryOrder(
            PostalAddress billingAddress,
            PostalAddress shippingAddress) {
        this.billingAddress = billingAddress;
        this.shippingAddress = shippingAddress;
    }

    public Long getId() { return id; }
    public PostalAddress getBillingAddress() { return billingAddress; }
    public PostalAddress getShippingAddress() { return shippingAddress; }

    public void changeShippingAddress(PostalAddress newAddress) {
        this.shippingAddress = newAddress;
    }

    public void changeBillingAddress(PostalAddress newAddress) {
        this.billingAddress = newAddress;
    }
}
~~~

Here:

1. Hibernate creates **one** entity metadata model for `DeliveryOrder`.
2. Both `billingAddress` and `shippingAddress` fields have type `PostalAddress`.
3. Two `@AttributeOverrides` annotations define six distinct columns.
4. `@Id` and `@Version` belong to `DeliveryOrder`, not the embeddable.
5. Modifying an address changes the state of the same entity, managed by that entity's persistence context and transaction.

### Corresponding PostgreSQL DDL

~~~sql
CREATE SEQUENCE delivery_order_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE delivery_order (
    id                    BIGINT PRIMARY KEY,
    version               BIGINT NOT NULL,
    billing_street        VARCHAR(200) NOT NULL,
    billing_city          VARCHAR(100) NOT NULL,
    billing_postal_code   VARCHAR(20),
    shipping_street       VARCHAR(200) NOT NULL,
    shipping_city         VARCHAR(100) NOT NULL,
    shipping_postal_code  VARCHAR(20)
);
~~~

Schemas managed via migrations must match the actual metadata. `@Column(nullable = false)` describes the column constraint; in production, actual `NOT NULL` enforcement is up to the database. If running against a migration-created schema, Hibernate cannot turn a misnamed database column into the right one via annotations alone.

### Final mapping table

| Object path | SQL column |
|---|---|
| `order.id` | `id` |
| `order.version` | `version` |
| `order.billingAddress.street` | `billing_street` |
| `order.billingAddress.city` | `billing_city` |
| `order.billingAddress.postalCode` | `billing_postal_code` |
| `order.shippingAddress.street` | `shipping_street` |
| `order.shippingAddress.city` | `shipping_city` |
| `order.shippingAddress.postalCode` | `shipping_postal_code` |

There is no `billing_address_id` or `shipping_address_id` in this example. Both addresses are **value objects**, not two `Address` entities with foreign keys.

## 4. Path from `persist()` to `INSERT`

The application works with the entity as a unified object:

~~~java
PostalAddress billing = new PostalAddress(
    "12 Nguyen Hue", "Ho Chi Minh City", "700000"
);

PostalAddress shipping = new PostalAddress(
    "45 Le Loi", "Da Nang", "550000"
);

EntityTransaction tx = entityManager.getTransaction();
tx.begin();

DeliveryOrder order = new DeliveryOrder(billing, shipping);
entityManager.persist(order);
tx.commit();
~~~

Hibernate obtains/assigns the identifier according to the generator and issues SQL similar to:

~~~sql
-- With @SequenceGenerator(allocationSize = 1), it may fetch the ID first:
SELECT nextval('delivery_order_seq');

-- On flush:
INSERT INTO delivery_order (
    billing_city,
    billing_postal_code,
    billing_street,
    shipping_city,
    shipping_postal_code,
    shipping_street,
    version,
    id
) VALUES (?, ?, ?, ?, ?, ?, ?, ?);
~~~

The exact column list/order and SQL timing depend on Hibernate version, mapping, and generator. The key observation is **a single `INSERT` into one table with both column groups**, even though Java has two `PostalAddress` objects.

A row might look like:

~~~text
id = 100
billing_street = "12 Nguyen Hue"
billing_city = "Ho Chi Minh City"
billing_postal_code = "700000"
shipping_street = "45 Le Loi"
shipping_city = "Da Nang"
shipping_postal_code = "550000"
~~~

There is no need to call `persist(billing)` or `persist(shipping)` because neither object is an entity. Hibernate includes their fields in the save statement for `DeliveryOrder`.

### When changing one address

~~~java
tx.begin();

DeliveryOrder managed =
    entityManager.find(DeliveryOrder.class, orderId);

managed.changeShippingAddress(new PostalAddress(
    "99 Tran Phu", "Hue", "530000"
));

tx.commit();
~~~

Hibernate dirty-checks the entity's state. In some configurations, `UPDATE` may include many updatable columns; if a dynamic update mechanism is enabled, Hibernate can restrict the changed column set. Thus, you should not treat "only changing shippingAddress" as a guarantee that Hibernate will always send only the three `shipping_*` columns:

~~~sql
-- Example SQL that may appear when optimizing updates by column:
UPDATE delivery_order
SET shipping_street = ?,
    shipping_city = ?,
    shipping_postal_code = ?,
    version = ?
WHERE id = ? AND version = ?;
~~~

`@AttributeOverrides` determines **which column stores which field**; it does not directly dictate how Hibernate optimizes `UPDATE` statements column by column.

## 5. Path syntax in `name`: Java attribute, not column

A very common mistake is writing:

~~~java
@AttributeOverride(
    name = "postal_code", // Wrong: this is the SQL name, not the Java field.
    column = @Column(name = "shipping_postal_code")
)
~~~

With `PostalAddress`, you must write:

~~~java
@AttributeOverride(
    name = "postalCode",  // Correct: the persistent attribute name of the embeddable.
    column = @Column(name = "shipping_postal_code")
)
~~~

In an `@AttributeOverride` placed directly on the `shippingAddress` field, the `name` path starts **inside** `PostalAddress`. Thus:

~~~text
@Embedded field: shippingAddress
    |
    +-- name = "street"
    +-- name = "city"
    +-- name = "postalCode"
~~~

You do not need to write `name = "shippingAddress.street"` when the annotation sits directly on the `shippingAddress` field itself; the field prefix is only needed in entity-level annotation contexts or multi-level paths.

### Overriding at the entity level

JPA also allows declaring full paths at the entity class level, for example:

~~~java
@Entity
@Table(name = "delivery_order")
@AttributeOverrides({
    @AttributeOverride(
        name = "billingAddress.street",
        column = @Column(name = "billing_street")
    ),
    @AttributeOverride(
        name = "shippingAddress.street",
        column = @Column(name = "shipping_street")
    )
})
public class OrderWithClassLevelOverrides {
    @Id
    private Long id;

    @Embedded
    private PostalAddress billingAddress;

    @Embedded
    private PostalAddress shippingAddress;
}
~~~

This example only overrides `street` to illustrate **entity-level paths**; if `city` and `postalCode` also conflict, they must be overridden too or handled properly by a naming strategy. In real applications, placing `@AttributeOverrides` directly on each `@Embedded` field is usually easier to read when multiple roles share the same type.

## 6. Preserving the value type definition and reusing by context

`@Embeddable` describes **value semantics**:

~~~java
@Embeddable
public class MonetaryAmount {
    @Column(name = "amount_value", precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "currency_code", length = 3)
    private String currency;

    protected MonetaryAmount() {}

    public MonetaryAmount(BigDecimal amount, String currency) {
        this.amount = amount;
        this.currency = currency;
    }
}
~~~

An `InvoiceLine` can use the same type for **unit price** and **discount**:

~~~java
@Entity
@Table(name = "invoice_line")
public class InvoiceLine {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(
                name = "unit_price_amount", precision = 19, scale = 2
            )
        ),
        @AttributeOverride(
            name = "currency",
            column = @Column(
                name = "unit_price_currency", length = 3
            )
        )
    })
    private MonetaryAmount unitPrice;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "amount",
            column = @Column(
                name = "discount_amount", precision = 19, scale = 2
            )
        ),
        @AttributeOverride(
            name = "currency",
            column = @Column(
                name = "discount_currency", length = 3
            )
        )
    })
    private MonetaryAmount discount;
}
~~~

| Java field | SQL columns |
|---|---|
| `unitPrice` | `unit_price_amount`, `unit_price_currency` |
| `discount` | `discount_amount`, `discount_currency` |

Reusing `MonetaryAmount` is beneficial when data rules are identical. If discount carries completely different semantics from amount (such as a percentage from 0 to 100), a separate value object type like `DiscountRate` may be needed. `@AttributeOverride` resolves column names; **it is not a substitute for proper domain design**.

### A single type can be embedded across multiple entities

`PostalAddress` can also appear in `Customer`, `Supplier`, `Warehouse`, and `DeliveryOrder`. Each usage can have its own column names; mapping in one entity does not alter mappings in the other entities. This allows keeping a shared value object class while remaining compatible with various legacy schemas.

## 7. Nested embeddables: `name = "nested.field"`

A more complex situation: an address has `GeoPoint` coordinates, and a delivery route has an **origin** and a **destination**. Both use the same `LocatedAddress` type containing a nested embeddable.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import java.math.BigDecimal;

@Embeddable
public class GeoPoint {
    @Column(name = "latitude", precision = 10, scale = 7)
    private BigDecimal latitude;

    @Column(name = "longitude", precision = 10, scale = 7)
    private BigDecimal longitude;

    protected GeoPoint() {}

    public GeoPoint(BigDecimal latitude, BigDecimal longitude) {
        this.latitude = latitude;
        this.longitude = longitude;
    }
}

@Embeddable
public class LocatedAddress {
    @Column(name = "city", length = 100)
    private String city;

    @Embedded
    private GeoPoint coordinates;

    protected LocatedAddress() {}

    public LocatedAddress(String city, GeoPoint coordinates) {
        this.city = city;
        this.coordinates = coordinates;
    }
}
~~~

Mapping inside an entity:

~~~java
@Entity
@Table(name = "delivery_route")
public class DeliveryRoute {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "city",
            column = @Column(name = "origin_city", length = 100)
        ),
        @AttributeOverride(
            name = "coordinates.latitude",
            column = @Column(
                name = "origin_lat", precision = 10, scale = 7
            )
        ),
        @AttributeOverride(
            name = "coordinates.longitude",
            column = @Column(
                name = "origin_lon", precision = 10, scale = 7
            )
        )
    })
    private LocatedAddress origin;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "city",
            column = @Column(name = "destination_city", length = 100)
        ),
        @AttributeOverride(
            name = "coordinates.latitude",
            column = @Column(
                name = "destination_lat", precision = 10, scale = 7
            )
        ),
        @AttributeOverride(
            name = "coordinates.longitude",
            column = @Column(
                name = "destination_lon", precision = 10, scale = 7
            )
        )
    })
    private LocatedAddress destination;
}
~~~

The path `coordinates.latitude` has two parts:

~~~text
DeliveryRoute.origin (Embedded LocatedAddress)
    |
    +-- city
    |
    +-- coordinates (Embedded GeoPoint)
            |
            +-- latitude  -> origin_lat
            +-- longitude -> origin_lon

DeliveryRoute.destination (Embedded LocatedAddress)
    |
    +-- city
    |
    +-- coordinates (Embedded GeoPoint)
            |
            +-- latitude  -> destination_lat
            +-- longitude -> destination_lon
~~~

**Rule:** When `@AttributeOverrides` is placed on the `origin` field, `name` is the path **relative to that field's type**. Use dots to join embedded attribute names across levels. Writing `name = "origin.coordinates.latitude"` directly on the `origin` field is usually wrong because it repeats the prefix; whereas if declared at the entity class level, the full path may require the `origin.` prefix.

### DDL for the nested example

~~~sql
CREATE TABLE delivery_route (
    id BIGINT PRIMARY KEY,
    origin_city VARCHAR(100),
    origin_lat NUMERIC(10, 7),
    origin_lon NUMERIC(10, 7),
    destination_city VARCHAR(100),
    destination_lat NUMERIC(10, 7),
    destination_lon NUMERIC(10, 7)
);
~~~

Thanks to overrides, both `GeoPoint` and `LocatedAddress` can be reused without creating Java classes just to rename columns at each level.

## 8. When an embeddable contains an association: `@AssociationOverride` is needed

`@AttributeOverride` is used to override the **mapping of basic attributes**, such as `String`, `BigDecimal`, or embeddable attributes implemented as regular columns. If an embeddable contains `@ManyToOne` or `@OneToOne`, renaming the **join column** requires **`@AssociationOverride`** or `@AssociationOverrides`.

Example of an address referencing a `Country` entity:

~~~java
@Entity
public class Country {
    @Id
    private Long id;

    @Column(nullable = false)
    private String name;

    protected Country() {}
}

@Embeddable
public class AddressWithCountry {
    @Column(name = "street", length = 200)
    private String street;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "country_id")
    private Country country;

    protected AddressWithCountry() {}
}
~~~

Inside an entity with `origin` and `destination`:

~~~java
@Entity
@Table(name = "parcel")
public class Parcel {
    @Id
    private Long id;

    @Embedded
    @AttributeOverride(
        name = "street",
        column = @Column(name = "origin_street")
    )
    @AssociationOverride(
        name = "country",
        joinColumns = @JoinColumn(name = "origin_country_id")
    )
    private AddressWithCountry origin;

    @Embedded
    @AttributeOverride(
        name = "street",
        column = @Column(name = "destination_street")
    )
    @AssociationOverride(
        name = "country",
        joinColumns = @JoinColumn(name = "destination_country_id")
    )
    private AddressWithCountry destination;
}
~~~

Result:

| Attribute | Override mechanism | Column |
|---|---|---|
| `origin.street` | `@AttributeOverride` | `origin_street` |
| `origin.country` | `@AssociationOverride` | `origin_country_id` |
| `destination.street` | `@AttributeOverride` | `destination_street` |
| `destination.country` | `@AssociationOverride` | `destination_country_id` |

A common mistake is writing `@AttributeOverride(name = "country", column = @Column(...))` and expecting Hibernate to rename the FK. `country` is an association, not a basic field; using the wrong annotation type may be rejected at mapping initialization or fail to resolve the join column.

If the association sits deeper, `name` in `@AssociationOverride` can also use an embedded component path, such as `contact.country` relative to the embeddable containing `contact`. Distinguish **Java property paths** from **database foreign key names** at every level.

## 9. Original `@Column` vs. `@Column` in the override: which takes effect?

Suppose a value type defines:

~~~java
@Embeddable
public class CodeValue {
    @Column(name = "code", nullable = false, length = 16)
    private String code;
}
~~~

An embedded site overrides it:

~~~java
@Embedded
@AttributeOverride(
    name = "code",
    column = @Column(name = "external_code", length = 32)
)
private CodeValue externalCode;
~~~

`@AttributeOverride` provides new `@Column` metadata for this site. When you need to guarantee important characteristics like `nullable`, `length`, `precision`, `scale`, `insertable`, and `updatable`, declare them **explicitly** in the override rather than assuming Hibernate will automatically inherit all values from the original annotation. For example:

~~~java
@Embedded
@AttributeOverride(
    name = "code",
    column = @Column(
        name = "external_code",
        nullable = false,
        length = 32,
        insertable = true,
        updatable = true
    )
)
private CodeValue externalCode;
~~~

What matters is that the final metadata matches the physical schema:

~~~sql
external_code VARCHAR(32) NOT NULL
~~~

### Notable attributes of `@Column`

| Attribute | Effect in mapping |
|---|---|
| `name` | Column name mapped at the embedded site. |
| `nullable` | Describes whether the column can hold `NULL`; the actual schema must have the corresponding constraint if needed. |
| `length` | String column length during schema generation and as mapping metadata. |
| `precision`, `scale` | Decimal column characteristics, important for `BigDecimal`. |
| `insertable` | Whether Hibernate includes this column in `INSERT` from this mapping. |
| `updatable` | Whether Hibernate includes this column in `UPDATE` from this mapping. |
| `table` | Table containing the column, important if the entity uses secondary tables. |

Setting `insertable = false, updatable = false` to "dodge" a duplicate column error **is not the right fix** for two independent addresses. Both attributes may still point to the same column, only one side gets written, and reads become misleading. If the business requires two independent pieces of data, map them to two independent sets of columns.

## 10. Field access, property access, and attribute names

JPA supports two ways to access persistent state:

- **Field access:** mapping annotations are placed on fields (usually identified by the position of `@Id`); `name` in the override points to the field name.
- **Property access:** mapping annotations are placed on JavaBeans getters; `name` in the override points to the property name corresponding to the getter.

Field access example:

~~~java
@Embeddable
public class PersonName {
    @Column(name = "first_name")
    private String givenName;

    @Column(name = "last_name")
    private String familyName;
}

@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "givenName",
        column = @Column(name = "primary_given_name")
    ),
    @AttributeOverride(
        name = "familyName",
        column = @Column(name = "primary_family_name")
    )
})
private PersonName primaryName;
~~~

You must use `givenName`/`familyName`, not `first_name`/`last_name`.

Property access example:

~~~java
@Embeddable
@Access(AccessType.PROPERTY)
public class ContactName {
    private String first;

    protected ContactName() {}

    @Column(name = "first_name")
    public String getFirstName() {
        return first;
    }

    public void setFirstName(String firstName) {
        this.first = firstName;
    }
}
~~~

The persistent property here is `firstName` from `getFirstName()`, not the internal field `first`. When overriding:

~~~java
@Embedded
@AttributeOverride(
    name = "firstName",
    column = @Column(name = "contact_first_name")
)
private ContactName contactName;
~~~

In systems with inherited access strategies or explicit `@Access` placements, looking at field names without checking access type can cause overrides to target the wrong attribute. Maintain a consistent annotation style across entities/embeddables or declare `@Access` intentionally.

## 11. Value objects and the independence of two embedded sites

Two addresses sharing the `PostalAddress` type represent **two distinct values**:

~~~java
PostalAddress billing = new PostalAddress(
    "12 Nguyen Hue", "HCM", "700000"
);
PostalAddress shipping = new PostalAddress(
    "45 Le Loi", "Da Nang", "550000"
);

DeliveryOrder order = new DeliveryOrder(billing, shipping);
~~~

`@AttributeOverrides` ensures each embedded usage has its own columns. However, if the value type object is **mutable** and the application passes the same instance to both fields, mutating that instance via a setter can affect both positions in memory:

~~~java
PostalAddress shared = new PostalAddress(
    "12 Nguyen Hue", "HCM", "700000"
);

DeliveryOrder order = new DeliveryOrder(shared, shared);
// billingAddress and shippingAddress point to the same shared instance.
~~~

This is a **Java aliasing** issue, distinct from the SQL column-naming issue. A good practice is to treat embeddables as **value objects**, avoid mutating individual fields directly from outside, and replace with a new instance when updating one role:

~~~java
order.changeShippingAddress(
    new PostalAddress("99 Tran Phu", "Hue", "530000")
);
~~~

This clarifies the intent: "change the shipping address while keeping the billing address unchanged."

### `equals()` and `hashCode()` for embeddables

Because an embeddable is a value type, implementing `equals()` and `hashCode()` by its value components can be helpful for business logic and collections. If an embeddable is used as a Map key or inside a hash-based collection, pay close attention to value stability. Hibernate can use component comparison/dirty checking per mapping; do not rely on Java reference identity (`==`) as the sole criterion for determining whether two addresses are equal.

Value object consistency does not change the basic rule: the same `PostalAddress` class can be embedded multiple times, while column mappings are defined separately for each role.

## 12. `@ElementCollection`: the same embeddable in a collection table

`@AttributeOverride` is not only used when an entity has two `@Embedded` fields. An entity can store **a list of embeddable values** using `@ElementCollection` in a collection table. In that case, you can override the column names for each value inside the collection table.

Example of an order with multiple secondary contact addresses:

~~~java
@Entity
@Table(name = "delivery_order")
public class DeliveryOrderWithContacts {
    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "order_contact_address",
        joinColumns = @JoinColumn(name = "order_id")
    )
    @OrderColumn(name = "position")
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "contact_street", nullable = false, length = 200
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "contact_city", nullable = false, length = 100
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "contact_postal_code", length = 20)
        )
    })
    private List<PostalAddress> contacts = new ArrayList<>();
}
~~~

Corresponding DDL could be:

~~~sql
CREATE TABLE order_contact_address (
    order_id             BIGINT NOT NULL,
    position             INTEGER NOT NULL,
    contact_street       VARCHAR(200) NOT NULL,
    contact_city         VARCHAR(100) NOT NULL,
    contact_postal_code  VARCHAR(20),
    PRIMARY KEY (order_id, position),
    FOREIGN KEY (order_id) REFERENCES delivery_order(id)
);
~~~

This is the **one entity with many value elements** model. `@ElementCollection` differs from `@Embedded`:

| Characteristic | `@Embedded` | `@ElementCollection` |
|---|---|---|
| Number of values on one field | One embeddable object | Multiple elements (a collection). |
| Default storage location | Columns of the owning entity's table | Separate collection table. |
| Independent identity for value object | No | No; elements remain values, managed through the owner. |
| How to override | `@AttributeOverrides` on the embedded field | `@AttributeOverrides` on the embeddable collection field. |
| DB relationship | Does not create a separate FK just by embedding | Collection table has a FK back to the owner. |

Correctness when adding/removing elements and SQL cost depend on collection type, ordering, and Hibernate mapping. Do not confuse `@ElementCollection` with a `@SecondaryTable`; a collection can have many rows, whereas a secondary table of an entity usually uses a shared primary key.

## 13. Maps with embeddable values: `value.` and `key.` prefixes

JPA defines special path rules when an embeddable is used in a `Map`: to override columns of the **map value**, use the `value.` prefix; for a **map key** that is an embeddable, use the `key.` prefix.

Example of an order storing addresses by role `HOME`, `OFFICE`, `ALTERNATE`:

~~~java
@ElementCollection
@CollectionTable(
    name = "order_named_address",
    joinColumns = @JoinColumn(name = "order_id")
)
@MapKeyColumn(name = "address_role")
@AttributeOverrides({
    @AttributeOverride(
        name = "value.street",
        column = @Column(name = "address_street", length = 200)
    ),
    @AttributeOverride(
        name = "value.city",
        column = @Column(name = "address_city", length = 100)
    ),
    @AttributeOverride(
        name = "value.postalCode",
        column = @Column(name = "address_postal_code", length = 20)
    )
})
private Map<String, PostalAddress> namedAddresses = new HashMap<>();
~~~

Here:

~~~text
namedAddresses key (String)   -> address_role
namedAddresses value.street   -> address_street
namedAddresses value.city     -> address_city
namedAddresses value.postalCode -> address_postal_code
~~~

With a `String` key, `@MapKeyColumn` describes the key column. If the key itself is an `@Embeddable`, `@AttributeOverride(name = "key.someField", ...)` specifies the column for the key's field according to the corresponding rules.

Distinguish:

- `name = "street"`: path inside an embeddable used on a direct `@Embedded` field or a non-Map collection.
- `name = "coordinates.latitude"`: nested attribute inside an embeddable.
- `name = "value.street"`: attribute of an embeddable in a **Map value**.
- `name = "key.code"`: attribute of an embeddable in a **Map key**.

This prefix rule belongs to how JPA represents map-valued element collections; do not blindly apply `value.` to regular `@Embedded` fields.

## 14. When columns reside in a `@SecondaryTable`

Overriding column names and choosing **which table stores the columns** are two separate decisions. If an entity uses a secondary table, `@Column(table = "...")` inside `@AttributeOverride` can specify which table the embedded fields belong to.

Example:

~~~java
@Entity
@Table(name = "customer_account")
@SecondaryTable(
    name = "customer_contact",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id",
        referencedColumnName = "id"
    )
)
public class CustomerAccountWithAddress {
    @Id
    private Long id;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(
                name = "mailing_street",
                table = "customer_contact"
            )
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(
                name = "mailing_city",
                table = "customer_contact"
            )
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(
                name = "mailing_postal_code",
                table = "customer_contact"
            )
        )
    })
    private PostalAddress mailingAddress;
}
~~~

Diagram:

~~~text
customer_account                 customer_contact
+-------------------+            +-----------------------+
| id (PK)           |<-----------| account_id (PK, FK)  |
+-------------------+            | mailing_street        |
                                 | mailing_city          |
                                 | mailing_postal_code   |
                                 +-----------------------+
~~~

Here `@AttributeOverride` both sets the column names and specifies the secondary table via `@Column(table = "customer_contact")`. Omitting `table` may cause the ORM to default to looking for the columns in the primary table and fail to match the schema. This is still **one entity `CustomerAccountWithAddress`**; `PostalAddress` does not become a `@OneToOne` entity.

When multiple addresses are required in the same secondary table, each address needs its own set of columns in the secondary table, just like two addresses in the primary table.

## 15. Do Hibernate naming strategies make `@AttributeOverride` obsolete?

Hibernate can use `ImplicitNamingStrategy` to infer logical column names when the application omits explicit names, and `PhysicalNamingStrategy` to convert logical names into physical names matching schema conventions. Some naming strategy configurations generate column names that include the embeddable path, for example:

~~~text
billingAddress.street  -> billing_address_street
shippingAddress.street -> shipping_address_street
~~~

As a result, embedding the same type might not collide in a specific configuration. However:

1. **Not all Hibernate configurations use implicit path-based naming.**
2. Once `@Column(name = "street")` is already declared inside the embeddable, explicit and implicit name handling behave differently.
3. Production schemas may use legacy column names that differ from naming conventions, such as `bill_street_1` or `ship_addr_line`.
4. Changing `PhysicalNamingStrategy`, upgrading Hibernate, or switching frameworks can alter inferred physical names if the application relies on implicit defaults.

`@AttributeOverride` is JPA's **explicit, site-specific** mechanism, useful when the schema cannot be safely inferred from field names alone. Naming strategies suit application-wide conventions; overrides suit exceptions or when exact mapping descriptions are needed.

### Logical names vs. physical names

In Hibernate, an explicit `@Column(name = "billingStreet")` can still be transformed by the physical naming strategy into the DB name `billing_street`. Therefore, when reconciling against a schema, check both the annotations and Hibernate's naming configuration. Do not assume every name in an annotation is sent verbatim to the database if the application uses a transforming physical naming strategy.

If table or column names contain uppercase letters or clash with SQL keywords, understand the identifier quoting rules of your DB/dialect. It is best to use simple, consistent naming conventions and avoid relying on quoting differences across DBMSs.

## 16. Duplicate columns: causes and reading mapping errors

Incorrect example:

~~~java
@Entity
class WrongDeliveryOrder {
    @Id
    private Long id;

    @Embedded
    private PostalAddress billingAddress;

    @Embedded
    private PostalAddress shippingAddress;
}
~~~

Depending on configuration, Hibernate may throw an exception stating that a column is mapped multiple times in the same entity, such as a message related to `Repeated column in mapping for entity`, or fail with column mismatch when SQL executes.

The cause can usually be traced along the chain:

~~~text
Entity: WrongDeliveryOrder
     |
     +-- Embedded billingAddress
     |       +-- PostalAddress.street -> street
     |       +-- PostalAddress.city   -> city
     |
     +-- Embedded shippingAddress
             +-- PostalAddress.street -> street  (duplicate)
             +-- PostalAddress.city   -> city    (duplicate)
~~~

How to resolve:

1. List every Java path of the embedded components.
2. Determine the required DB column name for **each** path, including schema/table if secondary tables exist.
3. Add `@AttributeOverrides` at each site, using the **Java attribute name** in `name`.
4. Reconcile the final physical names after the naming strategy against schema migrations.
5. Verify that columns of the same type have appropriate `nullable`/`length`/`precision` attributes.

Do not use `insertable = false, updatable = false` as a default fix. When two independent values point to the same column, disabling writes on one side only hides the symptom and fails to store two distinct addresses.

### If the error is "Unknown column"

A query error stating `billing_street` cannot be found may stem from:

- The override annotation is correct, but the migration has not created the column yet.
- The physical naming strategy altered the column name.
- `@Column(table = ...)` points to the wrong table.
- The `@SecondaryTable`/schema name does not match or the database has not been migrated.
- The entity uses a different access strategy than expected, so the override is not applied to the right attribute.

Do not manually add columns only to a running database without updating migrations; keep schemas consistent across environments.

## 17. Overriding column names does not change value object lifecycle

An `@Embeddable` has no independent identifier:

~~~java
PostalAddress address = new PostalAddress(
    "12 Nguyen Hue", "HCM", "700000"
);

DeliveryOrder order = new DeliveryOrder(address, address);
entityManager.persist(order);
~~~

Hibernate persists the components of `PostalAddress` through columns belonging to `DeliveryOrder`. There is no call like:

~~~java
entityManager.persist(address); // Wrong model: address is not an entity.
~~~

Lifecycle operations occur on the owning entity:

| Operation | Effect on embeddable |
|---|---|
| `persist(order)` | Saves the columns of the addresses into the `delivery_order` row. |
| Modifying fields/swapping value object on managed `order` | Hibernate dirty checks and syncs relevant columns on flush. |
| `remove(order)` | Deletes the entity row; the address columns disappear with that row. |
| `detach(order)` | The entity is no longer tracked; modifying the embeddable inside does not automatically update the DB. |
| `merge(detachedOrder)` | Hibernate copies the state of the entity/embedded values into the appropriate managed instance per mapping. |

There is no separate "cascade persist" from an entity to an embeddable like an entity-to-entity association. The embeddable's columns are part of the owning entity's state.

### Null and embeddables

If `billingAddress == null`, Hibernate handles the embedded columns according to nullability and mapping; with `NOT NULL` columns as in the complete example, attempting to save a null address will fail validation or constraint checks at the appropriate time.

When **all columns of an embeddable are SQL NULL**, Hibernate may restore the embedded field as `null` according to its mapping/provider mechanism; this can vary across versions and configurations. Do not rely on always getting an empty object back after loading.

If an address must be required, enforce the invariant in constructors/domain methods, Bean Validation if used, and database constraints. Writing `@Embedded` alone does not guarantee all components are `NOT NULL`.

## 18. Do you need `@AttributeOverrides` for every attribute?

You do not necessarily need to override **every** attribute; only those whose mapping must differ from the default. However, when embedding the same `PostalAddress` twice in one table with the same defaults, you generally must ensure **every colliding column** is separated.

Example:

~~~java
@Embedded
@AttributeOverride(
    name = "street",
    column = @Column(name = "shipping_street")
)
private PostalAddress shippingAddress;
~~~

Without a naming strategy handling it, `shippingAddress.city` and `billingAddress.city` may still share the `city` column. Overriding only `street` does not make the entire address mapping independent.

A tabular checklist to avoid omissions:

| Embeddable component | Billing | Shipping |
|---|---|---|
| `street` | `billing_street` | `shipping_street` |
| `city` | `billing_city` | `shipping_city` |
| `postalCode` | `billing_postal_code` | `shipping_postal_code` |

When adding a new field to `PostalAddress`, such as `countryCode`, review all places embedding the same type and update mappings/migrations if the default column name is unsuitable. This is a reasonable maintenance cost in exchange for a shared value type.

## 19. Interaction with `@Convert` and custom types

Sometimes a value needs conversion before Hibernate binds it to JDBC, such as an enum/currency code or specialized domain type. `@Convert`/`AttributeConverter` handles **converting between the Java type and the DB type**, while `@AttributeOverride` handles **column mapping**.

For example, `CurrencyCode` can be converted to an ISO string; two fields share the converter but reside in different columns:

~~~java
@Converter
public class CurrencyCodeConverter
        implements AttributeConverter<CurrencyCode, String> {
    @Override
    public String convertToDatabaseColumn(CurrencyCode attribute) {
        return attribute == null ? null : attribute.value();
    }

    @Override
    public CurrencyCode convertToEntityAttribute(String dbData) {
        return dbData == null ? null : new CurrencyCode(dbData);
    }
}
~~~

Suppose:

~~~java
@Embeddable
public class MonetaryAmount {
    private BigDecimal amount;

    @Convert(converter = CurrencyCodeConverter.class)
    private CurrencyCode currency;
}
~~~

Two embedded usages of `MonetaryAmount` still require separate column names like `unit_price_currency` and `discount_currency`. The converter only defines how **a column's value** is converted; it does not distinguish which embedded site the column belongs to.

Custom mapping types like JSON, composite user types, or schema-generated columns may have their own mapping mechanics; do not assume every special type works with just a single `@AttributeOverride`. The example above illustrates two independent responsibilities of mapping.

## 20. Schema migration when adding a second embedded site

Suppose the `delivery_order` table previously held only a delivery address:

~~~sql
CREATE TABLE delivery_order (
    id BIGINT PRIMARY KEY,
    version BIGINT NOT NULL,
    street VARCHAR(200) NOT NULL,
    city VARCHAR(100) NOT NULL,
    postal_code VARCHAR(20)
);
~~~

A new version wants explicit `billingAddress` and `shippingAddress` columns. Changing the Java mapping without a migration will direct SQL at nonexistent columns. A safe process typically includes:

1. **Identify the legacy mapping:** did `street`/`city`/`postal_code` mean shipping, billing, or a general address? Do not guess if business intent is unclear.
2. **Add the new columns** via migration with the desired names, initially considering allowing null to allow time for backfilling.
3. **Backfill data** from the old columns to `shipping_*`, and to `billing_*` according to clear business rules.
4. **Reconcile data:** check row counts, null values, data lengths, and records missing addresses.
5. **Deploy the new mapping** using a strategy suited to your deployment model (especially when old and new code run concurrently).
6. **Add `NOT NULL` constraints** once data is complete and business rules require it.
7. **Drop old columns** after application versions/jobs no longer read from or write to them.

PostgreSQL example for the column-addition phase:

~~~sql
ALTER TABLE delivery_order
    ADD COLUMN shipping_street VARCHAR(200),
    ADD COLUMN shipping_city VARCHAR(100),
    ADD COLUMN shipping_postal_code VARCHAR(20),
    ADD COLUMN billing_street VARCHAR(200),
    ADD COLUMN billing_city VARCHAR(100),
    ADD COLUMN billing_postal_code VARCHAR(20);

UPDATE delivery_order
SET
    shipping_street = street,
    shipping_city = city,
    shipping_postal_code = postal_code;
~~~

How billing is backfilled depends on business requirements: copying shipping when no separate historical billing exists may be chosen, but that is a **business decision to confirm**, not something Hibernate defines automatically. If the application still writes concurrently to old columns, plan synchronization/dual-writes or a deployment schedule to prevent data drift during the transition.

### Mapping is a contract with the schema

JPA annotations describe where data is stored. Database migrations actually create and transform the data. Hibernate's `hbm2ddl.auto=update` is no substitute for controlled production migrations, especially when backfilling, renaming, or rolling out across multiple application versions.

## 21. Querying attributes of two embedded sites

JPQL/HQL works with **Java paths**, not directly with overridden column names:

~~~java
List<DeliveryOrder> orders = entityManager.createQuery(
    """
    select o
    from DeliveryOrder o
    where o.billingAddress.city = :billingCity
      and o.shippingAddress.city = :shippingCity
    """,
    DeliveryOrder.class
)
.setParameter("billingCity", "Ho Chi Minh City")
.setParameter("shippingCity", "Da Nang")
.getResultList();
~~~

Hibernate relies on metadata to translate:

~~~text
o.billingAddress.city  -> billing_city
o.shippingAddress.city -> shipping_city
~~~

Semantically equivalent SQL:

~~~sql
SELECT ...
FROM delivery_order o
WHERE o.billing_city = ?
  AND o.shipping_city = ?;
~~~

Thus, changing physical column names via migrations and `@AttributeOverrides` can keep most JPQL queries written against domain properties intact, provided Java attribute names and semantics do not change.

### Projection to fetch one group of columns

~~~java
List<String> shippingCities = entityManager.createQuery(
    "select o.shippingAddress.city from DeliveryOrder o",
    String.class
).getResultList();
~~~

Hibernate can select only the columns needed for the projection. This is a benefit of keeping queries at the property-path level instead of coupling application code to `shipping_city` in native SQL.

## 22. Verifying the mapping with SQL and metadata

To see the exact column names Hibernate uses, enable SQL logging in your development environment:

~~~properties
# Spring Boot + Hibernate 6 example:
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

In other Hibernate versions, bind parameter loggers may use different names. Bind tracing can expose personal/address data, so do not enable it broadly in production.

After persisting:

~~~java
DeliveryOrder order = new DeliveryOrder(
    new PostalAddress("A Street", "Hanoi", "100000"),
    new PostalAddress("B Street", "Hue", "530000")
);
entityManager.persist(order);
entityManager.flush();
~~~

Observe the column names in `INSERT` and bind values, and query the DB:

~~~sql
SELECT
    billing_street,
    billing_city,
    billing_postal_code,
    shipping_street,
    shipping_city,
    shipping_postal_code
FROM delivery_order
WHERE id = ?;
~~~

Expected values:

| Column | Value |
|---|---|
| `billing_street` | `A Street` |
| `billing_city` | `Hanoi` |
| `billing_postal_code` | `100000` |
| `shipping_street` | `B Street` |
| `shipping_city` | `Hue` |
| `shipping_postal_code` | `530000` |

If both street columns unexpectedly receive the same value, check first **whether the two Java objects point to the same instance and were modified via a shared reference**, and only then check the mapping. If SQL contains only one street column, check `@AttributeOverrides` and the naming strategy.

### Distinguishing boot-time errors from runtime errors

| Phase | Symptom | Direction to investigate |
|---|---|---|
| `SessionFactory` initialization | MappingException or duplicate column | Check `@Embedded` fields of the same type and final column names. |
| Schema initialization/validation | Missing column/type mismatch | Compare migration with column names after the naming strategy. |
| `INSERT`/flush | Constraint violation, column not found | Inspect nullable/length/actual schema and bind values. |
| `SELECT`/query | Column not found, wrong data for two addresses | Check Java paths, annotations, data migration, and aliasing. |
| Updating a managed entity | Intended column not updated | Check access type, `insertable/updatable`, dirty checking, and transaction. |

You do not need to rename Java fields just to make SQL names match field names. The role of `@AttributeOverride` is to deliberately decouple these two naming layers.

## 23. Practice: from duplicate column error to complete mapping

### Exercise A — Testing missing overrides

Create an entity with:

~~~java
@Embedded
private PostalAddress pickupAddress;

@Embedded
private PostalAddress dropoffAddress;
~~~

Without declaring overrides, run the program to initialize Hibernate against a schema with `pickup_street` and `dropoff_street`. Observe which columns Hibernate attempts to map or what error it throws depending on the naming strategy.

### Exercise B — Adding full overrides

Design the columns:

~~~text
pickup_street, pickup_city, pickup_postal_code
dropoff_street, dropoff_city, dropoff_postal_code
~~~

Place `@AttributeOverrides` on each field and ensure `name` uses `street`, `city`, and `postalCode` properly. Persist an entity with distinct pickup and dropoff addresses, then reload it in a new persistence context.

### Exercise C — Changing only the shipping address

In a new transaction, load the entity and call:

~~~java
order.changeShippingAddress(
    new PostalAddress("New Street", "Can Tho", "900000")
);
~~~

After flush/commit, read back `billing_*` and `shipping_*`. Confirm the billing address did not change. The SQL `UPDATE` may contain multiple columns, but the **final values** in both column groups must be correct.

### Exercise D — Nested embeddables

With `LocatedAddress` containing `GeoPoint`, add `origin` and `destination` fields; intentionally try writing `name = "latitude"` instead of `name = "coordinates.latitude"` and observe the mapping/SQL. Then use the correct path and map the columns `origin_lat` and `destination_lat`.

### Exercise E — Map of addresses by role

Use `Map<String, PostalAddress>` with `@ElementCollection`, `@MapKeyColumn`, and `@AttributeOverride(name = "value.city", ...)`. Add two roles to the map, then inspect the rows in the collection table.

### Exercise F — Legacy schema review

Given a legacy table with only `street`, `city`, `postal_code`. Draw the mapping and migration plan if the application needs to add a second address. State the data source to backfill the new address; do not default to copying by intuition.

## 24. Mental checklist when the same embeddable appears multiple times

Whenever you see two fields of the same `@Embeddable` type in an entity, answer these questions:

1. **Where do the domain roles differ?** E.g., billing/shipping, origin/destination, unitPrice/discount.
2. **Which physical columns does each role need?** Tabulate Java paths to SQL columns.
3. **Where are the annotations placed?** If on each `@Embedded`, `name` is relative to the embeddable; if on the entity, use the appropriate full path.
4. **Are there nested embeddables?** Use dot notation such as `coordinates.latitude`.
5. **Are there associations inside the embeddable?** Use `@AssociationOverride` for join columns instead of `@AttributeOverride`.
6. **Are there collections or Maps?** Distinguish `@ElementCollection`, `@MapKeyColumn`, and `key.`/`value.` prefixes.
7. **Are the columns in the main table or a secondary table?** Set `@Column(table = "...")` when required by the mapping.
8. **Are column constraints described accurately?** Nullable, length, precision, scale, update/insert behavior must match DDL.
9. **Are the naming strategy and migration aligned?** Check the final column names Hibernate actually sends in SQL.
10. **Could shared mutable references mix up values?** Two fields with separate columns pointing to the same object can still cause bugs in Java.

This technique helps **keep a consistent value object in the domain model** while storing each occurrence in **independent columns named accurately for the schema**. Once you understand `@AttributeOverride` attribute paths and the distinction between Java names and SQL column names, you can safely reuse embeddables across multiple roles, nesting levels, and collection models without duplicating value classes just to rename columns.
