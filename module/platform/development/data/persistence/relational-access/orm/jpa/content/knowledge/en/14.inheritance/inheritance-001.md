# Distinguishing Java Inheritance from Inheritance in the Persistence Model

> **Topic:** Data Persistence – Relational Access, ORM, JPA  
> **Knowledge Group:** Inheritance

In Java, **inheritance** is a relationship between **data types**: a subclass inherits attributes and methods, can override behavior, and can be used through a superclass reference. In a relational database, data is organized using **tables, columns, rows, primary keys, foreign keys, and constraints**. The database does not automatically infer that two tables have an inheritance relationship just because two Java classes have the **extends** keyword.

When using Jakarta Persistence (JPA), having one Java class extend another **is not enough to determine where the data is stored**. We also need to choose **how to map it**: merely reusing metadata with **@MappedSuperclass**, or establishing an **entity inheritance hierarchy** with **SINGLE_TABLE**, **JOINED**, or **TABLE_PER_CLASS**.

Example Java model:

~~~java
public abstract class Payment {
    private BigDecimal amount;
}

public class CardPayment extends Payment {
    private String lastFourDigits;
}

public class BankTransferPayment extends Payment {
    private String bankReference;
}
~~~

Those classes can lead to very different storage layouts:

~~~text
A. @MappedSuperclass: reuses mapping, no entity root
   card_payments                 bank_transfer_payments
   id, amount, last_four_digits  id, amount, bank_reference

B. SINGLE_TABLE: one table for the entire hierarchy
   payments
   id, payment_kind, amount, last_four_digits, bank_reference

C. JOINED: one root table and a table for each subtype
   payments(id, amount, created_at)
       ├── card_payments(payment_id, last_four_digits)
       └── bank_transfer_payments(payment_id, bank_reference)

D. TABLE_PER_CLASS: a table for each concrete entity
   card_payments                 bank_transfer_payments
   id, amount, last_four_digits  id, amount, bank_reference
   (but Payment remains an entity root for polymorphic queries)
~~~

Approaches A and D can produce tables that look similar, but **their persistence semantics differ**. With **@MappedSuperclass**, the superclass is not an entity, so there is no root JPQL query through the superclass. With **TABLE_PER_CLASS**, the superclass is an entity in a JPA hierarchy, allowing queries over all subtypes from the root.

This lesson helps distinguish **Java language inheritance** from **inheritance in the ORM model**, understand the schema/SQL of each strategy, choose a solution based on actual queries and data constraints, and avoid common mistakes during development or system migration.

## 1. What can inheritance in Java do?

### 1.1. is-a, attributes, and polymorphism

~~~java
public abstract class Payment {
    private final BigDecimal amount;

    protected Payment(BigDecimal amount) {
        this.amount = amount;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public abstract String methodCode();
}
~~~

~~~java
public final class CardPayment extends Payment {
    private final String lastFourDigits;

    public CardPayment(BigDecimal amount, String lastFourDigits) {
        super(amount);
        this.lastFourDigits = lastFourDigits;
    }

    @Override
    public String methodCode() {
        return "CARD";
    }
}
~~~

~~~java
public final class BankTransferPayment extends Payment {
    private final String bankReference;

    public BankTransferPayment(BigDecimal amount, String bankReference) {
        super(amount);
        this.bankReference = bankReference;
    }

    @Override
    public String methodCode() {
        return "TRANSFER";
    }
}
~~~

Usage:

~~~java
Payment payment = new CardPayment(
    new BigDecimal("150000.00"), "1234");

System.out.println(payment.methodCode()); // CARD
~~~

**Payment** is the reference type; the actual instance is **CardPayment**. Java selects the overridden behavior based on the runtime type, known as **polymorphism**.

The **extends** keyword helps:

- Reuse accessible state and methods from the superclass.
- Declare/override behavior of the subclass.
- Handle multiple subtypes through a common type.
- Model the **CardPayment is-a Payment** relationship.
- Apply Java's rules on constructors, access modifiers, abstract/final, and method dispatch.

It does **not** automatically choose table names, discriminator columns, primary key structures, or SQL for storing objects. A Java program without JPA still uses inheritance normally.

### 1.2. Inheritance differs from composition

~~~java
class CardPayment extends Payment { }
~~~

is an **is-a** relationship, whereas:

~~~java
class Order {
    private Address shippingAddress;
}
~~~

is a **has-a** relationship: Order **contains** Address, it is not a type of Address. For value objects such as address, currency, or coordinates, JPA provides **@Embeddable/@Embedded**; we should not create entity inheritance just to reuse a class.

Design rule: only use inheritance when a subtype can genuinely substitute the superclass in domain meaning, rather than choosing inheritance just to avoid repeating a few field declarations.

### 1.3. An interface does not automatically create an entity hierarchy

~~~java
public interface Payable {
    BigDecimal getAmount();
}

public class Invoice implements Payable { /* ... */ }
public class SubscriptionFee implements Payable { /* ... */ }
~~~

Two classes that both **implements Payable** share a common Java contract, but JPA does not thereby automatically provide a Payable entity root to query all Invoices and SubscriptionFees. An interface does not replace **@Entity**, **@Inheritance**, or the persistence metadata of the concrete classes.

### 1.4. Class inheritance does not mean table inheritance

In SQL, two tables with the same columns:

~~~sql
CREATE TABLE card_payments (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL,
    last_four_digits VARCHAR(4) NOT NULL
);

CREATE TABLE bank_transfer_payments (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL,
    bank_reference VARCHAR(100) NOT NULL
);
~~~

do not automatically have a "bank_transfer_payments extends card_payments" relationship. Querying **card_payments** does not automatically return rows from the other table. To read both in SQL, you can use **UNION ALL**, a view, or an explicitly designed parent/child table model.

Some RDBMSs have specific table inheritance features, but these should not be equated with standard JPA inheritance strategies. When we say "inheritance in the database" in this lesson, we mean **how an ORM represents a Java hierarchy in a relational schema**, without assuming the RDBMS supports Java-style inheritance.

## 2. Three independent questions that must be answered

| Question | Responsible layer | Example |
|---|---|---|
| Is CardPayment a Payment? | Java type system | CardPayment extends Payment |
| Which table is CardPayment stored in? | JPA mapping + DB schema | SINGLE_TABLE/JOINED/TABLE_PER_CLASS |
| Does querying Payment return CardPayment? | JPA entity inheritance | Yes when Payment is an entity root |
| Can a superclass sharing metadata be queried? | JPA managed type | No if it is only @MappedSuperclass |
| Can Payment be referenced by a FK? | Entity mapping + DB schema | Easier when there is a shared Payment table |
| Do the tables actually have UNIQUE/CHECK/FK? | Database migration | Must be created and verified in the DB |

A Java file compiling successfully does not prove the JPA mapping is valid, and a valid JPA mapping does not prove the constraints exist in the production database. You must understand that **Java type**, **ORM entity model**, and **physical relational model** are three related but non-identical layers.

## 3. Options in JPA

| Mechanism | Annotation | Is superclass an entity? | Typical storage | Polymorphic query from superclass? |
|---|---|---|---|---|
| Mapping reuse | @MappedSuperclass | No | Parent fields repeated in child entity tables | No |
| Single shared table | @Entity + @Inheritance(SINGLE_TABLE) | Yes | One table, discriminator column | Yes |
| Parent/child tables | @Entity + @Inheritance(JOINED) | Yes | Root table and subtype tables joined by PK | Yes |
| One table per concrete class | @Entity + @Inheritance(TABLE_PER_CLASS) | Yes | Each concrete table contains inherited fields | Yes, usually UNION |
| Embedded value | @Embeddable/@Embedded | No | Value fields in the owner table | Not as an independent entity |
| One entity using multiple tables | @SecondaryTable | One entity | Columns of one entity spread across multiple tables | Does not create a hierarchy |

**abstract class** does not determine the mapping. An abstract superclass can just be a plain Java class, can be marked **@MappedSuperclass**, or can be an **@Entity** acting as a root for polymorphic queries.

### 3.1. Default entity inheritance

If an entity extends another entity and the root does not specify **@Inheritance**, the default strategy according to JPA is **SINGLE_TABLE**. It is best to declare it explicitly on the root so that an important storage structure does not depend on the reader remembering the default:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment {
    // ...
}
~~~

You cannot arbitrarily choose SINGLE_TABLE for one subclass and JOINED for another subclass in the same standard hierarchy and expect the provider to apply each branch separately; the strategy applies to the entire entity inheritance hierarchy.

## 4. @MappedSuperclass: reusing mapping without creating an entity root

Many unrelated entities need **id, createdAt, updatedAt**. For example, Customer and Product are both created/updated over time, but Product is not a type of Customer and there is no need to query every "BaseRecord".

### 4.1. Superclass holding only metadata

~~~java
package com.example.common;

import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
public abstract class BaseRecord {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    @Column(name = "updated_at")
    private Instant updatedAt;

    protected BaseRecord() { }

    @PrePersist
    protected void onCreate() {
        Instant now = Instant.now();
        createdAt = now;
        updatedAt = now;
    }

