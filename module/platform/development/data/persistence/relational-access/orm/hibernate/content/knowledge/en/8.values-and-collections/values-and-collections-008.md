# Map Keys, Map Values, and Collections of Embedded Objects

In Hibernate/JPA, data belonging to an entity is not always a simple field or a relationship to another entity. An application may need to store a **lookup map `Map<K, V>`**, such as configuration preferences by key name, or a **collection of `@Embeddable` embedded values**, such as a customer's list of shipping addresses.

There are three key concepts to understand clearly:

1. **Map key** identifies an element by key inside a Java `Map`. It can be stored in a dedicated column, derived from an attribute of an entity used as the value, or represented across multiple columns if the key is an embedded object.
2. **Map value** is the data held in each `Map` entry. Depending on design, the value can be a basic type, an `@Embeddable`, or an entity.
3. **Collection of embedded objects** uses `@ElementCollection` and `@Embeddable` to store multiple value objects dependent on an owner, typically in an auxiliary table without an independent entity lifecycle.

This lesson presents storage diagrams, JPA annotations, Java/SQL examples, queries, data lifecycle, performance, and how to choose the appropriate model.

## 1. Starting from the Java model and relational model

Suppose a user has display preferences:

~~~java
Map<String, String> preferences = Map.of(
    "theme", "dark",
    "language", "vi",
    "pageSize", "20"
);
~~~

In memory, the data consists of `key -> value` pairs. A relational database has no default generic column for a `Map` with a variable number of entries; the typical mapping adds an auxiliary table.

| account_id | setting_key | setting_value |
| ---: | --- | --- |
| 10 | theme | dark |
| 10 | language | vi |
| 10 | pageSize | 20 |
| 11 | theme | light |

With this design:

- `account_id` is the **foreign key pointing to the owning entity**.
- `setting_key` stores the **Map key**.
- `setting_value` stores the **Map value**.
- The `(account_id, setting_key)` pair should be unique so the same owner cannot have two rows for the same key.

For `List<Address>`, the auxiliary table typically holds the columns of each `Address` object along with a foreign key pointing to the owner; if list order must be saved, an extra position column can be included.

~~~mermaid
erDiagram
    USER_ACCOUNT ||--o{ ACCOUNT_PREFERENCE : has
    USER_ACCOUNT {
        bigint id PK
        string username
    }
    ACCOUNT_PREFERENCE {
        bigint account_id FK
        string setting_key
        string setting_value
    }
    CUSTOMER ||--o{ CUSTOMER_ADDRESS : has
    CUSTOMER {
        bigint id PK
        string full_name
    }
    CUSTOMER_ADDRESS {
        bigint customer_id FK
        int address_position
        string street
        string city
        string postal_code
    }
~~~

This representation emphasizes that **an auxiliary table can simply hold value objects belonging to an entity**, without necessarily corresponding to a separate `@Entity` class.

## 2. Distinguishing `@ElementCollection`, `@Embeddable`, and entity relationships

Before writing mappings, identify the kind of data to be stored.

| Component | Role | Example |
| --- | --- | --- |
| `@Entity` | Object with persistent identity and its own lifecycle | `Customer`, `Product`, `OrderLine` |
| `@Embeddable` | Value type embedded into an entity or collection; no independent entity identity | `PostalAddress`, `Money`, `Coordinates` |
| `@Embedded` | Single attribute of an embeddable type, usually stored in the same row as the owning entity | `Customer.billingAddress` |
| `@ElementCollection` | Collection of basic or embeddable values | `Set<String>`, `List<PostalAddress>`, `Map<String, String>` |
| `@OneToMany` / `@ManyToMany` | Relationship between entities with identity | `Order.lines`, `Project.members` |

An `@Embeddable` **does not automatically become an entity** just by having multiple fields. It has no separate `@Id` under the entity model. If an address needs to be shared by multiple customers, looked up by ID, and given an independent lifecycle, mapping the address as an entity is more appropriate.

`@ElementCollection` indicates that elements depend on their owner: Hibernate manages saving and deleting them in the context of the owning entity's collection. These elements are not retrieved independently via `EntityManager.find(Address.class, id)` like entities with primary keys.

## 3. Mapping `Map<String, String>` with `@ElementCollection`

This is the simplest case: both the map key and map value are basic types.

~~~java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.MapKeyColumn;
import jakarta.persistence.Table;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;

@Entity
@Table(name = "user_accounts")
public class UserAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true)
    private String username;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "account_preferences",
        joinColumns = @JoinColumn(name = "account_id")
    )
    @MapKeyColumn(name = "setting_key", nullable = false)
    @Column(name = "setting_value", nullable = false)
    private Map<String, String> preferences = new LinkedHashMap<>();

    protected UserAccount() {}

    public UserAccount(String username) {
        this.username = username;
    }

    public Long getId() {
        return id;
    }

    public Map<String, String> getPreferences() {
        return preferences;
    }

    public void putPreference(String key, String value) {
        preferences.put(
            Objects.requireNonNull(key),
            Objects.requireNonNull(value)
        );
    }

    public void removePreference(String key) {
        preferences.remove(key);
    }
}
~~~

