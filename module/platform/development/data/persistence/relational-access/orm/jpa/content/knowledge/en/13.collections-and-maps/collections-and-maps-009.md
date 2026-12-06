# Overriding Attributes of Embedded Keys and Values in JPA Maps

In Java, `Map<K, V>` is a structure associating **a key** with **a value**. When placing a `Map` inside a JPA entity, the challenge is not merely persisting a collection: the persistence provider must know what data types the key and value belong to, which components map to columns, and whether any of those column names collide with each other or with the foreign key pointing back to the owning entity.

In particular, if either the key or value of a `Map` is an `@Embeddable` class, it usually consists of **multiple basic attributes**, each corresponding to a SQL column. When the same embeddable type is reused across different contexts, the default column names on the class may not fit. Jakarta Persistence (JPA) provides `@AttributeOverride` / `@AttributeOverrides` and, for relationships inside embeddables, `@AssociationOverride` to **override mappings at the usage site**.

The single most important point in this lesson is the **attribute path prefix**:

- `key.` refers to an attribute **inside the embedded key** of a `Map`.
- `value.` refers to an attribute **inside the embedded value** of a `Map`.
- Paths can continue through nested embeddables, such as `value.rule.discountPercent`.

These are **Java attribute names**, not SQL column names. Knowing how to target the key vs. value side avoids provider errors looking up nonexistent attributes, column name collisions in collection tables, or accidentally altering map-key semantics.

## 1. How a Map in Java Differs from a Table in the Database

Suppose a product has different price quotes by market and sales channel:

~~~text
Product(id=101)
  prices:
    (VN, ONLINE)  ->  199000 VND
    (VN, STORE)   ->  209000 VND
    (SG, ONLINE)  ->  18.50 SGD
~~~

On the Java side, this can be expressed as:

~~~java
Map<MarketKey, PriceQuote> prices;
~~~

Where:

~~~text
MarketKey                      PriceQuote
--------------------------     --------------------------
marketCode: "VN"               amount: 199000
salesChannel: "ONLINE"         currencyCode: "VND"
                               rule.discountPercent: 5.00
~~~

Both `MarketKey` and `PriceQuote` are **value objects**, not entities with independent identity. They can be marked `@Embeddable` and stored in a **collection table**:

~~~text
products
+-----+------------+
| id  | sku        |
+-----+------------+
| 101 | JPA-BOOK   |
+-----+------------+
          |
          | FK product_id
          v
product_price_matrix
+------------+-------------+---------------+-----------+---------------+------------------+
| product_id | market_code | sales_channel | amount    | currency_code | discount_percent |
+------------+-------------+---------------+-----------+---------------+------------------+
| 101        | VN          | ONLINE        | 199000.00 | VND           | 5.00             |
| 101        | VN          | STORE         | 209000.00 | VND           | 0.00             |
| 101        | SG          | ONLINE        | 18.50     | SGD           | 0.00             |
+------------+-------------+---------------+-----------+---------------+------------------+
~~~

One row in the auxiliary table stores **both the key and the value** of a single entry. `product_id` identifies **which `Product` owns this `Map`**, while `market_code` and `sales_channel` are **components of the key**. `amount`, `currency_code`, and `discount_percent` are **components of the value**.

This distinction determines where `@CollectionTable`, `@JoinColumn`, and `@AttributeOverride` are declared.

## 2. Recap of the Three Component Types of a Persistent Map

When declaring a map on an entity, distinguish:

| Component | Example | Typical Mapping |
| --- | --- | --- |
| Owning entity of collection | `Product` | `@Entity`, `@Id` |
| Map key | `MarketKey("VN", "ONLINE")` | `@Embeddable` or basic/entity type depending on model |
| Map value | `PriceQuote(amount, currency, rule)` | `@Embeddable`, basic, or entity depending on relationship annotation |
| Table storing entries | `product_price_matrix` | `@CollectionTable` with `@ElementCollection` |
| FK back to owner | `product_id` | `@CollectionTable(joinColumns = @JoinColumn(...))` |
| Embedded key attribute | `marketCode` | `@AttributeOverride(name = "key.marketCode", ...)` |
| Embedded value attribute | `amount` | `@AttributeOverride(name = "value.amount", ...)` |

A join column back to the owner **is not** an attribute of the `Map` key just because the column name contains the word `key`. `product_id` identifies the row's owner; `market_code + sales_channel` identifies the entry within that owner's map.

Additionally, `@ElementCollection` is for collections whose **element values are basic or embeddable**; it is not a `@OneToMany` association between two entities. If the value is an independent entity, use an appropriate association mapping and handle the map key accordingly.

## 3. Creating the Embedded Key Class `MarketKey`

First, define the key as an embeddable with two attributes:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class MarketKey implements Serializable {

    @Column(name = "default_market_code", length = 12)
    private String marketCode;

    @Column(name = "default_sales_channel", length = 20)
    private String salesChannel;

    protected MarketKey() {
        // No-arg constructor for JPA.
    }

    public MarketKey(String marketCode, String salesChannel) {
        this.marketCode = Objects.requireNonNull(marketCode);
        this.salesChannel = Objects.requireNonNull(salesChannel);
    }

    public String getMarketCode() {
        return marketCode;
    }

    public String getSalesChannel() {
        return salesChannel;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) {
            return true;
        }
        if (!(other instanceof MarketKey)) {
            return false;
        }
        MarketKey that = (MarketKey) other;
        return Objects.equals(marketCode, that.marketCode)
            && Objects.equals(salesChannel, that.salesChannel);
    }

    @Override
    public int hashCode() {
        return Objects.hash(marketCode, salesChannel);
    }
}
~~~

`MarketKey` has no `@Id` because it **is not an entity**. The identity of a map entry is formed from the owner and key value per map semantics.

### Why Does a Map Key Need `equals()` / `hashCode()`?

When the application calls:

~~~java
prices.get(new MarketKey("VN", "ONLINE"));
~~~

Java needs to distinguish this key from others. In `HashMap`, two logically identical keys must share the same `hashCode()` and compare equal under `equals()`. If the key object uses `Object`'s default reference identity, the application may fail to locate entries just loaded from the database when passing a newly constructed key instance with the same content.

For embeddables used as `Map` keys, design key components with **value equality** and do not mutate them after an entry has been placed into the map.

