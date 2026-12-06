# Evaluating Column Constraints, Join Counts, and Query Costs in JPA Inheritance

## 1. Why does the inheritance strategy affect the database?

Inheritance is a familiar Java mechanism: subclasses reuse state and behavior from a superclass. In Jakarta Persistence (JPA), if **both the superclass and subclasses are entities in a hierarchy**, you must decide how to represent that hierarchy with **relational tables**. This decision directly affects three things:

1. **Column constraints:** where can NOT NULL, UNIQUE, FOREIGN KEY, and CHECK be declared for an attribute required by only one child entity type?
2. **Join counts:** how many JOINs are needed to read complete data for a child entity or a *polymorphic query*, and is UNION required?
3. **Query costs:** how many tables, rows, indexes, and bytes must the RDBMS read; how are INSERT/UPDATE, pagination, and queries across other relationships affected?

This is not just picking an annotation and letting the ORM generate the schema. Two applications with identical Java classes yet different inheritance strategies can generate very different SQL.

JPA provides three main entity inheritance strategies:

- **SINGLE_TABLE:** the entire entity hierarchy resides in one table.
- **JOINED:** the superclass and each subclass have separate tables, linked by the same primary key.
- **TABLE_PER_CLASS:** each concrete entity class has its own table containing inherited attributes too.

In addition, **@MappedSuperclass** helps reuse mappings on the superclass yet **does not create an entity hierarchy queryable polymorphically from the superclass**. This is an important option when the problem does not require polymorphism at the persistence layer.

> No strategy is always best. **SINGLE_TABLE** usually has the fewest JOINs yet makes per-subtype NOT NULL hard to enforce; **JOINED** normalizes data and makes column constraints clearer yet usually needs JOINs; **TABLE_PER_CLASS** avoids parent–child JOINs when reading one subtype yet polymorphic queries may need UNION and hierarchy-wide uniqueness is hard to guarantee.

## 2. One domain for consistent comparison

Suppose an asset management application, with an abstract superclass **Asset** and two child types:

~~~text
                 Asset
      id, assetCode, displayName
                 / \
                /   \
           Laptop   Vehicle
       serialNumber    vin
       ramGb           seatCount
~~~

Business requirements:

- Every Asset has an **id** and an **assetCode** unique across the entire system.
- **displayName** is required for all assets.
- Laptop requires **serialNumber** and a positive **ramGb**.
- Vehicle requires **vin** and a positive **seatCount**.
- Need queries for **all assets**, **Laptops only**, and **details of one Vehicle**.
- External tables may want to reference **an Asset regardless of subtype**.

These requirements highlight clear trade-offs between type-specific constraints and polymorphic queries.

### 2.1. SINGLE_TABLE mapping as a baseline

Example using Jakarta Persistence and numeric keys assigned by a sequence in PostgreSQL:

~~~java
package com.example.assets;

import jakarta.persistence.*;

@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "asset_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 20
)
public abstract class Asset {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "asset_id_generator"
    )
    @SequenceGenerator(
        name = "asset_id_generator",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, unique = true, length = 40)
    private String assetCode;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Version
    private long version;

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

Two subtypes:

~~~java
package com.example.assets;

import jakarta.persistence.*;

@Entity
@DiscriminatorValue("LAPTOP")
public class Laptop extends Asset {

    @Column(name = "serial_number", length = 80)
    private String serialNumber;

    @Column(name = "ram_gb")
    private Integer ramGb;

    protected Laptop() {}

    public Laptop(
        String assetCode,
        String displayName,
        String serialNumber,
        Integer ramGb
    ) {
        super(assetCode, displayName);
        this.serialNumber = serialNumber;
        this.ramGb = ramGb;
    }

    public String getSerialNumber() { return serialNumber; }
    public Integer getRamGb() { return ramGb; }
}
~~~

~~~java
package com.example.assets;

import jakarta.persistence.*;

@Entity
@DiscriminatorValue("VEHICLE")
public class Vehicle extends Asset {

    @Column(name = "vin", length = 32)
    private String vin;

    @Column(name = "seat_count")
    private Integer seatCount;

    protected Vehicle() {}

    public Vehicle(
        String assetCode,
        String displayName,
        String vin,
        Integer seatCount
    ) {
        super(assetCode, displayName);
        this.vin = vin;
        this.seatCount = seatCount;
    }

    public String getVin() { return vin; }
    public Integer getSeatCount() { return seatCount; }
}
~~~

This is **an example model**, not a requirement for every system to use sequences. If a DB does not support native sequences, choose a generator suitable for your provider and schema. When switching to JOINED or TABLE_PER_CLASS in later sections, the examples are **alternative mapping options**—do not apply multiple strategy annotations simultaneously to the same entity system.

## 3. SINGLE_TABLE: one table, fewer JOINs, yet subtype columns usually nullable

With **@Inheritance(strategy = InheritanceType.SINGLE_TABLE)**, fields of Asset, Laptop, and Vehicle are laid out in **the same `assets` table**. The **asset_type** discriminator column identifies which subclass a row belongs to.

Illustrative PostgreSQL schema:

~~~sql
CREATE SEQUENCE asset_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_type VARCHAR(20) NOT NULL,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    version BIGINT NOT NULL,
    serial_number VARCHAR(80),
    ram_gb INTEGER,
    vin VARCHAR(32),
    seat_count INTEGER
);
~~~

Sample rows:

| id | asset_type | asset_code | serial_number | ram_gb | vin | seat_count |
|---:|---|---|---|---:|---|---:|
| 1 | LAPTOP | LT-001 | SN-100 | 16 | NULL | NULL |
| 2 | VEHICLE | VH-001 | NULL | NULL | VIN-900 | 5 |
| 3 | LAPTOP | LT-002 | SN-101 | 32 | NULL | NULL |

### 3.1. Why can't plain NOT NULL be placed on all subtype columns?

Laptop requires serialNumber, yet Vehicle rows **do not have a serialNumber**. If you place **serial_number VARCHAR(80) NOT NULL** across the whole table, every Vehicle will violate the constraint. The same happens with Vehicle's vin when storing a Laptop.

This is a structural limitation of SINGLE_TABLE: a normal NOT NULL constraint applies to **every row**, whereas a subclass attribute is meaningful only for **one group of rows**.

In Java, developers might write:

~~~java
@Basic(optional = false)
@Column(name = "serial_number")
private String serialNumber;
~~~

However, requiring non-null on one subtype **does not automatically turn into a valid physical NOT NULL for the entire table**. How providers validate mappings and generate DDL varies; if you force **@Column(nullable = false)** on a SINGLE_TABLE subtype field, DDL creating a table-wide NOT NULL can cause errors when inserting other subtypes, or the provider may handle it specifically. Inspect the real DDL rather than treating annotations as proof that the DB enforces the intended constraint.

### 3.2. CHECK constraints based on the discriminator

If the DBMS supports appropriate CHECK constraints, type-dependent rules can be expressed:

~~~sql
ALTER TABLE assets
ADD CONSTRAINT ck_asset_subtype_fields
CHECK (
    (
        asset_type = 'LAPTOP'
        AND serial_number IS NOT NULL
        AND ram_gb IS NOT NULL
        AND ram_gb > 0
        AND vin IS NULL
        AND seat_count IS NULL
    )
    OR
    (
        asset_type = 'VEHICLE'
        AND vin IS NOT NULL
        AND seat_count IS NOT NULL
        AND seat_count > 0
        AND serial_number IS NULL
        AND ram_gb IS NULL
    )
);
~~~

This CHECK example both enforces **required fields for its own type** and forbids fields belonging to the other type. If the business allows temporarily saving incomplete data or the hierarchy gains more subtypes, this expression must be updated. Across different DBMSs, CHECK features, NULL semantics, and enforcement behavior may differ, so check your specific engine version.

