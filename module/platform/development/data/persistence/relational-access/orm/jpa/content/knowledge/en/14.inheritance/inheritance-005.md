# Mapping a Hierarchy with TABLE_PER_CLASS

> **Topic:** Data Persistence Relational Access ORM JPA  
> **Chapter:** Inheritance

In Java, inheritance helps model objects that share common attributes and behaviors. For example, a vehicle management system has a parent class `Vehicle` and child classes `Car` and `Motorcycle`. Both have an asset code and display name, while a car has a seat count and a motorcycle has an engine displacement.

When those classes are **JPA entities**, the question is not just "which Java class extends which class?", but also **which tables store the data of each type**. One of the three entity hierarchy mapping strategies is `InheritanceType.TABLE_PER_CLASS`: **each concrete entity class has its own table containing both inherited columns and its own columns**.

This strategy has the advantage that each table self-contains complete data for one concrete type, at the trade-off of schema duplication, carefully designed ID generation, and polymorphic queries often needing to combine data from multiple tables. This lesson presents the mechanics, code examples, and practical design decisions to use `TABLE_PER_CLASS` for the right purpose.

## 1. Learning objectives

After this lesson, you can:

1. Explain the semantics of `@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)`.
2. Distinguish a **Java superclass**, an **abstract parent entity**, and **`@MappedSuperclass`** in JPA.
3. Map a hierarchy using `@Entity` on the parent and child classes, with `@Table` for each concrete class.
4. Sketch a schema where each child table contains **inherited columns** alongside **subtype-specific columns**.
5. Understand why JPQL queries on the parent type may require `UNION`/`UNION ALL`.
6. Write `persist`, `find`, and query operations for subtypes, as well as polymorphic queries on the parent type.
7. Choose a suitable key generation strategy, especially a **shared sequence** to avoid identifier collisions across the hierarchy.
8. Recognize the difficulty when another table needs a **foreign key to the polymorphic parent type**.
9. Compare `TABLE_PER_CLASS` with `SINGLE_TABLE`, `JOINED`, and `@MappedSuperclass`.
10. Recognize impacts on indexes, constraints, schema migrations, performance, optimistic locking, and hierarchy expansion.

## 2. From the Java model to the relational model

### 2.1. Object model

Suppose a vehicle management domain:

```text
              Vehicle
        (abstract @Entity)
       /                  \
      /                    \
    Car                  Motorcycle
  - seatCount            - engineCc

Shared attributes of Vehicle:
  - id
  - assetCode
  - displayName
  - version
```

In Java:

```java
Vehicle first = new Car("CAR-001", "Sedan A", 5);
Vehicle second = new Motorcycle("BIKE-001", "Bike B", 150);
```

Both can be used through a `Vehicle`-typed variable. However, the concrete type determines which specific attributes exist and which operations are valid.

### 2.2. Table model with TABLE_PER_CLASS

If `TABLE_PER_CLASS` is chosen, the schema can be:

```text
cars
+----+------------+--------------+---------+------------+
| id | asset_code | display_name | version | seat_count |
+----+------------+--------------+---------+------------+
|  1 | CAR-001    | Sedan A      |       0 |          5 |
+----+------------+--------------+---------+------------+

motorcycles
+----+------------+--------------+---------+-----------+
| id | asset_code | display_name | version | engine_cc |
+----+------------+--------------+---------+-----------+
|  2 | BIKE-001   | Bike B       |       0 |       150 |
+----+------------+--------------+---------+-----------+
```

**A separate `vehicles` table is not required** when `Vehicle` is an **abstract** parent entity and only the two concrete subclasses have records. Each table contains:

- Columns inherited from `Vehicle`: `id`, `asset_code`, `display_name`, `version`.
- Subclass-specific columns: `seat_count` or `engine_cc`.

This is the meaning of "table per concrete class".

### 2.3. Compared with JOINED in one diagram

```text
TABLE_PER_CLASS

cars                      motorcycles
  id                        id
  asset_code                asset_code
  display_name              display_name
  version                   version
  seat_count                engine_cc

No JOIN with a parent table needed to read a full Car.


JOINED

vehicles
  id, asset_code, display_name, version

cars                      motorcycles
  id (PK + FK)              id (PK + FK)
  seat_count                engine_cc

Reading a full Car usually needs JOIN vehicles + cars.
```

`TABLE_PER_CLASS` repeats shared columns across multiple tables. `JOINED` separates the shared part into a parent table. The two designs differ in schema, foreign keys, and query costs.

## 3. Core mapping rules of TABLE_PER_CLASS

Select the strategy at the **root of the entity hierarchy**:

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Vehicle {
    // Shared attributes.
}
```

Then, each concrete subclass declares `@Entity` and its own table:

```java
@Entity
@Table(name = "cars")
public class Car extends Vehicle {
    // Attributes belonging only to Car.
}

@Entity
@Table(name = "motorcycles")
public class Motorcycle extends Vehicle {
    // Attributes belonging only to Motorcycle.
}
```

Several points must be understood clearly:

- `@Inheritance` is placed at the root entity to decide the hierarchy's strategy.
- The parent class remains an `@Entity`, even when declared `abstract`. Thus, it can serve as a **polymorphic entity type** in JPQL, depending on provider support.
- Subclasses have their own `@Entity`, yet **do not redeclare `@Id`** if the identifier is inherited from the root.
- Each concrete subclass has a table containing both inherited fields and its own fields.
- If the root is **concrete** (instances of the root itself can be created), the root is also a concrete entity and needs a corresponding table.
- `TABLE_PER_CLASS` does not mean the database uses the proprietary "table inheritance" feature of PostgreSQL or a specific RDBMS. It is an **ORM strategy**, implementable on standard relational tables.

**Compatibility note:** support level and optimization of `TABLE_PER_CLASS` can vary among JPA providers. Hibernate ORM supports this model, yet how SQL is built, key generation, and limitations on certain queries/associations depend on the provider and version. Verify against your actual stack before making provider-specific behavior a design assumption.

## 4. Complete example: superclass Vehicle

We use Jakarta Persistence with a `Long` ID generated by a **shared sequence**. Using a shared sequence is deliberate: all subclasses draw from one ID range to avoid two tables generating colliding IDs during polymorphic queries and references.

File `Vehicle.java`:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
@SequenceGenerator(
    name = "vehicle_id_generator",
    sequenceName = "vehicle_id_seq",
    allocationSize = 1
)
public abstract class Vehicle {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "vehicle_id_generator"
    )
    private Long id;

    @Column(name = "asset_code", nullable = false, length = 40)
    private String assetCode;

    @Column(name = "display_name", nullable = false, length = 160)
    private String displayName;

    @Version
    @Column(name = "version", nullable = false)
    private long version;

    protected Vehicle() {
        // JPA requires a no-arg constructor.
    }

    protected Vehicle(String assetCode, String displayName) {
        this.assetCode = requireText(assetCode, "assetCode");
        this.displayName = requireText(displayName, "displayName");
    }

    private static String requireText(String input, String field) {
        Objects.requireNonNull(input, field);

        String normalized = input.trim();
        if (normalized.isEmpty()) {
            throw new IllegalArgumentException(
                field + " must not be blank");
        }
        return normalized;
    }

    public Long getId() {
        return id;
    }

    public String getAssetCode() {
        return assetCode;
    }

    public String getDisplayName() {
        return displayName;
    }

    public long getVersion() {
        return version;
    }

    public void rename(String replacement) {
        this.displayName = requireText(replacement, "displayName");
    }
}
```

