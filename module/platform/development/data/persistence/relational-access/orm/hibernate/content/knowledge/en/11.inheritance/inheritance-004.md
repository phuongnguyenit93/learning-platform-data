# Entity Inheritance with TABLE_PER_CLASS in Hibernate

When a Java system has multiple entity classes inheriting from a parent class, Hibernate must decide how to map **an in-memory inheritance tree** to **relational tables**. JPA provides the `InheritanceType.TABLE_PER_CLASS` strategy: **each concrete entity class has its own table, and that table also contains the columns inherited from the parent class**.

This strategy makes sense when entity types share some data while still needing independent tables for each type. In return, when querying through the parent type, Hibernate typically must combine data from multiple tables using SQL `UNION ALL` (or an equivalent SQL structure). That affects ID generation, the ability to create shared foreign keys, polymorphic query performance, and schema changes.

This lesson analyzes all of those aspects using a payment model with two types: card payment and bank transfer.

## 1. From Java Inheritance to Entity Inheritance

Suppose two payment types share common attributes:

- Payment ID.
- Business reference code.
- Amount.
- Creation timestamp.
- Payment status.

Each type also has specific data:

- **CardPayment**: transaction authorization code, last four digits of the card.
- **BankTransferPayment**: bank transaction reference, bank code.

In Java, this can be modeled as:

```text
                   Payment (abstract)
                  /                   \
         CardPayment             BankTransferPayment
       authorizationCode          bankReference
       cardLastFour               bankCode
```

Inheritance enables sharing Java attributes and behavior. However, Java's parent–child relationship has no direct representation in the relational model. Hibernate must choose an **inheritance mapping strategy**.

Three common JPA strategies:

| Strategy | Table Structure | Key Characteristics |
|---|---|---|
| `SINGLE_TABLE` | One table containing all types, usually with a discriminator | Convenient polymorphic queries; many subtype-specific columns may be NULL |
| `JOINED` | Parent table for shared attributes, child tables for specific attributes | Normalized data; loading a subtype typically requires a JOIN |
| `TABLE_PER_CLASS` | Each concrete entity class has a table containing both shared and specific attributes | Querying a single subtype is simple; querying the parent type typically requires UNION |

This lesson focuses on the third row. A common point of confusion: `TABLE_PER_CLASS` **does not mean every class in the hierarchy necessarily has a table**; rather, every **concrete entity class** needs a table storing its instances. If the parent class `Payment` is abstract, there are no direct instances of the parent class to store in a `payments` table. If the parent class is a concrete entity, it can also have its own table to store records of that class itself.

## 2. Declaration Syntax: `@Inheritance(strategy = TABLE_PER_CLASS)`

The `@Inheritance` annotation is declared on the **root entity of the hierarchy**:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;

@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment {
    // Shared attributes of the hierarchy
}
```

Subtypes are marked with `@Entity` and extend `Payment`:

```java
@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment {
    // Attributes specific to card payments
}

@Entity
@Table(name = "bank_transfer_payments")
public class BankTransferPayment extends Payment {
    // Attributes specific to bank transfers
}
```

Hibernate recognizes this as a single **entity inheritance hierarchy**. Therefore, `Payment` can serve as an input type in HQL, query APIs, and ORM-level associations, even though each subtype has its own physical table.

**Do not repeat `@Inheritance` on each subclass.** The strategy is determined at the root entity of the hierarchy.

### Is `@DiscriminatorColumn` Needed?

With `SINGLE_TABLE`, the discriminator distinguishes entity types within **one shared table**. With `TABLE_PER_CLASS`, the entity type is identified primarily by the **specific table** containing the row. When running a UNION-style polymorphic query, Hibernate may add a type-distinguishing column **in the combined SQL result** to know which subclass a row belongs to.

That distinguishing column can be an expression or synthetic value in SQL; **it should not be assumed to be a physical discriminator stored in every table** like in a `SINGLE_TABLE` design. Thus, `@DiscriminatorColumn` is normally not needed for a `TABLE_PER_CLASS` model.

## 3. Complete Entity Example

We will use a root entity `Payment` whose ID is generated from a **shared sequence across the entire hierarchy**. Sequence selection is explained in detail in the identifier section.

### 3.1. Abstract Root `Payment`

```java
package com.example.billing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Version;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
@SequenceGenerator(
    name = "payment_ids",
    sequenceName = "payment_hierarchy_seq",
    allocationSize = 1
)
public abstract class Payment {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_ids"
    )
    private Long id;

    @Column(name = "reference_code", nullable = false, length = 64)
    private String referenceCode;

    @Column(name = "amount", nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 24)
    private PaymentStatus status;

    @Version
    private long version;

    protected Payment() {}

    protected Payment(String referenceCode, BigDecimal amount) {
        this.referenceCode = Objects.requireNonNull(referenceCode);
        this.amount = Objects.requireNonNull(amount);
        this.createdAt = Instant.now();
        this.status = PaymentStatus.PENDING;
    }

    public Long getId() { return id; }
    public String getReferenceCode() { return referenceCode; }
    public BigDecimal getAmount() { return amount; }
    public Instant getCreatedAt() { return createdAt; }
    public PaymentStatus getStatus() { return status; }

    public void markCompleted() {
        this.status = PaymentStatus.COMPLETED;
    }
}

