# @Embedded and Flattening Objects into Columns

In Java, a business entity often contains small **value objects** to keep source code readable. For example, a customer profile has two addresses: a billing address and a shipping address. Rather than placing six fields—`billingStreet`, `billingCity`, `billingPostalCode`, `shippingStreet`, `shippingCity`, `shippingPostalCode`—directly on one Java class, we want to represent them with two properties of the same `PostalAddress` type.

In **Spring Data Cassandra**, the `@Embedded` annotation enables this **without creating an object-typed column in Cassandra**: the properties of the value object are **flattened** into individual columns on the **same table**. This conversion is handled by Spring Data Cassandra's mapping infrastructure, including `MappingCassandraConverter`.

This lesson belongs to the **Entity Mapping** chapter of the **SPRING_DATA_CASSANDRA** module. You will learn the syntax and behavior of `@Embedded`, how to use `prefix` to prevent column name collisions, the difference between `USE_NULL` and `USE_EMPTY`, how to write entities/repositories/`CassandraTemplate` matching the CQL schema, and the limits of flattening in distributed data modeling.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why `@Embedded` organizes Java code into value objects while still persisting as **regular columns** in a Cassandra table.
2. Write a CQL schema matching an entity with `@Embedded.Nullable(prefix = "...")` or `@Embedded.Empty(...)`.
3. Predict mapping outcomes when **all** or only **some** of the embedded columns are `null`.
4. Distinguish `@Embedded` from `@UserDefinedType` (UDT) and `@PrimaryKeyClass`.
5. Use `CassandraRepository` or `CassandraTemplate` to read a flattened entity, then verify the data in `cqlsh`.
6. Avoid common mistakes: colliding column names, nesting multiple embedded objects, Java/CQL schema mismatches, and querying regular columns without an appropriate access path.

## 2. What Does @Embedded Do to Data?

Suppose a customer profile has a `billingAddress` property:

```java
public class PostalAddress {
    private String street;
    private String city;
    private String postalCode;
}

public class CustomerProfile {
    private UUID customerId;
    private PostalAddress billingAddress;
}
```

At the code layer, `PostalAddress` is a meaningful domain object. When `billingAddress` is annotated with `@Embedded`, Spring Data Cassandra maps its three child properties to three columns on the parent table, such as:

| Java Property Path | Flattened CQL Column |
|---|---|
| `billingAddress.street` | `billing_street` |
| `billingAddress.city` | `billing_city` |
| `billingAddress.postalCode` | `billing_postal_code` |

To achieve these exact names, the example uses `prefix = "billing_"` on the embedded field and `@Column("postal_code")` on `postalCode`. Underscores and naming rules depend on annotations and the naming strategy; do not assume every version translates camelCase to snake_case identically.

```mermaid
flowchart LR
    A["CustomerProfile in Java"] --> B["customerId: UUID"]
    A --> C["billingAddress: PostalAddress"]
    C --> D["street"]
    C --> E["city"]
    C --> F["postalCode"]
    B --> G["CQL: customer_id"]
    D --> H["CQL: billing_street"]
    E --> I["CQL: billing_city"]
    F --> J["CQL: billing_postal_code"]
```

**Core point:** Cassandra does not store a structured `PostalAddress` object inside a `billingAddress` column. It stores cells for `billing_street`, `billing_city`, and `billing_postal_code` just like any other CQL columns. The annotation simply guides **mapping between the Java model and the Cassandra row**.

### 2.1. @Embedded Creates No Extra Tables or Relationships

No separate `postal_address` table is created. There are no foreign keys or join operations. A single read of a `customer_profiles` row maps directly into `CustomerProfile` and two `PostalAddress` instances without querying secondary tables.

This is useful because Cassandra tables are designed **around query patterns**, avoiding relational SQL joins. Grouping related fields into a value object improves code maintainability while keeping a flat table structure suited to the read path.

### 2.2. @Embedded Is a Spring Data Cassandra Annotation

In Spring Data Cassandra 3.x/4.x, the annotation lives in package:

```java
import org.springframework.data.cassandra.core.mapping.Embedded;
```

