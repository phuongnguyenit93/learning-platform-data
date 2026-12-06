# `@ElementCollection` for Value Collections Without Independent Entity Identity

In the Hibernate/Jakarta Persistence data model, not every element stored in a separate table needs to become an `@Entity`. A product has multiple search tags, a customer has multiple shipping addresses, a document has a list of keywords, or an object has a set of `key → value` attributes: these elements are typically **identified by their value and the context of the owning object**, without needing a separate entity identifier.

**`@ElementCollection`** is the standard Jakarta Persistence mechanism for **collections of basic types or embeddable types**. Hibernate, acting as the persistence provider, maps such a collection to a **collection table**, linking the rows via a foreign key to the owning entity.

This lesson focuses on when to use `@ElementCollection`, table structure, how to map `Set`, `List`, `Map`, `@Embeddable`, ordering and map keys, operational lifecycle, lazy loading, performance, and signs indicating when `@OneToMany` should be used instead.

## 1. Meaning of "values without independent entity identity"

Compare the two concepts:

- **Entity:** has a stable identity, usually `@Id`; two entities with identical attributes can still be two distinct business objects. An entity can be found, referenced, updated, or deleted independently.
- **Value:** is primarily defined by its constituent attributes. Two values with identical content are generally considered equivalent; their lifecycle is bound to the entity containing them.

Example:

```text
Product (entity)
  id = 42
  sku = "MOUSE-001"
  tags = {"wireless", "office", "ergonomic"}

"wireless" is a value in the tag set of Product 42.
No Tag entity with a separate ID is needed just to record this string.
```

A relational table may still be necessary to store multiple elements:

```text
products                           product_tags
+----+-----------+                 +------------+-----------+
| id | sku       |                 | product_id | tag       |
+----+-----------+                 +------------+-----------+
| 42 | MOUSE-001 |---------------> | 42         | wireless  |
|    |           |---------------> | 42         | office    |
|    |           |---------------> | 42         | ergonomic |
+----+-----------+                 +------------+-----------+
                                   FK to products.id
```

**Having a separate table does not mean having a separate entity.** `product_tags` is a table storing values belonging to `Product`, while only `Product` is identified by `@Id` and has an entity persistence context entry. Tag rows do not support `EntityManager.find(Tag.class, ...)`, because they are not `Tag` entities.

### 1.1. Suitable and unsuitable scenarios

| Data | Is `@ElementCollection` usually suitable? | Reason |
| --- | --- | --- |
| `Set<String>` tags/keywords | Yes | Simple strings belonging to one entity |
| `List<String>` short instruction steps | Yes, if ordering is mapped | Elements are values; order belongs to owner |
| `Set<Address>` addresses of type `@Embeddable` | Yes, if addresses have no separate identity | Stores multiple groups of columns for the same owner |
| `Map<String, String>` small optional attributes | Yes | Each key/value belongs to owner |
| `List<OrderLine>` order lines with ID, status, audit, independent relationships | Usually not | Consider `@OneToMany` with `OrderLine @Entity` |
| Shared `Tag` catalog across millions of products with its own metadata | Usually not | Consider `Tag @Entity` and a join table |
| Millions of event logs needing independent search/pagination | Not recommended | Should be modeled as a dedicated entity/table |

The key criterion is **the identity and lifecycle of the element**, not the size of the Java class or whether SQL needs a `JOIN`.

## 2. Basic annotation structure

```java
@ElementCollection
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag")
private Set<String> tags = new HashSet<>();
```

The four components serve different roles:

| Annotation | Role |
| --- | --- |
| `@ElementCollection` | Marks a collection of basic or embeddable values |
| `@CollectionTable` | Specifies the table storing collection values |
| `@JoinColumn` inside `@CollectionTable` | Specifies the FK from the collection table to the owning entity's table |
| `@Column` | Specifies the column holding the **basic value** in the collection table |

If elements are `@Embeddable`, the inner columns come from the embeddable's fields; `@AttributeOverride` can be used to customize column names or characteristics.

`@ElementCollection` belongs to the `jakarta.persistence.*` package in modern Jakarta Persistence versions. The Java examples below use **field access**: mapping annotations are placed directly on fields; if an entity chooses property access, place corresponding annotations on getters according to JPA access rules.

## 3. Complete example: `Set<String>` of product tags

```java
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

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "products")
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "sku", length = 80, nullable = false, unique = true)
    private String sku;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "product_tags",
        joinColumns = @JoinColumn(name = "product_id")
    )
    @Column(name = "tag", nullable = false, length = 60)
    private Set<String> tags = new HashSet<>();

    protected Product() {
        // No-arg constructor for JPA.
    }

    public Product(String sku) {
        this.sku = Objects.requireNonNull(sku);
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public Set<String> getTags() {
        return Collections.unmodifiableSet(tags);
    }

    public void addTag(String tag) {
        String normalized = Objects.requireNonNull(tag).trim();
        if (normalized.isEmpty() || normalized.length() > 60) {
            throw new IllegalArgumentException("Invalid tag");
        }
        tags.add(normalized);
    }

    public void removeTag(String tag) {
        tags.remove(tag);
    }
}
```

Notable points:

1. `Product` is an entity with `@Id`; each `String` in `tags` **does not have** `@Id`.
2. `Set<String>` represents a set of unique values according to `String.equals()`.
3. `@CollectionTable` describes the owner–value linking table.
4. `@Column(name = "tag")` defines the column holding the string; `@Column` here does **not** apply to the `products` table.
5. The getter exposes only an unmodifiable view; mutations go through domain methods to normalize data. Hibernate still operates on the `tags` field because field access is used.
6. Initializing the collection gives a new object an empty set instead of `null`. Once the entity is managed, Hibernate may replace the collection implementation with a provider wrapper.

