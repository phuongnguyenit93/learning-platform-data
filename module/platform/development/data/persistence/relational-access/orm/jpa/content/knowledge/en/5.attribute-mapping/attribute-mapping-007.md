# Mapping Enums by Name or by Ordinal

In Java, an `enum` represents a finite set of values, such as order statuses, priority levels, account types, or shipping methods. In a relational database, a column does not inherently understand Java constants like `CREATED`, `PAID`, or `CANCELLED`. JPA needs a rule to **convert Java enums into SQL column data** when writing and restore the enum from that data when reading.

The two basic mapping approaches standardized by `@Enumerated` are:

- **By name — `EnumType.STRING`:** stores the enum constant's name, e.g., `"PAID"`.
- **By ordinal — `EnumType.ORDINAL`:** stores the enum constant's position in the Java declaration, e.g., `1`.

At first glance this choice only differs by one annotation, yet it directly affects **the integrity of stored data, source code evolvability, and schema migration workflows**. In particular, inserting or reordering an enum constant can cause legacy data to take on a different meaning when using `ORDINAL`.

This lesson sits within **Data Persistence, Relational Access, ORM, and JPA**, focusing on entity attribute mapping and related storage decisions.

## 1. What Does a Java Enum Look Like?

Suppose a system has three order statuses:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

In Java, an enum is a true data type, not an arbitrary string:

```java
OrderStatus status = OrderStatus.PAID;

System.out.println(status.name());    // PAID
System.out.println(status.ordinal()); // 1
```

`name()` returns the **declared constant name**; `ordinal()` returns the **constant's index**, starting from `0`, counted in declaration order.

| Enum Constant | `name()` | `ordinal()` |
| --- | --- | ---: |
| `CREATED` | `"CREATED"` | 0 |
| `PAID` | `"PAID"` | 1 |
| `CANCELLED` | `"CANCELLED"` | 2 |

Values `0`, `1`, and `2` are not stable business codes deliberately designed by the application. They are a byproduct of **current position in source code**. Changing the declaration order changes `ordinal()`.

That is the core difference between the two ways of storing enums in JPA.

## 2. Where Does `@Enumerated` Live in JPA?

JPA/Jakarta Persistence provides the standard `@Enumerated` annotation and `EnumType` enum in the `jakarta.persistence` package. In legacy JPA projects, the same concepts appear under the `javax.persistence` package.

Entity example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    protected PurchaseOrder() {
        // JPA requires a no-arg constructor.
    }
}
```

The `protected PurchaseOrder()` constructor satisfies JPA's entity instantiation requirement. Business code can declare additional parameterized constructors to create valid orders. A later section illustrates a complete class serving both uses.

The annotation:

```java
@Enumerated(EnumType.STRING)
private OrderStatus status;
```

states that when persisting and loading the `status` attribute, the JPA provider must map the enum **by name** rather than by position.

If changed to:

```java
@Enumerated(EnumType.ORDINAL)
private OrderStatus status;
```

the provider maps according to the **declaration order** of the enum constants.

The difference lies in the **value stored in the database**, not in the Java type of the attribute. In both cases, business code still uses `OrderStatus.PAID`.

## 3. Mapping by Name: `EnumType.STRING`

### 3.1. How Is the Data Stored?

With the enum:

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

and entity:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 20)
private OrderStatus status;
```

when saving `OrderStatus.PAID`, the stored data typically looks like:

| id | status |
| ---: | --- |
| 101 | CREATED |
| 102 | PAID |
| 103 | CANCELLED |

A simple SQL schema might use:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL
);
```

The JPA provider chooses how to bind JDBC parameters and generate DDL based on the database, dialect, and version; therefore **do not treat `VARCHAR` as a mandatory SQL type across every provider/database**. Some environments support native `ENUM` types or equivalent constraints. What matters is the **semantics of mapping by constant name strings**.

### 3.2. Advantages

**Readable data.** When inspecting SQL, DBAs and developers immediately see `PAID` instead of looking up which status number `1` represents.

**Insensitive to declaration order changes.** If the enum is reordered to:

```java
public enum OrderStatus {
    CANCELLED,
    CREATED,
    PAID
}
```

the `"PAID"` value in the database still maps back to `OrderStatus.PAID`, because the constant name has not changed.

**Safer when inserting constants in the middle.** Adding `SHIPPED` to the list does not turn existing `CREATED`, `PAID`, and `CANCELLED` strings into different statuses.

**Convenient for queries, logs, and reports.** Looking at an individual record, the data is relatively self-describing.

### 3.3. Disadvantages and Limitations

**Renaming an enum constant impacts existing data.** For instance, if the first version used:

```java
PAID
```

and a later version renamed it to:

```java
PAYMENT_COMPLETED
```

If the database still holds `"PAID"`, the JPA provider may fail to convert that string into the new enum, causing read errors. Do not treat an IDE rename refactor as sufficient to update stored data.

**Larger storage size than small integers** in many schemas, especially with very long names. However, actual performance and index size depend on database type, column type, cardinality, selectivity, and workload; do not assume `ORDINAL` is always significantly faster.

**Length and data rules must match.** If the column is `status VARCHAR(8)` yet an enum constant `PAYMENT_PENDING` is longer, write operations may fail. If the database uses a constraint allowing only three statuses, adding a fourth constant also requires migrating the constraint.

**Constant names become a storage contract.** When using `STRING`, renaming a constant is a **data format change** and must be managed similarly to schema changes.

## 4. Mapping by Order: `EnumType.ORDINAL`

### 4.1. How Is the Data Stored?

With the same enum:

```java
public enum OrderStatus {
    CREATED,   // ordinal 0
    PAID,      // ordinal 1
    CANCELLED  // ordinal 2
}
```

but the entity attribute uses:

```java
@Enumerated(EnumType.ORDINAL)
@Column(name = "status", nullable = false)
private OrderStatus status;
```

The table may store:

| id | status |
| ---: | ---: |
| 101 | 0 |
| 102 | 1 |
| 103 | 2 |

An illustrative schema:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status SMALLINT NOT NULL
);
```

