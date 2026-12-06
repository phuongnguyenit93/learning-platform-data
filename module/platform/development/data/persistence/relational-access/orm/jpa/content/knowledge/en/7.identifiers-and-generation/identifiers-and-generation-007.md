# Key Generation with `TABLE` and Configuring `@TableGenerator`

In Java applications using JPA to access a relational database, each entity typically has a **primary key** that distinguishes it from other entities of the same type. We can assign keys manually upon object creation, but many systems want JPA to automatically supply incrementing numeric keys so business code does not have to hunt for unused IDs.

JPA supports multiple key generation strategies via `@GeneratedValue`. This lesson focuses on **`GenerationType.TABLE`**: instead of relying directly on auto-increment columns or database-specific sequence objects, the JPA provider uses **a table to store key allocation state**. The **`@TableGenerator`** annotation describes that table and how blocks of ID values are retrieved.

This mechanism is especially useful for understanding the boundaries between **entity identity**, **value-allocation infrastructure**, and **transactions**. It is relatively portable across relational DBMSs, yet it also introduces costs around row locking, access contention, and generator table management. Choosing `TABLE` should be driven by operational requirements, not merely because the annotation is easy to write.

## 1. Distinguishing the Entity Primary Key from the Key Allocation Table

Suppose we have an `Invoice` entity:

```java
@Entity
public class Invoice {
    @Id
    private Long id;

    private String reference;
}
```

The `id` field is the **identifier of each invoice**. When an invoice is saved into the `invoices` table, this value must satisfy the table's primary key constraint. If two invoices share the same `id`, the database must reject creating a duplicate-key record.

With `GenerationType.TABLE`, JPA uses **an auxiliary table** to track the state of the allocator:

```text
app_id_generators
+------------------+---------------+
| generator_key    | generator_val |
+------------------+---------------+
| invoice_ids      | ...           |
| payment_ids      | ...           |
+------------------+---------------+

invoices
+-------+-------------------+
| id    | reference         |
+-------+-------------------+
| 1001  | INV-2026-0001     |
| 1002  | INV-2026-0002     |
+-------+-------------------+
```

The rows `invoice_ids` and `payment_ids` in the generator table **are not invoices or payments**; they are coordination rows managing number allocation. One row can represent an ID sequence dedicated to a single entity or a group of entities by design.

Logical diagram:

```mermaid
flowchart LR
    A["Application: em.persist(invoice)"]
    B["JPA provider"]
    C[("app_id_generators\nallocation state")]
    D[("invoices\nid is primary key")]
    A --> B
    B <-->|"read/lock/update range"| C
    B -->|"assign ID and INSERT"| D
```

**Core idea:** `@Id` specifies *which field is the primary key*, whereas `@GeneratedValue` and `@TableGenerator` specify *where the provider gets key values and under what rules*.

## 2. How Does `GenerationType.TABLE` Work?

When a new ID must be issued, the provider generally follows this outline:

1. Identify the generator associated with the entity or `@Id` field being saved.
2. Locate the row representing that generator in the allocation table (e.g., `generator_key = 'invoice_ids'`).
3. Use a concurrency-safe synchronization mechanism across multiple transactions, typically based on row locking or conditional updates, to **reserve a value or range of values** for the current process.
4. Update the allocation state in the generator table.
5. Assign the ID to the new entity and issue `INSERT` into the business data table per the provider's flush strategy.

The JPA specification defines **generator behavior and configuration**, without dictating the exact SQL emitted, statement ordering, or counter-value encoding stored in the column. Providers may use different allocation algorithms.

### Illustrating Two Entity Creation Requests

Suppose a provider reserves one value at a time:

```text
Node A                         app_id_generators table
  |                                     |
  |-- request ID for Invoice ---------->|
  |   lock/update invoice_ids row       |
  |<-------------- new ID --------------|
  |-- INSERT invoices(id, ...) --------> invoices table
```

In a multi-node system, Node B must also pass through the concurrency-safe allocation mechanism on the same table so two nodes never receive the same ID. That is one reason the generator table needs a **unique key** on the generator identifier column.

When `allocationSize` is greater than 1, the provider can reserve *a block of IDs* in a single table visit, then allocate from that block across multiple subsequent `persist` calls. This reduces generator table hits but can introduce gaps in the key sequence if the reserved block is not fully consumed.

> **Never assume the meaning of the number currently stored in `generator_val`.** Depending on the provider and optimizer, it may represent a block upper bound, the next value, or a hi/lo state. To inspect or manually adjust generator data, follow the rules of your exact provider and configuration.