**Analysis:**

1. `Vehicle` is an abstract entity, not `@MappedSuperclass`.
2. `@Inheritance(TABLE_PER_CLASS)` specifies the mapping strategy for entity subclasses.
3. `@Id` resides at the root; `Car` and `Motorcycle` inherit the ID definition.
4. `@SequenceGenerator` is placed at the root so subtypes use **the same sequence** in the example.
5. `allocationSize = 1` keeps illustrating ID assignment simple; in write-heavy systems, consider batch allocation compatible with the sequence/database and provider.
6. `@Version` is also inherited. Each concrete table holds a version column for optimistic locking on records of that subtype.
7. `rename` is shared Vehicle behavior; when called on a managed `Car` or `Motorcycle`, the provider updates that concrete class's table.
8. The `id` field has no public setter. Never manually edit the identifier of a managed entity.

### 4.1. Entity Car

File `Car.java`:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "cars")
public class Car extends Vehicle {

    @Column(name = "seat_count", nullable = false)
    private int seatCount;

    protected Car() {
        // JPA
    }

    public Car(String assetCode,
               String displayName,
               int seatCount) {
        super(assetCode, displayName);

        if (seatCount <= 0) {
            throw new IllegalArgumentException(
                "Seat count must be positive");
        }

        this.seatCount = seatCount;
    }

    public int getSeatCount() {
        return seatCount;
    }

    public void changeSeatCount(int replacement) {
        if (replacement <= 0) {
            throw new IllegalArgumentException(
                "Seat count must be positive");
        }

        this.seatCount = replacement;
    }
}
```

`Car` only declares the `seatCount` field. JPA still maps the fields inherited from `Vehicle` into the **same `cars` table**. There is no need to redefine `assetCode`, `displayName`, or `id` in `Car`.

### 4.2. Entity Motorcycle

File `Motorcycle.java`:

```java
package demo.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;

@Entity
@Table(name = "motorcycles")
public class Motorcycle extends Vehicle {

    @Column(name = "engine_cc", nullable = false)
    private int engineCc;

    protected Motorcycle() {
        // JPA
    }

    public Motorcycle(String assetCode,
                      String displayName,
                      int engineCc) {
        super(assetCode, displayName);

        if (engineCc <= 0) {
            throw new IllegalArgumentException(
                "Engine capacity must be positive");
        }

        this.engineCc = engineCc;
    }

    public int getEngineCc() {
        return engineCc;
    }

    public void changeEngineCc(int replacement) {
        if (replacement <= 0) {
            throw new IllegalArgumentException(
                "Engine capacity must be positive");
        }

        this.engineCc = replacement;
    }
}
```

Both subtypes inherit Java behavior and persistent attributes from `Vehicle`, while their data is stored in **two different physical tables**.

## 5. How are the schema and sequence created?

An illustrative schema for H2/PostgreSQL might be:

```sql
CREATE SEQUENCE vehicle_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE cars (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    version BIGINT NOT NULL,
    seat_count INTEGER NOT NULL,
    CONSTRAINT chk_cars_seats
        CHECK (seat_count > 0)
);

CREATE TABLE motorcycles (
    id BIGINT PRIMARY KEY,
    asset_code VARCHAR(40) NOT NULL,
    display_name VARCHAR(160) NOT NULL,
    version BIGINT NOT NULL,
    engine_cc INTEGER NOT NULL,
    CONSTRAINT chk_motorcycle_engine
        CHECK (engine_cc > 0)
);
```

This DDL is for illustrative purposes: sequence syntax, constraint declarations, and data types depend on the database. In a real system, migrations must create the sequence and tables matching provider configuration.

Key points:

- **There is no `vehicles` table in the example.** The abstract root only defines mappings and the polymorphic type.
- `cars.id` and `motorcycles.id` are PKs of **each respective table**.
- Each table contains all shared columns `asset_code`, `display_name`, `version`.
- Specialized columns exist only on the corresponding subtype table.
- `vehicle_id_seq` is a shared key generator object, not a table holding Vehicle data.
- There is no DB-level FK from `cars.id` or `motorcycles.id` to `vehicles.id` because no parent table exists in this design.

### 5.1. Why does each table repeat shared columns?

`TABLE_PER_CLASS` prioritizes **each concrete type having self-contained data**, so reading a Car does not require JOINing with a Vehicle table. In return, if you want to add a new shared attribute such as `registeredAt`, you typically must add that column to **every concrete table**.

For example, when a new requirement adds `registered_at` to `Vehicle`:

```sql
ALTER TABLE cars
ADD COLUMN registered_at DATE;

ALTER TABLE motorcycles
ADD COLUMN registered_at DATE;
```

With a hierarchy of 20 subtypes, changing one shared field can require updating 20 tables, indexes, migrations, and existing data. This is one of the major architectural costs of `TABLE_PER_CLASS`.

### 5.2. No automatic unique constraint across all tables

Suppose the domain requires `assetCode` to be unique **across the entire hierarchy**, meaning you must not have:

```text
cars.asset_code = "X-001"
motorcycles.asset_code = "X-001"
```

Placing:

```sql
UNIQUE (asset_code)
```

separately on `cars` and separately on `motorcycles` **only prevents duplicates within each table**. It does not automatically check uniqueness between the two tables.

If hierarchy-wide uniqueness is a critical invariant, another mechanism is needed—such as a shared registry table managing codes, a code-issuing policy with suitable constraints, or choosing `SINGLE_TABLE`/`JOINED` to have a single shared place for identifiers. Do not expect `TABLE_PER_CLASS` to automatically create a global unique constraint from an annotation on the root.

## 6. Persisting an instance: writes only to the concrete table

An object with runtime type `Car`:

```java
Car car = new Car("CAR-001", "Sedan A", 5);
em.persist(car);
```

is stored in the `cars` table. JPA does not insert a shared row into a `vehicles` table because the root in this example has no table.

Data flow:

```text
Java:
    new Car("CAR-001", "Sedan A", 5)
      |
      +-- inherited assetCode, displayName
      +-- Car-specific seatCount
      |
      v