The `@Column(name = "default_market_code")` annotations inside `MarketKey` specify column names when the class is used in a default context. We will override them to `market_code` and `sales_channel` **at the `Map` field**, without modifying the shared class.

## 4. Creating the Embedded Value `PriceQuote` and a Nested Embeddable

The second value object holds an amount, a currency code, and a discount configuration:

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.math.BigDecimal;

@Embeddable
public class PriceRule {

    @Column(
        name = "default_discount_percent",
        precision = 5,
        scale = 2)
    private BigDecimal discountPercent;

    protected PriceRule() {
    }

    public PriceRule(BigDecimal discountPercent) {
        this.discountPercent = discountPercent;
    }

    public BigDecimal getDiscountPercent() {
        return discountPercent;
    }
}
~~~

~~~java
package com.example.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.Embedded;
import java.math.BigDecimal;
import java.util.Objects;

@Embeddable
public class PriceQuote {

    @Column(
        name = "default_price_amount",
        precision = 14,
        scale = 2)
    private BigDecimal amount;

    @Column(name = "default_currency_code", length = 3)
    private String currencyCode;

    @Embedded
    private PriceRule rule;

    protected PriceQuote() {
    }

    public PriceQuote(
            BigDecimal amount,
            String currencyCode,
            PriceRule rule) {
        this.amount = Objects.requireNonNull(amount);
        this.currencyCode = Objects.requireNonNull(currencyCode);
        this.rule = Objects.requireNonNull(rule);
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public String getCurrencyCode() {
        return currencyCode;
    }

    public PriceRule getRule() {
        return rule;
    }
}
~~~

The nesting structure here is:

~~~text
PriceQuote
  ├─ amount
  ├─ currencyCode
  └─ rule: PriceRule
       └─ discountPercent
~~~

When `PriceQuote` appears in `Map<MarketKey, PriceQuote>`, the path to the discount is `value.rule.discountPercent`:

- `value`: enters the **value** side of the `Map`.
- `rule`: enters the nested `PriceRule` embeddable inside `PriceQuote`.
- `discountPercent`: the attribute mapped to a column.

The dots inside `name` are **attribute path separators** in the Java model, not SQL table/column separators.

## 5. Mapping the Map and Overriding Both Key and Value

This is the central example of the lesson. The `Product` entity owns a `Map` whose key and value are both embeddables:

~~~java
package com.example.persistence;

import jakarta.persistence.AttributeOverride;
import jakarta.persistence.AttributeOverrides;
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;
import java.util.HashMap;
import java.util.Map;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", nullable = false, unique = true, length = 40)
    private String sku;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "product_price_matrix",
        joinColumns = @JoinColumn(name = "product_id"),
        uniqueConstraints = @UniqueConstraint(
            name = "uq_product_market_channel",
            columnNames = {
                "product_id", "market_code", "sales_channel"
            }
        )
    )
    @AttributeOverrides({
        @AttributeOverride(
            name = "key.marketCode",
            column = @Column(
                name = "market_code", nullable = false, length = 12)
        ),
        @AttributeOverride(
            name = "key.salesChannel",
            column = @Column(
                name = "sales_channel", nullable = false, length = 20)
        ),
        @AttributeOverride(
            name = "value.amount",
            column = @Column(
                name = "amount",
                nullable = false,
                precision = 14,
                scale = 2)
        ),
        @AttributeOverride(
            name = "value.currencyCode",
            column = @Column(
                name = "currency_code", nullable = false, length = 3)
        ),
        @AttributeOverride(
            name = "value.rule.discountPercent",
            column = @Column(
                name = "discount_percent", precision = 5, scale = 2)
        )
    })
    private Map<MarketKey, PriceQuote> prices = new HashMap<>();

    protected Product() {
    }

    public Product(String sku) {
        this.sku = sku;
    }

    public Long getId() {
        return id;
    }

    public PriceQuote getPrice(MarketKey key) {
        return prices.get(key);
    }

    public void putPrice(MarketKey key, PriceQuote value) {
        if (key == null || value == null) {
            throw new IllegalArgumentException(
                "Map key and value must not be null");
        }
        prices.put(key, value);
    }

    public void removePrice(MarketKey key) {
        prices.remove(key);
    }
}
~~~

### Reading Each Annotation

| Annotation or Attribute | What Is It Targeting? | Result |
| --- | --- | --- |
| `@ElementCollection` | Map whose values are embeddables | Stores entries as a value collection owned by `Product` |
| `@CollectionTable(name = ...)` | Table storing the collection | `product_price_matrix` |
| `joinColumns = @JoinColumn(name = "product_id")` | FK from collection table back to `Product` | Column `product_id` |
| `name = "key.marketCode"` | `MarketKey.marketCode` attribute | Column `market_code` |
| `name = "key.salesChannel"` | `MarketKey.salesChannel` attribute | Column `sales_channel` |
| `name = "value.amount"` | `PriceQuote.amount` attribute | Column `amount` |
| `name = "value.currencyCode"` | `PriceQuote.currencyCode` attribute | Column `currency_code` |
| `name = "value.rule.discountPercent"` | `PriceQuote.rule.discountPercent` attribute | Column `discount_percent` |
| `uniqueConstraints = ...` | Map key pair must be unique per `Product` | Uniqueness metadata over the three columns |

Here the `prices` field uses **field access**, matching the placement of mapping annotations on fields. Both embeddables also place annotations on fields.

### Three Points to Remember

**First, `key.` and `value.` are the rules for selecting a side of the `Map`.** Even when both sides are embeddables, the provider must know which class is being overridden.

**Second, `@Column(name = "...")` specifies the new SQL column name, while `@AttributeOverride(name = "...")` specifies the Java attribute to override.** Swapping these two meanings breaks the mapping.

**Third, overrides are declared where the `Map` is declared.** They only change the mapping of `MarketKey` or `PriceQuote` within the `Product.prices` context, without altering any other place using those two embeddable classes.

## 6. Corresponding Physical Schema and Role of Constraints

An illustrative PostgreSQL DDL:

~~~sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(40) NOT NULL UNIQUE
);