## 3. Minimal Declaration with `@GeneratedValue` and `@TableGenerator`

Required JPA annotations:

- `jakarta.persistence.Id`: declares the entity's primary key.
- `jakarta.persistence.GeneratedValue`: tells JPA to auto-generate the key value.
- `jakarta.persistence.GenerationType.TABLE`: selects the generator-table key strategy.
- `jakarta.persistence.TableGenerator`: configures the generator name, table, and row used for ID allocation.

Complete example:

```java
package example.domain;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.TableGenerator;
import jakarta.persistence.Version;

@Entity
@Table(name = "invoices")
public class Invoice {

    @Id
    @TableGenerator(
        name = "invoiceIdGenerator",
        table = "app_id_generators",
        pkColumnName = "generator_key",
        valueColumnName = "generator_val",
        pkColumnValue = "invoice_ids",
        initialValue = 1000,
        allocationSize = 25
    )
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "invoiceIdGenerator"
    )
    private Long id;

    @Column(name = "reference", nullable = false, unique = true)
    private String reference;

    @Version
    private long version;

    protected Invoice() {
        // JPA constructor.
    }

    public Invoice(String reference) {
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Reference is required");
        }
        this.reference = reference;
    }

    public Long getId() {
        return id;
    }

    public String getReference() {
        return reference;
    }
}
```

Here there are two distinct names:

- `invoiceIdGenerator` is the **logical generator name in JPA metadata**. This value is referenced in `@GeneratedValue(generator = "...")`.
- `invoice_ids` is the **key identifying a row or segment** inside `app_id_generators`, defined by `pkColumnValue`.

`invoiceIdGenerator` is **neither** a table name nor an ID value. `TABLE` in `GenerationType.TABLE` is **not** the `@Table(name = "invoices")` annotation; they serve different roles.

### Why Have Both `@GeneratedValue` and `@TableGenerator`?

`@GeneratedValue` tells the provider the key will be generated using the table strategy and points to which generator to use. `@TableGenerator` defines **how that named generator is configured**. If you only write:

```java
@Id
@GeneratedValue(strategy = GenerationType.TABLE)
private Long id;
```

the provider may use a default generator and its default table/column naming conventions. That is valid in supporting environments, though it offers less control over schema structure, segment names, and multi-application coordination than explicit configuration.

Conversely, placing `@TableGenerator` without connecting it to `@GeneratedValue` on a primary key field **does not automatically make** the entity use that configuration.

## 4. Understanding Each Attribute of `@TableGenerator`

| Attribute | Meaning | Value in Example |
|---|---|---|
| `name` | Logical generator name referenced by `@GeneratedValue(generator=...)` | `invoiceIdGenerator` |
| `table` | Table name storing allocation state | `app_id_generators` |
| `pkColumnName` | Column name identifying generator rows/segments | `generator_key` |
| `valueColumnName` | Column name storing allocation control value | `generator_val` |
| `pkColumnValue` | Key column value of the generator row used | `invoice_ids` |
| `initialValue` | Initial value in JPA metadata for the generator | `1000` |
| `allocationSize` | Number of values that may be reserved per range allocation | `25` |
| `catalog` | Catalog name of the generator table, if needed | Unspecified |
| `schema` | Schema name of the generator table, if needed | Unspecified |
| `uniqueConstraints`, `indexes` | Constraint/index metadata used by schema generation tools | Unspecified |

Important JPA defaults for `@TableGenerator` to remember are **`initialValue = 0`** and **`allocationSize = 50`**. Default table/column names and generator implementation mechanics may depend on configuration; specify key names explicitly when synchronizing schemas via migrations.

### 4.1. `name`: Logical Name, Not Database Sequence Name

```java
@TableGenerator(name = "invoiceIdGenerator", /* ... */)
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "invoiceIdGenerator"
)
```

JPA uses the logical name to connect `@GeneratedValue` to the `@TableGenerator` definition. Generator names live in a namespace scoped to the persistence unit, so across multiple entities avoid reusing the same name with conflicting definitions. An intentionally shared generator must have a consistent definition.

### 4.2. `table`: Dedicated Table for ID Allocation

```java
@TableGenerator(
    name = "invoiceIdGenerator",
    table = "app_id_generators",
    /* ... */
)
```

This table is a technical resource enabling the generator to operate. It can be shared across multiple entities, provided segment differentiation and allocation rules are configured accurately.

It is not mandatory to create a Java entity corresponding to `app_id_generators`. Typically, the provider accesses the table directly via internal JDBC/SQL during ID allocation.

### 4.3. `pkColumnName` and `pkColumnValue`: Selecting the Allocation Row