Example corresponding DDL in PostgreSQL:

```sql
CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    sku VARCHAR(80) NOT NULL UNIQUE
);

CREATE TABLE product_tags (
    product_id BIGINT NOT NULL,
    tag VARCHAR(60) NOT NULL,

    CONSTRAINT pk_product_tags PRIMARY KEY (product_id, tag),
    CONSTRAINT fk_product_tags_product FOREIGN KEY (product_id)
        REFERENCES products(id)
);
```

This is an **intentionally designed schema**, not a claim that Hibernate will automatically generate these exact constraint names and PKs across all dialects. The composite key `(product_id, tag)` ensures one product cannot have two rows storing the same tag; this aligns with `Set` semantics. In systems with case sensitivity or Unicode/accent normalization, check the database collation rules to ensure consistency with Java.

### 3.1. Persisting the product and tags

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityTransaction;

EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = new Product("MOUSE-001");
    product.addTag("wireless");
    product.addTag("office");

    em.persist(product);

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

`emf` is a configured `EntityManagerFactory`. The example uses **resource-local** transactions in Java SE; with Spring `@Transactional` or JTA environments, transactions are typically managed by the infrastructure.

Illustrative SQL:

```sql
INSERT INTO products (sku) VALUES ('MOUSE-001');
-- DB generates product ID = 42

INSERT INTO product_tags (product_id, tag)
VALUES (42, 'wireless');

INSERT INTO product_tags (product_id, tag)
VALUES (42, 'office');
```

The actual statement order, batching, and timing of ID assignment depend on the key generation strategy, flush mode, and Hibernate version. What matters is that values are persisted **following the owning entity's lifecycle**, without calling `em.persist("wireless")`.

## 4. Default mapping conventions and why explicit naming is better

Jakarta Persistence defines rules to infer the collection table name, join column, and value column if detailed configuration annotations are omitted. However, generated DDL names can also be influenced by Hibernate/framework **physical naming strategies**.

Shortened example:

```java
@ElementCollection
private Set<String> tags = new HashSet<>();
```

The provider can infer the table name from the entity and attribute name, the join column from the owner's primary key, and the value column from `tags`. Yet when the database must be migrated with Flyway/Liquibase or shared with other applications, **do not guess column names**. Declare them explicitly:

```java
@ElementCollection
@CollectionTable(
    name = "product_tags",
    joinColumns = @JoinColumn(name = "product_id")
)
@Column(name = "tag", length = 60)
private Set<String> tags = new HashSet<>();
```

With a composite primary key on the owning entity, `@CollectionTable` may need **multiple `@JoinColumn`s**; the FK columns in the collection table must reference the owner's key components accurately. Do not use a single `JoinColumn` assuming the owner always has a single `Long` ID.

## 5. Collections of `@Embeddable`: each element has multiple values

A shipping address may include `street`, `city`, and `postalCode` without necessarily needing an `address_id` or an independent lifecycle. That is the case for **`@Embeddable` inside `@ElementCollection`**.

### 5.1. Value type `PostalAddress`

```java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;

import java.util.Objects;

@Embeddable
public class PostalAddress {

    @Column(name = "street", length = 160, nullable = false)
    private String street;

    @Column(name = "city", length = 80, nullable = false)
    private String city;

    @Column(name = "postal_code", length = 20, nullable = false)
    private String postalCode;

    protected PostalAddress() {
    }

    public PostalAddress(String street, String city, String postalCode) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
        this.postalCode = Objects.requireNonNull(postalCode);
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

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof PostalAddress that)) return false;
        return street.equals(that.street)
            && city.equals(that.city)
            && postalCode.equals(that.postalCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode);
    }
}
```

This is a value object, so `equals()`/`hashCode()` compare by constituent fields. There is no `@Entity` or `@Id` inside. Values are set at construction and no setters are exposed, reducing the risk of mutating an object already inside a `Set`.

### 5.2. Owner storing multiple addresses

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.Table;

import java.util.Collections;
import java.util.HashSet;
import java.util.Objects;
import java.util.Set;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_addresses",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    private Set<PostalAddress> addresses = new HashSet<>();

    protected Customer() {
    }

    public Set<PostalAddress> getAddresses() {
        return Collections.unmodifiableSet(addresses);
    }

    public void addAddress(PostalAddress address) {
        addresses.add(Objects.requireNonNull(address));
    }

    public void removeAddress(PostalAddress address) {
        addresses.remove(address);
    }
}
```

`PostalAddress` is stored as **columns** in the collection table:

```sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY
);