CREATE TABLE product_price_matrix (
    product_id BIGINT NOT NULL,
    market_code VARCHAR(12) NOT NULL,
    sales_channel VARCHAR(20) NOT NULL,
    amount NUMERIC(14, 2) NOT NULL,
    currency_code VARCHAR(3) NOT NULL,
    discount_percent NUMERIC(5, 2),

    CONSTRAINT pk_product_price_matrix
        PRIMARY KEY (
            product_id, market_code, sales_channel
        ),

    CONSTRAINT fk_price_matrix_product
        FOREIGN KEY (product_id) REFERENCES products(id)
);
~~~

In this DDL:

- `product_id` ties each row to the right `Product` entity.
- `market_code` and `sales_channel` represent **the key**.
- `amount`, `currency_code`, and `discount_percent` represent **the value**.
- The three-column PK guarantees a `Product` cannot have two entries with the same key.
- The table has no separate PK per value object, since `PriceQuote` has no independent entity identity.

In the earlier JPA example, `@CollectionTable(uniqueConstraints = ...)` requested a **`UNIQUE`** constraint across the three columns for schema generation. The DDL here chooses a **`PRIMARY KEY`** over the same combination, so an extra duplicate `UNIQUE` constraint is unnecessary. Both designs can protect uniqueness, though they differ in metadata and schema management.

**Do not assume** declaring annotations alone ensures a running database has the right PK/FK/UNIQUE constraints. When schemas are managed via Flyway, Liquibase, or SQL migrations, the migrations themselves must establish the physical constraints.

### Why Include `product_id` in Uniqueness?

Two different products can both have prices for the same market and channel `(VN, ONLINE)`:

~~~text
product_id=101, market_code=VN, sales_channel=ONLINE
product_id=202, market_code=VN, sales_channel=ONLINE
~~~

These are two valid entries because they belong to **two `Map`s of two different `Product`s**. Placing `UNIQUE(market_code, sales_channel)` table-wide would wrongly block the second product. The right key scope is **within the owner's collection**, expressed by `(product_id, market_code, sales_channel)`.

### Nullability of Key Components

Key components should normally be constrained `NOT NULL` when every entry requires a complete key. A Java `Map` may permit null depending on implementation, yet an embedded key model in a database carries specific requirements for uniqueness, comparison, and FK/PK behavior.

If the business truly has an "unspecified market" state, model that state explicitly instead of implicitly using `NULL` as an uncontrolled key.

## 7. `key.` / `value.` Attribute Path Rules

When overriding via `@AttributeOverride` on a `Map` field:

~~~java
@AttributeOverride(
    name = "key.marketCode",
    column = @Column(name = "market_code"))
~~~

**The segment before the first dot** is the keyword selecting the side:

- `key`: the embeddable class used as the `Map` key.
- `value`: the embeddable class used as the `Map` value.

Remaining segments form the Java field/property path:

~~~text
key.marketCode
└── MarketKey.marketCode

value.currencyCode
└── PriceQuote.currencyCode

value.rule.discountPercent
└── PriceQuote.rule.discountPercent
~~~

### Common Path Mistakes

| Incorrect | Why Is It Wrong? | Correct in Example |
| --- | --- | --- |
| `name = "market_code"` | That is a DB column name, not a Java field name | `key.marketCode` |
| `name = "marketCode"` | Missing prefix distinguishing the key side in the `Map` | `key.marketCode` |
| `name = "value.marketCode"` | `marketCode` belongs to `MarketKey`, not `PriceQuote` | `key.marketCode` |
| `name = "key.currencyCode"` | `currencyCode` belongs to the value | `value.currencyCode` |
| `name = "value.discountPercent"` | The attribute resides inside the `rule` embeddable | `value.rule.discountPercent` |
| `name = "prices.key.marketCode"` | Do not prepend the `Map` field name inside an annotation already placed on that `Map` field | `key.marketCode` |
| `column = @Column(name = "value.amount")` | `value.amount` is a Java path, not the desired column name | `column = @Column(name = "amount")` |

When reading code, follow the generic type `Map<K, V>`: attributes inside `K` use `key.`, and attributes inside `V` use `value.`.

### When Key and Value Share the Same Field Name

Suppose both embeddables have a `code` attribute:

~~~java
@Embeddable
public class CodePart {
    private String code;

    protected CodePart() {
    }
}
~~~

A `Map` can use `Map<CodePart, CodePart>` if the key class implements appropriate `equals/hashCode`. Both sides share **the same class** yet require **two different columns**:

~~~java
@ElementCollection
@CollectionTable(
    name = "code_translations",
    joinColumns = @JoinColumn(name = "owner_id"))
@AttributeOverrides({
    @AttributeOverride(
        name = "key.code",
        column = @Column(name = "source_code")),
    @AttributeOverride(
        name = "value.code",
        column = @Column(name = "target_code"))
})
private Map<CodePart, CodePart> translations = new HashMap<>();
~~~

The `key.` / `value.` prefixes let JPA distinguish **two usages of the same embeddable**. Without overrides, both sides would default to column `code`, causing a column name conflict depending on mapping/provider.

## 8. Overriding Nested Embeddables on the Value Side

An `@Embeddable` can contain another embeddable. For example:

~~~text
Map<MarketKey, ShippingOffer>

ShippingOffer
  ├─ price
  └─ destination: Address
       ├─ city
       └─ postalCode
~~~

In this case:

~~~java
@AttributeOverrides({
    @AttributeOverride(
        name = "value.price",
        column = @Column(name = "offer_price")),
    @AttributeOverride(
        name = "value.destination.city",
        column = @Column(name = "ship_city")),
    @AttributeOverride(
        name = "value.destination.postalCode",
        column = @Column(name = "ship_postal_code"))
})
~~~

`value.destination` is the path navigating from the map value into its nested embeddable. No new entity is needed merely because the embeddable has multiple levels; basic attributes across all levels are stored as **columns in the same collection table**, unless the model is redesigned as a genuine entity association.

### Override on the Embeddable Class vs. at the Map Usage Site?

Annotations can be placed on `@Embedded` fields inside an embeddable to adjust a specific usage, yet when distinguishing **key/value inside a `Map`**, placing `@AttributeOverride` directly on the `Map` mapping with full prefixes makes intent much clearer.

If the same `ShippingOffer` is used in:

~~~java
@Embedded
private ShippingOffer defaultOffer;

@ElementCollection
private Map<MarketKey, ShippingOffer> offersByMarket;
~~~

the two sites can require different column names **without editing every annotation in `ShippingOffer`**. Overrides on `offersByMarket` affect only that `Map`'s context.

