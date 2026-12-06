# Key Generation with SEQUENCE and Configuring `SequenceGenerator` in JPA

## 1. Why Are Primary Keys Auto-Generated?

In applications using **Jakarta Persistence (JPA)**, each entity requires an **identifier** (typically the primary key of a row in a relational table). For instance, every `PurchaseOrder` has a `Long id` property mapped to the `purchase_orders.id` column.

If an application computes keys itself using `MAX(id) + 1`, two concurrent transactions may read the same maximum value and try to insert two records with colliding keys. The database also has to resolve contention on the data table. Self-issuing numbers this way easily leads to concurrency bugs and poor scalability.

A strong option on supporting DBMSs is a **database sequence**: a database object dedicated to issuing numbers according to an increment rule. JPA uses:

- `@Id` to identify the primary key property.
- `@GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "...")` to request identifier generation using the **SEQUENCE** strategy.
- `@SequenceGenerator` to configure the **generator** referenced by `@GeneratedValue`: its name, database sequence name, initial value, and allocation size.

Shortest explicit declaration example:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_pk"
)
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
private Long id;
```

Here, JPA uses the `purchase_order_id_seq` sequence in the database to obtain values for the `id` key. **A sequence only issues numbers; it does not insert rows into the table itself.** The JPA provider remains responsible for issuing the SQL `INSERT` to store the entity.

This lesson focuses on **identifiers and key generation strategies** in JPA. Illustrative code uses the `jakarta.persistence` package; older JPA materials use `javax.persistence` with equivalent APIs. Choose API and provider dependencies consistent with your project's version.

## 2. What Is a Database SEQUENCE?

### 2.1. A Sequence Is a Separate Database Object

A sequence is used by the DBMS to issue numeric values. It is typically declared independently of tables:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;
```

This DDL illustrates syntax commonly accepted by DBMSs that support sequences. Full syntax, value bounds, permissions, caching behavior, and specific keywords may vary across databases.

With PostgreSQL, requesting a number directly looks like:

```sql
SELECT nextval('purchase_order_id_seq');
```

Some other DBMSs have distinct syntax; for example, traditional Oracle uses `purchase_order_id_seq.NEXTVAL`. In JPA applications, Java code does not call `nextval` directly: the provider generates the proper SQL statement for the configured SQL dialect.

Sequences typically have these characteristics:

- **Independent numbering state** separate from table data.
- **Concurrent access support**: multiple sessions or processes can request distinct values.
- **Configurable step size** (`INCREMENT BY`), start value, range, and caching options per database capabilities.
- **Not inherently tied to a single table**: multiple tables can share one sequence if designed that way.
- **Does not mean a contiguous, gapless list of IDs**; rollbacks, caches, connection errors, and block allocations can all introduce gaps.

A `PRIMARY KEY` / `UNIQUE` constraint on the table is still required so the database enforces uniqueness. The sequence **generates numbers**, while the primary key constraint protects **row data integrity**.

### 2.2. Key Generation Flow Through JPA

```text
             Java Application
                  |
                  | new PurchaseOrder(...)
                  | em.persist(order)
                  v
           JPA EntityManager
                  |
                  | Needs to issue identifier
                  v
       SEQUENCE identifier generator
                  |
                  | SQL fetches value from sequence
                  v
             RDBMS sequence
             purchase_order_id_seq
                  |
                  | Returns a number / block of numbers
                  v
        Provider assigns order.id
                  |
                  | INSERT at flush/commit time
                  v
          purchase_orders table
```

With the `SEQUENCE` strategy, the provider can usually know the ID **before executing `INSERT`** because the number comes from a separate sequence. This is a helpful contrast to `IDENTITY`, where the key is typically tied to the row insert operation.

Still, do not write business logic rigidly dependent on **the exact count of sequence SQL queries**, **when the provider flushes**, or **specific ID numbers after restarts**. Those details depend on the provider, optimizer, and actual database sequence state.

## 3. Analyzing `@GeneratedValue` and `@SequenceGenerator`

### 3.1. `@GeneratedValue(strategy = SEQUENCE)`

The `@GeneratedValue` annotation is declared on the identifier property:

```java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
```

Components:

- `@Id`: marks the entity's primary identifier property.
- `strategy = GenerationType.SEQUENCE`: selects database-sequence-based key generation.
- `generator = "purchase_order_pk"`: when declared, specifies the **logical name of the generator** configured via `@SequenceGenerator`.