**Discriminator-based constraints are a conditional workaround, not native per-subtype NOT NULL capability in a single-table schema.** When adding a new subclass, CHECKs, indexes, data, and migrations must be updated to avoid blocking valid INSERTs.

### 3.3. UNIQUE and FOREIGN KEY in SINGLE_TABLE

The **asset_code** column resides in one table, so creating a hierarchy-wide UNIQUE constraint is relatively direct:

~~~sql
ALTER TABLE assets
ADD CONSTRAINT uq_asset_code UNIQUE (asset_code);
~~~

A **maintenance_records** table wanting to reference any Asset can create a single foreign key to **assets(id)**:

~~~sql
CREATE TABLE maintenance_records (
    id BIGINT PRIMARY KEY,
    asset_id BIGINT NOT NULL REFERENCES assets(id),
    note VARCHAR(250)
);
~~~

That is a clear advantage of SINGLE_TABLE when an application needs many relationships to the base entity.

For subtype-specific uniqueness such as Laptop's serialNumber, you can create UNIQUE(serial_number), though you must consider how the DB handles **multiple NULLs**. In PostgreSQL, a normal unique index allows multiple NULLs; on other engines, rules may differ. If uniqueness is needed only within Laptop, some DBs allow a **partial/filtered unique index**, such as PostgreSQL:

~~~sql
CREATE UNIQUE INDEX uq_laptop_serial
ON assets (serial_number)
WHERE asset_type = 'LAPTOP';
~~~

This is a DBMS-dependent solution. If uniqueness spans tenants or statuses, the index predicate must accurately reflect business scope.

### 3.4. Query costs of SINGLE_TABLE

A polymorphic query:

~~~java
List<Asset> all = em.createQuery(
    "select a from Asset a order by a.assetCode",
    Asset.class
).getResultList();
~~~

The provider can translate this into a SELECT from **one table** with the needed columns and discriminator:

~~~sql
-- Illustrative SQL, not guaranteed to match a specific provider.
SELECT id, asset_type, asset_code, display_name,
       serial_number, ram_gb, vin, seat_count
FROM assets
ORDER BY asset_code;
~~~

To load one specific subtype:

~~~java
List<Laptop> laptops = em.createQuery(
    "select l from Laptop l where l.ramGb >= :minRam",
    Laptop.class
).setParameter("minRam", 16)
 .getResultList();
~~~

Typical SQL filters by discriminator and subclass column within the same table:

~~~sql
SELECT *
FROM assets
WHERE asset_type = 'LAPTOP'
  AND ram_gb >= 16;
~~~

**No parent–child JOIN is needed** just to fetch Laptop data, because all data lives in one row.

However, a large table with many subtypes and dozens of rarely used columns can produce wide rows, many NULL values, lower row density per storage page, or higher I/O for certain queries. DBMSs differ in how they represent NULLs and compress data; do not assume every nullable column consumes its full max size. You still must measure with actual subtype counts, index structures, and real data.

### 3.5. Write costs

INSERTing a Laptop usually requires **one INSERT into `assets`** (aside from key allocation if any). No separate parent-then-child writes are needed. UPDATEs to shared and subtype attributes hit the same table, keeping table count simple; however, on very large tables, indexes and locks on a single central table can become contention hotspots.

If the system gains dozens of subtypes over time, each new subtype typically requires **adding columns to the shared table** and updating CHECKs/indexes. This is also a migration cost to include in the evaluation.

## 4. JOINED: better subclass constraints in exchange for JOINs

With **@Inheritance(strategy = InheritanceType.JOINED)**, shared attributes reside in the parent table and subtype-specific attributes reside in child tables. Child tables have a PRIMARY KEY that is simultaneously a FOREIGN KEY referencing the parent table.

Illustrative mapping for the **alternative** option:

~~~java
@Entity
@Table(name = "assets")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Asset {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "asset_id_generator")
    @SequenceGenerator(
        name = "asset_id_generator",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, unique = true)
    private String assetCode;

    @Column(name = "display_name", nullable = false)
    private String displayName;

    protected Asset() {}
}

@Entity
@Table(name = "laptop_assets")
@PrimaryKeyJoinColumn(name = "id")
public class Laptop extends Asset {
    @Column(name = "serial_number", nullable = false)
    private String serialNumber;
    @Column(name = "ram_gb", nullable = false)
    private int ramGb;
    protected Laptop() {}
}

@Entity
@Table(name = "vehicle_assets")
@PrimaryKeyJoinColumn(name = "id")
public class Vehicle extends Asset {
    @Column(name = "vin", nullable = false)
    private String vin;
    @Column(name = "seat_count", nullable = false)
    private int seatCount;
    protected Vehicle() {}
}
~~~

This abbreviated mapping focuses on the JOINED shape, not code mixed with the SINGLE_TABLE option. Constructors, instantiation, validation, and full imports must be added when used in a complete program.

### 4.1. Illustrative schema

~~~sql
CREATE TABLE assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL
);

CREATE TABLE laptop_assets (
    id BIGINT PRIMARY KEY REFERENCES assets(id),
    serial_number VARCHAR(80) NOT NULL UNIQUE,
    ram_gb INTEGER NOT NULL CHECK (ram_gb > 0)
);

CREATE TABLE vehicle_assets (
    id BIGINT PRIMARY KEY REFERENCES assets(id),
    vin VARCHAR(32) NOT NULL UNIQUE,
    seat_count INTEGER NOT NULL CHECK (seat_count > 0)
);
~~~

Key characteristics:

- **assets** holds shared columns and enforces unique assetCode across the entire hierarchy.
- **laptop_assets** holds only Laptop rows, so **serial_number NOT NULL** is valid and meaningful across all rows of this table.
- **vehicle_assets** holds only Vehicle rows, so **vin NOT NULL** is equally straightforward.
- Keys **laptop_assets.id** and **vehicle_assets.id** reference assets' id; child tables do not generate independent IDs.
- To fetch both shared and subtype-specific data of a Laptop, the ORM normally needs a JOIN between assets and laptop_assets.

Note a constraint limitation: FOREIGN KEYs from child tables back to the parent guarantee **no orphan child rows**, yet those FKs alone **do not guarantee every `assets` row has strictly one row in a child table**. Subtype consistency is usually handled by the ORM lifecycle and supplementary DB design. If multiple applications write SQL directly, evaluate whether discriminators, triggers, constraints, or verification workflows are needed to forbid "parent row with no subtype" and "one ID present in two subtypes".

### 4.2. Counting JOINs when loading a single subtype

Typical SQL to fetch a Laptop:

~~~sql
SELECT a.id, a.asset_code, a.display_name,
       l.serial_number, l.ram_gb
FROM assets a
JOIN laptop_assets l ON l.id = a.id
WHERE a.id = 10;
~~~

With a two-level inheritance tree like the example, **one JOIN between the parent table and Laptop table** is needed to get all attributes. If Laptop also extends an intermediate entity class and each level maps to a separate table, JOIN count can grow with the number of table levels loaded.

Note: **JOIN count is a property of the actual SQL generated for each query**, not a fixed mandatory number of the JOINED annotation. If selecting only shared columns from the parent table, the provider or manual SQL might not need to JOIN all child tables.

### 4.3. Polymorphic queries usually cost more JOINs

JPQL:

~~~java
List<Asset> assets = em.createQuery(
    "select a from Asset a order by a.assetCode",
    Asset.class
).getResultList();
~~~

If full Laptop and Vehicle objects must be built from a polymorphic result, one possible SQL query is:

~~~sql
SELECT a.id, a.asset_code, a.display_name,
       l.id AS laptop_id, l.serial_number, l.ram_gb,
       v.id AS vehicle_id, v.vin, v.seat_count
FROM assets a
LEFT JOIN laptop_assets l ON l.id = a.id
LEFT JOIN vehicle_assets v ON v.id = a.id
ORDER BY a.asset_code;
~~~