enum PaymentStatus {
    PENDING, COMPLETED, FAILED
}
```

Key points:

- `@Entity` on `Payment` lets Hibernate treat it as an **entity type** and support polymorphic queries by `Payment`.
- `abstract` means the application does not instantiate `new Payment(...)` directly. Only concrete subtypes are instantiated.
- The `id`, `referenceCode`, `amount`, `createdAt`, `status`, and `version` attributes are **inherited attributes** included in each subtype table's mapping.
- `@Version` enables optimistic locking for each concrete entity on modification.
- `@SequenceGenerator` is declared on the root so subtypes use **one shared ID generation source**.

Actual table and column names are determined by mapping and naming strategies; illustrative SQL statements in this lesson intentionally use the explicit names shown.

### 3.2. Card Payment Subtype

```java
package com.example.billing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment {

    @Column(name = "authorization_code", nullable = false, length = 80)
    private String authorizationCode;

    @Column(name = "card_last_four", nullable = false, length = 4)
    private String cardLastFour;

    protected CardPayment() {}

    public CardPayment(
        String referenceCode,
        BigDecimal amount,
        String authorizationCode,
        String cardLastFour
    ) {
        super(referenceCode, amount);
        this.authorizationCode =
            Objects.requireNonNull(authorizationCode);
        this.cardLastFour = Objects.requireNonNull(cardLastFour);
    }

    public String getAuthorizationCode() {
        return authorizationCode;
    }

    public String getCardLastFour() {
        return cardLastFour;
    }
}
```

The `card_payments` table contains both the shared columns inherited from `Payment` and the specific columns `authorization_code` and `card_last_four`.

### 3.3. Bank Transfer Payment Subtype

```java
package com.example.billing;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Table;
import java.math.BigDecimal;
import java.util.Objects;

@Entity
@Table(name = "bank_transfer_payments")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference", nullable = false, length = 100)
    private String bankReference;

    @Column(name = "bank_code", nullable = false, length = 24)
    private String bankCode;

    protected BankTransferPayment() {}

    public BankTransferPayment(
        String referenceCode,
        BigDecimal amount,
        String bankReference,
        String bankCode
    ) {
        super(referenceCode, amount);
        this.bankReference =
            Objects.requireNonNull(bankReference);
        this.bankCode = Objects.requireNonNull(bankCode);
    }

    public String getBankReference() {
        return bankReference;
    }

    public String getBankCode() {
        return bankCode;
    }
}
```

The `bank_transfer_payments` table also contains the shared columns along with its specific `bank_reference` and `bank_code` columns. **There is no mandatory `payments` table storing shared parts** in this abstract-root example.

## 4. The Resulting Relational Schema

You can visualize Hibernate/DDL migrations creating:

```sql
-- Illustrative DDL using PostgreSQL-like syntax.
create sequence payment_hierarchy_seq
start with 1
increment by 1;

create table card_payments (
    id bigint primary key,
    reference_code varchar(64) not null,
    amount numeric(15, 2) not null,
    created_at timestamp not null,
    status varchar(24) not null,
    version bigint not null,
    authorization_code varchar(80) not null,
    card_last_four varchar(4) not null
);

create table bank_transfer_payments (
    id bigint primary key,
    reference_code varchar(64) not null,
    amount numeric(15, 2) not null,
    created_at timestamp not null,
    status varchar(24) not null,
    version bigint not null,
    bank_reference varchar(100) not null,
    bank_code varchar(24) not null
);
```

The SQL above only illustrates **schema shape**; Hibernate may generate different SQL depending on dialect, naming strategy, JDBC type mapping, timezone configuration, and version. For example, `Instant` may be mapped to timestamp types with varying timezone support.

Two independent tables:

| Column | `card_payments` | `bank_transfer_payments` |
|---|---|---|
| `id` | PK | PK |
| `reference_code` | Yes | Yes |
| `amount` | Yes | Yes |
| `created_at` | Yes | Yes |
| `status` | Yes | Yes |
| `version` | Yes | Yes |
| `authorization_code` | Yes | No |
| `card_last_four` | Yes | No |
| `bank_reference` | No | Yes |
| `bank_code` | No | Yes |

**Shared columns are duplicated in every child table.** This is the nature of `TABLE_PER_CLASS`, not a normalization bug in the code generator.

### Sample Data

`card_payments`:

| id | reference_code | amount | status | authorization_code |
|---:|---|---:|---|---|
| 101 | `PAY-CARD-001` | 129000 | `COMPLETED` | `AUTH-111` |
| 103 | `PAY-CARD-002` | 259000 | `PENDING` | `AUTH-222` |

`bank_transfer_payments`:

| id | reference_code | amount | status | bank_reference |
|---:|---|---:|---|---|
| 102 | `PAY-BANK-001` | 99000 | `COMPLETED` | `BANK-TXN-1` |
| 104 | `PAY-BANK-002` | 499000 | `PENDING` | `BANK-TXN-2` |

The ID values **101, 102, 103, 104 do not collide across tables**. This is not because the DB has a single cross-table `PRIMARY KEY`; it is a design invariant that must be supported by a **hierarchy-wide identifier generation mechanism**.

## 5. Why Does `TABLE_PER_CLASS` Need Hierarchy-Wide Unique IDs?

In a `SINGLE_TABLE` design, only one table has a primary key. With `JOINED`, the root table has the primary key and child tables share corresponding FK/PK values. In `TABLE_PER_CLASS`, however, **each concrete table has its own primary key**.

A problem arises if both tables have ID = 10:

```text
card_payments.id = 10
bank_transfer_payments.id = 10
```

When querying `Payment` by ID, Hibernate must know which subtype the row belongs to. A hierarchy with **duplicate IDs across concrete tables** creates ambiguity for polymorphic identity, even though each individual table satisfies its own primary key. Therefore, entities in the hierarchy must use an identifier value space that **does not collide across concrete types**.

### 5.1. Using a Shared Database Sequence

With the `@SequenceGenerator` mapping on the root:

```java
@SequenceGenerator(
    name = "payment_ids",
    sequenceName = "payment_hierarchy_seq",
    allocationSize = 1
)

@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "payment_ids"
)
private Long id;
```

each time an ID is allocated, subtypes draw from the same source:

```text
payment_hierarchy_seq
        |
        +-- 101 → CardPayment
        +-- 102 → BankTransferPayment
        +-- 103 → CardPayment
        +-- 104 → BankTransferPayment
