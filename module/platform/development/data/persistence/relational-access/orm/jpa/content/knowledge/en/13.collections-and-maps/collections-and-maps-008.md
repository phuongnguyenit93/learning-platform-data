# Mapping Map Key Columns and Entity Map Keys in JPA

In Jakarta Persistence (JPA), a `Map<K, V>` attribute can describe a collection of elements accessed by **key**. Unlike `List`, which is typically accessed by position, and `Set`, which checks membership, `Map` represents a relationship where **each key associates with at most one value** within a collection at a given time.

Examples:

- An account has settings `Map<String, String>`: keys `"theme"`, `"locale"`; values `"dark"`, `"vi-VN"`.
- A product catalog has prices by currency `Map<Currency, BigDecimal>`.
- A pricing plan has rules per region `Map<Region, PricingRule>`, where **`Region` is an entity**.
- A workgroup has `Map<String, Employee>`, using job title as the key to find the assigned employee.

JPA must resolve two separate questions:

1. **Where is the `Map` key stored and mapped?** Is it a basic column, a foreign key to an entity, or an existing attribute of the value entity?
2. **What kind of type is the `Map` value?** Is it a basic/embeddable value of an `@ElementCollection`, or an entity linked via `@OneToMany`/`@ManyToMany`?

From those two questions, different annotations serve different roles:

- `@MapKeyColumn`: maps **the key column** when the key is a basic value stored as a column in a collection/join table.
- `@MapKeyJoinColumn`: maps **the foreign key when the `Map` key is an entity**.
- `@MapKey`: specifies **an attribute of the value entity** as the key; it can use that entity's ID or another attribute.
- `@MapKeyEnumerated`, `@MapKeyTemporal`, `@Convert`: handle certain basic key types and their representations under JPA rules.
- `@CollectionTable` or `@JoinTable`: selects the table storing the collection/association when the model requires a separate table.

This lesson belongs to the **Collections and Maps** chapter in the *Data Persistence Relational Access ORM JPA* module, focusing on how to read the relational model behind the annotations, the differences between basic keys and entity keys, and how to maintain consistency when updating `Map`s.

## 1. Map Semantics Differ from Lists and Sets

In Java:

```java
Map<String, String> settings = new HashMap<>();

settings.put("theme", "dark");
settings.put("locale", "vi-VN");

String theme = settings.get("theme"); // "dark"
settings.put("theme", "light");        // Replaces the value for the same key.
settings.remove("locale");             // Removes an entry.
```

Notable properties:

| Collection Type | How Elements Are Identified | Special Property |
|---|---|---|
| `List<E>` | Position/element | Allows duplicate elements; may need an order column if positions must be saved |
| `Set<E>` | Element equality | Elements unique under `equals/hashCode` |
| `Map<K, V>` | Equality of key `K` | Each key maps to at most one value `V` |

Suppose two `Region` objects represent the same database row, yet Java `equals/hashCode` treats them as different: `HashMap` may end up holding two keys that business-wise represent the same region. Therefore, with **an entity as key**, equality stability is a critical part of the design, not just JPA annotations.

Also distinguish two levels of uniqueness:

- **In Java:** `Map` prevents duplicate keys using `equals/hashCode`.
- **In the database:** to prevent two collection rows from duplicating the same key for the same owner, you must have an appropriate **unique constraint** or primary key.

`Map` does not replace database constraints, especially when multiple transactions update concurrently.

## 2. Big Picture of Persistent Maps

A persistent `Map` is not necessarily stored in a standalone "Map" table auto-created by JPA. Depending on the mapping, data may live in:

- **A collection table**: common with `@ElementCollection Map<BasicKey, BasicValue>`.
- **A join table**: common when a `Map` represents entity associations via a join table; both key and value can have their own FKs.
- **The value entity's table**: when the `Map` uses a persistent attribute on the value entity as its key via `@MapKey`.
- **The FK-holding side's table**: in some `@OneToMany`/association mappings; column placement depends on whether the relationship is unidirectional or bidirectional and on ownership configuration.

Conceptual diagram:

```text
                        Map<K, V> on entity
                                |
             +------------------+------------------+
             |                  |                  |
             v                  v                  v
       K is basic          K is independent    K comes from
       value               entity              property of V
             |                  |                  |
             v                  v                  v
      @MapKeyColumn        @MapKeyJoinColumn      @MapKey
             |                  |                  |
             v                  v                  v
       Basic key column     FK column pointing  Reuses mapped column
       in table             to key entity       on value entity
             |                  |                  |
             +------------------+------------------+
                                |
                   How V is mapped also matters:
                   @ElementCollection / @OneToMany /
                   @ManyToMany
```

Do not pick annotations merely by seeing `Map`. Determine **type `K`**, **type `V`**, and **the relationship between the `Map` owner and `V`**.

## 3. Maps with Basic Keys: `@MapKeyColumn`

### 3.1. Account Preferences Example

Suppose an account has string-valued preferences:

```java
private Map<String, String> preferences;
```

Each account might have:

```text
account_id = 7
  "theme"    -> "dark"
  "language" -> "vi"
  "timezone" -> "Asia/Ho_Chi_Minh"
```

A suitable schema:

```sql
CREATE TABLE app_account (
    id BIGINT PRIMARY KEY,
    username VARCHAR(100) NOT NULL
);

CREATE TABLE account_preference (
    account_id BIGINT NOT NULL,
    preference_key VARCHAR(80) NOT NULL,
    preference_value VARCHAR(500),

    CONSTRAINT pk_account_preference
        PRIMARY KEY (account_id, preference_key),

    CONSTRAINT fk_preference_account
        FOREIGN KEY (account_id) REFERENCES app_account(id)
);
```

In `account_preference`, `preference_key` **does not reference any entity**. It is simply a string used as the `Map` key.

### 3.2. Complete JPA Mapping

```java
package com.example.persistence;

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
import jakarta.persistence.UniqueConstraint;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

@Entity
@Table(name = "app_account")
public class AppAccount {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 100)
    private String username;

    @ElementCollection(fetch = FetchType.LAZY)
    @CollectionTable(
        name = "account_preference",
        joinColumns = @JoinColumn(name = "account_id"),
        uniqueConstraints = @UniqueConstraint(
            columnNames = {"account_id", "preference_key"}
        )
    )
    @MapKeyColumn(
        name = "preference_key",
        nullable = false,
        length = 80
    )
    @Column(name = "preference_value", length = 500)
    private Map<String, String> preferences = new HashMap<>();

    protected AppAccount() {
    }

    public AppAccount(String username) {
        this.username = Objects.requireNonNull(username);
    }

    public Long getId() {
        return id;
    }

    public Map<String, String> getPreferences() {
        return Collections.unmodifiableMap(preferences);
    }

    public void changePreference(String key, String value) {
        if (key == null || key.isBlank()) {
            throw new IllegalArgumentException("Missing preference key");
        }
        if (value == null) {
            throw new IllegalArgumentException("Value must not be null");
        }
        preferences.put(key, value);
    }

    public void removePreference(String key) {
        preferences.remove(key);
    }
}
```

Note each role:

1. `@ElementCollection`: elements in the `Map` are **value/basic data**, not entities with their own lifecycle.
2. `@CollectionTable`: declares the `account_preference` table.
3. `@JoinColumn(name = "account_id")`: column linking collection rows to owner `AppAccount`.
4. `@MapKeyColumn(name = "preference_key")`: column storing the `String` **key** of the `Map`.
5. `@Column(name = "preference_value")`: column storing the `String` **value** of the `Map`.
6. `@UniqueConstraint`: asserts that an account cannot have two rows for the same key.
7. `changePreference` mutates the JPA-managed collection rather than replacing the whole `Map`.

In this example, `@MapKeyColumn` **does not create a foreign key**. It only describes the column definition for a **basic `Map` key**.

### 3.3. Reading a Record from Java and SQL Perspectives

Table:

| account_id | preference_key | preference_value |
|---:|---|---|
| 7 | theme | dark |
| 7 | language | vi |
| 7 | timezone | Asia/Ho_Chi_Minh |

Corresponding Java:

```java
account.getPreferences().get("theme");    // "dark"
account.getPreferences().get("language"); // "vi"
```

When updating:

```java
account.changePreference("theme", "light");
```

The provider may update the row matching `(account_id = 7, preference_key = "theme")`, or emit SQL according to its collection-tracking strategy. JPA does not guarantee every `Map.put` translates to exactly one `UPDATE`; the ORM may use `DELETE`/`INSERT`, batching, or other synchronization methods.

