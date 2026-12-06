# Impact on Keys, Constraints, and Required Attributes

## 1. How Does Entity Inheritance Change Constraint Structure?

In object-oriented programming, a subclass inherits attributes and behavior from its parent class. In a relational database, however, **tables, primary keys, foreign keys, `NOT NULL`, and `UNIQUE` constraints** must be placed on concrete physical columns. Therefore, when mapping an entity hierarchy using Jakarta Persistence (JPA) with Hibernate ORM, the inheritance strategy directly affects:

- The number of tables and where inherited attributes are stored.
- The placement and scope of the **primary key** (PK) and **foreign keys** (FK).
- The ability to enforce **hierarchy-wide uniqueness** for a value, rather than only per subtype.
- How to declare attributes **required across all subtypes** versus attributes **required only on one subtype**.
- The ability to use database `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` constraints to protect data.
- How other entities reference the parent class or a specific child class.
- Schema and data evolution when adding new subtypes.

Three standard entity inheritance strategies are declared via `@Inheritance`:

~~~java
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@Inheritance(strategy = InheritanceType.JOINED)
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
~~~

Choose **one** strategy per hierarchy, never all three simultaneously.

Throughout this lesson, we use an asset management system:

~~~text
                  Asset (abstract parent class)
                     id: Long
                     assetCode: String
                     displayName: String
                       /       \
                      /         \
              BookAsset       LaptopAsset
                isbn             serialNumber
~~~

Business rules:

1. Every asset has an identifier `id`, code `assetCode`, and name `displayName`.
2. `assetCode` must be non-empty and **unique across all assets**, regardless of type.
3. Books must have `isbn`; laptops must have `serialNumber`.
4. `isbn` is meaningful only for books; `serialNumber` is meaningful only for laptops.
5. No two books may share an ISBN; no two laptops may share a serial number.
6. Another task may reference `Asset` in general without needing to know whether it is a book or a laptop.

The challenge lies in requirements 2, 3, 4, and 6: whether these rules can be enforced directly by the database or require additional data structures depends on the inheritance strategy.

## 2. Distinguishing Java Inheritance, Entity Hierarchy, and Data Tables

Inheritance in Java:

~~~java
public abstract class Asset {
    protected String assetCode;
}

public class BookAsset extends Asset {
    private String isbn;
}
~~~

shows only the relationship between **Java classes**. It does not determine whether data lives in one table or multiple tables.

When using JPA, decide whether the parent class is:

- **`@Entity`**: an entity root of a hierarchy. Subclasses marked `@Entity` participate in polymorphic relationships, such as `select a from Asset a`.
- **`@MappedSuperclass`**: merely provides inherited mappings for child entities; the parent class itself is not a managed entity, has no separate table, and cannot be the direct target of a standard polymorphic entity query.

If the parent class is an entity and `@Inheritance` is omitted, the Jakarta Persistence default strategy is **`SINGLE_TABLE`**. Even with a default, explicit declaration usually helps readers clearly understand the chosen schema.

### 2.1. Primary Keys Do Not Mean “Each Child Class Has Its Own Independent ID”

In a hierarchy with an entity root, the ID represents the **identity of the entity**. With `SINGLE_TABLE` and `JOINED`, the shared ID is easy to see through one root table. With `TABLE_PER_CLASS`, each concrete subtype has its own table, yet Hibernate still must manage entities consistently, including polymorphic queries and cross-subtype identity.

Do not assume each child table can independently generate IDs starting from 1 regardless of the other tables; especially with `TABLE_PER_CLASS`, Hibernate requires an ID generation mechanism guaranteeing hierarchy-wide uniqueness in polymorphic entity contexts.

### 2.2. Java Constraints and Database Constraints Are Two Different Layers

Example:

~~~java
@Column(nullable = false, unique = true, length = 40)
private String assetCode;
~~~

Options on `@Column` describe **mapping metadata and intended DDL**. They do not turn every Java code edit into a migration, nor do they stop non-ORM write paths.

If the database already has a table lacking a `UNIQUE` constraint, adding `unique = true` to the entity does not ensure the constraint appears in production. Conversely, when the database enforces a real constraint, it can reject a transaction even if the object passed Java validation.

Distinguish the layers:

| Layer | Example | What Does It Guarantee? |
|---|---|---|
| Java model | Constructor requires book ISBN | Can block certain ways of creating objects |
| Bean Validation | `@NotBlank` on `isbn` | Checks values when validation is invoked/integrated |
| JPA metadata | `@Column(nullable = false)` | Provides mapping info, schema generation, and corresponding provider behavior |
| Database constraints | `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY` | DB checks every write path subject to those constraints |
| Business transaction | Validating type changes, creating/deleting assets | Coordinates cross-table rules, concurrency, and lifecycle |

A reliable design must decide **which layer enforces each critical invariant**, especially when data is written by multiple services or scripts.

## 3. Three Inheritance Strategies and Key/Constraint Scope

| Characteristic | `SINGLE_TABLE` | `JOINED` | `TABLE_PER_CLASS` |
|---|---|---|---|
| Physical tables | One table for the whole hierarchy | Parent table plus subtype tables | One table per concrete subtype |
| Entity PK | One PK on the shared table | PK on parent table; child tables use PK as FK too | PK on each child table |
| Inheritance FK between parent/child | Not needed | Yes, from child PK to parent PK | No shared parent table to link to |
| Shared column like `assetCode` | One column in shared table | One column in parent table | Duplicated in each child table |
| `UNIQUE(assetCode)` across hierarchy | Simple on shared table | Simple on parent table | Cannot be enforced solely via separate per-table UNIQUE constraints |
| `isbn` column dedicated to Book | Present in shared table, usually nullable | Resides in Book table, can be `NOT NULL` | Resides in Book table, can be `NOT NULL` |
| Subtype identification | Usually via discriminator | Via child table, optionally combined with discriminator per mapping | Via source table in polymorphic queries |
| Polymorphic query | Reads shared table | May have to join subclass tables | Usually must union concrete tables |
| FK from another table to `Asset` | Points to shared table | Points to parent table | No shared `assets` table to FK to |
| Adding a new subtype | Add type value and corresponding columns | Add subtype table | Add concrete table |

This table shows that **an ORM decision is simultaneously a decision about what constraints DDL can enforce**.

## 4. SINGLE_TABLE: One Primary Key and All Subtypes Share One Table

### 4.1. Root Entity and Two Subtypes

In `SINGLE_TABLE`, all records are stored in one table, such as `assets`. A discriminator column distinguishes book records from laptop records.

~~~java
package example.assets;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.DiscriminatorType;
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
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "asset_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 12
)
public abstract class Asset {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "asset_seq")
    @SequenceGenerator(
        name = "asset_seq",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, unique = true, length = 40)
    private String assetCode;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Asset() {}

    protected Asset(String assetCode, String displayName) {
        this.assetCode = assetCode;
        this.displayName = displayName;
    }

    public Long getId() { return id; }
    public String getAssetCode() { return assetCode; }
    public String getDisplayName() { return displayName; }
}
~~~

Book subtype:

~~~java
package example.assets;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("BOOK")
public class BookAsset extends Asset {

    // Physical column is shared with other subtypes.
    // LAPTOP records have no ISBN, so avoid table-wide NOT NULL.
    @Column(name = "isbn", length = 17, unique = true)
    private String isbn;

    protected BookAsset() {}

    public BookAsset(String code, String name, String isbn) {
        super(code, name);
        this.isbn = isbn;
    }

    public String getIsbn() { return isbn; }
}
~~~

Laptop subtype:

~~~java
package example.assets;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("LAPTOP")
public class LaptopAsset extends Asset {

    @Column(name = "serial_number", length = 80, unique = true)
    private String serialNumber;