Do not confuse it with `@Embedded` from **JPA/Jakarta Persistence** or other Spring Data modules. Sharing an annotation name does not imply the same storage layout or constraints.

In Spring Data Cassandra, `onEmpty` is a **required** attribute on the base `@Embedded` annotation. Thus, for example:

```java
@Embedded(onEmpty = Embedded.OnEmpty.USE_NULL, prefix = "billing_")
private PostalAddress billingAddress;
```

is equivalent in mapping intent to the shorthand form:

```java
@Embedded.Nullable(prefix = "billing_")
private PostalAddress billingAddress;
```

The two common shortcuts are `@Embedded.Nullable` and `@Embedded.Empty`. The `onEmpty` attribute is explained in detail in Section 5.

## 3. Complete Example: Two Addresses on the Same Table

Requirement: the system stores one profile per customer with a display name, billing address, and shipping address. In Java, both addresses share the `PostalAddress` type; in Cassandra, they are stored as **two separate column groups**.

### 3.1. CQL Table Definition

Assume the `shop` keyspace already exists and the application's `CqlSession` is configured to use it:

```sql
CREATE TABLE IF NOT EXISTS shop.customer_profiles (
    customer_id uuid PRIMARY KEY,
    display_name text,

    billing_street text,
    billing_city text,
    billing_postal_code text,

    shipping_street text,
    shipping_city text,
    shipping_postal_code text
);
```

The **primary key** is solely `customer_id`. The `billing_*` and `shipping_*` columns are **regular columns**. `@Embedded` does not add them to the partition key and does not create clustering columns.

Since this table stores one row per `customer_id`, the target query is:

```sql
SELECT customer_id, display_name,
       billing_street, billing_city, billing_postal_code,
       shipping_street, shipping_city, shipping_postal_code
FROM shop.customer_profiles
WHERE customer_id = 11111111-1111-1111-1111-111111111111;
```

The query provides the full partition key, so Cassandra can locate the target partition and replicas. `@Embedded` **does not interfere** with partition routing, consistency levels, or paging.

### 3.2. The PostalAddress Class

Create `PostalAddress.java`:

```java
import org.springframework.data.cassandra.core.mapping.Column;

public class PostalAddress {

    @Column("street")
    private String street;

    @Column("city")
    private String city;

    @Column("postal_code")
    private String postalCode;

    public PostalAddress() {
    }

    public PostalAddress(String street, String city, String postalCode) {
        this.street = street;
        this.city = city;
        this.postalCode = postalCode;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public String getCity() {
        return city;
    }

    public void setCity(String city) {
        this.city = city;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

This class is a **Java domain value object** and needs neither `@Table` nor `@UserDefinedType`. Its properties use a simple type (`String`) that converters map to CQL `text`.

Declaring `@Column` makes each column suffix explicit. For instance, `postalCode` resolves to `postal_code` before Spring Data prepends the embedded field's `prefix`.

A no-arg constructor and setters make object instantiation during reads easy to follow. Spring Data also supports constructor mapping for immutable value objects; if using a record or immutable constructor, verify that constructor parameters map cleanly and that `USE_EMPTY` can instantiate the type when all child values are null.

### 3.3. The CustomerProfile Class

Create `CustomerProfile.java`:

```java
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.Embedded;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("customer_profiles")
public class CustomerProfile {

    @PrimaryKey("customer_id")
    private UUID customerId;

    @Column("display_name")
    private String displayName;

    @Embedded.Nullable(prefix = "billing_")
    private PostalAddress billingAddress;

    @Embedded.Empty(prefix = "shipping_")
    private PostalAddress shippingAddress;

    public CustomerProfile() {
    }

    public CustomerProfile(
        UUID customerId,
        String displayName,
        PostalAddress billingAddress,
        PostalAddress shippingAddress
    ) {
        this.customerId = customerId;
        this.displayName = displayName;
        this.billingAddress = billingAddress;
        this.shippingAddress = shippingAddress;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public void setCustomerId(UUID customerId) {
        this.customerId = customerId;
    }

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }

    public PostalAddress getBillingAddress() {
        return billingAddress;
    }

    public void setBillingAddress(PostalAddress billingAddress) {
        this.billingAddress = billingAddress;
    }

    public PostalAddress getShippingAddress() {
        return shippingAddress;
    }

    public void setShippingAddress(PostalAddress shippingAddress) {
        this.shippingAddress = shippingAddress;
    }
}
```

Breakdown:

- `@Table("customer_profiles")` maps the class to the `customer_profiles` table in the session's keyspace.
- `@PrimaryKey("customer_id")` maps `UUID customerId` to the partition key.
- `@Column("display_name")` maps a regular property.
- `@Embedded.Nullable(prefix = "billing_")` flattens `billingAddress` into `billing_street`, `billing_city`, and `billing_postal_code`.
- `@Embedded.Empty(prefix = "shipping_")` flattens `shippingAddress` into `shipping_*` and chooses to **create an empty object** when all child columns are null on read.

Both addresses share the `PostalAddress` type without **overwriting each other** because each field uses a different prefix.

### 3.4. Mapping Each Field to the Schema

| Java Property | Relevant Annotations | Cassandra Column |
|---|---|---|
| `customerId` | `@PrimaryKey("customer_id")` | `customer_id` |
| `displayName` | `@Column("display_name")` | `display_name` |
| `billingAddress.street` | `@Embedded.Nullable(prefix = "billing_")` + `@Column("street")` | `billing_street` |
| `billingAddress.city` | Same + `@Column("city")` | `billing_city` |
| `billingAddress.postalCode` | Same + `@Column("postal_code")` | `billing_postal_code` |
| `shippingAddress.street` | `@Embedded.Empty(prefix = "shipping_")` + `@Column("street")` | `shipping_street` |
| `shippingAddress.city` | Same + `@Column("city")` | `shipping_city` |
| `shippingAddress.postalCode` | Same + `@Column("postal_code")` | `shipping_postal_code` |

**There is no `billingAddress` or `shippingAddress` column in the schema.** If an application tries to write or read columns named after the object fields instead of the flattened columns, check the actual mapping or converter in use.

## 4. Seeding Data and Verifying with cqlsh

### 4.1. Row with Both Addresses

Run in `cqlsh` connected to the cluster with keyspace `shop`:

```sql
INSERT INTO shop.customer_profiles (
    customer_id, display_name,
    billing_street, billing_city, billing_postal_code,
    shipping_street, shipping_city, shipping_postal_code
)
VALUES (
    11111111-1111-1111-1111-111111111111,
    'Customer A',
    '12 Street A', 'Hanoi', '100000',
    '48 Road B', 'Da Nang', '550000'
);
```

When Java reads this row, `CustomerProfile` will have:

- `billingAddress` equal to `PostalAddress("12 Street A", "Hanoi", "100000")`.
- `shippingAddress` equal to `PostalAddress("48 Road B", "Da Nang", "550000")`.

This is synthetic exercise data; do not put real customer PII in seed scripts.

### 4.2. Row Without Address Columns

```sql
INSERT INTO shop.customer_profiles (customer_id, display_name)
VALUES (
    22222222-2222-2222-2222-222222222222,
    'Customer B'
);
```

None of `billing_*` or `shipping_*` were supplied, so when reading this row, those address columns have no values and are seen as `null`.

With the declarations from Section 3:

- `billingAddress` uses `@Embedded.Nullable` ⇒ **`null`** because **all three** `billing_*` columns are null.
- `shippingAddress` uses `@Embedded.Empty` ⇒ **a new `PostalAddress` instance** with all three child properties null (assuming a compatible constructor exists).

### 4.3. Row with Partial Embedded Data

```sql
INSERT INTO shop.customer_profiles (
    customer_id, display_name, billing_city
)
VALUES (
    33333333-3333-3333-3333-333333333333,
    'Customer C',
    'Hue'
);
```

Even though `billing_street` and `billing_postal_code` are null, `billing_city` has a value. Therefore, `billingAddress` is **not null** and looks like:

```java
PostalAddress billing = profile.getBillingAddress();
// billing != null
// billing.getCity().equals("Hue")
// billing.getStreet() == null
// billing.getPostalCode() == null
```

This is the easiest point to misunderstand: `USE_NULL` **does not mean** a single null child field makes the whole object null. It yields `null` only when **all** corresponding child columns are null.

### 4.4. Confirming Physical Columns

```sql
DESCRIBE TABLE shop.customer_profiles;