When removing:

```java
account.removePreference("language");
```

persistently, the row with key `language` for that account will no longer exist once the transaction completes successfully.

### 3.4. `@MapKeyColumn` and `@Column` Are Different

This is one of the most common points of confusion:

```java
@MapKeyColumn(name = "preference_key") // Column K.
@Column(name = "preference_value")      // Column V.
private Map<String, String> preferences;
```

| Annotation | Maps | For `Map<String, String>` |
|---|---|---|
| `@MapKeyColumn` | Key `K` | `"theme"` |
| `@Column` | Value `V` | `"dark"` |
| `@CollectionTable` | Table storing key–value pairs | `account_preference` |
| `@JoinColumn` inside `@CollectionTable` | FK to the `Map`'s owning entity | `account_id` |

Changing `@Column(name = "preference_value")` to `@Column(name = "preference_key")` **does not** change the `Map` key; you are mistakenly configuring the **value column** to collide with the key column name.

## 4. Configuring Basic Key Types: Enums, Temporal Types, and Converters

### 4.1. Enum as Map Key

Suppose the system stores exchange rates by currency code:

```java
public enum CurrencyCode {
    VND,
    USD,
    EUR
}
```

Entity:

```java
@Entity
@Table(name = "exchange_rate_book")
public class ExchangeRateBook {

    @Id
    private Long id;

    @ElementCollection
    @CollectionTable(
        name = "exchange_rate",
        joinColumns = @JoinColumn(name = "book_id")
    )
    @MapKeyEnumerated(EnumType.STRING)
    @MapKeyColumn(name = "currency_code", length = 3)
    @Column(name = "rate", precision = 18, scale = 6)
    private Map<CurrencyCode, BigDecimal> rates = new HashMap<>();

    protected ExchangeRateBook() {
    }
}
```

Table:

```text
exchange_rate
+---------+---------------+------------+
| book_id | currency_code | rate       |
+---------+---------------+------------+
| 1       | VND           | 1.000000   |
| 1       | USD           | 26000.0000 |
| 1       | EUR           | 28000.0000 |
+---------+---------------+------------+
```

`@MapKeyEnumerated(EnumType.STRING)` is for **an enum in the `Map` key position**. It differs from `@Enumerated`, which is normally used on a single enum attribute.

Because `EnumType.STRING` stores the enum name, renaming constants after data exists requires an appropriate migration. If `ORDINAL` is used, inserting/reordering enum constants can silently alter the meaning of existing data; `STRING` is usually clearer whenever possible.

### 4.2. Temporal Keys

For a `Map` with a date/time key, a specialized annotation can be `@MapKeyTemporal` for supported legacy temporal types:

```java
@ElementCollection
@CollectionTable(
    name = "daily_measurement",
    joinColumns = @JoinColumn(name = "device_id")
)
@MapKeyTemporal(TemporalType.DATE)
@MapKeyColumn(name = "measurement_day")
@Column(name = "value")
private Map<java.util.Date, Double> measurements;
```

Keep in mind:

- `@MapKeyTemporal` is used in traditional temporal-key contexts; do not force it onto every `java.time` type.
- `java.time.LocalDate` generally has basic mapping support in modern JPA versions; choose the type matching your semantics.
- If the key is a mutable `java.util.Date` and is mutated after entering `HashMap`, hash/equality can change and break collection behavior.
- On a managed entity, changing a key can cause the ORM to delete the old link and create a new one; avoid mutating a key "in place".

### 4.3. Value Object as Key with `AttributeConverter`

A basic key does not have to be `String` or an enum. You can create a `FeatureCode` value object:

```java
public record FeatureCode(String value) {

    public FeatureCode {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Empty feature code");
        }
    }
}
```

Converter:

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter
public class FeatureCodeConverter
        implements AttributeConverter<FeatureCode, String> {

    @Override
    public String convertToDatabaseColumn(FeatureCode key) {
        return key == null ? null : key.value();
    }

    @Override
    public FeatureCode convertToEntityAttribute(String dbValue) {
        return dbValue == null ? null : new FeatureCode(dbValue);
    }
}
```

Map mapping:

```java
@ElementCollection
@CollectionTable(
    name = "account_feature",
    joinColumns = @JoinColumn(name = "account_id")
)
@MapKeyColumn(name = "feature_code", length = 80)
@Convert(
    attributeName = "key",
    converter = FeatureCodeConverter.class
)
@Column(name = "enabled")
private Map<FeatureCode, Boolean> enabledFeatures = new HashMap<>();
```

Here:

- `@MapKeyColumn` specifies **the column** holding the key.
- `@Convert(attributeName = "key", ...)` converts **the key's Java type** to a suitable representation.
- `@Column(name = "enabled")` specifies the `Boolean` value column.
- To configure a converter for the **Map value**, `@Convert` uses `attributeName = "value"` for basic values.

This differs completely from `@MapKeyJoinColumn`: `FeatureCode` is a **value object/basic key**, not an entity referenced by a foreign key.

**Limitation:** A converter must target a basic type that the provider/JDBC can store. It does not create an entity association or foreign key just because the key is named "Code".

## 5. Entity as Map Key: `@MapKeyJoinColumn`

### 5.1. Nature of Entity Keys

Now suppose a pricing system has:

- `PricingPlan`: a pricing plan.
- `Region`: an entity representing an applicable region (Vietnam, Southeast Asia, Europe...).
- `PricingRule`: an entity representing a specific pricing rule.

Each `PricingPlan` needs to look up **one `PricingRule` per `Region`**:

```java
Map<Region, PricingRule> rulesByRegion;
```

In this `Map`:

- **`Region` is an entity key**, with its own identity and database table.
- **`PricingRule` is an entity value**, also with its own identity and database table.
- Each map entry links a `PricingPlan`, a `Region`, and a `PricingRule`.
- The `Map` key is not the string `"VN"` but a reference to a `Region` row.

To map an entity key as a foreign key, JPA provides **`@MapKeyJoinColumn`**.

### 5.2. Relationship Diagram

One way to store this `Map` uses a join table:

```text
pricing_plan              pricing_plan_rule              pricing_rule
+---------------+       +---------------------+        +-----------------+
| id (PK)       |<------| plan_id (FK)        |        | id (PK)         |
| name          |       | region_id (FK key)  |        | rule_name       |
+---------------+       | rule_id (FK value)  |------->| multiplier      |
                        +---------------------+        +-----------------+
                                  |
                                  | region_id
                                  v
                                region
                         +------------------+
                         | id (PK)          |
                         | code (UNIQUE)    |
                         | display_name     |
                         +------------------+
```

Unlike `@ElementCollection Map<String, String>`, the join table here plays **three key roles**:

1. `plan_id`: references the **`Map` owner** entity.
2. `region_id`: references the **`Map` key** entity.
3. `rule_id`: references the **`Map` value** entity.

For each `plan_id`, `region_id` must be unique if each region can have at most one rule in that plan.

### 5.3. The Region Entity

```java
package com.example.pricing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "region")
public class Region {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, unique = true, length = 20)
    private String code;

    @Column(name = "display_name", nullable = false, length = 100)
    private String displayName;

    protected Region() {
    }

    public Region(String code, String displayName) {
        if (code == null || code.isBlank()) {
            throw new IllegalArgumentException("Invalid region code");
        }
        this.code = code;
        this.displayName = displayName;
    }

    public Long getId() {
        return id;
    }

    public String getCode() {
        return code;
    }
}
```

`Region` has its own identity `id`. It is neither an embeddable nor a converter-mapped basic value. `code` is a useful business key for the UI, yet the `Map` key in the upcoming model remains **the `Region` entity**, while the DB stores the reference via `region_id`.

### 5.4. The PricingRule Entity

```java
package com.example.pricing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import java.math.BigDecimal;

@Entity
@Table(name = "pricing_rule")
public class PricingRule {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "rule_name", nullable = false, length = 100)
    private String ruleName;

    @Column(nullable = false, precision = 10, scale = 4)
    private BigDecimal multiplier;

    protected PricingRule() {
    }

    public PricingRule(String ruleName, BigDecimal multiplier) {
        if (ruleName == null || ruleName.isBlank()) {
            throw new IllegalArgumentException("Missing rule name");
        }
        if (multiplier == null || multiplier.signum() <= 0) {
            throw new IllegalArgumentException("Multiplier must be positive");
        }
        this.ruleName = ruleName;
        this.multiplier = multiplier;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getMultiplier() {
        return multiplier;
    }
}
```

Because `PricingRule` is an entity, JPA manages its lifecycle through entity associations and appropriate persist/merge/remove operations. Do not treat it like a string or an unidentifiable object.

### 5.5. PricingPlan with Region Entity as Map Key

```java
package com.example.pricing;