    @PreUpdate
    protected void onUpdate() {
        updatedAt = Instant.now();
    }

    public Long getId() { return id; }
    public Instant getCreatedAt() { return createdAt; }
    public Instant getUpdatedAt() { return updatedAt; }
}
~~~

Two independent entities:

~~~java
@Entity
@Table(name = "customers")
public class Customer extends BaseRecord {
    @Column(name = "email", nullable = false, unique = true)
    private String email;

    protected Customer() { }
}
~~~

~~~java
@Entity
@Table(name = "products")
public class Product extends BaseRecord {
    @Column(name = "sku", nullable = false, unique = true)
    private String sku;

    protected Product() { }
}
~~~

The schema can be:

~~~sql
CREATE TABLE customers (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE,
    email VARCHAR(200) NOT NULL UNIQUE
);

CREATE TABLE products (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE,
    sku VARCHAR(100) NOT NULL UNIQUE
);
~~~

There is no **base_records** table. JPA uses the mapping defined in BaseRecord to map each concrete entity. The two tables can auto-increment IDs independently because they **do not belong to the same entity inheritance hierarchy**.

### 4.2. BaseRecord cannot be queried directly as an entity

~~~java
// Invalid as a standard JPQL root when BaseRecord is only @MappedSuperclass.
em.createQuery("select b from BaseRecord b", BaseRecord.class);
~~~

And:

~~~java
// A @MappedSuperclass cannot be used as a generic entity association target.
@ManyToOne
private BaseRecord target;
~~~

Because **BaseRecord is not an @Entity**, it has no independent identity/entity name for JPA to query or use as an association target. Even though Java allows:

~~~java
BaseRecord record = new Product();
~~~

the statement **select b from BaseRecord b** does not automatically mean "UNION customers and products".

This is a very easy difference to confuse: **polymorphism in Java** still exists, while **polymorphic queries in JPA** only exist when there is a properly mapped entity root.

### 4.3. Overriding inherited mappings

A legacy entity wants to rename the createdAt column:

~~~java
@Entity
@Table(name = "legacy_customers")
@AttributeOverride(
    name = "createdAt",
    column = @Column(
        name = "date_created",
        nullable = false,
        updatable = false
    )
)
public class LegacyCustomer extends BaseRecord {
    // ...
}
~~~

**@AttributeOverride** only replaces the column metadata of a basic attribute. When defining an override, you should specify all important settings such as **nullable**, **updatable**, length/precision/scale if applicable. If the superclass contains an association whose join mapping needs overriding, use **@AssociationOverride** where appropriate.

A mapped superclass can share **@Id**, **@Version**, lifecycle callbacks, and permitted mappings. You should not put too much unrelated behavior into a superclass just because multiple entities need a few similar columns.

### 4.4. Suitable use cases

Choose **@MappedSuperclass** when you only need to share mappings and foundational logic such as audit timestamps, ID, or version, while the entities:

- have independent tables and lifecycles;
- do not need to be queried through a root entity;
- do not need associations pointing to the superclass;
- are not genuinely subtypes of the same business concept.

Note that if you change a field in the superclass, migrations may have to update **multiple child tables**; sharing code does not mean schemas stay synchronized automatically.

## 5. @Entity on the superclass: establishing an entity hierarchy

Suppose Payment is genuinely a domain concept, and CardPayment and BankTransferPayment are concrete types. The application needs:

~~~java
List<Payment> payments = em.createQuery(
    "select p from Payment p", Payment.class
).getResultList();
~~~

and wants another entity to reference any Payment regardless of type:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "payment_id")
private Payment payment;
~~~

This is the case for considering **@Entity on the superclass**. The root can be **abstract** so that a "generic" Payment cannot be instantiated, while still being a managed entity type for polymorphic queries.

### 5.1. Example Payment root with SINGLE_TABLE

~~~java
package com.example.billing;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Payment {
    @Id
    @SequenceGenerator(
        name = "payment_id_generator",
        sequenceName = "payment_id_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_generator"
    )
    private Long id;

    @Column(name = "amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "created_at", nullable = false, updatable = false)
    private Instant createdAt;

    protected Payment() { }

    protected Payment(BigDecimal amount, Instant createdAt) {
        Objects.requireNonNull(amount);
        Objects.requireNonNull(createdAt);
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Amount must not be negative");
        }
        this.amount = amount;
        this.createdAt = createdAt;
    }

    public Long getId() { return id; }
    public BigDecimal getAmount() { return amount; }
    public Instant getCreatedAt() { return createdAt; }

    public abstract String methodCode();
}
~~~

Subclasses:

~~~java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    @Column(name = "last_four_digits", length = 4)
    private String lastFourDigits;

    protected CardPayment() { }

    public CardPayment(
            BigDecimal amount, Instant createdAt, String digits) {
        super(amount, createdAt);
        if (digits == null || !digits.matches("[0-9]{4}")) {
            throw new IllegalArgumentException("Exactly four digits required");
        }
        this.lastFourDigits = digits;
    }

    public String getLastFourDigits() { return lastFourDigits; }

    @Override
    public String methodCode() { return "CARD"; }
}
~~~

~~~java
@Entity
@DiscriminatorValue("TRANSFER")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", length = 100)
    private String bankReference;

    protected BankTransferPayment() { }

    public BankTransferPayment(
            BigDecimal amount, Instant createdAt, String reference) {
        super(amount, createdAt);
        if (reference == null || reference.isBlank()) {
            throw new IllegalArgumentException("Missing transaction reference");
        }
        this.bankReference = reference;
    }

    public String getBankReference() { return bankReference; }

    @Override
    public String methodCode() { return "TRANSFER"; }
}
~~~

This example uses **GenerationType.SEQUENCE** with a sequence defined in the DB to illustrate a shared ID source and allow comparison with TABLE_PER_CLASS. For DBs that do not support sequences, you need to choose another suitable ID strategy and ensure provider support. This code is used to understand the mapping structure; each strategy presented in subsequent sections is an **alternative variant**—do not register all three variants simultaneously in one persistence unit.

### 5.2. An abstract root can still be queried

~~~java
Payment payment = em.find(Payment.class, paymentId);
List<Payment> payments = em.createQuery(
    "select p from Payment p order by p.createdAt desc",
    Payment.class
).getResultList();
~~~

Payment is abstract so you cannot call **new Payment(...)**, but it is an **@Entity**, so JPA can query the polymorphic root. The returned objects have concrete type CardPayment or BankTransferPayment depending on the data.

Entity inheritance also allows associations to the Payment root, which @MappedSuperclass cannot do as a generic target entity.

## 6. SINGLE_TABLE: one table for the entire hierarchy

SINGLE_TABLE stores inherited attributes and all subtype-specific attributes in the same table. A **discriminator** column indicates which subtype each row belongs to.

### 6.1. Mapping

~~~java
@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Payment { /* id, amount, createdAt ... */ }
~~~

~~~java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment { /* lastFourDigits ... */ }
~~~

~~~java
@Entity
@DiscriminatorValue("TRANSFER")
public class BankTransferPayment extends Payment { /* bankReference ... */ }
~~~

Discriminator values should be set explicitly to ensure compatibility with data and deployments, avoiding reliance on automatic class names when refactoring.

### 6.2. Schema and data

~~~sql
CREATE SEQUENCE payment_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    payment_kind VARCHAR(24) NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,

    last_four_digits VARCHAR(4),
    bank_reference VARCHAR(100),

    CONSTRAINT chk_payment_kind CHECK (
        payment_kind IN ('CARD', 'TRANSFER')
    ),

    CONSTRAINT chk_payment_subtype_fields CHECK (
        (
            payment_kind = 'CARD'
            AND last_four_digits IS NOT NULL
            AND bank_reference IS NULL
        )
        OR
        (
            payment_kind = 'TRANSFER'
            AND bank_reference IS NOT NULL
            AND last_four_digits IS NULL
        )
    ),

    CONSTRAINT chk_payment_amount CHECK (amount >= 0)
);
~~~

The DDL is a PostgreSQL example to explain the structure. Data:

| id | payment_kind | amount | last_four_digits | bank_reference |
|---:|---|---:|---|---|
| 101 | CARD | 150000.00 | 1234 | NULL |
| 102 | TRANSFER | 420000.00 | NULL | TXN-A7 |

A CARD row does not have bankReference, and a TRANSFER row does not have lastFourDigits. Therefore, **columns belonging only to a subtype must typically allow NULL at the table level**, whereas business logic may require non-null **when the corresponding subtype is selected**.

If you put **@Column(nullable=false)** directly on CardPayment.lastFourDigits in SINGLE_TABLE and the provider generates unconditional DDL, the shared table might not be able to store BankTransferPayment. You must design **discriminator-dependent CHECK constraints** and subtype-level validation rather than simply placing unconditional NOT NULL.

### 6.3. Illustrative SQL

Persist:

~~~java
Payment p = new CardPayment(
    new BigDecimal("150000.00"), Instant.now(), "1234");
em.persist(p);
~~~

SQL may look like:

~~~sql
INSERT INTO payments (
    id, payment_kind, amount, created_at, last_four_digits
)
VALUES (?, 'CARD', 150000.00, ?, '1234');
~~~

Root query:

~~~sql
SELECT id, payment_kind, amount, created_at,
       last_four_digits, bank_reference
FROM payments
ORDER BY created_at DESC;
~~~

The provider relies on **payment_kind** to instantiate the concrete subtype. There is no need to JOIN subtype tables because they do not exist.

### 6.4. Pros and cons

**Pros:** one table and one shared ID namespace; simple polymorphic SELECT; FKs from Order/Refund to Payment can point directly to **payments(id)**; writing a Payment usually requires only one row; convenient if subtypes share many fields and the system frequently queries all Payments.

**Cons:** many NULL columns when subtypes have their own fields; subtype-specific constraints are hard to express with plain NOT NULL; the table can become very wide; the shared schema is affected when adding a subtype; the discriminator becomes critical data requiring migration when type codes change; workloads/retention of subtypes may differ significantly while sharing one table.

### 6.5. When to choose it?

SINGLE_TABLE is suitable if:

- Most shared fields/behaviors are genuinely meaningful.
- Polymorphic queries and polymorphic FKs to the root are major requirements.
- The number of subclasses and subtype-specific fields is kept under control.
- CHECK/validation can be used to protect subtype-specific rules.
- Simplicity of shared queries outweighs physical separation of subtypes.

Do not choose it merely because it is the default if the schema will become a very wide table with many distinct types and hard-to-maintain constraints.

## 7. JOINED: root table and subtype tables

With **JOINED**, fields declared on the root entity are stored in the root table. Fields specific to each subclass reside in the subclass's auxiliary table. A concrete object is represented by **one root row + one subtype row**, sharing the same primary key value.

### 7.1. JPA Mapping

Change the root configuration compared to SINGLE_TABLE:

~~~java
@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    // @Id, amount, createdAt, ...
}
~~~

The subclasses:

~~~java
@Entity
@Table(name = "card_payments")
@PrimaryKeyJoinColumn(name = "payment_id")
public class CardPayment extends Payment {
    @Column(name = "last_four_digits", nullable = false, length = 4)
    private String lastFourDigits;
    // Constructor/getter...
}
~~~

~~~java
@Entity
@Table(name = "bank_transfer_payments")
@PrimaryKeyJoinColumn(name = "payment_id")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", nullable = false, length = 100)
    private String bankReference;
    // Constructor/getter...
}
~~~

This is an **alternative mapping** to the SINGLE_TABLE example: do not declare two sets of entities with the same names simultaneously in one persistence unit. **@PrimaryKeyJoinColumn** specifies the PK/FK column name of the subclass table referencing the root table. If the default name is suitable, this annotation can be omitted; explicit declaration helps control the schema.

With JOINED, a discriminator may be used depending on configuration and provider, but it is not the sole way to distinguish types as in SINGLE_TABLE: the presence of a row in a subtype table can serve as the basis for determining the concrete type.

### 7.2. Relational schema

~~~sql
CREATE SEQUENCE payment_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL
);

CREATE TABLE card_payments (
    payment_id BIGINT PRIMARY KEY,
    last_four_digits VARCHAR(4) NOT NULL,

    CONSTRAINT fk_card_payment_base
        FOREIGN KEY (payment_id) REFERENCES payments(id)
);

CREATE TABLE bank_transfer_payments (
    payment_id BIGINT PRIMARY KEY,
    bank_reference VARCHAR(100) NOT NULL,

    CONSTRAINT fk_transfer_payment_base
        FOREIGN KEY (payment_id) REFERENCES payments(id)
);
~~~

Corresponding data:

~~~text
payments
id    amount       created_at
101   150000.00    ...
102   420000.00    ...

card_payments
payment_id   last_four_digits
101          1234

bank_transfer_payments
payment_id   bank_reference
102          TXN-A7
~~~

A **CardPayment** is **one JPA entity**, even though its data resides across two rows in two tables. This is not two independent entities with a @OneToOne relationship. The Java object still has one ID and one identity in the persistence context.

### 7.3. Illustrative INSERT/SELECT

Persisting CardPayment can result in:

~~~sql
INSERT INTO payments (id, amount, created_at)
VALUES (101, 150000.00, ?);

INSERT INTO card_payments (payment_id, last_four_digits)
VALUES (101, '1234');
~~~

Both INSERTs belong to **one transaction**; if the subtype INSERT fails, the transaction must roll back to avoid an incomplete root row.

Querying CardPayment by ID:

~~~sql
SELECT p.id, p.amount, p.created_at,
       cp.last_four_digits
FROM payments p
JOIN card_payments cp ON cp.payment_id = p.id
WHERE p.id = 101;
~~~

The root query **select p from Payment p** may require JOINing subtype tables or another provider SQL strategy to determine the type and fetch subclass fields. Actual SQL depends on the JPA provider, dialect, fetch plan, discriminator, and hierarchy; the two statements above are only for explaining the structure.

### 7.4. Strengths

- Shared fields are normalized into one root table.
- Subtype-specific fields have their own table, making **NOT NULL** and **CHECK** simpler.
- There is a common **payments.id** so FKs from Order/Refund can reference any Payment type.
- Adding a shared field usually modifies the root table; a subtype field modifies the child table.
- Child tables can have indexes, constraints, and operational strategies tailored to the subtype.
- A system with many business operations using the root entity still maintains a single shared identity.

### 7.5. Weaknesses and DB constraint limitations

- Subtype queries and polymorphic queries are usually more expensive due to JOINs.
- INSERT/DELETE may require operating on multiple tables.
- Multi-level hierarchies create deeper join chains.
- Schema/migration is more complex than a single shared table.
- Foreign keys from child tables to the root only guarantee **that a child row does not reference a non-existent root**; they do not automatically guarantee every root always has exactly one row in a child table.
- If SQL outside the ORM has write permissions, it could intentionally create the same root ID in two subtype tables. Preventing that state at the DB level requires additional policies/discriminator consistency/triggers or restricting write paths.

Example of data that is still FK-valid yet violates the subtype model:

~~~text
payments.id = 101
card_payments.payment_id = 101
bank_transfer_payments.payment_id = 101
~~~

JPA treats an instance as having one concrete class; a schema with two independent FKs does not automatically enforce "exactly one subtype". This clearly illustrates the gap between **entity hierarchy** and **physical relational integrity**.

### 7.6. When to choose JOINED?

Suitable when:

- Many shared fields genuinely belong to a root domain entity.
- There are many required subtype-specific fields.
- A polymorphic FK to a stable root table is needed.
- You want to separate subtype attributes from the shared data table.
- You are willing to pay the cost of JOINs and multi-table migrations.

## 8. TABLE_PER_CLASS: a table per concrete class, yet with an entity hierarchy

**TABLE_PER_CLASS** stores inherited fields together with subtype-specific fields in **each concrete subtype table**, while **the root remains an @Entity**. Thus, JPA queries can still run through the Payment root.

### 8.1. Mapping

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment {
    @Id
    @SequenceGenerator(
        name = "payment_id_generator",
        sequenceName = "payment_id_seq",
        allocationSize = 1
    )
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_generator"
    )
    private Long id;

    @Column(name = "amount", nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    // Constructors/getters...
}
~~~

~~~java
@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment {
    @Column(name = "last_four_digits", nullable = false)
    private String lastFourDigits;
    // ...
}
~~~

~~~java
@Entity
@Table(name = "bank_transfer_payments")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", nullable = false)
    private String bankReference;
    // ...
}
~~~

In this example **Payment is abstract**, so conceptually concrete Payment records reside in the two child tables. DDL details when the root class is abstract depend on the provider and other metadata; do not treat this example as a script that runs automatically on every RDBMS.

### 8.2. Illustrative schema

~~~sql
CREATE SEQUENCE payment_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE card_payments (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    last_four_digits VARCHAR(4) NOT NULL
);

CREATE TABLE bank_transfer_payments (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(19, 2) NOT NULL CHECK (amount >= 0),
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    bank_reference VARCHAR(100) NOT NULL
);
~~~

No discriminator is needed on each table: the table name identifies the concrete type in direct SQL reads. However, querying **Payment** must combine the tables.

### 8.3. Polymorphic queries may require UNION

~~~java
List<Payment> payments = em.createQuery(
    "select p from Payment p order by p.createdAt desc",
    Payment.class
).getResultList();
~~~

Conceptual SQL:

~~~sql
SELECT id, amount, created_at,
       last_four_digits,
       NULL AS bank_reference,
       'CARD' AS kind
FROM card_payments

UNION ALL

SELECT id, amount, created_at,
       NULL AS last_four_digits,
       bank_reference,
       'TRANSFER' AS kind
FROM bank_transfer_payments;
~~~

This is illustrative SQL; a provider may generate an outer nested query wrapper, cast NULLs, add aliases, conditions, pagination, or another query approach. When there are many subtypes, root queries increasingly have to merge many sources.

Meanwhile:

~~~java
List<CardPayment> cards = em.createQuery(
    "select c from CardPayment c", CardPayment.class
).getResultList();
~~~

usually only needs the **card_payments** table and does not join a root.

### 8.4. Identity across the entire hierarchy

If both tables use independent IDENTITY/sequences:

~~~text
card_payments.id = 7
bank_transfer_payments.id = 7
~~~

two records can share the same ID value while belonging to different subtypes. For a hierarchy that needs polymorphic queries, persisting through the root, and relations to the root, **the identity strategy should be defined at the hierarchy level**; a shared ID source such as a sequence/UUID can prevent collisions.

**GenerationType.IDENTITY** on each concrete table is not supported/compatible identically for TABLE_PER_CLASS across providers, because it does not guarantee a shared ID space. Choose the generator and provider version based on actual capabilities. The example uses a shared sequence for illustration.

### 8.5. Polymorphic FKs are a major issue

With SINGLE_TABLE and JOINED, a common **payments(id)** table serves as the FK target:

~~~text
orders.payment_id → payments.id
~~~

With TABLE_PER_CLASS, if there is no physical payments table containing all IDs, a standard foreign key:

~~~sql
FOREIGN KEY (payment_id) REFERENCES payments(id)
~~~

does not automatically have an existing target. The DB cannot use a simple FK pointing arbitrarily to **card_payments** or **bank_transfer_payments** based on type.

If an Order needs to reference a polymorphic Payment and be protected by a FK, you may need to change the inheritance strategy, split FKs per subtype, or design a separate reference+type/registry with appropriate validation/constraints. Do not rely on Java mappings to assume the DB can create a FK pointing to multiple tables.

### 8.6. Pros and cons

**Pros:** concrete tables have all their own columns, making NOT NULL easy to set; subtype queries are usually clean; each table can optimize its own indexes/retention.

**Cons:** inherited fields are repeated across multiple schemas; shared migrations must run across multiple tables; root queries often use UNION; polymorphic FKs are difficult; identity requires shared management; many subtypes make root queries more complex.

TABLE_PER_CLASS can make sense when subtype data operates relatively independently and **polymorphic queries/associations are rarely needed**. If the Payment root is central to transactions and many modules need to reference it, you usually must carefully consider the other two strategies.

## 9. Comprehensive comparison table

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Physical tables | One shared table | Root + subtype tables | One table per concrete subtype |
| Where inherited fields are stored | Shared table | Root | Repeated in each concrete table |
| Subtype fields | Columns in shared table | Subtype table | Concrete table |
| Reading a subtype | Filter by discriminator | JOIN root + subtype | Usually one table |
| Polymorphic root read | Usually one table | Provider's inheritance JOIN/SQL | Usually UNION |
| Writing a subtype | Usually one row | Root + subtype row | One concrete row |
| Subtype-specific constraints | CHECK by type | NOT NULL on subtype table | NOT NULL on concrete table |
| FK to Payment root | Simple via shared table | Simple via root table | Difficult without root table |
| Adding a shared field | One table | Root | Multiple tables |
| Adding a new subtype | Add columns to shared table | Create subtype table | Create concrete table |
| Shared ID | Natural | Provided by root | Requires generator/global uniqueness design |
| Operational separation | Limited | Moderate | Higher between subtypes |
| Simplicity of polymorphic queries | Usually good | Moderate | Usually more complex |

These are **conceptual trade-offs**, not performance benchmarks. Real queries are affected by indexes, cardinality, provider, database, cache, number of subtypes, pagination, and query optimizer statistics.

### 9.1. One API, three SQL patterns

A service may call:

~~~java
Payment payment = em.find(Payment.class, paymentId);
~~~

but execution may be:

~~~text
SINGLE_TABLE:
    SELECT ... FROM payments WHERE id = ?

JOINED:
    SELECT ... FROM payments p
    LEFT JOIN card_payments ...
    LEFT JOIN bank_transfer_payments ...
    WHERE p.id = ?
    (or equivalent SQL chosen by the provider)

TABLE_PER_CLASS:
    SELECT ... FROM (
        SELECT ... FROM card_payments
        UNION ALL
        SELECT ... FROM bank_transfer_payments
    ) p WHERE p.id = ?
    (or equivalent SQL chosen by the provider)
~~~

The Java API does not reveal the SQL cost. To optimize, you must understand the mapping and measure on a real database.

## 10. Distinguishing @MappedSuperclass from TABLE_PER_CLASS

This pair causes the most confusion because **their schemas can look identical**.

~~~java
@MappedSuperclass
abstract class BasePayment {
    @Id Long id;
    BigDecimal amount;
}

@Entity
class CardPayment extends BasePayment { ... }

@Entity
class BankTransferPayment extends BasePayment { ... }
~~~

versus:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
abstract class Payment {
    @Id Long id;
    BigDecimal amount;
}

@Entity
class CardPayment extends Payment { ... }

@Entity
class BankTransferPayment extends Payment { ... }
~~~

Differences:

| | @MappedSuperclass | TABLE_PER_CLASS |
|---|---|---|
| Root has @Entity | No | Yes |
| Root is a managed entity type | No | Yes |
| Query **select p from Root p** | Not a valid JPQL entity root | Yes, polymorphic query |
| Other entities can have association to root | Not via mapped superclass root | Yes in JPA model, though DB FK can be hard |
| Root has entity identity | No | Yes |
| Inherited fields stored in each concrete table | Can be | Yes |
| Purpose | Share mapping | Represent an entity hierarchy |

If the goal is only to share **id, createdAt** among disparate classes, **@MappedSuperclass** is the right and simpler tool. If the goal is to **query all Payments**, a true entity hierarchy is needed.

## 11. Polymorphic JPQL, TYPE, and subtype queries

### 11.1. Root query returning multiple concrete types

~~~java
List<Payment> payments = em.createQuery(
    """
    select p
    from Payment p
    where p.amount >= :minimum
    order by p.createdAt desc
    """,
    Payment.class
)
.setParameter("minimum", new BigDecimal("100000.00"))
.getResultList();
~~~

If Payment is an entity root, the result can contain multiple concrete subtypes. When calling:

~~~java
for (Payment p : payments) {
    System.out.println(p.methodCode());
}
~~~

Java dispatches to CardPayment/BankTransferPayment implementations based on runtime type. This is where **Java polymorphism** and **JPA polymorphic queries** come together.

### 11.2. Querying a specific subclass

~~~java
List<CardPayment> cards = em.createQuery(
    """
    select c
    from CardPayment c
    where c.lastFourDigits = :digits
    """,
    CardPayment.class
)
.setParameter("digits", "1234")
.getResultList();
~~~

Subtype queries may be optimized differently depending on the strategy. With SINGLE_TABLE, the provider filters by discriminator; with JOINED it may join the root table; with TABLE_PER_CLASS it usually reads the subtype table.

### 11.3. TYPE for filtering subtypes

~~~java
List<Payment> onlyCards = em.createQuery(
    """
    select p
    from Payment p
    where type(p) = CardPayment
    """,
    Payment.class
).getResultList();
~~~

**TYPE(p)** in JPQL expresses the concrete entity type of p. It does not require comparing a hard-coded discriminator string like "CARD" in domain queries. The provider translates the expression to SQL depending on the inheritance strategy.

With multi-level type hierarchies, a type equality condition differs from selecting all descendants of a branch; you need to clearly determine the business meaning and desired entity types.

### 11.4. TREAT for accessing subtype attributes

When you already have a Payment root alias and need to use a field belonging only to CardPayment, JPA provides **TREAT** to downcast the expression to an entity subtype:

~~~java
List<Payment> matching = em.createQuery(
    """
    select p
    from Payment p
    where treat(p as CardPayment).lastFourDigits = :digits
    """,
    Payment.class
)
.setParameter("digits", "1234")
.getResultList();
~~~

Specific syntax and SQL optimization need to be compatible with the JPA/provider version in use. In simple problems, querying directly **from CardPayment c** as in the previous section is easier to read. TREAT is useful when complex queries start from a polymorphic root/association.

### 11.5. Entity inheritance does not mean every query must use the root

If a screen only shows bank transfer payments:

~~~java
select t from BankTransferPayment t
~~~

querying the subclass directly is more suitable than **select p from Payment p** followed by filtering with **instanceof** in Java. Pushing conditions down to the DB avoids loading unnecessary data and takes advantage of indexes.

At the same time, you should not return the entity graph directly to a JSON API if there are lazy associations or sensitive information; use a DTO/projection with selected fields.

## 12. Associations to the superclass and FK constraints

Suppose Order stores Payment:

~~~java
@Entity
@Table(name = "orders")
public class Order {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "payment_id", nullable = false)
    private Payment payment;

    protected Order() { }
}
~~~

Because Payment is an entity root, code can do:

~~~java
Order order = em.find(Order.class, orderId);
Payment payment = order.getPayment();

if (payment instanceof CardPayment card) {
    System.out.println(card.getLastFourDigits());
}
~~~

However, physical FKs differ across strategies.

### 12.1. SINGLE_TABLE

