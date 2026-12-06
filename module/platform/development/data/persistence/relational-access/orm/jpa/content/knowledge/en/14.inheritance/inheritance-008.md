# Identity and Mapping Constraints in a JPA Hierarchy

Inheritance in Java allows subclasses to share attributes and behaviors from a superclass. When those classes are **JPA entities**, inheritance also raises questions about **persistent identity**, **database tables and columns**, **how subtype-specific attributes are stored**, **polymorphic queries**, and **integrity constraints**.

An error-prone design is treating each subclass as a completely independent entity with its own primary key, while JPA manages them as subtypes within **the same entity hierarchy**. For example, `DigitalAsset` and `PhysicalAsset` both extend entity `Asset`: each object needs a consistent identifier within the hierarchy, while how that ID is stored across tables depends on `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS`.

This lesson explains those **constraints and rules**, while distinguishing **`@Entity` inheritance** from **`@MappedSuperclass`**. The goal is not merely memorizing annotations, but understanding the consequences of choosing a mapping strategy on primary keys, foreign keys, data type constraints, and queries.

## 1. Two layers of inheritance: Java and ORM

Suppose an asset model:

~~~text
                         Asset (entity)
                        id, assetCode
                        /           \
                       /             \
           DigitalAsset               PhysicalAsset
           downloadUrl                weightGrams
~~~

At the Java layer:

- `DigitalAsset extends Asset` inherits the appropriate fields/methods of `Asset`.
- `PhysicalAsset extends Asset` also inherits ID and assetCode.
- A variable of type `Asset` can reference an object of a subclass.
- Java does not prescribe which table stores that object.

At the JPA layer:

- `Asset` is the **root entity** of the hierarchy if it is annotated with `@Entity` and has no other entity superclass.
- `@Inheritance` on the root determines the storage strategy for the hierarchy.
- Every entity subtype uses the **identifier declared in the root hierarchy**, not spawning a separate ID lifecycle just because a subclass exists.
- JPA can query the root and retrieve concrete subtypes via **polymorphic queries**.
- The database can store the entire hierarchy in one table, multiple tables joined by key, or multiple separate tables, depending on the strategy.

~~~text
              Java class hierarchy
                      |
           JPA inheritance metadata
                      |
       +--------------+--------------+
       |              |              |
   SINGLE_TABLE      JOINED      TABLE_PER_CLASS
       |              |              |
    1 table       root +           table per
   for system    subtype tables   concrete entity
       |              |              |
       +--------------+--------------+
                      |
              Entity identity
        (each object has one logical ID)
~~~

**Separate "one object has one ID" from "how many tables that ID appears in".** In `JOINED`, the same ID value can appear in the root table and a subclass table to link a single object; those are not two different entities.

## 2. The most important constraint: the primary key belongs to the hierarchy

### 2.1. Declaring @Id on the root entity

A common design:

~~~java
package com.example.assets.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.JOINED)
@SequenceGenerator(
    name = "asset_id_generator",
    sequenceName = "asset_id_seq",
    allocationSize = 1
)
public abstract class Asset {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "asset_id_generator"
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, length = 50)
    private String assetCode;

    protected Asset() {
    }

    protected Asset(String assetCode) {
        this.assetCode = assetCode;
    }

    public Long getId() {
        return id;
    }

    public String getAssetCode() {
        return assetCode;
    }
}
~~~

First subclass:

~~~java
package com.example.assets.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "digital_assets")
@PrimaryKeyJoinColumn(
    name = "asset_id",
    referencedColumnName = "id"
)
public class DigitalAsset extends Asset {

    @Column(name = "download_url", nullable = false, length = 500)
    private String downloadUrl;

    protected DigitalAsset() {
    }

    public DigitalAsset(String assetCode, String downloadUrl) {
        super(assetCode);
        this.downloadUrl = downloadUrl;
    }

    public String getDownloadUrl() {
        return downloadUrl;
    }
}
~~~

Second subclass:

~~~java
package com.example.assets.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "physical_assets")
@PrimaryKeyJoinColumn(
    name = "asset_id",
    referencedColumnName = "id"
)
public class PhysicalAsset extends Asset {

    @Column(name = "weight_grams", nullable = false)
    private Integer weightGrams;

    protected PhysicalAsset() {
    }

    public PhysicalAsset(String assetCode, Integer weightGrams) {
        super(assetCode);
        this.weightGrams = weightGrams;
    }

    public Integer getWeightGrams() {
        return weightGrams;
    }
}
~~~

Points to note:

1. `Asset` contains **one `@Id`** along with the key generation mechanism for the hierarchy.
2. `DigitalAsset` and `PhysicalAsset` **do not declare an additional `@Id`** or `@GeneratedValue`.
3. Even as an `abstract` class, `Asset` can still be an **entity** and the target of JPQL `FROM Asset`.
4. `@Inheritance(strategy = JOINED)` specifies how entity inheritance is mapped, without changing Java `extends` rules.
5. `@PrimaryKeyJoinColumn` renames the PK/FK column on subclass tables to `asset_id`; it does not generate another ID.

The example above assumes the database and provider support sequences. For databases without sequences, choose a compatible key generation strategy, while **still using one unified identification rule for the hierarchy**.

### 2.2. Why not declare a separate key in the subclass?

Avoid configurations like this idea:

~~~java
@Entity
public class WrongDigitalAsset extends Asset {

    // Do not use in an entity subclass of a hierarchy that already has @Id.
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long digitalId;
}
~~~

If the root has already defined `Asset.id` as the primary key, adding an independent `@Id` on a subclass goes against standard entity inheritance: a subtype object does not simultaneously have an "Asset ID" and a "separate DigitalAsset primary key" managed by JPA as two entity identifiers.