This is **illustrative SQL**. Hibernate and EclipseLink may use discriminators, LEFT JOINs, supplemental queries, or different materialization strategies depending on version and fetch plan. With **n** subtype tables, a polymorphic query materializing all types can involve up to **n LEFT JOIN branches**, in addition to other joins. With multiple inheritance levels and relationships, SQL can become substantially more complex.

However, do not assume an application needing only a list of assetCodes must join every subtype. **Projections** selecting shared columns can avoid subtype joins:

~~~java
List<Object[]> rows = em.createQuery(
    "select a.id, a.assetCode from Asset a",
    Object[].class
).getResultList();
~~~

Depending on mapping and provider, querying only base entity attributes can reduce data transfer and JOINs, because full subtype objects do not need to be constructed. When performance matters, use typed DTO projections instead of instantiating full entities just to read two fields.

### 4.4. INSERT/UPDATE/DELETE costs

Creating a new Laptop usually involves at least:

1. Fetching or allocating a suitable ID.
2. INSERTing the **assets** row.
3. INSERTing the **laptop_assets** row using the shared ID.

Committing the transaction ensures operations for one entity do not leave half-written data when done properly through JPA. Still, there are extra statements, FK checks, and index writes compared to a single SINGLE_TABLE INSERT. Deleting a child entity must also respect FK-safe ordering.

UPDATEs touching only child fields may hit only the child table; UPDATEs touching only parent fields may hit only the parent table, depending on the provider's SQL strategy. This can be beneficial compared to a very wide SINGLE_TABLE, though actual SQL must be checked—especially when providers update multiple columns or use optimistic locking.

### 4.5. Schema governance benefits

JOINED fits well when:

- Each subtype has many required columns and distinct CHECK/UNIQUE constraints.
- Subtype data is large and you do not want a very wide parent table.
- Subtype groups evolve at different cadences.
- A shared foreign key to Asset is needed, preserving a root table and system-wide identity.
- Queries usually target one subtype or can use projections for list views.

In return, reading full subtype details usually requires a JOIN and INSERTs span multiple tables.

## 5. TABLE_PER_CLASS: reading individual subtypes is convenient, polymorphic queries may use UNION

In **@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)**, each concrete entity has its own table containing both parent columns and its own columns. Since Asset is abstract, there may only be **laptop_assets** and **vehicle_assets** tables, without necessarily having a physical shared `assets` table.

Illustrative mapping for an **alternative configuration**, not run simultaneously with previous examples:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Asset {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "asset_id_generator")
    @SequenceGenerator(
        name = "asset_id_generator",
        sequenceName = "asset_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, length = 40)
    private String assetCode;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    protected Asset() {}
}

@Entity
@Table(name = "laptop_assets")
public class Laptop extends Asset {
    @Column(name = "serial_number", nullable = false)
    private String serialNumber;
    @Column(name = "ram_gb", nullable = false)
    private int ramGb;
    protected Laptop() {}
}

@Entity
@Table(name = "vehicle_assets")
public class Vehicle extends Asset {
    @Column(name = "vin", nullable = false)
    private String vin;
    @Column(name = "seat_count", nullable = false)
    private int seatCount;
    protected Vehicle() {}
}
~~~

All subtypes share the same generator to avoid issuing duplicate IDs across tables. Using SEQUENCE here suits PostgreSQL, Oracle, and supporting DBs/providers; **do not assume independent per-table IDENTITY will be safe for identifying polymorphic entities**. With TABLE_PER_CLASS, preventing ID collisions across tables is an important design requirement, especially when the application references entities by parent ID.

### 5.1. Illustrative schema

~~~sql
CREATE TABLE laptop_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    serial_number VARCHAR(80) NOT NULL UNIQUE,
    ram_gb INTEGER NOT NULL CHECK (ram_gb > 0)
);

CREATE TABLE vehicle_assets (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL UNIQUE,
    display_name VARCHAR(160) NOT NULL,
    vin VARCHAR(32) NOT NULL UNIQUE,
    seat_count INTEGER NOT NULL CHECK (seat_count > 0)
);
~~~

These are two independent tables. Each contains shared columns such as `asset_code` and `display_name`, meaning **mappings are reused yet physical columns are duplicated**.

Benefits:

- Subtype-specific columns can declare **NOT NULL, CHECK, UNIQUE** directly.
- Queries for Laptops only can read **a single `laptop_assets` table** without JOINing a parent table.
- Tables have no nullable columns unrelated to the subtype.

Costs:

- Shared column definitions must be maintained across multiple tables.
- `UNIQUE(asset_code)` in each table **does not guarantee uniqueness between Laptop and Vehicle**.
- Polymorphic Asset queries usually require **UNION/UNION ALL** across concrete tables.
- There is no single shared physical Asset table for a simple SQL foreign key to reference all subtypes.

### 5.2. Global uniqueness becomes harder

In `laptop_assets`, `unique(asset_code)` only prevents two Laptops from having the same code. In `vehicle_assets`, `unique(asset_code)` only prevents two Vehicles from having the same code. The database can still contain:

~~~text
laptop_assets  asset_code = "ASSET-100"
vehicle_assets asset_code = "ASSET-100"
~~~

If the domain requires `assetCode` to be unique **across the entire hierarchy**, two separate UNIQUE constraints are insufficient. You may need:

- A separate global code registry table with a unique constraint and consistent write workflow.
- A concurrency-controlled code allocation service, backed by database-level constraints.
- Redesigning the strategy to use SINGLE_TABLE or JOINED so a root table holds the code.

Do not just check via SELECT in both tables before INSERT and conclude there is no duplicate: two concurrent transactions can both observe the code is absent and both write to two different tables.

### 5.3. Query cost for a specific subtype

JPQL:

~~~java
List<Vehicle> vehicles = em.createQuery(
    "select v from Vehicle v where v.seatCount >= :minSeats",
    Vehicle.class
).setParameter("minSeats", 5)
 .getResultList();
~~~

Illustrative SQL:

~~~sql
SELECT id, asset_code, display_name, vin, seat_count
FROM vehicle_assets
WHERE seat_count >= 5;
~~~

Because every needed column sits in the Vehicle table, **there is no JOIN to an Asset table**. For applications almost always working directly per subtype, this can be an advantage.

### 5.4. Polymorphic query cost: UNION

JPQL:

~~~java
List<Asset> all = em.createQuery(
    "select a from Asset a order by a.assetCode",
    Asset.class
).getResultList();
~~~

Because there is no single `assets` table, the provider may generate conceptual SQL such as:

~~~sql
SELECT
    id, asset_code, display_name,
    serial_number, ram_gb,
    CAST(NULL AS VARCHAR(32)) AS vin,
    CAST(NULL AS INTEGER) AS seat_count,
    'LAPTOP' AS asset_type
FROM laptop_assets
UNION ALL
SELECT
    id, asset_code, display_name,
    CAST(NULL AS VARCHAR(80)) AS serial_number,
    CAST(NULL AS INTEGER) AS ram_gb,
    vin, seat_count,
    'VEHICLE' AS asset_type
FROM vehicle_assets;
~~~

This is an **example SQL shape**, not a guarantee of the exact SQL Hibernate/EclipseLink emits. With an ORDER BY across the entire result, the provider may wrap the UNION in an outer query or use DBMS-specific syntax.

As the number of concrete subtypes grows:

1. The number of UNION branches grows.
2. The DB may have to read multiple tables/indexes to return all Assets.
3. Results must be merged or sorted for global ORDER BY and pagination.
4. Subtype-specific column types must align in the UNION output, usually using NULL expressions or CASTs.
5. If the query has a condition applicable to only one subtype, the optimizer may prune branches when conditions permit, yet do not assume every provider/DBMS optimizes identically.

