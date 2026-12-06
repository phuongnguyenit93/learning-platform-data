# Polymorphic Queries and Scope of Returned Entities

In object-oriented programming, **polymorphism** allows a variable declared with a parent type to hold an object belonging to a subclass. JPA applies the same principle to **entity inheritance**: when querying an entity at a parent level in an inheritance hierarchy, the result can include entities belonging to **all of its mapped subclasses**.

This is very different from merely reading rows stored directly in a table named after the parent entity. A JPQL query such as `select p from Payment p` can return `CardPayment`, `BankTransferPayment`, and entities from other inheritance branches. The result set depends on the **entity type chosen as the query root**, **the inheritance branches managed by JPA**, and **type filter conditions** such as `TYPE` or `TREAT`.

Understanding polymorphic scope helps answer practical questions:

- If `Payment` is an `abstract` class, does querying `Payment` return results?
- Does querying `CardPayment` also fetch `BankTransferPayment`?
- To fetch only one payment type, use `TYPE(p)` or `TREAT`?
- Can `@MappedSuperclass` appear after `FROM` in JPQL?
- How do `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` affect SQL without **changing the semantics of the returned types**?
- Does `TypedQuery<Payment>` guarantee that every actual instance has exact class `Payment`?
- When only aggregates or API data are needed, should an entire entity hierarchy be returned?

This lesson builds a concrete inheritance model, queries using JPQL/Criteria API, analyzes scope boundaries, and then extends to associations, performance, pagination, and common pitfalls.

## 1. Polymorphism in Java and polymorphism in JPA queries

Consider a payment domain model:

```text
                      Payment
                    (abstract entity)
                     /           \
                    /             \
            CardPayment       BankTransferPayment
              (entity)              (entity)
```

In Java:

```java
Payment first = new CardPayment(/* ... */);
Payment second = new BankTransferPayment(/* ... */);
```

Variables `first` and `second` both have declared type `Payment`, while the actual objects belong to two different subclasses. If an overridden polymorphic method is called, Java selects behavior according to the corresponding object.

In JPA, when `Payment` is annotated with `@Entity` and both subclasses are mapped as entities, **a query starting from `Payment` includes the entire hierarchy by default**:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p",
        Payment.class
    )
    .getResultList();
```

The results can contain instances of `CardPayment` and `BankTransferPayment`. There is no need to write `UNION` in JPQL or run two separate queries just to express a polymorphic result set.

### Polymorphism does not mean "every entity in the application"

`FROM Payment p` selects **entity `Payment` and its mapped subtypes within its hierarchy**. It does not automatically fetch `Customer`, `Invoice`, or every entity implementing some Java interface that **does not belong to the corresponding entity hierarchy**.

A polymorphic query always has an explicit **type scope**. This scope can be broadened by picking a higher parent entity or narrowed by picking a child entity or adding a type condition.

## 2. Example model: `Payment`, `CardPayment`, `BankTransferPayment`

We use the `jakarta.persistence` namespace and a hierarchy with the `SINGLE_TABLE` strategy as our initial example. The JPQL queries below fundamentally retain equivalent polymorphic semantics when switched to `JOINED` or `TABLE_PER_CLASS`; the major difference lies in how the provider generates SQL.

### 2.1. Abstract root entity

```java
package example.billing.domain;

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
import java.math.BigDecimal;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 30
)
public abstract class Payment {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    @Column(name = "amount", nullable = false, precision = 18, scale = 2)
    private BigDecimal amount;

    protected Payment() {
        // Used by the JPA provider when instantiating entities from data rows.
    }

    protected Payment(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
        this.amount = amount;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public abstract String describeChannel();
}
```

Key points:

1. `Payment` has `@Entity`, so it is **an entity type queryable with JPQL**, even though the Java class is `abstract`.
2. `@Inheritance` declares the hierarchy's storage strategy; here it is one table for the entire hierarchy.
3. `@DiscriminatorColumn` specifies the column helping the provider distinguish the concrete type of each row in `SINGLE_TABLE`.
4. `id` and `amount` are shared persistent attributes across subclasses.
5. Since `Payment` is `abstract`, the application cannot instantiate a pure `Payment` instance with `new Payment(...)`, yet it can still **query entity `Payment`** to receive subclasses.

### 2.2. Card payment subclass

```java
package example.billing.domain;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    @Column(name = "card_last_four", length = 4)
    private String lastFourDigits;

    protected CardPayment() {
    }

    public CardPayment(BigDecimal amount, String lastFourDigits) {
        super(amount);
        if (lastFourDigits == null || lastFourDigits.length() != 4) {
            throw new IllegalArgumentException("Four digits required");
        }
        this.lastFourDigits = lastFourDigits;
    }

    public String getLastFourDigits() {
        return lastFourDigits;
    }

    @Override
    public String describeChannel() {
        return "Card ending " + lastFourDigits;
    }
}
```

`CardPayment` **inherits** ID and amount from `Payment`, while adding `lastFourDigits`.

### 2.3. Bank transfer subclass

```java
package example.billing.domain;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("BANK_TRANSFER")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", length = 100)
    private String bankReference;

    protected BankTransferPayment() {
    }

    public BankTransferPayment(BigDecimal amount, String bankReference) {
        super(amount);
        if (bankReference == null || bankReference.isBlank()) {
            throw new IllegalArgumentException("Bank reference required");
        }
        this.bankReference = bankReference;
    }

    public String getBankReference() {
        return bankReference;
    }

    @Override
    public String describeChannel() {
        return "Transfer " + bankReference;
    }
}
```

### 2.4. Data shape with `SINGLE_TABLE`

An illustrative table:

```text
payments
+----+---------------+----------+----------------+----------------+
| id | payment_kind  | amount   | card_last_four | bank_reference |
+----+---------------+----------+----------------+----------------+
| 10 | CARD          | 150.00   | 4242           | NULL           |
| 11 | BANK_TRANSFER | 450.00   | NULL           | TXN-001        |
| 12 | CARD          | 200.00   | 1888           | NULL           |
+----+---------------+----------+----------------+----------------+
```

Each row is a concrete entity. The `payment_kind` column provides type-discrimination info. Columns used by only one subclass can be null on rows belonging to other subclasses. Therefore, with `SINGLE_TABLE`, you should not declare `NOT NULL` in the database for a column belonging only to one subclass that all other subtypes need to leave null, unless appropriate discriminator-conditional constraints exist.

## 3. Default polymorphic queries start from the parent entity

JPQL:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p order by p.id",
        Payment.class
    )
    .getResultList();
```

If the database has three rows as in the example, the logical result is:

```text
payments[0] -> CardPayment        (id = 10)
payments[1] -> BankTransferPayment (id = 11)
payments[2] -> CardPayment        (id = 12)
```

Within a persistence context, JPA constructs an instance of the **matching entity class** for each row. Even though the result variable has declared type `Payment`, the actual object can belong to the corresponding subclass.

```java
for (Payment p : payments) {
    System.out.println(
        p.getId() + " / " + p.describeChannel()
    );
}
```

The `describeChannel()` method is invoked via Java polymorphism. `CardPayment` and `BankTransferPayment` implement different behaviors without the loop needing to cast just to invoke shared behavior.

### 3.1. An abstract entity can serve as a query root

A frequent question: "If `Payment` is abstract, which table holds the queried `Payment`s?"