If a subclass needs a **distinct business code**, use a normal attribute with a unique constraint when needed:

~~~java
@Column(name = "license_code", unique = true)
private String licenseCode;
~~~

`licenseCode` can be used for business lookups, yet it does not replace the identity defined by the root's `@Id`.

### 2.3. One @Id does not mean every table has a column named id

Example `JOINED`:

~~~text
assets                digital_assets
+----------------+    +--------------------------+
| id (PK) = 41   |<---| asset_id (PK, FK) = 41   |
| asset_code     |    | download_url             |
+----------------+    +--------------------------+
~~~

The column names `assets.id` and `digital_assets.asset_id` differ. Yet both participate in storing **the same entity `DigitalAsset#41`**. This is a matter of SQL key mapping, not declaring two IDs in Java.

## 3. Fundamental rules of entity inheritance

Several rules directly affect design:

| Concern | Rule to remember |
| --- | --- |
| Inheritance in Java | Entity subclasses can inherit from an entity superclass in a hierarchy |
| Primary key | Declared in the root entity or inherited from a mapped superclass |
| Key generator | Do not configure conflicting independent generators on individual entity subtypes |
| `@Inheritance` | Declared on the root entity to select the hierarchy mapping |
| `@Entity` on subclass | Child class joins the hierarchy when declared as an entity |
| `@Table` | Meaning depends on strategy; SINGLE_TABLE has no separate table per subclass |
| JPA relationships | Can be declared on root and inherited by subtypes per mapping |
| Querying root | Can return appropriate entity subtypes |
| `@MappedSuperclass` | Reuses mappings yet is not itself an entity for `find` or polymorphic JPQL |
| Changing primary key after persist | Not a normal entity update operation; avoid |

In standard JPA, entity classes must meet constraints on constructors, provider instantiation/management, and cannot be `final`. Do not carelessly use Java `record` or a `final` structure as an entity subclass just because it is convenient for representing data.

## 4. SINGLE_TABLE: the entire hierarchy uses one table

### 4.1. How to map

On `Asset`, change the strategy to:

~~~java
@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "asset_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 20
)
public abstract class Asset {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    // Shared attributes...
}
~~~

On subtypes:

~~~java
@Entity
@DiscriminatorValue("DIGITAL")
public class DigitalAsset extends Asset {
    private String downloadUrl;
    // ...
}

@Entity
@DiscriminatorValue("PHYSICAL")
public class PhysicalAsset extends Asset {
    private Integer weightGrams;
    // ...
}
~~~

This is an **alternative variant to the `JOINED` mapping in Section 2**. When using `SINGLE_TABLE`, do not keep `@PrimaryKeyJoinColumn` meant for subclass tables in the previous example; subtype attributes are stored directly in the **same root table**.

`@DiscriminatorColumn` and `@DiscriminatorValue` help the provider tell which record corresponds to which entity subtype. With a string discriminator, the `asset_kind` column can contain `DIGITAL` or `PHYSICAL`.

### 4.2. Schema and a single identity space in the table

~~~sql
CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_kind VARCHAR(20) NOT NULL,
    asset_code VARCHAR(50) NOT NULL,
    download_url VARCHAR(500),
    weight_grams INTEGER
);
~~~

Example data:

| `id` | `asset_kind` | `asset_code` | `download_url` | `weight_grams` |
| ---: | --- | --- | --- | ---: |
| 41 | DIGITAL | DL-041 | /files/book.pdf | *NULL* |
| 42 | PHYSICAL | PHY-042 | *NULL* | 850 |
| 43 | DIGITAL | DL-043 | /files/course.zip | *NULL* |

**ID is always unique in the `assets` table**, regardless of which subtype a record represents. You cannot have both `DigitalAsset#41` and `PhysicalAsset#41` as two different rows in the same table with `id` as the primary key.

### 4.3. NOT NULL limitations on subtype-only attributes

`DigitalAsset.downloadUrl` may be required by business logic, yet `PHYSICAL` rows have no `download_url` value.

If you set:

~~~sql
download_url VARCHAR(500) NOT NULL
~~~

across the entire `assets` table, `PHYSICAL` records cannot be inserted because they lack `download_url`.

Therefore, in `SINGLE_TABLE`, columns belonging only to one subtype usually must **allow NULL at the table-wide level**, even though business logic requires them to be non-null for that subtype. Java validation and conditional CHECK constraints in the DB can supplement this:

~~~sql
ALTER TABLE assets
ADD CONSTRAINT ck_digital_download_url
CHECK (
    asset_kind <> 'DIGITAL'
    OR download_url IS NOT NULL
);

ALTER TABLE assets
ADD CONSTRAINT ck_physical_weight
CHECK (
    asset_kind <> 'PHYSICAL'
    OR weight_grams IS NOT NULL
);
~~~

These two CHECKs are database design examples when `asset_kind` only accepts valid discriminators; depending on the dialect, use corresponding migrations. `@Column(nullable = false)` on a subtype field alone cannot solve all conditional constraints of a table holding multiple entity types.

### 4.4. When is it suitable?

`SINGLE_TABLE` is beneficial when:

- The hierarchy does not have overly many subtype-specific attributes.
- Polymorphic reads are frequent and you want to avoid joins across subclass tables.
- You want a single PK/unique constraint that is easy to manage across the entire hierarchy.

Drawbacks:

- The table can have many `NULL` columns for other subtypes.
- Hard to use plain `NOT NULL` constraints for fields required only on one subtype.
- Adding a subtype with many distinct columns bloats the root table.
- Some conditional unique constraints must be expressed via DB-specific constraints/indexes, not just JPA annotations.