CREATE TABLE customer_addresses (
    customer_id BIGINT NOT NULL,
    street VARCHAR(160) NOT NULL,
    city VARCHAR(80) NOT NULL,
    postal_code VARCHAR(20) NOT NULL,
    CONSTRAINT fk_customer_addresses_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id)
);
```

An address does not exist as an independent JPA entity. When the customer is deleted via normal entity lifecycle mechanisms, Hibernate synchronizes the removal of the collection's values; depending on database setup, the FK may also declare `ON DELETE CASCADE`.

### 5.3. `@AttributeOverride` when different column names are needed

If the same `PostalAddress` is used in multiple places, column names can differ:

```java
@ElementCollection
@CollectionTable(
    name = "customer_delivery_points",
    joinColumns = @JoinColumn(name = "customer_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "street",
        column = @Column(name = "delivery_street", length = 160, nullable = false)
    ),
    @AttributeOverride(
        name = "city",
        column = @Column(name = "delivery_city", length = 80, nullable = false)
    ),
    @AttributeOverride(
        name = "postalCode",
        column = @Column(name = "delivery_postal_code", length = 20, nullable = false)
    )
})
private Set<PostalAddress> deliveryPoints = new HashSet<>();
```

`@AttributeOverride(name = "postalCode")` uses **the Java attribute name of the embeddable**, not `postal_code` from the schema. The column specified in `@Column(name=...)` is the SQL name. Thus, the same value type can be reused across different tables/columns without turning it into an entity.

## 6. How do `Set`, `List`, `Collection`, and `Map` differ?

`@ElementCollection` can be used with supported JPA collection interfaces: `Collection`, `Set`, `List`, `Map`. **Choose the interface according to domain semantics**, because it affects duplicates, ordering, keys, and how Hibernate persists updates.

| Java type | Application semantics | Persistence considerations |
| --- | --- | --- |
| `Set<E>` | Disallows duplicates per `equals()`/`hashCode()` | Stable equality; consider UNIQUE in the DB |
| `List<E>` | Ordered in Java, may contain duplicate values | To persist ordering reliably, use `@OrderColumn` or an appropriate ordering rule |
| `Collection<E>` | Makes no guarantee of uniqueness or position | Hibernate may use bag semantics depending on mapping |
| `Map<K,V>` | Each key maps to a value | Configure key column with `@MapKeyColumn` or appropriate key mapping |

JPA generally allows using `HashSet`, `ArrayList`, `HashMap` to **initialize before the entity is managed**, but persistent fields should be declared with the interface (`Set`, `List`, `Map`). Hibernate usually replaces the collection with its own implementation to detect changes and perform lazy loading.

### 6.1. A `Set` does not automatically create UNIQUE in the database

In Java memory:

```java
Set<String> tags = new HashSet<>();
tags.add("office");
tags.add("office");