What JPA needs is not the ability to call `new Payment()`, but for `Payment` to be an **entity type** in the persistence unit. Hence:

```java
@Entity
public abstract class Payment {
    // ...
}
```

is still a valid JPQL root:

```sql
-- Illustrates meaning; this is not JPQL.
SELECT ... FROM payments WHERE ...;
```

In `SINGLE_TABLE`, the provider reads from the shared table and uses the discriminator to instantiate subclasses. With `JOINED` and `TABLE_PER_CLASS`, the actual SQL can be more complex.

**Because `Payment` is abstract, results will not contain a direct instance of `Payment`.** If Payment were a mapped concrete class, root queries could also include direct Payment entities alongside subclasses.

### 3.2. Querying shared attributes on the parent

```java
List<Payment> expensive = em.createQuery(
        "select p from Payment p " +
        "where p.amount >= :minimum " +
        "order by p.amount desc, p.id asc",
        Payment.class
    )
    .setParameter("minimum", new BigDecimal("200.00"))
    .getResultList();
```

Since `amount` is a persistent attribute declared on `Payment`, every subtype can be used in the condition. The query returns payment types satisfying the amount, not just one subclass.

### 3.3. `COUNT` on the parent entity is also polymorphic

```java
Long count = em.createQuery(
        "select count(p) from Payment p",
        Long.class
    )
    .getSingleResult();
```

`count` counts entities within the query scope of `Payment`, meaning it includes mapped child branches not excluded by conditions. No need to manually sum counts of each subclass.

If there are filters for tenant, soft delete, access permissions, or extra conditions at the application/provider level, the result set can be narrowed. The polymorphic model determines **which types can participate**, while query conditions and runtime configuration determine **which rows actually match**.

## 4. Querying from a subclass: scope is automatically narrower

When JPQL starts from `CardPayment`:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.lastFourDigits = :lastFour " +
        "order by c.id",
        CardPayment.class
    )
    .setParameter("lastFour", "4242")
    .getResultList();
```

The query considers only **`CardPayment` and its entity subtypes**, if there is a deeper hierarchy. It **does not** return `BankTransferPayment` because that subclass is a sibling branch, not inheriting from `CardPayment`.

Choosing the query root is the natural way to scope a hierarchy:

| JPQL root | Entities that can appear in results |
|---|---|
| `FROM Payment p` | `Payment` if concrete, `CardPayment`, `BankTransferPayment`, and all entity subtypes underneath |
| `FROM CardPayment c` | `CardPayment` and entity subclasses of `CardPayment` |
| `FROM BankTransferPayment b` | `BankTransferPayment` and its entity subclasses |
| `FROM Invoice i` | `Invoice` and entity subtypes of `Invoice`; does not include Payment automatically |

If the application adds `MobileWalletPayment extends Payment` in the future and registers that entity in the persistence unit, **`FROM Payment` queries can start returning this new type without modifying JPQL**. This is a benefit of polymorphism, and also something to account for if service/DTO layers assume the system only has two subtypes.

### 4.1. Subclass queries can still use superclass attributes

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.amount > :minAmount " +
        "and c.lastFourDigits = :lastFour",
        CardPayment.class
    )
    .setParameter("minAmount", new BigDecimal("100.00"))
    .setParameter("lastFour", "4242")
    .getResultList();
```

`c.amount` resides on `Payment`, while `c.lastFourDigits` resides on `CardPayment`. Because the JPQL root is CardPayment, both attributes are valid in path expressions.

### 4.2. Parent queries cannot automatically see child-only attributes

The following is not portable valid syntax:

```java
// Invalid: alias p has entity type Payment, which lacks the lastFourDigits attribute.
String jpql = "select p from Payment p " +
              "where p.lastFourDigits = :lastFour";
```

Even though `Payment` results can contain `CardPayment`, **the declared type of the path expression is still `Payment`**. If you need conditions on fields appearing only in a subtype, use:

- Root `FROM CardPayment` when only card payments matter.
- `TYPE(p)` to filter specific types.
- `TREAT(p AS CardPayment)` to navigate subtype-specific attributes in a query rooted at the parent.

## 5. `TYPE`: filtering exact entity type

JPQL has the `TYPE` operator to check the **runtime entity type** of a selected entity or entity path.

Example fetching only `CardPayment` from a Payment-rooted query:

```java
List<Payment> cards = em.createQuery(
        "select p from Payment p " +
        "where TYPE(p) = CardPayment",
        Payment.class
    )
    .getResultList();
```

Here:

- `TYPE(p)` denotes the entity type of the actual object.
- `CardPayment` is an **entity type literal** in JPQL, not the `"CARD"` discriminator string.
- `select p` still has declared type `Payment`.
- Condition `TYPE(p) = CardPayment` keeps entities whose exact type is `CardPayment`.

### 5.1. Filtering multiple entity types

```java
List<Payment> selected = em.createQuery(
        "select p from Payment p " +
        "where TYPE(p) IN (CardPayment, BankTransferPayment) " +
        "order by p.id",
        Payment.class
    )
    .getResultList();
```

This is useful when a hierarchy has many subtypes, yet a screen only handles a specific subset of types.

### 5.2. Exact type and an entire subtype branch are not the same

Suppose later there is:

```text
Payment
  ├─ CardPayment
  |    └─ VirtualCardPayment
  └─ BankTransferPayment
```

Suppose `VirtualCardPayment` is also annotated with `@Entity`. Then:

- `FROM CardPayment c` is a **polymorphic query**: results can include `CardPayment` and `VirtualCardPayment`.
- `TYPE(p) = CardPayment` is an **exact entity type** condition: it does not automatically include `VirtualCardPayment`.
- `TYPE(p) IN (CardPayment, VirtualCardPayment)` includes both listed types.
- `TREAT(p AS CardPayment)` navigates according to the CardPayment class and can apply to instances belonging to subtypes of CardPayment.

If the requirement is "all card payments, including future card variants", choose root `CardPayment` or an **inheritance branch**-based mechanism rather than hardcoding a single exact `TYPE` condition.

### 5.3. Do not compare `TYPE` against a discriminator value as a string

For example, the `payments` table has `payment_kind = 'CARD'`, but in JPQL:

```java
// Do not use a discriminator string instead of an entity type literal:
String wrong = "select p from Payment p where TYPE(p) = 'CARD'";

// Correct: TYPE compares with an entity type.
String correct = "select p from Payment p where TYPE(p) = CardPayment";
```

`@DiscriminatorValue("CARD")` is metadata representing the type in the database, whereas `CardPayment` in `TYPE` is the JPQL entity type name.

Some providers have extended syntax to query discriminators directly, but you should not rely on it when wanting portable JPA code.

### 5.4. Filtering the exact type of a base entity

If `Payment` is a concrete class allowed to be persisted directly:

```java
List<Payment> baseOnly = em.createQuery(
        "select p from Payment p " +
        "where TYPE(p) = Payment",
        Payment.class
    )
    .getResultList();
```

Results contain only instances actually of entity type `Payment`, excluding CardPayment. In the model above where `Payment` is `abstract`, there are no direct Payment instances, so this condition returns no rows.

## 6. `TREAT`: navigating subtype attributes

`TYPE` tells which entity type an object belongs to. `TREAT` solves a different problem: **downcasting an entity path expression to a subtype** in order to access attributes the superclass does not declare.