**ID conclusion:** `SINGLE_TABLE` uses one shared physical primary key, so identity across subtypes is enforced directly by the DB on the root table.

## 5. JOINED: subtype tables share the same root key

`JOINED` was used in the complete entity example in Section 2. There is a root table and separate tables for subtype data parts.

### 5.1. Illustrative schema

~~~sql
CREATE SEQUENCE asset_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(50) NOT NULL
);

CREATE TABLE digital_assets (
    asset_id BIGINT PRIMARY KEY,
    download_url VARCHAR(500) NOT NULL,
    CONSTRAINT fk_digital_asset_base
        FOREIGN KEY (asset_id) REFERENCES assets(id)
);

CREATE TABLE physical_assets (
    asset_id BIGINT PRIMARY KEY,
    weight_grams INTEGER NOT NULL,
    CONSTRAINT fk_physical_asset_base
        FOREIGN KEY (asset_id) REFERENCES assets(id)
);
~~~

A `DigitalAsset` with ID 41 is stored as **two rows**:

~~~sql
INSERT INTO assets (id, asset_code)
VALUES (41, 'DL-041');

INSERT INTO digital_assets (asset_id, download_url)
VALUES (41, '/files/book.pdf');
~~~

`DigitalAsset#41` remains **one entity**. The `digital_assets` table holds additional attributes and uses `asset_id` simultaneously as PK and FK to the root table.

Diagram:

~~~text
                assets
                id  = 41
                     |
             +-------+--------+
             |                |
     digital_assets       physical_assets
     asset_id = 41        asset_id = ...
     download_url         weight_grams
~~~

In a valid hierarchy, each row in the root represents the exact actual entity type; how the provider recognizes the subtype can be via row presence in a subclass table or a discriminator if configured accordingly. Never manually insert conflicting rows into multiple subclass tables for the same root ID.

### 5.2. What does @PrimaryKeyJoinColumn change?

On the subclass:

~~~java
@Entity
@Table(name = "digital_assets")
@PrimaryKeyJoinColumn(
    name = "asset_id",
    referencedColumnName = "id"
)
public class DigitalAsset extends Asset {
    // ...
}
~~~

`name = "asset_id"` is the PK column name of `digital_assets`; `referencedColumnName = "id"` is the PK column on the parent table. This is a link **between the child class table and the parent class table within the same entity**.

Do not confuse `@PrimaryKeyJoinColumn` of `JOINED` with `@OneToOne @MapsId`. Both can create PK/FK links between tables, yet:

- `JOINED` is used to store **one object of a subclass type** across multiple tables via inheritance.
- `@OneToOne @MapsId` is used for **two distinct entities** with derived identity.

### 5.3. INSERT and DELETE ordering

To create a new `DigitalAsset`, the provider must ensure the root row has an ID before the subclass row references it.

~~~sql
-- Illustrating constraint order
INSERT INTO assets (id, asset_code) VALUES (41, 'DL-041');
INSERT INTO digital_assets (asset_id, download_url)
VALUES (41, '/files/book.pdf');
~~~

When deleting, a DB without `ON DELETE CASCADE` usually needs to delete the subclass row first, then the root row:

~~~sql
DELETE FROM digital_assets WHERE asset_id = 41;
DELETE FROM assets WHERE id = 41;
~~~

The provider manages these operations through the lifecycle of **one subtype entity**. SQL execution timing can vary with flush and provider; application code does not create two separate entities to represent two rows.

### 5.4. Pros and cons of JOINED

Pros:

- Subtype-only columns sit in subtype tables, making `NOT NULL` easy to place appropriately.
- Limits irrelevant empty columns on the root table.
- Unified ID at the root table.
- Relationships referencing the root can cleanly use FKs to `assets.id`.

Cons:

- Reading a subtype usually requires joining root and subtype tables.
- Polymorphic queries through the root may need multiple joins or extra logic.
- Saving/deleting a subtype entity touches multiple tables.
- Schema and migrations are more complex than `SINGLE_TABLE`.

**ID conclusion:** subtype tables physically have their own PK column, yet **the value must match the root row's PK**; do not generate independent numbers per subtype.

## 6. TABLE_PER_CLASS: each concrete type has its own table

### 6.1. Concept

`TABLE_PER_CLASS` puts inherited attributes and subtype-specific attributes of each concrete entity into a **table dedicated to the concrete class**. When root `Asset` is abstract, a separate table for the root is usually unnecessary to store root objects, since direct instances of an abstract class cannot be created.

Example schema:

~~~sql
CREATE TABLE digital_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(50) NOT NULL,
    download_url VARCHAR(500) NOT NULL
);

CREATE TABLE physical_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(50) NOT NULL,
    weight_grams INTEGER NOT NULL
);
~~~

If using this strategy, change the example's root annotation to:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Asset {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "asset_id_generator"
    )
    private Long id;

    // Shared attributes...
}
~~~

and configure appropriate table names on the concrete subclasses.

This is an **alternative mapping variant**. Do not keep assumptions about a root `assets` table with a PK when switching from `JOINED` to `TABLE_PER_CLASS`.

### 6.2. Important constraint: hierarchy-wide uniqueness

Both `digital_assets` and `physical_assets` have their own primary keys:

~~~text
digital_assets.id          physical_assets.id
       41                         41
      (PK)                       (PK)
~~~

Each table can accept ID 41 **if looking only at that table's PK constraint**. Yet both are concrete subtypes in one entity hierarchy, so **two different types in the same hierarchy should not use colliding IDs**. When JPA executes polymorphic queries and manages identity in the hierarchy, keys need to stay consistent across tables.