~~~sql
ALTER TABLE orders
    ADD CONSTRAINT fk_order_payment
    FOREIGN KEY (payment_id) REFERENCES payments(id);
~~~

One FK can reference every subtype because they reside in the same payments table.

### 12.2. JOINED

Similarly, the root payments table holds all IDs; a FK to **payments(id)** protects that Order must have an existing Payment. When loading a subtype, the ORM may need to join the child table as well.

### 12.3. TABLE_PER_CLASS

There is no physical root table containing all payment IDs in the sample schema, so a standard FK to a polymorphic Payment is not straightforward. **The JPA association expresses the object-oriented intent**, but **the DB schema still needs a separate solution** for referential integrity.

If the domain has many relationships referencing the root, this can be an important reason to avoid TABLE_PER_CLASS.

### 12.4. @MappedSuperclass cannot serve as an association target

~~~java
@MappedSuperclass
abstract class BaseRecord { ... }
~~~

You cannot use **@ManyToOne BaseRecord** as a polymorphic entity relationship, because BaseRecord is not an entity. If concrete classes do not truly belong to a domain hierarchy, you should keep multiple explicit associations or model another shared entity, instead of adding @Entity to BaseRecord just to make a FK.

## 13. Real data constraints and inheritance strategies

JPA annotations cannot replace constraints actually created in the DB. Each strategy changes **which constraints can be placed naturally**.

### 13.1. Different NOT NULL conditions

With SINGLE_TABLE, subtype-specific attributes like **last_four_digits** must be nullable for TRANSFER rows. If you want CardPayment to always have lastFourDigits, use a CHECK based on **payment_kind**.

With JOINED or TABLE_PER_CLASS, lastFourDigits resides in the card_payments table, so NOT NULL can be applied directly.

### 13.2. Unique on an inherited business key

Suppose every Payment has an **externalReference**, required to be unique **across the entire hierarchy**:

- **SINGLE_TABLE:** a unique constraint on the shared column can protect the entire hierarchy.
- **JOINED:** a unique constraint on the root table protects the entire hierarchy.
- **TABLE_PER_CLASS:** separate unique constraints on each subtype table **do not prevent** the same externalReference in another subtype. A shared mechanism such as a registry/separate table or another design is needed.

This is why choosing an inheritance strategy is a decision about **data integrity**, not just performance.

### 13.3. CHECK and enum are not discriminators

A business field:

~~~java
@Enumerated(EnumType.STRING)
private PaymentStatus status;
~~~

is different from the discriminator used to determine the **concrete entity type**. **status=COMPLETED** is the state of a Payment; **payment_kind=CARD** is the entity type. You should not merge these two concepts into one if they have different lifecycles.

### 13.4. Updating a subtype does not mean changing the type

Do not do:

~~~java
payment.setPaymentKind("TRANSFER");
~~~

and think a CardPayment instance automatically turns into a BankTransferPayment. The **concrete Java class** is determined when the object is created; changing the discriminator directly via native SQL or updating the column with bad code can make the database incompatible with the stored fields.

If the domain requires changing the "payment method", it is usually better to create a new Payment subtype or model **payment method** as a value object/association rather than mutating the identity and Java class of the old entity. Keep audit rules, history, foreign keys, and transactions clear.

## 14. Transactions, @Version, and entity identity

Regardless of which inheritance strategy is chosen, JPA still manages the state of **one entity object** in the persistence context. A CardPayment does not become two entities just because JOINED uses two tables.

### 14.1. Persisting one instance, transaction writes to multiple tables if needed

~~~java
EntityTransaction tx = em.getTransaction();
try {
    tx.begin();

    Payment payment = new CardPayment(
        new BigDecimal("150000.00"),
        Instant.now(),
        "1234"
    );

    em.persist(payment);
    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
}
~~~

With a resource-local EntityManager, **commit** ends the transaction. With JTA/container, the manager coordinates the transaction. The number of SQL statements depends on the strategy, but the write operations for one Payment must reside within an appropriate transaction to maintain consistency.

### 14.2. One ID and one persistence identity

In JOINED:

~~~text
payments.id = 101
card_payments.payment_id = 101
~~~

that is still **CardPayment id=101**, not an independent Payment id=101 and CardPayment id=101. Do not create separate repositories to persist "two halves" of the same object using two different EntityManagers.

In SINGLE_TABLE, one row corresponds to one entity. In TABLE_PER_CLASS, each subtype row is an entity, but the shared hierarchy makes identity/polymorphic queries require clear design.

### 14.3. @Version in a hierarchy

The root can declare:

~~~java
@Version
private Long version;
~~~

Subtypes inherit the version mapping. The provider uses the version to detect conflicting concurrent updates according to optimistic locking semantics:

~~~sql
UPDATE payments
SET amount = ?, version = ?
WHERE id = ? AND version = ?;
~~~

This SQL example is for the case where version resides in the root table. With SINGLE_TABLE, version is in the shared table; with JOINED, the inherited version is usually in the root; with TABLE_PER_CLASS, the version column is repeated in the concrete tables.

Do not place a separate @Version on each subclass for the same entity hierarchy as if they were unrelated entities. And **@Version does not automatically protect multi-row invariants** or bulk SQL/native SQL outside the entity provider's optimistic locking.

### 14.4. Dirty checking still works according to the concrete type

~~~java
CardPayment card = em.find(CardPayment.class, id);
card.changeSomeBusinessField(...);
~~~

If CardPayment is managed in a transaction, the provider detects changes and issues an UPDATE according to the mapping. The example class above intentionally did not expose a setter for lastFourDigits; you must provide a domain method if the field is allowed to be modified.

In JOINED, changing an inherited field like **amount** usually updates the root table; changing a subtype field like **lastFourDigits** usually updates the child table. In SINGLE_TABLE, both are in the shared table. In TABLE_PER_CLASS, both belong to the concrete table.

### 14.5. Bulk updates can bypass the entity lifecycle

~~~java
em.createQuery(
    "update CardPayment c set c.someAttribute = :value"
).executeUpdate();
~~~

This is an illustrative form (requires an actual attribute and corresponding parameter). JPQL bulk DML is not the same as per-entity dirty checking; it may not synchronize already loaded managed instances and has different version/callback handling rules. When a bulk update is needed, you must consider clear/refresh, transaction boundaries, concurrency, and the inheritance strategy. SQL subtype UPDATEs in JOINED/TABLE_PER_CLASS also have additional limitations regarding multi-table updates depending on the dialect/provider.

Do not treat read-only fields in mappings or JPA callbacks as a defense against all SQL executed outside the application.

## 15. Mechanisms that resemble inheritance but serve different purposes

### 15.1. @Embedded is composition, not a subtype

Suppose Payment has a payer billing address:

~~~java
@Embeddable
public class BillingAddress {
    private String street;
    private String city;

    protected BillingAddress() { }
}

@Entity
public class CardPayment extends Payment {
    @Embedded
    private BillingAddress billingAddress;
}
~~~

**BillingAddress** is a value object **inside** CardPayment. It is not a subclass of Payment, has no separate entity ID, and cannot be retrieved via **em.find(BillingAddress.class, id)**.

In a SINGLE_TABLE schema, the address columns can reside in the payments table. With JOINED, fields declared on the subtype can reside in card_payments. With TABLE_PER_CLASS, fields reside in the concrete table. These are two orthogonal axes:

- **Inheritance:** CardPayment **is a type of** Payment.
- **Composition:** CardPayment **has a** BillingAddress.

A design can use both inheritance and composition, but you should choose the right business relationship rather than forcing the entire model into a class tree.

### 15.2. @SecondaryTable splits columns of one entity, not creating subtypes

Suppose Customer has many rarely accessed fields and you want to separate them into an auxiliary table without subclasses:

~~~java
@Entity
@Table(name = "customers")
@SecondaryTable(
    name = "customer_details",
    pkJoinColumns = @PrimaryKeyJoinColumn(name = "customer_id")
)
public class Customer {
    @Id
    private Long id;

    @Column(name = "display_name")
    private String displayName;

    @Column(table = "customer_details", name = "description")
    private String description;
}
~~~

This is still **one Customer entity**; the auxiliary table holds attributes of the same entity, with no type column to distinguish subclasses. JOINED inheritance also uses a root table and extension tables, but **each child table represents a Java subtype**, whereas @SecondaryTable merely extends information for that single entity.

If subclasses differ only because you want to physically separate "rarely used" data without true is-a behavior, **@SecondaryTable** or composition may be more appropriate than inheritance.

### 15.3. Multiple classes extending the same Java class do not necessarily form a JPA hierarchy

Two entities both have:

~~~java
public class CardPayment extends CommonFields { }
public class BankTransferPayment extends CommonFields { }
~~~

if **CommonFields** is neither an @Entity nor declared with appropriate JPA metadata, there is no shared Payment query just because the code looks similar. If CommonFields is **@MappedSuperclass**, the inherited field mappings are reused, but the class itself is still not an entity root.

When you want to query multiple types together, you really need to consider an **@Entity root** rather than relying on naming or the appearance of a Java tree.

### 15.4. Class inheritance does not replace authorization