`@GeneratedValue` is the annotation that **enables the key generation mechanism**. Declaring `@SequenceGenerator` without `@GeneratedValue` will not automatically generate `@Id` via a sequence.

For clear, reusable code, explicitly define a generator instead of relying on provider-chosen default sequence names.

### 3.2. Two Easily Confused Names: `name` and `sequenceName`

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
```

- `name = "purchase_order_pk"` is the **logical name on the JPA side**. This value is referenced by `@GeneratedValue(generator = "purchase_order_pk")`.
- `sequenceName = "purchase_order_id_seq"` is the **sequence name in the database** that the provider will reference.

The two names **do not have to match**. For example:

```text
@Entity PurchaseOrder
      |
      +-- @GeneratedValue(generator = "purchase_order_pk")
                    |
                    +-- @SequenceGenerator(name = "purchase_order_pk")
                                         |
                                         +-- sequenceName =
                                             "purchase_order_id_seq"
                                                     |
                                                     v
                                               Database SEQUENCE
```

If `generator` in `@GeneratedValue` does not match the `name` of a declared generator, the provider may report a missing generator or fall back to an implementation-specific default; do not rely on such fallbacks.

### 3.3. Key Attributes of `@SequenceGenerator`

| Attribute | Meaning | Notes |
|---|---|---|
| `name` | Logical name for `@GeneratedValue` references. | Should be unique and meaningful within the persistence unit. |
| `sequenceName` | Database sequence name to use. | If omitted, JPA/provider applies default naming rules depending on version and config. |
| `schema` | Schema containing the sequence. | Depends on database schema organization and permissions. |
| `catalog` | Catalog containing the sequence. | Not all databases support catalogs identically. |
| `initialValue` | Desired starting value when the provider creates the sequence. | **Defaults to 1**; changing the annotation does not reset an existing sequence. |
| `allocationSize` | Number of identifier values allocated per block/batch by the generator. | **Defaults to 50**; affects optimizers and must align with the actual sequence. |

`@SequenceGenerator` can be placed on the entity class or on the mapped identifier property, depending on how project metadata is organized.

Class-level placement example:

```java
@Entity
@SequenceGenerator(
    name = "order_key_generator",
    sequenceName = "order_key_seq",
    initialValue = 1000,
    allocationSize = 1
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_key_generator"
    )
    private Long id;

    protected PurchaseOrder() {}
}
```

In this snippet, `initialValue = 1000` applies when **creating a new sequence** via an appropriate schema generation mechanism. If `order_key_seq` already exists, the annotation does not guarantee the database will restart it at 1000.

### 3.4. Scope of Generator Names

`@SequenceGenerator(name = ...)` names are managed within the persistence unit metadata scope. Therefore, avoid reusing the same logical name for different generator definitions expecting entity-level annotations to keep them isolated.

Recommended naming:

```text
purchase_order_pk -> purchase_order_id_seq
invoice_pk        -> invoice_id_seq
customer_pk       -> customer_id_seq
```

If you intentionally use **one shared sequence** to generate IDs across multiple entities, you can design it that way, provided you configure it cleanly, avoid generator name conflicts, and understand that issued numbers will interleave across tables.

## 4. Complete Entity Example: Purchase Order Using SEQUENCE

Create a `PurchaseOrder` entity with a `Long` primary key, customer info, and order total:

```java
package com.example.orders;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;

import java.math.BigDecimal;