With `TABLE_PER_CLASS`, the JPA provider lacks a single root table with a shared PK for the database to enforce hierarchy-wide uniqueness automatically. Therefore, a **shared ID source** is needed:

~~~text
            Shared ID generator
                     |
                asset_id_seq
                    / \
                   /   \
                  v     v
       DigitalAsset#41  PhysicalAsset#42
             |                 |
       digital_assets      physical_assets
~~~

A shared sequence or an appropriate UUID mechanism can solve key generation at the application/provider tier. If two separate database sequences start at the same value, key collisions between subtypes become likely.

Some ORMs, such as corresponding versions of Hibernate, have restrictions when combining `TABLE_PER_CLASS` with `GenerationType.IDENTITY` because each table generating its own IDs can cause hierarchy-wide ID collisions. **Do not assume per-table `IDENTITY` always works for polymorphic inheritance.** Choose a generator supported by your provider that guarantees uniqueness across the hierarchy.

### 6.3. Polymorphic queries may use UNION

JPQL:

~~~jpql
SELECT a
FROM Asset a
ORDER BY a.assetCode
~~~

With `TABLE_PER_CLASS`, the provider may need to query multiple tables, such as equivalent SQL logic:

~~~sql
SELECT id, asset_code, 'DIGITAL' AS asset_kind
FROM digital_assets
UNION ALL
SELECT id, asset_code, 'PHYSICAL' AS asset_kind
FROM physical_assets;
~~~

This is an **illustration of the UNION mechanism**, not complete SQL of every provider; actual queries must also select subtype columns, supply NULLs for columns not belonging to a subtype, and handle sorting/data types per dialect.

Consequences:

- Querying by root can incur the cost of combining multiple tables.
- Adding a new subtype can widen polymorphic queries.
- A foreign key to "any Asset" is hard to express with **a standard single FK** if there is no shared root table.
- The DB usually cannot use a single UNIQUE/FOREIGN KEY constraint spanning all subtype tables.

### 6.4. When should TABLE_PER_CLASS be chosen?

Consider when:

- Subtypes are relatively independent and have large sets of subtype-specific attributes.
- Queries mostly target concrete subclasses directly rather than the root.
- A suitable hierarchy-wide ID generation strategy is in place.
- Polymorphic query costs and shared FK limitations are acceptable.

Do not choose it merely because "each Java class wants its own table". Lacking a root table to enforce shared identity can complicate relationships and integrated data.

## 7. Comparing the three strategies by identity and mapping

| Criterion | `SINGLE_TABLE` | `JOINED` | `TABLE_PER_CLASS` |
| --- | --- | --- | --- |
| Hierarchy storage tables | One table | Root table + subtype tables | One table per concrete class |
| ID columns | One PK in shared table | Root PK and PK/FK on subtypes | Separate PK on concrete tables |
| Logical identity of subtype entity | One ID from root hierarchy | One ID from root hierarchy | Needs unified/non-colliding ID across hierarchy |
| Recommended generator | Root-appropriate, unified | Root-appropriate, unified | Shared ID source is very important |
| Discriminator | Usually needed to distinguish subtypes | Can be used, depends on mapping/provider | Does not rely on a shared discriminator column |
| Subtype-only columns | In shared table; usually nullable | In subtype table, set NOT NULL directly | In concrete table, set NOT NULL directly |
| JOIN when reading a subtype | Usually no inheritance join needed | Usually needs root + subtype join | Usually no root join needed |
| Polymorphic root query | One table | Potentially many joins | Potentially UNION across many tables |
| FK to root entity | Simple | Simple to root table | Hard to enforce with a single DB FK |
| Points to watch | Subtype columns and conditional constraints | PK/FK between tables and join costs | Global IDs, UNION, and polymorphic relations |

No strategy is "best for all systems". Choose based on **identity**, **FK relationships**, **query patterns**, **how much subtypes differ**, and **schema constraints**.

## 8. How does @MappedSuperclass differ from a root @Entity?

### 8.1. Reusing mapping without creating a shared entity hierarchy

Another kind of base:

~~~java
package com.example.assets.domain;

import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;

@MappedSuperclass
public abstract class BaseRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    protected Long id;

    @Column(name = "created_by", length = 100)
    protected String createdBy;

    public Long getId() {
        return id;
    }
}
~~~

Independent entities:

~~~java
@Entity
@Table(name = "suppliers")
public class Supplier extends BaseRecord {
    // ...
}

@Entity
@Table(name = "warehouses")
public class Warehouse extends BaseRecord {
    // ...
}
~~~

Both `Supplier` and `Warehouse` inherit the `@Id` and `createdBy` declarations. However:

- `BaseRecord` **is not an entity**.
- Cannot use `em.find(BaseRecord.class, ...)`.
- Cannot use JPQL `FROM BaseRecord` to fetch both Supplier and Warehouse.
- Does not mean Supplier and Warehouse belong to **a single JPA entity inheritance hierarchy**.
- IDs of `Supplier#1` and `Warehouse#1` can be identical if tables/generators are configured independently, because they are **two different root entities**.

This is a vital distinction between **reusing an ID field** and **sharing the identity space of an entity hierarchy**.

### 8.2. @MappedSuperclass can sit above an entity root

A hierarchy can be organized as:

~~~text
BaseRecord (@MappedSuperclass)
      |
     Asset (@Entity, @Inheritance)
      |
   +-- DigitalAsset (@Entity)
   +-- PhysicalAsset (@Entity)
~~~

