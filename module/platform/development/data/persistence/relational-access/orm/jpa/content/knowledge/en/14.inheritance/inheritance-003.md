# Mapping a Hierarchy with SINGLE_TABLE

In object-oriented programming, inheritance allows multiple subclasses to share attributes and behavior from a superclass. For example, a vehicle management system has `Vehicle`, `Car`, and `Truck`: every vehicle has a registration number, while a car has a seat count and a truck has a payload capacity. When storing these objects in a relational database with JPA, we need to choose an **inheritance mapping strategy**.

`InheritanceType.SINGLE_TABLE` is the strategy that stores **all entities belonging to the same hierarchy in a single physical table**. Each row contains the shared columns, the columns dedicated to each subtype, and a **discriminator** column so JPA knows which Java class the row corresponds to.

This lesson in the **Inheritance** chapter of the *Data Persistence Relational Access ORM JPA* topic guides you on how to declare `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)`, use `@DiscriminatorColumn` and `@DiscriminatorValue`, perform polymorphic writes/reads, build a consistent schema, enforce data constraints, and evaluate when a single shared table is a sensible choice.

## 1. Why is inheritance mapping needed?

Consider the Java hierarchy:

```mermaid
classDiagram
    class Vehicle {
        <<abstract>>
        Long id
        String registrationNo
        Long version
        getDescription()
    }
    class Car {
        Integer seatCount
    }
    class Truck {
        BigDecimal maxPayloadKg
    }
    Vehicle <|-- Car
    Vehicle <|-- Truck
```

In Java, `Car` and `Truck` both **are** `Vehicle`, so you can declare:

```java
List<Vehicle> vehicles = List.of(
    new Car("CAR-001", 5),
    new Truck("TRUCK-001", new BigDecimal("3500.00"))
);
```

When working with JPA, we want to persist both object types, then query `Vehicle` and still obtain objects of the right subtype. However, relational databases do not directly have the concept of class inheritance. Therefore, JPA provides mapping strategies; `SINGLE_TABLE` chooses to merge the data into one table.

A shared table can be visualized as:

| id | vehicle_type | registration_no | version | seat_count | max_payload_kg |
|---:|---|---|---:|---:|---:|
| 1 | CAR | CAR-001 | 0 | 5 | NULL |
| 2 | TRUCK | TRUCK-001 | 0 | NULL | 3500.00 |
| 3 | CAR | CAR-002 | 0 | 7 | NULL |

Notable points:

- Both entity types share the **same table** and a **shared ID space**.
- The `vehicle_type` column indicates whether a row is `CAR` or `TRUCK`.
- The `seat_count` column makes sense for `Car` but not for `Truck`.
- The `max_payload_kg` column makes sense for `Truck` but not for `Car`.
- Columns belonging only to one subclass typically must allow `NULL` at the table level, because rows of other subclasses do not use those columns.

## 2. Three main annotations of SINGLE_TABLE

Core syntax using Jakarta Persistence:

```java
@Entity
@Table(name = "fleet_vehicle")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "vehicle_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Vehicle {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;
}
```

Subclass:

```java
@Entity
@DiscriminatorValue("CAR")
public class Car extends Vehicle {
    @Column(name = "seat_count")
    private Integer seatCount;
}
```

Role of each annotation:

| Annotation / attribute | Function |
|---|---|
| `@Entity` on the root class | Brings the root class into the JPA entity hierarchy, even when the class is `abstract`. |
| `@Table(name = "fleet_vehicle")` | Specifies the shared physical table of the hierarchy. |
| `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)` | Maps entities in the hierarchy into the same table. |
| `@DiscriminatorColumn(name = "vehicle_type")` | Configures the column that distinguishes the actual type of a data row. |
| `discriminatorType = DiscriminatorType.STRING` | Discriminator values are strings, rather than `CHAR` or `INTEGER`. |
| `@DiscriminatorValue("CAR")` | Specifies the discriminator column value for a subclass. |
| `@Column(name = "seat_count")` | Maps a subclass-specific attribute into a **column in the same table**. |

When `@Inheritance` is omitted on the root entity, the default entity inheritance strategy according to JPA is `SINGLE_TABLE`. However, **declaring it explicitly** tells readers that the architectural choice is intentional.

When no discriminator is configured, the provider has its own default rules per the specification, typically a column named `DTYPE` with a string-typed discriminator. Choosing clear names and values like `vehicle_type`, `CAR`, `TRUCK` makes the schema easier to understand and reduces risks when renaming classes.

## 3. Complete example: one table for Vehicle, Car, and Truck

The example uses Java 17+, Jakarta Persistence 3.1, and a compatible JPA provider such as Hibernate ORM 6.x. Java directory:

```text
single-table-demo/
├── pom.xml
└── src/
    └── main/
        ├── java/
        │   └── demo/
        │       ├── Vehicle.java
        │       ├── Car.java
        │       ├── Truck.java
        │       └── Main.java
        └── resources/
            └── META-INF/
                └── persistence.xml
```

### 3.1. Root class Vehicle