@Entity
@Table(name = "purchase_orders")
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    initialValue = 1,
    allocationSize = 1
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_pk"
    )
    private Long id;

    @Column(name = "customer_name", nullable = false, length = 120)
    private String customerName;

    @Column(
        name = "total_amount",
        nullable = false,
        precision = 15,
        scale = 2
    )
    private BigDecimal totalAmount;

    protected PurchaseOrder() {
        // No-arg constructor for JPA.
    }

    public PurchaseOrder(String customerName, BigDecimal totalAmount) {
        if (customerName == null || customerName.isBlank()) {
            throw new IllegalArgumentException("Invalid customer name");
        }
        if (totalAmount == null || totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Invalid total amount");
        }
        this.customerName = customerName;
        this.totalAmount = totalAmount;
    }

    public Long getId() {
        return id;
    }

    public String getCustomerName() {
        return customerName;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

Key design choices:

1. `Long` is used for the auto-generated key. New entities typically have `id == null`, distinguishing objects without assigned IDs.
2. Class-level `@SequenceGenerator` keeps ID allocation config readable right beside the entity.
3. `@GeneratedValue(generator = "purchase_order_pk")` references the **exact logical name** of the generator.
4. `sequenceName = "purchase_order_id_seq"` specifies the database sequence that must exist or be created by the provider.
5. `allocationSize = 1` prioritizes simple understanding: fetching each new number via the provider's sequence mechanism without block-allocation optimizations.
6. The `BigDecimal` monetary column maps to `DECIMAL(15,2)` per mapping intent; it is independent of `SEQUENCE` key generation.

The table name `purchase_orders` avoids colliding with SQL keywords like `ORDER` in many DBMSs.

## 5. Database and Persistence Unit Configuration

There are two common ways to prepare sequences and tables: **managing DDL via migrations**, or **letting the provider generate schemas in lab environments**. Do not create the same object from two independent, uncoordinated sources simultaneously.

### 5.1. Pre-Created DDL

An illustrative SQL example for DBMSs supporting corresponding syntax:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE purchase_orders (
    id BIGINT PRIMARY KEY,
    customer_name VARCHAR(120) NOT NULL,
    total_amount DECIMAL(15, 2) NOT NULL
);
```

This is **illustrative** DDL matching the `PurchaseOrder` entity and `allocationSize = 1`.

On some DBMSs, you can add `CACHE`, `MINVALUE`, `MAXVALUE`, `CYCLE`, or `NO CYCLE` when creating a sequence. Consult your specific database's documentation for exact options and semantics.

Special note: the `id` column does not need `IDENTITY` or `AUTO_INCREMENT`. With JPA `SEQUENCE`, the provider **fetches the ID first and passes that ID as the value for the `id` column in the INSERT statement**.

When using migration tools like Flyway or Liquibase, scripts creating sequences and tables should live in migration history and match entity configuration. In production, this is usually a safer way to govern schema changes.

### 5.2. Illustrative `persistence.xml` for Java SE and H2

In a Java SE lab exercise, an in-memory H2 database can be used:

```xml
<!-- src/main/resources/META-INF/persistence.xml -->
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="ordersPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.orders.PurchaseOrder</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:orders;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="sa"/>
            <property name="jakarta.persistence.jdbc.password"
                      value=""/>

            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

This example requires three compatible dependency groups: **Jakarta Persistence API**, a **JPA provider**, and the **H2 JDBC driver**. The `drop-and-create` setting is meant for **test environments**: it drops and recreates schemas, destroying old data.

If you want to use the manual DDL from Section 5.1, set schema generation accordingly (e.g., `none` or omit schema generation), create database objects via migrations, and then boot JPA. Either way, entity configuration and the database sequence must agree on name, increment, and current state.

### 5.3. Sequence in Another Schema

When a database has multiple schemas, you can specify:

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    schema = "sales",
    allocationSize = 1
)
```

The intent is using `sales.purchase_order_id_seq`. If the table also resides in the `sales` schema, configure the table mapping appropriately, such as `@Table(name = "purchase_orders", schema = "sales")`.

Quoted vs. unquoted identifiers, case sensitivity, sequence invocation permissions, and default schemas vary by database. When running in environments with custom schemas, verify the actual object names and the application account's privileges.

## 6. From `new` to `persist`, `flush`, and `commit`

To see how key generation unfolds in a unit of work, consider a Java SE example using a local transaction:

```java
package com.example.orders;

import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

import java.math.BigDecimal;

public class SequenceDemo {