You might use a subclass **AdminUser extends User**, but admin privileges changing over time are usually **role/permission assignments**, not a one-time switch of a data row's concrete Java class. If a user can be granted or revoked multiple roles, a **UserRole** association model may be more suitable than entity inheritance. This is an important example of deciding to **model by domain**, not by annotation convenience.

## 16. Inherited fields, associations, and access types

### 16.1. Inherited basic fields are managed as entity attributes

In entity inheritance, fields declared on Payment still belong to the state of CardPayment:

~~~java
Payment p = em.find(Payment.class, id);
System.out.println(p.getAmount());
~~~

**amount** does not become a child entity or association. Where the amount column is placed is determined by the inheritance strategy, but in Java it remains an inherited basic property.

### 16.2. Associations defined on the root are inherited

For example, each Payment relates to an Order:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    // ...
}
~~~

This association applies to subtypes. With JOINED, the **order_id** column usually belongs to the payments root; with SINGLE_TABLE it belongs to the shared table; with TABLE_PER_CLASS it is placed into each concrete table according to the mapping.

Database FK constraints must follow the **actual table containing the column**, not the Java class containing the field in source code.

### 16.3. AttributeOverride and AssociationOverride

If a subclass or concrete entity needs to change the mapping of an inherited property where JPA allows it, you can use **@AttributeOverride** for basic attributes and **@AssociationOverride** for association mappings.

Example with @MappedSuperclass:

~~~java
@MappedSuperclass
public abstract class LegacyBase {
    @Column(name = "reference_code")
    private String referenceCode;
}
~~~

~~~java
@Entity
@Table(name = "external_documents")
@AttributeOverride(
    name = "referenceCode",
    column = @Column(name = "external_ref", length = 64)
)
public class ExternalDocument extends LegacyBase {
    // ...
}
~~~

Do not use overrides to force two subtypes in SINGLE_TABLE to have **two different columns for the same inherited field** when they are defined as **one shared persistence property** of the hierarchy; schema and semantics must be evaluated according to the strategy. Overrides help adjust mappings in supported situations, not alter the fundamental rules of an entity hierarchy.

### 16.4. Field access and property access

~~~java
@Id
private Long id;
~~~

usually leads to **field access**. If the @Id annotation is on the getter, JPA usually uses **property access**. When inheriting across classes, keep the access type consistent or use **@Access(AccessType.FIELD/PROPERTY)** explicitly.

Arbitrarily mixing annotations on fields in the superclass and getters in the subclass can cause attributes to be ignored, mapped twice, or have unexpected property names. With @MappedSuperclass, inherited fields still follow the chosen access strategy.

### 16.5. Constructors and class extensibility

A JPA entity requires a public/protected no-arg constructor according to JPA rules. Subclasses must be able to invoke the appropriate superclass constructor. Because providers may use proxies/enhancement to support lazy loading, you should not default to designing entity classes as final, final methods, or records in a pure-Java style while ignoring the limitations of your JPA provider.

The plain Java examples in Section 1 used final fields/classes to illustrate value semantics; when moving to entities, we switched to **protected no-arg constructors** and fields manageable by the provider. This is a difference between a "Java class that can be inherited" and a "class managed by an ORM" that must be deliberately accepted.

## 17. equals, hashCode, proxies, and subtype identity

### 17.1. Entity equality differs from value-object equality

Two CardPayment objects in Java may have the same **amount**, but that does not make them the same Payment. Entities are distinguished by **identity**, usually the primary key and entity type context, not merely by business field values.

Do not apply Lombok **@Data** directly to an entity hierarchy to automatically include all fields and associations in equals/hashCode, because:

- It can cause infinite recursion across bidirectional relationships.
- It can inadvertently trigger loading of lazy associations.
- Changing mutable fields alters hashCode while the object is in a HashSet.
- An ID generated after persist can change from null to an actual number.
- Comparing actual classes can run into provider-generated proxies.

### 17.2. Should you use getClass or instanceof?

In a real inheritance hierarchy, if comparing **CardPayment** and **BankTransferPayment** by ID, consistent semantics across subtypes, root, and proxies are needed. Using **instanceof Payment** could allow two subtypes with the same ID to compare equal even if they are different types; using strict **getClass()** can encounter differences due to proxies.

There is no single equals/hashCode template suitable for every provider and every ID strategy. Pragmatic rules:

- Define identity from the domain and database.
- Do not include mutable collections/associations in equality.
- With generated IDs, do not rely on hashCode changing after persist.
- Test with proxies, detached objects, and multiple persistence contexts.
- Do not use equality as a substitute for unique constraints in the DB.

### 17.3. Same row, same persistence context

The JPA identity map ensures a managed entity with a corresponding database identity is managed consistently within the same persistence context. With JOINED, root and subclass rows belong to **one entity**, so they must not be treated as two independent instances. A root query and a concrete subtype query can both resolve to that same managed object depending on the provider and entity identity.

When working with two different EntityManagers, two Java references can represent the same DB row, but you cannot use **==** to deduce they are the same object. This issue is independent of the table storage strategy.

## 18. Performance: one hierarchy does not mean one SQL plan

### 18.1. Polymorphic queries have different costs

A report screen for "100 most recent Payments":

~~~java
List<Payment> recent = em.createQuery(
    """
    select p
    from Payment p
    where p.createdAt >= :from
    order by p.createdAt desc, p.id desc
    """,
    Payment.class
)
.setParameter("from", fromInstant)
.setMaxResults(100)
.getResultList();
~~~

With SINGLE_TABLE, the DB can filter **payments.created_at** on one table. With JOINED, the provider may need to read subtype tables as well to determine concrete types/fields. With TABLE_PER_CLASS, it may have to union multiple concrete tables before sorting and limiting to 100 records.

This does not mean SINGLE_TABLE is guaranteed to be faster in every case. A query reading only CardPayments with subtype-specific fields and good indexes on card_payments may yield different results.

### 18.2. Indexes must match the query pattern

SINGLE_TABLE:

~~~sql
CREATE INDEX idx_payments_kind_created
    ON payments(payment_kind, created_at);
~~~

JOINED:

~~~sql
CREATE INDEX idx_payments_created
    ON payments(created_at);

-- The PK on card_payments.payment_id is already indexed according to how the DB implements PKs.
~~~

TABLE_PER_CLASS:

~~~sql
CREATE INDEX idx_card_payments_created
    ON card_payments(created_at);

CREATE INDEX idx_transfer_payments_created
    ON bank_transfer_payments(created_at);
~~~

Do not add all indexes on every table by a fixed formula. Use DB statistics, **EXPLAIN/EXPLAIN ANALYZE** where appropriate, and understand data distribution and selectivity. Indexes assist reads but increase INSERT/UPDATE overhead and storage.

### 18.3. N+1 from associations does not disappear because of inheritance

If Payment has an association to Order or Customer:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
private Customer customer;
~~~

iterating over many Payments and accessing **payment.getCustomer().getName()** can cause N+1 queries regardless of SINGLE_TABLE, JOINED, or TABLE_PER_CLASS.

Use projections, controlled join fetch/entity graphs, provider batch fetching, or write queries tailored to the use case. Do not use an inheritance strategy to solve a fetch plan mistake, and do not set EAGER fetch on every association to "dodge" lazy loading.

### 18.4. Caching and polymorphic objects

A hierarchy can be cached at the entity/persistence context level. With SINGLE_TABLE, the discriminator alongside row data helps identify the subtype; with JOINED/TABLE_PER_CLASS, the provider manages multi-table metadata. Second-level caching and invalidation depend on provider configuration, especially when the database is also updated via native SQL/batch jobs.

Do not infer from "shared superclass" that all subtypes must share the same cache policy or that the cache will automatically synchronize if another application modifies a table.

### 18.5. When to avoid inheritance for performance and complexity reasons?

If there are dozens of very different event types, each with dozens of distinct fields, and shared queries are only needed to display a log line, you can use:

- A shared **EventRecord** entity with standard metadata columns + an appropriate payload;
- One root entity with types managed via enum/type and composition;
- Independent entity tables alongside a service/query read model;
- A JPA hierarchy if polymorphism and constraints are still genuinely worthwhile.

Do not assume a 100-subclass class tree is the best way to represent 100 data variants that need statistical analysis.

## 19. Migration when changing the storage strategy

Switching a JPA strategy in an application with production data **is not just changing an enum**. Schemas, IDs, FKs, existing data, and legacy queries must all be migrated according to a plan.

### 19.1. SINGLE_TABLE to JOINED

Initially:

~~~text
payments(
  id, payment_kind, amount, created_at,
  last_four_digits, bank_reference
)
~~~

Target:

~~~text
payments(id, amount, created_at)
card_payments(payment_id, last_four_digits)
bank_transfer_payments(payment_id, bank_reference)
~~~

Necessary tasks:

1. Create subtype tables and appropriate FK/PK constraints.
2. Backfill subtype rows from the payments table based on payment_kind.
3. Reconcile counts, IDs, NULL/invalid states, and integrity per subtype.
4. Switch new code to **@Inheritance(JOINED)** and update queries/DAOs depending on old columns.
5. Coordinate two application versions potentially running concurrently during rollout.
6. Drop the old subtype columns from payments only after no old write/read paths remain.
7. Verify polymorphic query performance after data is separated.