For example, wanting to query from `Payment` while filtering by the last four digits of a card:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p " +
        "where TREAT(p AS CardPayment).lastFourDigits = :lastFour " +
        "order by p.id",
        Payment.class
    )
    .setParameter("lastFour", "4242")
    .getResultList();
```

Meaning:

1. `FROM Payment p` sets the starting scope to the Payment hierarchy.
2. `TREAT(p AS CardPayment)` allows using attributes defined on CardPayment.
3. Instances not belonging to the CardPayment branch lack a matching `lastFourDigits`, so they do not satisfy the comparison in this `WHERE`.
4. The selected result is still `p`, so the query's return type is `Payment`.

### 6.1. When to use `TREAT` instead of a subclass root?

If the query only processes card payments, the shorter form is usually:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.lastFourDigits = :lastFour",
        CardPayment.class
    )
    .setParameter("lastFour", "4242")
    .getResultList();
```

`TREAT` is useful when:

- The query already starts from the parent entity and still needs shared attributes.
- There is an association declared with the superclass type, yet you want to inspect subtype-specific attributes.
- Using complex JPQL/Criteria with multiple inheritance branches, conditions, or joins.
- You want to keep the result type as the superclass so callers are not coupled to one specific subtype.

### 6.2. `TREAT` does not change an object into a new class

`TREAT` **does not create a new CardPayment instance**, nor does it convert a BankTransferPayment into a CardPayment. It is a type navigation/check within the query context.

In Java:

```java
Payment payment = em.find(Payment.class, id);

if (payment instanceof CardPayment) {
    CardPayment card = (CardPayment) payment;
    System.out.println(card.getLastFourDigits());
}
```

This is a Java type check after the entity has been loaded. In JPQL, `TREAT` allows **filtering in the database before data is returned**; this is usually better than loading all Payments and using `instanceof` to discard elements in Java.

## 7. Result type scope: `TypedQuery<T>` does not mean exact class `T`

Two concepts must be distinguished:

1. **Declared type of the result**: the generic type that Java and the JPA API use to check method calls.
2. **Runtime entity type**: the concrete subclass created by the provider according to the mapping.

Example:

```java
TypedQuery<Payment> query = em.createQuery(
    "select p from Payment p",
    Payment.class
);

List<Payment> result = query.getResultList();

for (Payment p : result) {
    if (p instanceof CardPayment) {
        // An object belonging to CardPayment.
    } else if (p instanceof BankTransferPayment) {
        // An object belonging to BankTransferPayment.
    }
}
```

`TypedQuery<Payment>` guarantees result elements conform to the Java type `Payment`; it does not require `p.getClass() == Payment.class`. A subclass is a valid `Payment` in Java.

### 7.1. Do not cast the whole list

Do not do:

```java
List<Payment> payments = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();

// Wrong assumption: cannot treat every element as CardPayment.
for (Payment p : payments) {
    CardPayment card = (CardPayment) p;
    // Can throw ClassCastException for BankTransferPayment.
}
```

If only CardPayment is needed, use `FROM CardPayment` or filter the subtype in the query. If multiple types must be processed, design a shared overridden business method or an appropriate visitor/handler instead of unchecked casts.

### 7.2. Proxies and runtime classes

For lazy entity associations, some providers use proxies or bytecode enhancement. Therefore, `entity.getClass()` is sometimes not the most reliable way to infer the entity type across all provider scenarios.

To filter in the database with JPA, use `TYPE`/`TREAT`. In Java, `instanceof` can work for already loaded entities, yet if you need to accurately determine the persistent class across proxies, use the corresponding metadata/provider API and understand the proxy lifecycle.

Do not view `TYPE(p)` in JPQL as simply calling `getClass()` on loaded objects; the provider can perform the check directly in SQL based on inheritance metadata.

## 8. `@MappedSuperclass` is not a polymorphic query root

A very common misconception is thinking any Java superclass of entities can be used in `FROM`.

Example:

```java
import jakarta.persistence.Column;
import jakarta.persistence.MappedSuperclass;
import java.time.Instant;

@MappedSuperclass
public abstract class AuditableRecord {
    @Column(name = "created_at", nullable = false)
    protected Instant createdAt;

    public Instant getCreatedAt() {
        return createdAt;
    }
}
```

Two entities extend this class:

```java
@Entity
public class Invoice extends AuditableRecord {
    @Id
    private Long id;

    protected Invoice() {}
}

@Entity
public class Shipment extends AuditableRecord {
    @Id
    private Long id;

    protected Shipment() {}
}
```

`@MappedSuperclass` **contributes attribute mappings** to child entities, yet `AuditableRecord` itself has no entity identity or independent entity type in the persistence unit.

Therefore:

```java
// Invalid in standard JPQL: AuditableRecord is not an entity.
String invalid = "select a from AuditableRecord a";
```

Valid queries:

```java
List<Invoice> invoices = em.createQuery(
        "select i from Invoice i " +
        "where i.createdAt >= :from",
        Invoice.class
    )
    .setParameter("from", fromInstant)
    .getResultList();

List<Shipment> shipments = em.createQuery(
        "select s from Shipment s",
        Shipment.class
    )
    .getResultList();
```

`Invoice` and `Shipment` **do not become an entity hierarchy with a shared query root** just because both extend the same `@MappedSuperclass`.

### Comparison table

| Superclass kind | Has entity identity? | Usable as JPQL root? | Does root query include child entities? |
|---|---|---|---|
| `@Entity abstract Payment` | Is an entity type; concrete instances have identity | **Yes** | **Yes**, polymorphic by default |
| `@Entity concrete Payment` | Yes | **Yes** | **Yes**, includes base and subtypes |
| `@MappedSuperclass AuditableRecord` | Not an entity type | **No** | No polymorphic query root |
| Java parent class not mapped as a JPA entity | Not an entity type | **No** | No |
| Java interface implemented by entities | Does not automatically become an entity type | **No** as standard query root | No default JPQL entity scope |

**Core point:** JPA polymorphism is based on the **entity inheritance hierarchy in metadata**, not merely Java `extends` or `implements` relationships.

## 9. `@Entity(name = "...")` and entity names in JPQL

If declared:

```java
@Entity(name = "BillingPayment")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    // ...
}
```

Within that persistence unit, the **entity name** is specified as `BillingPayment`. The JPQL root must use the entity name:

```java
String jpql = "select p from BillingPayment p";
```

Do not assume `FROM Payment` is still a valid name after changing `@Entity(name)`. `@Table(name)` sets the SQL table name, whereas `@Entity(name)` sets the entity name used in JPQL. The two names have different jobs:

| Annotation/identifier | Scope |
|---|---|
| Java class `Payment` | Object type in the application |
| `@Entity(name = "BillingPayment")` | Entity name in JPQL |
| `@Table(name = "payments")` | Relational table name |
| `@DiscriminatorValue("CARD")` | Type discrimination value in the table, not a JPQL entity name |

The remaining examples use the default entity name equal to the simple class name, so they continue writing `FROM Payment`, `FROM CardPayment`.

### A class marked `@Entity` yet not belonging to the persistence unit?

Query scope also depends on persistence unit metadata. Entities must be discovered/registered by the provider according to application/container configuration. If a subclass is not declared/scanned into the persistence unit, you cannot treat it as an entity subtype that JPQL is guaranteed to read. When adding new modules/entities, check class registration, table migrations, and deployment version synchronization.