```

`allocationSize = 1` is chosen to make the example easy to follow. In production, Hibernate can pre-allocate ID ranges using a pooled optimizer with a larger `allocationSize` to reduce round trips, provided the actual DB sequence configuration matches how Hibernate allocates IDs. Never adjust increment or optimizer settings without understanding the generator strategy.

### 5.2. Why Is `GenerationType.IDENTITY` Unsuitable?

Suppose each table had an auto-increment column:

```sql
card_payments.id bigint generated always as identity
bank_transfer_payments.id bigint generated always as identity
```

Both tables could independently generate ID = 1, ID = 2, etc. Thus **there is no uniqueness guarantee across the hierarchy**. In Hibernate's `TABLE_PER_CLASS` mapping, identity-column generation is generally unsupported for hierarchy-wide identifiers (attempting to use it typically causes errors related to union-subclass/identity generators).

Use a **shared sequence** on supporting DBMSs, or a **shared table-based identifier generator** when the environment demands it, weighing performance and contention trade-offs.

`GenerationType.AUTO` may let Hibernate pick a generator depending on dialect and configuration, but if strict control over this design is needed, declaring a shared generator explicitly is easier to operate.

### 5.3. Individual PKs Do Not Protect Cross-Table Uniqueness

Even when each table has:

```sql
primary key (id)
```

the database **does not inherently have a unique constraint spanning multiple tables**. An ETL job or direct SQL command can insert duplicate IDs across tables if it does not use the shared generator or ID allocation rule.

This is why `TABLE_PER_CLASS` demands data discipline: a Hibernate generator can ensure ORM inserts use a shared source, but all other write paths must also uphold this invariant.

## 6. Persisting Subtypes: Hibernate Picks the Table by Concrete Entity Type

Saving two entity types in one transaction:

```java
import java.math.BigDecimal;
import org.hibernate.Session;
import org.hibernate.Transaction;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        CardPayment card = new CardPayment(
            "PAY-CARD-001",
            new BigDecimal("129000.00"),
            "AUTH-111",
            "1234"
        );

        BankTransferPayment transfer = new BankTransferPayment(
            "PAY-BANK-001",
            new BigDecimal("99000.00"),
            "BANK-TXN-1",
            "VCB"
        );

        session.persist(card);
        session.persist(transfer);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

In SQL terms, Hibernate may perform steps similar to:

```sql
-- Generate two distinct IDs from the same sequence.
select nextval('payment_hierarchy_seq');
select nextval('payment_hierarchy_seq');

-- Each subtype is INSERTed into its corresponding table.
insert into card_payments (
    id, reference_code, amount, created_at, status, version,
    authorization_code, card_last_four
) values (?, ?, ?, ?, ?, ?, ?, ?);

insert into bank_transfer_payments (
    id, reference_code, amount, created_at, status, version,
    bank_reference, bank_code
) values (?, ?, ?, ?, ?, ?, ?, ?);
```

The SQL above is illustrative. Hibernate may use different sequence retrieval syntax by dialect, pre-allocate IDs, or batch inserts appropriately. What remains semantically stable is: **CardPayment goes to `card_payments`, BankTransferPayment goes to `bank_transfer_payments`, with no need to insert an additional shared `payments` row.**

### Update and Delete

Once the ID and entity type are known:

```java
CardPayment payment =
    session.find(CardPayment.class, cardPaymentId);

payment.markCompleted();
```

The UPDATE statement emitted on flush typically targets **only the `card_payments` table**. Similarly, deleting a specific `BankTransferPayment` typically DELETEs from `bank_transfer_payments`.

For a managed entity:

- Hibernate tracks state via the persistence context mechanism.
- `@Version` enables optimistic locking in the corresponding subtype table.
- Rollback/commit is coordinated by the transaction; there is no separate physical transaction per table just because inheritance is used.
- Cascading on a subtype's associations follows specific mappings and SQL ordering, not `TABLE_PER_CLASS` itself.

## 7. Querying a Specific Subtype

When HQL queries a subtype:

```java
List<CardPayment> cards = session.createSelectionQuery("""
        select c
        from CardPayment c
        where c.status = :status
        order by c.createdAt desc
        """, CardPayment.class)
    .setParameter("status", PaymentStatus.COMPLETED)
    .getResultList();
```

Hibernate knows only the `card_payments` table is needed. Illustrative SQL:

```sql
select
    c.id, c.reference_code, c.amount, c.created_at,
    c.status, c.version, c.authorization_code, c.card_last_four
from card_payments c
where c.status = ?
order by c.created_at desc;
```

Inherited attributes such as `status` and `createdAt` can still be referenced in the subtype's HQL because they are part of `CardPayment`'s mapping.

This is where `TABLE_PER_CLASS` can be advantageous: queries focused on a single subtype typically need **only one table containing all attributes of the entity**, with no JOIN through a parent table as in `JOINED`.

### Loading by ID and Subtype Class

```java
CardPayment card = session.find(CardPayment.class, 101L);
```

When `CardPayment.class` is known explicitly, Hibernate can access the subtype table directly. This also explains why APIs and repositories separated by subtype can be simple and easy to optimize.

## 8. Polymorphic Queries Through Root `Payment`

The big difference with `TABLE_PER_CLASS` appears when the application does not know in advance which subtype a payment belongs to.

HQL:

```java
List<Payment> payments = session.createSelectionQuery("""
        select p
        from Payment p
        where p.status = :status
        order by p.createdAt desc
        """, Payment.class)
    .setParameter("status", PaymentStatus.COMPLETED)
    .getResultList();
```

Since `Payment` is an abstract root entity, Hibernate understands that this query must fetch matching **concrete subtypes**. However, there is no shared `payments` table to SELECT from. A common implementation uses **UNION ALL**:

```sql
-- Structural SQL simulation for explanation, not fixed output.
select p.*
from (
    select
        c.id,
        c.reference_code,
        c.amount,
        c.created_at,
        c.status,
        c.version,
        c.authorization_code,
        c.card_last_four,
        cast(null as varchar(100)) as bank_reference,
        cast(null as varchar(24))  as bank_code,
        1 as entity_type
    from card_payments c

    union all

    select
        b.id,
        b.reference_code,
        b.amount,
        b.created_at,
        b.status,
        b.version,
        cast(null as varchar(80)) as authorization_code,
        cast(null as varchar(4))  as card_last_four,
        b.bank_reference,
        b.bank_code,
        2 as entity_type
    from bank_transfer_payments b
) p
where p.status = ?
order by p.created_at desc;
```