## 9. Distinguishing `@AttributeOverride` from `@AssociationOverride`

`@AttributeOverride` overrides the mapping **of basic attributes** inside an embeddable. However, an embeddable can also contain **an entity association**, such as a delivery option referencing a normalized `Country` entity.

Example embeddable used as a `Map` **value**:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.ManyToOne;

@Embeddable
public class DeliveryOption {

    @Column(name = "default_service_name")
    private String serviceName;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "default_country_id")
    private Country country;

    protected DeliveryOption() {
    }
}
~~~

Suppose `Country` is an entity with PK `Long id`. When mapping:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_delivery_options",
    joinColumns = @JoinColumn(name = "product_id"))
@MapKeyColumn(name = "option_code")
@AttributeOverride(
    name = "value.serviceName",
    column = @Column(name = "service_name"))
@AssociationOverride(
    name = "value.country",
    joinColumns = @JoinColumn(name = "country_id"))
private Map<String, DeliveryOption> deliveryOptions = new HashMap<>();
~~~

This snippet requires importing `ElementCollection`, `CollectionTable`, `MapKeyColumn`, `AttributeOverride`, `AssociationOverride`, `JoinColumn`, along with `Map` and `HashMap`.

**Key differences:**

- `value.serviceName` is a basic attribute, so it uses `@AttributeOverride`.
- `value.country` is a `@ManyToOne` association, so it uses `@AssociationOverride` to change the join column.
- The `country_id` column lives in the `product_delivery_options` collection table, serving as the FK to the `Country` table per the mapping.
- The `Map`'s `String` key is not an embeddable, so it uses `@MapKeyColumn(name = "option_code")` instead of `key.someAttribute`.

In JPA versions supporting to-one relationships inside embeddables used in element collections, this is a valid way to express a reference from each value to another entity. Do not arbitrarily place collection-valued `@OneToMany` or `@ManyToMany` relationships inside element-collection embeddables; adhere to JPA restrictions on relationship mappings inside embeddables.

### AssociationOverride Does Not Create a New Entity

`@AssociationOverride` only changes the **join metadata** of an existing association inside an embeddable. It does not turn `DeliveryOption` into an entity or create a separate entity table for `DeliveryOption`.

If `Map` values must have independent identity and lifecycle, consider `@OneToMany` or an appropriate association entity instead of stretching embeddables too far.

## 10. Basic Map Keys Use `@MapKeyColumn`

Not every `Map` key is an `@Embeddable`. For a simple `Map`:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_labels",
    joinColumns = @JoinColumn(name = "product_id"))
@MapKeyColumn(name = "locale_code", nullable = false, length = 16)
@Column(name = "label_text", nullable = false, length = 250)
private Map<String, String> labels = new HashMap<>();
~~~

A record might look like:

~~~text
product_id | locale_code | label_text
-----------+-------------+-----------------------
101        | vi-VN       | Sach hoc JPA
101        | en-US       | JPA Learning Book
~~~

Here:

- The key is `String`, so `@MapKeyColumn` selects column `locale_code`.
- The value is also `String`, so `@Column` selects column `label_text`.
- No `@AttributeOverride(name = "key....")` is needed because `String` **has no embedded attributes inside**.
- The natural uniqueness constraint is `(product_id, locale_code)`.

### Basic Key + Embeddable Value

Another `Map` uses `String` as the key and `PriceQuote` as the value:

~~~java
@ElementCollection
@CollectionTable(
    name = "prices_by_locale",
    joinColumns = @JoinColumn(name = "product_id"))
@MapKeyColumn(name = "locale_code", length = 16)
@AttributeOverrides({
    @AttributeOverride(
        name = "value.amount",
        column = @Column(name = "price_amount")),
    @AttributeOverride(
        name = "value.currencyCode",
        column = @Column(name = "price_currency"))
})
private Map<String, PriceQuote> pricesByLocale = new HashMap<>();
~~~

In this case, `key` is basic so it uses `@MapKeyColumn`, while fields inside `value` can still be overridden with the `value.` prefix. Since `PriceQuote` also contains `rule`, you can add an override for `value.rule.discountPercent` when renaming that column too.

## 11. Embeddable Key + Basic Value

The reverse case:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_stock_by_market",
    joinColumns = @JoinColumn(name = "product_id"))
@AttributeOverrides({
    @AttributeOverride(
        name = "key.marketCode",
        column = @Column(name = "market_code")),
    @AttributeOverride(
        name = "key.salesChannel",
        column = @Column(name = "sales_channel"))
})
@Column(name = "stock_quantity", nullable = false)
private Map<MarketKey, Integer> stockByMarket = new HashMap<>();
~~~

In this example:

- The key `MarketKey` is an embeddable, so it uses `key.marketCode` and `key.salesChannel`.
- The value `Integer` is a basic type, mapped with `@Column(name = "stock_quantity")`.
- There is no `value.amount` or `value.quantity`, because the value **is itself a basic value**, containing no persistent fields to override.

If stock quantities must tie into transactions, physical warehouses, reservations, and stock ledger history, a basic `Map` like this may be insufficient to model the domain. In that case, an `InventoryBalance` entity or ledger table with its own constraints and lifecycle is more appropriate.

## 12. Distinguishing `@MapKeyColumn`, `@MapKeyJoinColumn`, and `@MapKey(name = ...)`

In JPA, `Map` keys can come from **an independent column**, **a referenced entity**, or **an attribute of the value entity**. These three cases differ significantly.

| Mechanism | When to use? | Meaningful Example |
| --- | --- | --- |
| `@MapKeyColumn` | Map key is a basic type stored in one column | `Map<String, PriceQuote>` with `locale_code` |
| `@AttributeOverride(name = "key.x")` | Map key is an embeddable containing basic fields | `Map<MarketKey, PriceQuote>` |
| `@MapKeyJoinColumn` / `@MapKeyJoinColumns` | Map key is an entity stored via FK | Key is `Region` entity |
| `@MapKey(name = "someProperty")` | Key comes from an already-mapped attribute of the value entity | Using `ProductVariant.code` as the map key |

### 12.1. `@MapKeyJoinColumn` for Entity Keys