SELECT customer_id, display_name,
       billing_street, billing_city, billing_postal_code,
       shipping_street, shipping_city, shipping_postal_code
FROM shop.customer_profiles
WHERE customer_id = 33333333-3333-3333-3333-333333333333;
```

`DESCRIBE TABLE` verifies actual column names, while `SELECT` shows raw stored values. Whenever Java mapping returns an unexpected object, inspect **the CQL data first**, then investigate converters and `onEmpty` rules.

## 5. onEmpty: How Do USE_NULL and USE_EMPTY Differ?

The `@Embedded` annotation has an `onEmpty` attribute that determines how the value object is materialized when **every child column returns null**.

Two options:

```java
@Embedded(onEmpty = Embedded.OnEmpty.USE_NULL, prefix = "billing_")
private PostalAddress billingAddress;

@Embedded(onEmpty = Embedded.OnEmpty.USE_EMPTY, prefix = "shipping_")
private PostalAddress shippingAddress;
```

Equivalent shorthand syntax:

```java
@Embedded.Nullable(prefix = "billing_")
private PostalAddress billingAddress;

@Embedded.Empty(prefix = "shipping_")
private PostalAddress shippingAddress;
```

| Child Columns on Read | `USE_NULL` / `@Embedded.Nullable` | `USE_EMPTY` / `@Embedded.Empty` |
|---|---|---|
| All null | Embedded property is `null` | Attempts to instantiate object with null child properties |
| At least one column non-null | Creates object; null columns map to null fields | Creates object; null columns map to null fields |
| All populated | Creates complete object | Creates complete object |

### 5.1. When to Choose USE_NULL?

Choose `USE_NULL` when missing all child data means **"this object was not provided"**. For example, a customer has no billing address yet.

Application code must handle `getBillingAddress() == null` rather than calling `getBillingAddress().getCity()` directly.

### 5.2. When to Choose USE_EMPTY?

Choose `USE_EMPTY` when the application wants an instance to avoid repeated `null` checks on the parent object—for instance, a form allowing partial address entry.

However, the created instance may still contain **all-null fields**. `USE_EMPTY` **does not generate default values for `city`, `street`, or `postalCode`**, does not validate data completeness, and is not equivalent to a `NOT NULL` constraint in Cassandra.

Spring Data must be able to **instantiate** the embedded class via a default constructor or a constructor accepting the mapped nullable values. If the class has an incompatible constructor or constructor validation rejects nulls, reads will fail; check Spring Data's object creation rules.

### 5.3. onEmpty Applies on Read, Not as a Write Strategy

`onEmpty` governs how the Java property is materialized from **read results**. It does not mean:

- Writing `@Embedded.Empty` makes Cassandra store `""` instead of nulls.
- Writing `@Embedded.Nullable` with a null value object always has the exact same mutation semantics as omitting those columns.
- Writing an embedded object creates a separate transaction, child table, or JSON object.

Exact `INSERT`/`UPDATE` generation for null properties depends on the write API, converter null handling, and write options. To understand partial overwrites or deletions, inspect the generated CQL and test null cases on your exact Spring Data version.

**Important:** If a query or projection only selects **a subset** of embedded columns, unselected columns may be treated as null by the converter when constructing the object. That can alter `USE_NULL`/`USE_EMPTY` outcomes. Always select all columns needed to materialize the value object, or use an explicit projection/DTO instead of inferring a full object from a partial `SELECT`.

## 6. prefix: Reusing Value Objects Without Column Collisions

### 6.1. Why Is prefix Needed?

If both fields are written as:

```java
@Embedded.Nullable
private PostalAddress billingAddress;