Key takeaways:

1. **Each SELECT branch reads one subtype table.**
2. **Shared columns appear in both branches**, since they are physically duplicated in each table.
3. **Columns existing only on subtype A** are replaced by type-compatible `NULL` expressions in subtype B's branch, and vice versa.
4. A subtype-distinguishing expression (such as `entity_type`) tells Hibernate which object type to instantiate from each row.
5. `UNION ALL` combines rows from the branches without performing full-row deduplication like plain `UNION`.
6. `where`, `order by`, and pagination may be translated/pushed down into various SQL structures; the database optimizer decides the execution plan.

Hibernate may render different SQL regarding aliases, `NULL` casts, predicate placement, type-marker column aliases, and pagination syntax. The example above illustrates the **multi-table union nature**, not for byte-for-byte SQL snapshot testing.

### Java Objects After a Polymorphic Query

```java
for (Payment payment : payments) {
    System.out.println(payment.getReferenceCode());

    if (payment instanceof CardPayment card) {
        System.out.println(card.getCardLastFour());
    } else if (payment instanceof BankTransferPayment transfer) {
        System.out.println(transfer.getBankReference());
    }
}
```

Each SQL row is interpreted by Hibernate as the **exact concrete entity type** based on subtype metadata. No direct instance of the abstract `Payment` class is created.

### What If the Root Entity Is Not Abstract?

If `Payment` is a concrete entity (has a constructor and can be persisted), a `TABLE_PER_CLASS` hierarchy can have **a table for `Payment` itself** in addition to subtype tables. When running a polymorphic query, Hibernate must include rows belonging to the concrete root as well. In this lesson, an abstract root cleanly separates the two payment types and avoids an unnecessary standalone root table.

## 9. `UNION ALL` and Performance Impact

A `select p from Payment p` query over two small tables may run very fast. However, when a hierarchy has 12 subtypes and each table holds millions of rows, polymorphic queries must contend with many more data sources.

Influencing factors:

| Situation | Potential Impact |
|---|---|
| Reading all Payments | Must inspect multiple concrete tables |
| Filtering on a shared attribute like `status` | Each table must process the corresponding condition |
| Hierarchy-wide `ORDER BY createdAt` | May require merging and sorting data across branches |
| Paginating across all payments | Database may need to evaluate multiple branches before selecting the final page |
| `COUNT` of all Payments | Needs to aggregate across multiple tables, depending on SQL translator and optimizer |
| Adding a new subtype | Polymorphic queries gain another branch; schema/migrations increase |
| Querying only CardPayment | Can read a single table directly without UNIONing other subtypes |

### 9.1. Indexes for Shared Attributes Must Exist on Multiple Tables

Suppose a screen frequently searches completed payments over time:

```hql
select p
from Payment p
where p.status = :status
order by p.createdAt desc
```

With `TABLE_PER_CLASS`, `status` and `created_at` reside in **every subtype table**. If the workload needs indexes, you typically must consider corresponding indexes on each concrete table:

```sql
-- Illustrative SQL; index optimization must be measured per DBMS and data.
create index idx_card_status_created
on card_payments (status, created_at);

create index idx_bank_status_created
on bank_transfer_payments (status, created_at);
```

There is no single shared index spanning two independent tables that the optimizer can always use like an index on a single `payments` table. Per-table indexes still do not guarantee a UNION query has a cheap global sort; analyze the execution plan.

### 9.2. Pagination on the Root Needs a Stable Order

```java
List<Payment> page = session.createSelectionQuery("""
        select p
        from Payment p
        order by p.createdAt desc, p.id desc
        """, Payment.class)
    .setFirstResult(0)
    .setMaxResults(20)
    .getResultList();
```

Ordering by `createdAt` and `id` disambiguates payments with the same timestamp. This is convenient because IDs are designed to be unique across the entire hierarchy.

However, the database may have to examine multiple branches before picking the newest 20 rows. Deep offset pagination can become increasingly expensive. For large feeds, consider keyset pagination or a shared index/registry table if polymorphic queries are frequent; every choice should be benchmarked on a real DB.

### 9.3. Aggregate Statistics

HQL:

```hql
select count(p)
from Payment p
where p.status = :status
```

may be translated into a query over UNION or an equivalent aggregation generated by the SQL translator. Because data resides in multiple tables, the database generally must read or access indexes across each subtype. Do not assume a polymorphic `COUNT` costs the same as a `COUNT(*)` on a single table.

If a report only needs daily revenue totals and payment statuses, consider a projection, reporting table, or appropriate materialization instead of always hydrating full entities.

## 10. HQL `TYPE` and `TREAT` with a TABLE_PER_CLASS Hierarchy

Hibernate supports polymorphic expressions in HQL/JPQL.

### 10.1. Filtering Subtypes with `TYPE`

You can express:

```hql
select p
from Payment p
where type(p) = CardPayment
```

`type(p)` represents the **entity type** of the entity expression, not an application-defined `status` column. Hibernate can use hierarchy knowledge to prune branches or generate corresponding predicates.

If you know for certain the type to query is `CardPayment`, it is usually simpler to write directly:

```hql
select c from CardPayment c
```

Then the return type is explicit and Hibernate generally avoids building a polymorphic query through the root.

### 10.2. Accessing Specific Attributes with `TREAT`

`Payment` does not have an `authorizationCode` attribute. Only `CardPayment` does. When subtype logic must be expressed inside a polymorphic query, HQL supports `treat(...)` in expression/join forms supported by the Hibernate version.

Conceptual example:

```hql
select p
from Payment p
where type(p) = CardPayment
```

The application can then work with the subtype results. For complex queries needing direct access to `authorizationCode`, `TREAT` can be used in the syntax supported by the current Hibernate version. Avoid forcing the property name by writing `p.authorizationCode` on the root `Payment` when the root does not define that field; the semantic query parser may raise an error.