The exact integer type generated or bound by the provider varies by provider, dialect, and schema configuration. The defining point is that `0` means the first constant, `1` means the second, and so on.

### 4.2. Risk When Changing Declaration Order

Suppose the table already contains:

```text
orders.id = 102
orders.status = 1       ← currently means PAID
```

Later, a developer edits the enum to:

```java
public enum OrderStatus {
    CREATED,    // 0
    CANCELLED,  // 1  ← swapped position
    PAID        // 2
}
```

Database data **does not change automatically**—it remains `1`. Yet the new code reads `1` and interprets it as `CANCELLED`. A paid order can suddenly be interpreted as cancelled.

This is a dangerous bug because there may be no exception: the program can **read successfully while misinterpreting business meaning**.

### 4.3. Risk When Inserting Constants in the Middle

Previous version:

```java
public enum OrderStatus {
    CREATED,    // 0
    PAID,       // 1
    CANCELLED   // 2
}
```

Next version:

```java
public enum OrderStatus {
    CREATED,          // 0
    PAYMENT_PENDING,  // 1  ← new
    PAID,             // 2
    CANCELLED         // 3
}
```

The two old values `1` and `2` now correspond to different statuses. In particular, old `CANCELLED` data stored as `2` now becomes `PAID`—again, a bug that can occur without throwing an exception.

Even if constants are only appended **at the end**, that practice turns declaration order into an implicit contract that must be preserved forever. A future "code cleanup" reorder can corrupt data.

### 4.4. Advantages

- Stored values are small integers, which can be advantageous in certain schemas or interchange formats already designed around ordinals.
- Not directly affected by **renaming** constants as long as positions stay unchanged.
- Java code keeps enum typing and `@Enumerated` has standard semantics.

However, these advantages rarely outweigh the risks of enum evolution on long-lived data. For business statuses that can evolve, `ORDINAL` usually demands much stricter migration discipline.

## 5. Direct Comparison: `STRING` vs. `ORDINAL`

| Criterion | `EnumType.STRING` | `EnumType.ORDINAL` |
| --- | --- | --- |
| Stored value for `OrderStatus.PAID` | `"PAID"` | `1` if `PAID` is in second position |
| Conversion rule | By constant name | By declaration index, starting at `0` |
| Readability in database | High | Requires consulting exact enum version |
| Reordering constants | Typically preserves data meaning | Can silently cause data misinterpretation |
| Inserting constant mid-list | Preserves meaning of old strings | Can shift meaning of old numbers |
| Renaming constant | Requires data migration/compatibility strategy | Unaffected if ordinal stays fixed |
| Deleting constant present in data | Old data may fail to load | May shift indices or go out of range |
| Common DDL | `VARCHAR` / equivalent | `SMALLINT` / `INTEGER` / equivalent |
| Self-describing data | Relatively good | Poor |
| Source code coupling | Coupled to constant names | Coupled to constant order |
| When to consider | Most business statuses | Cases with clear rationale and strict order-immutability controls |

**The generally preferred choice for business entities is `EnumType.STRING`**, because being able to reorder an enum without corrupting old data meanings outweighs minor advantages of numeric representation. Nonetheless, `STRING` still requires migration workflows when renaming or removing statuses.

## 6. Writing a Complete Entity with `EnumType.STRING`

Suppose an order management application declares the enum and entity in two files:

**`OrderStatus.java`**

```java
public enum OrderStatus {
    CREATED,
    PAID,
    CANCELLED
}
```