    protected LaptopAsset() {}

    public LaptopAsset(String code, String name, String serialNumber) {
        super(code, name);
        this.serialNumber = serialNumber;
    }

    public String getSerialNumber() { return serialNumber; }
}
~~~

In the entities above:

- `Asset` is the root entity holding the hierarchy's single `@Id` mapping.
- `@DiscriminatorColumn` declares the column identifying entity type. Both subtypes carry distinct `@DiscriminatorValue` values.
- `assetCode` and `displayName` belong to the parent class, so every record has them.
- `isbn` belongs only to `BookAsset` and `serialNumber` belongs only to `LaptopAsset`, yet both columns reside on the **same `assets` table**.
- No second primary key or `@JoinColumn` between BookAsset and Asset is needed: there is no child table to join.

### 4.2. Physical Data Layout

~~~text
                      TABLE assets
+----+------------+------------+--------------+------------+---------------+
| id | asset_kind | asset_code | display_name | isbn       | serial_number |
+----+------------+------------+--------------+------------+---------------+
|  1 | BOOK       | A-001      | Java Basics  | 978...     | NULL          |
|  2 | LAPTOP     | A-002      | Workstation  | NULL       | SN-2026-A     |
|  3 | BOOK       | A-003      | SQL Guide    | 979...     | NULL          |
+----+------------+------------+--------------+------------+---------------+
               One PK and one UNIQUE(asset_code) scope
~~~

This data explains why `SINGLE_TABLE` makes polymorphic queries and shared-attribute unique constraints easy: **every row in the hierarchy resides in one table**.

### 4.3. Shared NOT NULL vs. Per-Subtype NOT NULL Constraints

`NOT NULL` can be applied directly to:

- `id`: primary key.
- `asset_kind`: discriminator, if required by the schema and write strategy.
- `asset_code`: every asset has a code.
- `display_name`: every asset has a name.

However, **you cannot simply put `NOT NULL` across the whole `isbn` column** when laptop rows need `NULL`. Likewise, `serial_number` must allow null on book rows.

Therefore, in `SINGLE_TABLE` mappings, do not mechanically apply `@Column(nullable = false)` to every subclass attribute. Such a constraint can cause `NOT NULL` DDL to conflict with data from other subtypes, depending on the provider and schema generation setup.

Still, allowing a physical column to hold `NULL` **does not mean ISBN may be omitted on a BookAsset**. To protect this rule at the DB level, use a discriminator-conditional `CHECK` constraint.

### 4.4. Illustrative PostgreSQL Schema with Per-Subtype CHECK

Illustrative DDL for the `SINGLE_TABLE` hierarchy:

~~~sql
CREATE SEQUENCE asset_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_kind VARCHAR(12) NOT NULL,
    asset_code VARCHAR(40) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    isbn VARCHAR(17),
    serial_number VARCHAR(80),

    CONSTRAINT uk_assets_code UNIQUE (asset_code),
    CONSTRAINT uk_assets_isbn UNIQUE (isbn),
    CONSTRAINT uk_assets_serial UNIQUE (serial_number),

    CONSTRAINT ck_assets_subtype_fields CHECK (
        (asset_kind = 'BOOK'
            AND isbn IS NOT NULL
            AND serial_number IS NULL)
        OR
        (asset_kind = 'LAPTOP'
            AND isbn IS NULL
            AND serial_number IS NOT NULL)
    )
);
~~~

The application uses `@SequenceGenerator` to fetch IDs from `asset_id_seq`; thus in this example the ORM can allocate IDs prior to `INSERT`. The DDL above illustrates a PostgreSQL schema design and does not guarantee Hibernate generates the exact SQL line-for-line in every dialect.

Meaning of `CHECK`:

- `BOOK` rows must have `isbn` and must not carry `serial_number`.
- `LAPTOP` rows must have `serial_number` and must not carry `isbn`.
- Discriminator values outside `BOOK`/`LAPTOP` cannot pass this CHECK.
- Rules are checked in the DB, even when data is written via SQL outside the ORM.

If the system later allows another subtype or lets some subtype populate both fields, the CHECK must be updated to reflect business rules. **Do not put per-subtype constraints into migrations and forget to update them when adding child classes.**

Since databases vary in CHECK support, syntax and enforcement must be verified against your DBMS and version; older DB versions may handle CHECK differently than expected. Constraints in migrations must be verified on the target database.

### 4.5. UNIQUE on Subclass Columns and NULL Values

`UNIQUE(isbn)` on the shared table prevents two books from sharing an ISBN. Meanwhile, laptop rows have `isbn = NULL`. Many DB systems allow multiple NULL values in a unique constraint, though exact rules for NULLs and unique indexes vary across DBMSs.

In PostgreSQL, consider conditional unique indexes:

~~~sql
CREATE UNIQUE INDEX uk_assets_book_isbn
    ON assets (isbn)
    WHERE asset_kind = 'BOOK';

CREATE UNIQUE INDEX uk_assets_laptop_serial
    ON assets (serial_number)
    WHERE asset_kind = 'LAPTOP';
~~~

These two indexes illustrate **per-subtype unique scoping**. If you already created table-wide unique constraints as in the previous DDL, avoid adding redundant indexes unnecessarily; pick one design suited to your queries, data, and operations. Partial indexes here are a PostgreSQL feature, not portable JPA DDL.

### 4.6. Risks When Using Bean Validation @NotNull/@NotBlank

Business validation can be placed on subclass attributes:

~~~java
import jakarta.validation.constraints.NotBlank;

@Entity
@DiscriminatorValue("BOOK")
public class BookAsset extends Asset {

    @NotBlank
    @Column(name = "isbn", length = 17)
    private String isbn;

    // ...
}
~~~

`@NotBlank` applies **to validated BookAsset instances**, not meaning every row in `assets` must have an ISBN. However, if a schema-generation setup integrates Bean Validation to infer `NOT NULL` from validation annotations, inspect the exact DDL and configuration. Prevent automatic DDL inference from generating constraints incompatible with `SINGLE_TABLE`.

Safe rule: **per-subtype conditional validation in Java; discriminator-conditional CHECK constraints in the DB** if integrity must be enforced across all write paths.

### 4.7. A Limitation of SINGLE_TABLE: Legacy Subtype Data and New Subtypes

Suppose later a `VehicleAsset` is added with a mandatory `licensePlate`. You must:

1. Add the subtype mapping and new discriminator value, e.g., `VEHICLE`.
2. Add a nullable `license_plate` column to the shared table, since existing rows are BOOK/LAPTOP.
3. Update the CHECK constraint to require `license_plate IS NOT NULL` when `asset_kind = 'VEHICLE'`.
4. Consider dedicated unique/index constraints for the license plate.
5. Plan migrations and rollouts across old/new application instances so transition-time records are not rejected.

If a hierarchy has many subtypes with many dedicated fields, the shared table accumulates many type-specific nullable columns. That is not inherently wrong, yet it complicates expressing single-subtype constraints in DDL.

## 5. JOINED: Child Table PK Is Simultaneously an FK to the Parent Table

`JOINED` separates shared attributes into a parent table and specific attributes into child tables. Each subclass entity is represented by **one row in the parent table and one row in the subtype table**, sharing a single identifier.

### 5.1. Mapping Declaration

The parent class retains `@Entity`, `@Id`, `@GeneratedValue`, and shared fields as in the previous example, while choosing:

~~~java
@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Asset {
    // @Id, @GeneratedValue, assetCode, displayName
    // kept as in the SINGLE_TABLE section.
}
~~~

Inherited attributes **do not need to be redeclared** in each subclass. For the book subclass, a dedicated table holds book columns:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "book_assets")
@PrimaryKeyJoinColumn(name = "id", referencedColumnName = "id")
public class BookAsset extends Asset {