```java
pkColumnName = "generator_key",
pkColumnValue = "invoice_ids"
```

In the generator table, `generator_key` is typically a unique key or key component; `invoice_ids` identifies the row dedicated to invoices.

This is **not** the primary key of the `Invoice` entity. An invoice's primary key remains `invoices.id`, whereas `generator_key` identifies technical counters.

### 4.4. `valueColumnName`: Allocation State

```java
valueColumnName = "generator_val"
```

This is a numeric column used to record generator state. Never attach triggers or scripts that arbitrarily update this column without knowing how the provider interprets it.

### 4.5. `initialValue`: Initial Value

```java
initialValue = 1000
```

This attribute declares the desired starting point when the generator is initialized. **Do not assume changing the annotation will reset an existing database counter back to 1000.**

If the generator table already holds data from previous runs, many providers continue from the stored value. When a schema is freshly created or the generator row does not yet exist, how the provider initializes the row and what exact first ID appears can vary by algorithm.

In production setups, any `initialValue` change must be checked against existing data and schema synchronization mechanisms to avoid colliding with already-stored primary keys.

### 4.6. `allocationSize`: Reserved Block Size

```java
allocationSize = 25
```

Meaning: the provider can pre-fetch a **batch of 25 values** in one allocation cycle instead of hitting the generator table for every single ID. This reduces queries and lock contention, especially when performing consecutive `persist` calls.

In return, if the application stops after consuming only part of an allocated block, unused IDs may not be reissued. The primary key sequence will have **gaps**, which is normal for surrogate keys.

Do not rely on `allocationSize` to "guarantee the database increments by exactly 25 every 25 IDs" across all providers. Internal algorithms and counter column meanings vary. Take the annotation's semantics as your baseline, then inspect provider settings when predicting SQL or performance.

## 5. Generator Table Structure in the Database

A schema shared across multiple generators:

```sql
CREATE TABLE app_id_generators (
    generator_key VARCHAR(100) NOT NULL PRIMARY KEY,
    generator_val BIGINT NOT NULL
);
```

In this schema:

- `generator_key` is the segment identifier, e.g., `invoice_ids` or `payment_ids`.
- `generator_val` is the numeric field used by the provider to store allocation state.
- The `PRIMARY KEY` constraint on `generator_key` prevents two counter rows from existing for the same segment.
- `BIGINT` must be compatible with increment operations and value ranges used by the provider.

A corresponding business data table:

```sql
CREATE TABLE invoices (
    id        BIGINT PRIMARY KEY,
    reference VARCHAR(100) NOT NULL UNIQUE,
    version   BIGINT NOT NULL
);
```

With the `TABLE` strategy, `invoices.id` can be an **ordinary numeric column**, without needing database identity or auto-increment definitions. The provider supplies the allocated ID value upon `INSERT`. Exact DDL syntax can vary among PostgreSQL, MySQL, Oracle, SQL Server, and other systems.

### Who Creates the Generator Table and Rows?

Two common organizational patterns exist:

1. **Provider/schema generation**: the application configures JPA to generate the schema in test environments. The provider can create the generator table and initialize necessary data using its own mechanism.
2. **Database migrations**: the system uses Flyway, Liquibase, or controlled SQL scripts to create the table and prepare required generator rows.

In production, explicitly managed migrations are generally safer than letting the ORM alter schemas automatically. However, **there is no single `INSERT` statement initializing `generator_val` that is right for every provider and optimizer strategy**.

For example, do not blindly write:

```sql
-- Illustrates risk only; DO NOT copy as a universal seed for all providers.
INSERT INTO app_id_generators(generator_key, generator_val)
VALUES ('invoice_ids', 1000);
```

If one provider interprets `generator_val` as *last allocated value*, another interprets it as *block boundary*, or two setups use different optimizers, seeding the same number can yield different starting IDs. Use migrations and seed values compatible with your active provider/version.

## 6. Two Entities Sharing One Allocation Table with Separate Sequences

One advantage of `@TableGenerator` is using **a single table to hold multiple counters** without giving each entity its own generator table.

For example, invoices:

```java
@Id
@TableGenerator(
    name = "invoiceIdGenerator",
    table = "app_id_generators",
    pkColumnName = "generator_key",
    valueColumnName = "generator_val",
    pkColumnValue = "invoice_ids",
    allocationSize = 25
)
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "invoiceIdGenerator"
)
private Long id;
```

Payments:

```java
@Id
@TableGenerator(
    name = "paymentIdGenerator",
    table = "app_id_generators",
    pkColumnName = "generator_key",
    valueColumnName = "generator_val",
    pkColumnValue = "payment_ids",
    allocationSize = 25
)
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "paymentIdGenerator"
)
private Long id;
```