Create `src/main/java/demo/Vehicle.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.DiscriminatorType;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

import java.util.Objects;

@Entity
@Table(name = "fleet_vehicle")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "vehicle_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Vehicle {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "registration_no",
            nullable = false, unique = true, length = 64)
    private String registrationNo;

    @Version
    @Column(name = "version", nullable = false)
    private Long version;

    protected Vehicle() {
        // No-arg constructor required by JPA.
    }

    protected Vehicle(String registrationNo) {
        Objects.requireNonNull(registrationNo, "registrationNo");
        if (registrationNo.isBlank()) {
            throw new IllegalArgumentException(
                "registrationNo must not be blank");
        }
        this.registrationNo = registrationNo;
    }

    public Long getId() {
        return id;
    }

    public String getRegistrationNo() {
        return registrationNo;
    }

    public abstract String getDescription();
}
```

Explanation:

- `Vehicle` is `abstract`: you cannot instantiate `new Vehicle()`, yet JPA still recognizes it as the root entity of the hierarchy.
- `@Id` and `@GeneratedValue` reside on the root entity; **subclasses inherit the ID** and do not redeclare `@Id`.
- `@Version` is also inherited and provides optimistic locking for entities in the hierarchy.
- `registrationNo` is a shared column, populated for every type of vehicle.
- `getDescription()` is polymorphic behavior in Java; JPA does not turn this method into a column unless explicitly mapped.

Do not declare a separate `@Table` on `Car` or `Truck` in a `SINGLE_TABLE` mapping. All data for these classes resides in the `fleet_vehicle` table.

### 3.2. Subclass Car

Create `src/main/java/demo/Car.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("CAR")
public class Car extends Vehicle {

    @Column(name = "seat_count")
    private Integer seatCount;

    protected Car() {
        // JPA constructor.
    }

    public Car(String registrationNo, int seatCount) {
        super(registrationNo);
        if (seatCount <= 0) {
            throw new IllegalArgumentException(
                "seatCount must be positive");
        }
        this.seatCount = seatCount;
    }

    public Integer getSeatCount() {
        return seatCount;
    }

    public void changeSeatCount(int value) {
        if (value <= 0) {
            throw new IllegalArgumentException(
                "seatCount must be positive");
        }
        this.seatCount = value;
    }

    @Override
    public String getDescription() {
        return "Car " + getRegistrationNo()
            + " with " + seatCount + " seats";
    }
}
```

`@DiscriminatorValue("CAR")` specifies: rows with discriminator `CAR` correspond to the Java class `Car`. The provider reads the shared columns and `seat_count` to build a `Car` object.

The `seatCount` field uses `Integer` because a `TRUCK` row has no value in the `seat_count` column. Requiring `Car` to have a seat count greater than 0 is enforced via constructor/methods, while the schema must use appropriate constraints if the DB itself is to enforce the value.

### 3.3. Subclass Truck

Create `src/main/java/demo/Truck.java`:

```java
package demo;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

import java.math.BigDecimal;
import java.util.Objects;

@Entity
@DiscriminatorValue("TRUCK")
public class Truck extends Vehicle {

    @Column(name = "max_payload_kg",
            precision = 12, scale = 2)
    private BigDecimal maxPayloadKg;

    protected Truck() {
        // JPA constructor.
    }

    public Truck(
            String registrationNo,
            BigDecimal maxPayloadKg) {
        super(registrationNo);
        Objects.requireNonNull(maxPayloadKg, "maxPayloadKg");
        if (maxPayloadKg.signum() <= 0) {
            throw new IllegalArgumentException(
                "maxPayloadKg must be positive");
        }
        this.maxPayloadKg = maxPayloadKg;
    }

    public BigDecimal getMaxPayloadKg() {
        return maxPayloadKg;
    }

    public void changeMaxPayloadKg(BigDecimal value) {
        Objects.requireNonNull(value, "value");
        if (value.signum() <= 0) {
            throw new IllegalArgumentException(
                "maxPayloadKg must be positive");
        }
        this.maxPayloadKg = value;
    }

    @Override
    public String getDescription() {
        return "Truck " + getRegistrationNo()
            + " carrying up to " + maxPayloadKg + " kg";
    }
}
```

`Truck` has its own attribute `maxPayloadKg`. The physical column `max_payload_kg` still belongs to the `fleet_vehicle` table, not a `truck` table.

## 4. Initializing the persistence unit in Java SE