    public static void main(String[] args) {
        EntityManagerFactory emf =
                Persistence.createEntityManagerFactory("ordersPU");

        try {
            EntityManager em = emf.createEntityManager();

            try {
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    PurchaseOrder order = new PurchaseOrder(
                            "An Binh Company",
                            new BigDecimal("1250000.00")
                    );

                    // Before persist: new object, id is usually null.
                    em.persist(order);

                    // Provider obtains ID via SEQUENCE mechanism.
                    // Ensure pending data is synchronized in the transaction.
                    em.flush();

                    Long generatedId = order.getId();
                    System.out.println("Issued ID: " + generatedId);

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
        } finally {
            emf.close();
        }
    }
}
```

Key milestones:

- `new PurchaseOrder(...)` creates a Java object in the *new/transient* state.
- `em.persist(order)` enters the entity into the persistence context. With SEQUENCE, the JPA provider typically retrieves the ID from the sequence when allocating the identifier, possibly before issuing `INSERT`.
- `em.flush()` tells the provider to synchronize pending changes. Flush **does not commit the transaction**.
- `tx.commit()` confirms the transaction; on error, exception handling rolls back if the transaction is active.
- `em.close()` closes the unit-of-work entity manager; `emf.close()` closes the factory at program shutdown.

Do not rely on the ID being `1` on the first run. The actual value depends on whether the sequence already had state, whether other entities/sessions requested numbers, and provider/database allocation mechanics.

In **Jakarta EE using JTA**, the entity manager is typically container-injected via `@PersistenceContext` and transactions are container-managed. In that setup, do not call `em.getTransaction().begin()` inside services. How the generator issues IDs via SEQUENCE remains part of JPA mapping, independent of whether transactions are managed via `RESOURCE_LOCAL` or JTA.

## 7. `allocationSize`: Block Key Allocation

### 7.1. Why Optimize Allocation?

If every new entity required a separate SQL query to fetch a sequence value, an application writing thousands of entities would incur many extra round trips between application and database.

`@SequenceGenerator(allocationSize = N)` supplies a parameter allowing the provider to **optimize ID allocation in batches**. The standard annotation default is **50**; the actual value can be explicitly adjusted in the mapping.

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

A provider with a suitable pooled strategy can query the sequence relatively infrequently, then assign multiple IDs from the allocated block. That can reduce SQL round trips when inserting many entities, especially when combined with JDBC batching.

### 7.2. Comparing `allocationSize = 1` and `allocationSize = 50`

| Configuration | Practical Meaning | Advantages | Trade-offs |
|---|---|---|---|
| `allocationSize = 1` | Allocates single IDs per normal need; no large ID block pooling at JPA level. | Easy to understand and align with an `INCREMENT BY 1` sequence. | More sequence requests when writing very large numbers of entities. |
| `allocationSize = 50` | Provider can manage blocks of ~50 identifiers using its optimization algorithm. | Can reduce sequence hits and raise insert throughput. | Must understand provider algorithm and match DB sequence config; can create larger ID gaps. |

Conceptual diagram, not mandatory SQL logs for every provider:

```text
allocationSize = 1
  persist(A) -> fetch ID from sequence
  persist(B) -> fetch ID from sequence
  persist(C) -> fetch ID from sequence

allocationSize = 50 (provider uses an appropriate pooled mechanism)
  request one value/block from database sequence
       |
       +-- issue IDs for multiple entities from the block
       |
  when block exhausted -> request next value/block
```

**`allocationSize` is not synonymous with database sequence `CACHE`.**

- `allocationSize` is a setting **at the JPA generator/provider layer**.
- `CACHE` is a setting **at the database layer** helping the sequence keep pre-generated values in memory to reduce internal allocation cost.

These two mechanisms operate at different layers and can be used together. A sequence with `CACHE 20` does not automatically mean `allocationSize = 20`.

### 7.3. Aligning `allocationSize` with Sequence Increment

With the illustrative `allocationSize = 1`, corresponding DDL is usually:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;
```

With **Hibernate using its pooled/pooled-lo optimizers**, many setups recommend configuring the database sequence with an increment matching the allocation size, for example:

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 50
)
```

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 50;
```

This is an **illustrative configuration pair for a provider's pooled mechanism**, not an independent SQL rule to copy mechanically across every provider or optimizer. Hibernate may inspect the actual `INCREMENT BY` and fail validation if it disagrees with the mapping; other providers/versions may use different allocation algorithms.

The operational principle is **identify your active provider and optimizer algorithm, then create the sequence according to what that provider supports**. When using an existing sequence, do not just bump `allocationSize` in the annotation while ignoring the database sequence's increment and state.

### 7.4. Why Do ID Gaps Occur?

Suppose a provider reserved a block of IDs in memory. The application stops before consuming the entire block; unused numbers may be skipped. Even without pooling, issued sequence numbers may **not be returned when a transaction rolls back** (typical in PostgreSQL and Oracle).

Thus:

```text
Issued IDs: 101, 102, 103, 107, 108, ...
                         ^^^
                 Gaps are completely possible
```