    @Column(name = "isbn", nullable = false, unique = true, length = 17)
    private String isbn;

    protected BookAsset() {}

    public BookAsset(String code, String name, String isbn) {
        super(code, name);
        this.isbn = isbn;
    }

    public String getIsbn() { return isbn; }
}
~~~

Laptop subtype:

~~~java
@Entity
@Table(name = "laptop_assets")
@PrimaryKeyJoinColumn(name = "id", referencedColumnName = "id")
public class LaptopAsset extends Asset {

    @Column(name = "serial_number", nullable = false, unique = true, length = 80)
    private String serialNumber;

    protected LaptopAsset() {}

    public LaptopAsset(String code, String name, String serialNumber) {
        super(code, name);
        this.serialNumber = serialNumber;
    }
}
~~~

These snippets illustrate an **alternative** to the entire `SINGLE_TABLE` hierarchy in the previous section; do not place two `Asset` definitions in the same application simultaneously. Imports for `LaptopAsset` annotations mirror those of the book subclass. `@PrimaryKeyJoinColumn` specifies the PK column in the subtype table referencing the root table's PK column; when default names match, explicit declaration can be omitted.

Major difference: with `JOINED`, `isbn` exists **only in `book_assets`**, so `nullable = false` and `UNIQUE` can be expressed directly on this column without conflicting with laptop rows.

### 5.2. Illustrative DDL

~~~sql
CREATE SEQUENCE asset_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL,
    display_name VARCHAR(150) NOT NULL,
    CONSTRAINT uk_assets_code UNIQUE (asset_code)
);

CREATE TABLE book_assets (
    id BIGINT PRIMARY KEY,
    isbn VARCHAR(17) NOT NULL,
    CONSTRAINT fk_book_asset
        FOREIGN KEY (id) REFERENCES assets(id),
    CONSTRAINT uk_book_isbn UNIQUE (isbn)
);

CREATE TABLE laptop_assets (
    id BIGINT PRIMARY KEY,
    serial_number VARCHAR(80) NOT NULL,
    CONSTRAINT fk_laptop_asset
        FOREIGN KEY (id) REFERENCES assets(id),
    CONSTRAINT uk_laptop_serial UNIQUE (serial_number)
);
~~~

Each child table uses `id` as both primary key and foreign key to `assets.id`. Diagram:

~~~text
                          assets
               +--------------------------+
               | id PK                    |
               | asset_code UNIQUE NOT NULL|
               | display_name NOT NULL    |
               +--------------------------+
                         ^        ^
                         |        |
                  PK/FK id        PK/FK id
                         |        |
             book_assets          laptop_assets
        +------------------+  +---------------------+
        | id PK, FK        |  | id PK, FK           |
        | isbn NOT NULL    |  | serial_number       |
        |      UNIQUE      |  |     NOT NULL UNIQUE |
        +------------------+  +---------------------+
~~~

A `BookAsset` object with ID 10 has one row `assets.id = 10` and one row `book_assets.id = 10`. The `assetCode` value is not duplicated into `book_assets` because it is managed in the root table.

### 5.3. Child Tables Can Enforce Separate NOT NULL Constraints

Unlike `SINGLE_TABLE`, `book_assets.isbn` never needs to accommodate laptop rows: `book_assets` **contains no laptop rows**. Therefore:

~~~sql
isbn VARCHAR(17) NOT NULL UNIQUE
~~~

applies cleanly to every row in `book_assets`. Similarly, `laptop_assets.serial_number` can be `NOT NULL` directly.

This makes `JOINED` well suited when each subtype has many required specific fields, especially when you want clear DB-enforced constraints without building a large discriminator-based `CHECK`.

### 5.4. Shared Constraints Reside on the Parent Table

`UNIQUE(asset_code)` placed on `assets` covers both books and laptops, since every entity in the hierarchy is represented by a row in the parent table. Likewise, `display_name NOT NULL` applies universally.

This differs from `TABLE_PER_CLASS`: shared attributes are not duplicated, making hierarchy-wide uniqueness natural.

### 5.5. What Does Child-to-Parent FK Guarantee, and What Does It Not Guarantee?

The constraint:

~~~sql
FOREIGN KEY (id) REFERENCES assets(id)
~~~

guarantees no `book_assets` row can point to a nonexistent `assets.id`. However, **by that constraint alone**, the DB does not necessarily guarantee:

- Every `assets` row has exactly one row in a subtype table.
- A row `assets.id = 10` does not simultaneously appear in both `book_assets` and `laptop_assets`.
- When a discriminator is also present on the parent table, the discriminator value always matches the subtype table holding the row.

Hibernate relies on inheritance mappings and ORM operations to keep normal models consistent. Yet another SQL script could create a parent row missing a child row, or create data failing to represent a single valid subtype, unless the schema adds extra constraints.

If strict enforcement even under direct DB writes is required, evaluate triggers, advanced constraints, or an alternative schema architecture for your DBMS. These are cross-table invariants, not expressible with single-column `NOT NULL`.

### 5.6. Persisting and Deleting in JOINED

Persisting a `BookAsset` typically writes two rows with the same ID:

~~~text
1. Hibernate fetches id from sequence / generator.
2. INSERT INTO assets (id, asset_code, display_name) ...
3. INSERT INTO book_assets (id, isbn) ...
4. Commit transaction.
~~~

Since the child table FKs to the parent table, write order must respect the constraint. If both operations share a transaction and inserting into the book table fails, the transaction rolls back, preventing half-written entities when properly managed.

When deleting an entity, the ORM may need to delete from the child table before the parent table to satisfy FKs. Database `ON DELETE CASCADE` and JPA cascades are two distinct options; do not assume every FK in JOINED has `ON DELETE CASCADE` unless specified in mapping/DDL.

### 5.7. Changing Entity Type Is Not Just Changing a Value

With `SINGLE_TABLE`, subtype is represented by a discriminator and specific columns. With `JOINED`, subtype is also represented by **row presence in a child table**. If business rules want to “turn a BookAsset into a LaptopAsset,” that represents changing the entity type in the Java model and altering the related row structures.

JPA is not designed for a managed entity to change its runtime class via a simple setter. Typically you must define entity creation/deletion rules, data migration, and referencing FKs; in some domains, changing a classification attribute is more appropriate than true entity inheritance.

## 6. TABLE_PER_CLASS: Each Concrete Subtype Is an Independent Table

With `TABLE_PER_CLASS`, columns inherited from `Asset` are duplicated into **each concrete subclass table**. There is no shared parent table holding a row for every entity in the hierarchy.

### 6.1. Mapping

Keep the root as an `@Entity` with ID and shared attributes, switching to:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Asset {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "asset_seq")
    @SequenceGenerator(
        name = "asset_seq",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, length = 40)
    private String assetCode;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    protected Asset() {}

    protected Asset(String code, String name) {
        this.assetCode = code;
        this.displayName = name;
    }
}
~~~

Subtypes:

~~~java
@Entity
@Table(name = "book_assets")
public class BookAsset extends Asset {

    @Column(name = "isbn", nullable = false, unique = true, length = 17)
    private String isbn;

    protected BookAsset() {}

    public BookAsset(String code, String name, String isbn) {
        super(code, name);
        this.isbn = isbn;
    }
}
~~~

~~~java
@Entity
@Table(name = "laptop_assets")
public class LaptopAsset extends Asset {

    @Column(name = "serial_number", nullable = false, unique = true, length = 80)
    private String serialNumber;

    protected LaptopAsset() {}

    public LaptopAsset(String code, String name, String serialNumber) {
        super(code, name);
        this.serialNumber = serialNumber;
    }
}
~~~