Illustrative backfill:

~~~sql
INSERT INTO card_payments (payment_id, last_four_digits)
SELECT id, last_four_digits
FROM payments
WHERE payment_kind = 'CARD';

INSERT INTO bank_transfer_payments (payment_id, bank_reference)
SELECT id, bank_reference
FROM payments
WHERE payment_kind = 'TRANSFER';
~~~

These are only two illustrative steps: you must handle rows with null data, duplicate IDs, other subtypes, and consistency issues if the application keeps writing during backfill. Do not run verbatim in production without locking/dual-write/cutover plans, backups, and compatibility testing.

### 19.2. JOINED to SINGLE_TABLE

The reverse direction requires:

- Adding discriminator and subtype columns to the root table.
- Backfilling from child tables via JOIN on root ID.
- Establishing discriminator-based CHECK constraints to protect subtype-specific invariants.
- Changing entity mappings and queries.
- Dropping old subtype tables only after safe cutover.

When two subtypes have columns with the same name but **different meanings or data types**, do not automatically merge them into one column without designing shared semantics. The **reference** column of Transfer may differ from Card's reference; having the same name does not make them the same property.

### 19.3. TABLE_PER_CLASS to JOINED

You need to create the payments root and allocate/copy all IDs. If two concrete tables share the same IDs, collisions must be resolved **before** establishing the root PK; FKs or APIs storing old IDs may need a translation map. This illustrates why **ID generation** must be considered as soon as TABLE_PER_CLASS is chosen.

### 19.4. Changing @MappedSuperclass to @Entity is not a simple annotation swap

If Customer and Product both extend BaseRecord, and then you change:

~~~java
@MappedSuperclass
abstract class BaseRecord { ... }
~~~

to:

~~~java
@Entity
abstract class BaseRecord { ... }
~~~

you have changed the **persistence model**, not just added queryability. JPA now treats Customer and Product as belonging to one entity hierarchy and applies an inheritance strategy. Schemas, IDs, associations, and queries can change drastically. If Customer and Product are not the same domain entity type, do not do this merely to create a shared BaseRecord repository.

### 19.5. Renaming classes and discriminators

When using SINGLE_TABLE, keep **@DiscriminatorValue** stable:

~~~java
@DiscriminatorValue("CARD")
public class CardPayment extends Payment { ... }
~~~

If you rename the class to **CreditCardPayment** while keeping the CARD discriminator, old data can continue using the new mapping after appropriate migration/testing. If the discriminator relied on the default class name, renaming easily causes rows with old discriminator values to stop matching.

Stored discriminator codes should be treated as part of the **data contract**, migrated when changed, not merely display labels.

### 19.6. Migration and multiple application versions running concurrently

During a rolling deployment, old and new apps may temporarily use different mappings. For example, the old app writes card fields to payments, while the new app writes to card_payments. Merely adding a child table does not mean both write paths stay synchronized.

An **expand → backfill → cutover → contract** plan needs to specify:
- who is the primary write source at each stage;
- whether writes must be paused or reliable dual-write is needed;
- how continuous replay/backfill is handled;
- when it is safe to switch reads to the new schema;
- when to drop old columns/tables;
- how to roll back deployment without losing data.

Do not use **hibernate.hbm2ddl.auto=create** on data that must be preserved. Manage schemas with controlled migrations and verify with integration tests on the real DB type.

## 20. Choosing inheritance or alternative designs?

### 20.1. Product–DigitalProduct–PhysicalProduct example

You might have:

~~~text
Product
 ├── DigitalProduct(downloadUrl, licenseKeyPolicy)
 └── PhysicalProduct(weight, dimensions)
~~~

If all Products have SKU, name, price and the search system normally displays a unified catalog, entity inheritance may make sense.

But if PhysicalProduct also has inventory, shipping, batches and DigitalProduct has separate licensing and fulfillment, check:
- How many shared fields are there?
- Are shared queries or subtype-specific queries more frequent?
- Do subtypes share the same identity, lifecycle, owner, and retention?
- Is there a shared Product FK from OrderLine?
- Could a Product ever need to switch from digital to physical if the business changes?

If "digital/physical" is a **mutable attribute** rather than a fixed entity type, you can use a single Product entity with a component or association to the appropriate fulfillment info, avoiding the difficulty of having to "change the concrete Java class" of an entity.

### 20.2. AuditRecord–LoginEvent–PaymentEvent example

If the system only needs to read all events chronologically and subtypes have vastly different metadata, SINGLE_TABLE can become extremely wide. A standard log table with **eventType, occurredAt, actorId, payload** is also an option; subtype-specific analytical queries can use specialized tables. There is no single best inheritance default for large event systems.

### 20.3. HR PermanentEmployee/Contractor example

If PermanentEmployee and Contractor share the same employment identity and many common workflows, a hierarchy may fit. But if a person transitions from contractor to permanent while retaining their profile, history, and access rights, changing the Java subtype/row strategy does not execute that transition workflow automatically.

An **Employee** model with **EmploymentContract** or **ContractAssignment** history usually expresses state transitions over time better. Choose class inheritance when it is genuinely a stable classification of essence, not just a temporary business state.

### 20.4. Decision matrix by business question

| Question | If "yes" | Suggestion |
|---|---|---|
| Do the classes only share id/timestamps? | Yes | @MappedSuperclass |
| Are the classes genuinely is-a of the same entity type? | Yes | Consider @Entity inheritance |
| Are polymorphic root queries frequent? | Yes | SINGLE_TABLE or JOINED usually fits better than TABLE_PER_CLASS |
| Do many FKs point to the root type? | Yes | Prefer a strategy with a shared root table |
| Do subtypes have many required subtype-specific fields? | Yes | JOINED or TABLE_PER_CLASS is advantageous for NOT NULL |
| Are concrete subtypes almost independent? | Yes | TABLE_PER_CLASS or independent entities |
| Can a variant change during its lifecycle? | Yes | Consider composition/state instead of subtype |
| Only need to embed a structured value object? | Yes | @Embedded, not inheritance |
| Want to split auxiliary columns without subtypes? | Yes | @SecondaryTable or another model |
| Need a shared ID across all subtypes? | Yes | SINGLE_TABLE/JOINED are more convenient |

## 21. Common pitfalls when working with inheritance mapping

| Symptom | Common cause | Resolution |
|---|---|---|
| Root query throws "not an entity" | Superclass is only @MappedSuperclass | Use an @Entity hierarchy or query concrete entities individually |
| Shared table has very many NULLs | SINGLE_TABLE with subtype-specific fields | Use appropriate CHECKs or consider JOINED |
| Subclass insert fails NOT NULL on another subtype's field | SINGLE_TABLE has unconditional NOT NULL | Change DDL, use conditional CHECKs |
| JOINED query is slow | Joining many subtypes/root, missing indexes | Inspect SQL plan, projections, indexes, consider strategy |
| TABLE_PER_CLASS root query is complex | Must merge concrete tables | Query subtypes when possible or change strategy |
| Cannot resolve discriminator value | Old type data does not match mapping | Migrate discriminator, stabilize @DiscriminatorValue |
| @ManyToOne BaseRecord is invalid | BaseRecord is @MappedSuperclass | Target must be @Entity |
| FK Order.payment_id cannot be created with TABLE_PER_CLASS | No shared root table | Redesign association/schema/strategy |
| Same ID in multiple concrete tables | Independent ID generators in TABLE_PER_CLASS | Use shared ID strategy and migrate collisions |
| Updating "payment kind" does not change Java subtype | Discriminator is not a business setter | Create new entity or use a different state model |
| Lombok equals/toString recursion | Auto-including inherited fields/associations | Implement equality/toString deliberately |
| Duplicate column mapping | Incorrect override/hierarchy metadata | Check access type, @AttributeOverride, and actual tables |
| Final entity class causes lazy proxy issues | Proxy/enhancement limitations | Follow provider/JPA requirements |
| Old data lost after changing annotations | Changing inheritance strategy without migration | Expand/backfill/cutover/contract |
| Unique on subtype still duplicates across hierarchy | TABLE_PER_CLASS is unique per table only | Shared registry/constraint or change strategy |
| N+1 when traversing subtype associations | Unsuitable fetch plan | Join fetch, projections, batching |
| A JOINED root row has no valid subtype | Out-of-ORM SQL wrote bad/incomplete data | Constraints, transactions, write-path controls |
| Query API returns fields unsuitable for subtype | Reading entities directly instead of DTOs | DTO/type-specific projections |
| Actual schema differs from annotations | Migration not applied | Verify DB metadata, scripts, and deployment |
| Using class name directly as DB type | Renaming class changes discriminator | Use stable discriminator codes |

### 21.1. Where do errors appear?

Mapping/metadata errors can appear when bootstrapping EntityManagerFactory. SQL constraint errors can appear when the provider sends statements at flush or at transaction commit, depending on when the DB checks constraints. A service merely calling **persist** does not prove the data was committed successfully.