When the provider performs allocation, two rows can exist:

| `generator_key` | Role |
|---|---|
| `invoice_ids` | ID sequence dedicated to `Invoice` |
| `payment_ids` | ID sequence dedicated to `Payment` |

The two rows can be locked and updated independently, reducing contention compared to all entities sharing one segment. Still, actual performance depends on table access, indexes, connection pooling, and how the provider manages transactions.

### Truly Sharing One Generator

If multiple entities are configured with the same `pkColumnValue` and generator definition, they can draw numbers from one shared sequence. This is useful when requiring **non-overlapping IDs across a group of entities**, though usually unnecessary when each table has its own independent primary key.

Note: `Invoice.id = 1` and `Payment.id = 1` **are not a database conflict** when they belong to two separate tables. A shared sequence is only needed when the model or API explicitly requires something like a global numeric identifier.

## 7. Business Execution Example with `EntityManager`

Suppose `Invoice` is declared as above and the persistence unit is configured with the provider, datasource, `invoices` table, and `app_id_generators` table.

Java SE example with resource-local transaction:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

public class CreateInvoiceDemo {
    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("billingPU");

        try {
            EntityManager em = emf.createEntityManager();
            try {
                em.getTransaction().begin();

                Invoice invoice = new Invoice("INV-2026-0091");
                em.persist(invoice);

                // Flush to force required changes to synchronize.
                em.flush();

                System.out.println("Generated invoice ID: " + invoice.getId());

                em.getTransaction().commit();
            } catch (RuntimeException ex) {
                if (em.getTransaction().isActive()) {
                    em.getTransaction().rollback();
                }
                throw ex;
            } finally {
                em.close();
            }
        } finally {
            emf.close();
        }
    }
}
```

When `em.persist(invoice)` is called, the new entity becomes managed. The provider sees that `Invoice.id` is generated by a `TABLE` generator, acquires an appropriate ID value, and uses it in the `INSERT` statement when needed. `flush()` ensures pending changes synchronize within the transaction before printing to the screen; it **does not replace commit**.

In many providers, `TABLE` IDs are allocated right at `persist` so the record can be prepared subsequently, yet the exact timing of allocation SQL and `INSERT` should not be treated as fixed across all environments.

**Illustrative output:**

```text
Generated invoice ID: 1000
```

The number `1000` only illustrates the desired initialization. The actual first ID depends on pre-existing generator data, `initialValue`, and the provider's algorithm; never assert a specific hardcoded value without establishing database state.

### In Container-Managed Environments

When services run in Jakarta EE or Spring, `@PersistenceContext` can inject `EntityManager`, with transactions managed by the container/framework:

```java
@Stateless
public class InvoiceService {

    @PersistenceContext(unitName = "billingPU")
    private EntityManager em;

    public Long create(String reference) {
        Invoice invoice = new Invoice(reference);
        em.persist(invoice);
        return invoice.getId();
    }
}
```

The example assumes `billingPU` is a JTA persistence unit and the EJB container manages transactions by default. Never call `em.getTransaction().begin()` or `em.close()` on a container-managed entity manager. The `@TableGenerator` annotation still operates normally underneath the transaction layer.

## 8. `allocationSize`, Performance Optimization, and ID Gaps

### 8.1. Why Can Fetching One ID at a Time Be Slow?

Suppose 10,000 invoices must be created. If every new ID required a visit/update to the generator table:

```text
10,000 persist calls
        |
        v
10,000 value allocations
        |
        v
Many read/lock/update operations on app_id_generators
```

The generator table can become a **hot contention point** because many transactions try to modify the same row simultaneously. Even if `invoices` and `payments` have good indexes, allocation can slow down waiting on the generator row lock.

That is the cost of emulating a sequence using an ordinary data table. Databases with native sequences are typically specialized and optimized for number issuance.

### 8.2. Reserving Value Ranges

With `allocationSize = 25`, the provider can reserve enough numbers for many entities with one generator update:

```text
Node A:
    requests an allocation range
    receives range sufficient for many IDs
    persist invoice #1  -> uses one ID from range
    persist invoice #2  -> uses next ID
    ...
    when range exhausted -> requests new range
```

The idea is **reducing trips to the allocation table**, not turning `TABLE` into a strictly contiguous solution. Entity creations can interleave across multiple nodes, each holding its own reserved range.

Example illustrating interleaved inserts:

```text
Node A holds an ID range: 1000 .. 1024
Node B holds an ID range: 1025 .. 1049