In `TABLE_PER_CLASS`, Hibernate typically requires a **hierarchy-shared** ID allocation mechanism, such as a shared sequence. `GenerationType.IDENTITY`, which relies on per-table auto-generation, is unsuitable and unsupported by Hibernate for standard union-subclass strategies. This is a key point to check when migrating from `SINGLE_TABLE` or `JOINED`.

### 6.2. Illustrative DDL

~~~sql
CREATE SEQUENCE asset_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE book_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    isbn VARCHAR(17) NOT NULL UNIQUE
);

CREATE TABLE laptop_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(150) NOT NULL,
    serial_number VARCHAR(80) NOT NULL UNIQUE
);
~~~

Diagram:

~~~text
              book_assets                laptop_assets
         +-------------------+      +-----------------------+
         | id PK             |      | id PK                 |
         | asset_code UNIQUE |      | asset_code UNIQUE     |
         | display_name      |      | display_name          |
         | isbn NOT NULL     |      | serial_number NOT NULL|
         +-------------------+      +-----------------------+

              No shared assets table
~~~

Book data resides only in `book_assets`; laptop data resides only in `laptop_assets`. Hence each subtype's specific columns can be `NOT NULL` directly, similar to `JOINED`.

### 6.3. UNIQUE on Shared Attributes Becomes a Cross-Table Problem

If both tables have:

~~~sql
UNIQUE (asset_code)
~~~

then the database guarantees:

- No two books share an `asset_code`.
- No two laptops share an `asset_code`.

However, it **does not guarantee** a book and a laptop cannot share the same code:

~~~text
book_assets.asset_code   = "A-001"
laptop_assets.asset_code = "A-001"

Both individual tables can still satisfy UNIQUE.
~~~

If the requirement is **hierarchy-wide uniqueness**, local per-table UNIQUE constraints are insufficient. Structural solutions include:

- Switching to `SINGLE_TABLE` or `JOINED` to have a table holding the shared key.
- Creating an asset code registry table with `UNIQUE(asset_code)` and managing consistent references to each subtype.
- Using an appropriate DB mechanism to enforce cross-table uniqueness while handling concurrency properly.

**Do not rely solely on “SELECT to check whether the code exists, then INSERT.”** Two concurrent transactions can both pass the check and insert duplicate codes across the two tables without a global constraint.

### 6.4. Primary Keys in TABLE_PER_CLASS

Each concrete table has its own PK, yet when Hibernate queries or manages entities via parent type `Asset`, IDs must follow a consistent strategy. A shared sequence prevents subtypes from accidentally receiving identical IDs simply because each table auto-increments from 1.

Example:

~~~text
book_assets.id   = 1001
laptop_assets.id = 1002
book_assets.id   = 1003
~~~

If each table uses independent identity and both have `id = 1`, interpreting polymorphic identity across the entity hierarchy becomes incompatible with Hibernate's expectations for `TABLE_PER_CLASS`.

### 6.5. FKs to an Abstract Parent Class Become Difficult

Suppose a `maintenance_records` table needs to reference **any asset**, book or laptop:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "asset_id")
private Asset asset;
~~~

With `SINGLE_TABLE`, there is an `assets` table for the FK to point to. With `JOINED`, there is also a shared `assets` table. With `TABLE_PER_CLASS`, however, **there is no shared root table containing all IDs**. Standard SQL FKs cannot write:

~~~sql
-- Not valid foreign key syntax:
FOREIGN KEY (asset_id)
REFERENCES (book_assets OR laptop_assets)(id);
~~~

Hibernate may interpret polymorphic associations using specialized mechanisms or alternative mappings depending on context, but databases have no standard FK pointing directly to the “union of multiple tables.” If referential integrity to all subtypes is a key requirement, `TABLE_PER_CLASS` may be unsuitable for that schema.

The clean fix is usually a shared key table (`JOINED` or `SINGLE_TABLE`), or redesigning the relationships and reference rules. Avoid leaving an unconstrained `asset_id` without an FK and assuming JPA will protect data even when external SQL writes occur.

### 6.6. Polymorphic Queries

A query:

~~~java
List<Asset> assets = em.createQuery(
    "select a from Asset a", Asset.class
).getResultList();
~~~

under `TABLE_PER_CLASS` is typically implemented with a `UNION`/`UNION ALL` across concrete tables, depending on version, dialect, and query type. This impacts query plans, indexes, and predicate pushdown/pagination.

This is another consequence of lacking a shared parent table. Even though subtypes conveniently enforce their own required fields, hierarchy-wide queries and shared referential constraints are typically more complex.

## 7. @MappedSuperclass: Inheriting Mapping Without Creating an Entity Hierarchy

`@MappedSuperclass` may look like `TABLE_PER_CLASS` because fields are inherited into multiple tables, yet its semantics are **different**.

Example:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.SequenceGenerator;

@MappedSuperclass
public abstract class IdentifiedAsset {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "asset_seq")
    @SequenceGenerator(
        name = "asset_seq",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, length = 40)
    private String assetCode;

    protected IdentifiedAsset() {}

    protected IdentifiedAsset(String assetCode) {
        this.assetCode = assetCode;
    }
}
~~~

Independent entities inheriting the mapping:

~~~java
@Entity
@Table(name = "book_assets")
public class BookAsset extends IdentifiedAsset {
    @Column(name = "isbn", nullable = false, unique = true)
    private String isbn;

    protected BookAsset() {}
}
~~~

~~~java
@Entity
@Table(name = "laptop_assets")
public class LaptopAsset extends IdentifiedAsset {
    @Column(name = "serial_number", nullable = false, unique = true)
    private String serialNumber;

    protected LaptopAsset() {}
}
~~~

Both tables have their own PK and `asset_code`. However:

- `IdentifiedAsset` **is not an entity**, so you cannot query `select a from IdentifiedAsset a` in the standard entity-inheritance sense.
- There is no shared entity root usable directly with `EntityManager.find(IdentifiedAsset.class, id)`.
- A standard `@ManyToOne` cannot point to an `IdentifiedAsset` entity because that class is not a managed entity.
- `UNIQUE(asset_code)` on child tables has per-table scope only unless a shared structure is created.
- Mappings like `@Column`/`@Id` are inherited for reuse, without creating a parent table or polymorphic SQL hierarchy like `@Inheritance(TABLE_PER_CLASS)`.

Therefore, **`@MappedSuperclass` is suited to reusing mappings**, while `@Inheritance` is suited to polymorphic entity modeling. Do not pick `@MappedSuperclass` merely to dodge managing PKs and FKs of a true hierarchy.

### Can Inherited Mappings Be Overridden?

An entity inheriting from a mapped superclass may need to rename a column. Jakarta Persistence supports `@AttributeOverride` for basic attributes:

~~~java
@Entity
@Table(name = "book_assets")
@AttributeOverride(
    name = "assetCode",
    column = @Column(
        name = "book_code",
        nullable = false,
        length = 40
    )
)
public class BookAsset extends IdentifiedAsset {
    // ...
}
~~~

In this situation, `name = "assetCode"` is the Java attribute name on the mapped superclass, while `@Column(name = "book_code")` is the SQL column name. Overriding a mapping **does not create a global unique constraint**; define constraints according to your requirements and schema.

Do not apply overrides mechanically across different entity inheritance strategies: shared attributes on a root entity have different mapping scope than attributes inherited from `@MappedSuperclass`.

## 8. Summary of Primary Keys and Identifier Generation

| Option | Physical PK | How Proper Identity Is Maintained |
|---|---|---|
| `SINGLE_TABLE` | One PK on `assets` | Hierarchy generator allocates IDs for the shared table |
| `JOINED` | PK on `assets`; child table PK is also FK | Root determines ID; child tables use that exact ID |
| `TABLE_PER_CLASS` | PK on each concrete table | Needs a hierarchy-wide generator, typically a shared sequence |
| `@MappedSuperclass` | Independent PK on each child entity table | Inherits ID declaration, with no shared identity/polymorphic root |