Never treat gaps as proof of missing records. In JPA design, sequence-generated IDs should be viewed as **technical identifiers**, not continuous business counters.

## 8. Auto-Generated Keys and Transactions: Two Distinct Lifecycles

A transaction can obtain an ID prior to INSERT or prior to commit. If the transaction rolls back, the database discards the row without returning the number fetched from the sequence.

Example scenario:

```text
Transaction T1:
  requests ID = 100
  INSERT purchase_orders(id=100)
  another operation fails
  ROLLBACK

Transaction T2:
  requests ID = 101
  INSERT purchase_orders(id=101)
  COMMIT

Result:
  table has order id=101
  id=100 has no committed record
```

This is normal and **expected** behavior for sequences. You cannot rely on `id` to know how many transactions succeeded, nor use `MAX(id)` as the record count.

If business rules require documents to have **contiguous, gap-controlled numbers** (e.g., invoice numbers under specific legal regimes), design a separate **business document numbering** mechanism with proper issuance, locking, cancellation, and reconciliation workflows. The `SEQUENCE`-generated primary key can still exist alongside it.

### 8.1. Increasing IDs Do Not Guarantee Commit Order

Two concurrent transactions can request IDs in one order and commit in the reverse order:

```text
T1 requests id=501, processes slowly
T2 requests id=502, commits first
T1 commits later
```

Hence, `ORDER BY id` sorts by key value, **not by actual commit time**. If you need sorting by business timestamp, store an appropriate timestamp/ordering attribute and define clear rules for ties.

### 8.2. Sequences and Multi-Instance Concurrency

Database sequences are designed to coordinate value allocation across connections/sessions within the same database. When multiple application instances share one sequence:

- Every instance must use **compatible mappings and generator algorithms**.
- If using pooling, ID blocks must not overlap due to mismatched instance configurations.
- During rollouts of new versions, changing `allocationSize` while older instances are still running can pose risks if algorithms are incompatible.
- The database `PRIMARY KEY` constraint remains the final safeguard.

Never generate IDs by reading the table's maximum value and adding one, even if the application currently appears to run a single instance.

## 9. Comparing `SEQUENCE` with `IDENTITY`, `TABLE`, and `AUTO`

JPA supports multiple key generation strategies, and the right choice depends on database capabilities.

| Strategy | Conceptual Mechanism | Points to Note |
|---|---|---|
| `GenerationType.SEQUENCE` | Fetches identifier from a database sequence. | Requires DB/provider sequence support; enables block allocation optimization and usually knows ID before INSERT. |
| `GenerationType.IDENTITY` | Key generated directly when inserting row, e.g., identity/auto-increment column. | ID usually waits for INSERT; execution can restrict provider batching optimizations. |
| `GenerationType.TABLE` | Uses a dedicated table to store key allocation state. | Works across more databases but adds extra queries/locks on the ID table; consider contention. |
| `GenerationType.AUTO` | Lets provider pick strategy based on database and config. | Less config, though exact behavior/DDL depends on provider, version, and dialect. |

Two declaration examples:

```java
// Using a database sequence:
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "purchase_order_pk"
)
private Long id;
```

```java
// Using an identity column:
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

Both serve primary key generation. **They are not drop-in syntax substitutes** because numbering strategies, schemas, and SQL dispatch timing differ.

### 9.1. Which DBMSs Suit SEQUENCE?

RDBMSs such as PostgreSQL, Oracle, H2, and SQL Server support sequences with varying syntax and usage patterns. Not every DBMS has standalone sequences identically; for example, MySQL commonly relies on `AUTO_INCREMENT` for auto-incrementing identifiers, while MariaDB and others have varying levels of support.

Selecting `SEQUENCE` on an unsupported database or dialect can cause failures during generator bootstrap or ID requests. Verify the dialect and capabilities of the **deployed RDBMS version**, rather than assuming based on "similar-looking" SQL.

### 9.2. Benefits of SEQUENCE for Batch Inserts

With `IDENTITY`, the provider usually must send the row to the database to receive the new key, making it difficult in some setups to defer INSERTs for batching. With `SEQUENCE`, IDs can be fetched upfront and multiple INSERTs placed into a batch, especially with an appropriate `allocationSize`.

This is an **optimization capability**, not a guarantee that changing the annotation to `SEQUENCE` automatically enables batching. It also depends on:

- Provider JDBC batching configuration.
- Transaction boundaries, flush mode, and entity volume.
- The specific ID generator/optimizer mechanism.
- Cascade relationships, foreign keys, and INSERT ordering.
- The actual driver and database.

## 10. Common Ways to Use `@SequenceGenerator`

### 10.1. Generator Declared Directly on the `id` Field

```java
@Entity
public class Invoice {