Commit order:
    Node B commits invoice 1025
    Node A commits invoice 1000
    Node B commits invoice 1026
    Node A rolls back invoice 1001
```

This is **not** an exact prediction of a provider's SQL or counter values. It simply shows three properties of range allocation: IDs can appear out of commit order, transaction rollbacks can discard issued numbers, and nodes hold distinct state.

### 8.3. Causes of ID Gaps

Even when no rows are deleted from the data table, ID sequences can still have gaps due to:

- Entity creation transactions rolling back after an ID was allocated.
- Application shutdown/crash before exhausting a reserved range.
- Multiple nodes reserving different ranges.
- Key allocation where the object ultimately is not saved.
- Data deletion after saving.
- Imports/migrations or generator configuration changes.

**IDs exist to identify records, not to count processed business items.** Never require `GenerationType.TABLE` to produce a gapless sequence. Legal invoice numbers that must remain contiguous—if required by business or regulatory rules—should have a separate document numbering mechanism with appropriate transactions and controls; never equate them with JPA surrogate primary keys.

### 8.4. What Range Size Should You Choose?

| Configuration | Potential Advantage | Trade-off |
|---|---|---|
| `allocationSize = 1` | Few unused reserved slots; easy to trace per allocation | More frequent generator table access and contention |
| `allocationSize = 20` or `50` | Reduces hits on the generator table | Remaining block values lost on node restart |
| Much larger `allocationSize` | Better suited to high entity-creation volume in some systems | Larger potential ID gaps; requires uniform configuration management |

No single number fits every system. Choose based on entity creation rate, node count, contention likelihood, ID reservation needs, and provider algorithm. For surrogate keys, gaps are generally acceptable, making allocation safety and performance far more important than consecutive numbering.

## 9. Transactions, Row Locking, and Multi-Node Applications

### 9.1. Why Must Generator Table Access Be Synchronized?

Suppose two application instances both read `generator_val = 500` and decide to issue ID 501. Without protection, both could use the same number and one transaction would fail with a duplicate primary key error.

The provider must perform allocation safely under contention, relying on database locking or atomic updates. One **illustrative** way to reserve a range is:

```sql
-- Conceptual pseudocode; not fixed SQL for every JPA provider.
BEGIN;
SELECT generator_val
FROM app_id_generators
WHERE generator_key = 'invoice_ids'
FOR UPDATE;

-- Compute new state per provider algorithm and allocationSize.
UPDATE app_id_generators
SET generator_val = :new_generator_state
WHERE generator_key = 'invoice_ids';
COMMIT;
```

Some providers/databases may use different SQL, row versioning, retry loops, or a separate transaction/connection for reserving blocks. `SELECT ... FOR UPDATE` also varies in syntax across DBMSs.

### 9.2. Reservation Transactions and Business Transactions May Differ

If a node reserves an ID block and the invoice creation transaction rolls back, the number block may **still remain marked as allocated** to prevent issuing duplicates to other transactions. Some implementations execute range reservations in a separate transaction/connection from the business transaction.

Therefore:

- Do not assume rolling back `em.persist` returns the ID to the counter.
- Do not use a newly issued number to conclude the invoice definitely committed.
- Do not query the generator table to count how many records were successfully saved.

### 9.3. Requirements When Running Multiple Instances

In multi-node environments or multiple applications sharing a database:

1. Every node must access **the same allocation state source** when sharing an ID sequence.
2. `pkColumnValue` names for the same sequence must match consistently.
3. `allocationSize` and optimizer algorithms must be compatible; mismatched settings on the same sequence can cause overlapping allocations in certain setups.
4. The generator table requires unique/primary key constraints and appropriate update privileges.
5. Never allow scripts outside the ORM to arbitrarily edit the state column.
6. Schema or provider changes must be rolled out in a coordinated manner, especially while older nodes are still running.

Consistency matters more than having every component run a strategy that merely "looks ascending". If one application uses `TABLE` while another inserts IDs manually into the same business table, collision-avoidance rules and allocator synchronization must be established.

## 10. Comparing `TABLE` with `SEQUENCE`, `IDENTITY`, and `AUTO`

JPA defines multiple `GenerationType` options to support different key creation methods:

| Strategy | Key Source | Strengths | Limitations to Note |
|---|---|---|---|
| **`TABLE`** | Provider-coordinated generator table | Works on relational DBMSs supporting tables and suitable locking; easy to organize multiple sequences in one table | Extra table updates, lock contention, concurrency overhead |
| **`SEQUENCE`** | Database sequence object | Usually fits high-throughput key generation; supports allocation/caching | Requires database sequence support and matching config |
| **`IDENTITY`** | Identity/auto-increment column in the entity table | Simple setup when DB supports it | ID usually tied to `INSERT` execution; batching may be limited depending on provider |
| **`AUTO`** | Provider chooses strategy based on environment | Minimal specification when fine control is not needed | Runtime behavior can vary across providers/DBs |

Syntax examples:

```java
// TABLE
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "invoiceIdGenerator"
)