**`PurchaseOrder.java`**

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 20)
    private OrderStatus status;

    @Column(name = "customer_name", nullable = false, length = 120)
    private String customerName;

    protected PurchaseOrder() {
        // JPA instantiates entity when needed.
    }

    public PurchaseOrder(String customerName) {
        if (customerName == null || customerName.isBlank()) {
            throw new IllegalArgumentException("customerName");
        }
        this.customerName = customerName.trim();
        this.status = OrderStatus.CREATED;
    }

    public void markPaid() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException(
                "Only a created order can be marked paid"
            );
        }
        status = OrderStatus.PAID;
    }

    public void cancel() {
        if (status != OrderStatus.CREATED) {
            throw new IllegalStateException(
                "Only a created order can be cancelled"
            );
        }
        status = OrderStatus.CANCELLED;
    }

    public Long getId() {
        return id;
    }

    public OrderStatus getStatus() {
        return status;
    }

    public String getCustomerName() {
        return customerName;
    }
}
```

Here:

- `@Entity` declares a JPA entity.
- `@Id` and `@GeneratedValue` define primary key generation.
- `@Enumerated(EnumType.STRING)` specifies persisting `OrderStatus` by name.
- `@Column(nullable = false, length = 20)` describes column metadata.
- The business constructor initializes status to `CREATED` on new orders.
- Methods `markPaid()` and `cancel()` keep state transition rules in the domain layer rather than letting callers invoke an arbitrary setter.

Example persisting in a resource-local transaction:

```java
EntityManager em = entityManagerFactory.createEntityManager();