Forms of `TYPE`/`TREAT` should be tested on the target version/dialect, as subtype restriction translation and SQL ASTs can vary by hierarchy structure and query type.

## 11. Does `@MappedSuperclass` Replace a Root `@Entity`?

A Java parent class with shared attributes can be mapped using `@MappedSuperclass`:

```java
@MappedSuperclass
public abstract class BasePaymentFields {
    @Id
    private Long id;

    @Column(nullable = false)
    private BigDecimal amount;
}
```

When two `@Entity` classes inherit from a mapped superclass, shared attributes can also be placed into concrete tables. **However, `@MappedSuperclass` is not an entity type with its own identity/polymorphic queries.**

This means:

- Shared fields can be mapped from the mapped superclass.
- HQL `from BasePaymentFields` cannot be used as a standard polymorphic root entity query.
- `Session.find(BasePaymentFields.class, id)` cannot be used as with an entity.
- Associations targeting a mapped superclass do not behave like associations targeting a root entity.

By contrast, in `TABLE_PER_CLASS`, `Payment` is a **root `@Entity`**. That is why `select p from Payment p` has polymorphic semantics and Hibernate can construct a UNION of concrete entity tables.

### Quick Comparison

| Parent Class Declaration | Has Entity Metadata? | Polymorphic Query by Parent Class? | Shared Attributes Appear in Child Tables? |
|---|---|---|---|
| `@MappedSuperclass` | Not an entity | No | Yes |
| `@Entity + @Inheritance(TABLE_PER_CLASS)` | Yes | Yes | Yes |
| Plain Java interface | No automatic ORM metadata | Not automatically | Must be mapped in concrete entities |

`@MappedSuperclass` fits when you only want **mapping reuse**, without needing the parent class itself to act as a polymorphic entity. If you need to query and manage `Payment` as an entity family, `TABLE_PER_CLASS` is a valid option with the trade-offs discussed.

## 12. `TABLE_PER_CLASS` and Business Key Integrity

A shared column such as `reference_code` appears in every subtype table. If marked:

```java
@Column(name = "reference_code", unique = true)
private String referenceCode;
```

Hibernate may generate a unique constraint on the column in **each concrete table**. However, a separate unique constraint on `card_payments.reference_code` and a separate unique constraint on `bank_transfer_payments.reference_code` **do not prevent** the same code from appearing in both tables.

For example:

```text
card_payments.reference_code          = PAY-001
bank_transfer_payments.reference_code = PAY-001
```

Both per-table unique constraints can still be satisfied.

If the domain requires `referenceCode` to be **unique across all Payment types**, a genuinely shared mechanism is needed, such as:

- A shared registry table managing reference codes and IDs with a unique constraint, within properly designed transactions.
- A non-repeating global code generation mechanism protected against concurrent write paths.
- An inheritance strategy with a shared root table if cross-hierarchy global uniqueness and referential integrity are central requirements.

**Checking for duplicates with SELECT before INSERT** does not replace a unique constraint under concurrent requests. If strict uniqueness is needed, enforce protection at the data layer.

## 13. What Difficulties Arise When Associations Point to the Root Entity?

Suppose an invoice needs to reference any payment regardless of subtype:

```java
@ManyToOne(fetch = FetchType.LAZY)
private Payment payment;
```

This is a **polymorphic association** model. On the Java side, Hibernate knows `Payment` is the root entity, but in the database there is no shared `payments` table to serve as **a single physical foreign key target**.

A standard foreign key looks like:

```sql
foreign key (payment_id) references some_table(id)
```

Yet Payment data may reside in `card_payments` **or** `bank_transfer_payments`. A database cannot define a standard FK referencing “the UNION of two tables” like a single table.

Therefore, if the system needs multiple other tables to reference `Payment` with DBMS-enforced FKs, `TABLE_PER_CLASS` has a major drawback:

- No single parent table to act as an FK target.
- Polymorphic joins/fetches may require complex SQL or hit mapping limitations depending on version.
- Enforcing cross-subtype referential integrity requires additional design mechanisms.

Do not simply write `@ManyToOne Payment` and assume a standard FK is created. Verify that your Hibernate mapping supports the association path in use and inspect the actual DDL. If polymorphic FKs are genuinely important, `JOINED` or `SINGLE_TABLE` are typically easier to protect with relational constraints because they have a shared root table.

### When an Association Targets Only One Subtype

If a table references only `CardPayment`:

```java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "card_payment_id")
private CardPayment cardPayment;
```

the database has a concrete `card_payments` table as an FK target. This is easier to model than a polymorphic reference to the root `Payment`.

## 14. Inheritance and Constraints on Individual Child Tables

One benefit of `TABLE_PER_CLASS` is that each table contains all required columns of its subtype, so subtype-specific required constraints can sit directly on that table.

For example:

```java
@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment {

    @Column(name = "authorization_code", nullable = false)
    private String authorizationCode;
}
```

In `SINGLE_TABLE`, `authorization_code` sits in the shared table alongside BankTransferPayment rows that lack an authorization code, making table-wide `NOT NULL` unsuitable. With `TABLE_PER_CLASS`, `authorization_code` exists only in `card_payments`, so `NOT NULL` works normally.

Similarly, subtype-specific check constraints can be placed on the corresponding table:

```sql
alter table card_payments
add constraint chk_card_last_four
check (char_length(card_last_four) = 4);
```

This is only a schema constraint example; syntax and the `char_length` function depend on the DBMS. Consider both Java business validation and DB migrations.

### Shared Constraints Duplicated Across Tables

If every Payment must have `amount >= 0`, each concrete table must be protected:

```sql
alter table card_payments
add constraint chk_card_amount_nonnegative
check (amount >= 0);

alter table bank_transfer_payments
add constraint chk_bank_amount_nonnegative
check (amount >= 0);
```

A constraint on `card_payments` **cannot protect** data in `bank_transfer_payments`. Whenever a subtype is added, migrations must recreate the appropriate shared invariants on the new table.