In this case, `Asset` inherits `@Id` metadata from `BaseRecord`. `Asset` remains the **root entity** of the hierarchy between Asset and its subclasses. Subtypes do not automatically generate extra identifiers just because ID metadata was declared higher up in a mapped superclass.

A useful rule: **the Java declaration location of `@Id` and the boundary of the entity hierarchy do not always coincide**. `@Id` can be inherited from `@MappedSuperclass`; yet JPA manages polymorphic identity from the actual **root entity**.

### 8.3. A mapped superclass cannot serve as an entity relationship target

Unsuitable example:

~~~java
// Cannot treat BaseRecord as a polymorphic entity target:
@ManyToOne
private BaseRecord owner;
~~~

`BaseRecord` is not an entity, so it has no table/entity identity for JPA to map a polymorphic relationship to it. If the business needs an association to multiple subtypes, there must be a **suitable entity root**, an explicitly designed reference table, or another relationship model.

## 9. Limits of @AttributeOverride and @AssociationOverride in inheritance

Inheritance helps share mapping attributes, yet there are cases where column names must be changed when reusing mappings from `@MappedSuperclass`.

### 9.1. Overriding columns of attributes inherited from a mapped superclass

Suppose:

~~~java
@MappedSuperclass
public abstract class AuditFields {

    @Column(name = "created_by")
    protected String createdBy;

    @Column(name = "created_at")
    protected java.time.Instant createdAt;
}
~~~

An inheriting entity:

~~~java
@Entity
@Table(name = "supplier_accounts")
@AttributeOverride(
    name = "createdBy",
    column = @Column(name = "creator_login", length = 120)
)
public class SupplierAccount extends AuditFields {

    @Id
    private Long id;
}
~~~

`@AttributeOverride(name = "createdBy")` uses the inherited **Java attribute name**, while `@Column(name = "creator_login")` declares the physical column name on this entity's table.

This is a common use of overrides when mappings are shared from a **mapped superclass** or embeddable.

### 9.2. For inherited associations, use @AssociationOverride

If a mapped superclass has:

~~~java
@MappedSuperclass
public abstract class OwnedRecord {

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "owner_id")
    protected AppUser owner;
}
~~~

A concrete entity wants to rename the FK column:

~~~java
@Entity
@Table(name = "documents")
@AssociationOverride(
    name = "owner",
    joinColumns = @JoinColumn(name = "created_by_user_id")
)
public class Document extends OwnedRecord {

    @Id
    private Long id;
}
~~~

`@AssociationOverride` is for association mappings; `@AttributeOverride` is for basic/embedded attributes. Do not use `@AttributeOverride` to rename the join column of a `@ManyToOne`.

### 9.3. Do not treat overrides as a way to change a subclass's identity

If root `Asset` already has `@Id Long id`, a subclass should not use `@AttributeOverride` to "create a new primary key" or swap the ID source just for itself.

Distinguish:

- **Overriding inherited attribute metadata** within JPA limits, such as renaming a column from a mapped superclass.
- **Changing inheritance strategy** via `@Inheritance` on the root entity.
- **Setting the subclass table's PK/FK column** in `JOINED` via `@PrimaryKeyJoinColumn`.
- **Defining entity identity** via `@Id`/`@EmbeddedId` at the appropriate hierarchy.

These four operations solve different problems.

## 10. Table and column names are governed by the hierarchy

Do not assume every `@Entity` can choose an independent table in every strategy.

### With SINGLE_TABLE

~~~java
@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
abstract class Asset { ... }

@Entity
@Table(name = "digital_assets") // Does not create a separate subtype table as in JOINED.
class DigitalAsset extends Asset { ... }
~~~

`DigitalAsset` uses the **root table**. Putting `@Table(name = "digital_assets")` on a subclass does not make the provider create a subtype table like `JOINED`; actual behavior must follow the chosen strategy.

### With JOINED

~~~java
@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.JOINED)
abstract class Asset { ... }

@Entity
@Table(name = "digital_assets")
class DigitalAsset extends Asset { ... }
~~~

The name `digital_assets` applies to the table containing subtype-specific columns, with PK/FK joining to `assets`.

### With TABLE_PER_CLASS

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
abstract class Asset { ... }

@Entity
@Table(name = "digital_assets")
class DigitalAsset extends Asset { ... }
~~~

The `digital_assets` table contains both the inherited `asset_code` field and the distinct `download_url` field.

**You cannot mix ideas arbitrarily**, such as expecting the same root entity to use SINGLE_TABLE for subtype A and JOINED for subtype B without provider-specific extensions beyond portable mappings. Standard JPA picks **one inheritance strategy for one entity hierarchy**.

## 11. Polymorphic queries and the real type of an entity

When `Asset` is an `@Entity` root, JPQL can query:

~~~java
List<Asset> assets = em.createQuery(
    """
    SELECT a
    FROM Asset a
    ORDER BY a.id
    """,
    Asset.class
).getResultList();
~~~

The returned list can contain `DigitalAsset` and `PhysicalAsset` depending on the data, even though the Java variable has type `Asset`. That is a **polymorphic query**.

### 11.1. Querying one subtype directly

~~~java
List<DigitalAsset> digitalAssets = em.createQuery(
    """
    SELECT d
    FROM DigitalAsset d
    WHERE d.downloadUrl IS NOT NULL
    """,
    DigitalAsset.class
).getResultList();
~~~

This query from a subtype does not need to fetch `PhysicalAsset` entities.

### 11.2. TYPE and TREAT

JPQL supports filtering by entity type:

~~~java
List<Asset> onlyDigital = em.createQuery(
    """
    SELECT a
    FROM Asset a
    WHERE TYPE(a) = DigitalAsset
    """,
    Asset.class
).getResultList();
~~~

When you need to access a field present only on a subtype in a query through the root, JPA supports `TREAT` per the appropriate specification version:

~~~jpql
SELECT a
FROM Asset a
WHERE TREAT(a AS DigitalAsset).downloadUrl = :url
~~~

`TYPE` and `TREAT` syntax make sense in an **entity inheritance hierarchy**; you cannot use `TYPE(a)` with a `@MappedSuperclass` as though it were an entity query root.

### 11.3. Same ID does not suffice to infer the same entity

Within a hierarchy, JPA also recognizes the actual entity type. Two Java references retrieved via different queries can represent the same managed entity, such as `Asset#41` actually being `DigitalAsset#41`.

Conversely, `Supplier#41` and `Warehouse#41` inheriting from the same `@MappedSuperclass BaseRecord` remain **two independent entities**. Just having a field named `id` with the same value `41` does not make them the same persistent object.

### 11.4. equals/hashCode are not automatically implemented by JPA using ID

Entity classes can use default Java reference equality or implement custom `equals/hashCode`. With inheritance, writing custom `equals` requires thinking even more about:

- Comparisons between root and subclass.
- Unassigned IDs for new entities.
- Provider proxies and runtime classes.
- `hashCode` stability if an ID is assigned after inserting the object into a `HashSet`.

**Do not equate JPA persistence identity with Java `equals()` on every entity.** If a project defines ID-based equality, establish a consistent policy across the entire hierarchy and test new/managed/detached scenarios. This lesson focuses on **ORM identity**, without prescribing a single `equals/hashCode` template for every application.

## 12. Can composite keys be inherited?

A root entity can use a composite key under `@EmbeddedId` or `@IdClass` when the domain requires it. The key point is that subclasses still **inherit that same identifier**, without setting up a separate key set of their own.

Abbreviated example:

~~~java
@Embeddable
public class AssetId implements java.io.Serializable {

    private String tenantCode;
    private Long localNumber;

    protected AssetId() {
    }

    // Constructor, getters, equals, and hashCode...
}
~~~

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Asset {

    @EmbeddedId
    private AssetId id;

    // Shared attributes...
}
~~~

A subtype:

~~~java
@Entity
public class DigitalAsset extends Asset {

    private String downloadUrl;

    // Do not declare an additional @Id.
}
~~~

With `JOINED`, creating the subclass table requires a **composite primary/foreign key** referencing the root's key columns. Annotations and schemas must map every key component completely, never taking just one part and treating it as sufficient identity for the subclass.

When a composite key contains a derived identity relationship, `@MapsId` and related annotations may be needed in an appropriate model; however, **derived identity between two linked entities** differs from **a PK join between root/subclass tables of entity inheritance**.

## 13. Queries and relationships when the target is the root entity

Example of a `Campaign` linking to any asset:

~~~java
@Entity
public class Campaign {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "featured_asset_id")
    private Asset featuredAsset;
}
~~~

This is an example association to the **`Asset` root entity**. Because `Asset` is an entity, JPA can return an actual instance of `DigitalAsset` or `PhysicalAsset`.

In the database:

- With `SINGLE_TABLE`, the FK can point directly to `assets.id`.
- With `JOINED`, the FK can also point to `assets.id` because all subtypes have root rows.
- With `TABLE_PER_CLASS` and an abstract root lacking a root table, a single SQL FK pointing to "all concrete asset tables" cannot be expressed as a standard FK. The provider can support polymorphic queries, yet database constraints become harder to design.

If a large part of the model relates to "any subtype of Asset", this is a major reason to consider `SINGLE_TABLE` or `JOINED` over `TABLE_PER_CLASS`.

### 13.1. Association to a concrete subclass

If a field has type `DigitalAsset`:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "featured_digital_asset_id")
private DigitalAsset digitalAsset;
~~~

the association accepts only the matching concrete subclass. With `JOINED`, the DB FK mapping can point to the subtype table or appropriate table depending on mapping/provider; when you need to restrict to digital assets only, check the actual FK/PK design.

## 14. Not every business difference needs an entity subclass

An inheritance model can look appealing in Java while unnecessarily complicating the schema.

For instance, two Asset kinds differ only by a `formatCode` attribute with no distinct behavior. You might only need:

~~~java
@Entity
public class Asset {

    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private AssetKind kind;

    private String formatCode;
}
~~~

Or use **composition**:

~~~java
@Entity
public class Asset {
    @Id
    private Long id;

    @Embedded
    private AssetDetails details;
}
~~~

These two examples are **alternative design options**, not code combined directly with the previous hierarchy.

| Need | Design to consider |
| --- | --- |
| Distinct behavior and attributes per subtype, polymorphic queries needed | Entity inheritance |
| Only a few classification fields, no significant subclass behavior | One entity with an enum |
| Group of fields forming a value object with no separate ID | `@Embeddable` + `@Embedded` |
| Two objects with separate lifecycles and identities linked together | `@OneToOne`, `@ManyToOne`, ... association |
| Want to reuse ID and audit fields across independent entities | `@MappedSuperclass` |

In particular, do not confuse `@MappedSuperclass` with entity inheritance. Having two entities extend the same Java base class does not necessarily mean they are stored as one ORM hierarchy.

## 15. Limits on UNIQUE constraints across strategies

Suppose `assetCode` must be unique **across the entire hierarchy**, regardless of subtype.

### SINGLE_TABLE

~~~sql
ALTER TABLE assets
ADD CONSTRAINT uk_assets_code UNIQUE (asset_code);
~~~