try {
    em.getTransaction().begin();

    PurchaseOrder order = new PurchaseOrder("Nguyễn An");
    em.persist(order);

    order.markPaid();

    em.getTransaction().commit();
} catch (RuntimeException ex) {
    if (em.getTransaction().isActive()) {
        em.getTransaction().rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

While managed, the JPA provider tracks the `status` change and synchronizes when needed. The `status` column value for the new entity after the transaction succeeds will correspond to `PAID`, provided the schema and constraints are compatible.

In applications using Spring/Jakarta EE, transactions may be managed by the framework/container; the snippet above only illustrates the resource-local case.

### What Must Change to Switch to `ORDINAL`?

In the entity, the corresponding mapping is:

```java
@Enumerated(EnumType.ORDINAL)
@Column(name = "status", nullable = false)
private OrderStatus status;
```

However, if the table already contains string data `"CREATED"`, `"PAID"`, `"CANCELLED"`, **you cannot safely just edit the annotation**. Data, column type, and constraint migrations are required.

## 7. What Happens If `@Enumerated` Is Omitted?

A frequently encountered entity snippet is:

```java
@Entity
public class Payment {
    @Id
    private Long id;

    private PaymentStatus status;
}
```

Under traditional enum mapping, omitting an explicit annotation typically results in mapping **by ordinal**. However, newer versions of Jakarta Persistence introduce additional inference rules when an enum uses `@EnumeratedValue`. Thus, do not take a default behavior from an older version and treat it as an unchangeable rule forever.

To keep code self-documenting and easy to review, **write the mapping type explicitly**:

```java
@Enumerated(EnumType.STRING)
private PaymentStatus status;
```

Another detail: writing `@Enumerated` without arguments defaults the `value` element of the annotation to `EnumType.ORDINAL`. That is why the following two declarations should not be mistaken for `STRING`:

```java
@Enumerated
private PaymentStatus status;

// Equivalent to ordinal mapping intent:
@Enumerated(EnumType.ORDINAL)
private PaymentStatus status;
```

The snippet above only illustrates **two alternative declarations** for the same attribute, not two fields coexisting in one class.

### Note on `@EnumeratedValue` in Newer Jakarta Persistence Versions

Jakarta Persistence 3.2 introduced `@EnumeratedValue` to allow an enum to declare an **explicit mapped value** rather than relying solely on `name()`/`ordinal()`. This capability has specific rules regarding field types and JPA provider compatibility. When using earlier JPA versions or writing code portable across environments, do not assume the new annotation is available.

The key point for this lesson: **traditional `@Enumerated(EnumType.STRING)` maps constant names**, while **traditional `@Enumerated(EnumType.ORDINAL)` maps positions**. When custom business code values are needed, consider explicit solutions such as `AttributeConverter` or `@EnumeratedValue` when the spec/provider version supports it.

## 8. Querying with Enums: JPQL Differs from Direct SQL

When using JPQL, you work with **Java enum attributes**, without manually converting the enum to a string or integer.

Example querying paid orders:

```java
List<PurchaseOrder> paidOrders = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.status = :status",
    PurchaseOrder.class
).setParameter("status", OrderStatus.PAID)
 .getResultList();
```

`:status` accepts `OrderStatus.PAID`. The provider translates the parameter to the database representation based on the attribute's mapping: `STRING` or `ORDINAL`.

Keep strong typing as shown above rather than passing `"PAID"` into a JPQL parameter of enum type:

```java
// Prone to parameter type mismatch; should not be the default approach.
.setParameter("status", "PAID")
```

With Criteria API, the principle is identical: predicates compare against `OrderStatus.PAID` matching the enum attribute type.

### When Using Native SQL

Native SQL operates directly on the physical representation in the DB. For example, on a `VARCHAR` column stored by `STRING`:

```sql
SELECT id, status
FROM orders
WHERE status = 'PAID';
```

If the system still stores by `ORDINAL`:

```sql
SELECT id, status
FROM orders
WHERE status = 1;
```

The second SQL query only means `PAID` if the active version of the enum places `PAID` at position `1`. Hard-coding `1` in scripts, reports, or other services spreads ordering fragility outside the Java application.

When using `EntityManager.createNativeQuery()`, the method call is standard JPA API, yet the SQL string inside still depends on the schema and stored representation.

## 9. An Enum Is Not a Complete Business State Machine

An `enum` restricts the set of valid states in Java; it **does not automatically enforce** state transition rules or protect data when another actor executes SQL directly.

Example:

```java
public void markPaid() {
    if (status != OrderStatus.CREATED) {
        throw new IllegalStateException(
            "Invalid transition to PAID"
        );
    }
    status = OrderStatus.PAID;
}
```

This method enforces the transition from `CREATED` to `PAID`. Yet the SQL statement:

```sql
UPDATE orders
SET status = 'PAID'
WHERE id = 101;
```

can rewrite the status without running the Java method, unless schemas/triggers or other mechanisms prevent it.

Responsibilities should be separated:

| Responsibility | Typical Mechanism |
| --- | --- |
| List of status names in Java | `enum OrderStatus` |
| Status representation in DB | `@Enumerated`, converter, or other mapping mechanism |
| State transition rules | Business methods, service/domain logic |
| Forbidding `NULL` | `NOT NULL` in DB; `@Column(nullable = false)` is metadata |
| Restricting allowed DB values | `CHECK`, native enum, lookup table, constraints |
| Preventing concurrent transaction overwrites | `@Version`, locking, transaction strategy |
| Handling data structure changes | Migration scripts and deployment workflows |

Enum mapping **does not replace** data integrity measures.

## 10. `NULL` and Invalid Values

Suppose the attribute is:

```java
@Enumerated(EnumType.STRING)
@Column(nullable = false)
private OrderStatus status;
```

Java `null` and SQL `NULL` must be handled explicitly. `@Column(nullable = false)` expresses intent that the column rejects null; the application must ensure the actual schema has `NOT NULL` and avoid putting entities into missing-data states.

An enum without an `UNKNOWN` value can still hold `null` because enums are Java reference types. If the domain requires every order to always have a status, assign a valid initial value in the business constructor and protect with a DB constraint.

### Data Outside the Java Value Set

If the column contains `"ARCHIVED"` while the enum has no `ARCHIVED` constant, reading via `STRING` may fail when the provider converts the value into the enum.

With `ORDINAL`, if the column contains `99` while the enum only has 3 constants, conversion can also fail. Even more dangerous is when the number **still falls within range** yet carries a different meaning due to reordering; in that case no technical error may occur.

Do not blindly turn every unknown code into an arbitrary valid state. If an "unknown value" model is required, design an explicit policy for data compatibility, error detection, and logging.

## 11. Using Database Constraints for Enums

### 11.1. With `EnumType.STRING`

A constraint can express the allowed value set:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    CONSTRAINT chk_orders_status
        CHECK (status IN ('CREATED', 'PAID', 'CANCELLED'))
);
```

Advantage: the database rejects `"DONE"` written by another script if it is outside the allowed set.

Trade-off: when adding `SHIPPED`, a migration must expand the constraint before the application starts writing the new value. Syntax for altering constraints differs across PostgreSQL, MySQL, Oracle, and other RDBMSs.

### 11.2. With `EnumType.ORDINAL`

Numeric values can be restricted to the current set:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status SMALLINT NOT NULL,
    CONSTRAINT chk_orders_status
        CHECK (status IN (0, 1, 2))
);
```

However, a numeric constraint **does not solve ordinal meaning changes**. When code changes `1` from `PAID` to `CANCELLED`, the DB still considers `1` completely valid.

This demonstrates that SQL validity and business correctness do not always align.

### 11.3. Native Enum or Lookup Table

Some databases offer native enum types; some systems choose a lookup table:

```sql
CREATE TABLE order_statuses (
    code VARCHAR(20) PRIMARY KEY,
    display_name VARCHAR(100) NOT NULL
);

INSERT INTO order_statuses(code, display_name)
VALUES
    ('CREATED', 'Created'),
    ('PAID', 'Paid'),
    ('CANCELLED', 'Cancelled');
```

Then `orders.status` can hold a foreign key referencing `order_statuses.code`. That is a schema decision beyond choosing `@Enumerated`. For value sets needing configuration data, multilingual descriptions, or runtime mutability, a **lookup table and separate entity** may be better suited than a hard-coded enum.

Do not create a Java enum if the actual set of statuses must be freely added, edited, or deleted by administrators at runtime.

## 12. Reordering, Adding, Removing, or Renaming Enums in a Running System

Treat a persistent enum as a **versioned data format**. Every change in source code must be evaluated against existing records.

### Case A: Reordering Declarations

Initially:

```java
CREATED, PAID, CANCELLED
```

Later:

```java
CANCELLED, CREATED, PAID
```

- With `STRING`: old strings continue matching the right constant names.
- With `ORDINAL`: old numbers carry new meanings; to preserve data you must migrate all affected numbers per the actual mapping.

### Case B: Inserting a Constant Mid-List

```java
CREATED, PAYMENT_PENDING, PAID, CANCELLED
```

- `STRING`: old strings stay valid, though DB constraints may need `PAYMENT_PENDING` added; older application instances may fail to read the new value.
- `ORDINAL`: `PAID` and `CANCELLED` shift positions; old data becomes wrong without migration.

### Case C: Renaming a Constant

```java
PAID  // previous version
PAYMENT_COMPLETED  // next version
```

- `STRING`: requires migrating old strings or using an appropriate dual-reading compatibility mechanism during rollout.
- `ORDINAL`: if order remains intact, numbers do not change; yet business logic and external APIs may still need updates.

### Case D: Deleting a Constant

Removing `CANCELLED` from Java while the database still holds matching rows can cause load errors.

With `ORDINAL`, deleting a middle constant also shifts every subsequent ordinal. Verify legacy data, handle existing rows, and control ordering before deploying the new version.

### Case E: Two Application Versions Running Concurrently

During rolling deployments, the new version may write status `SHIPPED` before the old version knows it. With `STRING`, the old version may fail to deserialize the new string. With `ORDINAL`, the risk can even be misinterpreting the number.

Thus, supporting zero-downtime deployment may require a **compatibility phase**, such as expanding the schema first, keeping old/new versions able to read both statuses, and deferring writes of the new value until all instances are upgraded.

## 13. Migrating from `ORDINAL` to `STRING`

Switching from numbers to strings is a common change to eliminate enum reordering risks. Do not merely edit:

```java
@Enumerated(EnumType.ORDINAL)
```

to:

```java
@Enumerated(EnumType.STRING)
```

on a table that already contains data. The provider will try to read numbers as enum name strings or write strings into a numeric column, causing errors or mismatched data.

### 13.1. Build a Mapping Table from the Old Version

Suppose the version that wrote the data had the enum:

| Old Value in DB | Meaning |
| ---: | --- |
| 0 | CREATED |
| 1 | PAID |
| 2 | CANCELLED |

The mapping table must be taken from the **exact code version that actually wrote the data**. If the enum was ever reordered in the past without migration, some values may already hold shifted meanings. Never blindly treat the current enum as sufficient proof for converting all history.

### 13.2. Add a New Column and Convert Under Control

Illustrative SQL on a DBMS supporting `CASE`:

```sql
ALTER TABLE orders
ADD COLUMN status_name VARCHAR(20);

UPDATE orders
SET status_name = CASE status
    WHEN 0 THEN 'CREATED'
    WHEN 1 THEN 'PAID'
    WHEN 2 THEN 'CANCELLED'
    ELSE NULL
END;
```

Check records that failed conversion:

```sql
SELECT id, status
FROM orders
WHERE status_name IS NULL;
```

If the query returns rows, investigate the cause before applying stricter constraints. Do not assign an arbitrary default status to unknown data without business verification.

Once data is converted properly, you can add an appropriate constraint:

```sql
ALTER TABLE orders
ADD CONSTRAINT chk_orders_status_name
CHECK (status_name IN ('CREATED', 'PAID', 'CANCELLED'));
```

And set `NOT NULL` once all rows are verified valid; exact syntax depends on the RDBMS.

### 13.3. Multi-Version Compatible Deployment

For systems that can pause writes during migration, the steps are straightforward: ensure backups, run controlled migration, switch the mapping, verify, and resume traffic.

For systems requiring rolling deployments, a more specific plan is needed: add the new column, dual-write both representations where necessary, backfill, gradually shift reads, confirm all instances are upgraded, and only then drop the old column. This is the *expand–migrate–contract* pattern. Not every system needs this complexity, yet **never ignore the possibility of old and new versions writing concurrently during deployment**.

### 13.4. Renaming Enum Strings Is Also a Migration

If using `STRING` and renaming `PAID` to `PAYMENT_COMPLETED`:

```sql
UPDATE orders
SET status = 'PAYMENT_COMPLETED'
WHERE status = 'PAID';
```

Logically this is simple, yet in rolling deployments the code change, constraint update, and data migration must be coordinated so older instances do not choke on the new value. Audit all consumers of the string, including APIs, jobs, consumers, reports, and integrated systems.

## 14. When the Enum Name Is Not the Desired Storage Code: `AttributeConverter`

Some systems prefer stable, compact codes in the DB, for example:

| Java Enum | DB Code | Meaning |
| --- | --- | --- |
| `CREATED` | `"C"` | Newly created |
| `PAID` | `"P"` | Paid |
| `CANCELLED` | `"X"` | Cancelled |

Codes `"C"`, `"P"`, and `"X"` **neither match `name()` nor are `ordinal()`**. On Jakarta Persistence versions supporting `AttributeConverter`, you can define an explicit mapping.

**`OrderStatus.java`**

```java
public enum OrderStatus {
    CREATED("C"),
    PAID("P"),
    CANCELLED("X");

    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }

    public String getCode() {
        return code;
    }

    public static OrderStatus fromCode(String code) {
        for (OrderStatus value : values()) {
            if (value.code.equals(code)) {
                return value;
            }
        }
        throw new IllegalArgumentException(
            "Unknown order status code: " + code
        );
    }
}
```

**`OrderStatusConverter.java`**

```java
import jakarta.persistence.AttributeConverter;
import jakarta.persistence.Converter;

@Converter(autoApply = false)
public class OrderStatusConverter
        implements AttributeConverter<OrderStatus, String> {

    @Override
    public String convertToDatabaseColumn(OrderStatus attribute) {
        return attribute == null ? null : attribute.getCode();
    }

    @Override
    public OrderStatus convertToEntityAttribute(String dbData) {
        return dbData == null ? null : OrderStatus.fromCode(dbData);
    }
}
```

**In the entity:**

```java
import jakarta.persistence.Column;
import jakarta.persistence.Convert;

@Convert(converter = OrderStatusConverter.class)
@Column(name = "status_code", length = 1, nullable = false)
private OrderStatus status;
```

In this example, `OrderStatus.PAID` is stored as `"P"`. If later the Java constant is renamed to `PAYMENT_COMPLETED` while **keeping `code = "P"`**, existing data still maps cleanly to the renamed constant without altering stored codes. Of course, all references to the constant name in code must still be updated.

### Important Notes on Converters

- **Do not place both `@Enumerated` and `@Convert` on the same enum attribute** hoping both will work together; they are competing mapping strategies.
- `@Converter(autoApply = false)` requires attributes to specify the converter via `@Convert`. Using `autoApply = true` automatically applies the converter to attributes of that enum type within the persistence unit per standard rules; weigh the blast radius carefully.
- The converter must handle `null` and unrecognized values under a clear policy. Throwing an exception on invalid codes catches bad data, though a separate compatibility strategy may be needed when multiple application versions run concurrently.
- DB data and constraints must match `"C"`, `"P"`, `"X"`, no longer `"CREATED"`/`"PAID"`/`"CANCELLED"`.
- A stable-code converter does not automatically make the whole system compatible when introducing a status unknown to older instances.

This solution fits when **storage codes are an independent business contract decoupled from class/enum names**, rather than merely an attempt to save a few bytes.

## 15. `@EnumeratedValue` as Another Direction in Newer Jakarta Persistence

In Jakarta Persistence 3.2, `@EnumeratedValue` provides a way to declare the database value on a `final` field of an enum, with type requirements matching `EnumType`. Conceptually, if the API/provider supports that version:

```java
public enum OrderStatus {
    CREATED("C"),
    PAID("P"),
    CANCELLED("X");

    @jakarta.persistence.EnumeratedValue
    private final String code;

    OrderStatus(String code) {
        this.code = code;
    }
}
```

With `String` data type, this mechanism represents the enum using the declared string field rather than forcing `name()`. Supported types and inference rules must follow the specific specification version.

Do not copy this snippet into projects running Jakarta Persistence 3.0/3.1 or `javax.persistence` without checking API and provider support: the annotation may not exist yet. If the project must support multiple JPA versions, `AttributeConverter` is usually the more familiar solution.

The key distinction for this lesson is between:

- **By enum name**: traditional `@Enumerated(EnumType.STRING)`.
- **By enum position**: `@Enumerated(EnumType.ORDINAL)`.
- **By explicitly mapped value**: converter or `@EnumeratedValue` feature when supported by the environment.

They must not be combined simultaneously on the same attribute expecting the provider to merge results.

## 16. Collections and Maps Containing Enums in JPA

It is not only standalone enum fields that need mapping. An entity can also store a **collection of enums**.

Suppose a customer has multiple notification channels enabled:

```java
public enum NotificationChannel {
    EMAIL,
    SMS,
    PUSH
}
```

Collection mapping:

```java
import jakarta.persistence.CollectionTable;
import jakarta.persistence.Column;
import jakarta.persistence.ElementCollection;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.FetchType;
import jakarta.persistence.JoinColumn;

@ElementCollection(fetch = FetchType.LAZY)
@CollectionTable(
    name = "customer_channels",
    joinColumns = @JoinColumn(name = "customer_id")
)
@Enumerated(EnumType.STRING)
@Column(name = "channel", nullable = false, length = 20)
private java.util.Set<NotificationChannel> channels =
    new java.util.HashSet<>();
```

This example sits inside a `Customer` entity with an `@Id`. The `customer_channels` table may hold rows:

| customer_id | channel |
| ---: | --- |
| 42 | EMAIL |
| 42 | PUSH |

Here, `@Enumerated(EnumType.STRING)` applies to the **enum elements inside the collection**, and each element is stored as a value associated with the owner via `customer_id`.

A map using an enum as its **key** may need `@MapKeyEnumerated` per JPA `Map` mapping rules, such as `@MapKeyEnumerated(EnumType.STRING)`. Distinguish the annotation for keys from the annotation for values so neither side is accidentally mis-mapped.

Collection types also require separate attention to owner keys, uniqueness, ordering, schema, and fetching. `@Enumerated` only solves **how each individual enum value is represented**, not the entire relational structure of the collection.

## 17. Sorting, Filtering, and Comparing Enums in the Database

A common misconception is assuming Java enum declaration order is always reflected when SQL sorts.

With `STRING`:

```sql
SELECT status
FROM orders
ORDER BY status;
```

the database usually sorts by string/collation rules, e.g., `CANCELLED`, `CREATED`, `PAID`. This is **lexicographical order**, not the workflow progression order of an order.

With `ORDINAL`, SQL sorts numbers `0, 1, 2` according to the enum order **in the version that wrote the data**. Yet that order still might not reflect priority or true business ordering, and becomes hazardous if the list is reordered in code.

If business logic wants:

```text
CREATED → PAID → CANCELLED
```

or priority order:

```text
HIGH → MEDIUM → LOW
```

model **sort order** as explicit information when needed in reports/queries, rather than relying accidentally on `name()` or `ordinal()`.

SQL example:

```sql
SELECT id, status
FROM orders
ORDER BY CASE status
    WHEN 'CREATED' THEN 1
    WHEN 'PAID' THEN 2
    WHEN 'CANCELLED' THEN 3
    ELSE 99
END;
```

This statement illustrates the concept of sort order; in a real project you can place business ordering in a lookup table or a separate mapping/projection if it is important data needing flexible changes.

## 18. Transmitting Enums via APIs/Messages Differs from Storing Enums in the DB

REST DTO example:

```java
public record OrderResponse(
    Long id,
    OrderStatus status
) {}
```

JSON serialization often has its own enum representation rules, depending on the Jackson library or configuration. `@Enumerated(EnumType.STRING)` dictates **how JPA maps the enum to the database**, and does not automatically standardize REST API JSON.

A system can:

- Store `"P"` in the database using an `AttributeConverter`.
- Use `OrderStatus.PAID` in Java.
- Return `"paid"` or `"PAID"` in JSON depending on the API contract.

These three layers can choose different representations, and each layer needs a compatibility policy across upgrades. Never rename an enum constant just to fix JSON if doing so inadvertently alters `STRING` data persisted by JPA. When needed, use DTOs and explicit mapping at the API boundary.

## 19. Common Misconceptions

**Misconception 1: "Ordinal is a fixed ID for the enum."**

`ordinal()` is a positional index, not a business ID. If you want fixed codes, design explicit codes or use a converter/standard capability.

**Misconception 2: "Just changing the annotation converts the data."**

Switching `ORDINAL` ↔ `STRING` changes the storage format. You must migrate data, column types, and constraints; it is not just a Java code change.

**Misconception 3: "STRING never needs migrations."**

Renaming or removing enum constants present in stored data still requires handling legacy values. Adding constants may require updating CHECK/native enums/older application versions.

**Misconception 4: "Omitting `@Enumerated` defaults to STRING."**

Do not assume this. In traditional mapping, omitting the annotation or using `EnumType.ORDINAL` maps by ordinal number; newer versions add specific inference rules. Writing the chosen strategy explicitly avoids ambiguity.

**Misconception 5: "Ordinal numbers start at 1."**

Java `ordinal()` starts at `0`. `PAID` in the second position has ordinal `1`, not `2`.

**Misconception 6: "`@Enumerated` guarantees only valid statuses are stored in the DB."**

The annotation only describes mapping rules. Database constraints and transactions determine what data constraints are actually enforced.

**Misconception 7: "Enum codes in the API are identical to codes in SQL."**

JSON serializers, JPA, and the database are separate layers; each layer can choose its own format.

**Misconception 8: "Adding `UNKNOWN` is enough to read any unexpected data."**

When the DB holds an unmappable value, providers/converters do not automatically pick `UNKNOWN` unless explicit logic supports it. If you decide to support an unknown status, design that policy intentionally and avoid silently masking corrupt data.

## 20. Practice Exercises

### Exercise 1: Predict Stored Data

Given the enum:

```java
public enum ShippingMethod {
    STANDARD,
    EXPRESS,
    PICKUP
}
```

The entity has:

```java
@Enumerated(EnumType.STRING)
private ShippingMethod method;
```

If the Java value is `ShippingMethod.EXPRESS`, what does the DB store?

**Answer:** `"EXPRESS"` under name mapping. If the annotation is changed to `EnumType.ORDINAL`, the value will be `1` according to the current order.

### Exercise 2: Spot the Bug When Adding an Enum Constant

Version 1:

```java
public enum Priority {
    LOW, MEDIUM, HIGH
}
```

The DB uses ordinal and currently stores `2` for `HIGH`.

Version 2:

```java
public enum Priority {
    LOW, URGENT, MEDIUM, HIGH
}
```

**Question:** Which enum does DB `2` now correspond to? What happens to old high-priority records?

**Answer:** `2` is now `MEDIUM`. Records that previously belonged to `HIGH` get interpreted as `MEDIUM` unless data is migrated.

### Exercise 3: Renaming Under `STRING`

Initially the DB has:

```text
status = "PAID"
```

New Java code only has:

```java
PAYMENT_COMPLETED
```

**Question:** Why can loading the record fail?

**Answer:** Name mapping looks for a constant matching `"PAID"`, yet that constant was removed/renamed. A controlled migration or compatibility mechanism is needed.

### Exercise 4: Choosing a Solution for Enterprise Standard Codes

A system must store statuses using codes `"C"`, `"P"`, `"X"` already used for years by another application; Java enum names may change.

**Question:** Should it rely on `ordinal()`?

**Answer:** No. Use explicitly defined stable codes mapped with `AttributeConverter`, or use equivalent mapped-value features if supported by the Jakarta Persistence/provider version. This decouples storage format from Java constant positions.

### Exercise 5: Deployment Design

An application runs multiple instances with rolling deployment. A new version adds `SHIPPED` to the enum, the DB stores `STRING`, and a CHECK constraint currently allows only the three old statuses.

**Question:** Besides adding the Java constant, what else must be prepared?

**Hint:** Expand CHECK/DDL, evaluate whether older application instances can read `SHIPPED` data, sequence enabling writes of the new status, prepare migrations, and run integration tests against the target DB.

## 21. Decision Rules for Real-World Projects

When adding an enum attribute to an entity, walk through these questions:

1. **Is this a finite, stable value set in Java?** If data changes dynamically via runtime configuration, consider a lookup table/separate entity.
2. **Must data survive across multiple releases?** If yes, prefer `STRING` or explicit codes over code-order-fragile ordinals.
3. **Can enum constant names change?** If renaming is needed without changing storage codes, consider `AttributeConverter` or `@EnumeratedValue` on supported environments.
4. **What format does the database already store?** Know before editing annotations; migrate if switching formats.
5. **What constraints exist on the column?** Check column type, `NOT NULL`, `CHECK`, native enum/lookup table, and length.
6. **Do other systems or versions read/write the same data?** Design backward/forward compatibility, especially during rolling deployments.
7. **Are business sorting or calculations needed on statuses?** Decouple sort order/transition rules from `name()` and `ordinal()`.
8. **Is there historical data with corrupted meanings due to past enum reordering?** If so, analyze real data before migrating to avoid overwriting information further.

For most standard business entities, an explicit mapping:

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 32)
private OrderStatus status;
```

is a sensible starting point. When the enterprise already has an immutable code set, a converter or explicit value mapping fits better. `ORDINAL` should only be used if the team accepts and fully governs treating **enum order as a data contract**.

## Conclusion

`@Enumerated` bridges **Java enums** and **values stored in relational tables**. `EnumType.STRING` stores constant names, is readable, and carries low risk when inserting or reordering statuses; `EnumType.ORDINAL` stores constant positions, may be more compact, yet easily corrupts legacy data meaning if Java declaration order changes.

Neither choice solves all data evolution problems automatically. `STRING` needs migrations on renames, while `ORDINAL` requires strictly guarding order or performing numeric migrations. When stable business codes independent of enum names and positions are required, use explicit value mappings suited to your JPA version.

Whenever writing an enum field in an entity, ask yourself: **"What value is actually written to the database today, and how will future versions of code interpret that value?"** Answering that question prevents one of the hardest persistence bugs to spot: records that load cleanly technically yet are misinterpreted semantically.