JPA:
    persist(car)
      |
      +-- Obtain ID from shared sequence
      +-- INSERT into cars
      |
      v
Database:
    cars(id, asset_code, display_name, version, seat_count)
```

Illustrative SQL:

```sql
-- Depending on dialect/provider, sequence retrieval syntax may differ.
SELECT NEXT VALUE FOR vehicle_id_seq;

INSERT INTO cars (
    id, asset_code, display_name, version, seat_count
)
VALUES (
    1, 'CAR-001', 'Sedan A', 0, 5
);
```

A `Motorcycle` is similarly INSERTed into `motorcycles`, not `cars`:

```sql
INSERT INTO motorcycles (
    id, asset_code, display_name, version, engine_cc
)
VALUES (
    2, 'BIKE-001', 'Bike B', 0, 150
);
```

`SELECT NEXT VALUE` is only simulated SQL; PostgreSQL may use `nextval(...)`, while other databases use different syntax. Hibernate may allocate IDs using an optimized algorithm rather than necessarily issuing one SELECT per entity if the generator configuration allows it.

### 6.1. A complete Java SE program

Suppose the persistence unit is named `vehiclePU`, declaring all three entities in package `demo.domain`, using a compatible provider and JDBC driver. The program can create two Vehicle types in one transaction:

```java
package demo;

import demo.domain.Car;
import demo.domain.Motorcycle;
import demo.domain.Vehicle;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class VehicleDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("vehiclePU");

        try {
            persistVehicles(emf);
            queryVehicles(emf);
        } finally {
            emf.close();
        }
    }

    private static void persistVehicles(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            tx.begin();

            try {
                Car car = new Car("CAR-001", "Sedan A", 5);
                Motorcycle motorcycle =
                    new Motorcycle("BIKE-001", "Bike B", 150);

                em.persist(car);
                em.persist(motorcycle);

                tx.commit();

                System.out.println("Car ID: " + car.getId());
                System.out.println(
                    "Motorcycle ID: " + motorcycle.getId());
            } catch (RuntimeException failure) {
                if (tx.isActive()) {
                    try {
                        tx.rollback();
                    } catch (RuntimeException rollbackFailure) {
                        failure.addSuppressed(rollbackFailure);
                    }
                }
                throw failure;
            }
        } finally {
            em.close();
        }
    }

    private static void queryVehicles(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            java.util.List<Vehicle> all = em.createQuery(
                "select v from Vehicle v order by v.id",
                Vehicle.class
            ).getResultList();

            for (Vehicle vehicle : all) {
                System.out.println(
                    vehicle.getClass().getSimpleName()
                    + " id=" + vehicle.getId()
                    + " code=" + vehicle.getAssetCode()
                );
            }
        } finally {
            em.close();
        }
    }
}
```

With a typical Hibernate configuration, the `all` list includes both `Car` and `Motorcycle`, because JPQL on the root entity `Vehicle` is polymorphic. The `order by v.id` clause is a result ordering request; it does not prove IDs increase according to commit order in concurrent systems.

All write operations need a suitable transaction. `EntityManager` is closed in each method; `EntityManagerFactory` is only closed when the application exits.

### 6.2. Reference persistence.xml

File `src/main/resources/META-INF/persistence.xml`, using Hibernate ORM and H2 for practice:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_0.xsd"
             version="3.0">

    <persistence-unit name="vehiclePU"
                      transaction-type="RESOURCE_LOCAL">

        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>
        <class>demo.domain.Vehicle</class>
        <class>demo.domain.Car</class>
        <class>demo.domain.Motorcycle</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:vehicle_demo;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <!-- Only use with test databases. -->
            <property name="hibernate.hbm2ddl.auto"
                      value="create-drop"/>
            <property name="hibernate.show_sql"
                      value="true"/>
            <property name="hibernate.format_sql"
                      value="true"/>
        </properties>
    </persistence-unit>
</persistence>
```

The project must include compatible Jakarta Persistence API, Hibernate ORM, and H2 driver dependencies. `hibernate.*` are Hibernate settings, not standard properties across all JPA providers.

`create-drop` can wipe test data; **do not use it carelessly with a real database**. Production environments require managed schema migrations creating `vehicle_id_seq` and the corresponding tables.

## 7. Polymorphic queries: why might SQL need UNION?

This is the largest difference in performance and operation for `TABLE_PER_CLASS`.

Suppose the JPQL query:

```java
List<Vehicle> vehicles = em.createQuery(
    "select v from Vehicle v", Vehicle.class
).getResultList();
```

The application only requests a list of `Vehicle`, yet actual data lives across **two tables with no shared parent table**. The provider needs to combine rows from both `cars` and `motorcycles`.

A conceptual illustrative SQL:

```sql
SELECT x.id,
       x.asset_code,
       x.display_name,
       x.version,
       x.seat_count,
       x.engine_cc,
       x.vehicle_type
FROM (
    SELECT c.id,
           c.asset_code,
           c.display_name,
           c.version,
           c.seat_count,
           CAST(NULL AS INTEGER) AS engine_cc,
           'CAR' AS vehicle_type
    FROM cars c

    UNION ALL

    SELECT m.id,
           m.asset_code,
           m.display_name,
           m.version,
           CAST(NULL AS INTEGER) AS seat_count,
           m.engine_cc,
           'MOTORCYCLE' AS vehicle_type
    FROM motorcycles m
) x;
```

**This is not fixed SQL that JPA guarantees to emit.** Hibernate may generate a UNION subquery with a synthetic type-discriminating code; other providers may use another approach. The example shows the required logic:

1. Shared columns appear in both query branches.
2. A Car-specific column does not exist in the Motorcycle table, so the Motorcycle branch can supply a `NULL` cast to the matching type.
3. The provider needs to know whether each row represents a `Car` or a `Motorcycle` to instantiate the right object.
4. `UNION ALL` combines rows without deduplicating; choosing `UNION`/`UNION ALL` depends on the implementation and SQL semantics guaranteed by the provider.

### 7.1. Reading subtypes directly is usually simpler

If a use case only needs Cars, query the subtype entity directly:

```java
List<Car> cars = em.createQuery(
    "select c from Car c where c.seatCount >= :minimum",
    Car.class
)
.setParameter("minimum", 4)
.getResultList();
```

With the sample schema, the provider usually only accesses the `cars` table because it does not have to search Motorcycles. This is the advantage of `TABLE_PER_CLASS` when **read paths are primarily per specific subtype**.

### 7.2. Root query with a shared condition

```java
List<Vehicle> matches = em.createQuery(
    "select v from Vehicle v " +
    "where v.assetCode like :prefix",
    Vehicle.class
)
.setParameter("prefix", "CAR-%")
.getResultList();
```