import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.JoinTable;
import jakarta.persistence.MapKeyJoinColumn;
import jakarta.persistence.OneToMany;
import jakarta.persistence.Table;
import jakarta.persistence.UniqueConstraint;

import java.util.Collections;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

@Entity
@Table(name = "pricing_plan")
public class PricingPlan {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    @OneToMany
    @JoinTable(
        name = "pricing_plan_rule",
        joinColumns = @JoinColumn(name = "plan_id"),
        inverseJoinColumns = @JoinColumn(name = "rule_id"),
        uniqueConstraints = {
            @UniqueConstraint(
                name = "uq_plan_region",
                columnNames = {"plan_id", "region_id"}
            ),
            @UniqueConstraint(
                name = "uq_plan_rule_value",
                columnNames = {"rule_id"}
            )
        }
    )
    @MapKeyJoinColumn(
        name = "region_id",
        referencedColumnName = "id",
        nullable = false
    )
    private Map<Region, PricingRule> rulesByRegion = new HashMap<>();

    protected PricingPlan() {
    }

    public PricingPlan(String name) {
        this.name = Objects.requireNonNull(name);
    }

    public Long getId() {
        return id;
    }

    public Map<Region, PricingRule> getRulesByRegion() {
        return Collections.unmodifiableMap(rulesByRegion);
    }

    public void assignRule(Region region, PricingRule rule) {
        Objects.requireNonNull(region, "region");
        Objects.requireNonNull(rule, "rule");

        rulesByRegion.put(region, rule);
    }

    public void removeRegion(Region region) {
        rulesByRegion.remove(region);
    }
}
```

Key details to understand deeply:

- `@OneToMany` here declares **a collection of `PricingRule` value entities** referenced by `PricingPlan`. This mapping is unidirectional and uses an explicit join table.
- `@JoinTable` describes the join table between **the `Map` owner (`PricingPlan`)** and **the value entity (`PricingRule`)**.
- `@MapKeyJoinColumn(name = "region_id")` describes **the FK of the key entity (`Region`)** inside that very join table used for the `Map`.
- `@MapKeyJoinColumn` **does not replace** `@JoinTable`; the two annotations play different roles.
- `@UniqueConstraint(plan_id, region_id)` prevents duplicate keys within the same plan.
- `@UniqueConstraint(rule_id)` reflects the choice that each rule entity belongs to one plan in this `@OneToMany` model. If rules must be shared across plans, redesign ownership/multiplicity appropriately (such as `@ManyToMany` for the value entity or an explicit link model).
- No default cascade is configured: code must ensure `Region` and `PricingRule` are already persisted or have valid identities before saving the association.

**Note:** Constraints around business keys, `Region` usage permissions, and whether a `PricingRule` is shared remain business decisions. The example picks constraints consistent with one specific scenario, not a mandatory default schema for every entity-key `Map`.

### 5.6. Corresponding Schema

```sql
CREATE TABLE region (
    id BIGINT PRIMARY KEY,
    code VARCHAR(20) NOT NULL UNIQUE,
    display_name VARCHAR(100) NOT NULL
);

CREATE TABLE pricing_rule (
    id BIGINT PRIMARY KEY,
    rule_name VARCHAR(100) NOT NULL,
    multiplier DECIMAL(10, 4) NOT NULL
);

CREATE TABLE pricing_plan (
    id BIGINT PRIMARY KEY,
    name VARCHAR(255)
);

CREATE TABLE pricing_plan_rule (
    plan_id BIGINT NOT NULL,
    region_id BIGINT NOT NULL,
    rule_id BIGINT NOT NULL,

    CONSTRAINT uq_plan_region UNIQUE (plan_id, region_id),
    CONSTRAINT uq_plan_rule_value UNIQUE (rule_id),

    CONSTRAINT fk_ppr_plan
        FOREIGN KEY (plan_id) REFERENCES pricing_plan(id),
    CONSTRAINT fk_ppr_region
        FOREIGN KEY (region_id) REFERENCES region(id),
    CONSTRAINT fk_ppr_rule
        FOREIGN KEY (rule_id) REFERENCES pricing_rule(id)
);
```

A row:

```text
plan_id = 5
region_id = 2   (Region "VN")
rule_id = 12    (PricingRule "VN_STANDARD")
```

represents:

```java
plan.getRulesByRegion().get(regionVn); // PricingRule(id=12)
```

**`region_id` itself is the `Map` key column**, while `rule_id` is the column referencing the `Map` value. Both are foreign keys to entities; distinguishing their roles is the essence of `@MapKeyJoinColumn`.

## 6. How Does `@MapKeyColumn` Differ from `@MapKeyJoinColumn`?

| Characteristic | `@MapKeyColumn` | `@MapKeyJoinColumn` |
|---|---|---|
| Map key type | Basic/value type mapped to a column | Referenced entity |
| Key column in DB | Direct data value | Foreign key to the key entity's table |
| Example `K` | `String`, `Integer`, enum, value object converted to basic | `Region`, `Department`, `User` |
| Referential integrity | No FK merely from using `@MapKeyColumn` | Can/should have an FK referencing the key entity |
| Related annotations | `@MapKeyEnumerated`, `@MapKeyTemporal`, `@Convert` | `@JoinColumn` for other relationships; `@MapKeyJoinColumns` for composite keys |
| How JPA recognizes keys | Java value equality | Entity identity + appropriate `Map` equality |
| SQL example | `feature_code = 'X'` | `region_id = 12` pointing to `region.id` |
| When reading key data | Value is right in the column | May trigger access to the key entity depending on fetch strategy |
| When deleting an entry | Deletes/updates collection row | Deletes link; **does not delete the key entity by default** |

A practical rule: **If the key in Java is an entity with an `@Id` and its own table, do not use `@MapKeyColumn` as if that entity were just a string ID.** Consider `@MapKeyJoinColumn`, or `@MapKey` if the key is actually an already-mapped attribute of the value entity.

## 7. `@MapKey`: Deriving the Key from the Value Entity Without a Separate Key Column

This is the case most often confused with the two annotations above.

Suppose each `InventoryItem` is an entity with `sku` and a reference to `Warehouse`:

```java
@Entity
@Table(name = "inventory_item")
public class InventoryItem {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "warehouse_id", nullable = false)
    private Warehouse warehouse;

    @Column(name = "sku", nullable = false, length = 64)
    private String sku;

    @Column(nullable = false)
    private int quantity;

    protected InventoryItem() {
    }

    public String getSku() {
        return sku;
    }
}
```

A warehouse wants to look up items by SKU:

```java
@Entity
@Table(name = "warehouse")
public class Warehouse {

    @Id
    @GeneratedValue
    private Long id;

    @OneToMany(mappedBy = "warehouse")
    @MapKey(name = "sku")
    private Map<String, InventoryItem> itemsBySku =
        new HashMap<>();

    protected Warehouse() {
    }
}
```

Here:

- `Warehouse.itemsBySku` is a collection of **`InventoryItem` value entities**.
- `@MapKey(name = "sku")` states the key is **the persistent attribute `InventoryItem.sku`**.
- `mappedBy = "warehouse"` states `InventoryItem.warehouse` manages the one-to-many association.
- **No extra `map_key` column is needed in a join table**. The key already resides in `inventory_item.sku`.
- The corresponding schema needs an `inventory_item` table with `warehouse_id` and `sku`; normally a unique constraint `(warehouse_id, sku)` is needed if each SKU appears only once per warehouse.

Diagram:

```text
warehouse
+----------+
| id (PK)  |
+----------+
     ^
     |
     | inventory_item.warehouse_id
     |
inventory_item
+----------------+
| id (PK)        |
| warehouse_id   |
| sku            | <------- Map key via @MapKey("sku")
| quantity       |
+----------------+
        |
        v
Warehouse.itemsBySku : Map<String, InventoryItem>
        "SKU-123" -> InventoryItem(id=88)