System.out.println(tags.size()); // 1
```

Yet an SQL table only prevents duplicates via **actual constraints in the database**. If data can be written by scripts or other applications, an appropriate PK/UNIQUE is needed, such as `(product_id, tag)`. Collation, whitespace, and casing can cause the database's definition of duplicate to differ from Java's; normalize and design constraints under a unified rule.

## 7. `List` and ordering: `@OrderColumn` vs. `@OrderBy`

A common mistake is seeing `List<String>` and assuming **element positions are always preserved after reloading**. In Hibernate, a `List` without an index column may be managed with bag semantics; relational databases inherently **have no natural row order**. When the domain requires explicit positioning, declare it.

### 7.1. `@OrderColumn`: persisting each element's position

```java
@ElementCollection
@CollectionTable(
    name = "recipe_steps",
    joinColumns = @JoinColumn(name = "recipe_id")
)
@OrderColumn(name = "step_position")
@Column(name = "instruction", length = 300, nullable = false)
private List<String> steps = new ArrayList<>();
```

Corresponding table:

```sql
CREATE TABLE recipe_steps (
    recipe_id BIGINT NOT NULL,
    step_position INTEGER NOT NULL,
    instruction VARCHAR(300) NOT NULL,
    PRIMARY KEY (recipe_id, step_position),
    FOREIGN KEY (recipe_id) REFERENCES recipes(id)
);
```

Illustrative data:

| `recipe_id` | `step_position` | `instruction` |
| ---: | ---: | --- |
| 9 | 0 | Wash ingredients |
| 9 | 1 | Cut into pieces |
| 9 | 2 | Cook for 10 minutes |

`@OrderColumn` is a **column managed by the persistence provider**; by default positions start at `0`, contiguous. It is not a field of the `String` object. When inserting/removing in the middle of a `List`, Hibernate may need to update the positions of many rows. This is the cost traded for **persistent index-based ordering**.

```java
steps.add(1, "Heat the pan");
```

After this operation, Hibernate needs to resynchronize the positions of the subsequent steps. Avoid using very long lists with frequent reordering if every change generates many SQL updates.

### 7.2. `@OrderBy`: sorting by a stored attribute

With `@Embeddable`, you might want to sort addresses by city:

```java
@ElementCollection
@CollectionTable(
    name = "customer_addresses",
    joinColumns = @JoinColumn(name = "customer_id")
)
@OrderBy("city ASC, street ASC")
private List<PostalAddress> addresses = new ArrayList<>();
```

`@OrderBy` requests **sorting by attribute values** when retrieving. It does not maintain a position column for drag-and-drop or `list.add(index, ...)`. If the city changes, the order on reload may change.

| Criterion | `@OrderColumn` | `@OrderBy` |
| --- | --- | --- |
| Used for | Business positional order defined by index | Order derived from existing values |
| Extra column | Yes, e.g. `step_position` | Not required |
| Updates automatically when moving elements | Yes, provider maintains order | Does not retain "drag-and-drop order"; re-sorts by value |
| Examples | Recipe steps, priority list | Addresses by city, labels alphabetically |

Per the specification, **you should not combine `@OrderBy` with `@OrderColumn` on the same collection**. Also distinguish JPA's `@OrderBy` from Hibernate-specific ordering annotations.

### 7.3. Bags and duplicate values

`List<String>` can contain:

```text
["repeat", "repeat", "finish"]
```

Without an index or separate row key, the two `"repeat"` strings are indistinguishable in the DB and the provider may not identify which specific row to delete. With bag semantics, Hibernate may handle changes by deleting many or all collection rows and reinserting them. With `@OrderColumn`, each element is distinguished by position; however, inserting/removing in the middle incurs work updating affected indexes.

Choose `Set` if elements are genuinely unique; choose `List` with `@OrderColumn` if ordering is required; and if each row needs independent updates with a stable ID, consider `@Entity`.

## 8. `Map<String, String>` and `@MapKeyColumn`

A set of product properties might look like:

```text
{
  "color": "black",
  "connection": "bluetooth",
  "warranty": "12 months"
}
```

These are key–value pairs belonging to the product, not necessarily independent entities.

```java
@ElementCollection
@CollectionTable(
    name = "product_properties",
    joinColumns = @JoinColumn(name = "product_id")
)
@MapKeyColumn(name = "property_key", length = 80)
@Column(name = "property_value", length = 200)
private Map<String, String> properties = new HashMap<>();
```

Sample table:

```sql
CREATE TABLE product_properties (
    product_id BIGINT NOT NULL,
    property_key VARCHAR(80) NOT NULL,
    property_value VARCHAR(200),
    PRIMARY KEY (product_id, property_key),
    FOREIGN KEY (product_id) REFERENCES products(id)
);
```

Here:

- `product_id` is the FK to the owning entity.
- `property_key` holds the `Map` **key**.
- `property_value` holds the `Map` **value**.
- `(product_id, property_key)` is a composite key designed around the uniqueness of a key in one product's map.

Operations:

```java
product.getProperties().put("color", "black");
product.getProperties().put("color", "white"); // Replaces value for the same key.
product.getProperties().remove("warranty");
```

In a production entity, expose methods like `setProperty()`/`removeProperty()` rather than directly returning a freely mutable map; the snippet above only illustrates Java `Map` semantics.

### 8.1. A map key is not an entity ID

`@MapKeyColumn` specifies the key column of a basic-keyed map; it does not create an independent `Property` entity. An element may be identified in the table by `(owner_id, property_key)`, but that is a **database row key**, not synonymous with having `@Id`, `EntityManager.find(Property.class, ...)`, or an independent entity lifecycle.

### 8.2. Maps with `@Embeddable` values

```java
@ElementCollection
@CollectionTable(
    name = "shop_contact_by_locale",
    joinColumns = @JoinColumn(name = "shop_id")
)
@MapKeyColumn(name = "locale_tag", length = 15)
@AttributeOverrides({
    @AttributeOverride(
        name = "phone",
        column = @Column(name = "phone_number", length = 30)
    ),
    @AttributeOverride(
        name = "email",
        column = @Column(name = "email_address", length = 150)
    )
})
private Map<String, ContactInfo> contactByLocale = new HashMap<>();
```

`ContactInfo` here is assumed to be an `@Embeddable` with two attributes `phone` and `email`. When the value is an embeddable, the value columns come from that class's mapping, while keys like `"vi-VN"` and `"en-US"` live in `locale_tag`.

Jakarta Persistence determines whether a Map uses **`@ElementCollection` or `@OneToMany`/`@ManyToMany` primarily by the type of the map's value**: if the value is basic/embeddable, `@ElementCollection` can be used; if the value is an entity, use the corresponding entity relationship mapping.

## 9. Enums and other basic types

Collections of enums are often a great fit for element collections:

```java
public enum SupportedChannel {
    EMAIL, SMS, PUSH
}
```

```java
@ElementCollection
@CollectionTable(
    name = "notification_channels",
    joinColumns = @JoinColumn(name = "preference_id")
)
@Enumerated(EnumType.STRING)
@Column(name = "channel", nullable = false, length = 20)
private Set<SupportedChannel> channels =
    EnumSet.noneOf(SupportedChannel.class);
```

On a new entity, `EnumSet` can be an appropriate Java structure; once Hibernate manages the entity, the provider may use its own collection wrapper. If you want to avoid implementation assumptions, initializing with `new HashSet<>()` works as well.

`EnumType.STRING` stores the enum constant name like `"EMAIL"`. Avoid `EnumType.ORDINAL` in persisted data if inserting/reordering enum constants could cause legacy data to be misinterpreted as different values. When strict backward compatibility is needed, use stable codes and a converter/schema according to your system's policy.

Other basic types can be stored via corresponding mappings, such as `Integer`, `BigDecimal`, `LocalDate`, `UUID`, or types supported through converters. Choose JDBC/SQL types and precision/scale appropriate to the data; in particular, **never default to `double` for monetary amounts**.

### 9.1. `AttributeConverter` inside an element collection

If a value type is represented in the database as a scalar, `AttributeConverter<X, Y>` or `@Convert` can be used depending on mapping. This **does not turn each element into an entity**; it only changes how conversion between the Java type and SQL column happens. Avoid writing a converter that serializes the entire collection into a single string and then expecting Hibernate to query individual elements like a collection table: that is a different storage model.

## 10. Data lifecycle: the owner manages the elements

`@ElementCollection` does not have `cascade` or `orphanRemoval` attributes like an entity relationship. It is a collection of values **owned by the owner**; adding or removing values is synchronized along with the entity's lifecycle while the owner is managed.

Product update example:

```java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product = em.find(Product.class, 42L);
    if (product == null) {
        throw new IllegalArgumentException("Product not found");
    }

    product.addTag("sale");
    product.removeTag("office");

    tx.commit(); // Hibernate tracks collection changes and flushes.
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

Logical result:

```text
Before: {"wireless", "office"}
After:  {"wireless", "sale"}
```

Hibernate may emit SQL such as:

```sql
DELETE FROM product_tags
WHERE product_id = 42 AND tag = 'office';

INSERT INTO product_tags(product_id, tag)
VALUES (42, 'sale');
```