Even if matching rows currently reside only in the Car table, a root-typed query may still have to execute a plan combining table data. The provider/optimizer may push down predicates or prune branches under some conditions, yet **you should not assume** SQL will only read one table merely because the prefix looks like a subtype.

If the domain knows for sure which subtype is sought, querying by subtype directly can be simpler and easier to optimize.

### 7.3. TYPE and TREAT in JPQL

JPQL has tools for querying hierarchies:

- `TYPE(v)` represents the entity type of the object in the query.
- `TREAT(...)` allows expressing access to subtype attributes when using a parent-typed variable, subject to provider syntax and support.

Example filtering by type:

```java
List<Vehicle> carsOnly = em.createQuery(
    "select v from Vehicle v where type(v) = Car",
    Vehicle.class
).getResultList();
```

For Car-specific attributes, a clearer and usually easier-to-optimize approach is querying directly:

```java
List<Car> familyCars = em.createQuery(
    "select c from Car c where c.seatCount >= :seats",
    Car.class
)
.setParameter("seats", 5)
.getResultList();
```

Queries using `TYPE` or `TREAT` on `TABLE_PER_CLASS` may be translated into complex SQL by the provider or face limitations in some cases. When polymorphic queries are a critical path, inspect the JPQL syntax and generated SQL on the exact provider version.

### 7.4. ORDER BY, GROUP BY, and pagination on polymorphic queries

When querying subtypes together:

```java
List<Vehicle> page = em.createQuery(
    "select v from Vehicle v order by v.assetCode",
    Vehicle.class
)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

The provider may have to sort a combined dataset across multiple tables before slicing the page. If the system has millions of Vehicles distributed across many tables, polymorphic pagination can consume more resources than paginating over a single properly indexed table.

Aggregate operations such as `count(v)`, `group by`, or filtering by shared fields may also require aggregating across multiple tables. Inspect the query plan of the actual SQL rather than predicting performance solely from short JPQL syntax.

## 8. ID generation mechanism: why must you be especially careful?

Suppose each table auto-increments its own ID using IDENTITY:

```text
cars
  id=1 -> Car A
  id=2 -> Car B

motorcycles
  id=1 -> Motorcycle A
  id=2 -> Motorcycle B
```

Each table has a valid PK, yet within a polymorphic entity hierarchy, `Vehicle#1` **is no longer a clear enough identifier** unless the concrete type is also considered. This creates trouble for polymorphic identity, lookups, and associations to the root.

With Hibernate and table-per-class/union-subclass, **per-table identity generators are usually unsuitable** because IDs need to be handled across the entire hierarchy. Many Hibernate configurations reject `GenerationType.IDENTITY` for this inheritance type.

### 8.1. Using a shared sequence

In the main example:

```java
@SequenceGenerator(
    name = "vehicle_id_generator",
    sequenceName = "vehicle_id_seq",
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "vehicle_id_generator"
)
private Long id;
```

Subtypes request IDs together from `vehicle_id_seq`:

```text
vehicle_id_seq
    |
    +-- Car        -> id=1
    +-- Motorcycle -> id=2
    +-- Car        -> id=3
    +-- Motorcycle -> id=4
```

The generated ID range is shared, so an ID is not issued twice to two subtypes during normal allocation under this configuration.

**Important limitation:** a shared sequence organizes key assignment but **does not automatically create a database UNIQUE constraint across two tables**. If data is imported manually, IDs are edited outside the application, or multiple systems use different generators, there is still a risk of two tables containing the same ID. Enforce a consistent policy across all write paths.

### 8.2. allocationSize and sequence schema

`allocationSize` is a key-allocation setting on the JPA side. When `allocationSize > 1`, the provider can apply a pooled ID allocation optimization algorithm. Coordination between generator settings and database increment depends on the provider/version and should not be guessed from a single attribute.

For the lesson, `allocationSize = 1` and a sequence incrementing by 1 makes tracing easy. If the app writes in bulk, you can pick a larger allocation size, provided you create/migrate a compatible sequence and measure actual SQL.

### 8.3. Application-assigned IDs are also an option

Another design is assigning an immutable key at object creation, such as UUID:

```java
@Id
@Column(name = "id", nullable = false, updatable = false)
private UUID id;
```

If the application assigns a UUID before persist and guarantees immutability, identity depends less on the database. However, you must design constructors/factories, column lengths/types, indexes, ID passing, and legacy data handling accordingly. Never assign an ID manually while keeping `@GeneratedValue(strategy=IDENTITY)` and assuming the provider will accept it.

### 8.4. Why not blindly rely on AUTO?

`GenerationType.AUTO` lets the provider pick a suitable key generation method. With `TABLE_PER_CLASS`, the actual choice can depend on dialect/provider, and you should not assume it will use a shared sequence as desired by the system.

If a shared ID range is an architectural constraint, declaring the generator explicitly and checking the schema makes control much easier.

## 9. How does EntityManager manage identity and lifecycle?

Even though each subtype is stored in its own table, `Car` and `Motorcycle` are still JPA entities. They follow standard persistence states:

```text
new/transient
    |
    | em.persist(...)
    v
managed
    |
    | flush / commit
    v
data resides in concrete table
    |
    | em.detach(...) / em.close()
    v
detached
```

### 9.1. Finding by subtype

```java
Car car = em.find(Car.class, carId);
Motorcycle motorcycle = em.find(Motorcycle.class, motorcycleId);
```

These are lookups with a known entity type, typically able to directly query the corresponding subtype table.

### 9.2. Finding via parent type

When using the parent entity type `Vehicle`, providers supporting TABLE_PER_CLASS can perform polymorphic queries/lookups. Because rows reside across multiple tables, lookups via the root are generally more complex. Do not rely on a non-existent `vehicles` table name.

In the application, if the subtype is already known from business logic or the API, calling `em.find(Car.class, id)` can be simpler than resolving the subtype via the root.

### 9.3. Updating inherited attributes

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

try {
    Car car = em.find(Car.class, carId);

    if (car == null) {
        throw new IllegalArgumentException("Car not found");
    }

    car.rename("Sedan A - updated");
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw failure;
}
```

`rename` is defined in `Vehicle`, yet the SQL updates the **`cars` table**:

```sql
UPDATE cars
SET display_name = ?, version = ?
WHERE id = ? AND version = ?;
```

This SQL illustrates optimistic locking semantics; actual syntax, field order, and version values depend on the provider. `@Version` is placed on the parent class, yet the version column is present in each concrete table.

### 9.4. Deleting a subtype

```java
Car car = em.find(Car.class, carId);