In the example:

- `@ElementCollection`: the collection holds **basic values** (`String`); no entity is created per entry.
- `@CollectionTable`: entries reside in the `account_preferences` table.
- `@JoinColumn(name = "account_id")`: column referencing `user_accounts.id`.
- `@MapKeyColumn(name = "setting_key")`: **Map key** is stored in the `setting_key` column.
- `@Column(name = "setting_value")`: **Map value** is stored in the `setting_value` column.
- `FetchType.LAZY`: prefers loading the collection on demand, though actual deferral depends on the provider.
- `LinkedHashMap`: creates a Map preserving insertion order in Java; **does not guarantee row order after loading from the database**.

Avoid confusing `@Column` with `@MapKeyColumn`. They do not point to the same column.

### 3.1. Illustrative DDL

A schema created by a migration:

~~~sql
CREATE TABLE user_accounts (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    username VARCHAR(255) NOT NULL UNIQUE
);

CREATE TABLE account_preferences (
    account_id BIGINT NOT NULL,
    setting_key VARCHAR(100) NOT NULL,
    setting_value VARCHAR(500) NOT NULL,
    CONSTRAINT fk_preference_account
        FOREIGN KEY (account_id) REFERENCES user_accounts(id),
    CONSTRAINT pk_account_preference
        PRIMARY KEY (account_id, setting_key)
);
~~~

The DDL above illustrates a PostgreSQL design or a DBMS compatible with that identity syntax. Hibernate does not necessarily generate these exact constraints, column names, or lengths without matching annotations or DDL settings. When a project manages schemas with Flyway/Liquibase, keep entity mappings and migrations consistent.

### 3.2. Saving and reading the Map

Assuming `EntityManager em` is inside a valid transaction:

~~~java
UserAccount account = new UserAccount("minh");
account.putPreference("theme", "dark");
account.putPreference("language", "vi");

em.persist(account);
em.flush();

Long id = account.getId();
em.clear();

UserAccount loaded = em.find(UserAccount.class, id);
System.out.println(loaded.getPreferences().get("theme")); // dark
~~~

Hibernate loads the entries and populates `Map<String, String>`. When the entity is managed, Map changes can be written back by the ORM on flush:

~~~java
loaded.putPreference("theme", "light");
loaded.removePreference("language");
em.flush();
~~~

Hibernate may emit `INSERT`, `UPDATE`, or `DELETE` for collection rows depending on collection type, snapshot state, and persister strategy. Do not assume every change emits a single SQL statement; observe actual SQL with representative data.

## 4. Map keys: `@MapKeyColumn` vs. `@MapKey`

These two annotations have similar names yet solve different problems.

### 4.1. `@MapKeyColumn` — key stored in its own column

In `Map<String, String>` above:

~~~java
@ElementCollection
@CollectionTable(
    name = "account_preferences",
    joinColumns = @JoinColumn(name = "account_id")
)
@MapKeyColumn(name = "setting_key")
@Column(name = "setting_value")
private Map<String, String> preferences;
~~~

The **Map key has its own column** `setting_key` on the collection table. It is not extracted from an attribute inside the `String` value.

`@MapKeyColumn` is typically used for basic map keys when the key requires a column in the collection table or appropriate relationship table.

### 4.2. `@MapKey` — key derived from an attribute of the entity value

Suppose an order has many line items, and code wants to access lines by product code:

~~~java
Map<String, OrderLine> linesByProductCode;
~~~

If each `OrderLine` is an entity with a persistent field `productCode`, you can use `@MapKey(name = "productCode")`.

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    @MapKey(name = "productCode")
    private Map<String, OrderLine> linesByProductCode =
        new LinkedHashMap<>();

    protected PurchaseOrder() {}

    public void addLine(OrderLine line) {
        String key = line.getProductCode();
        if (linesByProductCode.containsKey(key)) {
            throw new IllegalArgumentException("Duplicate product code");
        }
        line.assignOrder(this);
        linesByProductCode.put(key, line);
    }
}
~~~

Value entity:

~~~java
@Entity
@Table(name = "purchase_order_lines")
public class OrderLine {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    @Column(name = "product_code", nullable = false)
    private String productCode;

    @Column(nullable = false)
    private int quantity;

    protected OrderLine() {}

    public OrderLine(String productCode, int quantity) {
        this.productCode = productCode;
        this.quantity = quantity;
    }

    public String getProductCode() {
        return productCode;
    }

    void assignOrder(PurchaseOrder order) {
        this.order = order;
    }
}
~~~

JPA imports are omitted to focus on mapping. When Hibernate loads `PurchaseOrder.linesByProductCode`, it uses `OrderLine`'s `productCode` attribute as the Map key.

**Key distinction:** `@MapKey(name = "productCode")` needs no extra "map_key" column; the `product_code` column already belonging to `OrderLine` holds both the attribute value and supplies the Map key. Conversely, `@MapKeyColumn` creates a mapping for a separate map-key column in the associated table.