// SEQUENCE
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "invoiceSequence"
)

// IDENTITY
@GeneratedValue(strategy = GenerationType.IDENTITY)

// AUTO
@GeneratedValue(strategy = GenerationType.AUTO)
```

You cannot change one annotation line from `TABLE` to `IDENTITY` while ignoring the schema. With `TABLE`, the provider typically **allocates the ID before inserting** and sends that value into the `id` column; with `IDENTITY`, the database generates the ID via the entity table's own identity definition.

### When Should You Choose `TABLE`?

`TABLE` can be suitable when:

- A strategy usable across multiple databases is needed without depending on native sequences.
- The DBMS does not provide sequences compatible with the intended provider.
- Legacy projects already use TABLE generators and need ID continuity.
- Entity creation throughput is moderate, where contention is manageable or range allocation helps.
- There is a requirement to manage multiple generator states within one governed table.

### When Should You Consider Another Strategy?

- The database has strong native sequence support and the app creates entities continuously: `SEQUENCE` usually offers superior performance and concurrency.
- The system uses auto-increment/identity columns and values simple setup: `IDENTITY` may fit well.
- Identifiers do not need sequential numbering: consider UUIDs depending on JPA version and system architecture.

Choose strategies based on **your specific database, provider, batch insert needs, node count, throughput**, and operational requirements. Do not treat `TABLE`'s "portability" as proof that it always delivers the best performance.

## 11. Generator Names, Configuration Scope, and Code Clarity

`@TableGenerator` is typically placed on:

- The primary key field.
- The primary key property getter if using property access.
- The entity class (so the generator definition can be referenced from the primary key field).

Class-level example:

```java
@Entity
@Table(name = "receipts")
@TableGenerator(
    name = "receiptGenerator",
    table = "app_id_generators",
    pkColumnName = "generator_key",
    valueColumnName = "generator_val",
    pkColumnValue = "receipt_ids",
    allocationSize = 20
)
public class Receipt {
    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "receiptGenerator"
    )
    private Long id;

    protected Receipt() {}
}
```

`receiptGenerator` is just a name in JPA metadata; choose scope-descriptive names to avoid confusion with `invoiceIdGenerator`.

### Using Field Access or Property Access

With field access:

```java
@Id
@GeneratedValue(strategy = GenerationType.TABLE, generator = "idGen")
private Long id;
```

With property access, metadata normally lives on the corresponding getter:

```java
private Long id;

@Id
@GeneratedValue(strategy = GenerationType.TABLE, generator = "idGen")
public Long getId() {
    return id;
}

protected void setId(Long id) {
    this.id = id;
}
```

Keep the entity's access strategy consistent; do not put `@Id` on a getter and `@GeneratedValue` on a field assuming the provider will always combine them as intended.

### When Are `schema` or `catalog` Needed?

If the database organizes generator tables inside a specific schema:

```java
@TableGenerator(
    name = "invoiceIdGenerator",
    schema = "app_meta",
    table = "id_generators",
    pkColumnName = "generator_key",
    valueColumnName = "generator_val",
    pkColumnValue = "invoice_ids",
    allocationSize = 25
)
```

The provider can qualify the table name under schema `app_meta`. Ensure the schema exists and the database user has access permissions. Setting `schema` on the generator does not automatically apply the same schema to the entity: the entity's `@Table` has its own `schema` attribute.

## 12. Existing Data, Imports, and Synchronizing the Allocator

A real-world situation: the `invoices` table already has IDs 1 through 8000 from an import, yet a newly configured allocator uses `initialValue = 1000`. If the provider issues numbers inside the already-used range, `INSERT` statements will violate the primary key.

### How to Think Through Initialization and Migration

1. Identify which entity tables use which generators and segments.
2. Find the largest existing key value in each business table.
3. Determine **how the provider interprets state in the generator table** (next value, upper bound, optimizer, `allocationSize`).
4. Use migrations/seeds compatible with the provider to guarantee newly issued IDs **never collide with existing keys**.
5. In multi-node deployments, coordinate rollouts so old nodes no longer hold ID ranges that conflict with new configurations.

Diagnostic queries:

```sql
SELECT MAX(id) AS max_invoice_id FROM invoices;