A Java SE application can declare the persistence unit in `src/main/resources/META-INF/persistence.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
             xsi:schemaLocation="
               https://jakarta.ee/xml/ns/persistence
               https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
             version="3.1">

    <persistence-unit name="fleetPU" transaction-type="RESOURCE_LOCAL">
        <provider>org.hibernate.jpa.HibernatePersistenceProvider</provider>

        <class>demo.Vehicle</class>
        <class>demo.Car</class>
        <class>demo.Truck</class>
        <exclude-unlisted-classes>true</exclude-unlisted-classes>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:fleetdb;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>

            <property name="jakarta.persistence.schema-generation.database.action"
                      value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

`<class>` explicitly declares the entities in the hierarchy. `drop-and-create` is only used in learning/test examples because **it can wipe data** every time the persistence unit initializes. In real systems, use migrations and verify the schema before letting the application write data.

An illustrative `pom.xml`:

```xml
<project xmlns="http://maven.apache.org/POM/4.0.0"
         xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
         xsi:schemaLocation="http://maven.apache.org/POM/4.0.0
                             https://maven.apache.org/xsd/maven-4.0.0.xsd">
    <modelVersion>4.0.0</modelVersion>

    <groupId>demo</groupId>
    <artifactId>single-table-demo</artifactId>
    <version>1.0-SNAPSHOT</version>

    <properties>
        <maven.compiler.release>17</maven.compiler.release>
        <project.build.sourceEncoding>UTF-8</project.build.sourceEncoding>
    </properties>

    <dependencies>
        <dependency>
            <groupId>jakarta.persistence</groupId>
            <artifactId>jakarta.persistence-api</artifactId>
            <version>3.1.0</version>
        </dependency>
        <dependency>
            <groupId>org.hibernate.orm</groupId>
            <artifactId>hibernate-core</artifactId>
            <version>6.6.4.Final</version>
        </dependency>
        <dependency>
            <groupId>com.h2database</groupId>
            <artifactId>h2</artifactId>
            <version>2.3.232</version>
        </dependency>
    </dependencies>

    <build>
        <plugins>
            <plugin>
                <groupId>org.apache.maven.plugins</groupId>
                <artifactId>maven-compiler-plugin</artifactId>
                <version>3.13.0</version>
            </plugin>
            <plugin>
                <groupId>org.codehaus.mojo</groupId>
                <artifactId>exec-maven-plugin</artifactId>
                <version>3.4.1</version>
                <configuration>
                    <mainClass>demo.Main</mainClass>
                </configuration>
            </plugin>
        </plugins>
    </build>
</project>
```

The versions are an illustrative set for Java 17 and Jakarta Persistence 3.1; they are not claimed to be the latest releases. Hibernate acts as the JPA provider, and H2 provides the database and JDBC driver.

## 5. Saving and loading polymorphic objects

Create `src/main/java/demo/Main.java`:

```java
package demo;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;
import java.util.List;

public class Main {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("fleetPU");

        try {
            createVehicles(emf);
            printAllVehicles(emf);
            printOnlyCars(emf);
        } finally {
            emf.close();
        }
    }

    private static void createVehicles(EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();

            try {
                tx.begin();

                em.persist(new Car("CAR-001", 5));
                em.persist(new Truck(
                    "TRUCK-001", new BigDecimal("3500.00")));
                em.persist(new Car("CAR-002", 7));

                tx.commit();
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }

    private static void printAllVehicles(
            EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            List<Vehicle> vehicles = em.createQuery(
                "SELECT v FROM Vehicle v ORDER BY v.id",
                Vehicle.class
            ).getResultList();

            for (Vehicle vehicle : vehicles) {
                System.out.println(vehicle.getDescription());
            }
        } finally {
            em.close();
        }
    }

    private static void printOnlyCars(
            EntityManagerFactory emf) {
        EntityManager em = emf.createEntityManager();

        try {
            List<Car> cars = em.createQuery(
                """
                SELECT c
                FROM Car c
                WHERE c.seatCount >= :minimum
                ORDER BY c.id
                """,
                Car.class
            )
            .setParameter("minimum", 5)
            .getResultList();

            System.out.println(
                "Cars with at least 5 seats: " + cars.size());
        } finally {
            em.close();
        }
    }
}
```

Run:

```bash
mvn compile exec:java
```

In a successful sample run, the main output might be:

```text
Car CAR-001 with 5 seats
Truck TRUCK-001 carrying up to 3500.00 kg
Car CAR-002 with 7 seats
Cars with at least 5 seats: 2
```

Additional logs from Hibernate/H2 may appear. Database-assigned ID values may vary with DB state, while table creation and row insertion SQL depend on provider configuration.

### Why does querying Vehicle return both Car and Truck?

In JPQL:

```java
List<Vehicle> list = em.createQuery(
    "SELECT v FROM Vehicle v",
    Vehicle.class
).getResultList();
```

Querying a root entity is **polymorphic** by default: it finds entities of type `Vehicle` **and its subclass entities**. JPA reads the discriminator value on each row to instantiate the right Java class.

Therefore:

```java
for (Vehicle v : list) {
    if (v instanceof Car car) {
        System.out.println("Seats: " + car.getSeatCount());
    } else if (v instanceof Truck truck) {
        System.out.println("Payload: " + truck.getMaxPayloadKg());
    }
}
```

`getDescription()` also performs standard Java polymorphism: a `Car` object calls the implementation in `Car`, and a `Truck` object calls the implementation in `Truck`.

## 6. How do SQL and the discriminator column work?

With `SINGLE_TABLE`, the provider maps the entire hierarchy into **one table**. An equivalent conceptual SQL schema:

```sql
CREATE TABLE fleet_vehicle (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    vehicle_type VARCHAR(24) NOT NULL,
    registration_no VARCHAR(64) NOT NULL UNIQUE,
    version BIGINT NOT NULL,
    seat_count INTEGER,
    max_payload_kg DECIMAL(12, 2)
);
```

Inserted rows might correspond to:

```sql
INSERT INTO fleet_vehicle (
    vehicle_type, registration_no, version, seat_count, max_payload_kg
) VALUES ('CAR', 'CAR-001', 0, 5, NULL);