### 4.3. Synchronization issues when the key comes from a value attribute

If you change `line.productCode` after the Map has been populated, the key currently in the Java Map might not update immediately. For instance, the Map may still contain key `"P-001"` while the line entity now has `productCode = "P-002"`.

Therefore, design the field used as the Map key to be **stable** over the association lifecycle, or perform an update operation that both updates the attribute and removes the old key / inserts the new key to preserve in-memory consistency. Place a database constraint/unique index on `(order_id, product_code)` if the business requires uniqueness.

Do not treat `@MapKey` as a mechanism that automatically re-keys every Java Map entry the moment a setter is called.

## 5. Enum keys, date keys, and entity keys

A Map key does not have to be a `String`.

### 5.1. Map with an Enum key

Example storing price tiers by customer tier:

~~~java
public enum CustomerTier {
    STANDARD, SILVER, GOLD
}
~~~

~~~java
@ElementCollection
@CollectionTable(
    name = "tier_prices",
    joinColumns = @JoinColumn(name = "product_id")
)
@MapKeyColumn(name = "tier_name")
@MapKeyEnumerated(EnumType.STRING)
@Column(name = "price_amount", nullable = false)
private Map<CustomerTier, BigDecimal> pricesByTier =
    new EnumMap<>(CustomerTier.class);
~~~

`@MapKeyEnumerated(EnumType.STRING)` indicates that the **enum key** is stored by name, such as `GOLD`, rather than by ordinal. The Map value is `BigDecimal`, stored in `price_amount`.

Because enum declaration order can change in source code, `EnumType.STRING` is usually clearer and less risky than ordinals, though you still need to manage renaming enum constants since persisted data may contain old names.

Distinguish carefully:

- `@MapKeyEnumerated`: applies to an enum **Map key**.
- `@Enumerated` on an enum attribute/value: applies to the mapped enum value accordingly.

### 5.2. Date/time Map keys

For legacy `java.util.Date` or `Calendar` types, JPA provides `@MapKeyTemporal` to specify `DATE`, `TIME`, or `TIMESTAMP` precision for the Map key.

Illustrative example:

~~~java
@ElementCollection
@CollectionTable(
    name = "daily_totals",
    joinColumns = @JoinColumn(name = "report_id")
)
@MapKeyColumn(name = "business_date")
@MapKeyTemporal(TemporalType.DATE)
@Column(name = "total_amount")
private Map<Date, BigDecimal> totalsByDate = new HashMap<>();
~~~

With `java.time.LocalDate`, `@MapKeyTemporal` is generally unnecessary; let Hibernate map according to its Java time type support. Do not mix Date/Calendar and Java time without considering precision, time zones, key comparison, and actual SQL types.

### 5.3. When the Map key is an entity

A Map can use an entity as its key, such as `Map<Country, ShippingRate>` when `Country` has an independent identity. In appropriate entity relationships, `@MapKeyJoinColumn` specifies the foreign key column referencing the key entity.

Concepts to distinguish:

- `@MapKeyColumn` stores a **basic key value**.
- `@MapKeyJoinColumn` describes the **FK for an entity key** where mapping allows.
- `@MapKey(name = "...")` derives the key from an **attribute of the value entity**.

Do not swap these three annotations arbitrarily. Choose based on whether the key is a scalar, an independent entity, or an attribute of the value entity, and on the kind of relationship being mapped.

## 6. `@Embeddable` embedded objects as value objects

Consider a postal address. An address consists of street, city, and postal code, yet in many systems an address needs no separate ID or dedicated service/repository.

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Embeddable;
import java.util.Objects;

@Embeddable
public class PostalAddress {

    @Column(name = "street", nullable = false)
    private String street;

    @Column(name = "city", nullable = false)
    private String city;

    @Column(name = "postal_code")
    private String postalCode;

    protected PostalAddress() {}

    public PostalAddress(
        String street, String city, String postalCode) {
        this.street = Objects.requireNonNull(street);
        this.city = Objects.requireNonNull(city);
        this.postalCode = postalCode;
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
        return Objects.equals(street, that.street)
            && Objects.equals(city, that.city)
            && Objects.equals(postalCode, that.postalCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(street, city, postalCode);
    }
}
~~~

`PostalAddress` has no `@Id` because it is a **value type**. Two addresses with the same street, city, and postalCode can be considered equal by business rules. Implementing `equals()`/`hashCode()` is particularly useful when used in a `Set` or as a `Map` key.

### 6.1. `@Embedded` for a single object

If a customer has a single billing address:

~~~java
@Embedded
private PostalAddress billingAddress;
~~~

The fields of `PostalAddress` are normally stored in the same row as the owning entity, in corresponding columns. `@Embedded` is the choice for **a single embedded value**.

### 6.2. `@ElementCollection` for multiple embedded objects

If a customer has multiple shipping addresses, you can use:

~~~java
@ElementCollection
private List<PostalAddress> shippingAddresses;
~~~

In this case, the list values reside in an **auxiliary collection table**. To control schema and ordering, configure it more specifically as shown next.

## 7. Persisting `List<PostalAddress>` with `@ElementCollection`

Example `Customer` entity holding a list of shipping addresses:

~~~java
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
import jakarta.persistence.OrderColumn;
import jakarta.persistence.Table;

import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "full_name", nullable = false)
    private String fullName;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_shipping_addresses",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @OrderColumn(name = "address_position")
    @AttributeOverrides({
        @AttributeOverride(
            name = "street",
            column = @Column(name = "shipping_street", nullable = false)
        ),
        @AttributeOverride(
            name = "city",
            column = @Column(name = "shipping_city", nullable = false)
        ),
        @AttributeOverride(
            name = "postalCode",
            column = @Column(name = "shipping_postal_code")
        )
    })
    private List<PostalAddress> shippingAddresses = new ArrayList<>();

    protected Customer() {}

    public Customer(String fullName) {
        this.fullName = fullName;
    }

    public void addShippingAddress(PostalAddress address) {
        shippingAddresses.add(address);
    }

    public void removeShippingAddress(int index) {
        shippingAddresses.remove(index);
    }

    public List<PostalAddress> getShippingAddresses() {
        return shippingAddresses;
    }
}
~~~