    @Id
    @SequenceGenerator(
        name = "invoice_pk",
        sequenceName = "invoice_id_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "invoice_pk"
    )
    private Long id;

    protected Invoice() {}
}
```

This style places all ID allocation info right next to the primary key field. It suits simple entities.

### 10.2. Generator Declared at the Entity Class Level

```java
@Entity
@SequenceGenerator(
    name = "invoice_pk",
    sequenceName = "invoice_id_seq",
    allocationSize = 1
)
public class Invoice {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "invoice_pk"
    )
    private Long id;

    protected Invoice() {}
}
```

Both styles link `@GeneratedValue` to a named generator; pick one consistently per your codebase conventions.

### 10.3. Defining IDs in a `@MappedSuperclass`

If many entities share a key structure, a superclass can supply the mapping:

```java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.MappedSuperclass;
import jakarta.persistence.SequenceGenerator;

@MappedSuperclass
@SequenceGenerator(
    name = "shared_pk_generator",
    sequenceName = "shared_entity_id_seq",
    allocationSize = 1
)
public abstract class BaseEntity {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "shared_pk_generator"
    )
    protected Long id;

    protected BaseEntity() {}

    public Long getId() {
        return id;
    }
}
```

Subclass:

```java
@Entity
@Table(name = "audit_events")
public class AuditEvent extends BaseEntity {

    @Column(nullable = false)
    private String action;

    protected AuditEvent() {}
}
```

This is a **shared-sequence** design for subclasses per inheritance configuration. It can fit if you want globally unique identifiers across multiple tables, though it is not always desirable. If each table needs its own sequence, organize separate generators/mappings instead of forcing all entities onto one sequence.

**`@MappedSuperclass` is not a standalone entity**; it supplies metadata to inheriting entities. Each child entity has its own table and persistence lifecycle.

### 10.4. Composite Keys Do Not Follow This Pattern Mechanically

The `@Id + @GeneratedValue(strategy = SEQUENCE)` pattern is typically used for **single primary keys** of a compatible numeric type.

If an entity has an `@EmbeddedId` composite key or multiple `@Id` properties, do not assume you can place `@GeneratedValue` directly on individual parts and expect portable JPA auto-numbering across the key structure. Composite key designs usually require dedicated identifier mechanisms or explicitly supported specialized mappings.

## 11. Existing Sequences: Synchronizing Config with Real Data

In greenfield projects, a sequence can start at 1 because the table is empty. In real projects, the table may already contain rows:

```text
purchase_orders
+-----+------------------+
| id  | customer_name    |
+-----+------------------+
| 100 | Customer A       |
| 101 | Customer B       |
| 102 | Customer C       |
+-----+------------------+
```

If a newly created sequence starts at `1`, initial values may not collide yet, but reaching `100` will violate the primary key. Thus, you must **align the sequence's next value with existing data and the allocation algorithm**.

Migration thought process:

1. Read the current key range stored in the table and identify any other components sharing that sequence.
2. Determine the configured provider, `allocationSize`, optimizer algorithm, and `INCREMENT BY` step.
3. Plan how to advance the sequence safely past all existing IDs, accounting for running instances holding cached ID blocks.
4. Execute the adjustment via controlled migrations using database-appropriate syntax.
5. Ensure all running application versions agree on generator configuration before using the updated sequence.

Commands for adjusting sequences differ across PostgreSQL, Oracle, and other databases. Some support `ALTER SEQUENCE ... RESTART`, others use setter functions or altering increment and calling `NEXTVAL`. Never copy a sequence-reset command from one database to another without evaluating its semantics.

### 11.1. `initialValue` Is Not a Mechanism for Fixing Historical Data

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    initialValue = 10000,
    allocationSize = 1
)
```

Changing `initialValue` in source code **does not guarantee** an existing sequence jumps immediately to 10000 upon deployment. This attribute specifies the initial value for **creating the sequence** via provider schema generation. Existing sequences must be adjusted with appropriate DDL/migrations.