SELECT generator_key, generator_val
FROM app_id_generators
WHERE generator_key = 'invoice_ids';
```

**Do not simply take `MAX(id) + 1` and write it directly to `generator_val`** without understanding the provider's algorithm. With pooled or hi/lo allocation, the state value does not necessarily equal the next ID. Updating it incorrectly can cause duplicate allocations or huge jumps.

### Changing `allocationSize`

Suppose an older release used `allocationSize = 1`, and a new release switches to `50`. Changing the setting can alter how values in the generator table are interpreted. Some providers have compatibility mechanisms or specific migration steps; others may require synchronizing metadata and data.

Especially during **rolling deployments**, two application versions running simultaneously with different configurations/optimizers can pose collision risks. Establish an upgrade plan and verify allocation behavior for your provider.

### Restoring a Database from Backup

If business tables are restored to one point in time while the generator table is restored from another, the allocator may lag behind surviving records. Backups and restores must treat the generator table as part of core system data state, not a disposable technical table.

## 13. Common Error Handling

| Symptom | Common Cause | How to Investigate |
|---|---|---|
| Generator table not found | Migration not run or wrong `table`/`schema` name | Check DDL, default schema, and metadata permissions |
| Key column or value column not found | `pkColumnName`/`valueColumnName` mismatches schema | Compare annotations against actual column names |
| Generator row does not exist | Missing seed or provider did not initialize segment as expected | Check how provider initializes segments and migrations |
| Duplicate key error on entity table | Allocator issued IDs into existing range; inconsistent multi-node config | Check `MAX(id)`, generator row, optimizer, and imports |
| Duplicate key error in generator table | Two processes initialized the segment simultaneously or schema lacks constraints | Check uniqueness, concurrent migrations, and provider behavior |
| Transactions hang/slow down on insert | Multiple nodes contending on generator row lock | Monitor DB lock waits, throughput, and `allocationSize` |
| IDs jump widely or skip numbers | Block allocation, rollbacks, restarts, parallel nodes | Verify whether continuity is a genuine business requirement |
| Changed `initialValue` but IDs did not reset | State row already exists; provider continues from saved state | Check generator data and initialization semantics |
| App lacks write rights on generator table | DB user missing `INSERT`/`UPDATE`/`SELECT` or schema permissions | Grant least-privilege access via DBA |
| `@GeneratedValue(generator="...")` definition not found | Wrong logical name or metadata scope | Match `name` and generator reference |
| Different IDs between dev and prod | Different generator data, schemas, or provider versions | Compare configs and DB state across environments |

### 13.1. Do Not Assign IDs Manually When a Generator Is Responsible

```java
Invoice invoice = new Invoice("INV-2026-0002");
em.persist(invoice);
```

This is standard usage when the `id` field is provider-generated. Do not add a public `setId` setter and assign numbers arbitrarily, as this can conflict with key generation or cause the provider to misinterpret entity state.

### 13.2. Do Not Use IDs as Legally Binding Transaction Sequence Numbers

`GenerationType.TABLE` exists to provide **unique keys**. It makes no promise of gapless numbering, commit ordering, or guaranteeing "an invoice created earlier gets a smaller ID than one approved later". If `invoiceNumber` requires strict rules, design that field and its coordination mechanism separately.

### 13.3. Do Not Confuse `@TableGenerator` with `@SequenceGenerator`

`@SequenceGenerator` defines a generator backed by a **database sequence**; `@TableGenerator` uses a **generator table**. Both share similar attributes like `name`, `initialValue`, and `allocationSize`, yet their allocation sources and operational costs differ.

Inconsistent example:

```java
@SequenceGenerator(name = "mySeq", sequenceName = "invoice_seq")
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "mySeq"
)
private Long id;
```

This mixes two different generator types and is not a portable configuration pattern. If using `TABLE`, link to a `@TableGenerator` definition; if using `SEQUENCE`, use `@SequenceGenerator`.

## 14. Practice Problem: Issuing IDs for Invoices and Receipts

An accounting system has two business tables:

```text
invoices(
  id BIGINT PRIMARY KEY,
  reference VARCHAR(100)
)