## 10. Inheritance strategies change SQL, without changing polymorphic semantics

JPA has three prominent inheritance strategies:

- `InheritanceType.SINGLE_TABLE`
- `InheritanceType.JOINED`
- `InheritanceType.TABLE_PER_CLASS`

The exact same query:

```java
List<Payment> all = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
```

conceptually remains **querying entity Payment and its subclasses**. However, how the provider retrieves data from the database differs.

### 10.1. `SINGLE_TABLE`

All entities in the hierarchy are stored in one table, distinguishing types via a discriminator.

```text
payments
  id
  payment_kind
  amount
  card_last_four
  bank_reference
```

A root query on `Payment` can read the `payments` table and build subclasses based on `payment_kind`. Subtype queries can add a discriminator predicate.

**Common strengths:**

- Polymorphic queries can be simpler, avoiding JOINing multiple child tables.
- A single shared table can be convenient for queries on superclass attributes.

**Trade-offs:**

- Wide table if many subclasses have many subtype-specific fields.
- Subtype-only columns must usually be nullable for rows of other types.
- Integrity constraints specific to each subtype can be hard to express with shared `NOT NULL`, requiring check constraints or appropriate validation.

### 10.2. `JOINED`

The superclass has its own table holding shared attributes; subclasses have their own tables holding subtype-specific attributes, usually joined by primary key.

```text
payments
  id (PK)
  amount
  [discriminator if used by mapping]

card_payments
  id (PK, FK -> payments.id)
  card_last_four

bank_transfer_payments
  id (PK, FK -> payments.id)
  bank_reference
```

`FROM Payment` queries may have to JOIN subtype tables or use supplemental reads to determine and construct subtypes. `FROM CardPayment` queries may need to join `payments` with `card_payments`.

**Common strengths:**

- Separates subtype-specific columns; avoids many null columns in a shared table.
- Schema reflects inheritance clearly across tables.

**Trade-offs:**

- Polymorphic queries may have to touch multiple tables.
- Complex queries with many subtypes and associations can incur extra JOINs or SQL.
- Adding a subclass creates another table and can alter query plans.

### 10.3. `TABLE_PER_CLASS`

Each concrete entity class has its own table, usually containing inherited attributes too. If the root is abstract, there may be no table storing root rows.

```text
card_payments
  id
  amount
  card_last_four

bank_transfer_payments
  id
  amount
  bank_reference
```

Querying `FROM Payment` must combine rows that can belong to concrete subtype tables. Many providers implement this via SQL **`UNION` / `UNION ALL`** or suitable query-combination techniques.

**Potential strengths:**

- Per-subtype tables are more independent, with no nullable columns from other subtypes.
- Querying a single concrete subtype can touch fewer tables, depending on mapping.

**Trade-offs:**

- Polymorphic queries may require UNION across multiple tables and become expensive when hierarchies grow large.
- Primary key generation must guarantee consistent identity across the entire hierarchy; independent local ID generators easily lead to collisions/issues.
- Modifying shared attributes can impact schemas across multiple tables.
- Specific compatibility and optimizations depend on the provider/database.

### 10.4. Comparison table of query impacts

| Criterion | `SINGLE_TABLE` | `JOINED` | `TABLE_PER_CLASS` |
|---|---|---|---|
| Storage structure | One shared table | Root table + subtype tables | One table per concrete entity |
| Subtype identification | Usually uses discriminator | Based on discriminator/join/metadata | From the corresponding concrete table |
| Is JPQL `FROM Payment` polymorphic? | Yes | Yes | Yes |
| Likely SQL | One table + type predicate | Join multiple tables | Union or multiple branches |
| Subtype-only query | Usually filters discriminator | Joins root/subtype | Usually reads subtype table |
| Notable concern | Wide table, null subtype columns | Many joins | UNION and hierarchy-wide key management |

**No strategy "turns off" JPQL polymorphism just because it stores data in separate tables.** If business requirements want only a concrete subtype, choose the query root or set an appropriate type filter; do not rely on the table strategy.

## 11. Polymorphic queries through associations declared with the superclass

Polymorphism does not appear only in `FROM Payment`. Another entity can hold an association typed as `Payment`:

```java
package example.billing.domain;

import jakarta.persistence.Entity;
import jakarta.persistence.FetchType;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.JoinColumn;
import jakarta.persistence.OneToOne;

@Entity
public class Invoice {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    @OneToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "payment_id")
    private Payment payment;

    protected Invoice() {}

    public Payment getPayment() {
        return payment;
    }
}
```

`Invoice.payment` has Java declared type `Payment`, yet the referenced row can be CardPayment or BankTransferPayment. When the provider loads this association, the actual object is built according to the target row's entity type.

Query:

```java
List<Invoice> invoices = em.createQuery(
        "select i from Invoice i " +
        "join i.payment p " +
        "where p.amount >= :minimum",
        Invoice.class
    )
    .setParameter("minimum", new BigDecimal("100.00"))
    .getResultList();
```

`p` here has declared entity type `Payment`. The provider can join/filter on the Payment hierarchy; it does not force every invoice to use only card payments.

### 11.1. Filtering by the association's subtype

```java
List<Invoice> cardInvoices = em.createQuery(
        "select i from Invoice i " +
        "join i.payment p " +
        "where TYPE(p) = CardPayment",
        Invoice.class
    )
    .getResultList();
```

The result is Invoices whose payment belongs to exact entity type CardPayment. `select i` still returns **Invoice**, not CardPayment.

If you need to filter by an attribute specific to card payments:

```java
List<Invoice> invoices = em.createQuery(
        "select i from Invoice i " +
        "where TREAT(i.payment AS CardPayment).lastFourDigits = :lastFour",
        Invoice.class
    )
    .setParameter("lastFour", "4242")
    .getResultList();
```

Here `TREAT` operates on a **single-valued association path** of type Payment. The provider generates SQL appropriate for the active inheritance strategy.

### 11.2. Association declaration and runtime object

| Part | Type/value |
|---|---|
| `Invoice.payment` | Declared as `Payment` |
| Referenced row | Can belong to `CardPayment` or `BankTransferPayment` |
| `i.getPayment()` | Returns a `Payment` by declared type |
| Loaded entity | Is the matching concrete subtype |
| `TYPE(p)` | Allows filtering by the association's entity type |
| `TREAT(i.payment AS CardPayment)` | Allows navigating subtype attributes |

This allows a relationship to expand to new payment methods without changing the field type in `Invoice`.

## 12. Criteria API: same polymorphic query scope as JPQL

The Criteria API builds typed queries in Java instead of concatenating JPQL strings. Polymorphic semantics remain tied to the **root entity class**.

### 12.1. Selecting the superclass root

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Payment> cq = cb.createQuery(Payment.class);
Root<Payment> p = cq.from(Payment.class);

cq.select(p);

List<Payment> payments = em.createQuery(cq).getResultList();
```

`cq.from(Payment.class)` has scope equivalent to `FROM Payment p`: considering Payment and its entity subtypes.

### 12.2. Fetching only one entity type using `type()`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Payment> cq = cb.createQuery(Payment.class);
Root<Payment> p = cq.from(Payment.class);

cq.select(p)
  .where(cb.equal(p.type(), CardPayment.class));

List<Payment> cards = em.createQuery(cq).getResultList();
```