**UNION ALL** keeps rows from each branch; plain **UNION** also deduplicates across all SELECT columns and can add cost. Which form the provider uses and how the DB optimizes it must be observed via SQL logs and execution plans.

### 5.5. Foreign key problem to the superclass

A **maintenance_records(asset_id)** table wanting to reference any Asset can use a FK to **assets(id)** when a root table exists (SINGLE_TABLE/JOINED). With TABLE_PER_CLASS there is no physical root table holding all IDs, so there is no single simple SQL FK target for all subtypes.

You can design a reference like **(asset_type, asset_id)** and validate in the application or via additional DB structures, yet a standard foreign key cannot dynamically choose its target table based on `asset_type`. JPA relationships pointing to the root entity can require complex polymorphic SQL and face provider/dialect limitations.

Consequently, if the domain has many **@ManyToOne Asset** relationships and needs the database to enforce referential integrity directly, TABLE_PER_CLASS is usually less favorable than SINGLE_TABLE or JOINED.

## 6. @MappedSuperclass: field reuse, no polymorphic root queries

**@MappedSuperclass** is not an `@Entity` `@Inheritance` strategy like the three above. It lets a superclass declare shared mappings copied into each inheriting entity's table, yet the superclass itself **is not managed as an independent entity**.

~~~java
@MappedSuperclass
public abstract class AssetBase {

    @Id
    @GeneratedValue
    private Long id;

    @Column(nullable = false)
    private String assetCode;

    @Column(nullable = false)
    private String displayName;
}

@Entity
@Table(name = "laptop_assets")
public class Laptop extends AssetBase {
    @Column(nullable = false)
    private String serialNumber;
}

@Entity
@Table(name = "vehicle_assets")
public class Vehicle extends AssetBase {
    @Column(nullable = false)
    private String vin;
}
~~~

This snippet is abbreviated to illustrate mapping scope; in real use it needs appropriate constructors, getters, and business constructors. Shared columns repeat in `laptop_assets` and `vehicle_assets`, resembling TABLE_PER_CLASS's separate storage idea.

Key differences:

- **AssetBase is not an @Entity**, so JPQL **select a from AssetBase a** is not a valid entity root query.
- AssetBase cannot be used as the target entity of a JPA association the way an `@Entity` root can.
- No shared polymorphic identity is managed by JPA across all subtypes based solely on `@MappedSuperclass`.
- Child tables can have separate IDs and generators; system-wide business uniqueness must be protected by suitable mechanisms if required.

If the application genuinely never needs to find "all Asset types" in a single JPQL query and only wants to reuse a few shared fields, **`@MappedSuperclass` can be simpler** than implementing a polymorphic entity hierarchy.

## 7. Comparing column constraints across strategies

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS | @MappedSuperclass |
|---|---|---|---|---|
| Physical table of root entity | One table for the whole hierarchy | Has root table | No table required for abstract root | No entity root |
| Shared columns | One copy in shared table | One copy in root table | Repeated in concrete subtype tables | Repeated in child entity tables |
| Subtype-only columns | In shared table, usually nullable | In subtype table | In subtype table | In child entity table |
| NOT NULL on subtype fields | Hard to apply directly; usually needs discriminator CHECK | Easy to declare on subtype table | Easy to declare on subtype table | Easy to declare on child table |
| Subtype-specific CHECK/UNIQUE | May need DB-dependent CHECK/partial index | Easy to place on subtype table | Easy to place on subtype table | Easy to place on child table |
| System-wide UNIQUE on shared column | Simple on one table | Simple on root table | Not guaranteed by per-table UNIQUE | Not automatically guaranteed |
| FK from another table to any subtype | Simple via shared table | Simple via root table | Hard to have one FK to all subtypes | No entity root as target |
| "Each root has strictly one subtype" constraint | Discriminator + CHECK can assist | Must watch root/subtype row consistency | Each row lives in a subtype table, yet system-wide IDs need control | No polymorphic root |
| Schema change when adding a subtype | Add columns to shared table | Add subtype table | Add subtype table and union logic | Add child entity table |

In particular, **Java constraints** and **DB constraints** are two separate layers. For instance, `@Basic(optional=false)`, `@Column(nullable=false)`, and Bean Validation `@NotNull` each have their own semantics; the database only enforces properly when the corresponding DDL actually exists and is executed by the DB. In SINGLE_TABLE, subtype required-field semantics are very easily lost if you only look at `@Column` and fail to design proper CHECK constraints.

### 7.1. Decision table by constraint type

**Constraints shared by all entities:** e.g., `assetCode` required and system-wide unique. SINGLE_TABLE and JOINED usually express this easily with NOT NULL/UNIQUE on the shared/root table. TABLE_PER_CLASS must solve cross-table uniqueness with additional design.

**Constraints for one subtype only:** e.g., `Laptop.serialNumber` required. JOINED/TABLE_PER_CLASS and `@MappedSuperclass` easily use NOT NULL on separate tables; SINGLE_TABLE usually needs physical nullability paired with type-conditional CHECKs.

**FK relationships from external entities to any type:** SINGLE_TABLE/JOINED have a clear root table target. TABLE_PER_CLASS and `@MappedSuperclass` are much more complex or do not support accessing the root as an entity.

**Constraints spanning multiple subtypes:** e.g., Laptop's `assetCode` must not collide with Vehicle's `assetCode`. A shared root table has a big advantage; separate tables need a global code registry table or another coordination mechanism.

## 8. Comparing JOIN and UNION counts by query pattern

You cannot attach a fixed JOIN count to every query of an inheritance strategy. However, you can model expectations according to **the kind of data needed**.

| Scenario | SINGLE_TABLE | JOINED | TABLE_PER_CLASS | @MappedSuperclass |
|---|---|---|---|---|
| Reading one full Laptop | One table, no inheritance JOIN | Usually JOIN root + Laptop table | One Laptop table | One Laptop table |
| Reading one full Vehicle | One table, no inheritance JOIN | Usually JOIN root + Vehicle table | One Vehicle table | One Vehicle table |
| Reading a full polymorphic Asset list | One table | May LEFT JOIN multiple subtypes | May UNION multiple concrete tables | Cannot query root directly |
| Fetching only shared id/code attributes | One table | May read only root | May need UNION or branch selection | Query each child entity |
| Filtering Laptop attributes | One table + discriminator predicate | JOIN root + Laptop if root data needed | One Laptop table | One Laptop table |
| FK from external entity to any Asset | One FK to shared table | One FK to root | No shared root table | No entity root |
| INSERT Laptop | One business table | Two tables (root and Laptop) | One Laptop table | One Laptop table |

When saying **JOINED has many JOINs**, clearly distinguish:

- **Inheritance JOINs:** joining class hierarchy tables to construct one object.
- **Association JOINs:** joining Asset to Owner, Department, MaintenanceRecord... These JOINs can occur in any strategy.
- **Fetch-plan JOINs:** the ORM may add JOINs due to EAGER or fetch joins, unrelated to inheritance.

For example, a SQL statement with 6 JOINs does not mean "JOINED created 6 JOINs"; perhaps only 1 or 2 JOINs serve inheritance while the rest come from business relationships.

### 8.1. Estimating by subtype count

Suppose a hierarchy has **n = 8 concrete subclasses**, and a JPQL query loads all Assets in full:

- SINGLE_TABLE can read one table containing all columns.
- JOINED may need multiple LEFT JOIN branches to identify and load subtype-specific fields.
- TABLE_PER_CLASS may need UNION across multiple concrete tables.
- `@MappedSuperclass` does not allow querying AssetBase as an entity root; the app must query each type or build a unified API at another layer.

Still, **8 JOINs** does not automatically mean slower than **8 UNION branches**. Cost depends on table sizes, indexes, row counts per subtype, selectivity, projection shape, caching, how the provider generates SQL, and the DB optimizer.

### 8.2. Cost of deep inheritance trees