INSERT INTO fleet_vehicle (
    vehicle_type, registration_no, version, seat_count, max_payload_kg
) VALUES ('TRUCK', 'TRUCK-001', 0, NULL, 3500.00);
```

This SQL **illustrates the mapping meaning**, not an exact capture of Hibernate's SQL. With the IDENTITY strategy, the DB/provider may fetch keys differently; constraint names, column order, and version values also depend on schema generation and the provider.

A query finding all `Vehicle`s in SQL might look like:

```sql
SELECT id,
       vehicle_type,
       registration_no,
       version,
       seat_count,
       max_payload_kg
FROM fleet_vehicle
ORDER BY id;
```

The provider reads `vehicle_type` and picks the right class. Querying specifically for `Car` usually includes a predicate restricting the discriminator:

```sql
SELECT *
FROM fleet_vehicle
WHERE vehicle_type = 'CAR'
  AND seat_count >= ?;
```

This SQL organization is the standout advantage of `SINGLE_TABLE`: **no JOINs between tables of inheritance levels are needed** to construct an entity. However, queries may still need JOINs for **relationships between entities** or business conditions; "SINGLE_TABLE needs no joins" only holds for storing the **inheritance** structure.

## 7. The discriminator is not an ordinary business field

A common misconception is wanting to access `vehicle_type` as a Java attribute:

```java
// The following field is not required in Vehicle:
private String vehicleType;
```

In the example, `@DiscriminatorColumn` tells the provider to use that column to identify the subtype. JPA manages the discriminator through the inheritance mapping; the application does not necessarily declare a modifiable persistent attribute.

**Do not use a business setter to directly switch `vehicle_type` from `CAR` to `TRUCK`** on the same managed entity. The identity and Java class of an existing object do not automatically morph from `Car` into `Truck`. "Changing type" usually requires an appropriate domain/migration model, or creating an entity of the new type and transferring data within a well-designed transaction.

### Choosing discriminator values

Define clear, durable values:

```java
@DiscriminatorValue("CAR")
public class Car extends Vehicle { ... }