**The SQL above is just an easy-to-understand model**, not a guarantee that Hibernate will always emit those exact two statements. Depending on collection type, row identifiability, database constraints, and version, Hibernate may delete/reinsert multiple rows to sync changes.

### 10.1. Removing an element

```java
product.removeTag("wireless");
```

There is no `EntityManager.remove(tag)`; `"wireless"` is a `String`, not an entity.

### 10.2. Deleting the owner

```java
em.remove(product);
```

In normal entity removal lifecycle, Hibernate handles collection data belonging to the owner so no orphan child rows remain before/after the owner delete, depending on SQL plan, constraints, and configuration. Database foreign key `ON DELETE CASCADE` can be used as needed, but **do not assume Hibernate's default DDL always generates `ON DELETE CASCADE`**.

**Bulk JPQL deletes or native SQL deletes** differ from `em.remove(entity)`: those mechanisms can bypass persistence context collection-sync lifecycle, leading to FK violations if the schema lacks an appropriate mechanism. Verify specific behavior when using bulk operations.

### 10.3. Replacing the entire collection

On a managed entity, arbitrarily reassigning the field to `new HashSet<>()` can cause Hibernate to lose its tracked wrapper or generate excessive SQL. It is generally better to provide a method that replaces the contents of the existing collection:

```java
public void replaceTags(Set<String> newTags) {
    Objects.requireNonNull(newTags);
    tags.clear();
    for (String tag : newTags) {
        addTag(tag);
    }
}
```

This expresses domain intent and keeps the collection field tracked by the provider. **It does not mean `clear() + addAll()` is always SQL-optimal**; if the collection is large, measure the cost and consider another data model.

## 11. Mutable embeddables, `Set`, and equality

A `Set<PostalAddress>` requires stable equality. Modifying fields participating in `equals/hashCode` **after the element is already in a `HashSet`** can cause `remove()` or `contains()` to behave unexpectedly.

Dangerous example:

```text
Initial Address: city="Da Nang", street="A"
Added to HashSet, hashCode based on city+street

Later mutated directly to city="Hue"
→ hashCode changes while object remains in old bucket
→ HashSet may fail to find it via contains/remove
```

For value collections:

- Prefer **immutability from the business API perspective**: constructor sets values, no arbitrary public setters.
- If an element's content in a `Set` needs to change, consider **removing the old value and adding the new value**.
- Implement `equals()`/`hashCode()` across all value-defining attributes; be careful with `BigDecimal` since `equals()` also checks scale.
- Choose consistent string normalization (trim, case, Unicode) if the domain treats two different representations as the same value.

Using `@Embeddable` does not automatically make a class immutable. The provider still needs to instantiate/read/write per the access model; designing immutable values at the application API level must remain compatible with ORM requirements.

## 12. Fetching: `@ElementCollection` defaults to LAZY

`@ElementCollection` defaults to `fetch = FetchType.LAZY`. Under Jakarta Persistence, LAZY is a **hint** to the provider, whereas EAGER requires the collection to be fetched eagerly; thus you should still observe Hibernate's actual behavior.

```java
@ElementCollection(fetch = FetchType.LAZY)
private Set<String> tags;
```

A query:

```java
Product product = em.find(Product.class, 42L);
```

does not necessarily load `tags` immediately. When code accesses:

```java
product.getTags().size();
```

Hibernate may need to issue SQL reading the `product_tags` table if the collection is not yet initialized and no suitable optimization was applied.

### 12.1. LazyInitializationException

```java
Product product;

EntityManager em = emf.createEntityManager();
try {
    product = em.find(Product.class, 42L);
} finally {
    em.close();
}

// The collection was not initialized in the persistence context.
System.out.println(product.getTags().size());
```

When `tags` is still lazy and the session has closed, Hibernate may throw `LazyInitializationException`. The way to handle this is to **determine upfront what data needs to be returned and load it within the appropriate persistence context/transaction scope**; do not keep sessions open across the web layer just to avoid the exception.

### 12.2. Intentional JPQL `JOIN FETCH`

```java
Product product = em.createQuery(
        "select distinct p from Product p " +
        "left join fetch p.tags where p.id = :id",
        Product.class
    )
    .setParameter("id", 42L)
    .getSingleResult();
```

This query requests loading `tags` alongside the owner. `distinct` expresses the desire for deduplicated entity results; whether Hibernate deduplicates in memory or pushes `DISTINCT` to SQL depends on version/provider.

If you need **multiple collections** at once, join fetching can cause a **cartesian product** of rows, inflating transferred data and sometimes hitting `MultipleBagFetchException` with multiple bags in Hibernate. Avoid join-fetching every collection out of habit; choose fetch plans per use case.

### 12.3. Querying by element

Finding products with the `"wireless"` tag:

```java
List<Product> products = em.createQuery(
        "select distinct p from Product p join p.tags t " +
        "where t = :tag",
        Product.class
    )
    .setParameter("tag", "wireless")
    .getResultList();
```

Or using JPQL's `MEMBER OF` operator:

```java
List<Product> products = em.createQuery(
        "select p from Product p where :tag member of p.tags",
        Product.class
    )
    .setParameter("tag", "wireless")
    .getResultList();
```

You can **filter by collection values** without turning tags into entities. However, for large analytical queries, indexes and costs are still decided by the database.

### 12.4. EntityGraph and batch fetching