### 11.2. Ensuring Sequence Access Permissions

An application account may have `INSERT` privileges on the table while **lacking privileges to fetch values from the sequence**. In that case, the provider can fail during `persist` or ID allocation, even though manual-key inserts into the table would succeed.

Depending on the database, privileges like `USAGE` or `SELECT` on the sequence, or equivalent grants, are required. Schema privilege management must also be reviewed when sequences reside in custom schemas.

## 12. Common Errors and Causes

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Generator not found | `@GeneratedValue(generator = "...")` differs from `@SequenceGenerator(name = "...")`. | Use the exact same logical name; ensure generator is discovered by provider. |
| Sequence does not exist | Wrong `sequenceName`, wrong schema, or sequence not created yet. | Inspect database metadata, quoted identifiers, schema, and migrations. |
| Insufficient privileges on sequence | DB user has table rights but lacks sequence read/usage rights. | Grant appropriate sequence privileges in the proper schema. |
| Provider startup reports allocation/increment mismatch | `allocationSize` is incompatible with `INCREMENT BY` per provider optimizer. | Align config and schema per docs for your exact provider/version. |
| IDs jump unexpectedly | Sequence caching, rollbacks, pooling, or another app requesting IDs. | Treat IDs as technical identifiers; do not require consecutive numbers. |
| `Duplicate key` despite using SEQUENCE | Sequence lags behind existing data, inconsistent generator configs across apps, or manual ID assignments. | Inspect current data/sequence state and design safe migrations. |
| `initialValue = 1000` yet IDs do not start at 1000 | Sequence already existed or provider did not recreate it. | Inspect sequence state; adjust via migrations. |
| Code works on H2 but fails on another database | Target DB lacks sequence support or uses different DDL/dialect. | Check RDBMS, version, and provider SQL dialect. |
| `@SequenceGenerator` present but IDs are not generated | Missing `@GeneratedValue` or generator not linked properly. | Use `@Id`, `@GeneratedValue`, and matching generator together. |
| Hibernate does not batch INSERTs as expected | Batching not enabled, incompatible entity graph/optimizer, or other factors. | Check batch settings and provider-level key strategy, not just annotations. |
| ID issued yet transaction rolled back | Sequence allocates IDs independently of transaction commit. | This is usually expected behavior; do not guess/reuse issued IDs. |
| Using `MAX(id)+1` to fill gaps | Concurrency contention and false assumption that IDs must be contiguous. | Never generate keys this way; use generators/database sequences. |

### 12.1. Common Trap: Leaving Default `allocationSize` Untouched

Code snippet:

```java
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq"
)
```

**Does NOT mean `allocationSize = 1` by default.** The annotation's default value is **50**. If the database sequence was created with `INCREMENT BY 1`, leaving the default may mismatch the active optimizer/provider, even though the declaration looks simple.

For introductory lessons, you can explicitly set `allocationSize = 1` to match a step-1 sequence. When optimizing performance, increasing it must be paired with database configuration checks and compatibility verification across running versions.

### 12.2. Another Trap: Deriving Record Counts from Sequence Numbers

Suppose the sequence was called 50 times, 20 transactions rolled back, and some values remain cached. You cannot use `last_value`, `currval`, or the highest ID to accurately determine the count of committed records.

Count actual data instead, such as `SELECT COUNT(*) FROM purchase_orders` if the goal is existing row count. Also do not use IDs as legal invoice sequence numbers without a design ensuring continuity and reconciliation.

## 13. Guide to Choosing a Configuration for a Project

When designing a new generator, follow this order:

**Step 1 — Choose the identifier type.** For incrementing numeric IDs, `Long` is usually suitable and widely supported. Primary keys should be stable technical values without mutable business meaning.

**Step 2 — Check if the database has sequences.** PostgreSQL, Oracle, H2, and SQL Server have sequence mechanisms; on databases lacking compatible standalone sequences, consider `IDENTITY` or another strategy.

**Step 3 — Decide how schemas are managed.** In production, migrations creating sequences and tables are usually clearer than letting providers alter schemas automatically. Lab environments may enable schema generation.

**Step 4 — Pick clear names.** E.g., `purchase_order_pk` as the logical name and `purchase_order_id_seq` for the database object. Keep annotations and migrations consistent.