@DiscriminatorValue("TRUCK")
public class Truck extends Vehicle { ... }
```

If `@DiscriminatorValue` is omitted, the provider may use the entity name or a default value depending on configuration/type. When renaming a class, entity name, or refactoring packages, the default can cause old data to stop matching if not migrated. Explicit values like `CAR`/`TRUCK` decouple schema semantics from Java class names.

### STRING, CHAR, and INTEGER

`@DiscriminatorColumn` supports the discriminator types defined in `DiscriminatorType`. Using `STRING` is usually clear when inspecting data and stable when adding new types; `INTEGER` can be compact but requires managing the meaning of numeric codes; `CHAR` restricts values to a single character. Choose based on schema and migration requirements, not just storage bytes.

## 8. Querying subtypes distinctly with TYPE and TREAT

JPA provides mechanisms to work with hierarchies in JPQL without directly mentioning the discriminator column.

### 8.1. Querying all subtypes

```jpql
SELECT v
FROM Vehicle v
ORDER BY v.registrationNo
```

Results can contain both `Car` and `Truck` under the `Vehicle` return type.

### 8.2. Querying a subclass directly

```jpql
SELECT c
FROM Car c
WHERE c.seatCount >= :minSeats
```

`Car` is an entity class, so JPQL can reference it directly. The provider restricts results to the matching entity type.

### 8.3. Filtering by type with TYPE

```jpql
SELECT v
FROM Vehicle v
WHERE TYPE(v) = Car
```

`TYPE(v)` is an expression denoting the entity type in JPQL. Comparing against `Car` filters to a specific type without tying the query to the database discriminator string `'CAR'`.

In application code, this query can be used as:

```java
List<Vehicle> carsAsVehicles = em.createQuery(
    "SELECT v FROM Vehicle v WHERE TYPE(v) = Car",
    Vehicle.class
).getResultList();
```

If logic only needs `Car` and its fields, querying `FROM Car` directly is usually more readable.

### 8.4. TREAT to access subclass attributes

`TREAT` allows using a root entity path as a subtype when needed:

```jpql
SELECT v
FROM Vehicle v
WHERE TREAT(v AS Car).seatCount >= :minSeats
```

This example means: among `Vehicle`s, treat as `Car` and filter by `seatCount`. In queries with many associations and complex polymorphic conditions, `TREAT` is useful; for queries fetching only cars, `SELECT c FROM Car c` is simpler.

The semantics of `TREAT` are defined by JPA, though exact SQL and support for complex expression forms depend on the provider/version. When optimizing, inspect the generated SQL and execution plan.

## 9. Why must subtype-specific columns usually be nullable?

This is the most important data trade-off of `SINGLE_TABLE`.

If `seat_count NOT NULL` is placed on the `fleet_vehicle` table, `TRUCK` rows (which have no seat count in the model) cannot be inserted. If `max_payload_kg NOT NULL` is set, `CAR` rows cannot be inserted.

Hence:

```sql
seat_count INTEGER NULL,
max_payload_kg DECIMAL(12,2) NULL
```

However, we still want business rules:

- Every `CAR` row must have `seat_count > 0`.
- Every `TRUCK` row must have `max_payload_kg > 0`.
- `CAR` rows must not use `max_payload_kg`.
- `TRUCK` rows must not use `seat_count`.

### Using a discriminator-dependent CHECK constraint

An illustrative constraint on a DB supporting `CHECK` correspondingly:

```sql
ALTER TABLE fleet_vehicle
ADD CONSTRAINT ck_vehicle_type_fields
CHECK (
    (
        vehicle_type = 'CAR'
        AND seat_count IS NOT NULL
        AND seat_count > 0
        AND max_payload_kg IS NULL
    )
    OR
    (
        vehicle_type = 'TRUCK'
        AND max_payload_kg IS NOT NULL
        AND max_payload_kg > 0
        AND seat_count IS NULL
    )
);
```

This constraint protects **database invariants**, even when JDBC, batch jobs, or tools outside JPA write to the table. Subtypes added later must be added to the `CHECK` rule via migration before writing new data.

How to declare it:

```java
@Column(name = "seat_count")
private Integer seatCount;
```

do not set `nullable = false` on subclass-specific fields, because when schemas are merged, `NOT NULL` across the whole table conflicts with other subtypes. Validation in constructors/methods enforces rules in application code, while discriminator-based constraints help enforce data integrity in the DB.

**Note:** Bean Validation's `@NotNull` on a subtype field can be useful if a validation provider is integrated, but it does not automatically replace a proper SQL constraint and you must check when validation is invoked. Do not rely on it to assume the table-wide column can be `NOT NULL`.

### Is NULL for other subtypes a bug?

No. `NULL` values in unrelated columns are an **expected design consequence** of single-table inheritance. Issues only arise when NULL violates a rule of the **subtype itself** or when too many sparse columns make the table unwieldy.

## 10. Performance of SINGLE_TABLE

### 10.1. Strength: polymorphic queries with fewer inheritance JOINs

With the `Vehicle → Car / Truck` hierarchy, information to instantiate every entity resides on `fleet_vehicle`. Root queries can read the entire hierarchy from one table, reducing JOINs across inheritance levels compared to `JOINED`.

This is especially helpful when frequently:

- Fetching mixed lists of multiple entity types.
- Paginating objects by shared attributes.
- Looking up by primary key regardless of subtype.
- Running simple reporting queries using shared columns.

However, fewer JOINs **does not automatically mean faster across every workload**. A huge shared table, many sparse columns, and unsuitable indexes can still produce slow queries.

### 10.2. Weakness: one table grows in width and volume

Suppose a hierarchy has 30 subtypes, each adding 15 distinct fields. The shared table could have hundreds of columns, most of which are `NULL` in most rows.

Consequences depending on the DB engine:

- Complex metadata/schema and migrations.
- Table and indexes can be hard to optimize per subtype.
- Whole-table queries may have to process many columns or wide records.
- Different business domains share one physical table, increasing resource contention on the shared table/indexes.
- DDL changes for a subtype can affect operations across the entire hierarchy.

`NULL` values do not necessarily occupy the full size of a non-null value on every database; actual cost must be evaluated per engine, column types, and workload.

### 10.3. Indexing by discriminator and subtype attributes

For frequent queries:

```sql
SELECT id, registration_no, seat_count
FROM fleet_vehicle
WHERE vehicle_type = 'CAR'
  AND seat_count >= 5
ORDER BY id;
```

You can consider an index:

```sql
CREATE INDEX idx_vehicle_type_seats
    ON fleet_vehicle(vehicle_type, seat_count);
```

On PostgreSQL, there is also a specialized **partial index** example:

```sql
CREATE INDEX idx_car_seats
    ON fleet_vehicle(seat_count)
    WHERE vehicle_type = 'CAR';