Key annotations:

- `@ElementCollection`: each address is an **embeddable value** belonging to `Customer`.
- `@CollectionTable`: auxiliary table storing the addresses.
- `@JoinColumn`: links each row to `Customer`.
- `@AttributeOverride`: renames columns for **fields of the embeddable** within this collection context; the `PostalAddress` class can be reused elsewhere.
- `@OrderColumn`: Hibernate/JPA stores **each List element's position** in a dedicated column, allowing order reconstruction on read.

### 7.1. Illustrative DDL

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    full_name VARCHAR(255) NOT NULL
);

CREATE TABLE customer_shipping_addresses (
    customer_id BIGINT NOT NULL,
    address_position INTEGER NOT NULL,
    shipping_street VARCHAR(255) NOT NULL,
    shipping_city VARCHAR(255) NOT NULL,
    shipping_postal_code VARCHAR(50),
    CONSTRAINT fk_shipping_customer
        FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT pk_shipping_address_position
        PRIMARY KEY (customer_id, address_position)
);
~~~

The `address_position` column holds the List index. Actual Hibernate/dialect DDL may vary; constraint names and lengths here are for migration illustration.

### 7.2. `@OrderColumn` vs. `@OrderBy`

- `@OrderColumn` **stores the position** of elements in a separate SQL column. Moving an element from position 5 to position 1 may require updating multiple positions.
- `@OrderBy("city ASC")` requests **sorting when loading data** by a persistent attribute, and does not express user-controlled drag-and-drop order.
- Without either annotation, simply declaring `List` does not guarantee persistent business ordering across every mapping.
- If the business does not require order, `Set<PostalAddress>` can be a good option when equality is properly defined.

When using a `Set` containing mutable value objects, avoid modifying fields participating in `hashCode()` while the object is inside the Set. Doing so can cause lookups/removals to fail because the bucket location becomes stale.

## 8. Maps with `@Embeddable` values

A common requirement is each customer having multiple addresses labeled `HOME`, `OFFICE`, `OTHER`. In Java:

~~~java
Map<String, PostalAddress> addressesByLabel;
~~~

The Map key is a string label; the value is an embedded object. We can combine `@MapKeyColumn` and `@ElementCollection`.

~~~java
@Entity
@Table(name = "customers")
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "customer_address_book",
        joinColumns = @JoinColumn(name = "customer_id")
    )
    @MapKeyColumn(name = "address_label", nullable = false)
    @AttributeOverrides({
        @AttributeOverride(
            name = "value.street",
            column = @Column(name = "street_name", nullable = false)
        ),
        @AttributeOverride(
            name = "value.city",
            column = @Column(name = "city_name", nullable = false)
        ),
        @AttributeOverride(
            name = "value.postalCode",
            column = @Column(name = "zip_code")
        )
    })
    private Map<String, PostalAddress> addressesByLabel =
        new HashMap<>();

    protected Customer() {}

    public void putAddress(String label, PostalAddress address) {
        addressesByLabel.put(label, address);
    }

    public PostalAddress getAddress(String label) {
        return addressesByLabel.get(label);
    }
}
~~~

The new detail is `name = "value.street"` and similar paths. For a `Map` whose value is an embeddable, the **`value.`** prefix specifies that the attribute being overridden lies **inside the entry's value**, rather than being an attribute of the `Customer` entity.

Note that this snippet only illustrates mapping within a `Customer` class; if combining with the address-list `Customer` example above, place both fields in **one entity** rather than creating two `Customer` classes with the same name.

The auxiliary table can look like:

| customer_id | address_label | street_name | city_name | zip_code |
| ---: | --- | --- | --- | --- |
| 7 | HOME | 21 Le Loi | HCMC | 700000 |
| 7 | OFFICE | 40 Pasteur | HCMC | 700000 |
| 8 | HOME | 15 Nguyen Hue | HCMC | 700000 |

Here:

- `customer_id` identifies the **owner**.
- `address_label` identifies the **Map key**.
- The three address columns represent the `PostalAddress` **Map value**.
- If each label must be unique per customer, place a unique constraint or primary key on `(customer_id, address_label)`.

`@Column(name = "address_value")` is unsuitable for an embeddable whose fields need separate columns; in this case, use `@AttributeOverride(s)` to specify the columns inside the value.

## 9. Map keys as `@Embeddable`: using the `key.` prefix

Not only values—**Map keys can also be embedded value objects**. For example, using a region (country code and region code) as a key to look up shipping rates.

~~~java
@Embeddable
public class RegionKey {

    @Column(name = "country_code", nullable = false)
    private String countryCode;

    @Column(name = "region_code", nullable = false)
    private String regionCode;

    protected RegionKey() {}

    public RegionKey(String countryCode, String regionCode) {
        this.countryCode = countryCode;
        this.regionCode = regionCode;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof RegionKey that)) return false;
        return Objects.equals(countryCode, that.countryCode)
            && Objects.equals(regionCode, that.regionCode);
    }

    @Override
    public int hashCode() {
        return Objects.hash(countryCode, regionCode);
    }
}
~~~

Collection mapping:

~~~java
@ElementCollection
@CollectionTable(
    name = "regional_shipping_rates",
    joinColumns = @JoinColumn(name = "rate_plan_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "key.countryCode",
        column = @Column(name = "destination_country")
    ),
    @AttributeOverride(
        name = "key.regionCode",
        column = @Column(name = "destination_region")
    )
})
@Column(name = "fee_amount")
private Map<RegionKey, BigDecimal> feeByRegion = new HashMap<>();
~~~

Here:

- `RegionKey` is an **embeddable Map key** with two fields.
- `@AttributeOverride(name = "key.countryCode", ...)` and `key.regionCode` choose column names for the **key components**.
- `BigDecimal` is a **basic value**, so `@Column(name = "fee_amount")` chooses the value column.
- Do not use a single `@MapKeyColumn` to map the whole `RegionKey` when it requires multiple columns.

For a Map where **both key and value are embeddables**, overrides continue to use the `key.` and `value.` prefixes to target the exact attribute to map.

### 9.1. Key equality determines Map correctness

A `HashMap<RegionKey, ...>` requires two keys considered equal by business rules to have matching `equals()` and `hashCode()`. Once used as a key, it is best to avoid modifying fields involved in hash calculation. Mutating a key object after inserting it into a Map can prevent the application from finding the entry even though the value is still in memory.

This is a **Java Map** rule even before Hibernate enters the picture. JPA cannot fix a Map with a broken `equals/hashCode` contract.

## 10. JPQL queries for Maps: `KEY`, `VALUE`, and `ENTRY`

Once a collection is mapped, JPQL provides Map expressions to query **keys** and **values**.

Assume `UserAccount` has `preferences` from Section 3.

### 10.1. Finding users with a preference by key and value

~~~java
List<UserAccount> users = em.createQuery("""
    SELECT DISTINCT u
    FROM UserAccount u
    JOIN u.preferences p
    WHERE KEY(p) = :settingKey
      AND VALUE(p) = :settingValue
    """, UserAccount.class)
    .setParameter("settingKey", "theme")
    .setParameter("settingValue", "dark")
    .getResultList();
~~~

In JPQL:

- `JOIN u.preferences p` creates an alias for the Map entry.
- `KEY(p)` is the **Map key**.
- `VALUE(p)` is the **Map value**.
- `DISTINCT` helps prevent duplicate entities in results when joins match multiple rows.

JPQL operates on entity names and persistent Java attributes, **not directly on table/column names** like `account_preferences` or `setting_key`.

### 10.2. Querying only keys and values

~~~java
List<Object[]> rows = em.createQuery("""
    SELECT KEY(p), VALUE(p)
    FROM UserAccount u
    JOIN u.preferences p
    WHERE u.id = :accountId
    """, Object[].class)
    .setParameter("accountId", accountId)
    .getResultList();

for (Object[] row : rows) {
    String key = (String) row[0];
    String value = (String) row[1];
    System.out.println(key + " = " + value);
}
~~~

JPA also has an `ENTRY(p)` expression for selecting map entries depending on JPQL/provider support. In long-lived codebases, DTO projections or strongly typed result types are usually easier to maintain than `Object[]` when logic grows complex.

### 10.3. Querying fields of an embeddable value

If the Map value is `PostalAddress`, you can query based on persistent attributes of the value:

~~~java
List<Customer> result = em.createQuery("""
    SELECT DISTINCT c
    FROM Customer c
    JOIN c.addressesByLabel address
    WHERE KEY(address) = :label
      AND VALUE(address).city = :city
    """, Customer.class)
    .setParameter("label", "HOME")
    .setParameter("city", "HCMC")
    .getResultList();
~~~

Support for specific path expressions and `VALUE(alias)` syntax depends on the JPQL version and provider. In actual queries, you can write paths from the corresponding identification variable, such as `address.city`, according to supported JPQL syntax. Keep queries and mappings aligned with the JPA/Hibernate version in use.