### 8.1. Do Not Redeclare an Independent ID in a Subclass

When an `@Entity` root already has:

~~~java
@Id
private Long id;
~~~

do not add an independent `@Id private Long bookId;` inside `BookAsset` expecting Hibernate to treat it as a separate child-table key. An entity hierarchy has a unified identity contract; ID mappings per strategy must be defined consistently at the root or in JPA-permitted forms.

With `JOINED`, `@PrimaryKeyJoinColumn` does not create a new domain ID; it specifies the child-table column used to join to the parent PK.

### 8.2. Checking ID Generators When Switching Strategies

If an application initially used `GenerationType.IDENTITY` in a `SINGLE_TABLE` table, switching to `TABLE_PER_CLASS` may force switching to a sequence or compatible generator. Changing generators requires attention to:

- Already-allocated ID ranges and collision risk with existing data.
- Sequence start value and allocation size.
- Concurrent ID allocation across multiple application nodes.
- Related data in other tables referencing old IDs.
- How Hibernate caches or pre-allocates IDs before insert.

Never migrate simply by editing `@Inheritance` and leaving old tables, FKs, and generators untouched.

### 8.3. What About Composite Keys?

Hierarchies with composite identifiers must follow JPA rules for `@EmbeddedId` or `@IdClass`. `JOINED` must join the corresponding key columns between child and parent tables; `TABLE_PER_CLASS` must still maintain polymorphic identity compatible with the provider. You cannot arbitrarily give each subtype an incompatible primary key structure and expect Hibernate to query them as a unified hierarchy.

If business rules force each subtype to have completely different identifiers, reconsider whether Java inheritance should really be **entity inheritance** rather than composition or independent entities.

## 9. Unique Constraints: “Unique” Within What Scope?

A `unique = true` annotation looks simple, yet **a constraint's scope is the physical table holding the column**. To design inheritance accurately, explicitly state where uniqueness applies:

1. Across all assets in the hierarchy?
2. Only among books?
3. Only within a tenant?
4. Across a multi-column pair?
5. Across different subtypes, but only when in a specific state?

### 9.1. Uniqueness of Shared Attributes

For `Asset.assetCode`, the requirement is that a code cannot be duplicated between BookAsset and LaptopAsset.

- **`SINGLE_TABLE`:** `UNIQUE(assets.asset_code)` covers all rows.
- **`JOINED`:** `UNIQUE(assets.asset_code)` covers all assets via the parent table.
- **`TABLE_PER_CLASS`:** `UNIQUE(book_assets.asset_code)` and `UNIQUE(laptop_assets.asset_code)` do not prevent duplicates *across the two tables*.
- **`@MappedSuperclass`:** likewise has no shared constraint unless an extra registry table or cross-table structure is designed.

If a code only needs to be unique within **each tenant**, do not put a table-wide unique constraint when business rules allow two tenants to use the same code. For instance, with `tenant_id` as a shared attribute, `SINGLE_TABLE` or `JOINED` can declare a composite constraint:

~~~java
@Entity
@Table(
    name = "assets",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_assets_tenant_code",
        columnNames = {"tenant_id", "asset_code"}
    )
)
public abstract class Asset {
    // @Id, other inherited attributes ...

    @Column(name = "tenant_id", nullable = false)
    private Long tenantId;

    @Column(name = "asset_code", nullable = false, length = 40)
    private String assetCode;
}
~~~

Once composite uniqueness per tenant is chosen, **do not also add `unique = true` on `assetCode` alone** if that forbids the same code across two tenants. Column names in `columnNames` are mapped SQL column names, not Java field names `tenantId`/`assetCode`.

With `TABLE_PER_CLASS`, placing the same declaration on each concrete table still checks only within each individual table; it does not create a hierarchy-wide per-tenant uniqueness constraint.

### 9.2. Uniqueness of Subtype-Specific Attributes

`BookAsset.isbn` only needs to be unique among books:

- `SINGLE_TABLE`: can use unique on `isbn` if the DB's nullable semantics fit, or a partial unique index scoped to `asset_kind = 'BOOK'`.
- `JOINED`: `UNIQUE(book_assets.isbn)` is natural.
- `TABLE_PER_CLASS`: `UNIQUE(book_assets.isbn)` is natural.

If two separate subtypes both have a `registrationCode` attribute and business rules require codes not to collide **even across different subtypes**, promote that attribute to the shared level if it truly shares the same meaning and use a model with a shared enforcement point. You cannot expect two independent unique constraints on two tables to act as one cross-table unique constraint.

### 9.3. Uniqueness Does Not Replace Concurrency Control

Checking before creating an entity:

~~~java
boolean exists = em.createQuery(
        "select count(a) from Asset a where a.assetCode = :code",
        Long.class)
    .setParameter("code", requestedCode)
    .getSingleResult() > 0;

if (!exists) {
    em.persist(new BookAsset(requestedCode, "Java", "978..."));
}
~~~

is not enough to prevent race conditions: two transactions can both observe `exists = false`, then both insert. You need a DB unique constraint at the right scope and error handling when that constraint is violated.

With `TABLE_PER_CLASS`, a polymorphic query can look up codes across tables, yet still does not make the check atomic. If global uniqueness is a critical invariant, you need a DB structure capable of enforcing it.

## 10. Relationships to Parent and Child Classes: Where Do FKs Actually Point?

Beyond the entity's own keys, inheritance affects **other entities referencing the hierarchy**.

Suppose maintenance logs can relate to any asset type:

~~~java
@Entity
@Table(name = "maintenance_records")
public class MaintenanceRecord {

    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "asset_id", nullable = false)
    private Asset asset;

    protected MaintenanceRecord() {}
}
~~~

### 10.1. Polymorphic References to Asset

With `SINGLE_TABLE`:

~~~sql
FOREIGN KEY (asset_id) REFERENCES assets(id)
~~~

is an FK to the hierarchy's single table.

With `JOINED`, the FK can point to `assets(id)` on the parent table; this table holds a shared row for each asset, so the relationship does not need to know the subtype to check existence.

With `TABLE_PER_CLASS`, there is no shared `assets` table to point an FK to. A standard single-column FK cannot reference “the union of all subtype tables.” If the domain requires strict referential constraints to `Asset` in general, consider a different strategy or a dedicated identity/registry table.

### 10.2. References Restricted to BookAsset

A review solely for books:

~~~java
@Entity
@Table(name = "book_reviews")
public class BookReview {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "book_id", nullable = false)
    private BookAsset book;

    protected BookReview() {}
}
~~~

Depending on strategy:

- **`JOINED`:** an FK to `book_assets(id)` simultaneously guarantees the target actually has a book subtype row. This is a physical constraint advantage.
- **`TABLE_PER_CLASS`:** an FK to `book_assets(id)` also verifies the book subtype, because the book table exists independently.
- **`SINGLE_TABLE`:** `book_id` can typically FK directly only to `assets(id)`. That FK guarantees the ID exists, **not that `asset_kind = 'BOOK'`**.

Having a Java relationship typed as `BookAsset` lets Hibernate follow the right mapping, yet it does not turn a standard SQL FK pointing to the shared table into an “FK pointing only to rows with discriminator BOOK.” If other services write data and DB-level subtype protection is required, additional constraint mechanisms are needed, such as properly designed composite keys with a discriminator, triggers, or another schema layout.

### 10.3. When an Abstract Root Still Has Rows in the Parent Table

With `JOINED`, Java's `abstract class Asset` prevents calling `new Asset()`, but the database may still allow direct inserts into `assets` without inserting into `book_assets` or `laptop_assets`. An FK to `assets(id)` verifies only that the parent row exists.