if (car != null) {
    em.remove(car);
}
```

After successful flush/commit, the corresponding row in `cars` is deleted. There is no parent row in `vehicles` to delete alongside it. However, other FKs/associations may block deletion if references still exist without an appropriate cascade policy.

### 9.5. Do not use Java casting to "change subtype" of a row

Suppose the application wants to turn a Car into a Motorcycle. This **is not** a simple field update operation:

```java
Vehicle vehicle = em.find(Car.class, id);

// Cannot turn a managed Car instance
// into a Motorcycle instance just via cast or setter.
```

In TABLE_PER_CLASS, the two types have **different tables**. If the business truly permits changing types, you usually must design a workflow to create a new entity of the new type, migrate data and links, handle identity/history, and delete/lock the old entity within a transaction. This differs from changing an attribute like `displayName`.

## 10. Associations pointing to the parent type: foreign key limitations

This is one of the hardest problems of `TABLE_PER_CLASS`.

Suppose you want to add a `MaintenanceRecord` entity with an attribute:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
private Vehicle vehicle;
```

In the domain, this makes sense: a maintenance record can belong to a Car **or** a Motorcycle. But in the database, which table must the `maintenance_records.vehicle_id` column reference?

```text
maintenance_records.vehicle_id
       |
       +----> cars.id          ?
       |
       +----> motorcycles.id   ?
```

RDBMSs normally require a `FOREIGN KEY` constraint to point to **one specific target table**. There is no shared `vehicles` table for a standard FK to reference all subtypes.

### 10.1. Practical consequences

- A polymorphic association to the root may be supported by the provider at the ORM level, yet a **standard database FK constraint** to multiple concrete tables cannot be expressed as a simple FK.
- Hibernate or other providers may use complex SQL, unions, or proprietary strategies for polymorphic associations.
- Manually creating a table with a `vehicle_id` column without a FK validating the target type weakens referential integrity guarantees.
- If subtype tables use overlapping IDs, a single `vehicle_id` column becomes even more ambiguous.
- A model needing many associations to the root generally fits TABLE_PER_CLASS less well than a model with a **shared parent table**.

### 10.2. Design options

**Option A — Switch to JOINED**

Keep a `vehicles` table holding shared IDs so tables like `maintenance_records` can FK to `vehicles(id)`. Subtypes store their own fields in child tables.

**Option B — Switch to SINGLE_TABLE**

All Vehicles reside in one table with a discriminator. A single FK points to `vehicles(id)`, though the table has columns relevant only to individual subtypes.

**Option C — Relationship to a specific subtype**

If MaintenanceRecord only applies to Car, declare `@ManyToOne Car` and FK to `cars(id)`. Do not use polymorphism when the domain only needs one subtype.

**Option D — Controlled custom reference model**

If forced to keep separate concrete tables, the application can use a shared identity registry table, or a provider-specific polymorphic reference mechanism. This option requires designing transactions/constraints and is usually less portable; do not choose it just to avoid changing the inheritance strategy.

**Principle:** if DB-level FKs from multiple modules to a superclass are an important requirement, `JOINED` or `SINGLE_TABLE` is usually more convenient than `TABLE_PER_CLASS`.

## 11. Comparing the three JPA entity inheritance strategies

JPA typically presents three main strategies:

- `InheritanceType.SINGLE_TABLE`
- `InheritanceType.JOINED`
- `InheritanceType.TABLE_PER_CLASS`

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Number of tables in hierarchy | One table | Parent table + child tables | One table per concrete entity |
| Shared field data | Once in shared table | Once in parent table | Repeated in each concrete table |
| Specific field data | Subtype columns in shared table | Subtype table | Subtype table |
| Subtype distinction | Discriminator | JOIN/metadata, depending on mapping | Concrete table/UNION |
| Reading one subtype | Usually one table | Usually JOIN parent + child | Usually one concrete table |
| Polymorphic read on root | Usually one table | May need JOINing subtypes | Usually must combine multiple tables/UNION |
| Columns inapplicable to other subtypes | Potentially many NULL columns | Few inapplicable columns | No columns from other subtypes needed |
| Adding a shared field | One table | One parent table | Every concrete table |
| FK from another table to root | Convenient | Convenient | Hard to have standard FK to multiple tables |
| Global UNIQUE on shared field | Easy to place on one table | Easy to place on parent table | Not automatically guaranteed cross-table |
| Risk of complex polymorphic SQL | Usually low | Moderate, depending on hierarchy | Higher with many subtypes |
| When suitable | Frequent polymorphic reads; classification columns acceptable | Need normalization and clear root FKs | Relatively independent subtypes, subtype-focused reads |

### 11.1. When to choose SINGLE_TABLE?

Suitable when polymorphic queries are very frequent and a single primary data table is desired. For instance, multiple notification types displayed together in one timeline.

In return, subtype-only columns may need to remain nullable, and subtype-specific constraints need careful design.

### 11.2. When to choose JOINED?

Suitable when the domain has clear shared identity, many associations pointing to the root, and normalized shared fields are desired. One root table supports shared constraints and FKs.

In return, reading a full subtype usually needs a JOIN, and deep hierarchies can create complex queries.

### 11.3. When to choose TABLE_PER_CLASS?

Better suited when subtypes are relatively independent, demand for type-specific queries is high, polymorphic associations to the root are few, and duplicating shared column structures is acceptable.

In return, root queries may require UNIONing multiple tables, migrations of shared fields must apply multiple times, and cross-table constraints are hard to express.

**No strategy is optimal in every context.** The choice depends on how data is accessed and which constraints must be guaranteed at the database layer.

## 12. TABLE_PER_CLASS differs from @MappedSuperclass

Both models can produce **concrete tables containing shared columns**, yet JPA semantics differ greatly.

### 12.1. @MappedSuperclass

```java
@MappedSuperclass
public abstract class VehicleBase {

    @Id
    private Long id;

    private String assetCode;
}

@Entity
@Table(name = "cars")
public class Car extends VehicleBase {
    // ...
}

@Entity
@Table(name = "motorcycles")
public class Motorcycle extends VehicleBase {
    // ...
}
```

`VehicleBase` is a place to share mapping metadata and code, **not an entity type**. Consequently:

- Cannot query `select v from VehicleBase v` like querying a root entity.
- Cannot use `EntityManager.find(VehicleBase.class, id)` like finding an entity.
- No standard JPA entity inheritance polymorphism on VehicleBase.
- Having two tables sharing `id`/`assetCode` columns is merely mapping reuse.