If the key is a `Region` entity identified by a foreign key, an appropriate mapping uses `@MapKeyJoinColumn(name = "region_id")`. In that case, the key is not an embeddable with a `regionCode` field inside the collection table; `region_id` references a `Region` entity row.

Do not use:

~~~java
@AttributeOverride(
    name = "key.regionCode",
    column = @Column(name = "region_id"))
~~~

as a substitute for `@MapKeyJoinColumn` if `key` is truly an entity. `@AttributeOverride` only applies to basic embedded attributes, not to creating entity map-key FKs.

### 12.2. `@MapKey(name = "...")` Deriving the Key from a Value Entity

For example, with a `ProductVariant` entity having field `variantCode`, the parent has:

~~~java
@OneToMany(mappedBy = "product")
@MapKey(name = "variantCode")
private Map<String, ProductVariant> variants = new HashMap<>();
~~~

This requires `ProductVariant` to have a persistent `variantCode` attribute and a properly mapped `product` association. The `Map` key takes **the value of the value entity's attribute** instead of an independent map-key column.

When `variantCode` changes, the provider does not necessarily reorganize the in-memory `Map`. The application must maintain synchronization rules and avoid mutating the attribute used as the key while the map is loaded.

### 12.3. When Values Are Entities, Do Not Use `@ElementCollection`

If a `Map` holds independent entities as values, the appropriate relationship is usually `@OneToMany` or `@ManyToMany`. `@ElementCollection` is for **basic and embeddable values**; it does not give map entries independent entity lifecycles.

Choosing basic, embeddable, or entity `Map` keys must follow the domain, rather than forcing `@AttributeOverride` onto every case.

## 13. Overrides Do Not Alter the Embeddable's Original Definition

Suppose `MarketKey` is also used in another entity:

~~~java
@Embedded
@AttributeOverrides({
    @AttributeOverride(
        name = "marketCode",
        column = @Column(name = "default_market")),
    @AttributeOverride(
        name = "salesChannel",
        column = @Column(name = "default_channel"))
})
private MarketKey defaultMarket;
~~~

On an `@Embedded` field **not inside a `Map`**, the override paths are:

~~~text
marketCode
salesChannel
~~~

On `Map<MarketKey, PriceQuote>`, the paths are:

~~~text
key.marketCode
key.salesChannel
~~~

The reason is not that `MarketKey` changed, but that there is **an extra level of `Map` context**. The `key.` or `value.` prefix tells JPA which side to enter before navigating to the embeddable's attribute.

This lets a single embeddable class be reused across multiple locations with context-specific column names without duplicating nearly identical Java classes just to change `@Column` annotations.

## 14. Which Changes Are Overrides vs. Map Structure Changes?

`@AttributeOverride` **overrides column metadata** for an existing basic attribute in an embeddable. It neither creates new Java attributes nor changes the semantic kind of the `Map`.

| Requirement | Approach |
| --- | --- |
| Rename `marketCode` column from `default_market_code` to `market_code` | `@AttributeOverride(name = "key.marketCode", column = ...)` |
| Change key column length | `@AttributeOverride` with `@Column(length = ...)` |
| Change precision/scale of an amount in value | `@AttributeOverride(name = "value.amount", column = @Column(precision=...,scale=...))` |
| Rename column inside nested embeddable | Path `value.rule.discountPercent` |
| Change join column of a to-one relationship inside value embeddable | `@AssociationOverride(name = "value.country", joinColumns = ...)` |
| Change table storing `Map` entries | `@CollectionTable(name = ...)` |
| Change FK from collection table to owning entity | `@CollectionTable(joinColumns = @JoinColumn(...))` |
| Change basic `Map` key column | `@MapKeyColumn` |
| Change `Map` value from embeddable to entity | Redesign relationship/lifecycle, not just an override |
| Add a brand-new attribute | Edit the embeddable class and schema, not just `@AttributeOverride` |

### Overrides Do Not Change Java Types

For example, `PriceQuote.amount` is `BigDecimal`. The annotation:

~~~java
@AttributeOverride(
    name = "value.amount",
    column = @Column(
        name = "amount",
        precision = 14,
        scale = 2))
~~~

sets the SQL column name and precision, without turning `amount` into a `String` in Java. If you need to transform data representation (e.g., `MonetaryAmount` into integer minor units), you may need an `AttributeConverter` or a different value object design, not just renaming columns.

## 15. Clarifying Access Type When Using Embeddables in Maps

In JPA, where mapping annotations are placed can depend on **field access** vs. **property access**. The earlier examples use field access:

~~~java
@Embeddable
public class MarketKey {
    @Column(name = "default_market_code")
    private String marketCode;
}
~~~

When `@AttributeOverride(name = "key.marketCode", ...)` is placed on the entity's `Map` field, the provider resolves `marketCode` as **a persistent attribute** of the embeddable under the applicable access rules.

If an embeddable is reused in contexts with differing access types, you can explicitly declare `@Access(AccessType.FIELD)` or `@Access(AccessType.PROPERTY)` where appropriate. Never mix annotations inconsistently on fields and getters.

**Note:** `name = "key.marketCode"` still uses **the Java model attribute name**, not the getter name `getMarketCode` and not the default SQL column name.

## 16. Map Keys Must Remain Stable When Using `HashMap`

Suppose:

~~~java
MarketKey key = new MarketKey("VN", "ONLINE");
prices.put(key, quote);
~~~

If `MarketKey` exposed a setter for `marketCode` and the application changed the key to `"SG"` **after putting it into `HashMap`**, the key object would sit in a bucket determined by the old hash code, causing `get()` or `remove()` to fail. That is already a Java data structure bug, even before the JPA provider has to update entry-identifying columns.

Therefore:

- Treat embeddables used as `Map` keys as **business-immutable value objects**.
- Do not expose public setters for key components unnecessarily.
- When a key must change, **remove the old entry and put a new entry** with a new key object.
- Check whether the new key collides with an existing entry's key.
- Do not use volatile attributes like stock quantity, price, or processing status as key components if they change frequently.

Example:

~~~java
public void movePrice(
        MarketKey oldKey,
        MarketKey newKey) {

    if (oldKey.equals(newKey)) {
        return;
    }

    if (!prices.containsKey(oldKey)) {
        throw new IllegalArgumentException("No price at old key");
    }

    if (prices.containsKey(newKey)) {
        throw new IllegalStateException("New key already has a price");
    }

    PriceQuote value = prices.remove(oldKey);
    prices.put(newKey, value);
}
~~~