@Embedded.Nullable
private PostalAddress shippingAddress;
```

both attempt to map `street`, `city`, and `postal_code` onto the same column set. Spring Data Cassandra warns when **properties overwrite or collide on identical column names**. Mapping results may be wrong or ambiguous.

With distinct prefixes:

```java
@Embedded.Nullable(prefix = "billing_")
private PostalAddress billingAddress;

@Embedded.Nullable(prefix = "shipping_")
private PostalAddress shippingAddress;
```

the two column groups stay cleanly separated:

```text
billing_street       shipping_street
billing_city         shipping_city
billing_postal_code  shipping_postal_code
```

**The prefix is prepended to each child property's column name**, not to the table name, keyspace, or partition key.

### 6.2. How Does prefix Combine with @Column?

Given:

```java
public class PostalAddress {
    @Column("postal_code")
    String postalCode;
}

@Embedded.Nullable(prefix = "billing_")
PostalAddress billingAddress;
```

the final column name is `billing_postal_code`. If the live schema uses `billing_zip`, adding `prefix = "billing_"` alone is not enough: update the child annotation or adjust the schema to match your naming convention.

Do not hardcode `@Column("billing_postal_code")` inside `PostalAddress` and also add `prefix = "billing_"`; that would produce `billing_billing_postal_code`.

**Good convention:** the value object defines **unprefixed** column names (such as `street`, `city`, `postal_code`); the parent entity supplies the context-specific prefix.

### 6.3. What If There Is Only One Value Object?

A prefix is not strictly required if embedded property names do not collide with any column in the entity. Still, even with a single address group, a prefix like `billing_` makes the schema self-documenting and prevents collisions if another group is added later.

Changing `prefix` on an entity means **changing the column names the mapper reads and writes**. It **does not automatically rename existing CQL columns**. When changing names, perform a planned schema and data migration.

## 7. Reading with CassandraRepository and CassandraTemplate

Once the schema and entity align, repositories use the regular primary key. Define the interface:

```java
import java.util.UUID;
import org.springframework.data.cassandra.repository.CassandraRepository;

public interface CustomerProfileRepository
        extends CassandraRepository<CustomerProfile, UUID> {
}
```

Example service reading and using embedded data:

```java
import java.util.Optional;
import java.util.UUID;
import org.springframework.stereotype.Service;

@Service
public class CustomerProfileService {

    private final CustomerProfileRepository repository;

    public CustomerProfileService(CustomerProfileRepository repository) {
        this.repository = repository;
    }

    public Optional<String> billingCity(UUID customerId) {
        return repository.findById(customerId)
            .map(CustomerProfile::getBillingAddress)
            .map(PostalAddress::getCity);
    }
}
```

Here `Optional.map` handles `billingAddress == null`. If a child property is null, the resulting `Optional` is also empty. With `@Embedded.Empty`, you still need to handle `getShippingAddress().getCity()` being null.

With `CassandraTemplate`, you can load by primary key:

```java
import java.util.UUID;
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class CustomerProfileLookup {

    private final CassandraTemplate template;

    public CustomerProfileLookup(CassandraTemplate template) {
        this.template = template;
    }

    public CustomerProfile load(UUID customerId) {
        return template.selectOneById(customerId, CustomerProfile.class);
    }
}
```

`selectOneById` returns an entity or `null` when no row is found. `CassandraTemplate` uses mapping metadata to read the flattened columns and reconstruct `PostalAddress`. It does not read a separate `address` table or perform joins.

### 7.1. Saving an Entity with Embedded Objects

Illustrative code:

```java
UUID id = UUID.fromString(
    "44444444-4444-4444-4444-444444444444"
);

CustomerProfile profile = new CustomerProfile(
    id,
    "Customer D",
    new PostalAddress("20 Road C", "Can Tho", "900000"),
    new PostalAddress("8 Street D", "Hanoi", "100000")
);