```

**Key difference:** `@MapKeyColumn` and `@MapKeyJoinColumn` describe **a key column dedicated to the map mapping**; `@MapKey(name = "...")` uses **an existing attribute on the value entity** as the key.

### 7.1. What Does an Empty `@MapKey` Mean?

Using `@MapKey` without providing `name`, under association `Map` rules, derives the key from **the primary key of the value entity**. For instance, if the value is `InventoryItem` with a `Long` ID, you can map an ID-keyed `Map`:

```java
@OneToMany(mappedBy = "warehouse")
@MapKey
private Map<Long, InventoryItem> itemsById =
    new HashMap<>();
```

Here the key is `InventoryItem.id`, not a separate key column. However, design carefully around ID state before/after `persist`: keys are not yet generated while new entities are transient, and inserting into a `Map` before knowing the ID may not fit.

### 7.2. When `@MapKey` References an Association Attribute

A value entity can contain a reference to another entity:

```java
@Entity
public class RegionalPricingRule {

    @Id
    private Long id;

    @ManyToOne
    private PricingPlan plan;

    @ManyToOne
    @JoinColumn(name = "region_id")
    private Region region;

    private BigDecimal multiplier;

    protected RegionalPricingRule() {
    }
}
```

A `PricingPlan` can be configured as:

```java
@OneToMany(mappedBy = "plan")
@MapKey(name = "region")
private Map<Region, RegionalPricingRule> rulesByRegion;
```

In this example, **the `Map` key is the `Region` entity**, yet it is derived from **the persistent attribute `RegionalPricingRule.region`**. Because the `region_id` FK is already mapped on the value entity, `@MapKey(name = "region")` is the fitting expression.

Do not add `@MapKeyJoinColumn(name = "region_id")` as if declaring an independent key FK in a join table, unless you intentionally choose a different mapping model and know exactly where columns reside.

**Choose the right mechanism based on the key's source:**

- Key is **an existing association/attribute inside the value entity** -> consider `@MapKey(name = "...")`.
- Key is **an independent entity stored as a key of the `Map` mapping**, e.g., in a join table with its own key FK -> `@MapKeyJoinColumn`.
- Key is **an independent basic value in a collection table** -> `@MapKeyColumn`.

### 7.3. Changing the Attribute Used as Key: Synchronization Trap

Suppose `Warehouse.itemsBySku` is loaded:

```java
InventoryItem item = warehouse.getItemsBySku().get("SKU-OLD");
item.changeSku("SKU-NEW");
```

After modifying `item.sku`, **do not assume the key in the in-memory `Map` changes automatically** from `"SKU-OLD"` to `"SKU-NEW"`. With `@MapKey` deriving from a value entity property, keys in the `Map` are normally not resynchronized automatically whenever that property changes after collection construction.

Possible consequence:

```java
warehouse.getItemsBySku().get("SKU-OLD"); // May still return item.
warehouse.getItemsBySku().get("SKU-NEW"); // May still be null in context.
```

Even though the database has `sku = "SKU-NEW"` after flush, the loaded `Map` may keep the old key structure. Therefore:

- Prefer key properties that are **stable/immutable** over the `Map`'s lifetime.
- If re-keying is required, provide helpers updating both `sku` and the `Map` entry properly.
- Review unique constraints and SKU collision risks.
- If the `Map` cannot stay synchronized or key changes happen often, consider querying by attribute instead of maintaining a persistent `Map`.

This is a deeper difference between "key is a property of the value entity" and "key is an independent column in a collection table".

## 8. Why Can't Entity Keys Be Treated Like Arbitrary Value Objects?

### 8.1. Entities Have Their Own Identity

With `Map<Region, PricingRule>`, the `Region` key has:

- An `@Id` and a JPA identity.
- A persistence lifecycle: transient, managed, detached, or removed.
- Potential references from many other entities.
- Possible loading via lazy proxies/enhancement.
- Mutable attributes while remaining the same entity if its ID is unchanged.

Meanwhile, a `FeatureCode` value object is identified by its `String value` content and has no separate entity identity.

This difference explains why:

```java
Map<FeatureCode, Boolean> flags;      // Can use converter + @MapKeyColumn.
Map<Region, PricingRule> priceRules;  // Needs proper entity-key mapping.
```

should not be mapped the same way merely because both use `Map`.

### 8.2. Persisting Key Entities

Suppose you just created an unpersisted `Region`:

```java
Region region = new Region("VN", "Vietnam");
PricingRule rule = new PricingRule(
    "VN standard", new BigDecimal("1.0000")
);

PricingPlan plan = new PricingPlan("Public pricing");
plan.assignRule(region, rule);
```

Without required cascades, simply calling:

```java
entityManager.persist(plan);
```

**does not guarantee** the new `Region` and `PricingRule` are automatically persisted; inserting a join-table row needs FKs pointing to rows with valid identities. Unhandled transient entity references can fail on flush.

Clear approach:

```java
entityManager.persist(region);
entityManager.persist(rule);
entityManager.persist(plan);

plan.assignRule(region, rule);
```

This runs in a single transaction; SQL order and ID-acquisition timing depend on the provider and ID generation strategy. In many systems, `Region` is a pre-existing catalog entity, so the service should **look up the existing `Region` entity** by ID or code instead of creating a new `Region` every time a rule is added.

### 8.3. Do Not Rely on Map Value Cascades to Manage Key Entities

Cascades configured on a `Map` relationship in JPA generally apply to the association's **value entities**; do not infer from them that **entity keys** are automatically persisted, merged, or removed as desired.

In particular, **do not cascade-remove `Region` just because a key was removed from the `Map`**. `Region` may be shared across many pricing plans.

Safe management:

- `Region`: independently managed catalog entity.
- `PricingRule`: entity with its own lifecycle policy.
- `PricingPlan.rulesByRegion`: adds/removes **links** or value entities per the specific mapping.
- `@MapKeyJoinColumn`: defines the key's FK, not a deletion policy for the key entity.

## 9. What Does `Map.remove` Delete?

The same Java syntax produces different persistence effects depending on the mapping.

### 9.1. `@ElementCollection Map<String, String>`

```java
account.removePreference("theme");
```

A basic entry disappears; the corresponding row in collection table `account_preference` is deleted. There is no independent `Preference` entity whose lifecycle needs management.

### 9.2. `@OneToMany Map<Region, PricingRule>` with a Join Table

```java
plan.removeRegion(region);
```

The expected relational effect is **deleting the link entry** in `pricing_plan_rule` for that `plan_id`/`region_id` pair. The effect on the `pricing_rule` row depends on lifecycle, ownership, and cascade/orphan-removal configuration on the value entity.

Do not interpret removing a `Map` entry as:

```sql
DELETE FROM region WHERE id = ?;
```

because `Region` is a **shared entity key**. Deleting it could impact every plan referencing that `Region` and cause FK errors.

### 9.3. `@MapKey(name = "sku")` on an Entity Collection

When removing an item from `Warehouse.itemsBySku`, the effect on the `InventoryItem.warehouse` association depends on the owning side, cascade, and orphan removal.

With a bidirectional mapping:

```java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, InventoryItem> itemsBySku;
```

`Warehouse.itemsBySku` is the inverse side of the association. To move an `InventoryItem` out of a warehouse, code must update **the owning side `InventoryItem.warehouse`**; merely removing the `Map` entry on the inverse side is insufficient to drive FK changes. If child entities cannot exist without a warehouse, align deletion/transfer rules with `nullable = false` and `orphanRemoval` where used.

**Takeaway:** Distinguish **removing a `Map` entry**, **deleting an association row**, **deleting a value entity**, and **deleting a key entity**. Those are four potentially different operations.

## 10. Stability of Entity Keys in `HashMap`

### 10.1. Why Do `equals` and `hashCode` Matter?

`HashMap` relies on `hashCode()` to choose buckets and `equals()` to determine equivalent keys. A key must maintain a stable hash for as long as it remains in the `Map`.

Dangerous example with an auto-generated ID entity:

```java
@Override
public int hashCode() {
    return Objects.hash(id);
}
```

Scenario:

1. Create `Region` with `id == null`.
2. Use `Region` as a key in `HashMap`.
3. Persist `Region`; JPA assigns `id = 17`.
4. `hashCode` changes because ID changed.
5. `map.get(region)` or `map.remove(region)` may fail to find the inserted entry.

This is a **Java collection** issue before it is even a SQL issue.

### 10.2. Equality Design Approaches

Several strategies can be considered:

- **Immutable, unique business key:** e.g., `Region.code` never changes over its lifetime. If the design genuinely guarantees immutability and uniqueness, the business key can power equality.
- **Database identity:** comparing by ID once assigned, while properly handling unpersisted entities, stable `hashCode`, and proxy types.
- **Never use transient entities as `Map` keys:** only put managed entities with stable IDs into the `Map`, and do not rely on value equality outside defined lifecycle boundaries.
- **Use a basic key instead of an entity key:** if you only need lookup by `regionCode` or `regionId`, sometimes `Map<String, PricingRule>` or querying by region is simpler, depending on relationship semantics.

There is no single `equals/hashCode` formula optimal for every JPA entity. With Hibernate proxies or multiple persistence contexts, `getClass()`, `instanceof`, and ID retrieval must also fit your equality strategy.

### 10.3. Do Not Use Mutable Attributes in Key Hashes

If `Region` hashes on `displayName`:

```java
region.rename("Vietnam – Region 1");
```

the hash changes if the display name contributes to `hashCode`. Avoid using editable attributes in key equality.

If keys must update frequently, an immutable basic key or a lookup query by ID may fit better than holding entity instances in a `HashMap`.

### 10.4. Different Instances with the Same ID

Suppose:

```java
Region managedRegion = entityManager.find(Region.class, 17L);
Region detachedRegion = ...; // Also represents Region(id=17).
```

If `Region` equality uses only object identity, `map.get(detachedRegion)` may fail to find the entry populated with `managedRegion`. Thus, even though both represent the same database row, the `Map` treats them as two different keys.

Safe practices generally include:

- Using key entities loaded in **the same persistence context** as the `Map` being manipulated.
- Resolving request key IDs to appropriate managed references.
- Defining stable equality if lookups across distinct instances are required.
- Not constructing a bare `Region` holding only an ID and assuming it automatically works as an equivalent key in every `Map`.

## 11. Updating a Map Key Is Not Like Updating a Map Value

For a basic `Map`:

```java
settings.put("theme", "light");
```

replaces the value for key `"theme"`.

Changing key `theme` to `ui-theme` should be expressed as:

```java
String value = settings.remove("theme");