```

A partial index contains only `CAR` rows, which can be useful when data volume is large and subtype queries repeat frequently. However, not every DB supports this syntax; and adding indexes increases write overhead. Use `EXPLAIN`/`EXPLAIN ANALYZE` to verify choices on realistic data.

### 10.4. Querying DTOs instead of loading all attributes

If an endpoint only displays registration number, type, and ID, there is no need to load full managed entities with every subtype field. Example JPQL fetching shared attributes:

```java
public record VehicleSummary(Long id, String registrationNo) {}
```

```java
List<VehicleSummary> result = em.createQuery(
    """
    SELECT new demo.VehicleSummary(v.id, v.registrationNo)
    FROM Vehicle v
    ORDER BY v.id
    """,
    VehicleSummary.class
)
.setMaxResults(50)
.getResultList();
```

Projections fetch only needed columns, reducing the number of entity objects created in the persistence context. If the UI needs the concrete type, consider using `TYPE(v)` in the query or building a specialized DTO; check provider mappings when converting an entity type into a representational API value.

## 11. Primary key constraints and referencing relationships

### Unified primary key across the hierarchy

`Car` and `Truck` share the `fleet_vehicle.id` column. Two entities of two different subtypes **cannot** have the same ID in this table if the PK constraint works properly.

This means:

- No need to create a separate sequence/identity for each subtype when using a shared PK.
- `em.find(Vehicle.class, id)` can return the right subtype.
- `em.find(Car.class, id)` only makes sense if the ID actually belongs to type `Car`; if the row has discriminator `TRUCK`, it cannot be interpreted as a valid `Car`.
- Foreign keys to `Vehicle` can reference the same `fleet_vehicle` table without distinguishing subtype upfront in the FK structure.

### Relationship to the root entity

Example `MaintenanceRecord` entity referencing any vehicle:

```java
@Entity
@Table(name = "maintenance_record")
public class MaintenanceRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "vehicle_id", nullable = false)
    private Vehicle vehicle;

    @Column(name = "notes", nullable = false)
    private String notes;

    protected MaintenanceRecord() {}
}
```

This snippet focuses on the relationship, without full constructors/methods. The `maintenance_record.vehicle_id` column points to `fleet_vehicle.id`; a record can reference either a car or a truck. The provider instantiates the right subclass when accessing `vehicle` based on the discriminator.

If the domain **only allows referencing `Car`**, using a Java mapping to `Car` does not automatically make the DB FK check the discriminator. Standard FKs only know tables/keys, not subtypes; additional constraints/triggers, service workflows, or a different data structure are needed if the DB must enforce subtype restrictions.

## 12. Updating and deleting entities in SINGLE_TABLE

Example loading a `Car` and updating its seat count:

```java
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Car car = em.find(Car.class, carId);
    if (car == null) {
        throw new IllegalArgumentException("Car not found");
    }

    car.changeSeatCount(7);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