`p.type()` is the Criteria expression representing entity type; it corresponds to `TYPE(p)` in JPQL. The condition uses `CardPayment.class` to select the exact entity type.

### 12.3. `CriteriaBuilder.treat` to use child attributes

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Payment> cq = cb.createQuery(Payment.class);
Root<Payment> p = cq.from(Payment.class);

Root<CardPayment> card = cb.treat(p, CardPayment.class);

cq.select(p)
  .where(cb.equal(card.get("lastFourDigits"), "4242"));

List<Payment> results = em.createQuery(cq).getResultList();
```

`cb.treat(p, CardPayment.class)` allows navigating the `lastFourDigits` attribute of subtype CardPayment. In projects using the static metamodel, string field names can be replaced with typed paths to reduce typos in attribute names.

### 12.4. Subclass root

If only CardPayment is needed, select it directly:

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<CardPayment> cq =
    cb.createQuery(CardPayment.class);
Root<CardPayment> card = cq.from(CardPayment.class);

cq.select(card)
  .where(cb.equal(card.get("lastFourDigits"), "4242"));

List<CardPayment> results = em.createQuery(cq).getResultList();
```

This expresses the narrowest scope directly through the root type and result type.

## 13. Entity queries vs. DTO/scalar projections in return types

When writing:

```java
List<Payment> payments = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
```

The results are **managed entities** in the persistence context (when the query executes within an active context), with JPA identity and lifecycle/behavior.

When writing:

```java
List<Long> ids = em.createQuery(
    "select p.id from Payment p",
    Long.class
).getResultList();
```

The results are **scalar Longs**, not Payment entities. The query still uses polymorphic scope from `Payment` to find rows, yet `SELECT` only fetches IDs.

### 13.1. DTO projection for reporting

A DTO:

```java
package example.billing.api;

import java.math.BigDecimal;

public record PaymentSummary(Long id, BigDecimal amount) {}
```

JPQL:

```java
List<PaymentSummary> summaries = em.createQuery(
        "select new example.billing.api.PaymentSummary(" +
        "p.id, p.amount) " +
        "from Payment p " +
        "order by p.id",
        PaymentSummary.class
    )
    .getResultList();
```

The `FROM Payment` query still considers all subtypes, yet `select new ...` creates **`PaymentSummary` DTOs**, not CardPayment or BankTransferPayment objects. DTOs are not tracked by JPA dirty checking; mutating a DTO does not update the database.

### 13.2. Do not cast a DTO to a child entity

`PaymentSummary` lacks `@Entity` and does not belong to the Payment hierarchy. Even if the DTO's data comes from a CardPayment row, it remains an independent Java object. If the API needs classification info, add a field or build a specific projection as required, rather than returning raw entities and casting in outer layers.

### 13.3. Specific subtype queries vs. DTOs differ

| Requirement | Suitable query | Result type |
|---|---|---|
| Shared business logic across all Payments | `SELECT p FROM Payment p` | `Payment`, objects can be subtypes |
| Process only CardPayment | `SELECT c FROM CardPayment c` | `CardPayment` and its subtypes |
| Report amounts of all Payment types | `SELECT NEW ... FROM Payment p` | DTO |
| Fetch only keys of all Payments | `SELECT p.id FROM Payment p` | `Long` |
| Count all Payments | `SELECT COUNT(p) FROM Payment p` | `Long` |
| Fetch invoices with card payments | `SELECT i ... JOIN i.payment p WHERE TYPE(p)=CardPayment` | `Invoice` |

## 14. Paginating and sorting polymorphic results

A polymorphic query can return hundreds of thousands of entities across multiple subtypes. You should not load everything just to display one page.

```java
List<Payment> page = em.createQuery(
        "select p from Payment p " +
        "order by p.id",
        Payment.class
    )
    .setFirstResult(100)
    .setMaxResults(50)
    .getResultList();
```

In this example, the page contains **at most 50 Payments**, regardless of subtype. One page can mix CardPayments and BankTransferPayments. JPA does not automatically paginate each subtype separately.

### 14.1. Ordering must be deterministic

A `FROM Payment` query without `ORDER BY` does not guarantee row order. If using offset pagination, you need a stable order and preferably a unique tie-breaker:

```java
List<Payment> page = em.createQuery(
        "select p from Payment p " +
        "where p.amount >= :minimum " +
        "order by p.amount desc, p.id asc",
        Payment.class
    )
    .setParameter("minimum", new BigDecimal("100.00"))
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

If subtypes are stored in separate tables under `TABLE_PER_CLASS`, ensure the ID strategy and ordering truly distinguish entities across the entire hierarchy under provider semantics.

### 14.2. Deep offsets and changing data

`setFirstResult(100000)` limits the number of Java entities returned, yet the database may still have to scan/sort many rows to reach the offset. With `TABLE_PER_CLASS` queries generating `UNION`, multi-table overhead can be even more significant.

When scanning many Payments in ascending ID order, keyset pagination can be used if IDs have a suitable hierarchy-wide ordering:

```java
List<Payment> next = em.createQuery(
        "select p from Payment p " +
        "where p.id > :lastSeenId " +
        "order by p.id",
        Payment.class
    )
    .setParameter("lastSeenId", lastSeenId)
    .setMaxResults(100)
    .getResultList();
```

`lastSeenId` is the last ID of the previous page. This assumes IDs compare in a suitable order and are unique across the query scope. If sorting by multiple attributes, the cursor must reflect all sort attributes and tie-breakers.

### 14.3. Pagination does not create an immutable snapshot

Between two requests, new records may be inserted or states updated. Whether using offset or keyset, data can shift between loads. If reporting requires a point-in-time consistent snapshot, choose appropriate transaction isolation/snapshots or a reporting strategy rather than assuming JPA pagination provides that consistency on its own.

## 15. Polymorphic queries, fetching, and N+1 risk

Subtype results can have their own associations:

```text
CardPayment
  -> cardIssuer (association)

BankTransferPayment
  -> receivingBank (association)
```

If querying `FROM Payment` and looping to access each subtype's associations, the provider may issue extra queries to load lazy associations. N+1 is not solved simply by inheritance mapping.

Example:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p order by p.id",
        Payment.class
    )
    .getResultList();

for (Payment p : payments) {
    System.out.println(p.describeChannel());
    // If the subtype implementation accesses a lazy association,
    // extra SQL may be triggered.
}
```

In the initial entity example `describeChannel()` only reads basic fields, so N+1 does not necessarily occur. Yet as business methods expand to read related entities, query behavior can change.

### 15.1. Fetch joining shared relationships

If `Payment` has a shared association such as `merchant`:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p " +
        "join fetch p.merchant " +
        "order by p.id",
        Payment.class
    )
    .getResultList();