When diagnosing, start from:
1. JPA root and subclass annotations;
2. entity classes managed by the persistence unit;
3. actual SQL/schema;
4. discriminator and ID generator;
5. transaction/flush timing;
6. query plan and DB constraints.

Do not "fix" by enabling destructive automatic schema generation.

## 22. Practice exercises

### Exercise 1. Distinguish two kinds of inheritance

Given:

~~~java
@MappedSuperclass
abstract class AuditedRecord {
    @Id Long id;
    Instant createdAt;
}

@Entity
class Customer extends AuditedRecord { }

@Entity
class Product extends AuditedRecord { }
~~~

**Questions:**
1. Is there an AuditedRecord table?
2. Is the query **select a from AuditedRecord a** valid as an entity root?
3. Can Java hold a Customer in an AuditedRecord variable?
4. Is @ManyToOne AuditedRecord a valid entity target?

**Hint:** Java allows superclass references; JPA only applies inherited metadata into Customer/Product tables. AuditedRecord is not a managed entity root and does not directly support polymorphic JPQL/associations.

### Exercise 2. Predict the table when using SINGLE_TABLE

Given:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "asset_type")
abstract class Asset {
    @Id Long id;
    String code;
}

@Entity
@DiscriminatorValue("BOOK")
class Book extends Asset {
    String isbn;
}

@Entity
@DiscriminatorValue("DEVICE")
class Device extends Asset {
    String serialNo;
}
~~~

Draw the SQL table containing **id, asset_type, code, isbn, serial_no** and two rows for BOOK/DEVICE. Why can't **isbn NOT NULL** be set unconditionally for all rows? Propose a CHECK constraint based on asset_type.

### Exercise 3. Predict SQL for JOINED

With:

~~~text
Asset(id, code)
  ├── Book(isbn)
  └── Device(serialNo)
~~~

and JOINED, draw the three tables, state PK/FK, and the two INSERTs needed when persisting Book. Explain why root Asset and Book do not become two independent Java entities.

### Exercise 4. Polymorphic query with TABLE_PER_CLASS

You have three concrete subtypes extending Payment:

~~~text
CardPayment
BankTransferPayment
CashPayment
~~~

Explain:
1. Which tables must the query **select p from Payment p** read?
2. Why might the provider have to use UNION?
3. Why can **@ManyToOne Payment** be difficult to enforce with a DB FK?
4. What advantage does a shared sequence have over independent IDENTITY per table?

### Exercise 5. Changing subtype during the lifecycle

A system uses CardPayment and BankTransferPayment subclasses. When a customer changes payment method, a developer wants:

~~~java
payment.setKind(PaymentKind.TRANSFER);
~~~

Show why an enum setter cannot turn a runtime CardPayment class into BankTransferPayment, and distinguish **payment status** from **entity discriminator**. Propose creating a new Payment or designing Payment to contain a PaymentMethod if the method needs to change.

### Exercise 6. Choose the appropriate mapping

Three cases:
- **A:** Customer and Product only share id, createdAt;
- **B:** CardPayment and BankTransferPayment share amount, status, are often aggregated together, and Refund needs a FK to Payment;
- **C:** EventA/EventB are very different, each processed in its own table, rarely queried together.

Choose among @MappedSuperclass, SINGLE_TABLE, JOINED, TABLE_PER_CLASS, or independent entities, explaining via queries, identity, and constraints rather than just lines of Java code.

**Guidance:** A usually fits @MappedSuperclass; B usually fits SINGLE_TABLE/JOINED depending on the number of subtype fields; C should consider TABLE_PER_CLASS or independent entities, without imposing a single choice.

### Exercise 7. Unique constraint across hierarchy

A businessRef must be unique across all Payment subtypes. With SINGLE_TABLE, JOINED, and TABLE_PER_CLASS, where will the unique constraint be placed? Why does a separate unique constraint per concrete table not guarantee no duplicates across the entire hierarchy?

### Exercise 8. Migrating SINGLE_TABLE to JOINED

Current table:

~~~text
payments(id, payment_kind, amount, last_four_digits, bank_reference)
~~~

Write a plan to:
1. Create card_payments and bank_transfer_payments tables;
2. Backfill rows by discriminator;
3. Check for data errors/unknown subtypes;
4. Coordinate write paths while old and new apps run concurrently;
5. Switch the mapping;
6. Drop old columns only after stabilization.

State the risk if you only change **@Inheritance(SINGLE_TABLE)** to **JOINED** without migrating.

### Exercise 9. Compare @Embedded and @Inheritance

A PurchaseOrder has shippingAddress and billingAddress; there is no need to store Address separately or query Address by ID. Is this a **PurchaseOrder extends Address** relationship? Explain why **@Embedded** is a more natural model and how to override column names when embedding Address twice.

### Exercise 10. Entity equality and proxies

A system has CardPayment using a post-persist generated ID and added to a HashSet before persist. A developer writes:

~~~java
@Override
public int hashCode() {
    return Objects.hash(id);
}
~~~

Discuss the risk when the ID changes from null to an actual number after persist. Why can using all subclass fields and associations in equals/hashCode also cause errors? State a strategy for designing stable equality and testing with the JPA proxies in use.

### Exercise 11. Polymorphic queries and TYPE

Write JPQL to:
- Fetch all Payments with amount greater than 100000;
- Fetch only CardPayments;
- Fetch only Payments with concrete type CardPayment using TYPE;
- Select CardPayments with lastFourDigits equal to "1234".

Explain how root queries differ from subtype queries in terms of the number of entity types and SQL strategy.

### Exercise 12. Experiment comparing the three strategies

Create three independent JPA project variants with the same Payment hierarchy, each variant choosing one inheritance strategy. For each variant:

1. Create the appropriate schema via migration.
2. Persist one CardPayment and one BankTransferPayment.
3. Call **flush**, then **clear**, and load Payment by the root class.
4. Query all Payments.
5. Observe SQL INSERT/SELECT.
6. Inspect schema tables, FKs, and constraints.
7. Compare root/subtype queries and measure EXPLAIN once there is sufficient data.

Do not simultaneously declare all three mapping variants in a single persistence unit with duplicate class/entity names; run separate experiments or rename entities/schemas clearly.

## 23. Process for choosing an inheritance model

When encountering multiple Java classes that look alike, determine in order:

1. **Is the domain relationship right?** Is this genuinely is-a, or just has-a/composition or entities that happen to share fields?
2. **Is a root entity needed?** Are there queries across all subtypes, polymorphic repositories, or FKs to the superclass?
3. **If only shared code/mapping is needed:** consider @MappedSuperclass, do not automatically add @Entity.
4. **If an entity hierarchy is needed:** determine the number of subtypes, how much fields differ, and data constraint requirements.
5. **Measure query focus:** are polymorphic root queries frequent or are subtype-specific queries the majority?
6. **Check FKs:** do other entities need to reference any Payment regardless of subtype?
7. **Design IDs:** a single shared namespace or independent tables? Are IDENTITY/sequence/UUID compatible with the strategy?
8. **Design constraints:** NOT NULL for subtypes, UNIQUE on root, discriminator CHECKs, FKs, and cross-row invariants.
9. **Choose the strategy:** SINGLE_TABLE for simple polymorphic access; JOINED for subtype constraints and root FKs; TABLE_PER_CLASS when concrete tables are independent and root queries are rare.
10. **Ensure Java object lifecycle:** constructors, access type, proxies, equals/hashCode, transactions, version, lazy fetch.
11. **Plan migrations:** the actual schema must be compatible with mappings and existing data, not just adding annotations.
12. **Verify with integration tests:** persist, flush/clear, root/subtype queries, FKs, constraints, and SQL plans.

A quick cheat sheet:

~~~text
Java extends
    → relationship between Java types; does not automatically determine tables.

@MappedSuperclass
    → reuses metadata; superclass is not an entity.

@Entity + @Inheritance(SINGLE_TABLE)
    → one table, discriminator, simple polymorphic queries,
      subtype-specific constraints need attention.

@Entity + @Inheritance(JOINED)
    → root table + subtype tables, shared PK,
      queries usually have JOINs, FKs to root are clear.

@Entity + @Inheritance(TABLE_PER_CLASS)
    → one table per concrete entity,
      polymorphic queries usually UNION,
      shared IDs and FKs to root need careful consideration.

@Embedded
    → value object inside owner, not a subclass.

@SecondaryTable
    → one entity spreading columns across multiple tables, not inheritance.
~~~

**Conclusion:** **Java inheritance** solves type relationships and polymorphism in the program, whereas **storage inheritance** is a mapping decision between an entity hierarchy and relational tables. **@MappedSuperclass** only shares mappings; **@Entity/@Inheritance** creates an entity system capable of polymorphic querying. SINGLE_TABLE, JOINED, and TABLE_PER_CLASS offer different trade-offs in table count, constraints, FKs, IDs, SQL, and operational costs. Choosing properly must start from **domain semantics, data access patterns, and database integrity**, and only then optimize Java code convenience.