if (value != null) {
    settings.put("ui-theme", value);
}
```

If `null` is a valid value, check `containsKey` before removing to distinguish "absent" from "present with null value".

With entity keys:

```java
PricingRule rule = rulesByRegion.remove(oldRegion);

if (rule != null) {
    rulesByRegion.put(newRegion, rule);
}
```

This **changes the `Region` key link**. It should not be implemented by mutating `oldRegion.id` or changing `Region`'s business key to "turn" it into another region.

**Entity identity should never be arbitrarily mutated.** If the same `PricingRule` now applies to a different `Region`, update the `Map` entry/association per business logic; if history must be preserved, use a dedicated association entity with effective dates.

### 11.1. Replacing the Value for the Same Entity Key

```java
plan.assignRule(region, newRule);
```

At the `Map` level, `Region` stays the same key while the value switches from `oldRule` to `newRule`. On persist, association changes may update the `rule_id` column in the join table or perform delete/insert operations depending on the provider.

If `PricingRule` belongs to only one plan and has `UNIQUE(rule_id)`, the service must guard against reusing a `newRule` already belonging to another plan.

### 11.2. Do Not Mutate Collections Directly from Outside the Entity

A setter such as:

```java
public void setRulesByRegion(Map<Region, PricingRule> newRules) {
    this.rulesByRegion = newRules;
}
```

makes it easy for callers to bypass validation, ownership rules, and provider collection tracking—especially if replacing an already-loaded persistent wrapper.

Provide `assignRule` and `removeRegion` methods, and if a full replacement is needed, implement a **diff-based** method adding/removing entries under entity/service control.

## 12. Synchronizing the Full Key Set from an API Request

Suppose an API sends:

```json
{
  "planId": 5,
  "rules": [
    {"regionId": 2, "ruleId": 12},
    {"regionId": 3, "ruleId": 15}
  ]
}
```

This is **a description of client intent**, not JPA entities ready to `merge` directly.

The service must:

1. Verify the caller has permission to edit the plan.
2. Load the managed `PricingPlan` in a transaction.
3. Verify `regionId` values do not repeat; each `Region` is one key.
4. Load valid `Region` and `PricingRule` entities by ID.
5. Verify the rules are permitted for that plan/region.
6. Compare current keys against the desired key set.
7. Call remove/assign helpers on the JPA-managed `Map`.
8. Commit the transaction; handle unique/FK/locking conflicts if any.

This assumes a `DesiredRuleAssignment` list carrying region ID and rule ID:

```java
// Service-layer pseudocode.
Map<Long, Long> desiredRuleIdsByRegionId = ...;

// 1) Load managed plan.
// 2) Load managed Region and PricingRule by ID.
// 3) Read existing regionId keys.
// 4) Remove entries whose regionId is absent from desired.
// 5) Put/replace entries whose value differs.
// 6) Commit within transaction.
```

With entity-keyed `Map`s, comparing by ID in the service layer is often clearer than comparing detached key instances with `HashMap.equals`. Still, when modifying the persistent `Map`, use key entities conforming to your chosen equality rules.

### 12.1. Why Not `merge` the Whole Object Graph from JSON?

If clients send nested `Region`/`PricingRule` objects with varying fields, `merge` can trigger unintended edits beyond updating links, depending on cascades. It also makes validation and authorization much harder to control.

APIs should pass **IDs or reference codes**, while services resolve them into safe entity references and update associations per business logic.

## 13. Database Constraints for Map Keys

### 13.1. Basic Keys: Unique per Owner and Key

With `account_preference`:

```sql
PRIMARY KEY (account_id, preference_key)
```

or:

```sql
UNIQUE (account_id, preference_key)
```

ensures an account cannot have two preferences with the same key.

### 13.2. Entity Keys: Unique per Owner and Entity Key FK

With `pricing_plan_rule`:

```sql
UNIQUE (plan_id, region_id)
```

ensures within a single plan, a `Region` has at most one `PricingRule`. This mirrors the `Map`'s **key uniqueness** constraint in the database.

### 13.3. Foreign Keys Protecting Entity Key References

```sql
FOREIGN KEY (region_id) REFERENCES region(id)
```

guarantees the referenced `Region` key exists under database constraints. `@MapKeyJoinColumn` expresses the entity-key mapping intent; schema migrations must maintain the actual FKs in real environments.

### 13.4. Is Uniqueness of the Value Entity Needed?

That depends on the value's relationship type:

- `@OneToMany`: a value entity normally belongs to one owner within the same relationship, so prevent it from being linked to multiple owners.
- `@ManyToMany`: value entities can be referenced by multiple owners; the join table uses a different uniqueness constraint.
- When the same value entity can attach to multiple keys in the same `Map`, verify this matches business logic and does not conflict with mapping multiplicity.

Do not copy unique constraints blindly across models. Decide based on one-to-many vs. many-to-many semantics of the **value entity**, not merely from the `Map` type.

### 13.5. Concurrency and Race Conditions

Two transactions may both observe that `Region 2` has no rule in `PricingPlan 5`, then both insert one:

```text
Transaction A                       Transaction B
--------------------------------    --------------------------------
Load Plan 5                         Load Plan 5
No Region 2 yet                     No Region 2 yet
Put(Region 2, Rule A)               Put(Region 2, Rule B)
Flush                               Flush
COMMIT                              COMMIT or conflict/overwrite
```

The outcome depends on isolation level, provider strategy, and active locks. However, **a `HashMap` inside each transaction cannot guarantee uniqueness across two transactions**.

Add `UNIQUE(plan_id, region_id)` in the DB, and if the business must prevent lost updates or enforce versioning rules, consider `@Version` and appropriate locking/transaction isolation.

## 14. `@MapKeyJoinColumns` When the Entity Key Has a Composite Key

Suppose `TaxJurisdiction` is identified by two components:

- `countryCode`.
- `subdivisionCode`.

The composite key can be represented with `@EmbeddedId`:

```java
@Embeddable
public class TaxJurisdictionId
        implements java.io.Serializable {

    private String countryCode;
    private String subdivisionCode;

    protected TaxJurisdictionId() {
    }

    public TaxJurisdictionId(
            String countryCode,
            String subdivisionCode
    ) {
        this.countryCode = countryCode;
        this.subdivisionCode = subdivisionCode;
    }

    public String getCountryCode() {
        return countryCode;
    }

    public String getSubdivisionCode() {
        return subdivisionCode;
    }

    @Override
    public boolean equals(Object o) {
        if (this == o) return true;
        if (!(o instanceof TaxJurisdictionId other)) return false;
        return java.util.Objects.equals(countryCode, other.countryCode)
            && java.util.Objects.equals(
                subdivisionCode, other.subdivisionCode
            );
    }

    @Override
    public int hashCode() {
        return java.util.Objects.hash(
            countryCode, subdivisionCode
        );
    }
}
```

Key entity:

```java
@Entity
public class TaxJurisdiction {