```

This snippet assumes `Payment` has a mapped `merchant` association field. `JOIN FETCH` loads the association together with the query per JPA semantics; use `LEFT JOIN FETCH` if a Payment might lack a merchant and you still want to keep those Payments.

Subtype-specific associations require corresponding fetch/query strategies, possibly using entity graphs/subgraphs or subtype-specific queries. Do not assume fetch joining a superclass association loads every association of every subtype.

### 15.2. Do not overuse collection fetch joins with pagination

If a Payment has a large collection, `JOIN FETCH p.events` alongside `setMaxResults` can multiply SQL rows or force the provider to paginate in memory. With inheritance and multiple subtypes, results become even harder to control.

Common solutions:

1. Paginate Payment by shared attributes.
2. Load only needed associations for the selected Payments.
3. Use DTO projections or queries tailored to the screen.
4. Observe SQL, row counts, and memory rather than just counting JPQL statements.

## 16. SQL discriminators are not an API to change entity types

In `SINGLE_TABLE`, a row with `payment_kind = 'CARD'` can be materialized by the provider as `CardPayment`. However, the application should not manually alter `payment_kind` from `CARD` to `BANK_TRANSFER` via SQL and expect a managed CardPayment entity already in the persistence context to turn into BankTransferPayment.

**Entity type is part of an object's runtime identity and mapping.** Changing the subtype of an already persisted entity is not a normal attribute update guaranteed by JPA.

If the domain needs to change the payment method from card to bank transfer, standard design approaches include:

- Creating another payment entity of the right subtype.
- Updating referencing associations if the model allows.
- Canceling/recording history on the old transaction per business rules.
- Executing changes within appropriate transactions and database constraints.

Do not treat "changing the discriminator" as a dynamic polymorphism mechanism to swap the class of a managed object.

### 16.1. Do not treat the discriminator as a business attribute

The discriminator primarily helps the provider distinguish mapping types. If the application needs a payment status like `PENDING`, `CONFIRMED`, or `FAILED`, that is usually **a separate business attribute**, not a discriminator.

For example, both `CardPayment` and `BankTransferPayment` can be in `PENDING` status. Entity type and processing status are two orthogonal dimensions of information.

## 17. Query scope when the hierarchy has multiple levels

Suppose the model is extended:

```text
                 Payment (abstract entity)
                    /           \
                   /             \
          CardPayment         BankTransferPayment
             /                     \
       VirtualCardPayment       InternationalTransferPayment
```

Assume every class in the diagram is properly marked `@Entity` (except Payment is abstract).

| Query | Which types are included? |
|---|---|
| `FROM Payment p` | All mapped subtypes in both branches |
| `FROM CardPayment c` | CardPayment and VirtualCardPayment |
| `FROM BankTransferPayment b` | BankTransferPayment and InternationalTransferPayment |
| `FROM VirtualCardPayment v` | VirtualCardPayment and its subtypes if any |
| `FROM Payment p WHERE TYPE(p) = CardPayment` | Exact CardPayment only |
| `FROM Payment p WHERE TYPE(p) IN (CardPayment, VirtualCardPayment)` | The two listed entity types |
| `FROM Payment p WHERE TREAT(p AS CardPayment).lastFourDigits = :digits` | Instances in the CardPayment branch matching the attribute |

This example demonstrates:

- **Root class** selects the entire inheritance branch.
- **`TYPE`** selects exact entity types.
- **`TREAT`** enables operations on subtype paths and instances belonging to corresponding subtypes.
- **`SELECT`** decides the returned object/value type; `FROM` and `WHERE` decide the row scope.

### What if the superclass is not declared `@Entity`?

If `Payment` is only a Java abstract class or `@MappedSuperclass`, you cannot use `FROM Payment` in standard JPQL to fetch all entity subclasses. When a shared query root is needed, there must be a valid **entity superclass** in the hierarchy (or run separate queries / unions via a suitable mechanism).

## 18. Relationship between `find`, entity identity, and polymorphic queries

JPQL queries are not the only way to retrieve entities. An entity hierarchy still supports `EntityManager.find` operations by entity class and primary key.

Example:

```java
Payment payment = em.find(Payment.class, 10L);
```

If the row with ID 10 corresponds to `CardPayment`, the provider can return a CardPayment instance assigned to a Payment variable. Similarly, a polymorphic root query can return that entity.

Within the same persistence context, JPA maintains identity mapping so repeated loads of the same persistence identity do not arbitrarily create two separate managed objects representing the same row.

### 18.1. `find` by subtype and the difference

```java
CardPayment card = em.find(CardPayment.class, 10L);
```

Operating by CardPayment only makes sense when that ID actually corresponds to an entity of type CardPayment/matching subtype. You cannot fetch a BankTransferPayment and coerce it into CardPayment just because both extend Payment.

### 18.2. Should you infer the subtype from `id`?

No. The ID only identifies the entity per the mapping; do not use numeric ranges like "IDs below 1000 are card, 1000 and above are bank transfer" unless the business model deliberately defines and enforces that. With `SINGLE_TABLE`, the provider relies on the discriminator, not ID numbers, to identify subtypes.

With `TABLE_PER_CLASS`, data lives across multiple tables; the key strategy must guarantee identity consistency within the hierarchy. Improper ID design can cause issues when root queries need to combine multiple row types.

## 19. Bulk updates and deletes on a parent entity have broad scope

An operational risk is using a root entity in a **bulk mutation** statement without realizing it has polymorphic scope.

Example:

```java
int removed = em.createQuery(
        "delete from Payment p " +
        "where p.amount < :minimum"
    )
    .setParameter("minimum", new BigDecimal("1.00"))
    .executeUpdate();
```

In terms of query root, the operation targets the **Payment hierarchy**, not just direct rows of the abstract parent class. The provider may have to emit multiple SQL statements when inheritance uses multiple tables, yet the logical intent remains deleting Payment entities within scope matching the condition.

### 19.1. Does not apply per-entity lifecycle like `remove`

JPQL bulk update/delete:

- Executes operations in the database rather than loading each entity and invoking business methods.
- Does not automatically fire entity lifecycle callbacks per managed instance like `@PreRemove`/`@PreUpdate` in normal change flows.
- Does not automatically synchronize already managed instances in the persistence context; objects can become **stale** after bulk operations.
- May not apply JPA cascade/orphan removal the way `em.remove(entity)` does.
- Does not automatically apply per-entity `@Version` optimistic locking like normal dirty checking.

With inheritance, broad scope can also impact multiple subtypes and multiple tables. Before running a bulk delete on a root, verify business rules, FK associations, auditing, and transactions.

### 19.2. Narrowing when only one subtype is intended

Example:

```java
int removed = em.createQuery(
        "delete from CardPayment c " +
        "where c.amount < :minimum"
    )
    .setParameter("minimum", new BigDecimal("1.00"))
    .executeUpdate();