```

The provider tracks managed entity state and issues an `UPDATE` to `fleet_vehicle`, with no separate `car` table to update. `@Version` on the root enables optimistic locking for managed entities when performing JPA updates.

With `em.remove(car)`, the provider deletes the corresponding row from the same `fleet_vehicle` table. In a polymorphic hierarchy, cascade removal of **other entity relationships** still depends on their own mappings, not implied merely because subtypes reside in the same table.

### Do not change types by arbitrarily updating discriminator SQL

Suppose there is a `CAR` row with `seat_count=5`. SQL:

```sql
UPDATE fleet_vehicle
SET vehicle_type = 'TRUCK'
WHERE id = ?;
```

can make data invalid because `max_payload_kg` is missing, and also causes a managed `Car` object to go out of sync with the new row shape. Even when updating the proper fields too, switching the actual type is a **migration or separate domain operation**, not a normal Java attribute change.

If the system frequently needs to change vehicle types, consider whether a fixed class hierarchy is the right model; a type/status field within **the same non-inherited entity** might fit better.

## 13. SINGLE_TABLE compared with other strategies

JPA has three basic entity inheritance strategies: `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`. Additionally, `@MappedSuperclass` is a way to reuse mappings, though the annotated class is not a root entity that can be queried polymorphically on its own.

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Schema | One table for the whole hierarchy | Root table and child tables joined by PK | Each concrete entity class has its own table |
| Subtype-specific columns | Same table, usually nullable for other subtypes | In the subtype's own table | Inside each concrete table |
| Polymorphic queries | Usually reads from one table | Usually needs JOINs across levels | May need UNION across concrete tables |
| Single-subtype queries | Filters by discriminator | Reads/joins corresponding class table | Reads the subtype's table |
| Subtype NOT NULL constraints | Needs discriminator-based CHECK or another solution | Easy to place on subtype table | Easy to place on concrete table |
| Adding a subtype | Add discriminator + columns to shared table | Usually add a subtype table | Add a concrete table |
| Primary key | Shared in one table | Child tables use PK linked to root | Cross-table identity management is more complex |
| When suitable | Moderate hierarchy, frequent polymorphic reads, want fewer JOINs | Want normalized schema and subtype-specific constraints | Strongly independent subtypes, few polymorphic queries |

### How is JOINED different?

With `JOINED`, `vehicle` holds ID and registration number, `car` holds `id` + seat count, `truck` holds `id` + payload. Reading all `Vehicle`s may require multiple JOINs to build subtypes. With `SINGLE_TABLE`, all information is together in `fleet_vehicle`.

### How is TABLE_PER_CLASS different?

With `TABLE_PER_CLASS`, each concrete class has a table containing both shared and specific attributes. Polymorphic root queries may require `UNION` across multiple tables. ID generation management and polymorphic query efficiency depend on the provider and database.

### How is MAPPED_SUPERCLASS different?

`@MappedSuperclass` lets child entities inherit metadata such as `@Id` and shared columns, but the mapped superclass itself **is not an entity**: you cannot expect `SELECT v FROM Vehicle v` to return all subtypes if `Vehicle` is only `@MappedSuperclass`. When polymorphic root queries are needed, use proper entity inheritance.

## 14. When is SINGLE_TABLE a good choice?

Consider it when:

1. **Subtypes share most attributes** and have only a few distinct columns.
2. **Polymorphic queries are frequent**: the app often fetches mixed subtype lists by shared attributes.
3. **Many relationships point to the root entity**: you want one table/key for foreign keys to reference.
4. **The hierarchy is not too wide**, with manageable numbers of subtypes and distinct columns.
5. **Fast reads on shared attributes matter**, and index design is not overly complex.
6. **You do not need so many subtype-specific NOT NULL constraints** that CHECKs and migrations become hard to maintain.

Consider `JOINED`, independent entities, or another design if:

- Each subtype has very many distinct fields, making the shared table overly wide and sparse.
- Subtypes have very different evolution schedules/schemas.
- Type-specific data constraints must be guaranteed by separate table structures.
- Updates/queries primarily target individual subtypes and rarely need polymorphic queries.
- The number of subtypes grows rapidly with the business, causing every change to modify the shared table.

No strategy is always faster. Compare schemas, query patterns, indexes, data statistics, and migration costs based on real needs.

## 15. Common mistakes

### Mistake 1: Declaring a separate @Table on a subclass

```java
@Entity
@Table(name = "car")
@DiscriminatorValue("CAR")
public class Car extends Vehicle { ... }
```

In `SINGLE_TABLE`, subclasses must use the **root's table**. Declaring a separate table may be ignored by the provider or cause metadata errors depending on the implementation, and misleads readers about the schema. If each subtype needs its own table, choose the appropriate strategy instead of adding `@Table` on a subclass.

### Mistake 2: Forgetting to register subtypes with the persistence unit

If Java SE config disables class scanning and lists `demo.Vehicle` while omitting `demo.Car`, the provider may not manage `Car`. Register all concrete entities of the hierarchy completely or configure controlled entity scanning.

### Mistake 3: Subtype-specific column made NOT NULL across the whole table

```sql
seat_count INTEGER NOT NULL
```

`TRUCK` rows normally lack `seat_count` and will violate this. Keep the shared column nullable and use a discriminator-based `CHECK` if required specifically for `CAR`.

### Mistake 4: Duplicate discriminators or data mismatch

Two subclasses both having `@DiscriminatorValue("CAR")` creates metadata conflict. Data having discriminator `CAR_OLD` while code only recognizes `CAR` can also make entity loading fail or fail to instantiate the right type. Maintain synchronized discriminator value mappings and migrations.

### Mistake 5: Reading only from a subtype while thinking you read the whole hierarchy

```jpql
SELECT c FROM Car c
```

This query only fetches `Car` objects (and subtypes of `Car` if any exist), not `Truck`. To read the entire hierarchy, use `FROM Vehicle`.

### Mistake 6: Assuming SINGLE_TABLE automatically prevents invalid subtype data

`@DiscriminatorColumn` does not automatically replace all DB `CHECK` rules. If a row has `vehicle_type='TRUCK'` and `max_payload_kg=NULL`, the application can encounter invalid objects unless constraints/validation prevent it.

### Mistake 7: Adding a separate @GeneratedValue on a subclass

In an entity hierarchy, identity is defined at the root. Declaring a separate `@Id`/`@GeneratedValue` for `Car` easily creates conflicting mappings and is incompatible with sharing one table/PK. Configure identity on the root entity.

### Mistake 8: Assuming changing subtype is an update operation

Do not switch `Car` to `Truck` just by editing the discriminator or casting in Java. If the "type" changes frequently, revisit the domain model.

### Mistake 9: Running drop-and-create on a production database

This mode can wipe real data. Switch to migrations (Flyway/Liquibase or equivalent), inspect DDL/indexes/constraints, and separate environment configurations.

### Mistake 10: Believing a shared table always stays small and queries stay fast

As subtypes and fields grow, the table can become wide, full of NULLs, and subject to frequent DDL changes. Optimize with projections, pagination, indexes, query plans; re-evaluate the strategy if the schema outgrows its original goal.

## 16. Migration when adding a new subtype

Suppose the system later adds `Motorbike`, with an `engineCc` attribute. Conceptual process:

1. Add column `engine_cc` to `fleet_vehicle` (allowing `NULL` for rows of other types).
2. Add discriminator `MOTORBIKE` to DB constraints and classification mechanisms.
3. Implement `@Entity @DiscriminatorValue("MOTORBIKE") class Motorbike extends Vehicle`.
4. Ensure persistence unit/entity scanning detects the new subclass.
5. Update related queries, indexes, and validation if any.
6. Run the migration before new code writes the new discriminator, following an appropriate deployment strategy.

An illustrative subclass:

```java
@Entity
@DiscriminatorValue("MOTORBIKE")
public class Motorbike extends Vehicle {