Mechanisms like `EntityGraph` or provider fetch profiles can help select which collections to load per use case. Hibernate also offers specific optimizations such as `@BatchSize` or `@Fetch(FetchMode.SUBSELECT)` in suitable situations. These are **provider optimizations**, not required properties of `@ElementCollection`; measure SQL count, total rows, and execution time before using them.

## 13. UPDATE/DELETE performance: value collections have their own cost

`@ElementCollection` elements **have no separate entity ID**. Hibernate must locate the rows to update based on the owner and available values, index column, or map key. This determines the SQL update strategy.

### 13.1. Sets with uniquely identifiable values

For example, `Set<String>` where the database has PK `(product_id, tag)`:

```text
Before: {A, B, C}
After:  {A, C, D}
```

Can be synchronized with:

```sql
DELETE FROM product_tags WHERE product_id = ? AND tag = 'B';
INSERT INTO product_tags(product_id, tag) VALUES (?, 'D');
```

Actual strategies may vary, but the composite key helps the database pinpoint rows accurately. If an `@Embeddable` value has many columns, the SQL to locate a single element can be more complex.

### 13.2. Bags without a stable row key

For example, a `List<String>` without `@OrderColumn` containing duplicate values. When removing one element, the provider may not know **which physical row** corresponds to the removed element; Hibernate often uses a strategy of **deleting all rows belonging to the owner's collection and reinserting the remaining elements** in many bag/element collection cases.

This easily causes issues if:

- The collection has thousands or millions of elements.
- Users modify a single element very frequently.
- The database has row-level triggers or auditing.
- Tables experience locking or generate excessive WAL/binlog volume from repeated delete/reinsert waves.

Improvements may come from changing the collection model, adding an index column, or promoting the element to an `@Entity` if an independent lifecycle and PK are truly needed. You cannot assert that a single annotation will turn every SQL update into a single-row statement; **inspect the SQL Hibernate generates under real workloads**.

### 13.3. `@OrderColumn` still requires updates on reorder

For a list of 100 steps numbered `0..99`, inserting a step at index `2` may require shifting many indexes. Appending at the end is usually lighter than inserting/deleting at the beginning or middle. If the domain involves constant drag-and-drop reordering on long lists, consider a child entity with its own `sortOrder` and an appropriate numbering strategy.

### 13.4. Data indexing

The structure:

```sql
CREATE INDEX idx_product_tags_tag
ON product_tags(tag);
```

can be useful for the query "find all products with tag X". Meanwhile, the PK `(product_id, tag)` typically serves "load tags for a product". Choose indexes based on access patterns, volume, and execution plans; avoid adding indexes just because a field exists inside `@ElementCollection`.

## 14. Transactions, dirty checking, and detached entities

When the owner is **managed**, Hibernate can track the collection via a persistent wrapper and synchronize changes at `flush()`/`commit()`:

```java
Product product = em.find(Product.class, 42L);
product.addTag("new");
em.flush(); // Synchronizes pending changes, not necessarily committing.
```

In a resource-local transaction, `flush()` does not equal `commit()`: if a rollback happens afterward, the writes can be undone.

### 14.1. Detached state

After `em.close()` or `em.detach(product)`, the owner is no longer managed. Mutating `product` or its collection while detached **does not automatically issue SQL**. `merge()` can bring the state into a new managed instance:

```java
Product managed = em.merge(detachedProduct);
```

`merge()` returns the **managed instance**; the passed-in object remains detached. With collections, merge may need to read/compare state and emit multiple SQL statements. Account for current data: a DTO sent without a collection must not accidentally be interpreted as "delete all values".

A reliable way to handle requests that only edit tags is to load the owner inside a transaction and apply **intentional deltas** (`addTag`/`removeTag`) on the managed instance. This also prevents a stale user request from overwriting another user's newly added collection items.

### 14.2. Optimistic locking

If the owner has:

```java
@Version
private long version;
```

Hibernate can factor collection changes managed by the owner into version increments to detect conflicts. However, exact behavior depends on mapping, ownership, and whether operations go through the persistence context. **Native SQL and bulk JPQL updates** can bypass normal versioning mechanisms. When preventing two requests from overwriting a collection, design optimistic locking and test the exact update path rather than relying solely on the presence of `@Version`.

## 15. Restrictions on `@Embeddable` inside an element collection

Jakarta Persistence supports nested basic and embedded values inside embeddables, yet places **structural restrictions** on an embeddable residing inside an element collection.

According to Jakarta Persistence 3.2:

- An `@Embeddable` inside an element collection **must not contain another `@ElementCollection`**.
- It **must not contain `@OneToMany` or `@ManyToMany` relationships**.
- Certain `@ManyToOne` or `@OneToOne` relationships from the embeddable to an entity may be supported if the embeddable is the **owning side** and the relationship is mapped via a foreign key per the specification.

Thus, an example such as:

```java
@Embeddable
class CatalogBundle {
    @ElementCollection
    private Set<String> options; // Invalid inside an embeddable
                                 // that is an element of an element collection.
}
```

is not a portable JPA model for a collection nested inside a collection. If you need multiple levels of children with independent lifecycles and queries, design an intermediate entity and explicit entity relationships.

`@Embeddable` can be reused in a single-valued attribute:

```java
@Embedded
private PostalAddress billingAddress;
```

or inside a collection:

```java
@ElementCollection
private Set<PostalAddress> deliveryAddresses;
```

The difference is **one value belonging to the owner** versus **multiple values belonging to the owner**, not making the embeddable "more entity-like".

## 16. When to replace with `@OneToMany`?

Do not use `@ElementCollection` if the element already has a **stable domain identifier and needs independent operations**.

For example, an `OrderLine` containing:

```text
lineId
orderId
sku
quantity
unitPrice
deliveryStatus
createdAt
updatedAt
```

If each line needs delivery status updates, separate auditing, its own events, references from multiple tables, or independent pagination, consider:

```java
@Entity
public class OrderLine {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private PurchaseOrder order;

    // quantity, unitPrice, status...
}
```

and on `PurchaseOrder` (if bidirectional navigation is needed):

```java
@OneToMany(mappedBy = "order")
private List<OrderLine> lines = new ArrayList<>();
```

Comparison:

| Criterion | `@ElementCollection` | `@OneToMany` with child entity |
| --- | --- | --- |
| Element has its own `@Id` | No | Yes |
| Can call `EntityManager.find()` per element | No | Yes |
| Independent lifecycle | Dependent on owner | Can be independent by design |
| Where rows are stored | Collection table | Child entity table |
| Updating one element by ID | No entity ID to locate it | Convenient via PK |
| Separate status/version per element | No | Possible |
| Mapping overhead | Usually simpler | More mapping and lifecycle management |
| Suitable for | Tags, labels, address values, small properties | Order lines, comments, independent states/workflows |

Having a single audit column does not automatically force creating an entity, but as **the element's independence** grows, `@ElementCollection` can make SQL updates and domain logic hard to manage.

## 17. `@ElementCollection` vs. JSON columns and delimited strings

For small datasets, there are sometimes three storage options:

1. **Collection table:** multiple rows linked to the owner by FK, mapped with `@ElementCollection`.
2. **JSON column:** a JSON column holding an array/object, requiring JSON mapping compatible with the provider/database.
3. **Delimited string:** a VARCHAR column storing `"a,b,c"`.

### 17.1. Collection table

Pros: uses clean relational structure, can index individual values, join/filter in SQL, enforce constraints. Cons: requires an extra table and potentially multiple statements on update.

### 17.2. JSON column

Pros: stores a document structure in the same owner row, convenient for nested configuration data. Cons: querying, indexing, constraints, and update behavior depend heavily on the DBMS/provider, and may require rewriting the entire JSON. This is **not** a standard `@ElementCollection` mapping if the data is stored in **a single JSON column**.

### 17.3. Delimited string

Easy to start with, but hard to query accurately when values contain the delimiter, and hard to handle uniqueness, nulls, escaping, and migrations. Do not choose it as a default design for data that needs element-level querying and updating.

Choose based on **query patterns, lifecycle, schema, and update cost**; data being a "value type" does not restrict you to only one storage technique.

## 18. Common errors and how to handle them

| Symptom | Common cause | Approach |
| --- | --- | --- |
| `@ElementCollection` on `List<MyEntity>` | Element is an entity, not a basic/embeddable type | Use `@OneToMany`/`@ManyToMany` for the entity relationship |
| Calling `em.persist(tagString)` | Mistaking each value element for an entity | Add to the managed owner's collection |
| `LazyInitializationException` reading tags in controller | Session/transaction closed before collection was initialized | Load via fetch plan/use case inside the transaction |
| `List` changes order after reload | No `@OrderColumn` or guaranteed sort | Choose index order or value sort and map accordingly |
| Deleting one value makes Hibernate delete/reinsert many rows | Bag/element collection lacks stable row identity | Check SQL; choose Set, index, or child entity where appropriate |
| Two identical `PostalAddress` entries both appear | Using `List`, or wrong `equals/hashCode` on `Set` | Define uniqueness and equality per domain |
| `Set.remove(address)` fails to find item | Mutable embeddable modified a field participating in hash | Immutable value or remove/add instead of mutation |
| Column in wrong table or wrong name | Confusing `@Column` with `@CollectionTable` or naming strategy | Explicitly specify collection table, join column, and value column |
| Confusing `@MapKeyColumn` with value column | Failing to separate `Map` key and value | Use `@MapKeyColumn` for key, `@Column` for basic value |
| Replacing entire collection causes unexpected updates | Losing/swapping persistent wrapper or merging detached state | Modify managed collection via intentional deltas |
| Deleting owner via bulk SQL causes FK error | Bulk delete bypasses regular ORM lifecycle | Manage constraints/bulk deletes at DB and transaction level |
| Very slow reordering on long list | `@OrderColumn` must update many indexes | Measure SQL; redesign ordering or use child entity |
| Data differs between app and DB | DB lacks UNIQUE/FK, or collation differs from Java | Define invariants and enforce them in the DB |
| Collections trigger N+1 queries | Lazy access after fetching multiple owners | Choose batch fetch, graph/query appropriately and measure |
| Duplicate rows when fetching multiple collections | Joining multiple collections multiplies rows | Reduce join fetches, split queries, or batch fetch |

## 19. A selection and implementation workflow

### Step 1: Determine whether it is a value or an entity

Ask: does the element need a URL, ID, workflow, version, access control, or independent updates? If several of those apply, lean toward a child entity.

### Step 2: Choose the collection structure

- Unique, order does not matter: `Set<E>`.
- User-defined positional order: `List<E>` with `@OrderColumn`.
- Only needs sorting by data values: consider `@OrderBy`.
- Key/value pairs: `Map<K,V>` with appropriate key mapping.

### Step 3: Design the collection table and constraints

Define the FK to the owner, value columns, keys/uniques matching Java semantics, indexes for expected queries, and deletion policy. Do not assume JPA schema generation creates all business constraints.

### Step 4: Write explicit mappings

Use `@Column` for basic elements; use `@AttributeOverride` for embeddables when needed. Name `@CollectionTable` and `@JoinColumn` explicitly if schemas are managed via migrations.