```

Querying from CardPayment targets only this branch (including subtypes of CardPayment if any). Exact type conditions via `TYPE` can also help filter within a hierarchy; check provider support for complex JPQL bulk mutations and actual SQL, especially with `JOINED`/`TABLE_PER_CLASS`.

**A destructive data operation should never derive subtype boundaries from guesses about physical tables.** Declaring the right query root is the first step.

## 20. Spring Data JPA and inherited repositories

In Spring Data JPA, repositories declared for entity classes also reflect polymorphic query capabilities from the root.

Example:

```java
public interface PaymentRepository
        extends JpaRepository<Payment, Long> {

    List<Payment> findByAmountGreaterThan(BigDecimal minimum);
}
```

If `Payment` is an entity root, queries on Payment can return subtype entities. A separate repository:

```java
public interface CardPaymentRepository
        extends JpaRepository<CardPayment, Long> {

    List<CardPayment> findByLastFourDigits(String lastFourDigits);
}
```

works with the CardPayment hierarchy.

**Spring Data does not alter JPA's underlying principles**: which objects count as entity subtypes, query roots, and type scope all rest on JPA metadata. Methods such as `findAll()` and `findBy...` still need proper pagination/conditions to avoid loading excessive rows.

### 20.1. Repository return types and runtime subtypes

`List<Payment>` returned by `PaymentRepository` can contain child classes. This is not a typing error. If the API layer needs a fixed schema for serialization, use DTOs with explicit classification fields or design polymorphic responses with clear serialize/deserialize rules, rather than assuming all Payments share identical subtype fields.

### 20.2. Do not expose entity proxies directly in responses

The REST layer should generally return DTOs/projections rather than directly serializing an entity hierarchy with lazy associations. Serializing full entities can accidentally load many relationships, hit bidirectional association loops, or fail once the persistence context has closed.

## 21. Real-world cost of polymorphic queries

A short JPQL query does not mean a cheap SQL query:

```java
List<Payment> all = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
```

If `Payment` has millions of rows, this query can consume huge memory regardless of strategy. In addition:

- With `SINGLE_TABLE`, wide tables and many subtype columns can cause heavy I/O.
- With `JOINED`, root queries can incur multiple joins to materialize subtypes.
- With `TABLE_PER_CLASS`, the provider may have to union multiple tables, making sorting/counting/pagination more complex.
- With eager associations or lazy access inside loops, additional queries can occur.
- With many entity subtypes, metadata and SQL grow increasingly complex.

### 21.1. Three optimization levels by goal

| Goal | Approach |
|---|---|
| Execute shared business behavior for all Payments | Query root Payment with filters and result limits |
| Need only one specific subtype | Query subclass directly; consider `TYPE`/`TREAT` if query is complex |
| Need only list/summary reports | DTO/scalar projection instead of managed entities |

### 21.2. Observing SQL matters more than guessing from JPQL

During optimization, monitor:

1. SQL emitted by the provider when querying Payment.
2. Actual row counts, joins/unions, and returned payload size.
3. Database execution plans (`EXPLAIN` or equivalent tools).
4. Appropriate indexes on filtered/sorted columns, including the discriminator if present and beneficial to the database.
5. Extra statements emitted when accessing associations.
6. Number of managed entities in the persistence context, heap, and request latency.

Do not conclude `TABLE_PER_CLASS` is slower than `SINGLE_TABLE` in every specific query: a query reading only one subtype can leverage its separate table well, whereas a polymorphic root query may have to union. Strategy decisions must look at the **actual query set** and data characteristics, not just a single SQL statement.

## 22. Common mistakes

| Symptom | Cause | Understanding/fix |
|---|---|---|
| `FROM Payment` returns both CardPayment and BankTransferPayment | JPQL defaults to polymorphic within a hierarchy | Pick a subtype root or filter with `TYPE` to restrict |
| Querying an abstract entity returns results | An abstract entity type is still a valid query root | Results are instances of concrete entity subtypes |
| JPQL reports `AuditableRecord is not an entity` | Class only has `@MappedSuperclass` | Query concrete entities or design an entity superclass |
| `FROM CardPayment` does not return BankTransferPayment | Both classes are sibling branches | To get both, query ancestor entity `Payment` |
| Path error `p.lastFourDigits` | `p` has entity type `Payment`, lacking subtype attributes | Choose CardPayment root or `TREAT` |
| `TYPE(p) = 'CARD'` does not work portably | Confusing entity type with discriminator string | Use `TYPE(p) = CardPayment` |
| New subtype increases result types | Root query covers entire hierarchy | Design extensible consumers or filter subtypes explicitly |
| `ClassCastException` casting Payment to CardPayment | Results contain multiple subtypes | Check type or query subtype directly |
| `@Entity(name=...)` causes JPQL not to find Payment | Query used class name instead of declared entity name | Use the exact entity name |
| Payment query is very slow in `JOINED` | Many joins/subtype tables/associations | Inspect SQL, filters, DTOs, indexes, and mapping strategy |
| Payment query is slow in `TABLE_PER_CLASS` | UNION across many tables/subtypes | Select subtype if possible, evaluate schema and query plans |
| Unstable pagination results | Missing order/tie-breaker, data changes between requests | Deterministic `ORDER BY`; cursor/snapshot when needed |
| DTO returns identical structure despite rows having different subtypes | `SELECT NEW ...` creates DTOs | This is projection semantics, not lost inheritance |
| Association `Payment` loads a class different from declared class | Runtime object is a subtype | Polymorphism is proper entity relationship behavior |
| `LAZY` does not eliminate N+1 | Lazy association accessed repeatedly in a loop | Appropriate fetch plan, projection, and queries |
| Bulk delete on Payment deletes subtypes too | Query root has polymorphic scope | Specify subtype root/type filter and assess risks |
| Editing discriminator in DB corrupts managed objects | JPA does not support changing runtime class via arbitrary discriminator UPDATEs | Instead, create a new subtype entity/business workflow |

### 22.1. Wrong: thinking `@Inheritance` only affects table structure

Inheritance mapping also defines the **entity type hierarchy** so JPQL knows `Payment` includes its subclasses. Choosing a strategy changes SQL, not the concept of polymorphic queries.

### 22.2. Wrong: thinking parent queries always return the exact parent class

```java
List<Payment> result = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
```

`Payment` is only the **declared type**; instances can be any matching entity subtype.

### 22.3. Wrong: querying `@MappedSuperclass` to aggregate all child classes

```java
String wrong = "select a from AuditableRecord a";
```

If the parent class only has `@MappedSuperclass`, it is not a query root. To query a unified hierarchy, you need an entity root model or another aggregation query mechanism.

### 22.4. Wrong: returning all Payments then filtering by type in Java

```java
List<Payment> all = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();

List<CardPayment> cards = all.stream()
    .filter(CardPayment.class::isInstance)
    .map(CardPayment.class::cast)
    .toList();
```

This can load vast amounts of unnecessary entities. When only CardPayment is needed, query `FROM CardPayment` directly or filter in JPQL.

### 22.5. Wrong: relying on type ordering in the database

Without `ORDER BY`, the database does not guarantee CardPayment always precedes BankTransferPayment, even when `SINGLE_TABLE` stores them in the same table or IDs are sequentially generated. Do not write business logic depending on incidental ordering.

## 23. Design scenario: management screen for multiple payment methods

Suppose an app has an admin interface with three tabs:

1. **All payments:** view summary of date, amount, and processing status.
2. **Card payments:** search by last four digits.
3. **Bank transfers:** search by bank reference code.

### All tab: polymorphic root + DTO

```java
List<PaymentSummary> page = em.createQuery(
        "select new example.billing.api.PaymentSummary(" +
        "p.id, p.amount) " +
        "from Payment p order by p.id",
        PaymentSummary.class
    )
    .setFirstResult(0)
    .setMaxResults(50)
    .getResultList();
```

This tab fetches both CardPayment and BankTransferPayment. Because only ID/amount are needed, the DTO avoids loading full entities for display.

### Card tab: subtype root

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.lastFourDigits = :digits " +
        "order by c.id",
        CardPayment.class
    )
    .setParameter("digits", "4242")
    .setMaxResults(50)
    .getResultList();
```

The query uses CardPayment-specific fields without `TREAT` because the query root is already the subtype.

### Bank transfer tab: subtype root

```java
List<BankTransferPayment> transfers = em.createQuery(
        "select t from BankTransferPayment t " +
        "where t.bankReference = :reference",
        BankTransferPayment.class
    )
    .setParameter("reference", "TXN-001")
    .setMaxResults(50)
    .getResultList();
```