### 12.2. @Entity + TABLE_PER_CLASS

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Vehicle {
    @Id
    private Long id;
}
```

`Vehicle` is an **entity root** and subtypes belong to the same entity hierarchy. The provider can execute polymorphic queries on the root by combining concrete tables.

| Question | @MappedSuperclass | TABLE_PER_CLASS with @Entity root |
|---|---|---|
| Is the parent class an entity? | No | Yes |
| Are field mappings inherited? | Yes | Yes |
| Does an abstract root have its own table? | No | Usually no |
| Polymorphic root queries? | No | Yes, per provider support |
| Associations to root as entity target? | No | Mappable in ORM, though DB FKs are difficult |
| Has an entity inheritance strategy? | No | Yes |

If you only want to **reuse fields** without needing a polymorphic root type, `@MappedSuperclass` is usually simpler. If you need a real root participating in JPQL or association models, you must use an entity hierarchy and still choose the right inheritance strategy.

## 13. Discriminator and TYPE: do not confuse with SINGLE_TABLE

With `SINGLE_TABLE`, a discriminator column distinguishes which subtype a row belongs to within **one shared table**:

```text
vehicles:
  id | dtype | asset_code | seat_count | engine_cc
```

With `TABLE_PER_CLASS`:

```text
cars:
  id | asset_code | seat_count

motorcycles:
  id | asset_code | engine_cc
```

The entity type is usually known from the **concrete table holding the row**, so a physical discriminator column is not strictly required.

The provider can generate a **synthetic type-discriminating column in SQL UNION** to instantiate the right Java class; this column does not imply a `dtype` column exists in each table. Thus, do not assume you must place `@DiscriminatorColumn` or `@DiscriminatorValue` the same way as in a SINGLE_TABLE design.

If migrating an old hierarchy from SINGLE_TABLE to TABLE_PER_CLASS, you must review DDL, discriminator data, how rows migrate, and query SQL, rather than merely changing the enum value in `@Inheritance`.

## 14. Performance implications

### 14.1. Advantage: subtype-specific queries

```java
List<Car> cars = em.createQuery(
    "select c from Car c", Car.class
).getResultList();
```

If most requests concern only `Car`, reading the `cars` table with all columns is straightforward. No JOIN with a parent table is needed to fetch `assetCode`, `displayName`, and `seatCount`.

### 14.2. Drawback: multi-branch polymorphic queries

When subtypes grow from 2 to 30:

```text
select v from Vehicle v
    |
    +-- cars
    +-- motorcycles
    +-- trucks
    +-- bicycles
    +-- ...
    +-- 30 concrete tables
```

The combined SQL can become very long, must align data types across branches, and performs sorting/aggregation over the merged result set. Combined with pagination, indexes, and concurrency, polymorphic query costs can be substantial.

Not every query necessarily costs the same: the database optimizer may apply predicate pushdown, pruning, or other plans depending on query conditions. Still, **the multi-table structure is a cost to consider upfront**.

### 14.3. Adding a subtype alters many root queries

When adding:

```java
@Entity
@Table(name = "trucks")
public class Truck extends Vehicle {
    // ...
}
```

the provider must account for the new subtype in polymorphic queries on `Vehicle`. Adding the `trucks` table affects not just code using `Truck`, but can also affect statistics, query plans, and response times of every screen querying mixed Vehicle lists.

### 14.4. Indexes and table statistics

If subtype queries often search by `assetCode`:

```sql
CREATE INDEX idx_cars_asset_code
    ON cars (asset_code);

CREATE INDEX idx_motorcycles_asset_code
    ON motorcycles (asset_code);
```

With TABLE_PER_CLASS, similar indexes must be considered **on each concrete table**. There is no single shared index on a root table because no root table exists.

If root queries frequently sort by `displayName`, measure whether child table indexes are used effectively by the optimizer during UNION/ORDER BY. Do not guess that having an index on each table ensures polymorphic queries will always be fast.

### 14.5. Optimize by asking about the use case first

Important questions:

- Are 90% of queries for a specific `Car` or polymorphic `Vehicle`?
- How many subtypes will exist in the next few years?
- Are shared fields frequently added to the root?
- Is pagination over millions of records across multiple subtypes needed?
- Are there many relations to the superclass from other modules?
- Must business code uniqueness be guaranteed across tables?
- Does the database/provider generate good query plans with UNION?

The answers provide a more grounded basis for choosing a strategy than seeing an easy-to-read subtype table and picking TABLE_PER_CLASS.

## 15. Schema migration and hierarchy evolution

### 15.1. Adding a field on the root

Suppose we add an attribute:

```java
@Column(name = "registered_at")
private LocalDate registeredAt;
```

to `Vehicle`. With TABLE_PER_CLASS, every concrete table needs the `registered_at` column:

```sql
ALTER TABLE cars
ADD COLUMN registered_at DATE;

ALTER TABLE motorcycles
ADD COLUMN registered_at DATE;
```

If the field is required, the migration must also backfill existing data before adding `NOT NULL`, or supply an appropriate default. You cannot just add a column to a non-existent root table.

### 15.2. Adding a new subtype

Adding `Truck` will require:

1. Creating class `Truck extends Vehicle` with `@Entity`.
2. Creating table `trucks` containing **all shared columns** from Vehicle plus Truck-specific fields.
3. Using the **same ID generation policy** to avoid collisions.
4. Adding indexes/constraints compatible with the other tables.
5. Updating queries, API serialization, and business rules if there is subtype-specific handling.
6. Verifying polymorphic JPQL queries, as the result type set expands.
7. Testing schema migrations across all deployment environments.

Even if the application uses auto-generated schemas in test environments, you still need to understand the changes required in production migrations.

### 15.3. Removing a subtype

When a Vehicle type is no longer supported, do not immediately delete the class or table if historical data and associations to it still exist. Decide whether to archive, make read-only, migrate to another subtype, or use a separate history model.

This reinforces that inheritance mapping is a **long-term storage structure decision**, not merely a way to reduce Java code duplication.

### 15.4. Changing inheritance strategy is not a simple annotation edit

For example, switching from TABLE_PER_CLASS to JOINED:

- Requires creating a `vehicles` table and moving shared columns from each concrete table into it.
- Requires ensuring IDs across the whole hierarchy are consistent.
- Requires creating PK/FK between parent and subtype tables.
- Requires migrating existing data and old associations.
- Requires testing integrity, migration rollback, and query performance.

Therefore, choose the strategy based on how the domain will evolve, rather than solely on tiny initial sample data.

## 16. Equality, hashCode, and IDs on inherited entities

`Vehicle` is an entity, not a value object. Two `Car` objects with the same name are not necessarily the same entity; a `Car` and a `Motorcycle` with the same `assetCode` should also not be assumed to be the same entity.

If the application needs to compare entity identity across two persistence contexts, `equals()/hashCode()` must be designed carefully:

- An ID assigned by a database or sequence may initially be `null`.
- Two distinct transient entities must not be treated as equal just because both have `id == null`.
- The hash should not change once an entity is inside a `HashSet`.
- **Entity type** must be handled consistently with the hierarchy and provider proxies.
- Do not arbitrarily include lazy associations or mutable business fields in the hash.

A common mistake:

```java
@Override
public int hashCode() {
    return Objects.hash(getId());
}
```

When a new entity is added to a `Set` before `persist`, its ID changes from null to a value, changing the hash and potentially breaking lookups. In a hierarchy, equality policy should clarify **whether IDs are meaningful across the entire hierarchy or per subtype**, while ensuring a symmetric contract consistent with proxies.

There is no JPA mandate that every entity must override `equals/hashCode`. If only Java reference identity within a single persistence context is needed, default `Object.equals/hashCode` may suffice. Make the choice based on how entities are used in Sets, Maps, detached graphs, and business relationships.

## 17. Optimistic locking with inherited @Version

In the example, `Vehicle` has:

```java
@Version
@Column(name = "version", nullable = false)
private long version;
```

When a Car is managed, its `version` resides in `cars`. When a Motorcycle is managed, its version resides in `motorcycles`. The provider uses version to detect certain concurrent updates on the same entity.

Example:

```text
Transaction A reads Car#1, version=3
Transaction B reads Car#1, version=3