repository.save(profile);
```

The mapper writes each child property into its corresponding column in `customer_profiles`. To verify exact CQL mutations with nulls, TTL, or write options, inspect the generated statements or run an integration test.

This example uses a **single** `UUID` primary key. If another model uses a **composite partition key** or clustering columns, map the key with `@PrimaryKeyClass`/`@PrimaryKeyColumn`; `@Embedded` on regular value objects does not replace primary key structures.

### 7.2. Querying by an Embedded Property Is Not Automatically Fast

Because `billing_city` is a **regular column**, the following statement is **not a standard valid query** for this schema without an index or dedicated access structure:

```sql
SELECT *
FROM shop.customer_profiles
WHERE billing_city = 'Hanoi';
```

The table is designed for reads by `customer_id`. If the business frequently searches customers by city, consider a **city-keyed read table**, such as `customers_by_billing_city` with suitable partitioning/bucketing, or an index evaluated against your Cassandra version and workload.

A repository method named `findByBillingAddressCity` (if parsed by property path derivation) **does not magically give Cassandra an index**. Being valid in Java mapping is different from being valid and efficient at the CQL layer. Never use `ALLOW FILTERING` broadly to bypass partitioning design.

## 8. How Does @Embedded Differ from @UserDefinedType and @PrimaryKeyClass?

The phrase "nested object" easily causes confusion because Cassandra and Spring Data offer several ways to represent structures.

| Representation | Structure in Cassandra | When to Use |
|---|---|---|
| **`@Embedded`** | Child properties become **multiple regular columns** on the parent table | Small value objects, reusing the same Java type, flat columns desired |
| **`@UserDefinedType` (UDT)** | A **single UDT-typed column** containing the UDT's fields (often `frozen` depending on usage) | When you want a grouped field structure defined at the Cassandra schema level |
| **`@PrimaryKeyClass`** | A Java class representing **multiple columns in the CQL primary key** | Tables with a composite partition key and/or clustering columns |
| **Standard `@Table`** | One class representing one table/row | Root entity queried by repositories/templates |

CQL comparison:

```sql
-- @Embedded style: multiple flattened columns
CREATE TABLE shop.contact_flat (
    contact_id uuid PRIMARY KEY,
    home_city text,
    home_street text
);

-- UDT style: single column of type address_udt
CREATE TYPE shop.address_udt (
    street text,
    city text
);

CREATE TABLE shop.contact_udt (
    contact_id uuid PRIMARY KEY,
    home frozen<address_udt>
);
```

In the UDT example, Spring Data Cassandra typically maps via a `@UserDefinedType` class and matching annotations/type metadata. That is a **different CQL design choice**, not what `@Embedded` produces.

**Limitation explicitly documented by Spring Data Cassandra:** embedded entities should contain only **supported simple property types**; **do not nest an embedded entity inside another embedded entity**. Do not expect `@Embedded` to automatically flatten arbitrary multi-level object trees or collections of objects.

If a domain model needs multi-level nesting, collections, or complex value types, evaluate UDTs, custom mapping, and query-driven table design. Do not work around it by stacking unsupported nested `@Embedded` annotations.

## 9. Schema Design and Performance When Using @Embedded

`@Embedded` keeps the Java model clean, yet **does not change Cassandra's distributed behavior**.

### 9.1. Embedded Columns Are Still Regular Columns

In `customer_profiles`, `billing_*` and `shipping_*` do not participate in token calculation, partition placement, or clustering. Only `customer_id` determines the partition.

If you need to store an unbounded history of addresses, adding `oldAddress1`, `oldAddress2`, etc. via `@Embedded` does not scale cleanly. Identify the **query pattern** and design a history table with appropriate partition and clustering columns, such as history by customer and timestamp.

### 9.2. Null State Is a Business Decision

The distinction between "customer has not provided an address" and "an address object exists with blank fields" affects validation and API responses:

- With `USE_NULL`, absence is represented by `null`.
- With `USE_EMPTY`, the property can be an object whose fields are null.
- In Cassandra, both cases can originate from **all child columns being null**; the fact that an "empty object was created" is not persisted as a separate marker.

If business logic must distinguish these two states **at the persistent storage level**, add an explicit flag such as `billing_address_provided boolean` or another schema rule; do not rely solely on `USE_EMPTY`.

### 9.3. Changing a Value Object May Require a Schema Migration

When adding `countryCode` to `PostalAddress` mapped with `@Column("country_code")`, the parent entity will expect **two** new columns: `billing_country_code` and `shipping_country_code`. Update the schema accordingly—for instance, once authorized and approved via migration:

```sql
ALTER TABLE shop.customer_profiles
ADD billing_country_code text;