    @Column(name = "engine_cc")
    private Integer engineCc;

    protected Motorbike() {}

    public Motorbike(String registrationNo, int engineCc) {
        super(registrationNo);
        if (engineCc <= 0) {
            throw new IllegalArgumentException(
                "engineCc must be positive");
        }
        this.engineCc = engineCc;
    }

    public Integer getEngineCc() {
        return engineCc;
    }

    @Override
    public String getDescription() {
        return "Motorbike " + getRegistrationNo();
    }
}
```

Appropriate Jakarta Persistence imports are required. This snippet only illustrates the new subclass and does not replace the complete sample code in Section 3.

During rolling deployments, **older** application instances might not understand the `MOTORBIKE` discriminator if reading the shared table after newer instances start writing it. Therefore, schema migrations and code deployments must account for compatibility across application versions. Discriminator values become part of the **data contract** between code and DB.

## 17. Practice exercises

### Exercise 1 — Observing a single table

Run the `Vehicle`–`Car`–`Truck` example with H2 and `SINGLE_TABLE`. Use a DB query tool to inspect the columns, rows, and `vehicle_type` values created. Explain why there is no separate table for `Car` or `Truck`.

### Exercise 2 — Polymorphic queries

Persist two `Car`s and one `Truck`. Compare the results of:

```jpql
SELECT v FROM Vehicle v
```

with:

```jpql
SELECT c FROM Car c
```

Use `instanceof` or the polymorphic method `getDescription()` to explain the actual object types returned.

### Exercise 3 — Filtering by discriminator without writing SQL type columns

Write JPQL `SELECT v FROM Vehicle v WHERE TYPE(v) = Truck`, observe the result list and the SQL generated by the provider. Explain why writing `TYPE(v)` avoids coupling the query to the `vehicle_type` column name.

### Exercise 4 — Enforcing subtype-specific data invariants

Add a `CHECK` in H2 or a test database to prevent `CAR` rows with `seat_count <= 0` or `TRUCK` rows without payload. Try inserting invalid SQL; identify which constraint rejects it.

### Exercise 5 — Adding a subtype

Create `Motorbike` with `engineCc`, discriminator `MOTORBIKE`. Update the schema and queries. Verify `FROM Vehicle` returns motorbikes as well while `FROM Car` does not.

### Exercise 6 — Measuring paginated queries

Create many rows across multiple subtypes, run a paged query fetching shared attributes. Use `EXPLAIN` and SQL logs to see how `registration_no` or `vehicle_type` indexes are used. Compare the entity query with a DTO projection using the same conditions and page size.

### Exercise 7 — Evaluating a strategy switch

Suppose the hierarchy expands to 25 subtypes, each with 30 distinct fields. Build a trade-off table between `SINGLE_TABLE` and `JOINED` regarding sparse columns, polymorphic query joins, NOT NULL constraints, and migration complexity; explain the right choice for two different workloads.

## 18. Self-check questions

1. **How many tables does `SINGLE_TABLE` store the entire hierarchy's data in?** One shared table for the entities in the hierarchy.
2. **What is the discriminator column used for?** Identifying which Java subtype corresponds to each row.
3. **Do you need to declare a separate `@Table` for each subclass?** No. Subclasses use the table defined on the root entity.
4. **Does `FROM Vehicle` return `Car` and `Truck`?** Yes, because querying a root entity in JPA is polymorphic.
5. **Why must `Car`-specific fields usually be nullable in the DB?** Because `Truck` rows live in the same table and have no value for that field.
6. **How do you enforce `seat_count > 0` only for `CAR`?** Combine business validation with a discriminator-dependent constraint in the DB.
7. **Should discriminators depend on Java class names when data must persist long-term?** Usually explicit, stable `@DiscriminatorValue` values should be used to reduce refactoring risks.
8. **Does SINGLE_TABLE always avoid all JOINs?** No. It avoids joins across inheritance levels, yet queries can still join to related entities.
9. **If you want each subtype to have its own table, what should you do?** Consider `JOINED` or `TABLE_PER_CLASS` as required, rather than adding `@Table` to a subclass of SINGLE_TABLE.
10. **Can you turn a `Car` into a `Truck` by editing a subtype field?** No; entity type is determined by class and discriminator; changing types requires appropriate domain/migration design.

**Remember:** `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)` stores an entire entity hierarchy in **one table**, using a **discriminator** to identify the true type of each row. This strategy simplifies polymorphic queries and foreign keys to the root entity, at the trade-off of subtype-specific columns typically being nullable, a potentially wide shared table, and type-specific data constraints needing careful design. Use clear `@DiscriminatorColumn` and `@DiscriminatorValue`, keep discriminators stable across migrations, and choose `SINGLE_TABLE` based on your domain model and actual workload.