If there is Asset → Vehicle → ElectricVehicle → ElectricTruck and each level has a table in JOINED, one full ElectricTruck object may require joining data across multiple levels. As the tree deepens, inheritance JOINs increase, though in exchange each tier's constraints and columns stay cleanly separated.

With SINGLE_TABLE, all fields across levels remain in one row; with TABLE_PER_CLASS, each concrete table contains columns from all ancestor levels, causing adding a shared field in a parent class to require modifying multiple tables.

## 9. Evaluating query cost: counting JOINs is not enough

Two SQL queries with equal JOIN counts do not necessarily take the same time. The RDBMS must process:

- **Input row counts:** how many Assets, how many Laptops, Vehicles.
- **Selectivity:** how many rows the filter eliminates.
- **Row width:** how many columns, bytes, and large data types the SELECT carries.
- **Indexes:** whether indexes match WHERE, JOIN, and ORDER BY.
- **Estimated cardinality:** whether the optimizer predicts row counts accurately per step.
- **JOIN algorithm:** nested loop, hash join, or merge join depending on DBMS and data size.
- **Sort/materialization:** whether polymorphic queries require sorting, temp memory, or disk spill.
- **Cached data vs. I/O:** cold-cache and warm-cache can differ markedly.
- **Network/JDBC:** total rows and total bytes transferred from DB to app.
- **ORM hydration:** cost of instantiating entities, proxies, persistence context, and dirty checking.

A SINGLE_TABLE query fetching all columns of a very wide table may transfer much unneeded data. Conversely, a JOINED query joining a small root table with the right indexed subtype table can be very fast. A TABLE_PER_CLASS UNION query across several small tables can beat a complex JOINED query, yet if it must ORDER BY and paginate across large tables, UNION can consume heavy resources.

### 9.1. Classify workloads before choosing a strategy

Catalog at least these query groups:

| Group | Business example | Important properties |
|---|---|---|
| **Polymorphic list** | Overview screen of all Assets | High frequency, only a few shared columns |
| **Subtype detail** | Viewing one Laptop with RAM/serial | Loading one full subtype |
| **Subtype filter** | Finding all Laptops with at least 32 GB RAM | Subtype index, selectivity |
| **Relationship to root** | Each maintenance record references an Asset | FK and reading Asset via association |
| **System-wide stats** | Counting Assets by type, status | Can leverage discriminator/root |
| **High-volume writes** | Importing thousands of assets | INSERT count, FK checks, batching |
| **Subtype-only updates** | Changing VIN or serial | Updating one table vs. a very wide table |
| **Mixed-type pagination** | Page 20 of all-assets list | ORDER BY, LIMIT/OFFSET, or keyset pagination |

If 95% of use cases only read Laptops, optimizing polymorphic Asset queries is not necessarily the top priority. If the product offers a shared API looking up any asset by assetCode and dozens of entities reference Asset, a stable root table and global uniqueness can matter more than saving one JOIN.

## 10. Comparing concrete queries

### 10.1. Query A — fetching only shared fields

~~~java
List<Object[]> rows = em.createQuery(
    "select a.id, a.assetCode, a.displayName " +
    "from Asset a order by a.assetCode",
    Object[].class
).getResultList();
~~~

When fetching only shared attributes:

- **SINGLE_TABLE:** reads shared columns from `assets`, no hierarchy JOINs.
- **JOINED:** has an opportunity to read from root `assets` without materializing subtypes. Providers may still add joins or discriminator logic depending on query/implementation; check real SQL.
- **TABLE_PER_CLASS:** may have to scan multiple concrete tables via UNION to build a complete list across all types.
- **@MappedSuperclass:** no equivalent root query. Reports can use native SQL UNION or query each type and aggregate, though that is no longer a standard JPA entity root query.

Because the API only uses three fields, a **DTO projection** is usually better than loading full entities and all subtype columns:

~~~java
public record AssetSummary(Long id, String code, String name) {}

List<AssetSummary> summaries = em.createQuery(
    "select new com.example.assets.AssetSummary(" +
    "a.id, a.assetCode, a.displayName) " +
    "from Asset a order by a.assetCode",
    AssetSummary.class
).getResultList();
~~~

The snippet assumes record `AssetSummary` resides in the stated package and the environment supports Java records. DTO constructor expressions are a JPQL feature; they do not require instantiating entity objects with all subclass fields.

### 10.2. Query B — finding only Laptops

~~~java
List<Laptop> laptops = em.createQuery(
    "select l from Laptop l " +
    "where l.ramGb >= :minRam",
    Laptop.class
).setParameter("minRam", 32)
 .getResultList();
~~~

| Strategy | Possible SQL shape |
|---|---|
| SINGLE_TABLE | SELECT from assets with asset_type = 'LAPTOP' and ram_gb filter |
| JOINED | JOIN assets and laptop_assets, filter ram_gb on child table |
| TABLE_PER_CLASS | SELECT from laptop_assets |
| @MappedSuperclass | SELECT from laptop_assets |

When querying only a specific subtype, TABLE_PER_CLASS and `@MappedSuperclass` can avoid inheritance JOINs. However, if the query also fetches owner, images, and tags, JOIN count can still be large due to associations rather than inheritance.

### 10.3. Query C — querying by entity type

In JPQL, **TYPE** can check the actual entity type:

~~~java
List<Asset> onlyLaptops = em.createQuery(
    "select a from Asset a where type(a) = Laptop",
    Asset.class
).getResultList();
~~~

JPQL semantics fetch only entities of type Laptop; generated SQL to determine the subtype depends on the inheritance strategy:

- SINGLE_TABLE usually leverages the discriminator.
- JOINED can use the discriminator if present or appropriate join/existence checks.
- TABLE_PER_CLASS may pick the right subtype branch or still generate a filtered polymorphic SQL query, depending on the provider.

Do not assume **TYPE(a)** is always turned by the provider into a cheap string comparison like **asset_type = 'LAPTOP'**. Inspect the execution plan.

### 10.4. Query D — using subtype attributes in a root query

JPQL has **TREAT** syntax to express viewing an entity as a subtype:

~~~java
List<Asset> highRamAssets = em.createQuery(
    "select a from Asset a " +
    "where treat(a as Laptop).ramGb >= :minRam",
    Asset.class
).setParameter("minRam", 32)
 .getResultList();
~~~

With SINGLE_TABLE, the provider can filter discriminator and `ram_gb` on one table. With JOINED, it may have to JOIN `laptop_assets`. With TABLE_PER_CLASS, it may need to adjust UNION branches. TREAT clarifies query intent at the JPQL tier; **it does not eliminate physical storage costs**.

### 10.5. Query E — counting by type

A query counting all Assets:

~~~java
Long count = em.createQuery(
    "select count(a) from Asset a",
    Long.class
).getSingleResult();
~~~

SINGLE_TABLE and JOINED can count from the root/shared table if mapping and optimizer permit. TABLE_PER_CLASS may have to combine counts from multiple tables, or the provider may use UNION/aggregation in its own way. If counts run frequently on large datasets, consider summary tables, materialized views, or separate reporting pipelines; do not assume every count must materialize entities.

### 10.6. Query F — paginating a polymorphic list

~~~java
List<Asset> page = em.createQuery(
    "select a from Asset a order by a.assetCode",
    Asset.class
).setFirstResult(100)
 .setMaxResults(20)
 .getResultList();
~~~

SINGLE_TABLE usually has pagination/sorting conditions on one table. JOINED can paginate on the root yet needs joins when building full subtypes. TABLE_PER_CLASS may require merging and then **sorting across multiple tables**, incurring higher cost than reading one subtype.

If paginating over very large datasets, OFFSET pagination performs poorly at deep pages under any strategy. Consider **keyset pagination** with a unique, stable sort key; when using TABLE_PER_CLASS ensure the sort key and multi-table aggregation are compatible.