ALTER TABLE shop.customer_profiles
ADD shipping_country_code text;
```

This is an example of **schema evolution** on an existing table. Never run it in production merely because a Java class changed; manage backward compatibility across application versions and rollouts.

### 9.4. Paging, Consistency, and Query Patterns Still Follow CQL

`@Embedded` does not affect:

- **Consistency level** of `CqlSession` or statements.
- **Paging state** of the driver when returning multiple rows.
- Bloom filters, key caches, partition keys, or partition size.
- CQL optimization via clustering columns, TTL, tombstones, and compaction.

If an endpoint is slow because it queries too many partitions or performs wide scans, refactoring `Address` into `@Embedded` only changes Java mapping; you must optimize the **Cassandra schema and queries** at the appropriate layer.

## 10. Common Errors and How to Handle Them

| Symptom | Likely Cause | How to Fix |
|---|---|---|
| Address is always null even when data should exist | CQL column names differ from prefix + child field name, or all columns are null | `DESCRIBE TABLE`, `SELECT` flattened columns; inspect `@Column`/`prefix` |
| Two addresses return the same values or overwrite each other | Same column names used when embedding two properties | Set distinct prefixes and check for name collisions |
| `billingAddress` is null after read | All `billing_*` columns are null and `USE_NULL` is selected | Expect null properly, or switch to `USE_EMPTY` if an empty instance is desired |
| `shippingAddress` is non-null with null fields | `USE_EMPTY` is selected | Validate each field; do not equate "object exists" with "complete data" |
| Exception instantiating embedded object | Missing compatible constructor/constructor mapping for nullable values | Add an appropriate constructor or revise immutable object design |
| `Unconfigured column` / write error | Java mapping expects a column not present in Cassandra | Audit CQL schema, migrations, and naming strategy |
| Query by `billing_city` is rejected | Regular column has no valid access path | Query by primary key or design a dedicated read model/index |
| Projection maps into wrong embedded object | `SELECT` omits columns needed to materialize the value object | Select all required columns or use a DTO/projection with explicit null handling |
| Nested `@Embedded` does not work | Spring Data Cassandra does not support nested embedded entities | Flatten one level or use UDT/custom mapping |
| Expecting `@Embedded` to create a separate table | Confusion with relational/JPA associations | Remember embedded properties become columns **on the same table** |

### 10.1. Step-by-Step Troubleshooting Order

1. **Verify the CQL schema** via `DESCRIBE TABLE`, separating primary key columns from regular columns.
2. **Query by primary key** to inspect the real values in every embedded column.
3. **Check the mapping**: do `prefix` + `@Column` yield those exact column names?
4. **Check `onEmpty`**: are all child columns null, or only some of them?
5. **Check object instantiation**: can Spring Data instantiate the value object via its constructor or getters/setters?
6. **Check the actual read path**: do the repository/template use the right entity, keyspace, and `CqlSession`?
7. **Check queries/partitioning** if the issue is high latency or invalid CQL.

Do not try to fix mapping bugs by adding `ALLOW FILTERING`, changing consistency levels, or raising replication factors. None of those fix column names or `onEmpty` semantics.

## 11. Hands-On Exercises and Self-Check

### Exercise 1 — Predict Column Names

Given:

```java
public class Coordinates {
    @Column("latitude")
    private Double lat;

    @Column("longitude")
    private Double lon;
}

@Embedded.Nullable(prefix = "pickup_")
private Coordinates pickup;