Because all subtypes reside in one table, the unique constraint is simple and clear.

### JOINED

~~~sql
ALTER TABLE assets
ADD CONSTRAINT uk_assets_code UNIQUE (asset_code);
~~~

`assetCode` is stored in the root table, so the root unique constraint checks the entire hierarchy.

### TABLE_PER_CLASS

~~~text
digital_assets(asset_code UNIQUE)
physical_assets(asset_code UNIQUE)
~~~

Two unique constraints on two separate tables **do not prevent** the same `assetCode` from appearing in both tables. If hierarchy-wide uniqueness is truly needed, an additional mechanism such as a shared code registry table, transactional allocation service, or revisiting the inheritance strategy is required.

The same goes for IDs: a PK on each concrete table does not automatically check uniqueness across all tables. This is a **schema-level constraint limitation** that cannot be solved merely by putting `@Column(unique = true)` on an inherited field.

## 16. Limits on changing the subtype of an existing entity

Suppose the database currently holds `DigitalAsset#41`, and later the business wants to "change it to `PhysicalAsset#41`".

You cannot simply call:

~~~java
Asset asset = em.find(Asset.class, 41L);

// No standard JPA operation exists:
// em.changeEntityType(asset, PhysicalAsset.class);
~~~

JPA provides no general API to transform a **managed instance of one entity subtype** into an instance of another subtype while keeping the same identity and persistence state. An object's runtime class cannot be swapped in place.

At the SQL tier, the operation is also complex:

- `SINGLE_TABLE`: needs changing the discriminator, clearing/populating subtype columns, and satisfying conditional constraints.
- `JOINED`: needs swapping rows in subclass tables while preserving root ID and related links.
- `TABLE_PER_CLASS`: needs moving the row between concrete tables and checking uniqueness/relationships.

These steps can leave managed entities/proxies inconsistent. Therefore, if "changing asset type" is a frequent business operation, consider **one entity with a type field and composition**, or a controlled data migration workflow. **Entity subtyping usually fits when an entity's type is relatively stable over its lifecycle.**

## 17. Multi-level inheritance and strategy limits

A hierarchy can have multiple levels:

~~~text
Asset (@Entity, root)
  |
  +-- DigitalAsset (@Entity, abstract)
         |
         +-- DownloadableBook (@Entity)
         +-- VideoCourse (@Entity)
  |
  +-- PhysicalAsset (@Entity)
~~~

You still need to think through:

1. **One logical ID** inherited across levels.
2. The `@Inheritance` strategy at the root applied to mapping the hierarchy.
3. Concrete tables and PK/FK per the chosen strategy.
4. Queries `FROM Asset`, `FROM DigitalAsset`, and `FROM DownloadableBook` matching allowed type scopes.
5. Entity/discriminator names avoiding collisions and reflecting a consistent schema.

Do not try to apply `JOINED` just to the `DigitalAsset` branch and `SINGLE_TABLE` to the `PhysicalAsset` branch as a portable JPA config for the same root, because those are different hierarchy mapping strategies. If complex mixing beyond standard JPA is needed, evaluate provider-specific features and long-term maintainability.

## 18. When designing migrations, evaluate identity first

Switching from `SINGLE_TABLE` to `JOINED` or from `JOINED` to `TABLE_PER_CLASS` is a **data storage model change**, not just editing annotations.

### Example: SINGLE_TABLE to JOINED

Initial state:

~~~text
assets(
    id PK,
    asset_kind,
    asset_code,
    download_url,
    weight_grams
)
~~~

Target state:

~~~text
assets(id PK, asset_code)
digital_assets(asset_id PK/FK, download_url)
physical_assets(asset_id PK/FK, weight_grams)
~~~

A general plan:

1. Create subtype tables with PK/FK referencing the root table.
2. Copy subtype data based on discriminator, **preserving existing IDs**.
3. Verify each root row has the exact required subtype.
4. Update the application/mappings according to the rollout plan.
5. Move `NOT NULL`, `UNIQUE`, and corresponding indexes.
6. Drop old columns only once applications and queries have completely switched over.

Do not generate new IDs when migrating subtype data if external systems reference old IDs. Preserving identity is a critical requirement in inheritance migrations.

### Switching to TABLE_PER_CLASS

Additional things to consider:

- There is no longer a unified root table for all associations to point to.
- IDs and unique values can collide between concrete tables.
- Root queries shift to a multi-table/union mechanism.
- FKs to root or audits/events using IDs must be redesigned.

If the project has many relations to the root entity, the cost of switching to `TABLE_PER_CLASS` can be far greater than merely splitting a few columns.

## 19. Common configuration errors

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| Subclass declares a new `@Id` | Confusing a subtype with an independent root entity | Keep key on root/mapped superclass, do not add an independent PK |
| `DigitalAsset.id` and `PhysicalAsset.id` collide under TABLE_PER_CLASS | Each table generates its own IDs | Use a shared ID source/hierarchy-wide ID design |
| FK between JOINED tables fails on insert | Missing corresponding root row or wrong PK join | Check `@PrimaryKeyJoinColumn` and PK/FK schema |
| A subclass field NOT NULL fails for other subtypes | SINGLE_TABLE shares one table across subtype columns | Allow null in shared schema and use discriminator-based constraints/validation |
| JPQL `FROM BaseRecord` does not work | `BaseRecord` is `@MappedSuperclass` | Query an entity root or concrete entities |
| `@Table` on subclass does not create expected table | Root uses SINGLE_TABLE | Check `@Inheritance` and actual schema |
| `FROM Asset` query is slow | JOINED creates joins or TABLE_PER_CLASS creates unions | Evaluate query plan and strategy against workload |
| Cannot declare one FK to all concrete subtypes | TABLE_PER_CLASS lacks a unified root table | Consider SINGLE_TABLE/JOINED or another reference model |
| `@AttributeOverride` does not change subclass key | Field override does not create a separate identity | Design `@Id` at root, PK join per inheritance |
| `@AssociationOverride` misused on basic field | Confusing association with plain attribute | Use `@AttributeOverride` for basic/embeddable mappings |
| Using Java `final`/record as an entity subtype | Incompatible with portable entity class constraints | Use entity classes meeting JPA requirements |
| Trying to change discriminator after persist | Actually changing the entity type | Design a migration or use composition/type-field model |
| Changing strategy breaks ID links | Migration altered tables/keys without migrating FKs completely | Plan to preserve identity and update references |