## 11. Designing indexes to match storage shape

### 11.1. SINGLE_TABLE

Common queries:

~~~sql
SELECT id, asset_code, display_name
FROM assets
WHERE asset_type = 'LAPTOP'
ORDER BY asset_code;
~~~

Consider an index including the discriminator and filter/sort columns:

~~~sql
CREATE INDEX ix_assets_type_code
ON assets (asset_type, asset_code);
~~~

For Laptop data and RAM filters, in PostgreSQL you can consider a partial index:

~~~sql
CREATE INDEX ix_laptop_ram
ON assets (ram_gb)
WHERE asset_type = 'LAPTOP';
~~~

Yet if the table has only a few thousand rows and RAM has low selectivity, an extra index may go unused or cost more on writes than it saves on reads. Inspect execution plans and workloads instead of indexing every column.

### 11.2. JOINED

In JOINED, **assets.id** and **laptop_assets.id** are usually indexed because they are PRIMARY KEYs. A query joining by ID has a clear access path:

~~~sql
SELECT a.id, a.asset_code, l.ram_gb
FROM assets a
JOIN laptop_assets l ON l.id = a.id
WHERE l.ram_gb >= 32;
~~~

If `ram_gb` is highly selective, you can add an index on **laptop_assets(ram_gb)**. The optimizer can start from matching Laptops and join back to `assets` by id. Conversely, if looking up a unique `assetCode`, the optimizer can find one `assets` row via its unique index and join `laptop_assets` by PK.

**Not every JOIN requires creating a new index**: many join columns are already indexed via PRIMARY KEYs. The key step is checking which table the DB starts from based on filter selectivity.

### 11.3. TABLE_PER_CLASS

Because shared columns repeat across tables, similar indexes may be needed on each table:

~~~sql
CREATE INDEX ix_laptop_asset_code ON laptop_assets(asset_code);
CREATE INDEX ix_vehicle_asset_code ON vehicle_assets(asset_code);
~~~

If each table already has `UNIQUE(asset_code)`, the DB usually creates a corresponding index, so the plain indexes above are illustrative and **should not be duplicated uselessly**. With TABLE_PER_CLASS, indexes must be managed per subtype, and an index on `laptop_assets` cannot directly speed up reading `vehicle_assets`.

### 11.4. Do not use indexes to replace business constraints

A regular index speeds up queries yet **does not forbid duplicate data**. If `assetCode` must be unique, a UNIQUE constraint/unique index with proper semantics is required. With TABLE_PER_CLASS, per-table UNIQUE does not guarantee cross-table uniqueness; another global mechanism is needed.

## 12. Measuring performance with real SQL instead of guessing

A practical experimental workflow:

1. **Pin down the business queries** to optimize: Asset list, Laptop detail, MaintenanceRecord query...
2. **Seed representative data**: Asset counts, subtype ratios, inheritance depth, column lengths, filter distribution.
3. **Keep the environment consistent**: DBMS version, provider, JDBC driver, pool, indexes, and compatible configuration.
4. **Enable controlled SQL logging**: capture the exact SQL executed by the provider.
5. **Run EXPLAIN/EXPLAIN ANALYZE** per RDBMS to inspect execution plans, rows read, joins/scans, sorts, and I/O.
6. **Measure end-to-end**: service latency, SQL round-trips, response size, entity object counts, and queries triggered by lazy loading.
7. **Repeat under representative load**: warm/cold reads, concurrent requests, pagination, and write transactions.
8. **Record trade-offs**: not only median latency, also p95/p99, CPU, memory, and migration plans.

### 12.1. EXPLAIN ANALYZE examples on PostgreSQL

With SINGLE_TABLE:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, asset_code, display_name
FROM assets
WHERE asset_type = 'LAPTOP'
ORDER BY asset_code
LIMIT 20;
~~~

With JOINED:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT a.id, a.asset_code, a.display_name, l.ram_gb
FROM assets a
JOIN laptop_assets l ON l.id = a.id
WHERE l.ram_gb >= 32
ORDER BY a.asset_code
LIMIT 20;
~~~

With TABLE_PER_CLASS, you can measure a typical UNION query:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, asset_code, display_name, asset_type
FROM (
    SELECT id, asset_code, display_name,
           'LAPTOP' AS asset_type
    FROM laptop_assets
    UNION ALL
    SELECT id, asset_code, display_name,
           'VEHICLE' AS asset_type
    FROM vehicle_assets
) AS combined_assets
ORDER BY asset_code
LIMIT 20;
~~~

These three queries only illustrate how to inspect **three SQL shapes**; they are not strictly equivalent across all fields and filters. When benchmarking, use **queries with equivalent results and data requirements** over the same suitable dataset for a fair comparison.

**EXPLAIN ANALYZE actually executes the SELECT** and measures in the current environment; run it in dev/staging rather than casually testing heavy queries in production. For write queries, EXPLAIN ANALYZE can actually modify data, requiring transaction rollback or a dedicated test environment per DBMS.

### 12.2. How to read an execution plan?

Signs worth checking:

- **Sequential scan:** is it reading nearly the whole table? If the query genuinely retrieves almost all rows, a sequential scan can make sense.
- **Index scan:** does the DB leverage suitable indexes for filters/sorts?
- **Nested loop:** does the join loop cause child table lookups to skyrocket?
- **Hash join:** does it build a huge hash table or spill to disk?
- **Sort:** how many rows are sorted before LIMIT/OFFSET, and does it use excessive temp memory?
- **Append/Union:** does TABLE_PER_CLASS scan unnecessary branches?
- **Estimated vs. actual rows:** do DB statistics accurately reflect subtype data distribution?
- **Buffers and I/O:** is the query slow due to CPU, reading many pages, or storage wait?

No single operator is always bad. Look at **data volume and actual results**, not just counting the word JOIN in SQL.

### 12.3. Distinguishing inheritance JOINs from N+1 queries

For instance, an Asset query returns 100 assets, and then the app calls **asset.getOwner().getName()** for each asset. If the `owner` association is LAZY and unloaded, the provider can run 100 extra SELECTs. This is an **N+1** issue from relationship fetching, not equivalent to JOINED inheritance cost.

So when measuring:

- Record statement counts and SQL shapes of the **root query**.
- Record **extra queries triggered while traversing associations**.
- Inspect fetch plans, entity graphs, or projections before blaming the inheritance strategy for everything.

Even SINGLE_TABLE can suffer from N+1 when reading associations. Conversely, JOINED can run a clean JOIN query with zero N+1 if the fetch plan is designed properly.

## 13. Choosing a strategy by data and constraint requirements

### 13.1. When SINGLE_TABLE usually fits

- Hierarchy has few or moderate subtypes without too many distinct fields.
- Frequently queries all subtypes together in the same screen or API.
- Needs **one primary key and unique business key** across the whole system.
- Many external tables reference the root entity.
- Acceptable to design CHECKs/validation to protect subtype-specific required fields.
- Optimization target is simple reads with minimal inheritance JOINs.

**Trade-offs:** wide table, many NULLs, subtype constraints depend on discriminator, column-adding migrations alter the shared table.

### 13.2. When JOINED usually fits

- Each subtype has many required subtype-specific attributes and important constraints.
- Needs a root entity referenced by FKs with system-wide uniqueness.
- Parent and child data can be optimized/queried separately.
- Moderate subtype count, or use cases loading a full single subtype dominate.
- Acceptable to incur JOINs and extra INSERTs for a normalized schema.

**Trade-offs:** polymorphic queries may LEFT JOIN many tables; deep inheritance paths increase JOINs; writing child entities touches multiple tables.

### 13.3. When TABLE_PER_CLASS usually fits