### When adding a new subtype

If the system adds `MobileWalletPayment`:

- The **All** tab relying on `FROM Payment` automatically gains the ability to include the new subtype (once the entity is registered).
- The **Card** tab still cares only about the CardPayment branch.
- The **Bank transfer** tab still cares only about the BankTransferPayment branch.
- If the API needs to represent payment type, update projection/serialization policies or display logic accordingly; do not assume the hierarchy stays fixed at two types.

This demonstrates the value of deliberately choosing query roots and type scopes.

## 24. Practice exercises

### Exercise A: pets and inheritance

Design:

```text
Animal (@Entity abstract)
  ├─ Dog (@Entity)
  └─ Cat (@Entity)
```

Determine which types can appear in the results:

```java
em.createQuery("select a from Animal a", Animal.class)
    .getResultList();

em.createQuery("select d from Dog d", Dog.class)
    .getResultList();
```

**Hint:** the Animal query is polymorphic, fetching Dog and Cat; the Dog query fetches only Dog and subtypes of Dog if any.

### Exercise B: abstract entity and mapped superclass

Given two declarations:

```java
@Entity
abstract class Document { /*...*/ }

@MappedSuperclass
abstract class Auditable { /*...*/ }
```

Explain why `FROM Document` is valid when Document is registered as an entity, whereas `FROM Auditable` is invalid in standard JPQL. What would change if `Document` were a concrete entity class?

### Exercise C: distinguishing `TYPE` and `TREAT`

A hierarchy:

```text
Payment
  ├─ CardPayment
  |    └─ VirtualCardPayment
  └─ BankTransferPayment
```

Identify the differences among:

```java
String q1 = "select p from Payment p where TYPE(p) = CardPayment";
String q2 = "select c from CardPayment c";
String q3 = "select p from Payment p " +
            "where TREAT(p AS CardPayment).lastFourDigits = :digits";
```

**Hint:** `TYPE` checks the exact entity type; root CardPayment includes all mapped subtypes; `TREAT` lets you use CardPayment attributes to filter by condition.

### Exercise D: reading SQL per inheritance strategy

Suppose there are three Payment subtypes with one million rows, most of them BankTransferPayment. Analyze `FROM Payment` and `FROM CardPayment` under `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`.

**Hint:** JPQL type scope stays the same, while SQL can read a shared table, join subtype tables, or union concrete tables. Check indexes and query plans before deciding.

### Exercise E: choosing projections for a dashboard

A dashboard needs the total payment count and the 50 most recent payments, displaying only ID and amount. Compare:

```java
SELECT p FROM Payment p
SELECT COUNT(p) FROM Payment p
SELECT NEW example.billing.api.PaymentSummary(p.id, p.amount)
       FROM Payment p ORDER BY p.id DESC
```

**Hint:** only fetch entities when entity lifecycle/behavior is truly needed; count with COUNT, display tables with paginated DTOs.

## 25. Self-check questions

**1. Does `FROM Payment` return subclass entities?**

Yes. A JPQL root that is an entity superclass has polymorphic scope by default: it includes the selected class and its mapped entity subtypes.

**2. If `Payment` is `abstract @Entity`, is that query valid?**

Yes. Payment is a queryable entity type; results consist of concrete subtypes, with no direct instances of abstract Payment.

**3. Can `@MappedSuperclass` be queried as an entity root?**

No. It shares mapping metadata yet is not an entity type with its own identity and has no independent JPQL root.

**4. Does `FROM CardPayment` fetch BankTransferPayment?**

No. Both classes are sibling branches. Querying CardPayment considers only CardPayment and its subtypes.

**5. Does `TypedQuery<Payment>` guarantee `p.getClass() == Payment.class` for every result?**

No. Declared type Payment permits returning subclass instances, and some providers also use proxies/enhancement.

**6. Is `TYPE(p) = CardPayment` equivalent to `FROM CardPayment` in a multi-level hierarchy?**

Not quite. `TYPE` is an exact entity type comparison; root CardPayment can also include entity subtypes of CardPayment.

**7. Is `TYPE(p) = 'CARD'` portable?**

No. `'CARD'` is a discriminator string in the example; JPQL `TYPE` compares against an entity type literal such as `CardPayment`.

**8. What is `TREAT` used for?**

It allows a path expression of a superclass type to be navigated as a subtype in order to use subtype-specific attributes/mappings in JPQL/Criteria.

**9. Do `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` change the set of entity types included by `FROM Payment`?**

Not in basic polymorphic semantics. They mainly change table storage and how the provider generates SQL, though specific performance/features can vary.

**10. Does `SELECT NEW PaymentSummary(...) FROM Payment` return Payment entities or DTOs?**

It returns `PaymentSummary` DTOs. Row reading scope remains polymorphic by Payment root, yet result objects are not managed by JPA as entities.

**11. Can an `Invoice.payment` association typed as Payment reference CardPayment?**

Yes, because CardPayment is a subtype of Payment. The runtime entity is loaded according to the mapping/discriminator.

**12. Why does querying an entity superclass in inheritance have broad impact during bulk delete?**

Because the query root includes mapped subtypes. A bulk delete from the superclass can delete rows belonging to multiple entity types and bypasses lifecycle callbacks like deleting managed entities one by one.

**13. Does simply using `LAZY` guarantee no N+1 when processing polymorphic results?**

No. Accessing each subclass's associations can emit extra SQL; fetch plans/queries/projections must be designed.

**14. If a new entity subclass is added and `FROM Payment` does not see it, what should you check?**

Check whether the entity is mapped and registered in the persistence unit, whether data/migrations exist, whether the query filters it out, and whether your provider supports that inheritance configuration.

**15. Why shouldn't you edit the discriminator column directly to convert CardPayment to BankTransferPayment?**

Because changing entity type is not a normal managed attribute update. It creates mismatches between mappings and the current object's state; instead, use a domain workflow creating/replacing an entity of the right type.

## 26. Summary

**Polymorphic queries in JPA start from an entity type and include its entity subclasses within the same hierarchy by default.** Therefore, `FROM Payment` can return CardPayment, BankTransferPayment, and other child branches, while `FROM CardPayment` narrows scope to the CardPayment branch. An `abstract` entity superclass remains a valid query root, whereas `@MappedSuperclass` does not.

To specify result scope accurately:

1. **Choose the right query root**: ancestor entity when multiple types are needed, concrete/subtype entity when only one branch is needed.
2. **Use `TYPE`** when comparing exact entity types or selecting a specific set of entity types.
3. **Use `TREAT`** when accessing subtype-specific attributes in a query starting from a superclass or parent-typed association.
4. **Distinguish typed entity queries from DTO/scalar projections**: `List<Payment>` can hold multiple subclasses; `SELECT NEW` creates DTOs, not managed entities.
5. **Understand how inheritance strategies affect SQL**: `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` preserve core polymorphic semantics while differing in table/join/union costs.
6. **Control performance and operation scope**: limit results, sort deterministically, inspect fetch plans, and be cautious with bulk updates/deletes from the superclass.

Recognizing that **the declared type of a query is not necessarily the exact runtime class of each element** enables building repositories, services, and APIs resilient to adding new subtypes, while avoiding cast errors and unintentionally broad queries.