### 10.4. Using SQL when specialized queries are needed

Because Maps are stored in collection tables, SQL can join directly for reporting, bulk operations, or database-specific features:

~~~sql
SELECT u.id, u.username
FROM user_accounts u
JOIN account_preferences p ON p.account_id = u.id
WHERE p.setting_key = 'theme'
  AND p.setting_value = 'dark';
~~~

Use parameter binding in JDBC/native queries to avoid SQL injection when values come from user input.

## 11. Lifecycle and updates of element collections

### 11.1. Collections owned by an entity

`@ElementCollection` is not a list of independent entities. Values in the collection are typically persisted when the owner is persisted, and collection changes are tracked while the owner is managed.

Example:

~~~java
Customer customer = em.find(Customer.class, customerId);

customer.addShippingAddress(new PostalAddress(
    "123 Tran Hung Dao", "HCMC", "700000"
));

em.flush();
~~~

Hibernate processes collection changes on flush based on snapshots and collection type. There is no need to call `em.persist(address)` because `PostalAddress` is not an entity.

When the owner is deleted, collection rows belonging to the owner are handled according to collection lifecycle, though exact FK/constraint details and SQL operations depend on mapping, database cascades, and Hibernate.

### 11.2. Collection removal is not like deleting a separate entity

Removing an embedded address from `List<PostalAddress>` removes the value from the owner's collection; there is no `em.remove(address)` by address identity. Conversely, if an address is a shared or independently referenced `@Entity`, removing it from a collection does not necessarily delete that entity record.

With `@OneToMany(orphanRemoval = true)`, removing a child entity from a relationship has specific semantics. **Do not use `@ElementCollection` merely to avoid thinking about entity lifecycles** when the child object actually needs its own identity or relationships.

### 11.3. Dirty checking and collection update costs

With a `Map<String, String>`, changing keys or values is reflected in the collection state while the entity is managed. Hibernate can emit corresponding row statements, though exact SQL behavior depends on collection type, mapping, and row identifiability.

With `List<Embeddable>` using `@OrderColumn`, inserting or deleting in the middle can cause many `address_position` values to shift. For some value collections, Hibernate may delete and reinsert multiple rows rather than updating a single row.

Thus, "no separate entity" simplifies the model, yet does not guarantee every operation produces minimal SQL.

### 11.4. Synchronizing collections in a transaction

A Spring-style service example:

~~~java
@Service
public class CustomerService {

    private final CustomerRepository repository;