- Subtypes are nearly independent and most queries target one specific type.
- Needs separate schemas and clear constraints per subtype.
- Polymorphic queries are rare or handled by a separate reporting layer.
- Acceptable to duplicate columns/indexes and solve global keys elsewhere in the architecture.
- Does not have many FKs required to reference a shared root table directly.

**Trade-offs:** UNION in polymorphic queries, harder global uniqueness, complex root relationships, requires a valid hierarchy-wide ID generator.

### 13.4. When @MappedSuperclass usually fits

- Primary goal is **reusing fields and mappings**, not persistence polymorphism.
- Each subclass is a relatively independent entity.
- App does not need a shared JPQL query root or associations pointing to the superclass as an entity.
- Database does not need to enforce one shared unique key across all tables.

**Trade-offs:** no entity root; if a requirement later arises to "manage all Asset types as one entity", schema and code may need redesigning.

## 14. Schema migration costs when the hierarchy changes

A strategy that looks fast for current queries yet is painful when adding a new subtype may not fit a rapidly evolving domain.

### 14.1. Adding a new subtype

Suppose you add **Furniture** with a required **material** attribute.

**SINGLE_TABLE:** add column `material` to `assets`; since Laptop and Vehicle have no material, the column must be physically nullable. If the DB uses a CHECK on `asset_type`, update the CHECK to accept FURNITURE and require `material` for the new type.

**JOINED:** add table `furniture_assets` with PK/FK to `assets` and `material NOT NULL`; root mapping remains shared. Polymorphic queries may generate an extra JOIN.

**TABLE_PER_CLASS:** add table `furniture_assets` containing `id`, `assetCode`, `displayName`, and `material`; UNION queries expand, and global ID/uniqueness rules must be checked.

**@MappedSuperclass:** add Furniture as an independent entity inheriting mappings; no shared root query unless the application builds one itself.

### 14.2. Adding a shared attribute on the superclass

Suppose you add a required **purchaseDate** for all Assets:

- SINGLE_TABLE: add one column to `assets`, backfill, and enforce NOT NULL on one table.
- JOINED: add one column to `assets`, similarly.
- TABLE_PER_CLASS: add `purchase_date` to **every concrete table** and backfill each table.
- `@MappedSuperclass`: similarly, every entity table inheriting the mapping must change.

With millions of legacy rows, adding NOT NULL usually requires backfill plans, defaults, and table lock control. Do not just put **@Column(nullable=false)** and assume every DB migrates existing columns safely.

### 14.3. Migrating from one strategy to another

Changing `@Inheritance` on a class and restarting the app **is not a safe automatic data migration**:

- SINGLE_TABLE → JOINED requires splitting subtype columns/rows into child tables, preserving IDs and relationships.
- JOINED → SINGLE_TABLE requires merging subtype attributes into the shared table and handling CHECK/NULLs.
- JOINED → TABLE_PER_CLASS requires duplicating shared data into each concrete table and reviewing all FKs to the root.
- TABLE_PER_CLASS → JOINED requires creating a root table with unique IDs, merging shared data, fixing relationships, and ensuring system-wide uniqueness.

The process can impact stored procedures, views, indexes, audits, CDC, and APIs. Use versioned migrations, verify existing data, and plan transitions when multiple application versions run concurrently.

## 15. Common mistakes when evaluating costs

### 15.1. Choosing SINGLE_TABLE and putting NOT NULL on all subtype fields

If `serialNumber` is meaningful only for Laptop, a physical NOT NULL on `serial_number` in the shared table blocks Vehicles, which lack that value. Distinguish type-specific nullability from column nullability across **all rows in the table**; use discriminator-based CHECKs or separate-table strategies when subtype constraints are mandatory.

### 15.2. Assuming @Column(nullable=false) automatically guarantees valid data

Annotations express mapping/schema-generation intent, yet do not automatically alter an already deployed database in every environment. If using independent migrations, verify against real DDL. Bean Validation and DB constraints must also be designed for their respective scopes; a Java validator does not replace NOT NULL/UNIQUE/CHECK when multiple write sources exist.

### 15.3. Assuming JOINED always generates strictly one JOIN

A two-level hierarchy may need only one JOIN to read one subtype, yet full polymorphic queries may need LEFT JOINs across many subtype tables. A deep inheritance tree also increases tables read. Conversely, shared-attribute projections can avoid most subtype JOINs. Inspect the **SQL generated per use case**.

### 15.4. Assuming TABLE_PER_CLASS needs no JOINs and is therefore always fast

TABLE_PER_CLASS avoids inheritance JOINs when reading **one specific subtype**, yet querying **Asset** can require UNIONing many tables followed by ORDER BY/LIMIT. Branch counts and input row volumes can be huge. It also complicates polymorphic relationships and system-wide uniqueness.

### 15.5. Using per-table UNIQUE to protect a system-wide business key

`UNIQUE(asset_code)` on `laptop_assets` and `vehicle_assets` protects only each table individually. Both tables can still contain `ASSET-100`. If business rules require hierarchy-wide uniqueness, a root table, a registry table, or another cross-table uniqueness mechanism is needed.

### 15.6. Assuming a foreign key can reference a UNION view

Without a root table in TABLE_PER_CLASS, a simple SQL FK cannot automatically choose Laptop or Vehicle by type. A view combining multiple tables is not automatically a valid target for FOREIGN KEYs on every DB. If polymorphic Asset references need strong DB constraints, consider a strategy with a root table.

### 15.7. Counting JOINs without looking at indexes and cardinality

A highly selective JOIN via PRIMARY KEY can be cheap. A sequential scan of a huge table can be expensive. Inspect execution plans, actual row counts, I/O, and sorting instead of judging by the number of JOIN keywords.

### 15.8. Querying full entities when only a summary DTO is needed

A screen needing only id, code, and asset name that uses **select a from Asset a** can force the ORM to materialize subtypes, load unneeded columns, and retain managed entities in the persistence context. DTO projections usually cut data transfer, especially with JOINED or TABLE_PER_CLASS.

### 15.9. Confusing N+1 with JOINED cost

If the app loads Assets and accesses owner, tags, or maintenance records in a loop, the ORM can generate N+1 queries due to associations/fetch plans. SINGLE_TABLE can also suffer N+1. Separate inheritance SQL from business-relationship SQL.

### 15.10. Benchmarking on H2 and drawing conclusions for a production DB

H2 has a different optimizer, DDL, and dialect than PostgreSQL, MySQL, Oracle, or SQL Server. A test passing on H2 only proves the mapping works on H2 under those conditions. When choosing a strategy for performance or constraints, measure on the equivalent target DBMS/dialect/version.

### 15.11. Switching strategies via an annotation without migrating schemas

Switching from SINGLE_TABLE to JOINED does not automatically copy Laptop fields from `assets` to `laptop_assets`. Similarly, TABLE_PER_CLASS needs concrete tables containing shared columns and valid IDs. Clear migrations and rollout plans are required.

### 15.12. Forgetting that SQL UPDATE/INSERT differs across strategies

Counting SELECTs reflects only part of the workload. With JOINED, subtype INSERTs can touch multiple tables; with TABLE_PER_CLASS, shared columns repeat in many tables; with SINGLE_TABLE, one large table carries indexes for multiple subtypes. For write-heavy apps, measure write throughput, locking, and index costs alongside read speed.

### 15.13. Using TABLE_PER_CLASS with independent ID generation per table

If each subtype assigns its own IDs starting from 1, Laptop #1 and Vehicle #1 can coexist. For polymorphic queries and references, unique identity must be ensured per provider and application design. Shared sequences or rule-governed UUIDs are usually simpler than independent per-subtype IDENTITY mechanisms.

### 15.14. Overusing inheritance when the domain only needs shared fields

Two entities sharing a few attributes do not necessarily form an **is-a** relationship needing polymorphic queries. If Laptop and Vehicle operate completely separately, `@MappedSuperclass` or composition may suffice. Using an entity hierarchy just to save a few lines of Java can introduce unnecessary JOIN/UNION costs.