This method is envisioned as a member of the `Product` entity. When the entity is managed and a transaction is active, the provider may synchronize the key change as `DELETE`/`INSERT` or another strategy depending on how it tracks the element collection. **Never assume a specific SQL count or execution order solely from `Map` operations.**

For business-key uniqueness requirements, the DB also needs appropriate `UNIQUE`/PK constraints to prevent two concurrent transactions from creating the same key.

## 17. Java Equivalence and Database Uniqueness

Suppose Java considers two keys equal when:

~~~java
new MarketKey("VN", "ONLINE")
new MarketKey("VN", "ONLINE")
~~~

are compared with `equals()`. However, the database may use a different collation:

~~~text
Java key A: ("vn", "online")
Java key B: ("VN", "ONLINE")
~~~

If Java is case-sensitive while the DB is case-insensitive per its collation/index, two keys can be **distinct in the Java `Map` yet collide under SQL `UNIQUE`**. Conversely, if the application normalizes codes before comparing while the DB enforces case-sensitive `UNIQUE` on raw strings, the database can accept rows the domain considers duplicates.

Approach:

1. Define an explicit canonicalization policy for key components (e.g., uppercasing ASCII codes with `Locale.ROOT` when domain-appropriate).
2. Apply the policy consistently before constructing embeddable keys.
3. Ensure DB unique constraints/indexes enforce the same comparison semantics.
4. Document handling of whitespace, nulls, Unicode, and externally supplied codes.

Example:

~~~java
import java.util.Locale;
import java.util.Objects;

private static String normalizeAsciiCode(String value) {
    String result = Objects.requireNonNull(value)
            .trim()
            .toUpperCase(Locale.ROOT);
    if (result.isEmpty()) {
        throw new IllegalArgumentException("Code must not be blank");
    }
    return result;
}
~~~

This rule illustrates **technical ASCII codes that the business allows normalizing**; do not apply it mechanically to personal names, natural text, or arbitrary international identifiers.

## 18. How Providers Manage the Lifecycle of Embeddable Maps

An `@ElementCollection` does not store each value as an independent entity with an `@Id`. Values are managed as **part of the owning entity's state**. When:

~~~java
Product product = em.find(Product.class, productId);

product.putPrice(
        new MarketKey("VN", "ONLINE"),
        new PriceQuote(
                new BigDecimal("199000.00"),
                "VND",
                new PriceRule(new BigDecimal("5.00"))));
~~~

runs inside a transaction and `product` is a managed entity, the provider detects collection changes and synchronizes them on flush/commit.

### 18.1. Replacing the Value at a Key

~~~java
product.putPrice(existingKey, newQuote);
~~~

In Java semantics, the entry at that key receives the new value. The provider may execute an `UPDATE`, `DELETE`/`INSERT`, or another sequence depending on implementation and collection state. Do not expect a `Map.put()` operation to always map to exactly one SQL `UPDATE`.

### 18.2. Removing an Entry

~~~java
product.removePrice(existingKey);
~~~

When synchronized, the row matching the owner and key must be removed from the collection table. There is no independent `PriceQuote` entity on which to call `em.remove(quote)` as with regular entities.

### 18.3. Deleting the Owner

When deleting `Product`, its element-collection rows belong to the owner's lifecycle and must be handled per mapping/provider. Deletion mechanics may combine JPA-issued SQL with database FK policies.

**Distinction:** An element collection is not a `@OneToMany` to independent entities; embedded values are not shared by identity across multiple owners.

### 18.4. Do Not Arbitrarily Replace the Entire Collection with a New Object

On a managed entity, replacing a persistent collection instance with a new `HashMap` can disrupt how the provider tracks changes, especially with proxies or persistent collection wrappers. Usually provide business methods updating the existing `Map` (controlled put/remove/clear), instead of exposing a setter that replaces the entire collection field.

## 19. Role of Uniqueness and Concurrency

Suppose `Product 101` does not yet have a price for key `("SG", "STORE")`. Two requests arrive simultaneously:

~~~text
Transaction A                          Transaction B
---------------------------            ---------------------------
Reads Map: key not found               Reads Map: key not found
put(("SG","STORE"), quoteA)            put(("SG","STORE"), quoteB)
flush/commit                           flush/commit
                 \                      /
                  \                    /
               UNIQUE(product_id, market_code, sales_channel)
                              |
              One conflicting write must be handled
~~~

An in-memory `Map` holds only one value per key, yet **two transactions have two separate persistence contexts**. Thus Java `Map.put()` or `containsKey()` checks cannot prevent concurrent duplicate writes.

Depending on needs:

- Protect uniqueness with actual PK/`UNIQUE` constraints in the DB.
- Catch constraint-related `PersistenceException`s and roll back failed transactions.
- Use optimistic locking on the owner with `@Version`, if the provider and collection-update pattern enforce version checks appropriately; verify your stack's behavior.
- Use pessimistic locking on the owner when business rules require serializing updates to the same `Map`.
- For idempotent operations, consider controlled DBMS native upserts while accounting for persistence context state.

If two requests concurrently edit the value of **the same existing key** without inserting a new row, a unique constraint will not prevent a **lost update**. That requires concurrency control over value updates, not just blocking duplicate key pairs.

## 20. Querying Maps in JPQL: KEY and VALUE

JPA provides query expressions to access `Map` entries at the entity level:

~~~java
List<Object[]> entries = em.createQuery(
        "SELECT KEY(p), VALUE(p) "
      + "FROM Product product JOIN product.prices p "
      + "WHERE product.id = :productId",
        Object[].class)
    .setParameter("productId", productId)
    .getResultList();
~~~

Each result row contains the key and value of an entry. In this example, the key is `MarketKey` and the value is `PriceQuote`.

In JPQL:

- `KEY(p)` references the key of the `Map` entry.
- `VALUE(p)` references the value of the `Map` entry.
- `p` is the identification variable from joining the `Map`.

Support for traversing deep into embeddable attributes inside query expressions—including paths through `KEY(p)`—can depend on the JPQL syntax supported by your spec/provider version; do not assume every complex nested expression is as portable as raw SQL.