A changes displayName, commits -> version=4

B changes seatCount, commits
  -> version has changed
  -> may receive OptimisticLockException
```

This resembles other inheritance strategies, except the version column **is repeated in each concrete table**.

If the system has bulk JPQL/SQL operations or triggers modifying data directly, remember they may bypass the full entity lifecycle and version tracking of normal managed entity updates. Apply an appropriate locking policy for those write paths.

## 18. Common mistakes and misconceptions

### 18.1. Thinking TABLE_PER_CLASS creates a parent table and child tables

That describes `JOINED`, not TABLE_PER_CLASS. With an abstract root and one table per concrete subtype, the root usually has no physical table.

### 18.2. Putting @Entity only on subclasses, forgetting the root is an entity

If you want to query `Vehicle` polymorphically, the root must be a mapped entity type. `@MappedSuperclass` only reuses metadata and does not provide an entity root for JPQL.

### 18.3. Using independent IDENTITY per table

If both Car#1 and Motorcycle#1 exist, polymorphic workflows and associations to Vehicle can run into identification issues. Hibernate TABLE_PER_CLASS is generally incompatible with identity generators. Choose a shared ID assignment mechanism like a sequence or application-managed ID, and verify the schema.

### 18.4. Forgetting to create the sequence or using the wrong sequence name

Mapping:

```java
@SequenceGenerator(
    name = "vehicle_id_generator",
    sequenceName = "vehicle_id_seq"
)
```

must match an accessible sequence in the database. `name` is the generator name on the JPA side, whereas `sequenceName` is the physical sequence name. The two attributes do not play the same role.

### 18.5. Believing @Column(unique=true) on the root guarantees hierarchy-wide uniqueness

With TABLE_PER_CLASS, a unique constraint created on each concrete table cannot automatically enforce uniqueness **between tables**. If `assetCode` needs global uniqueness, another database mechanism must be designed.

### 18.6. Assuming root queries read only one table

`select v from Vehicle v` may combine multiple concrete tables. As the number of subtypes grows, polymorphic queries can become costlier than subtype queries.

### 18.7. Assuming subtypes do not need inherited columns

`Car extends Vehicle` inherits `assetCode`/`displayName` and persistent fields, so the `cars` table must contain columns for them. If a migration only creates `cars(id, seat_count)`, the mapping will not match.

### 18.8. Thinking a standard FK can point from another table to the root without a root table

Traditional relational FKs need a single target table. When each subtype sits in its own table, there is no `vehicles(id)` to reference. Architecture for links to the root must be evaluated as soon as you choose the strategy.

### 18.9. Using @DiscriminatorColumn as if it were SINGLE_TABLE

Discriminators are a key mechanism of SINGLE_TABLE; with TABLE_PER_CLASS, subtypes are distinguished via tables and/or synthetic SQL generated by the provider. Do not manually create `dtype` in every table just because `@Inheritance` is present.

### 18.10. Overlooking migrations when adding a shared field

Every new shared field may require adding a column to every concrete table. If a migration misses one table, querying or persisting that subtype can fail when accessing it.

### 18.11. Using one giant polymorphic query to paginate all subtypes

UNION, sorting, and pagination can incur high overhead. When workloads mainly access specific subtypes, subtype queries are easier to optimize.

### 18.12. Assuming @Inheritance handles all provider differences

Behaviors such as generated-ID strategies, polymorphic associations, JPQL TREAT, and SQL UNION can differ by implementation. Verify provider/version support before designing a system heavily reliant on these features.

## 19. Practice: proving TABLE_PER_CLASS behavior on a database

This lab should be run with a JPA provider supporting the strategy, such as Hibernate ORM, on H2 for learning or the relational database used in your project.

### Part A — Creating the hierarchy and schema

1. Create an abstract `Vehicle` entity with `@Inheritance(TABLE_PER_CLASS)`.
2. Create `Car` and `Motorcycle` with `@Entity` and separate `@Table`s.
3. Declare a shared sequence for IDs.
4. Create a migration with `cars`, `motorcycles`, and `vehicle_id_seq`.
5. Enable SQL logging in the learning environment.
6. Run the app and verify **no `vehicles` table is needed** with this abstract root model.
7. Confirm both tables have `asset_code`, `display_name`, and `version`.

### Part B — Persisting and querying subtypes

1. Persist one Car and one Motorcycle in the same transaction.
2. Commit and read back the IDs.
3. Call `em.find(Car.class, carId)`.
4. Call `em.find(Motorcycle.class, motorcycleId)`.
5. Observe which tables are queried.
6. Verify IDs were issued from the same source with no duplicates in newly created data.

### Part C — Polymorphic queries

1. Run `select v from Vehicle v`.
2. Record the actual Java types returned.
3. Inspect the SQL and locate the branches combining data from `cars` and `motorcycles`.
4. Compare with `select c from Car c`.
5. Add a condition `where v.assetCode like :prefix` and inspect the query plan.
6. Try sorting/paginating `order by v.assetCode`, recording timing on a sufficiently large dataset.

### Part D — Adding a new subtype

1. Create `Truck extends Vehicle` with field `payloadKg`.
2. Create table `trucks` containing all shared columns and Truck-specific fields.
3. Use the same `vehicle_id_seq` sequence.
4. Persist Truck.
5. Re-run `select v from Vehicle v`.
6. Observe how the polymorphic query changes and results now include Truck.

### Part E — Adding a shared field

1. Add `registeredAt` to `Vehicle`.
2. Try a migration adding the column only to `cars` while forgetting `motorcycles` in a test database.
3. Observe the mismatch if the provider expects the column on Motorcycle.
4. Fix the migration completely across all concrete tables.
5. Write a schema checklist for modifying the root entity in TABLE_PER_CLASS.

### Part F — Optimistic locking

1. Persist a Car with a version.
2. Open two persistence contexts to read the same record.
3. Edit in context A and commit.
4. Edit in context B based on the old version, commit.
5. Observe the optimistic locking conflict according to provider/configuration.
6. Explain why version is stored in `cars`, not a root table.

### Part G — Evaluating associations to the root

1. Design a `MaintenanceRecord` entity with a property linking to Vehicle.
2. Sketch the FK needed in the database.
3. Analyze why one FK column cannot directly reference two concrete tables.
4. Propose using `JOINED` or `SINGLE_TABLE` if DB-level FK integrity protection is needed.
5. Discuss API impact if TABLE_PER_CLASS is retained with custom polymorphic references.

**Lab log:**

| Task | Likely SQL/tables involved | What to observe |
|---|---|---|
| Persist Car | Shared sequence + `cars` | ID and INSERT into Car table |
| Persist Motorcycle | Shared sequence + `motorcycles` | ID and INSERT into Motorcycle table |
| Query Car | `cars` | Specific subtype query |
| Query Vehicle | `cars` and `motorcycles` | Polymorphic SQL, UNION/provider strategy |
| Rename Car | `cars` | UPDATE of inherited field in concrete table |
| Add shared field | All concrete tables | Migration must be complete |
| Add Truck | `trucks` + root query | Expanded hierarchy |
| Large root query | Multiple tables + sort/aggregate | Query plan and timing |
| Delete Car | `cars` | DELETE by subtype entity |

The table above is an observation framework; it does not assert exact SQL run in a specific project. When optimizing, use SQL logs, JDBC metrics, and `EXPLAIN`/execution plans from a real database.

## 20. Design exercise: multi-asset-type system

A company has asset types:

- `Laptop`: asset code, name, CPU/RAM specs.
- `Printer`: asset code, name, pages per minute.
- `OfficeDesk`: asset code, name, dimensions.
- A dedicated screen managing each type.
- An aggregate screen listing all assets.
- Maintenance records can reference any asset type.
- Asset codes must be unique company-wide.
- The system expects to grow from 3 to 20 asset types.

Answer:

1. If using TABLE_PER_CLASS, which tables are needed?
2. Which columns must be repeated in each table?
3. Does `UNIQUE(asset_code)` on each separate table suffice to guarantee global uniqueness?
4. Which SQL strategy might the aggregate query across all assets use?
5. How would a `maintenance_records` table create a FK to polymorphic assets?
6. When adding a shared `purchaseDate` field, how many column migrations are needed?
7. Which part of the problem does a shared sequence or application-assigned ID solve?
8. Among SINGLE_TABLE/JOINED/TABLE_PER_CLASS, which choice fits the maintenance constraints and global uniqueness?
9. If TABLE_PER_CLASS is still chosen, what additional mechanisms are needed to protect data integrity?
10. If there were only type-specific screens and no root associations, how does TABLE_PER_CLASS become more attractive?

This exercise does not demand a single answer. The goal is to show you distinguish **subtype query convenience** from the **cost of polymorphism/foreign keys/shared schemas**.

## 21. Review questions

1. Does `InheritanceType.TABLE_PER_CLASS` create a table for any Java class, or for each concrete entity class?
2. With an abstract root entity, is a root table mandatory?
3. Why do superclass fields appear in the `cars` and `motorcycles` tables?
4. When persisting `new Car(...)`, which table does the SQL INSERT go into?
5. Why is `select v from Vehicle v` usually more complex than `select c from Car c`?
6. How might Hibernate use `UNION ALL` to produce polymorphic results?
7. When adding a new subtype, which queries can be affected?
8. Why can using independent IDENTITY per table cause problems?
9. Which problem does a shared sequence solve, and which constraint does it fail to create automatically?
10. Why does `@Column(unique=true)` on a shared field not automatically create uniqueness across multiple tables?
11. How does `TABLE_PER_CLASS` differ from `JOINED` in table structure and how subtypes are read?
12. Does `@MappedSuperclass` allow JPQL queries on the superclass itself?
13. Why is a foreign key from another table to an abstract root hard to design in TABLE_PER_CLASS?
14. If a field is added to the root, which tables must the migration modify?
15. Is a physical discriminator column needed like in SINGLE_TABLE?
16. Where is inherited `@Version` stored in TABLE_PER_CLASS?
17. What factors make TABLE_PER_CLASS suitable or unsuitable for a real system?

## 22. Technical decision summary

| If the primary requirement is… | Notes on TABLE_PER_CLASS |
|---|---|
| Each subtype has an independent table and dataset | Worth considering |
| Subtype-specific reads dominate | Can be simpler than JOINED for subtype queries |
| Polymorphic root queries are very frequent | Need to evaluate UNION cost across multiple tables |
| Very many subtypes, continuing to grow | Must account for migration and polymorphic SQL costs |
| Shared fields change frequently | Every concrete table needs schema updates |
| FKs from multiple modules point to root | Usually inconvenient due to lacking a shared root table |
| Global UNIQUE needed on shared fields | Needs supplementary mechanism or a different strategy |
| Using generated IDs | Should have a unified generator like a shared sequence |
| Only want field reuse, no entity root needed | Consider `@MappedSuperclass` |
| Need a shared table to hold identity and FKs | Consider `JOINED` |
| Want simple polymorphic queries on one table | Consider `SINGLE_TABLE` |
| Heavy workload | Benchmark on actual provider/database |

### Remember with one diagram

```text
Java:
  @Entity
  @Inheritance(TABLE_PER_CLASS)
  abstract Vehicle
      |
      +--> @Entity Car
      |
      +--> @Entity Motorcycle

Database:
  cars          motorcycles
    id            id
    asset_code    asset_code
    display_name  display_name
    version       version
    seat_count    engine_cc

Generator:
  vehicle_id_seq --> assigns IDs to both tables

Query:
  select c from Car c        --> usually one table
  select v from Vehicle v    --> combines concrete tables

Trade-off:
  + self-contained subtypes; no JOIN to parent table needed
  - repeated columns; schema changes in multiple places
  - polymorphic queries may need UNION
  - cross-hierarchy FKs/global constraints are hard
```

**Final rule:** `TABLE_PER_CLASS` is the strategy mapping **each concrete entity into a table containing all inherited attributes as well**. It excels when subtypes are relatively independent and usually queried separately. Conversely, if the system needs constant polymorphic queries, foreign keys to the superclass, or shared constraints across multiple subtypes, carefully weigh the costs of UNION, ID ranges, duplicated schemas, and relational integrity limits before choosing this strategy.