### Step 5: Define a value-mutation API

Build methods such as `addTag`, `removeTag`, `replaceAddresses`, `setProperty` on the aggregate root. Normalize and validate input at business boundaries; avoid letting the web layer manipulate ORM collections arbitrarily.

### Step 6: Design fetching per use case

For a screen showing only product names, do not fetch tags. For a detail screen needing tags, use an appropriate fetch plan inside the transaction. Monitor SQL counts and row counts to prevent N+1 queries or cartesian multiplication.

### Step 7: Control migrations and concurrency

When adding a collection table to an existing system, write migrations, backfill data if applicable, and define rollback behavior. If multiple requests edit the collection concurrently, check versioning/concurrency; avoid blindly applying an entire stale set over newer data.

## 20. Practice scenarios

### Exercise A — Product tags

A product has tags `{"sale", "office"}`. A user removes `"office"` and adds `"new"`. Do we need `TagRepository.delete()`?

**Explanation:** No. If tags is a `Set<String>` mapped with `@ElementCollection`, load the managed `Product`, call `removeTag("office")` and `addTag("new")`, and commit the transaction. Hibernate synchronizes the value table according to its handling strategy.

### Exercise B — Ordered list of steps

Each recipe has steps that users drag and drop to reorder. Should you choose `@OrderBy("instruction")` or `@OrderColumn`?

**Explanation:** Use `@OrderColumn` if you need to persist **drag-and-drop positions**. `@OrderBy` sorts by the value of `instruction` and does not store user-defined order.

### Exercise C — Duplicate addresses

A customer has two addresses with the same street/city/postalCode but different labels `"home"` and `"office"`. What happens if `Set<PostalAddress>` is used and equality only includes street/city/postalCode?

**Explanation:** `Set` treats both addresses as one value and will not retain both entries. Clarify the domain: does the label contribute to the **value's** identity? You can include the label in the embeddable/equality, switch to a `List` allowing duplicates, or use an `AddressEntry` entity if each entry has an independent lifecycle.

### Exercise D — Map of attributes

Requirements specify a product has `{"size":"M","color":"red"}`. Which column is the map key and which is the value?

**Explanation:** Use `Map<String,String>`, `@MapKeyColumn(name="property_key")` for `"size"` and `"color"`, `@Column(name="property_value")` for `"M"` and `"red"`; `@CollectionTable` specifies the table and owner FK.

### Exercise E — Comments with replies and moderation

A comment has an author, ID, edit timestamp, threaded replies, and moderation status. Should `@ElementCollection List<String>` be used?

**Explanation:** Usually not. A comment has its own identity and lifecycle; model `Comment @Entity`, linked to the post and related to the author/parent comment.

### Exercise F — Hibernate deletes and reinserts many rows

A `List<String>` without `@OrderColumn` contains thousands of codes. Deleting one code produces logs full of `DELETE`/`INSERT` SQL. What should you suspect?

**Explanation:** The collection may be managed as a bag lacking reliable row identity to pinpoint individual elements. Inspect the SQL and workload, and consider `Set`, a stable index, or a child entity if single-row updates happen frequently.

### Exercise G — Lazy loading after transaction

A service fetches `Product`, closes the `EntityManager`, and then the controller iterates `getTags()`. Hibernate throws a lazy initialization exception. Should `EAGER` be enabled on every collection?

**Explanation:** Do not enable EAGER across the board. The service should return a DTO containing the needed tags fetched inside the transaction or use a targeted query/fetch plan, which both fixes the error and controls query count.

### Exercise H — Bulk delete

The application deletes a Product via JPQL `delete from Product p where p.id = :id`, but the DB reports an FK error from `product_tags`. Why?

**Explanation:** Bulk deletes can bypass the ORM's collection-deletion lifecycle, unlike `em.remove()` on a managed entity. Establish a consistent deletion strategy: use entity lifecycle when appropriate, delete collection rows first within the transaction, or use FK `ON DELETE CASCADE` managed by migrations.

## 21. Official references

- [Jakarta Persistence 3.2 — `@ElementCollection`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/elementcollection): basic/embeddable collections and default fetching.
- [Jakarta Persistence 3.2 — `@CollectionTable`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/collectiontable): collection storage table, join columns, and mapping rules.
- [Jakarta Persistence 3.2 — `@OrderColumn`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/ordercolumn): provider-maintained `List` ordering and positional numbering.
- [Jakarta Persistence 3.2 — `@MapKeyColumn`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/mapkeycolumn): key column for `Map` with basic keys.
- [Jakarta Persistence 3.2 — Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): sections on collection-valued attributes, embeddables, maps, lifecycle, and mapping.
- [Hibernate ORM User Guide](https://docs.hibernate.org/stable/orm/userguide/html_single/): element collections, persistent collections, fetching, batch/subselect, and SQL lifecycle. Select the user guide matching your Hibernate branch when the project relies on version-specific behavior.

## Conclusion

`@ElementCollection` is the right choice when elements are simply **values belonging to an owning entity**, without independent identity or lifecycle. A `Set<String>`, `List<String>`, `Map<String,String>`, or `Set<@Embeddable>` can be mapped to a collection table with an FK back to the owner; Hibernate manages reading, adding, and removing those values within the persistence context. Choose `Set`, `List`, and `Map` according to real domain semantics; use `@OrderColumn` if position must be persisted; define consistent equality and constraints; and design fetching alongside SQL update costs. When elements need stable IDs, independent states, or separate querying and updating, move to an entity relationship like `@OneToMany` instead of stretching a value collection beyond its role.