## 16. Model evaluation exercises

### Exercise 1: Required subtype constraints

A SINGLE_TABLE model has two types:

~~~text
asset_type = 'LAPTOP': serial_number required
asset_type = 'VEHICLE': vin required
~~~

**Question:** Should both `serial_number` and `vin` be declared physically NOT NULL in the `assets` table?

**Hint:** No. Each row belongs to one subtype and lacks a value for the other subtype's attribute. Keep columns nullable in the schema, consider discriminator-based CHECKs and validation, or use JOINED so NOT NULL sits on each subtype's own table.

### Exercise 2: Hierarchy-wide uniqueness

An app uses TABLE_PER_CLASS, and both `laptop_assets` and `vehicle_assets` have `UNIQUE(asset_code)`. Both want to store `asset_code = "ASSET-007"`.

**Question:** Will the DB block this automatically?

**Hint:** No. Per-table UNIQUE has no cross-table scope. If system-wide uniqueness is needed, consider a registry table holding unique `assetCode`, a root table, or changing the strategy.

### Exercise 3: Counting inheritance JOINs

One query loads Laptop with Asset → Laptop in JOINED. Another query loads all Assets with Laptop, Vehicle, Furniture, Drone.

**Question:** Do both queries necessarily have the same JOIN count?

**Hint:** No. Loading a full Laptop usually joins the parent table and Laptop table; a polymorphic query may need multiple LEFT JOINs to distinguish/load subtypes. Actual JOIN count depends on provider-generated SQL and requested columns.

### Exercise 4: Choosing a strategy for a write-heavy, low-polymorphism system

An inventory system has four asset types. Each type has 20 distinct fields with many NOT NULL constraints. 98% of queries read individual subtypes, with rare API calls asking for all Assets.

**Question:** Which strategy is worth considering?

**Hint:** JOINED and TABLE_PER_CLASS are both worth evaluating because subtype columns sit in separate tables; TABLE_PER_CLASS can avoid JOINs for subtype queries yet creates difficulty if system-wide FKs/uniqueness are needed. `@MappedSuperclass` fits if no polymorphic entity root is needed. Evaluate relations to Asset, schema, and real workload rather than deciding purely from the 98% figure.

### Exercise 5: Choosing a strategy for a high-frequency polymorphic API

An application displays a list of all Assets, filters by `assetCode`, and has many MaintenanceRecords referencing Asset regardless of type. Each subtype has only two distinct fields.

**Question:** Which option has the advantage?

**Hint:** SINGLE_TABLE is a strong candidate due to one table, one root FK, simple polymorphic queries, and direct global `UNIQUE(assetCode)`. JOINED remains suitable if subtype constraints matter; compare actual SQL.

### Exercise 6: Reading execution plans

A JOINED query from `assets` to `laptop_assets` has one JOIN yet returns 20 rows in a few milliseconds thanks to PK indexes. A SINGLE_TABLE query has no JOINs yet scans millions of `assets` rows.

**Question:** Can you conclude SINGLE_TABLE is always faster because it has fewer JOINs?

**Hint:** No. Evaluate WHERE, selectivity, indexes, and pages read. A small indexed JOIN can be very cheap; JOIN count is only one variable in cost.

### Exercise 7: Migration adding a subtype

A system uses SINGLE_TABLE and CHECKs requiring fields by `asset_type`. The team adds Furniture with required `material`.

**Question:** Besides creating the Java class, what needs to change?

**Hint:** Add the `material` column, update the CHECK for discriminator FURNITURE, review indexes and migration data. In JOINED, mainly add a Furniture table with FK to root and its own constraints, though polymorphic queries may add a join branch.

### Exercise 8: Polymorphic pagination

A query `Asset ORDER BY assetCode OFFSET 100000 LIMIT 20` runs on TABLE_PER_CLASS across ten large concrete tables.

**Question:** Why can this consume heavy resources?

**Hint:** The provider may UNION the branches and then sort/discard many rows to reach the deep page. Inspect SQL and plans, consider projections, proper indexes, and keyset pagination with a stable sort key.

### Exercise 9: N+1 is not caused by inheritance

A SINGLE_TABLE Asset query returns 100 rows, then the service calls `getOwner().getName()` on each Asset and sees 100 additional SELECTs.

**Question:** Will switching to JOINED solve this automatically?

**Hint:** No. N+1 arises from associations and fetch plans. Query/fetch `owner` appropriately for the need, use DTO projections, or entity graphs—do not expect an inheritance strategy to fix it.

### Exercise 10: Evaluating DDL and application

A team puts `@Column(nullable=false)` on `Laptop.serialNumber` in SINGLE_TABLE, yet production DDL allows NULL and a Laptop row missing a serial number already slipped in.

**Question:** Why weren't annotations enough?

**Hint:** Java mappings do not ensure physical constraints automatically exist on an existing schema. Furthermore, column-wide NOT NULL would break Vehicle. Discriminator-based constraints or a schema change, legacy data migration, and application validation are needed.

## 17. Checklist when evaluating an inheritance strategy

Before finalizing `@Inheritance`, have answers to these points:

1. **Are polymorphic entity queries genuinely needed?** If not, `@MappedSuperclass` or composition may fit.
2. **How many subtypes and how many levels deep?** Wide trees affect JOIN/UNION; deep trees affect multi-level JOINED.
3. **How many columns are meaningful to only one subtype?** SINGLE_TABLE may require many nullable columns and CHECKs.
4. **Which NOT NULL/UNIQUE/CHECK constraints matter?** Do they apply system-wide or to one subtype only?
5. **Must `assetCode` be system-wide unique?** A root table makes cross-hierarchy UNIQUE easy.
6. **Are there many FKs to the superclass?** SINGLE_TABLE/JOINED have a convenient root table.
7. **Which workload dominates?** Subtype details, polymorphic lists, statistics, or data updates?
8. **Do queries need full entity materialization?** Projections can avoid unneeded joins/columns.
9. **Is there large polymorphic pagination or ORDER BY?** TABLE_PER_CLASS may have to merge many tables.
10. **What SQL does the provider generate?** Rely on real logs/EXPLAIN, not just reading annotations.
11. **Are JOINs from inheritance or associations?** Separate from N+1 to optimize in the right place.
12. **Are write and migration costs acceptable?** Check INSERT counts, indexes, subtype-adding DDL, and legacy data.
13. **Which constraints do the DB engine and current schema support?** CHECK, partial indexes, and DDL depend on DBMS.
14. **Has a representative benchmark been run?** Test on the real DBMS/provider/dialect and realistic subtype ratios.

## 18. Summary

In JPA inheritance, **column constraints, join counts, and query costs are three facets of the same mapping decision**:

- **SINGLE_TABLE** keeps all entities in one table: polymorphic queries and root FKs are relatively simple with no inheritance JOINs; in return, subtype columns must usually allow null and subtype-specific mandatory rules require appropriate CHECKs/validation.
- **JOINED** splits columns across parent–child tables: subtype NOT NULL/UNIQUE/CHECK are easier to express and the root remains FK-referenceable; in return, reading full subtypes usually needs JOINs and writing child entities touches multiple tables.
- **TABLE_PER_CLASS** holds full columns in each concrete table: reading a single subtype can avoid JOINs, yet polymorphic queries may use UNION, cross-hierarchy uniqueness and FKs to the root are harder.
- **`@MappedSuperclass`** only reuses mappings: simple when entities are independent, yet has no root entity for polymorphic queries.

Do not choose merely by counting JOINs in an illustrative SQL statement. Start from **data constraints that the DB must enforce**, **the queries that actually matter**, **subtype count and hierarchy depth**, then observe the **SQL your provider generates and execution plans on the real DB**. A good strategy satisfies true data semantics with acceptable total read, write, and schema evolution costs across the application lifecycle.