**Step 5 — Choose `allocationSize` per needs.** If simplicity or low write volume is prioritized, start with `1`; for heavy writes, evaluate `50` or a suitable value per optimizer and database rather than picking an arbitrary number alone.

**Step 6 — Configure permissions, schema, and sequence state.** For tables with existing data, ensure the sequence will not reissue old keys. Across multiple instances, ensure all use compatible settings.

**Step 7 — Scope transactions properly for business logic.** IDs can be issued prior to commit; always roll back transactions on save failures. Never use an ID to assert an order has committed.

### Simple Configuration Template

```java
@Entity
@Table(name = "purchase_orders")
@SequenceGenerator(
    name = "purchase_order_pk",
    sequenceName = "purchase_order_id_seq",
    allocationSize = 1
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "purchase_order_pk"
    )
    private Long id;

    protected PurchaseOrder() {}
}
```

Synchronized DDL:

```sql
CREATE SEQUENCE purchase_order_id_seq
    START WITH 1
    INCREMENT BY 1;
```

This is a readable starting point. If you use the default `allocationSize = 50` or switch to pooling, adjust the schema according to your provider's actual generator mechanics.

## 14. Self-Check Questions

**1. What does `@SequenceGenerator(name = "order_gen", sequenceName = "order_seq")` mean?**

`order_gen` is the logical name referenced by `@GeneratedValue(generator = "order_gen")`. `order_seq` is the sequence name in the database.

**2. Does declaring `@SequenceGenerator` alone auto-generate `@Id`?**

No. The identifier property requires `@Id` and a matching `@GeneratedValue(strategy = GenerationType.SEQUENCE, generator = ...)` configuration.

**3. What is the default `allocationSize` if omitted?**

Per the standard API, `allocationSize` defaults to **50**. The database sequence configuration must be checked against how the provider implements allocation.

**4. Is `allocationSize = 50` the same as database `CACHE 50`?**

No. `allocationSize` controls block allocation at the JPA/provider layer, whereas database `CACHE` is the sequence's internal memory cache.

**5. Does a transaction rollback automatically return sequence numbers?**

In many common RDBMSs, sequence numbers issued are not rolled back with the row. ID gaps are normal and do not prove data loss.

**6. What happens if a table already has `id = 900` while the sequence continues from 1?**

There is a risk of issuing values that collide with existing primary keys once the sequence reaches those values. A migration is needed to advance the sequence appropriately for existing data and the allocation algorithm.

**7. Why can `SEQUENCE` support batch inserts better than `IDENTITY`?**

Because the provider can usually allocate IDs before inserting rows and group multiple INSERTs into a batch. Actual results depend on provider configuration, JDBC driver, and database.

**8. Can `SEQUENCE` be used to guarantee contiguous invoice numbers?**

It should not be. Rollbacks, caching, pooling, and crashes can introduce gaps. Invoice numbers with legal or business continuity rules need a dedicated mechanism.

**9. What happens if `@GeneratedValue(generator="order_gen")` and `@SequenceGenerator(name="another_gen")` do not match?**

The mapping will not link to the intended generator. Change one of them so the logical names match, and check other generators within the same persistence unit.

**10. Can database sequences be used with both `RESOURCE_LOCAL` and `JTA`?**

Yes. The ID generation strategy belongs to JPA mapping; resource-local and JTA differ in how transactions are coordinated. The sequence is still invoked by the provider per appropriate configuration.

## 15. Key Takeaways

`GenerationType.SEQUENCE` lets JPA **generate primary keys using a database sequence** instead of calculating numbers from table data. Configuring it properly requires understanding three layers:

1. **Entity:** `@Id` combined with `@GeneratedValue(strategy = SEQUENCE, generator = "...")`.
2. **JPA generator:** `@SequenceGenerator(name = "...", sequenceName = "...", allocationSize = ...)`.
3. **Database:** an actual sequence with a name, schema, permissions, current value, and increment aligned with the provider.

The most error-prone mistakes are **confusing `name` with `sequenceName`**, **forgetting the default `allocationSize = 50`**, or **editing annotations without updating an existing database sequence**.

When all configuration layers align, `SEQUENCE` provides concurrency-safe key generation with optimization potential for high write volumes. Generated IDs must be treated as **technical identifiers that may contain gaps**, while record integrity continues to be enforced by transactions and database primary key constraints.