Therefore, `abstract` in Java **does not replace** a constraint requiring a parent row to belong to exactly one subtype if the database must enforce that regardless of write path.

## 11. “Required” Encompasses Distinct Meanings

In inheritance, four levels of requirement are easily confused:

| Meaning | Example | Mechanism |
|---|---|---|
| Attribute must be supplied in constructor/business operation | BookAsset always needs an ISBN | Constructor, factory, domain service |
| Value must be valid when validation runs | ISBN non-null, not whitespace-only | Jakarta Bean Validation such as `@NotBlank` |
| Mapping describes a non-optional value | `@Basic(optional = false)`, `@Column(nullable = false)` | JPA/provider metadata |
| DB refuses to store violating rows | `NOT NULL`, `CHECK` | Actual DDL |

### 11.1. @Basic(optional = false) Is Not a Per-Subtype CHECK

JPA allows marking a basic attribute as non-optional:

~~~java
@Basic(optional = false)
@Column(name = "isbn")
private String isbn;
~~~

In a `SINGLE_TABLE` hierarchy, however, the `isbn` column is still shared with non-book rows. If the provider uses `optional = false` to generate or enforce column nullability, the outcome can conflict with the single-table strategy.

Therefore, for fields required on only one subtype, express the rule via constructors/validation, and use conditional `CHECK` constraints in the DB when physical invariants must be protected. `@Basic(optional = false)` or `@Column(nullable = false)` cannot express “NOT NULL only when the discriminator is BOOK.”

### 11.2. @NotBlank, @NotNull, and @Size

For string values:

~~~java
@NotBlank
@Size(max = 17)
private String isbn;
~~~

`@NotBlank` verifies non-null and non-whitespace when Bean Validation is invoked. `@Size(max = 17)` constrains length at the validation layer. Their scope differs from `@Column(length = 17)`, which is schema metadata.

For numeric types or object references, `@NotNull` and appropriate constraints can be used. Validation annotations require suitable dependencies/providers and validation flows; do not assume SQL operations outside the ORM pass through validation.

If integrating Hibernate Validator with Hibernate ORM and enabling features tying validation to schema generation, inspect `SINGLE_TABLE` schema output to prevent scoped-wrong `NOT NULL` DDL. For critical constraints, maintain intentional database migrations.

### 11.3. Do Not Rely on Java Primitives to Replace Constraints

A primitive `int warrantyMonths` cannot be null in Java, yet it can hold 0, and 0 may not be valid. When only one subtype has warranty months, `int` does not ensure the DB has `CHECK(warranty_months > 0)` or type conditions.

Example of a conditional CHECK in `SINGLE_TABLE`:

~~~sql
ALTER TABLE assets
ADD CONSTRAINT ck_laptop_warranty CHECK (
    asset_kind <> 'LAPTOP'
    OR (warranty_months IS NOT NULL AND warranty_months > 0)
);
~~~

This is an example where subtype logic involves not only NOT NULL but also a valid value domain. If non-laptop types must always have `warranty_months = NULL`, add the corresponding condition rather than assuming the CHECK above enforces that automatically.

### 11.4. Shared Parent Fields Can Be Required for All Subclasses

In `SINGLE_TABLE` and `JOINED`, `Asset.assetCode` lives in the shared table, so `NOT NULL` applies uniformly. With `TABLE_PER_CLASS`, each concrete table needs the corresponding constraint. In `@MappedSuperclass`, independent entities likewise need individual constraints per table.

If business rules change so only BookAsset must have `assetCode`, it is no longer a simple shared invariant. Consider moving the attribute to the subtype or designing a type-conditional representation; placement in the Java hierarchy directly impacts constraint application.

## 12. Discriminator and Valid Data in SINGLE_TABLE

`@DiscriminatorColumn` is commonly used to tell Hibernate which subtype each row belongs to:

~~~java
@DiscriminatorColumn(
    name = "asset_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 12
)
~~~

Subtypes:

~~~java
@DiscriminatorValue("BOOK")
public class BookAsset extends Asset { /* ... */ }

@DiscriminatorValue("LAPTOP")
public class LaptopAsset extends Asset { /* ... */ }
~~~

### 12.1. Why Is the Discriminator Part of Constraints?

In `SINGLE_TABLE`, a column like `isbn` is required only when `asset_kind = 'BOOK'`. Thus a discriminator-based CHECK must stay consistent with `@DiscriminatorValue` values in Java.

If `@DiscriminatorValue("BOOK")` is changed to `@DiscriminatorValue("BOOK_ITEM")` without migrating data and CHECKs, Hibernate may fail to recognize old rows or the database may reject new ones.

**The discriminator is simultaneously ORM metadata and part of the data contract** when schemas use it to guard per-subtype constraints.

### 12.2. Do Not Assume the Discriminator Alone Controls Data Validity

If the application lacks DB CHECKs or discriminator value limits, an SQL script could insert:

~~~text
asset_kind = BOOK
isbn       = NULL
serial_number = SN-123
~~~

Such a record violates the BookAsset model despite having an `asset_kind` column. Hibernate may fail on read or behave unexpectedly; a discriminator alone does not push all subclass constraints into the database.

Similarly, an unknown discriminator value can prevent the provider from resolving an entity subtype. If types evolve over time, migration plans and compatibility between application versions and the DB are essential.

### 12.3. Does JOINED Necessarily Need a Discriminator?

Not every `JOINED` mapping needs an explicit discriminator column. The provider can infer the subtype via joined tables, depending on mapping/implementation. If the application adds a discriminator on the root, it must keep the discriminator value consistent with subtype table rows; that becomes another invariant when SQL outside the ORM writes data.

With `TABLE_PER_CLASS`, each concrete table represents one subtype, so polymorphic queries typically rely on combining tables rather than discriminator conditions in one shared table.

## 13. The @Version Attribute and Concurrency-Related Keys

An entity hierarchy can use optimistic locking:

~~~java
@Version
@Column(name = "record_version", nullable = false)
private long version;
~~~

With `version` declared on the root:

- `SINGLE_TABLE`: the version column resides in the shared `assets` table.
- `JOINED`: the hierarchy's version typically resides in the root `assets` table where the shared identity row lives.
- `TABLE_PER_CLASS`: the mapping is inherited into each concrete table, so each table stores the version for its entities.

`@Version` detects concurrent update conflicts; it is **not** a foreign key, not a discriminator, and does not replace `UNIQUE(assetCode)` or per-subtype `CHECK`s.

If multiple transactions update the same entity concurrently, Hibernate can use version in the update predicate to detect stale data. However, cross-table uniqueness (`TABLE_PER_CLASS`) must still be protected separately; optimistic locking on one entity does not lock other subtype tables.

## 14. Switching Inheritance Strategies Is a Data Migration, Not Just an Annotation Edit

When switching strategies, you must migrate data, IDs, constraints, and FKs. For example, a system using `SINGLE_TABLE` wants to switch to `JOINED` because multiple specific fields need `NOT NULL`.

### 14.1. From SINGLE_TABLE to JOINED

Initial data:

~~~text
assets(id, asset_kind, asset_code, display_name, isbn, serial_number)
~~~

Target post-migration data:

~~~text
assets(id, asset_code, display_name)
book_assets(id, isbn)
laptop_assets(id, serial_number)
~~~

Typical data migration design steps:

1. Inventory `id` keys and all tables referencing `assets(id)`.
2. Create child tables with PK/FK using the root table's IDs.
3. Copy ISBNs of BOOK rows into `book_assets` keeping the same IDs.
4. Copy serial numbers of LAPTOP rows into `laptop_assets` keeping the same IDs.
5. Clean up rows with invalid discriminators/fields before applying `NOT NULL` and unique constraints.
6. Ensure read and write paths remain structurally compatible while deploying the new application version.
7. Only after data and application compatibility are verified, drop subtype columns from the root table as planned.