## 20. Practice scenarios

### Exercise 1. Root already has @Id; does the subclass need another @Id?

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
abstract class Asset {
    @Id
    Long id;
}

@Entity
class DigitalAsset extends Asset {
    String downloadUrl;
}
~~~

**Answer:** No. `DigitalAsset` inherits ID from `Asset`. In `JOINED`, `DigitalAsset`'s table can have a PK/FK pointing to the root table, yet the Java entity does not declare another primary key.

### Exercise 2. Why do two JOINED tables both store ID 90?

~~~text
assets.id = 90
digital_assets.asset_id = 90
~~~

**Answer:** Both rows are storage parts of **the same entity `DigitalAsset#90`**. `asset_id` in the child table is a PK/FK to the root table, not the ID of an independent entity.

### Exercise 3. Can SINGLE_TABLE set download_url NOT NULL for all rows?

**Answer:** No if subtype `PhysicalAsset` lacks a `downloadUrl` attribute. Keep it nullable at the shared table level and validate conditionally by discriminator, or use a different mapping.

### Exercise 4. Supplier and Warehouse both extend @MappedSuperclass; is having ID equal to 1 an error?

**Answer:** Not necessarily. If they are two independent root entities, each table having ID 1 is normal. `@MappedSuperclass` only shares metadata; it does not create a polymorphic entity hierarchy with shared IDs.

### Exercise 5. What problem does TABLE_PER_CLASS have when using two separate sequences?

**Answer:** Two sequences can assign the exact same ID to two subclasses. If entities in the same hierarchy must be managed and queried polymorphically, this is an inconsistent identity design. Use a shared ID source and guarantee hierarchy-wide uniqueness.

### Exercise 6. Is @PrimaryKeyJoinColumn the same as @MapsId?

**Answer:** Both involve PK/FK yet differ in semantics. `@PrimaryKeyJoinColumn` in `JOINED` joins root/subclass tables of **one entity**; `@OneToOne @MapsId` represents **two distinct entities** with a derived key.

### Exercise 7. Why are FKs to Asset difficult with TABLE_PER_CLASS?

**Answer:** Because there may be no root table holding all asset IDs, while real IDs reside across multiple concrete tables. A standard FK requires one specific target table/column; it cannot portably point simultaneously to multiple subtype tables.

### Exercise 8. Can an asset currently a DigitalAsset switch to PhysicalAsset via a setter?

**Answer:** No. That changes the entity type and storage mapping, not just a field value. A suitable data workflow is needed, or choose a model with a classification field instead of subclasses if type changes happen frequently.

### Exercise 9. Does querying from the root return subclasses?

~~~jpql
SELECT a FROM Asset a
~~~

**Answer:** It can return all concrete entities belonging to the matching hierarchy, because `Asset` is the root entity; if `Asset` were only `@MappedSuperclass`, the JPQL above would be invalid as an entity root.

## 21. Summary of design principles

Identity and mapping constraints in a hierarchy can be condensed into these principles:

1. **Declare one identity model for the entity hierarchy**: `@Id`/`@EmbeddedId` on the root entity or inherited by the root from a mapped superclass; do not create independent primary keys on subclasses.
2. **Choose the right table storage strategy**: `SINGLE_TABLE` has one table and discriminator; `JOINED` has PK/FK between root and subtypes; `TABLE_PER_CLASS` uses multiple concrete tables and needs hierarchy-wide uniqueness control.
3. **Do not confuse Java inheritance with JPA entity inheritance**: `@MappedSuperclass` shares metadata yet is not a polymorphically queryable entity.
4. **Constraint limits depend on the strategy**: SINGLE_TABLE struggles with table-wide NOT NULL on single-subtype fields; TABLE_PER_CLASS struggles with hierarchy-wide uniqueness/FKs; JOINED increases table count and joins.
5. **Do not use overrides to replace a subtype's ID**: `@AttributeOverride`/`@AssociationOverride` handle appropriate inherited mapping details, whereas `@PrimaryKeyJoinColumn` joins subclass tables to the root in JOINED.
6. **Polymorphic queries have their own costs and rules**: root queries can return subtypes; TYPE/TREAT work on entity hierarchies; actual SQL may use discriminators, joins, or unions.
7. **Choose inheritance by lifecycle and relationships**: if subtypes frequently change type or need independent identities, consider one entity with a type field, composition, or linked entities instead of forcing inheritance.

Remember the final picture: **a `DigitalAsset` object has one JPA identifier**, whether its data sits in **one shared row** (`SINGLE_TABLE`), **one root row plus one subclass row** (`JOINED`), or **one row in a concrete table** (`TABLE_PER_CLASS`). Row distribution may vary, yet each child class must never become an arbitrary separate key and mapping system detached from the chosen hierarchy model.