@Embedded.Nullable(prefix = "dropoff_")
private Coordinates dropoff;
```

**Question:** Which CQL columns are expected?

**Answer:** `pickup_latitude`, `pickup_longitude`, `dropoff_latitude`, and `dropoff_longitude`. They are columns on the parent table containing the two embedded properties, not a child table.

### Exercise 2 — Predict Null Behavior

A row has `billing_street = null`, `billing_city = 'Hue'`, and `billing_postal_code = null`. The entity uses `@Embedded.Nullable(prefix = "billing_")`.

**Answer:** `billingAddress` is **not null**, because at least one child column has a value. The other two fields are null.

### Exercise 3 — Difference with USE_EMPTY

A row has none of the `shipping_*` columns populated. The entity uses `@Embedded.Empty(prefix = "shipping_")`.

**Answer:** On read, the mapper attempts to create a `PostalAddress` with `street`, `city`, and `postalCode` all set to null, provided the class can be instantiated compatibly.

### Exercise 4 — Refactoring the Domain Without Changing Schema

Initially, an entity has `billingStreet`, `billingCity`, and `billingPostalCode` with three `@Column` annotations pointing to their CQL columns. Replace them with `PostalAddress billingAddress` using `@Embedded.Nullable(prefix = "billing_")`, keeping `@Column("street")`, `@Column("city")`, and `@Column("postal_code")` on the child class.

**Task:** After refactoring, run the same `SELECT` by `customer_id` and inspect the loaded values. Since column names did not change, the goal is **refactoring Java structure** while keeping physical data intact.

### Exercise 5 — Resolving a Collision

An entity has two addresses both using `@Embedded.Nullable` with no `prefix`. Identify the colliding column names and fix them using `home_` and `office_` prefixes. Write the CQL `CREATE TABLE` statement for the new schema.

### Exercise 6 — Choosing a Storage Model

An application needs to store an **unbounded history** of past addresses, queried by customer and update timestamp. Why is embedding multiple `@Embedded` fields into a single row unsuitable?

**Hint:** The number of addresses grows and queries filter by time; design a history table with appropriate partition/clustering keys or another access-pattern-driven model.

### Self-Check Questions

1. **Does `@Embedded` create an object/JSON column in Cassandra?** No. It flattens properties into CQL columns on the parent entity's table.
2. **Can `@Embedded` be used multiple times with the same `PostalAddress` type?** Yes, using appropriate `prefix` values to avoid name collisions.
3. **Does `USE_NULL` turn the object into null when only `street` is null and `city` has a value?** No. Only when all child columns are null.
4. **Does `USE_EMPTY` mean every field of the object receives a non-null default value?** No. It only attempts to create an instance; fields can still be null.
5. **Does a repository method querying by `shipping_city` automatically optimize partition routing?** No. Read efficiency still depends on primary keys/indexes and CQL.
6. **Does `@Embedded` replace `@PrimaryKeyClass`?** No. `@PrimaryKeyClass` models composite keys; `@Embedded` groups regular columns into a value object.

## References

- [Spring Data for Apache Cassandra — Object Mapping, Embedded Entity Support](https://docs.spring.io/spring-data/cassandra/reference/object-mapping.html): flattening value objects, nested embedded limits, `prefix`, `USE_NULL`, and `USE_EMPTY`.
- [Spring Data for Apache Cassandra 4.5 — @Embedded API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/Embedded.html): required `onEmpty` attribute and optional `prefix`.
- [Spring Data for Apache Cassandra 4.5 — @Embedded.Nullable API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/Embedded.Nullable.html): `USE_NULL` shortcut and `prefix` alias.
- [Spring Data for Apache Cassandra 4.5 — @Embedded.Empty API](https://docs.spring.io/spring-data/cassandra/docs/4.5.x/api/org/springframework/data/cassandra/core/mapping/Embedded.Empty.html): `USE_EMPTY` shortcut and prefix configuration.
- [Spring Data for Apache Cassandra — Template Operations](https://docs.spring.io/spring-data/cassandra/reference/cassandra/template.html): read/write operations via `CassandraTemplate`.
- [Apache Cassandra — CQL Data Definition](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/ddl.html): table schemas, primary keys, and UDTs.
- [Apache Cassandra — CQL Data Manipulation](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html): using `INSERT` and `SELECT`.