If copying fails to preserve IDs, existing FKs pointing to assets can break. Perform data transitions within appropriate transactions/migrations, accounting for locking, maintenance windows, and rollback capability.

### 14.2. From JOINED to SINGLE_TABLE

You must join data from the root table to subtype tables and place specific columns into the shared table. Columns applying to only one subtype must be **nullable at the physical column level**, and discriminator-based `CHECK`s can be added to preserve subtype constraints.

Cases to handle:

- Parent rows missing a subtype row.
- One parent row appearing in multiple subtype tables.
- Missing required values.
- Type codes mismatched with subtypes.
- Colliding column names across subclasses with different meanings.
- External tables holding FKs to a child table; merging into a shared table can lose the ability to FK exclusively to one subtype.

### 14.3. From Either Parent-Table Strategy to TABLE_PER_CLASS

Shared columns must be replicated into each table, data moved, and specifically redesigned:

- Shared ID generator and ID collision risks across subtypes.
- Hierarchy-wide unique constraints, such as `assetCode`.
- Other tables with FKs pointing to `assets(id)`.
- Direct reporting/SQL queries relying on the parent table.
- Data synchronization integrations and auditing systems.

Evidently, `TABLE_PER_CLASS` simplifies mandatory subtype attributes at the cost of complicating **hierarchy-level identity and referential integrity**. Therefore, base strategy selection on long-term data invariants, not just the number of null columns visible in the DB.

## 15. How to Choose a Strategy from Constraint Requirements

To choose, start from **data invariants** and query patterns, rather than picking a strategy solely because Java code has `extends`.

### 15.1. When Is SINGLE_TABLE Suitable?

`SINGLE_TABLE` is often beneficial when:

- Frequent polymorphic queries target all of `Asset`.
- FKs from other tables must point to any asset.
- Many shared attributes require `NOT NULL` or `UNIQUE` across the whole hierarchy.
- The number of subtype-specific attributes is moderate.
- The team can manage validation and conditional `CHECK`s for mandatory subtype attributes.

For example, a system with millions of assets frequently searched by `assetCode` regardless of type: a single shared table with a unique index on `asset_code` expresses the rule simply.

The major drawback directly relevant to this lesson is **inability to place table-wide NOT NULL on an attribute belonging to only one subtype** when other subtypes need null. Enforcing that rule in the DB requires conditional CHECKs or an equivalent mechanism.

### 15.2. When Is JOINED Suitable?

`JOINED` is often suitable when:

- Subtype-specific attributes are numerous and carry clear mandatory constraints.
- Shared FKs and unique constraints on `Asset` are still needed.
- You want a schema normalizing shared and specific parts via PK/FK.
- Extra joins when loading full entities or querying polymorphically are acceptable.

For instance, `BookAsset.isbn` is `NOT NULL UNIQUE` in `book_assets` and `LaptopAsset.serialNumber` is in `laptop_assets`, while `assetCode` remains unique in `assets`.

A consideration is that child-to-parent DB FKs **do not automatically prove every parent row has exactly one subtype row**, especially when SQL writes occur outside the ORM. If this is a critical invariant, design additional integrity safeguards.

### 15.3. When Is TABLE_PER_CLASS Suitable?

`TABLE_PER_CLASS` makes more sense when:

- Subtypes are relatively independent in data.
- Queries predominantly target one specific subtype.
- Columns and constraints of each subtype need complete separation.
- There is little reliance on hierarchy-wide FKs and uniqueness.
- A compatible ID generator for the entire hierarchy can be used.

For instance, reports query only books or only laptops, and business codes are allowed to overlap between the two groups. Each table can then enforce its own constraints conveniently.

Conversely, if `maintenance_records.asset_id` must reference any asset via a standard FK, or `assetCode` must be globally unique across the hierarchy, `TABLE_PER_CLASS` complicates the design substantially.

### 15.4. When Should MappedSuperclass Be Used?

If the goal is solely reusing mappings like ID, `createdAt`, and `updatedAt`, while child entities do not require polymorphic queries and do not represent one unified entity set, `@MappedSuperclass` is usually simpler than entity inheritance.

However, do not confuse sharing Java code with sharing a database key or constraint: **MappedSuperclass creates no parent table to enforce shared constraints**.

### 15.5. Quick Decision Matrix

| Strongest Requirement | Option Usually Easiest to Express |
|---|---|
| Global uniqueness of a shared attribute | `SINGLE_TABLE` or `JOINED` |
| FKs from other tables to all subtypes | `SINGLE_TABLE` or `JOINED` |
| Each subtype has many `NOT NULL` specific fields | `JOINED` or `TABLE_PER_CLASS` |
| Frequent polymorphic reads with few joins | `SINGLE_TABLE` |
| Independent subtypes and per-type queries | Consider `TABLE_PER_CLASS` |
| Reuse metadata without needing entity polymorphism | `@MappedSuperclass` |
| Existing DB tables have fixed structure | Choose mappings matching schema and migrations, not theory alone |
| Multiple SQL write paths outside ORM | Prefer directly expressible, monitorable DB constraints |

No strategy is universally superior. Decisions must balance **constraint enforcement**, **polymorphic navigation/querying**, **performance**, and **migration cost**.

## 16. Practical Errors When Implementing Inheritance

| Symptom | Possible Cause | What to Check |
|---|---|---|
| Inserting Laptop reports `isbn` cannot be null | Table-wide `NOT NULL` placed in `SINGLE_TABLE` | Physical nullability and conditional CHECK |
| Two assets share the same code despite unique annotation | Using `TABLE_PER_CLASS`/mapped superclass, per-table unique only | Where global uniqueness is needed and shared DB structures |
| Adding BookAsset causes duplicate primary key error | Unsuitable ID generator, especially with `TABLE_PER_CLASS` | Shared sequence, ID ranges, and generation strategy |
| Child row exists while parent row is missing | Missing child→parent FK or data edited outside ORM | `JOINED` FK constraint |
| Parent row exists without identifiable subtype | Missing subclass row or inconsistent discriminator | JOINED/discriminator schema, historical data |
| Hibernate fails to read entity with unfamiliar discriminator | `asset_kind` data does not match current mapping | Discriminator values and migrations |
| `@NotBlank` works in service yet direct SQL inserts null | Java validation does not run on non-ORM SQL | Actual DB CHECK/NOT NULL constraints |
| FK to BookAsset still manages to reference LaptopAsset | `SINGLE_TABLE` FK to shared table does not guard discriminator | Subtype constraints or schema change |
| `@Column(unique=true)` creates no constraint after deployment | Production schema managed by migrations; ORM does not alter DDL | Migrations and actual schema |
| Changing `@Inheritance` breaks queries or reports | DB still holds old strategy's structure | Table transition plan, SQL, FKs |
| `Asset` query slows down after splitting tables | `JOINED` adds joins or `TABLE_PER_CLASS` requires union | Polymorphic queries, indexes, and execution plans |
| Deleting subclass throws FK error | `JOINED` has child-to-parent constraints, delete order, or dependent data | Transactions, cascades, DDL constraints |
| Same ID appears across multiple subtypes | Independent ID generators or non-ORM data imports | Hierarchy identity rules, `TABLE_PER_CLASS` |
| CHECK rejects new subtype | Migration has not added the new discriminator value | CHECK condition and rollout version |
| Subclass-required attribute contains null | Only annotation/validation present, lacking suitable DB rule | Migrations, validation, CHECK, or NOT NULL per strategy |

### 16.1. Do Not Fix NOT NULL Errors by Removing All Constraints

Suppose you deployed `SINGLE_TABLE` and hit an error inserting a laptop due to `isbn NOT NULL`. Simply making `isbn` nullable lets laptops save, yet also lets the database accept **books missing ISBNs** if no other measure is added.