## 15. Adding a Parent Attribute Can Alter Many Tables

Suppose the development team adds to `Payment`:

```java
@Column(name = "currency_code", nullable = false, length = 3)
private String currencyCode;
```

In `TABLE_PER_CLASS`, **every concrete table** needs the `currency_code` column:

```sql
alter table card_payments
add column currency_code varchar(3);

alter table bank_transfer_payments
add column currency_code varchar(3);
```

If historical data already exists, the migration process may require:

1. Adding the column temporarily as nullable.
2. Backfilling values for legacy rows in **each table**.
3. Verifying no missing values remain.
4. Altering the column to `NOT NULL`.
5. Updating relevant indexes/constraints or SQL expressions.

You cannot simply add a Java field and assume production schemas are automatically synced. `hibernate.hbm2ddl.auto=update` also does not replace controlled migration workflows for data, constraints, and business rules.

Duplicating structure across multiple tables is a **long-term maintenance cost** of `TABLE_PER_CLASS`. If shared attributes change frequently or there are many subtypes, factor this cost in early when choosing a strategy.

## 16. Optimistic Locking and Transactions

`@Version` placed on the root `Payment` is mapped into each concrete table. A `CardPayment` stores `version` in `card_payments.version`, while a `BankTransferPayment` stores `version` in the bank transfer table.

Example:

```java
CardPayment card =
    session.find(CardPayment.class, paymentId);

card.markCompleted();
```

Hibernate may emit an illustrative SQL UPDATE:

```sql
update card_payments
set status = ?, version = ?
where id = ? and version = ?;
```

Purpose: detecting concurrent updates contending over the same CardPayment row via version. **There is no single shared root row holding the version for the whole Payment hierarchy.**

Transactions still must be opened/committed/rolled back properly:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        CardPayment card =
            session.find(CardPayment.class, paymentId);

        card.markCompleted();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
```

If your query modifies multiple Payment types via bulk HQL, remember that bulk mutations have different semantics from entity dirty checking and can affect the persistence context. Do not treat a polymorphic bulk update as a single UPDATE on a root table, because an abstract root has no shared table.

## 17. Understanding Bulk Update/Delete on the Hierarchy Separately

Consider an operation changing the status of many Payments:

```hql
update Payment p
set p.status = :status
where p.createdAt < :cutoff
```

This is a bulk HQL mutation targeting a polymorphic root. With `TABLE_PER_CLASS`, data lives across multiple concrete tables, so Hibernate may need to execute **multiple statements** or apply a bulk mutation strategy appropriate to the hierarchy and dialect. You cannot assume it produces SQL like:

```sql
update payments set status = ...
```

because a shared `payments` table may not exist.

Similarly:

```hql
delete from Payment p where p.status = :status
```

may involve multiple concrete tables and each type's constraints/associations. The execution plan depends on Hibernate version, temporary table strategy, dialect, and query shape.

**Bulk HQL operations do not iterate through managed entities like setter updates**, so they may bypass entity lifecycle callbacks and do not automatically synchronize managed instances held in the Session. When mixing bulk updates with already loaded entities, manage `flush()/clear()`, transactions, and cache invalidation appropriately.

## 18. Polymorphic Queries with Pagination, Grouping, and Projection

### 18.1. Shared Projection

If a report page needs only a few shared fields, a constructor projection can be used:

```java
public record PaymentRow(
    Long id,
    String referenceCode,
    BigDecimal amount,
    PaymentStatus status
) {}
```

```java
List<PaymentRow> rows = session.createSelectionQuery("""
    select new com.example.billing.PaymentRow(
        p.id, p.referenceCode, p.amount, p.status
    )
    from Payment p
    order by p.createdAt desc, p.id desc
    """, PaymentRow.class)
    .setMaxResults(50)
    .getResultList();