    @EmbeddedId
    private TaxJurisdictionId id;

    private String name;

    protected TaxJurisdiction() {
    }
}
```

When a `Map` uses `TaxJurisdiction`—an entity with **two identity columns**—as its key, the join table needs **two FK columns**. Jakarta Persistence provides `@MapKeyJoinColumns` to declare multiple key join columns:

```java
@OneToMany
@JoinTable(
    name = "plan_tax_rule",
    joinColumns = @JoinColumn(name = "plan_id"),
    inverseJoinColumns = @JoinColumn(name = "rule_id")
)
@MapKeyJoinColumns({
    @MapKeyJoinColumn(
        name = "key_country_code",
        referencedColumnName = "countryCode"
    ),
    @MapKeyJoinColumn(
        name = "key_subdivision_code",
        referencedColumnName = "subdivisionCode"
    )
})
private Map<TaxJurisdiction, PricingRule> taxRules;
```

This snippet is an **annotation structure template**. `referencedColumnName` must match the **mapped database column name in the key entity**, not just the Java field name. Thus, if `TaxJurisdictionId` declares `@Column(name = "country_code")` and `@Column(name = "subdivision_code")`, use those column names accordingly:

```java
@MapKeyJoinColumns({
    @MapKeyJoinColumn(
        name = "key_country_code",
        referencedColumnName = "country_code"
    ),
    @MapKeyJoinColumn(
        name = "key_subdivision_code",
        referencedColumnName = "subdivision_code"
    )
})
```

With composite keys, multi-column FKs, column order, nullability, and unique constraints must align with the schema. Do not use a single `@MapKeyJoinColumn` to reference a composite-key entity and assume JPA will guess the remaining column.

### 14.1. Do Not Confuse `@MapKeyJoinColumns` with `@JoinColumns`

- `@JoinColumns` normally configures **multiple FK columns of an association**.
- `@MapKeyJoinColumns` specifies **multiple FK columns used for a `Map`'s entity key**.
- `@JoinTable.inverseJoinColumns` still links the **value** entity in a join-table association.

A `Map` with both a **composite entity key** and a **composite entity value** may involve multiple column groups; always sketch the schema first so key and value roles are never swapped.

## 15. Can a Map Key Be an Embeddable?

Some `Map`s want a key that is a **multi-component value object**, such as:

```java
@Embeddable
public class LocaleKey {
    private String language;
    private String country;

    protected LocaleKey() {
    }

    public LocaleKey(String language, String country) {
        this.language = language;
        this.country = country;
    }

    // Getters, equals, hashCode defined appropriately.
}
```

If the map key is an **embeddable** rather than an entity, you **do not** use `@MapKeyJoinColumn` merely because it has multiple fields. An embeddable key has **value** semantics and no separate entity ID.

Mapping the embeddable key's columns can use attribute-override rules for `Map` keys with `key.<attribute>` paths, as illustrated below:

```java
@ElementCollection
@CollectionTable(
    name = "localized_setting",
    joinColumns = @JoinColumn(name = "owner_id")
)
@AttributeOverrides({
    @AttributeOverride(
        name = "key.language",
        column = @Column(name = "language_code")
    ),
    @AttributeOverride(
        name = "key.country",
        column = @Column(name = "country_code")
    )
})
@Column(name = "localized_value")
private Map<LocaleKey, String> localizedSettings =
    new HashMap<>();
```

Meaning:

- `LocaleKey` is mapped into **two basic columns**.
- `@AttributeOverride(name = "key.language", ...)` and `key.country` target attributes **of the embeddable map key**.
- There is no `LocaleKey` entity table and no FK pointing to one.
- Add a unique key on `owner_id, language_code, country_code` if business rules require one value per locale.

This is a critical distinction: **a multi-column key** does not imply **an entity key**.

If the key is a composite-key entity, use entity identity/`@MapKeyJoinColumns` as appropriate; if the key is an embeddable, map the embeddable's value attributes.

## 16. `@MapKeyClass` and Generic Type Information

In Java, declare `Map` with generics:

```java
private Map<Region, PricingRule> rulesByRegion;
```

Then JPA can usually infer `K` as `Region` and `V` as `PricingRule` from Java metadata.

`@MapKeyClass` relates to the key type in certain mappings where generic types do not provide sufficient information. It **does not replace** `@MapKeyColumn` or `@MapKeyJoinColumn`:

- `@MapKeyClass` specifies the **Java class of the key**.
- `@MapKeyColumn` specifies the **basic key column**.
- `@MapKeyJoinColumn` specifies the **entity key FK**.
- `@MapKey` specifies the **attribute on the value entity used as the key**.

Prefer explicit generics in modern Java code. Using raw `Map` sacrifices type safety and makes mappings harder for both readers and providers to resolve.

## 17. Fetching and Performance with Maps

### 17.1. Maps Are Persistent Collections

A `Map` mapped with `@ElementCollection`, `@OneToMany`, or `@ManyToMany` is a **collection-valued attribute** in JPA.

Example:

```java
PricingPlan plan =
    entityManager.find(PricingPlan.class, 5L);

// Depending on fetch strategy/provider, accessing the collection
// may trigger SQL:
Map<Region, PricingRule> entries =
    plan.getRulesByRegion();
```

By default, collection relationships and element collections use `FetchType.LAZY` in JPA, though `LAZY` is a fetch hint and SQL details depend on the provider. With entity keys, accessing key properties like `region.getCode()` may require extra SQL if key references are not yet fully initialized.

### 17.2. Avoid Blindly Accessing Maps in Bulk

```java
List<PricingPlan> plans = entityManager.createQuery(
    "select p from PricingPlan p",
    PricingPlan.class
).getResultList();

for (PricingPlan plan : plans) {
    System.out.println(plan.getRulesByRegion().size());
}
```

If each `Map` loads separately, this can produce **N+1 SELECTs**. With a `Map` where both entity keys and values must be read, additional queries can become even more complex due to linked entities.

Remedies by use case:

- Query projections fetching only the needed columns.
- `JOIN FETCH` when the entire `Map` is genuinely needed and row counts are reasonable.
- Entity graphs matching loading needs.
- Batch fetching where supported by the provider.
- Paginating owning entities and loading collections with a clear strategy.

### 17.3. Fetch Joins Can Multiply Rows

Example:

```java
List<PricingPlan> plans = entityManager.createQuery(
    """
    select distinct p
    from PricingPlan p
    left join fetch p.rulesByRegion
    where p.id in :ids
    """,
    PricingPlan.class
)
.setParameter("ids", List.of(5L, 6L))
.getResultList();
```

A plan with 20 keys can appear in 20 SQL result rows. The provider reconstructs the collection from those rows, yet data transfer volume can grow large. Be careful combining collection fetch joins with pagination, because SQL limits no longer correspond directly to owning entity counts.

**Do not slap EAGER everywhere just to avoid N+1**. `EAGER` can load unused data or trigger secondary `SELECT`s. Inspect real SQL and pick an appropriate fetch plan.

### 17.4. Do Not Return Entity Maps Directly as JSON

If an API serializes an entity containing an entity-keyed `Map`:

```java
Map<Region, PricingRule> rulesByRegion;
```

problems arise:

- Standard JSON object keys require string property names, not arbitrary Java entity objects.
- The serializer must choose how to stringify `Region`, possibly calling `toString` or a custom mechanism, which is unstable as an API contract.
- Accessing keys/values can trigger lazy loading.
- Cyclic references can occur if key/value entities point back.
- Unintended internal attributes may be exposed.

APIs should use DTOs such as:

```java
public record PricingRuleResponse(
    Long regionId,
    String regionCode,
    Long ruleId,
    BigDecimal multiplier
) { }