Define two layers:

1. Nullable column to accommodate rows of other subtypes.
2. Discriminator-conditional `CHECK` constraint requiring ISBN specifically for BOOK.

In environments written exclusively by the application, you can start with per-subtype validation, though strict integrity requirements still demand corresponding DB constraints.

### 16.2. You Cannot “Fix Hierarchy-Wide UNIQUE” with Two Separate Unique Indexes

For two tables in `TABLE_PER_CLASS`, adding unique indexes on `book_assets.asset_code` and `laptop_assets.asset_code` still does not prevent duplicate values across tables. Solving this requires **changing the scope of data visible to the constraint**, such as using a shared registry table; no `unique = true` annotation creates cross-table uniqueness out of two separate tables.

### 16.3. Do Not Treat Hibernate-Generated Schemas as a Migration Replacement

Hibernate can help create or validate schemas in development. Yet changes such as:

- Adding a subtype table in `JOINED`.
- Moving attributes to another table.
- Adding partial unique indexes.
- Adding conditional `CHECK`s.
- Backfilling new required columns.
- Changing ID generators or fixing FKs.

all require dedicated migrations. Merely changing annotations and hoping Hibernate transforms legacy data is not a reliable deployment strategy.

## 17. Practice Scenarios

### Scenario 1 — BOOK Requires ISBN, LAPTOP Has No ISBN

Entities use `SINGLE_TABLE` and `BookAsset.isbn` is declared:

~~~java
@Column(nullable = false)
private String isbn;
~~~

**Question:** Why is there risk when Hibernate generates DDL?

**Guidance:** The `isbn` column resides in a shared table where laptop rows need null. If DDL applies table-wide `NOT NULL`, laptops cannot be inserted. Keep the column nullable and enforce the condition when `asset_kind = 'BOOK'` via validation and an appropriate DB CHECK.

### Scenario 2 — System-Wide Unique Code Needed

Both `book_assets` and `laptop_assets` in `TABLE_PER_CLASS` have `UNIQUE(asset_code)`. Book `A-001` already exists; can laptop `A-001` be inserted?

**Guidance:** The database can allow it, because the unique constraints reside on two separate tables. If forbidden by business rules, create a shared uniqueness enforcement point or choose a strategy with a shared table.

### Scenario 3 — Primary Key in JOINED

Entity `Asset` has `@Id Long id`. `BookAsset` is stored in `book_assets`, whose `id` column is both PK and FK to `assets.id`.

**Question:** Should a new `@Id bookId` be declared on `BookAsset`?

**Guidance:** No. The subclass inherits the root's identity. `@PrimaryKeyJoinColumn` specifies how the child table joins to the parent table; it is not a new domain ID.

### Scenario 4 — Book-Only FK

A `book_reviews` table must reference strictly `BookAsset`, never LaptopAsset. Compare FK protection between `SINGLE_TABLE` and `JOINED`.

**Guidance:** With `JOINED`, an FK to `book_assets(id)` verifies that the book subtype exists. With `SINGLE_TABLE`, an FK to `assets(id)` only verifies an asset exists; extra mechanisms are needed to enforce the BOOK discriminator if DB-level protection is required.

### Scenario 5 — Abstract Root Yet External SQL Writes Directly

A project uses `JOINED`; a script inserts a new row into `assets` without inserting into `book_assets` or `laptop_assets`.

**Question:** Does the child-to-parent FK automatically block subtype-orphaned parent rows?

**Guidance:** No. An FK ensures a child has a parent, not that a parent must have a child. Java `abstract` does not prevent SQL scripts from inserting parent-table rows either. Consider data controls for external writes if this invariant matters.

### Scenario 6 — Can MappedSuperclass Run Polymorphic Queries?

~~~java
@MappedSuperclass
abstract class BaseRecord {
    @Id
    Long id;
}

@Entity
class BookRecord extends BaseRecord {}

@Entity
class LaptopRecord extends BaseRecord {}
~~~

**Question:** Is `select r from BaseRecord r` suitable as a polymorphic root entity query?

**Guidance:** Not under standard mapping, because `BaseRecord` is not an entity. For polymorphic queries via a managed root, design proper entity inheritance or query each entity independently.

### Scenario 7 — Choosing a Strategy

A system has 8 subtypes, each with 20 specific attributes that must be `NOT NULL`. It still needs a shared unique `assetCode` and a `maintenance_records` table FK referencing all assets.

**Suggestion:** `JOINED` is usually a strong candidate: specific fields are `NOT NULL` in subtype tables, while shared keys and FKs reside at the root. Accept join costs, guard against parent rows lacking subtypes, and monitor frequent queries.

### Scenario 8 — Validation Does Not Replace Schema

An application uses `@NotBlank` on `BookAsset.isbn` and services forbid saving blank books. An ETL job inserts a `BOOK` row directly with `isbn = NULL`.

**Question:** Will validation annotations stop this?

**Guidance:** No. ETL bypasses the application's Bean Validation. Use appropriate DB CHECK/constraints if every write source must obey the rule.

### Scenario 9 — Changing Strategy in Production

An application wants to migrate from `SINGLE_TABLE` to `JOINED` to reduce null columns. Is changing `@Inheritance` and adding `@Table` on subclasses enough?

**Guidance:** No. You must create child tables, migrate values while preserving IDs and related FKs, resolve constraint-violating rows, coordinate rollouts, update queries/external SQL, and drop old columns only once data is compatible.

## 18. Conclusion and Takeaways

The differences among inheritance strategies go beyond **table count**:

- **`SINGLE_TABLE`:** one PK and one place for shared unique constraints. Attributes mandatory only on a subtype need **conditional** validation/constraints, because the physical column is shared with rows of other subtypes.
- **`JOINED`:** child tables use their PK simultaneously as an FK to the parent table. Specific fields can be `NOT NULL` directly, while shared unique/FK constraints sit on the parent table. However, child-to-parent FKs alone do not protect every cross-table invariant.
- **`TABLE_PER_CLASS`:** each concrete subtype has its own table, PK, and constraints. Mandatory subtype fields are easy to express, yet **global uniqueness** and polymorphic FKs are harder due to lacking a shared table. Choose an ID generator compatible with the hierarchy.
- **`@MappedSuperclass`:** reuses metadata for independent entities; creates no entity root, shared table, or hierarchy-wide constraints.

To evaluate a Hibernate hierarchy, determine in turn **where the primary key lives**, **who can reference the root/subtypes via FK**, **which rows UNIQUE covers**, **whether NOT NULL applies to all rows or one type**, and **how data is protected under non-ORM writes**. These questions directly dictate inheritance strategy and migration design.

### Further Reading

- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — specifications for `@Inheritance`, `@MappedSuperclass`, `@DiscriminatorColumn`, `@PrimaryKeyJoinColumn`, and key mappings.
- [Hibernate ORM Documentation](https://docs.hibernate.org/orm/) — choose the User Guide for your exact version to look up `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` mappings.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html) — entity inheritance, identifier, and schema examples.
- [Jakarta Bean Validation Specification](https://jakarta.ee/specifications/bean-validation/) — `@NotNull`, `@NotBlank`, and `@Size` constraints.
- [PostgreSQL Constraints](https://www.postgresql.org/docs/current/ddl-constraints.html) — `CHECK`, `UNIQUE`, `PRIMARY KEY`, `FOREIGN KEY`, and schema design notes.

> Code and DDL in this lesson represent modern JPA/Hibernate models. Exact SQL generation depends on Hibernate version, JDBC driver, dialect, and schema migrations. When deploying to a database other than PostgreSQL, adapt constraint, sequence, and index syntax to that DBMS's capabilities.