```

Projections can reduce column count and entity hydration cost, yet the query still must merge concrete tables when fetching polymorphic data. Do not assume a DTO projection completely avoids UNION.

### 18.2. Grouping by a Shared Attribute

HQL:

```hql
select p.status, count(p)
from Payment p
group by p.status
```

still must aggregate data across all subtypes, even though the result is only a few rows. The database optimizer may push grouping or filtering into branches when valid, but SQL structure and cost must be inspected.

### 18.3. Querying Only the Subtype When the Use Case Is Exact

If a screen displays only failed card transactions:

```hql
select c
from CardPayment c
where c.status = :failedStatus
```

querying the subtype directly avoids unnecessary polymorphic work. This is a query choice grounded in business logic, not a knee-jerk “convert every root query to a subclass query” optimization.

## 19. When Should `TABLE_PER_CLASS` Be Chosen?

This strategy is more suitable when:

- Subtypes have **relatively independent lifecycles and query sets**.
- The application usually knows the entity type on read/write.
- Shared attributes are relatively stable and the number of subtypes is not too large.
- Each subtype requires many specific constraints and a clean standalone schema.
- Few other associations need polymorphic foreign keys to the root.
- Hierarchy-wide reporting or pagination is not a primary hot path.
- A shared ID generation mechanism and reliable migrations are in place.

For instance, a system processing distinct document types where each type is accessed by a specialized module, sharing a set of common fields with few aggregated queries, may consider `TABLE_PER_CLASS`.

### When Should Another Strategy Be Considered?

- A dashboard continuously fetches all latest Payments with deep pagination and multi-dimensional filters.
- There are many subtypes, each adding another table to UNIONs.
- Most associations need to reference a shared `Payment` via FK.
- Invariants such as unique business keys must be enforced across all types.
- Shared attributes change frequently, requiring migrations across many tables each time.
- The database optimizer struggles with large UNIONs, SORTs, or cross-table aggregations.

If those requirements are central, `SINGLE_TABLE` or `JOINED` may be simpler at the data and query levels, despite their own trade-offs.

## 20. Performance and Design Comparison with `SINGLE_TABLE` and `JOINED`

| Question | `SINGLE_TABLE` | `JOINED` | `TABLE_PER_CLASS` |
|---|---|---|---|
| Is there a shared root table? | Yes, holds all types | Yes, holds shared attributes | Not required if root is abstract |
| Querying all subtypes | One table, using discriminator | JOINs / or subclass loading approach | Usually UNION across subtype tables |
| Querying a single subtype | One table with type filter | JOIN root + subclass as needed | One subtype table |
| Where are shared fields stored? | One table | One root table | Duplicated in each subtype table |
| Subtype-specific fields | Nullable columns in shared table | Subtype table | Subtype table |
| DB foreign key to root | Convenient | Convenient | Difficult due to no root table |
| Hierarchy-wide unique PK | Natural via single table PK | Natural via root PK | Requires shared generator/design |
| Indexing shared fields | One place | Root table | Usually each subtype table |
| Adding a shared field | Usually one table | Usually one table | Every concrete table |
| Managing/partitioning independently per subtype | Less independent | Shared part forces coupling | Each subtype table is more independent |

This table describes typical structure. Performance cannot be compared solely by table count; evaluate query patterns, indexes, buffer caching, cardinality, data fragmentation, and real database optimizer behavior.

## 21. Common Misconceptions

| Claim | Accurate Understanding |
|---|---|
| “TABLE_PER_CLASS creates one parent table and one table per child.” | That describes JOINED; TABLE_PER_CLASS duplicates shared fields into each concrete subtype table. |
| “If the parent class is abstract, you cannot write HQL against it.” | The root has `@Entity`, so it can be queried polymorphically even if abstract. |
| “Using `@MappedSuperclass` alone enables polymorphic queries.” | `@MappedSuperclass` is not a queryable entity root. |
| “Every subtype can just use independent IDENTITY.” | IDs can collide across tables and violate TABLE_PER_CLASS invariants; Hibernate typically does not support IDENTITY for union-subclass mappings. |
| “Each table's PK guarantees hierarchy-wide unique IDs.” | A PK is scoped to a single table; a shared ID allocation mechanism across subtypes is required. |
| “Querying `from Payment` reads only one table.” | With an abstract TABLE_PER_CLASS root, subtype tables usually must be UNIONed. |
| “UNION always means deduplicating rows.” | Hibernate typically uses UNION ALL to combine subtypes; it does not perform distinct deduplication like plain UNION. |
| “A subtype filter is always as efficient as querying the subclass directly.” | Query shape and translator determine this; query the subclass directly when the use case only needs that subclass. |
| “`@DiscriminatorColumn` is mandatory in TABLE_PER_CLASS.” | Entity type is normally inferred from the table/UNION branch, without needing a physical discriminator in a shared table. |
| “A unique constraint on a root field protects the entire hierarchy.” | Physical constraints on one table do not automatically protect other tables. |
| “An FK can point to an abstract Payment just like a regular table.” | There is no single physical root table for a standard FK to reference; polymorphic associations face relational integrity limitations. |
| “Adding a shared field to Payment requires only one ALTER TABLE.” | Every concrete table needs the corresponding column when maintaining a TABLE_PER_CLASS schema. |
| “TABLE_PER_CLASS makes every query slow.” | Single-subtype queries can be very simple; higher costs usually lie in broad polymorphic queries. |
| “Bulk updating Payment is one UPDATE on a payments table.” | There is no shared root table; multi-table mutations require an appropriate SQL strategy. |

## 22. A Reasoning Exercise

Suppose there are three subtypes:

```text
Payment (abstract)
├── CardPayment
├── BankTransferPayment
└── WalletPayment
```

Each type has roughly one million records. The application has three use cases:

1. **Read a card transaction by authorization code.**
2. **Fetch the 20 most recent Payments system-wide.**
3. **Allow an `Invoice` entity to hold an FK to any Payment.**

### Use Case 1

`CardPayment` has its own table, can place a unique/index on `authorization_code`, and query `from CardPayment` directly. This is a scenario relatively favorable to `TABLE_PER_CLASS`.

### Use Case 2

`from Payment order by createdAt desc` must inspect three tables; as subtype/data counts grow, global sorting, pagination, and maintaining indexes on each table become significant cost factors. Inspect actual SQL and `EXPLAIN`; if this is a hot path, consider a shared storage/index strategy.

### Use Case 3

Invoice needs to reference any Payment via FK. Because there is no shared Payment table, creating a standard relational foreign key becomes difficult. If this is a core requirement, `JOINED` or `SINGLE_TABLE` is worth stronger consideration.

Lesson from the exercise: **inheritance strategy decisions must be based on actual queries and data relationships**, not solely on similarities in the Java class model.

## 23. Observing and Diagnosing in the Application

### 23.1. Enabling SQL Logging in Appropriate Environments

With Hibernate ORM 6+ in Spring Boot, you can use:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

TRACE level for bind parameters can log sensitive data, so enable it only within controlled debugging scopes. In older Hibernate versions, the bind logger name may differ.

### 23.2. Comparing Two Queries

Subtype query:

```hql
select c from CardPayment c where c.amount > :min
```

Root query:

```hql
select p from Payment p where p.amount > :min
```

Observe the SQL to see how the root query adds `UNION ALL` and typed NULLs for subtype columns. If the same workload shows sharply different latency, inspect row counts per table, indexes on `amount`, sorts/scans, and data transfer costs.

### 23.3. Reading the DBMS Execution Plan

For example, PostgreSQL provides:

```sql
EXPLAIN (ANALYZE, BUFFERS)
select *
from (
    select id, amount, created_at from card_payments
    union all
    select id, amount, created_at from bank_transfer_payments
) p
where amount > 100000
order by created_at desc
limit 20;
```

This is a workload simulation query; actual Hibernate-generated SQL may have more columns/aliases and different conditions. `EXPLAIN ANALYZE` **executes the query**, so exercise extreme caution regarding transactions and impact for data-modifying statements. For the illustrative SELECT, examine row estimates, scans, sorts, buffers, and actual timing.

### 23.4. Verifying Sequences and Schemas

When persisting a subtype fails due to the generator:

- Confirm `payment_hierarchy_seq` exists in the database and the application has usage privileges.
- Confirm all subclasses use the same generator from the root.
- Check `allocationSize` and the actual sequence increment.
- Ensure no external SQL job generates IDs causing collisions.
- If migrating data from a legacy system, ensure the sequence has been advanced past the maximum existing ID across all concrete tables.

When a root query fails:

- Confirm root `Payment` has `@Entity + @Inheritance(TABLE_PER_CLASS)`.
- Confirm concrete child classes have `@Entity` and belong to the same hierarchy.
- Verify shared columns and compatible JDBC types across child tables.
- Inspect full SQL/causal exceptions from Hibernate and the DBMS, not just service stack traces.

## 24. Using TABLE_PER_CLASS in Spring Data JPA

A repository can be declared on the root entity:

```java
public interface PaymentRepository
        extends JpaRepository<Payment, Long> {
}
```

Assuming Spring Data JPA is configured and root `Payment` is properly mapped, root query operations may generate polymorphic SQL via UNION. For example, `findAll()` on the root repository is not a SELECT from a single table named `payments`.

If the application needs specialized card transaction queries:

```java
public interface CardPaymentRepository
        extends JpaRepository<CardPayment, Long> {

    java.util.Optional<CardPayment>
        findByAuthorizationCode(String authorizationCode);
}
```

Subtype repositories express use cases targeting a single table and can leverage subtype indexes.

When calling `save`, distinguish new entities from detached entities and transactions. Repositories do not fix identity generation or hierarchy-wide uniqueness limitations; those remain governed by mapping and database design.

### Pagination with a Root Repository

`Page<Payment>` from a root query can trigger at least two database operations: the page query and the count query (depending on API/framework). With `TABLE_PER_CLASS`, both may inspect multiple tables. If a large dashboard paginates frequently, measure the count query as well, not just the content query.

## 25. Should Each Subtype Be Split into a Separate Service?

Some systems give each payment type its own logic and table. TABLE_PER_CLASS can align with such modularization, yet **inheritance mapping does not by itself establish transaction, microservice, or bounded context boundaries**.

If each service deploys independently, owns its own database, or runs a different Hibernate version, sharing a `Payment` entity hierarchy through one persistence unit is no longer straightforward. Domain interfaces, event contracts, registries, and service-specific persistence models may make more sense. Do not adopt `TABLE_PER_CLASS` solely because architectural modules are named after subtypes.

Conversely, within a monolithic application sharing one `SessionFactory` and one database, a `Payment` hierarchy can be a valid model if the trade-offs around SQL UNIONs and global constraints are acceptable.

## 26. Checklist for Choosing TABLE_PER_CLASS

Before applying the strategy, ask yourself:

**1. Does the root need to be a polymorphic entity?** If you never query `Payment` or target associations to `Payment`, `@MappedSuperclass` may suffice for mapping reuse.

**2. What is the ratio of subtype queries to root queries?** If hierarchy-wide queries dominate the workload, evaluate UNION costs early.

**3. Do subtypes need independent tables and constraints?** TABLE_PER_CLASS yields self-contained tables per concrete entity, making specific field constraints easy.

**4. Are there shared references/FKs to Payment?** If many exist, lacking a root table is a significant structural limitation.

**5. Are IDs allocated from a shared source?** Avoid independent IDENTITY; choose a shared sequence/table generator and govern other write paths.

**6. Do business constraints require hierarchy-wide uniqueness?** Per-table unique constraints are insufficient.

**7. Do shared columns change often?** Every change may require migrating multiple tables.

**8. Have you inspected actual SQL and dialect behavior?** A simple HQL query can generate more complex SQL than expected; read `EXPLAIN` and measure throughput/latency with realistic data.

```mermaid
flowchart TD
    A["Entity inheritance in domain"] --> B{"Need polymorphic root queries?"}
    B -->|No| M["Consider @MappedSuperclass or independent mappings"]
    B -->|Yes| C{"Need shared FK/unique on root table?"}
    C -->|Yes| J["Consider JOINED or SINGLE_TABLE"]
    C -->|No| D{"Mostly querying individual subtypes?"}
    D -->|Yes| T["TABLE_PER_CLASS is a candidate"]
    D -->|No| E["Evaluate UNION, sorting, pagination, count"]
    E --> T
    T --> G["Design shared ID generator and migrations"]
    G --> V["Measure actual SQL on target DBMS"]