**Do not confuse:** `key.` and `value.` in `@AttributeOverride(name = "...")` are **attribute-path conventions for mapping**, not column names or SQL syntax. The `KEY(...)`/`VALUE(...)` keywords in JPQL are **query expressions** evaluated when reading data; the two concepts are related yet serve different purposes.

### Reading Entry by Entry Instead of Loading the Whole Map

When a `Map` is very large, loading the entire collection just to find one price by key wastes memory and triggers unnecessary `SELECT`s. Use filtered queries by key/value, projections, or native SQL appropriate for your provider and database. The `(product_id, market_code, sales_channel)` columns indexed by the example's PK/`UNIQUE` constraint can accelerate single-entry lookups.

## 21. Distinguishing `@CollectionTable` and `@JoinTable`

Both annotations designate an auxiliary table, yet they apply to different models:

| Annotation | Applies to | Table typically holds |
| --- | --- | --- |
| `@CollectionTable` | `@ElementCollection` of basic/embeddable values | Owner FK and basic/embeddable collection columns |
| `@JoinTable` | Entity associations such as `@ManyToMany` or certain other associations | FKs of the associated entities |

With:

~~~java
@ElementCollection
@CollectionTable(
    name = "product_price_matrix",
    joinColumns = @JoinColumn(name = "product_id"))
private Map<MarketKey, PriceQuote> prices;
~~~

`PriceQuote` has no `@Entity` or PK, so it uses `@CollectionTable`.

With:

~~~java
@ManyToMany
@JoinTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id"),
    inverseJoinColumns = @JoinColumn(name = "tag_id"))
private Set<Tag> tags;
~~~

`Tag` is a separate entity linked via FKs between two entities, so it uses `@JoinTable`.

**Not every auxiliary table uses `@JoinTable`.** When a `Map` holds embedded values, `@CollectionTable` is the standard tool for selecting the table storing the collection's state.

## 22. Limitations and Design Decisions

### 22.1. Embedded Map Keys Should Not Hold Complex Association State

An embeddable key should generally consist of **basic, stable, value-comparable** attributes. This helps:

- Identify keys uniquely in Java and SQL.
- Implement clean `equals/hashCode`.
- Avoid loading other entities just to hash or compare keys.
- Reduce the risk of FK/ID changes mutating an entry's identity.

If a key is fundamentally a `Country` or `Region` entity with independent identity, consider an entity-keyed `Map` mapped with `@MapKeyJoinColumn` rather than stuffing entity references into an embeddable key unnecessarily.

### 22.2. Multi-Dimensional Value Objects May Need Their Own Entity

If `PriceQuote` starts needing change history, approvals, creator, identifier, version, and references from multiple places to the same quote, keeping it as an embeddable value in `@ElementCollection` may no longer fit the domain.

Then consider:

~~~text
Product (1) ---- (N) ProductPrice (N) ---- (1) Market
                       |
                       +-- @Id
                       +-- amount
                       +-- validFrom
                       +-- version
~~~

An independent `ProductPrice` entity can have `@ManyToOne` to `Product`, a surrogate or composite key, and uniqueness per market/channel/time. That is a **business model change**, not a matter of tweaking `@AttributeOverride`.

### 22.3. Keys Allowed to Repeat in the DB by Effective Date?

If the same owner and key can have **multiple price versions over time**, `Map<MarketKey, PriceQuote>` can only hold one value per key at a time in memory. It cannot represent both rows:

~~~text
product_id=101, market=VN, channel=ONLINE, valid_from=2027-01-01
product_id=101, market=VN, channel=ONLINE, valid_from=2027-02-01
~~~

as two entries of the same `Map` if the key only includes `market` and `channel`. You can extend the key with `validFrom` if the domain treats effective date as part of the key, or use a dedicated history entity.

Removing `UNIQUE` on the key while keeping `Map<MarketKey, PriceQuote>` leaves multiple DB rows impossible to represent consistently in a single Java `Map`.

### 22.4. Converters and Embedded Values

`@Convert` and `AttributeConverter` are helpful for specialized basic attributes (e.g., currency codes or value objects serialized into one column), yet distinguish:

- `@AttributeOverride`: changes **column metadata** of an already-mapped attribute.
- `@Convert`: changes **data representation** between Java and the database.
- `@AssociationOverride`: changes **join metadata** of an association inside an embeddable.

Do not use a converter merely to work around a column name collision in an embeddable.

## 23. Common Mapping Errors

| Error | Likely Consequence | Fix |
| --- | --- | --- |
| Writing `name = "marketCode"` for an embedded key in a `Map` | Fails to target the key side under `Map` rules | Use `key.marketCode` |
| Writing `name = "value.marketCode"` when the field is on `MarketKey` | Provider looks up the attribute on the wrong side | Use `key.marketCode` |
| Using DB column name instead of Java field name in `name` | Override does not match attribute | `name = "value.amount"` and `column.name = "amount"` |
| Forgetting `rule.` in a nested embeddable | Override does not reach the actual field | Use `value.rule.discountPercent` |
| Using `@MapKeyColumn` for a multi-field embeddable key | Cannot describe individual key components | Use `@AttributeOverrides` with `key.*` |
| Using `@AttributeOverride` to change the FK of a `@ManyToOne` in the value | Wrong metadata type | Use `@AssociationOverride` |
| Treating `@CollectionTable.joinColumns` as map key columns | Mixes owner FK with key–value mapping | Distinguish `product_id` from `market_code` |
| Placing `UNIQUE(market_code, sales_channel)` across the whole collection table | Blocks two `Product`s from sharing the same key | Include owner FK in `UNIQUE`/PK scope |
| Missing DB constraints | Concurrent inserts can create duplicate entries | Add PK/`UNIQUE` via migrations |
| Mutating a field on a key object already in `HashMap` | Hash code changes, lookup fails | Keep keys immutable; remove and put a new key |
| Key equality differs from DB comparison rules | Distinct in Java `Map` yet collide in DB, or vice versa | Align canonicalization/collation |
| Expecting `@Column` on embeddable to rename itself per usage | Column name collision on reuse/nesting | Override at the `Map` site |
| Using `@ElementCollection` for entity-valued `Map` values | Wrong lifecycle/collection mapping | Use appropriate entity association |
| Storing multiple rows per key while mapping to a single-value `Map` | No one-to-one entry representation | Widen key or create a history entity |
| Relying only on `containsKey()` to prevent duplicates | Race conditions between transactions | DB uniqueness + conflict handling |
| Migration differs from annotation column names | Runtime SQL errors | Synchronize schema and JPA mappings |