    public CustomerService(CustomerRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void addAddress(long customerId, PostalAddress address) {
        Customer customer = repository.findById(customerId)
            .orElseThrow(() -> new IllegalArgumentException(
                "Customer not found"));

        customer.addShippingAddress(address);
    }
}
~~~

Within the transaction, `customer` is a managed entity; Hibernate synchronizes collection changes on flush/commit. `CustomerRepository` is the Spring Data repository for the entity, not a repository for `PostalAddress`.

Depending on design, avoid exposing mutable collections directly for arbitrary modification by callers. Use business methods to validate counts, duplicates, value ranges, and immutability.

## 12. Fetching and N+1 with collections

`@ElementCollection` is typically defined as `LAZY`, yet collection data still has to be read from the database when accessed. For example, after loading 100 accounts, if a loop accesses `getPreferences()` for each account, Hibernate may issue many extra queries.

~~~java
List<UserAccount> accounts = em.createQuery("""
    SELECT u FROM UserAccount u
    ORDER BY u.id
    """, UserAccount.class)
    .getResultList();

for (UserAccount u : accounts) {
    System.out.println(u.getPreferences().size());
}
~~~

This snippet can cause many database round trips depending on fetch strategy; this is a form of the **N+1** problem.

Approaches when the collection is actually needed:

- Use a projection query selecting only the keys/values to display.
- Use `JOIN FETCH` or an entity graph for suitable use cases, accounting for element counts.
- Use batch fetching or suitable Hibernate mechanisms to reduce repeated queries.
- Paginate owners first, then fetch collections for the owners on that page in a follow-up query if needed.

Avoid indiscriminately combining collection fetch joins with offset pagination: joining multiple collection rows can multiply SQL row counts, causing pagination to behave unexpectedly or fall back to in-memory processing.

### 12.1. LazyInitializationException

If a service returns a detached entity and a controller or serializer accesses an unloaded lazy collection, Hibernate can throw `LazyInitializationException`.

A clean design is: inside the transaction, query the exact needed data and map it to a DTO; then have the API return the DTO to the client. If the collection is needed, fetch it proactively within the appropriate transaction instead of relying on an open session during JSON rendering.

## 13. Map keys, unique constraints, and data order

### 13.1. Map keys are unique within a Map

A Java Map cannot have two entries with the same key under the key's `equals()`. The schema should reflect this:

~~~sql
ALTER TABLE account_preferences
ADD CONSTRAINT uq_account_setting
UNIQUE (account_id, setting_key);
~~~

If the table already defines `PRIMARY KEY (account_id, setting_key)`, adding a redundant unique constraint is unnecessary. When a Map key spans multiple embedded columns, the constraint typically covers all key columns together with the owner ID.

If the database is allowed to hold two rows with duplicate keys for the same owner, Hibernate cannot preserve two independent entries in a `Map` as it would in a `List`. Data design must prevent that state.

### 13.2. Null keys

Under relational Map table semantics, define explicit key rules and usually **disallow null** for map keys, especially when keys participate in the primary key. Java `HashMap` allows one null key, yet database constraints and Hibernate mappings may not support that case as you expect.

For example, calling `Objects.requireNonNull(key)` in business methods like `putPreference` catches invalid keys early.

### 13.3. Map ordering

`HashMap` guarantees no order; `LinkedHashMap` preserves iteration order in a Java object, yet when Hibernate reloads from the database, SQL results are not guaranteed to be ordered unless mapping or queries request it.

If sorting by key or value is required, design an appropriate query or ordering mechanism. Hibernate supports collection ordering/sorting mechanisms, though you must distinguish **sorting by value** from **insertion order persisted as position**, which suits `List` and `@OrderColumn` better.

## 14. Nulls, data conversion, and custom value types

### 14.1. Null values

Map keys and values can have different nullability rules. `@Column(nullable = false)` applies to basic values; `@MapKeyColumn(nullable = false)` applies to basic keys. Choose nullability based on domain and database rules.

If logic needs to express "this setting is absent", remove the entry from the Map instead of storing a null value, avoiding confusion between **key absent** and **key present with null value**.

### 14.2. Converters for Map values

When a value is a simple domain type that maps to a basic type, an `AttributeConverter` can be used. For example, the value object is `CurrencyCode`, stored as a `String` code.

Converter annotations for collection elements and map keys/values specify `attributeName` differently depending on the JPA case; verify the syntax for your mapping type when applying it. Avoid slapping `@Convert` on blindly without knowing whether it converts the **key or the value**.

### 14.3. Nested value objects

An `@Embeddable` can contain another embeddable, and `@AttributeOverride` can use nested property paths. When a Map contains an embeddable, paths can start with `key.` or `value.` followed by the child property name.

Conceptual example:

~~~java
@AttributeOverride(
    name = "value.coordinates.latitude",
    column = @Column(name = "addr_lat")
)
~~~

This only works if `value` has an embeddable field `coordinates` containing `latitude` and the corresponding mapping exists.

If the nested structure becomes too complex, duplicates many columns, or requires independent querying/updating, reconsider the relational model. Also keep in mind JPA restrictions on collections inside embeddables used as `@ElementCollection` elements; do not nest collection layers arbitrarily expecting the provider to map them automatically.

## 15. When to use `@ElementCollection` vs. creating a child entity?

Suppose you want to store customer addresses, tags, or dynamic attributes.

| Criterion | `@ElementCollection` with value objects | `@OneToMany` to child entity |
| --- | --- | --- |
| Own primary key / identity? | Not needed | Yes |
| Independent retrieval via repository? | Unsuitable | Suitable |
| Value exists only with owner? | Usually yes | May or may not |
| Elements shared across multiple owners? | Not a natural model | Possible via entity relationships |
| Foreign keys referencing individual elements? | Unnatural if elements lack IDs | Usually suitable |
| Frequently updating specific individual elements? | Can incur high collection-update cost | Easy to target entity by ID |
| Simple requirements dependent on owner? | Suitable | May add unnecessary complexity |
| Separate version/locking per element? | No separate entity identity | Can declare `@Version` on child entity |

**Examples favoring `@ElementCollection`:** a product storing a set of basic colors; a customer having snapshot shipping addresses; display settings tied to an account.

**Examples favoring a child entity:** shipping addresses with IDs referenced by multiple orders; tags with descriptions, owners, and links to many articles; order lines with their own delivery status requiring independent updates.

Do not decide solely by element count. Evaluate **identity, lifecycle, queryability, foreign keys, concurrent updates, and SQL costs**.

## 16. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "`Map<K, V>` is stored in one column by default." | With `@ElementCollection`, entries usually live in a collection table with owner key, map key, and value columns. |
| "`@MapKey` and `@MapKeyColumn` are the same." | `@MapKey` uses an attribute of the entity value as the key; `@MapKeyColumn` maps a separate key column. |
| "`@Column` on a Map chooses the key column." | For basic-value Maps, `@Column` usually targets the value column; the key uses `@MapKeyColumn`. |
| "An `@Embeddable` has an ID like an entity." | An embeddable is a value object with no independent entity identity. |
| "`@Embedded` and `@ElementCollection` both create auxiliary tables." | A single `@Embedded` usually resides in the owner's row; `@ElementCollection` typically uses a collection table. |
| "`@ElementCollection` supports all relationships/nested collections like entities." | It has mapping limits; choose entity relationships when elements have independent identity or relationships. |
| "A List has persistent order just because `ArrayList` is used." | In-memory Java ordering does not replace `@OrderColumn` or database ordering rules. |
| "Changing the attribute used by `@MapKey` updates the Java key automatically." | The key in the Map can go stale; domain logic must maintain consistency. |
| "Element collections are always cheaper than entity collections." | Modifying Lists, reordering, or flushing collections can emit lots of SQL. |
| "An embeddable key only needs one `@MapKeyColumn`." | An embeddable key may need multiple columns and `@AttributeOverride(name = "key....")`. |
| "An embeddable value only needs one `@Column`." | Each value field maps to a column; override with the `value.` prefix. |
| "Lazy collections always work after the transaction ends." | If uninitialized and the session is closed, `LazyInitializationException` can occur. |

## 17. Workflow for designing a Map or embedded collection

Before writing the entity, answer:

1. **Do elements have independent identity?** If yes, consider entity relationship mapping instead of an element collection.
2. **For a Map, what is the key?** Scalar, enum, multi-column embeddable, entity key, or an attribute of the value entity?
3. **What is the value?** Basic value, `@Embeddable`, or entity? Choose `@Column`, `@AttributeOverrides`, or the corresponding entity association.
4. **What will the linking table look like?** Table name, owner foreign key, key column(s), value column(s), and unique constraints.
5. **Is ordering needed?** If user-defined order, consider `List` + `@OrderColumn`; if display sorting only, consider ordering rules.
6. **Can keys duplicate or be null?** Establish clear Java validation and DB constraints.
7. **Are elements mutable?** Define `equals/hashCode` and collection update methods to prevent stale state.
8. **How will it be queried?** JPQL `KEY`/`VALUE`, projections, joins, indexes on keys/values, and N+1 risk.
9. **How large will the collection grow?** Thousands of elements always loaded with the owner may warrant a separate query API or child entity.
10. **Is there existing data?** Plan migrations for collection tables and constraints on historical data.

## 18. Practice exercises

### Exercise 1 — Basic Map

A `UserProfile` entity has `Map<String, String> properties`, e.g., `"theme" -> "dark"`. Write the annotations to store it in `user_properties` with owner column `user_id`, key `property_name`, and value `property_value`.

**Hint:** `@ElementCollection`, `@CollectionTable(joinColumns = @JoinColumn(...))`, `@MapKeyColumn`, `@Column`.

### Exercise 2 — Choosing `@MapKey` vs. `@MapKeyColumn`

An `Invoice` entity has `Map<String, InvoiceLine>`; each `InvoiceLine` is an entity with a persistent attribute `lineCode`. Explain when to choose `@MapKey(name = "lineCode")`; if the business allows changing `lineCode` after a line is already in the Map, how should Java key consistency be maintained?

**Hint:** `@MapKey` derives the key from a field of the value entity; update the Map entry when the key changes, and enforce uniqueness in the DB.

### Exercise 3 — Enum-keyed Map

Store fee tiers by a `MembershipLevel` enum. Use `@MapKeyEnumerated(EnumType.STRING)` and distinguish this annotation from `@Enumerated` applied to an enum value.

### Exercise 4 — List of embedded addresses

A `Customer` entity has `List<PostalAddress>`; each address has `street`, `city`, `postalCode`. Choose the annotations to store multiple addresses in `customer_addresses` while ensuring order is preserved after reload.

**Hint:** `@Embeddable`, `@ElementCollection`, `@CollectionTable`, `@OrderColumn`, and `@AttributeOverride` when different column names are needed.

### Exercise 5 — Map with an embeddable value

A `Customer` entity holds `Map<String, PostalAddress>` with keys `HOME` or `OFFICE`. Map the key column `address_label` and rename `street` to `street_name`. Why is `name = "value.street"` used in `@AttributeOverride`?

### Exercise 6 — Evolving the design when requirements change

Initially, an application stores shipping addresses as value objects. Later, each address needs its own ID, links to orders, a verifier, approval status, and update history. Would you keep `@ElementCollection` or move to `@Entity`? State the impact on the schema and repositories.

### Solution guidance

- **Exercise 1:** basic key/value live in the collection table; enforce uniqueness on owner + key.
- **Exercise 2:** `@MapKey` fits when the key is a persistent field of the value entity; prevent stale keys in the Map.
- **Exercise 3:** `@MapKeyEnumerated(EnumType.STRING)` persists enum keys by name, safer than ordinals.
- **Exercise 4:** `@ElementCollection` stores addresses in an auxiliary table; `@OrderColumn` persists positions.
- **Exercise 5:** `@MapKeyColumn` handles the string key, while `value.` targets attributes of the embeddable inside the value.
- **Exercise 6:** once elements gain independent identity/lifecycle and separate relationships, a child entity is usually more appropriate.

---

**Remember:** With `Map<K, V>`, determine accurately **where the key comes from and how the value is represented**. `@MapKeyColumn` maps keys to a dedicated column; `@MapKey` pulls keys from an attribute of the value entity; `@MapKeyEnumerated` and `@MapKeyJoinColumn` address specialized key forms. For value objects and collections of embedded objects, `@Embeddable` combined with `@ElementCollection`, `@CollectionTable`, and `@AttributeOverride` lets you store multiple values without creating a standalone entity for every element.