public record PricingPlanResponse(
    Long planId,
    List<PricingRuleResponse> rules
) { }
```

Decoupling HTTP representation from the persistent `Map` explicitly controls exposed payloads and avoids relying on how the JPA provider constructs key entities.

## 18. Maps and Association Ownership

### 18.1. `@OneToMany(mappedBy = ...)` Using a Map Is Still the Inverse Side

Earlier example:

```java
@OneToMany(mappedBy = "warehouse")
@MapKey(name = "sku")
private Map<String, InventoryItem> itemsBySku;
```

The owner of the **Warehouse–InventoryItem association** is:

```java
@ManyToOne
@JoinColumn(name = "warehouse_id")
private Warehouse warehouse;
```

`@MapKey(name = "sku")` only specifies the **`Map` key**; it does not transfer FK ownership to `Warehouse.itemsBySku`.

If code only calls:

```java
warehouse.getMutableItemsBySku().put(item.getSku(), item);
```

without setting `item.warehouse = warehouse`, the SQL link may not be persisted properly. Provide helpers updating both the owning side and inverse `Map`, validating duplicate SKUs and constraints.

### 18.2. Unidirectional Join-Table Maps Have Ownership on the Collection

With:

```java
@OneToMany
@JoinTable(...)
@MapKeyJoinColumn(...)
private Map<Region, PricingRule> rulesByRegion;
```

the collection declares the join-table association. Adding/removing entries on this collection writes/deletes join rows, unlike an inverse `Map` using `mappedBy`.

### 18.3. Do Not Mix Up Different Meanings of "Key"

Distinguish:

- **Map key `K`:** lookup key in the Java `Map`.
- **Entity primary key:** `@Id`.
- **SQL foreign key:** column referencing another table.
- **Join table primary key:** one or more columns identifying a join row.
- **Business key:** domain-meaningful code, such as `Region.code`.

An entity key `Region` has primary key `id`, is referenced in the join table by FK `region_id`, and serves in the Java `Map` as the **key object**. These three conceptual layers are connected, not identical.

## 19. When Should You Drop Map and Use an Association Entity?

A `Map` like:

```java
Map<Region, PricingRule> rulesByRegion;
```

works well when each plan–region pair simply links to one `PricingRule`. However, if applying a rule to a region also carries:

- `effectiveFrom` and `effectiveTo`.
- Approver.
- Pending approval status.
- Priority order.
- Historical versions.
- Sales-channel pricing conditions.
- Multiple concurrent rules for the same region.

then the join table carries **its own business data**.

Example:

```text
pricing_plan_region_rule
+---------------+----------------+
| id (PK)       |                |
| plan_id (FK)  |                |
| region_id (FK)|                |
| rule_id (FK)  |                |
| valid_from    |                |
| valid_to      |                |
| priority      |                |
| status        |                |
+---------------+----------------+
```

Consider an entity:

```java
@Entity
@Table(name = "pricing_plan_region_rule")
public class PricingPlanRegionRule {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "plan_id")
    private PricingPlan plan;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "region_id")
    private Region region;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "rule_id")
    private PricingRule rule;

    private java.time.LocalDate validFrom;
    private java.time.LocalDate validTo;
    private int priority;

    protected PricingPlanRegionRule() {
    }
}
```

When multiple rules apply to one region over time, a single `Map<Region, PricingRule>` cannot represent the full history. You can use `List<PricingPlanRegionRule>`, queries filtered by region/date, or a custom domain structure.

**Do not cram join-row metadata into `@MapKeyJoinColumn`.** This annotation specifies the key entity's FK; it does not turn the association itself into an entity.

## 20. Common Misconceptions

### 20.1. "`@MapKeyColumn` maps Map keys for every type K"

**False.** It fits basic key columns. If `K` is entity `Region`, use an entity-key mapping like `@MapKeyJoinColumn` or `@MapKey` depending on the key's source.

### 20.2. "`@MapKeyJoinColumn` is the column referencing the value entity"

**False.** It is for the **entity key**. Inside `@JoinTable`, `inverseJoinColumns` maps the FK to the value entity, while `@MapKeyJoinColumn` maps the FK to the key entity.

### 20.3. "A Map with two entities only needs two FKs"

Not necessarily. In `PricingPlan`'s join-table `Map<Region, PricingRule>`, each link row holds FKs to **the owning plan**, **the `Region` key**, and **the `PricingRule` value**: three distinct reference roles.

### 20.4. "`@MapKey(name = "sku")` creates an extra map key column"

No. It derives the key from **the persistent `sku` attribute on the value entity**. If column `sku` already exists, JPA uses that very column when building the `Map`.

### 20.5. "Editing `item.sku` immediately updates the Map key"

Do not assume so. A `Map` key built from a value property may **not automatically synchronize** when that property changes. Use helpers or stable keys.

### 20.6. "If the Map key is an entity, the key never changes"

Entity identity is stable, yet the object might have a `hashCode` based on mutable attributes or an unassigned ID. Using entities as `HashMap` keys requires stable equality and hashing.

### 20.7. "Adding `CascadeType.ALL` automatically manages both key entities and value entities"

Do not rely on that assumption. Cascade on a `Map` relationship applies to **value entities**; catalog key entities are usually managed separately. Especially never auto-delete key `Region`s on entry removal.

### 20.8. "Removing a Map entry definitely deletes both the value entity and the key entity"

False. For `@ElementCollection`, it deletes the collection value row; for a join table, it deletes the association link per mapping; the key entity is not deleted automatically. Whether the value entity is deleted depends on cascade/orphan removal and business rules.

### 20.9. "Using `HashMap` means the DB does not need `UNIQUE`"

False. `HashMap` only prevents duplicates inside one Java instance via equality. The DB needs unique constraints to protect data under concurrent transactions.

### 20.10. "`@MapKeyJoinColumn` is identical to the Map owner's `@JoinColumn`"

No. `@JoinColumn` inside `@JoinTable.joinColumns` references **the `Map`'s owning entity**; `@MapKeyJoinColumn` references **the key entity**. Confusing the two FKs produces broken schemas or SQL.

### 20.11. "An entity key must be serialized as a JSON object key"

No. Java `Map`s can use objects as keys, whereas JSON objects generally require string property names. Use proper DTOs/representations at API boundaries.

### 20.12. "`Map.put` always emits exactly one INSERT or UPDATE"

Not guaranteed by JPA. The provider chooses dirty-checking/collection-synchronization strategies. Expect only consistent persisted state after a valid flush/commit, not a fixed statement count.

### 20.13. "Putting `mappedBy` on the Map already synchronizes both sides"

No. `mappedBy` specifies the inverse side of an association; code must still synchronize the owning reference/collection and the inverse `Map` when modifying bidirectional links.

### 20.14. "A multi-column embeddable key uses `@MapKeyJoinColumns`"

No. `@MapKeyJoinColumns` is for **entities with composite identifiers**. Embeddable keys map basic attributes of the value object, e.g., via `@AttributeOverride` with `key.*` paths.

### 20.15. "Having `@MapKeyJoinColumn` means JDBC/JPA automatically looks up valid key entities from user codes"

No. You must query or obtain managed references by identity, check existence/authorization, and handle FKs. Annotations declare mappings; they do not perform business validation.

## 21. Process for Designing a Map in JPA

Use the following sequence whenever encountering a new `Map<K, V>`:

1. **Determine what business need the `Map` serves.** Do you truly need key lookup, or would `List`/`Set` plus a query suffice?
2. **Classify `K`.** Is `K` basic, enum, value object/embeddable, or an entity?
3. **Classify `V`.** Is `V` basic/embeddable or an entity with identity?
4. **Determine where the key lives.** Is it a dedicated column in a collection table, a dedicated FK to an entity, or an already-mapped attribute of the value entity?
5. **Choose the key annotation.** `@MapKeyColumn`, `@MapKeyJoinColumn`, or `@MapKey(name=...)` matching the model.
6. **Choose the collection mapping.** `@ElementCollection`, `@OneToMany`, `@ManyToMany`; decide between `@CollectionTable`/`@JoinTable` or an FK on the value table.
7. **Draw the tables and FKs.** Identify owner, key, and value columns; do not rely solely on annotation names.
8. **Establish unique constraints.** One owner + one key has at most one value under `Map` semantics.
9. **Design stable equality.** Especially for entity keys with post-persist generated IDs.
10. **Define update workflows.** Mutate managed entities inside transactions; use helpers and avoid replacing the `Map` externally.
11. **Specify lifecycles.** Does deleting an entry delete the value? Is the key entity a shared catalog? Is cascade or orphan removal needed?
12. **Measure actual fetching and SQL.** Review `Map` size, lazy loading, join fetching, and DTO/API limits.
13. **When the link has its own metadata,** evaluate switching to an association entity instead of forcing it into a plain `Map`.

Decision diagram:

```text
                      Persistent Map<K, V>
                               |
                               v
                         Is K an entity?
                         /           \
                       No            Yes
                        |             |
                        v             v
                 Key is basic     Key comes from property
                 or embeddable    of value entity V?
                        |             /        \
                        |           Yes        No
                        v            |           |
               Basic key column      v           v
               @MapKeyColumn      @MapKey     @MapKeyJoinColumn
               (or overrides)   (name=...)  (key entity FK)
                        \            |           /
                         \           |          /
                          +----------+---------+
                                     |
                                     v
                         Is V basic/embeddable
                         or an entity association?
                                     |
                         +-----------+-----------+
                         |                       |
                         v                       v
                  @ElementCollection      @OneToMany / @ManyToMany
                         |                       |
                         v                       v
                  @CollectionTable         @JoinTable or
                  if needed                appropriate FK/value table
                         \                       /
                          +----------+----------+
                                     |
                                     v
                          Unique/FK constraints,
                          equality, transactions,
                          fetching, and lifecycle