receipts(
  id BIGINT PRIMARY KEY,
  receipt_number VARCHAR(100)
)
```

Requirements: both entity types need auto-generated primary keys; they do not need to share one numbering sequence; the target database needs to support the `TABLE` generator via the chosen provider.

Design:

1. Create technical table `app_id_generators(generator_key, generator_val)` with a unique/primary key on `generator_key`.
2. Declare generator `invoiceIdGenerator` using `pkColumnValue = "invoice_ids"`.
3. Declare generator `receiptGenerator` using `pkColumnValue = "receipt_ids"`.
4. Depending on traffic, choose an intentional `allocationSize` and keep configuration uniform across all nodes.
5. Create business tables with `BIGINT` keys accepting JPA-supplied values, without configuring a competing database identity mechanism on the same columns.
6. Prepare generator data via provider-compatible migrations; if business data already exists, inspect the maximum ID before seeding.
7. When saving entities in a transaction, call `em.persist` and let the provider assign keys.

Two counters:

```text
app_id_generators
  invoice_ids  -> allocates IDs for invoices.id
  receipt_ids  -> allocates IDs for receipts.id
```

The `reference` and `receipt_number` fields remain separate **business identifiers**. They may carry formatting rules or per-year/per-branch uniqueness, distinct from the surrogate primary key. The generator table does not automatically solve those business identification rules.

### Extension: Multi-Tenancy

If a multi-tenant system shares one database, decide whether key sequences are **global** or **per-tenant**. For example, separate segments could be created per tenant, though segment counts grow with tenant count and require corresponding initialization, permissions, and cleanup operations. Never deduce from `TABLE` that IDs are unique across tenants if they use separate databases or generator tables.

If an entity uses a composite primary key `(tenant_id, id)`, uniqueness requirements also differ from a global ID. Design identity and schema before deciding how to partition segments.

## 15. Self-Check Questions

**1. Where does `GenerationType.TABLE` obtain IDs from?**

From a technical data table used by the provider to manage allocation state. It is not an entity table and not necessarily a native database sequence object.

**2. Is `@TableGenerator`'s `name` the same as `pkColumnValue`?**

No. `name` is the logical name JPA uses to locate the generator; `pkColumnValue` selects a row/segment inside the generator table.

**3. Is `pkColumnName` the primary key of `Invoice`?**

No. `pkColumnName` identifies the segment-identifier column inside the generator table. `Invoice.id` is marked with `@Id` and stored in the `invoices` table.

**4. If `allocationSize` is omitted, what is the default?**

The default value of `@TableGenerator` is **50**.

**5. Does `initialValue` reset a generator already in use?**

Do not assume so. It is initial-point metadata; when the generator table already contains allocated state, the provider typically continues from that state. Changing ID sequences requires migrations compatible with the provider.

**6. Why can `TABLE` become slow across multiple nodes?**

Nodes may contend for update locks on the same generator row. Reserving blocks via `allocationSize` reduces access frequency, though it does not eliminate contention entirely.

**7. Why can IDs skip numbers after rollbacks or restarts?**

Because the generator may have reserved numbers or blocks before business data committed. Unused values are not necessarily reissued.

**8. Do you need to create an `IdGenerator` Java entity mapped to the generator table?**

No. The provider reads/updates the generator table internally; the application typically only needs annotations and a compatible schema.

**9. Can two entities share the same generator table?**

Yes. Each entity can use its own `pkColumnValue` in the same table. If a single shared sequence is truly needed, intentionally configure shared generator/segment settings.

**10. Can you seed `generator_val = MAX(invoices.id) + 1`?**

Do not use that formula as a general practice. How the provider stores state may rely on range allocation, hi/lo, or other optimizers. Seeding must follow the provider's rules and current data state.

**11. Does `TABLE` guarantee numbers increase in commit order?**

No. Number allocation and transaction commit are two separate processes; multiple nodes and rollbacks can make ID order differ from commit order.

**12. When is `SEQUENCE` usually a better fit?**

When the database strongly supports native sequences and the system has high-throughput ID generation demands; exact comparisons still depend on provider and database.

## 16. Conclusion

The **`GenerationType.TABLE`** strategy allows a JPA provider to generate keys using a table holding allocation state. **`@TableGenerator`** describes that table via `table`, `pkColumnName`, `valueColumnName`, and `pkColumnValue`, while `@GeneratedValue` links the generator to the entity's `@Id` field. Two parameters to understand thoroughly are **`initialValue`** (metadata starting point) and **`allocationSize`** (size of the value block that can be reserved).

In real running systems, the correctness of `TABLE` depends on how the provider synchronizes allocation, the generator table's data, and uniform configuration across all nodes sharing an ID sequence. Generated primary keys **must be unique**, yet carry no guarantee of being **contiguous**, **gapless**, or **reflecting commit order**. Understanding these boundaries helps you choose properly among `TABLE`, `SEQUENCE`, `IDENTITY`, and other strategies, avoiding duplicate key bugs during data imports, configuration upgrades, or horizontal scaling.