```

## 27. Remembering the Architecture Through Two Queries

Given the mapping:

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
abstract class Payment { /* id, amount, status */ }

@Entity
@Table(name = "card_payments")
class CardPayment extends Payment { /* authorizationCode */ }

@Entity
@Table(name = "bank_transfer_payments")
class BankTransferPayment extends Payment { /* bankReference */ }
```

**When the subtype is known:**

```hql
from CardPayment c where c.status = :status
```

Hibernate usually reads **one concrete table**.

**When querying polymorphically:**

```hql
from Payment p where p.status = :status
```

Hibernate usually must **merge the concrete tables** into a polymorphic result set, such as with `UNION ALL`, and instantiate the appropriate subclass for each row.

Foundational principles:

- **Each concrete entity has a table containing both inherited and specific fields.**
- **An abstract root has entity metadata for polymorphic queries without needing a root table to store standalone instances.**
- **Identifiers must be allocated uniquely across the hierarchy; a shared sequence is a common choice.**
- **Unique, CHECK, and index constraints on shared attributes may need to be deployed on every table.**
- **Polymorphic foreign keys to the root are harder because there is no single physical root table.**
- **Subtype queries are usually simple; root queries may incur UNION, sorting, and pagination costs.**
- **Java metadata does not replace schema migrations and database execution plan evaluation.**

`TABLE_PER_CLASS` is a reasonable mapping choice when subtypes require independent data and tables while hierarchy-wide lookups remain small enough or well optimized. When deciding, start from **business relationships, real query workloads, and database integrity requirements**, then choose the inheritance strategy—rather than picking one merely because a Java class tree has multiple branches.