```

## 22. Practice Exercises

### Exercise 1: Reading `@MapKeyColumn`

Given:

```java
@ElementCollection
@CollectionTable(
    name = "product_attribute",
    joinColumns = @JoinColumn(name = "product_id")
)
@MapKeyColumn(name = "attribute_name")
@Column(name = "attribute_value")
private Map<String, String> attributes;
```

**Question:** Which column is the `Map` key, which is the value, and which is the FK to the owner?

**Hint:** `attribute_name` is the key; `attribute_value` is the value; `product_id` links collection rows to `Product`. Nothing in `attribute_name` automatically references another entity merely because of `@MapKeyColumn`.

### Exercise 2: Entity as Key

Map:

```java
private Map<Region, PricingRule> rulesByRegion;
```

Both `Region` and `PricingRule` are entities, and `PricingPlan` owns the `Map`; the schema has join table `plan_rule` with columns `plan_id`, `region_id`, and `rule_id`.

**Question:** Which annotation maps `region_id`? Which annotation maps `rule_id`?

**Hint:** `@MapKeyJoinColumn(name = "region_id")` maps the entity **key**. `@JoinTable.inverseJoinColumns = @JoinColumn(name = "rule_id")` maps the entity **value**.

### Exercise 3: Distinguishing `@MapKey`

```java
@OneToMany(mappedBy = "department")
@MapKey(name = "employeeCode")
private Map<String, Employee> employeesByCode;
```

**Question:** Is a separate `map_key` column required?

**Hint:** No. The key comes from the already-persistent `Employee.employeeCode` attribute. The value mapping `Employee.department` holds the FK to `Department`.

### Exercise 4: Editing a Key Property After Load

`employeesByCode` contains `"EMP-01" -> Employee X`. Code changes `X.employeeCode` to `"EMP-99"`.

**Question:** Is `employeesByCode.get("EMP-99")` guaranteed to return `X` immediately?

**Hint:** No. JPA does not guarantee keys in an already-loaded `Map` automatically update to the new property value. Use controlled key/entry-update helpers or avoid mutating key attributes.

### Exercise 5: Enum Keys

`Map<CurrencyCode, BigDecimal> rates`, and the database must store codes `"USD"`, `"VND"`.

**Question:** Which annotation is for the enum in the key position?

**Hint:** `@MapKeyEnumerated(EnumType.STRING)` combined with `@MapKeyColumn` to name the key column explicitly. Do not confuse it with `@Enumerated` on a single enum attribute.

### Exercise 6: Value Object Keys with a Converter

`FeatureCode` is a record wrapping `String`, used as the key of `Map<FeatureCode, Boolean>`.

**Question:** Does `FeatureCode` need to be an entity to use `@MapKeyJoinColumn`?

**Hint:** No. If it is a basic value type with an appropriate converter, use `@MapKeyColumn` for the key column and `@Convert(attributeName = "key", converter=...)` for its representation.

### Exercise 7: Composite-Key Entity

`TaxJurisdiction` has an identity consisting of `country_code` and `subdivision_code`. A `Map` uses `TaxJurisdiction` as its entity key.

**Question:** Is a single-column `@MapKeyJoinColumn` enough?

**Hint:** You must map all FK columns of the composite identifier; use `@MapKeyJoinColumns` with each `referencedColumnName` matching the SQL columns of the key entity.

### Exercise 8: Embeddable Keys

`LocaleKey(language, country)` is an `@Embeddable`, not an entity. `Map<LocaleKey, String>` needs two key columns.

**Question:** Should you use `@MapKeyJoinColumns` or attribute overrides?

**Hint:** Use embeddable mapping with `@AttributeOverride(name = "key.language", ...)` and `key.country`; do not use entity-key FK annotations when there is no entity key.

### Exercise 9: Concurrent Updates

Two requests concurrently `put` the same `Region` key for the same `PricingPlan`, assigning two different `PricingRule`s.

**Question:** Does Java `Map` guarantee the DB retains only one row matching the intended choice?

**Hint:** No. Each transaction has its own `Map`; you need a unique constraint `(plan_id, region_id)`, a locking/concurrency strategy, and conflict-resolution rules.

### Exercise 10: Removing an Entry

`Map<Region, PricingRule>` contains `Region` `VN`. A service calls `removeRegion(vn)`.

**Question:** Is the `Region` entity deleted?

**Hint:** Not by default. The operation deletes the `Map` link in the join table; `Region` is a key entity with its own lifecycle. Whether the `PricingRule` value is deleted depends on mapping/lifecycle, not merely `Map.remove`.

### Exercise 11: Choosing Map vs. Association Entity

A plan has **multiple rules for the same `Region`**, each with `validFrom` and `validTo`.

**Question:** Is `Map<Region, PricingRule>` sufficient?

**Hint:** No; a `Map` key points to only one value at a time in memory. Consider an association entity `PricingPlanRegionRule` carrying `region`, `rule`, and effective period, or a different query model.

### Exercise 12: Spotting N+1

A service loads 200 `PricingPlan`s and iterates over each plan's `rulesByRegion` to count rules.

**Question:** Why can this emit many SQL statements, and what is a simple alternative if only counts are needed?

**Hint:** `Map` is a lazy collection; each plan may trigger separate queries. When only counts are needed, use a JPQL aggregate/projection query per plan instead of loading entire `Map`s and key/value entities.

## 23. Key Takeaways

- **`@MapKeyColumn` is for basic/value key columns**, e.g., `Map<String, String>` in `@ElementCollection`.
- **`@MapKeyJoinColumn` is for entity keys**, mapping the FK to the key entity in an appropriate join table.
- **`@MapKey(name = "...")` uses a persistent attribute of the value entity as the `Map` key**; the key does not need its own separate column.
- **`@MapKeyEnumerated`, `@MapKeyTemporal`, and `@Convert(attributeName = "key")`** handle specific basic key types; do not equate them with entity-key associations.
- **A `Map` can involve an owning entity, a key entity, and a value entity**: understand all three FK roles when using a join table.
- **Key entities have their own identity and lifecycle.** Deleting a `Map` entry does not delete the key entity by default.
- **`equals/hashCode` stability is critical**, especially when keys are entities with auto-generated IDs, proxies, or mutable attributes.
- **DB `UNIQUE`/`PK`/`FK` constraints remain necessary** to protect one-key–one-value semantics under concurrent transactions.
- **Changing a property used as a `@MapKey` does not automatically synchronize keys in a loaded `Map`**; prefer stable keys or controlled helpers.
- **Bidirectional one-to-many relationships still have an owner/inverse side**: `@MapKey` does not replace `mappedBy` and `@ManyToOne`.
- **When an association has its own data or multiple values per key**, consider an association entity rather than forcing everything into a single `Map`.
- **Fetching and APIs are separate decisions**: entity-keyed `Map`s can generate extra SQL and should not be serialized directly as JSON object keys.

Whenever you encounter a `Map<K, V>` attribute in JPA, **sketch the entry storage table and highlight the owner column, the key `K` column, and the value `V` column(s)**. If the key is basic data, think `@MapKeyColumn`; if the key is an independent entity, think `@MapKeyJoinColumn`; if the key is an attribute of the value entity, think `@MapKey`. This classification helps pick the right annotation, avoid confusing `Map` keys with primary/foreign keys, and keep Java and database data consistent.