## 24. Process for Designing a Map with Embedded Keys/Values

A useful checklist for new requirements:

1. **Identify the owner:** Which entity owns the `Map`? What is its PK?
2. **Define key semantics:** How many components form a key, and are they truly stable?
3. **Define value semantics:** Is the value purely embedded state, or does it have its own identity/lifecycle?
4. **Choose the Java type:** `Map<Basic, Basic>`, `Map<Embeddable, Embeddable>`, or a `Map` involving entities?
5. **Choose the collection mapping:** `@ElementCollection + @CollectionTable` for basic/embeddable values; other associations when values are entities.
6. **Design owner FK column names:** Typically via `@CollectionTable(joinColumns=...)`.
7. **List key and value attributes:** Determine exact Java paths, including nested embeddables.
8. **Declare overrides at the Map usage site:** `key.foo`, `value.bar`, `value.nested.baz`.
9. **Declare association overrides if the value has to-one links:** Never misuse attribute overrides for entity FKs.
10. **Design uniqueness and `NOT NULL`:** Usually owner FK + all key columns.
11. **Align equality and canonicalization:** Java keys and DB must treat the same values as equivalent.
12. **Define update operations:** Put value, remove entry, change key via remove/put, and handle concurrent writes.
13. **Ensure schema migrations match mappings:** Column names, precision, lengths, FKs, PK/`UNIQUE`, and indexes.
14. **Review model limits:** History, versioning, multi-valued keys, or shared values may require a separate entity.

These steps separate two classes of problems: **embeddable override mapping mistakes** and **key/value designs that do not fit the domain**. You cannot fix the second class just by renaming columns.

## 25. Practice Exercises

### Exercise 1 — Overriding Key Fields

Given:

~~~java
@Embeddable
class LocaleChannelKey {
    private String locale;
    private String channel;
}
~~~

And:

~~~java
Map<LocaleChannelKey, PriceQuote> quotes;
~~~

You want the two columns named `locale_code` and `channel_code`. Which paths are needed inside `@AttributeOverride(name = "...")`?

**Hint:** `key.locale` and `key.channel`. The column names `locale_code` and `channel_code` go inside `@Column(name = "...")`.

### Exercise 2 — Overriding Embedded Values

`PriceQuote` has `amount` and `currencyCode`. You want the collection table columns named `sale_amount` and `sale_currency`. How should you declare them?

**Hint:** Use `@AttributeOverride(name = "value.amount", column = @Column(name = "sale_amount"))` and similarly for `value.currencyCode`.

### Exercise 3 — Nested Embeddables

Value `DeliveryOption` has `address: Address`; `Address` contains `postalCode`. The desired column name is `delivery_postal_code`.

**Hint:** `@AttributeOverride(name = "value.address.postalCode", column = @Column(name = "delivery_postal_code"))`.

### Exercise 4 — Basic Key, Embeddable Value

With `Map<String, PriceQuote>`, the `String` key is a market code stored in column `market_code`. Should you write `key.marketCode`?

**Hint:** No. Because the key is a basic type, use `@MapKeyColumn(name = "market_code")`. Fields inside the value still use `value.*` when overridden.

### Exercise 5 — Relationship Inside Value

Value `DeliveryOption` contains `@ManyToOne Country country`. Change the join column from `default_country_id` to `shipping_country_id`.

**Hint:** Use `@AssociationOverride(name = "value.country", joinColumns = @JoinColumn(name = "shipping_country_id"))`, not `@AttributeOverride`.

### Exercise 6 — Uniqueness Scope

The `product_price_matrix` table has `(VN, ONLINE)` for both `Product 101` and `Product 202`. Is this a duplicate-entry violation to block?

**Hint:** No, because the `Map`s belong to two different owners. The proper constraint includes `(product_id, market_code, sales_channel)`.

### Exercise 7 — Mutable Keys

An application calls `put(key, quote)` and then mutates `key.marketCode` from `VN` to `SG`. Why can `HashMap.get(key)` and JPA mapping break?

**Hint:** The hash code changes after the key is already inside the `Map`; the provider also needs to identify old/new entries. Keep keys immutable, and re-key by removing the old key and putting a new key.

### Exercise 8 — Price History by Date

A product has multiple prices for the same market/channel across different effective dates. Does the current `Map<MarketKey, PriceQuote>` represent all versions simultaneously?

**Hint:** Not if `MarketKey` only includes market and channel. You can extend the key with effective date or model a history entity depending on business rules.

### Exercise 9 — Same `code` Field on Both Sides

A `Map` uses the same `CodePart` embeddable for both key and value, and both have a `code` field. How do you distinguish source and target columns?

**Hint:** `key.code` maps to column `source_code`, and `value.code` maps to column `target_code`.

### Exercise 10 — Concurrent Updates

Two transactions both `put` prices for the same key on `Product 101`. Can you rely on `Map.put()` in each transaction to guarantee the database never gets two conflicting rows?

**Hint:** No. You need `UNIQUE`/PK in the database and concurrency handling; when both edit the same key's value, you must also guard against lost updates.

## Conclusion

**Overriding attributes of embedded keys and values in a Map is about mapping the right Java attribute to the right SQL column at the specific embeddable usage site.** In `@ElementCollection Map<K,V>`, the path `key.fieldName` points to a field on the embeddable key; `value.fieldName` points to a field on the embeddable value. For nested embeddables, use paths such as `value.rule.discountPercent`. The name inside `@AttributeOverride(name = ...)` is the Java attribute path; the SQL column name belongs inside `@Column(name = ...)`.

`@CollectionTable` selects the table and FK to the owner, `@MapKeyColumn` handles basic keys, and `@AssociationOverride` changes join mappings for relationships inside embedded values. They solve distinct layers of problems and must not be used interchangeably.

From a design standpoint, a persistent `Map` also requires **keys with stable equality**, a schema enforcing **uniqueness by owner + key**, and clear rules for key changes, value updates, history, and concurrent writes. Once values or links acquire independent identity and lifecycle, consider migrating to an entity rather than forcing everything into an embeddable `Map`. Consistency across **the Java object graph, JPA metadata, and real SQL constraints** is what makes a mapping correct and durable.
