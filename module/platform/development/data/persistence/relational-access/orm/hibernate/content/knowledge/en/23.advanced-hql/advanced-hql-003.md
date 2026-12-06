# Type Expressions, Polymorphic Queries, and Subtype Handling

## 1. Problem Statement: One Query Working Across Multiple Entity Types

In real-world applications, a business concept often has several specialized subtypes. For example, a payment system supports cards, e-wallets, and bank transfers:

```text
                    Payment
                   /   |   \
                  /    |    \
                 v     v     v
          CardPayment WalletPayment BankTransferPayment
```

Every payment has an identifier, amount, status, and creation timestamp. However, card payments have `lastFour` and `issuer`; e-wallets have `walletProvider`; bank transfers have `bankReference`.

Common HQL questions arise:

- List **all** payments regardless of specific subtype.
- Retrieve only card payments without losing the ability to query common fields.
- Filter rows whose **specific entity type** is `CardPayment` or `WalletPayment`.
- Use subtype-specific attributes like `issuer` in a query starting from the superclass `Payment`.
- Query an association to `Payment` while joining only when the target object is a `CardPayment`.
- Build reports combining common and specialized fields without loading every entity into memory and calling `instanceof`.

Hibernate Query Language (**HQL**) provides the right tools:

1. **Polymorphic queries** starting from a root entity in an inheritance hierarchy.
2. **`type()` / `TYPE()`** to inspect the entity type at query time.
3. **`treat()` / `TREAT()`** to narrow an entity expression's type and access subtype-specific attributes.
4. Explicitly typed roots/associations/joins combined with `CASE`, projections, and the Criteria API.

This lesson explains usage, limitations, and the differences between HQL/Jakarta Persistence behavior and how databases implement it via `SINGLE_TABLE`, `JOINED`, or `TABLE_PER_CLASS`.

> The primary examples use modern Java, `jakarta.persistence.*`, and Hibernate ORM 6.x. HQL is Hibernate's query language; some examples overlap with standard JPQL, but extensions and generated SQL may vary across versions or dialects. Consult documentation for your exact running version in production implementations.

## 2. First: Entity Inheritance Differs from Plain Java Inheritance

When one Java class extends another, that alone does not make both of them entity query roots. Hibernate can only apply polymorphic queries over **types mapped into the entity model**.

Suppose:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment {
    @Id
    private Long id;

    private BigDecimal amount;
}

@Entity
public class CardPayment extends Payment {
    private String lastFour;
}
```

`Payment` is an entity root despite being `abstract`; `CardPayment` is an entity subtype. The query:

```hql
from Payment p
```

under polymorphic semantics can return instances of any mapped subtype, such as `CardPayment`, `WalletPayment`, or `BankTransferPayment`.

### @MappedSuperclass Is Not a Polymorphic Query Root

Example:

```java
@MappedSuperclass
public abstract class AuditedEntity {
    @Column(name = "created_at")
    private Instant createdAt;
}

@Entity
public class Payment extends AuditedEntity {
    // ...
}
```

`AuditedEntity` only contributes attribute mappings to subclasses; it is **not an independent entity**. `from AuditedEntity a` cannot be treated as a standard Jakarta Persistence entity root query.

When multiple entities implement an interface or extend an unmapped class, Hibernate has version-specific polymorphism capabilities; do not confuse them with polymorphic queries over a standard `@Entity` root. When unified querying is needed, a mapped entity hierarchy is usually much more predictable.

## 3. Running Model: Payment and Its Subtypes

Enum definition:

```java
package com.example.payments;

public enum PaymentStatus {
    PENDING,
    CONFIRMED,
    FAILED
}
```

Root entity:

```java
package com.example.payments;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING
)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, precision = 18, scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private PaymentStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected Payment() {}

    protected Payment(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid amount");
        }
        this.amount = amount;
        this.status = PaymentStatus.PENDING;
        this.createdAt = Instant.now();
    }

    public Long getId() { return id; }
    public BigDecimal getAmount() { return amount; }
    public PaymentStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
}
```

Card payment:

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "card_last_four", length = 4)
    private String lastFour;

    @Column(name = "card_issuer", length = 50)
    private String issuer;

    protected CardPayment() {}

    public CardPayment(
            BigDecimal amount,
            String lastFour,
            String issuer) {
        super(amount);
        this.lastFour = lastFour;
        this.issuer = issuer;
    }

    public String getLastFour() { return lastFour; }
    public String getIssuer() { return issuer; }
}
```

Wallet payment:

```java
@Entity
@DiscriminatorValue("WALLET")
public class WalletPayment extends Payment {

    @Column(name = "wallet_provider", length = 60)
    private String walletProvider;

    protected WalletPayment() {}

    public WalletPayment(
            BigDecimal amount,
            String walletProvider) {
        super(amount);
        this.walletProvider = walletProvider;
    }

    public String getWalletProvider() { return walletProvider; }
}
```

Bank transfer:

```java
@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference", length = 100)
    private String bankReference;

    protected BankTransferPayment() {}

    public BankTransferPayment(
            BigDecimal amount,
            String bankReference) {
        super(amount);
        this.bankReference = bankReference;
    }

    public String getBankReference() { return bankReference; }
}
```

The subclasses above share the same package or have appropriate imports for `@Entity`, `@DiscriminatorValue`, `@Column`, and `BigDecimal`. These are illustrative classes for the lesson, not a complete single-file compilable project.

### Why Store Only `lastFour`?

The card example intentionally stores only the last four digits, never full card numbers or sensitive authentication data. The goal of the lesson is HQL type handling; storing real payment data must adhere to security policies and the payment system in use.

## 4. Corresponding Data Under `SINGLE_TABLE`

With `InheritanceType.SINGLE_TABLE`, the entire hierarchy can live in one table. Illustrative PostgreSQL DDL:

```sql
CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_kind VARCHAR(20) NOT NULL,
    amount NUMERIC(18, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    card_last_four VARCHAR(4),
    card_issuer VARCHAR(50),
    wallet_provider VARCHAR(60),
    bank_reference VARCHAR(100)
);

CREATE INDEX ix_payments_kind_status_time
    ON payments(payment_kind, status, created_at);
```

Sample data:

| id | payment_kind | amount | status | card_last_four | wallet_provider | bank_reference |
|---:|---|---:|---|---|---|---|
| 101 | CARD | 250000 | CONFIRMED | 1234 | NULL | NULL |
| 102 | WALLET | 90000 | PENDING | NULL | MOMO | NULL |
| 103 | BANK | 700000 | CONFIRMED | NULL | NULL | TX-456 |
| 104 | CARD | 180000 | FAILED | 5678 | NULL | NULL |

A row with `payment_kind = 'CARD'` corresponds to `CardPayment`; `'WALLET'` to `WalletPayment`; `'BANK'` to `BankTransferPayment`.

When placing subclass-specific columns in a shared table, columns like `card_last_four` usually must allow `NULL` at the table level because other subtypes do not have those attributes. If a field is mandatory for a single subtype, the schema can use a conditional `CHECK` constraint keyed on the discriminator, for example:

```sql
ALTER TABLE payments
ADD CONSTRAINT ck_card_last_four
CHECK (
    payment_kind <> 'CARD'
    OR card_last_four IS NOT NULL
);
```

This is a trade-off of `SINGLE_TABLE`; `@Column(nullable = false)` on a subclass-only field cannot always be properly represented as a table-wide `NOT NULL`.

## 5. Default Polymorphic Queries

HQL:

```hql
from Payment p
```

Java example:

```java
List<Payment> payments = session.createQuery(
    "from Payment p order by p.createdAt desc",
    Payment.class
).getResultList();
```

With the mapping above, the result can contain runtime objects:

```text
CardPayment#101
WalletPayment#102
BankTransferPayment#103
CardPayment#104
```

**Querying from the parent entity is inherently polymorphic**: there is no need to write a separate query per subtype and manually merge lists.

### An Abstract Root Still Serves as a Query Root

`Payment` is an abstract class, so `new Payment()` cannot be instantiated directly. Yet it remains a valid `@Entity`, holds common attributes, and can serve as an HQL root:

```hql
select p.id, p.amount, p.status
from Payment p
where p.amount >= :minimum
order by p.createdAt desc
```

Query results do not require any row to represent a bare `Payment` object. Each row represents one of the concrete subtypes in the hierarchy.

### Querying from a Subtype

```hql
from CardPayment c
where c.issuer = :issuer
```

This query starts directly from `CardPayment`, so HQL lets you reference `c.issuer` and `c.lastFour` without casting.

If `CardPayment` itself has mapped entity subclasses, `from CardPayment c` can also be polymorphic across `CardPayment`'s subtypes. To filter for **one exact concrete type**, you need `type()`, covered next.

## 6. `TYPE()`: Inspecting the Actual Entity Type in a Query

The `type()` expression is a key tool in HQL/JPQL for evaluating entity types. Example:

```hql
select p
from Payment p
where type(p) = CardPayment
```

This means selecting only `Payment` rows whose entity type matches `CardPayment`.

In our `SINGLE_TABLE` hierarchy, Hibernate may translate this condition into a predicate on the discriminator:

```sql
SELECT p.*
FROM payments p
WHERE p.payment_kind = 'CARD';
```

**This SQL is illustrative.** HQL `type(p)` describes the **entity** type, not a command requiring access to a physical column named `payment_kind`. Under `JOINED` or `TABLE_PER_CLASS`, Hibernate may use joins, discriminators, or other SQL expressions to identify subtypes.

### 6.1. Filtering Multiple Types with `IN`

```hql
select p
from Payment p
where type(p) in (CardPayment, WalletPayment)
order by p.createdAt desc
```

In this example, the query excludes `BankTransferPayment` and keeps card and wallet types.

### 6.2. Combining `type()` with Conditions on Common Attributes

```hql
select p
from Payment p
where p.status = :status
  and type(p) in (CardPayment, WalletPayment)
  and p.amount >= :minimum
```

Java:

```java
List<Payment> payments = session.createQuery(
    "select p from Payment p " +
    "where p.status = :status " +
    "and type(p) in (CardPayment, WalletPayment) " +
    "and p.amount >= :minimum",
    Payment.class
)
.setParameter("status", PaymentStatus.CONFIRMED)
.setParameter("minimum", new BigDecimal("100000"))
.getResultList();
```

Here `type(p)` determines which subtypes are selected; `status` and `amount` are common attributes of `Payment`.

## 7. Entity Type Is Not a Discriminator String

A common mistake:

```hql
where type(p) = 'CARD'
```

This confuses the **entity type in the ORM model** with the **discriminator value in the database schema**.

When writing HQL/JPQL like:

```hql
where type(p) = CardPayment
```

`CardPayment` represents the mapped entity type. `@DiscriminatorValue("CARD")` is a mapping detail helping Hibernate identify rows. Never treat the string `"CARD"` as a general substitute for an entity type expression.

### Entity Type Parameters

You can use parameters with entity type semantics, such as:

```java
List<Payment> payments = session.createQuery(
    "from Payment p where type(p) = :paymentType",
    Payment.class
)
.setParameter("paymentType", CardPayment.class)
.getResultList();
```

Support for binding entity types via `Class` and parameter type inference must be verified on your Hibernate/provider version. This is an intentional expression that differs from concatenating class names from user input into HQL.

If a client sends a selection like `CARD`, the application should map it through an allow-list:

```java
Class<? extends Payment> entityType = switch (requestedKind) {
    case CARD -> CardPayment.class;
    case WALLET -> WalletPayment.class;
    case BANK -> BankTransferPayment.class;
};
```

Then bind the permitted entity type rather than interpolating free-form input into HQL syntax. This keeps the query stable and prevents users from selecting arbitrary classes/entities outside the API's scope.

## 8. `TYPE()` Exact Comparison vs. Deeper Subclass Hierarchies

Suppose we extend the hierarchy:

```text
Payment
  ├── CardPayment
  │      ├── DebitCardPayment
  │      └── CreditCardPayment
  └── WalletPayment
```

These two queries do not necessarily return the same result set:

```hql
from CardPayment c
```

and

```hql
from Payment p
where type(p) = CardPayment
```

Root `CardPayment` participates in polymorphic querying and includes its concrete subclasses. By contrast, `type(p) = CardPayment` is an **entity type equality comparison**, typically interpreted as matching the exact type; `DebitCardPayment` and `CreditCardPayment` have their own entity types.

If your goal is "all payments in the CardPayment branch," including deeper subclasses, **querying from `CardPayment`** expresses the intent more clearly. If you want a specific set of subtypes, list them:

```hql
where type(p) in (DebitCardPayment, CreditCardPayment)
```

Do not equate `type(p) = SomeClass` with Java's `instanceof SomeClass` in all cases. Java `instanceof` matches subclasses; entity type equality compares a specific type in the query model.

## 9. `TREAT()`: Narrowing Type to Access Subtype Attributes

Suppose the query root is `Payment`:

```hql
from Payment p
```

Alias `p` is typed as `Payment`; the attribute `lastFour` exists only on `CardPayment`. If you need to read that attribute while still starting from root `Payment`, use:

```hql
treat(p as CardPayment)
```

Example:

```hql
select p.id, treat(p as CardPayment).lastFour
from Payment p
where type(p) = CardPayment
```

`treat(p as CardPayment)` tells HQL that at this position `p` is viewed as `CardPayment`, allowing access to `lastFour`.

### How `TREAT` Differs from `TYPE`

| Tool | What does it ask/express? | Example |
|---|---|---|
| `type(p)` | What is the entity type of `p`? | `type(p) = CardPayment` |
| `treat(p as CardPayment)` | View expression `p` as subtype `CardPayment` to use its specific members | `treat(p as CardPayment).lastFour` |
| Subtype root | Query directly on the subtype and its matching sub-subtypes | `from CardPayment c` |
| Java `instanceof` | Inspect an object already loaded in the JVM | `payment instanceof CardPayment` |
| SQL `CAST` or HQL `cast()` | Convert a **scalar value** between SQL/HQL types | `cast(p.amount as String)` |

`TREAT` is a mechanism for narrowing **entity/path types** inside a query, not a command to convert `BigDecimal` to `String`, nor a Java cast executed over objects in a loop.

### Why Does the Example Use Both `TYPE` and `TREAT`?

`where type(p) = CardPayment` clarifies which rows are selected. `treat(...)` enables referencing subclass fields.

In certain contexts, a treated path or treated join itself can affect subtype filtering and non-matching values. However, for readable code and to minimize reliance on subtle SQL details while learning, pairing an explicit type predicate is good practice.

## 10. Filtering by Subtype-Specific Fields

Example retrieving `Payment` instances of card type issued by `VISA`:

```hql
select p
from Payment p
where type(p) = CardPayment
  and treat(p as CardPayment).issuer = :issuer
```

Java:

```java
List<Payment> visaPayments = session.createQuery(
    "select p from Payment p " +
    "where type(p) = CardPayment " +
    "and treat(p as CardPayment).issuer = :issuer",
    Payment.class
)
.setParameter("issuer", "VISA")
.getResultList();
```

If you only need `CardPayment`, a more direct form is:

```hql
select c
from CardPayment c
where c.issuer = :issuer
```

Choose the subtype as query root when the use case **only** deals with that subtype; use `type()` or `treat()` when the query root or association must continue representing multiple kinds of `Payment`.

### Do Not Rely on Implicit Subtype Field Access

Some HQL versions can infer and allow accessing subtype-only attributes in specific situations. However, portable JPQL should not rely on a `Payment`-typed alias automatically exposing `issuer`.

To express intent clearly, use `treat(p as CardPayment).issuer` or switch the root to `CardPayment`. This is especially helpful when multiple subtypes share a field name with different semantics.

## 11. `TREAT` on an Association in `JOIN`

Suppose an order references a payment:

```java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "payment_id")
    private Payment payment;

    private String orderCode;
}
```

`PurchaseOrder.payment` is declared with type `Payment` because an order can be paid using any subtype.

HQL:

```hql
select o.orderCode, c.lastFour
from PurchaseOrder o
join treat(o.payment as CardPayment) c
where c.issuer = :issuer
```

`join treat(o.payment as CardPayment) c` expresses joining to the payment and treating the target as `CardPayment`, enabling `c.lastFour` and `c.issuer`.

### When Should You Use `JOIN TREAT`?

- The query root is another entity, such as `PurchaseOrder`.
- The target association is declared with the superclass type `Payment`.
- You only need to work with one specific subtype of that association.
- You want the database to perform filtering/projection instead of loading `Payment` and checking `instanceof` in Java.

### Regular `JOIN` vs. `JOIN TREAT`

```hql
select o
from PurchaseOrder o
join o.payment p
where p.status = :status
```

The query above only uses common fields of `Payment`, so `TREAT` is unnecessary.

When `CardPayment`-specific fields are needed:

```hql
select o.orderCode, c.issuer
from PurchaseOrder o
join treat(o.payment as CardPayment) c
```

Here, narrowing clarifies query semantics.

## 12. `LEFT JOIN TREAT` and the Meaning of `NULL`

Suppose you need all orders along with the last four digits when the payment method is a card:

```hql
select o.orderCode, c.lastFour
from PurchaseOrder o
left join treat(o.payment as CardPayment) c
order by o.orderCode
```

By intent, `LEFT JOIN` preserves `PurchaseOrder` rows that have no matching `CardPayment`, leaving `c.lastFour` as `NULL` when there is no matched `CardPayment`.

### The `WHERE` Trap on a `LEFT JOIN` Alias

Adding:

```hql
where c.issuer = :issuer
```

causes rows where `c` is `NULL` to fail the predicate, so the `WHERE` condition can make the query behave like an inner join to `CardPayment`.

If you want to keep every order and condition only the join, consider an `ON` predicate in HQL where supported:

```hql
select o.orderCode, c.lastFour
from PurchaseOrder o
left join treat(o.payment as CardPayment) c
     on c.issuer = :issuer
```

HQL supports join predicate forms, yet **the SQL and subtype-filtering semantics in a treated left join depend on mapping, version, and dialect**. Inspect the actual statement and test with data covering card, wallet, bank, and orders without a payment. Never judge solely by the `LEFT` keyword and assume all orders are always retained across all query variants.

### Illustrative Table

| Order | Payment runtime type | Card issuer | Expected `LEFT JOIN` result |
|---|---|---|---|
| O-1 | CardPayment | VISA | Card data present |
| O-2 | WalletPayment | — | Card part is NULL |
| O-3 | BankTransferPayment | — | Card part is NULL |
| O-4 | No payment | — | Card part is NULL |

This is the **query goal** to test against, not a guarantee that every `TREAT + LEFT JOIN` formulation across all Hibernate versions produces identical SQL. Whenever preserving all roots is mandatory, verify the query with integration tests on the real database.

## 13. `TREAT` and JPQL Path Expressions

`TREAT` belongs to the entity-type querying constructs supported in JPQL/HQL. It is commonly useful with:

- Identification variables of root entities.
- Single-valued association paths to a superclass entity.
- Join paths to an entity subtype.
- Entity sets with inheritance and subclass-declared attributes.

Typed root example:

```hql
select treat(p as CardPayment).issuer
from Payment p
where type(p) = CardPayment
```

Association example:

```hql
select o.orderCode
from PurchaseOrder o
where type(o.payment) = CardPayment
```

`type(o.payment)` evaluates the entity type of the association target according to provider semantics. If the association is nullable, handle NULLs carefully; a type equality comparison will not match a non-existent target.

When using `treat()` across multi-level paths or collection elements, exact syntax and parser constraints may vary across JPQL/Hibernate generations. Write simple queries, use clear aliases, and verify via version-matched integration tests.

## 14. Combining `CASE` and `TYPE` for Multi-Type Reports

A dashboard might need a payment-type label column:

```hql
select
    p.id,
    p.amount,
    case
        when type(p) = CardPayment then 'CARD'
        when type(p) = WalletPayment then 'WALLET'
        when type(p) = BankTransferPayment then 'BANK'
        else 'OTHER'
    end
from Payment p
order by p.createdAt desc
```

With a mapped hierarchy, the database/Hibernate can use the discriminator or subtype-identification expression to compute `CASE`.

Java:

```java
List<Object[]> rows = session.createQuery(
    "select p.id, p.amount, " +
    "case " +
    "when type(p) = CardPayment then 'CARD' " +
    "when type(p) = WalletPayment then 'WALLET' " +
    "when type(p) = BankTransferPayment then 'BANK' " +
    "else 'OTHER' end " +
    "from Payment p order by p.createdAt desc",
    Object[].class
).getResultList();
```

`CASE` returns labels directly from the query without loading every entity and inspecting Java runtime types. However, `Object[]` becomes hard to maintain with many columns; consider a typed DTO projection.

### `TYPE` Does Not Necessarily Equal a Business Label

If an API contract returns a `PaymentMethod.CARD` enum, do not tightly couple the API contract to Java class names. Entity names and discriminators can change during mapping refactors. A dedicated business field or DTO mapping layer keeps contracts more stable.

## 15. DTO Projections with Subtypes

Suppose only card payments are needed:

```java
public record CardPaymentRow(
    Long id,
    BigDecimal amount,
    String lastFour,
    String issuer
) {}
```

HQL:

```hql
select new com.example.payments.CardPaymentRow(
    c.id,
    c.amount,
    c.lastFour,
    c.issuer
)
from CardPayment c
where c.status = :status
order by c.createdAt desc
```

Java:

```java
List<CardPaymentRow> cards = session.createQuery(
    "select new com.example.payments.CardPaymentRow(" +
    "c.id, c.amount, c.lastFour, c.issuer) " +
    "from CardPayment c " +
    "where c.status = :status " +
    "order by c.createdAt desc",
    CardPaymentRow.class
)
.setParameter("status", PaymentStatus.CONFIRMED)
.getResultList();
```

Projections are helpful when:

- The API needs only a few fields.
- Dirty checking or a managed entity graph is unnecessary.
- You want to avoid lazy associations being serialized outside the service.
- You want to transfer less data than selecting the full entity hierarchy.

### Shared DTO Across Multiple Subtypes

You can define:

```java
public record PaymentSummary(
    Long id,
    BigDecimal amount,
    String kind,
    String cardLastFour
) {}
```

Then use `CASE` for `kind` and `TREAT` for card fields. However, define the meaning of `null` clearly: for `WalletPayment`, `cardLastFour` is not applicable; for `CardPayment` with missing data, that could be a data error. Do not collapse both cases into an indistinguishable value if the domain requires precision.

For complex DTOs, running specialized queries per subtype and merging at the application layer can be easier to maintain than a very long `CASE`/`TREAT` query.

## 16. Polymorphic Queries Under the Three Inheritance Strategies

The HQL:

```hql
from Payment p
where p.amount > :minimum
```

expresses the same domain set of entities, yet the SQL varies greatly depending on `@Inheritance(strategy = ...)`.

### 16.1. `SINGLE_TABLE`

A single shared table holds all fields of the root and subtypes:

```text
payments
  id
  payment_kind
  amount
  card_last_four
  wallet_provider
  bank_reference
```

Typical SQL:

```sql
SELECT ...
FROM payments p
WHERE p.amount > ?;
```

`type(p) = CardPayment` can become a predicate on the discriminator:

```sql
WHERE p.payment_kind = 'CARD'
```

Pros: polymorphic reads are generally simple, easy to filter on common columns, no joins needed between root and subtypes. Cons: many subtype columns do not apply to other rows, tables can grow wide, and subtype constraints need careful design.

### 16.2. `JOINED`

One root table plus subtype tables:

```text
payments
  id, amount, status, created_at

card_payments
  id (PK, FK payments.id), last_four, issuer

wallet_payments
  id (PK, FK payments.id), wallet_provider

bank_transfer_payments
  id (PK, FK payments.id), bank_reference
```

When querying the whole hierarchy, Hibernate may need to `LEFT JOIN` subtype tables to determine the type and retrieve subclass state.

```sql
SELECT ...
FROM payments p
LEFT JOIN card_payments c ON c.id = p.id
LEFT JOIN wallet_payments w ON w.id = p.id
LEFT JOIN bank_transfer_payments b ON b.id = p.id
WHERE p.amount > ?;
```

This SQL is illustrative, not fixed. Hibernate may optimize joins depending on the select list, subtype queries, and dialect.

`type(p)` can be inferred from which subtype table has a matching row, or from a discriminator if the schema uses one. Thus, never assume `TYPE()` always maps to a single physical column.

### 16.3. `TABLE_PER_CLASS`

Each concrete subtype has a table holding both common and specific fields:

```text
card_payments
  id, amount, status, ..., last_four, issuer

wallet_payments
  id, amount, status, ..., wallet_provider

bank_transfer_payments
  id, amount, status, ..., bank_reference
```

When querying from `Payment`, Hibernate may use `UNION` / `UNION ALL` or an equivalent SQL strategy to combine concrete tables:

```sql
SELECT id, amount, status, ...
FROM card_payments
UNION ALL
SELECT id, amount, status, ...
FROM wallet_payments
UNION ALL
SELECT id, amount, status, ...
FROM bank_transfer_payments;
```

This is also an explanatory model. Actual queries may add type-identifier columns, cast `NULL`s, align projections, and apply predicates per branch.

Because a polymorphic query may require multiple `UNION` branches, pagination, sorting, counting, or grouping over the hierarchy can be expensive. ID generation and hierarchy-wide uniqueness also require special design.

### Comparison Table

| Strategy | Typical polymorphic SQL | What does `TYPE`/`TREAT` need? | Typical trade-offs |
|---|---|---|---|
| `SINGLE_TABLE` | Single-table `SELECT` + discriminator | Predicate/column on the shared table | Wide table, nullable subtype columns |
| `JOINED` | `JOIN` root with subtype tables | Joins or subtype identification | Many joins when querying the whole hierarchy |
| `TABLE_PER_CLASS` | `UNION` of concrete tables | Concrete branch identification, union/other joins | Polymorphic queries can be very heavy |

**Do not choose an inheritance strategy based solely on HQL brevity.** Consider schema design, subtype count, frequency of polymorphic vs. subtype-specific queries, indexes, migrations, and actual workload.

## 17. When Does Hibernate Materialize the Exact Subclass Instance?

A query from `Payment`:

```java
Payment payment = session.find(Payment.class, 101L);
```

must represent the entity matching the row per the mapping. If the row has discriminator `CARD`, Hibernate materializes `CardPayment` rather than creating an abstract `Payment`.

At the same time, the Persistence Context maintains an identity map per entity key, preventing the same entity within a context from being instantiated as multiple managed instances simply because it was queried via different roots.

### Do Not Use `getClass()` on a Proxy Instead of `TYPE()`

```java
Payment paymentRef = session.getReference(Payment.class, 101L);
System.out.println(paymentRef.getClass());
```

A Hibernate proxy can be a technical subclass of the entity class, so `getClass()` may return the proxy class instead of the concrete mapped entity type you expect. Helpers that determine a proxy's real class may trigger proxy initialization. Do not handle polymorphic querying by bulk-loading entities and comparing Java classes on proxies.

To filter by type at the database, use `TYPE()` or a subtype root in HQL. To handle already-loaded objects in Java, distinguish mapped runtime types, proxies, and helper methods appropriate for your Hibernate version.

## 18. `TYPE()` and `TREAT()` Are No Substitute for Inheritance Mapping

Suppose `Payment` is merely a Java interface:

```java
public interface Payment {
    BigDecimal amount();
}
```

and `CardPayment` and `WalletPayment` are entities not part of the same mapped hierarchy, with no explicit association mapping to a root entity.

You cannot assume that:

```hql
from Payment p
```

will have the same SQL, behavior, or portability as `@Entity abstract class Payment` with `@Inheritance`.

If you want to query entities across tables outside an inheritance mapping, you can:

- Design a mapped inheritance hierarchy.
- Query each entity separately and merge in the domain layer.
- Use DTOs + HQL set operations when supported by the Hibernate version and appropriate for SQL.
- Use a database view/native query as a read model.

Any implicit polymorphism HQL supports over interfaces or unmapped superclasses in certain versions must be viewed as **Hibernate-specific**, not standard JPQL, and may carry limits on joins, fetching, type resolution, or query optimization.

## 19. Criteria API: `type()` and `treat()` with Java Types

When building dynamic queries with stronger type safety than HQL string concatenation, the Jakarta Persistence Criteria API offers equivalent mechanisms.

### 19.1. Filtering by Entity Type

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Payment> cq =
    cb.createQuery(Payment.class);

Root<Payment> payment = cq.from(Payment.class);

cq.select(payment).where(
    cb.equal(payment.type(), CardPayment.class)
);

List<Payment> results =
    entityManager.createQuery(cq).getResultList();
```

`payment.type()` is a Criteria expression representing the entity type. It corresponds conceptually to HQL's `type(p)`.

### 19.2. Narrowing the Root with `treat()`

```java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<CardPayment> cq =
    cb.createQuery(CardPayment.class);

Root<Payment> payment = cq.from(Payment.class);
Root<CardPayment> card = cb.treat(
    payment,
    CardPayment.class
);

cq.select(card).where(
    cb.equal(payment.type(), CardPayment.class),
    cb.equal(card.get("issuer"), "VISA")
);

List<CardPayment> results =
    entityManager.createQuery(cq).getResultList();
```

`cb.treat(payment, CardPayment.class)` represents a typed downcast in the Criteria tree. The `payment.type()` predicate clarifies that only entities of the card type in the example hierarchy are selected.

When a Criteria query involves joins or collections, choose the proper `treat` overload for `Root`, `Join`, or path expressions. Avoid raw Java generic casts because `(Root<CardPayment>) payment` creates no semantic downcast in the query.

## 20. `TYPE()` on Associations and NULL Handling

In practice, associations can be optional:

```java
@ManyToOne(fetch = FetchType.LAZY, optional = true)
private Payment payment;
```

Query:

```hql
select o
from PurchaseOrder o
where type(o.payment) = CardPayment
```

intends to pick orders whose payment is of type `CardPayment`. If `payment` is `NULL`, the type expression has no target entity to match, and the order is excluded by the equality condition.

To keep orders without a payment:

```hql
select o
from PurchaseOrder o
where o.payment is null
   or type(o.payment) = CardPayment
```

### Distinguishing `JOIN` and `LEFT JOIN`

Traversing an association path in HQL can generate an implicit join per path semantics. If the query must preserve roots with `NULL` associations, consider an explicit `LEFT JOIN` and inspect `WHERE`/`ON`.

HQL example:

```hql
select o
from PurchaseOrder o
left join o.payment p
where p is null or type(p) = CardPayment
```

Query shapes, especially with `TREAT` and type predicates on `JOINED`/`TABLE_PER_CLASS`, should be observed on the actual database. Do not just look at `left join` and overlook a `WHERE` condition that filters out `NULL` rows.

## 21. `GROUP BY` and Aggregation by Entity Type

To summarize payment counts by subtype:

```hql
select type(p), count(p)
from Payment p
group by type(p)
```

At the domain level, results are grouped by entity type. Hibernate may translate this into grouping by discriminator or an equivalent subtype-identification expression.

Another example by type and status:

```hql
select type(p), p.status, count(p), sum(p.amount)
from Payment p
group by type(p), p.status
order by p.status
```

### Points to Keep in Mind

- The value of `type(p)` is an entity type expression, not automatically an API-friendly string.
- `count(p)` has a long integer type in standard query results; `sum(p.amount)` takes the numeric type of the aggregated field.
- With `TABLE_PER_CLASS`, grouping queries may have to read/union multiple tables.
- An index on discriminator/status can help `SINGLE_TABLE`, though you must check the query plan.
- For large dashboards, a read model, materialized view, or summary table may be more suitable.

If the API only needs labels like `CARD/WALLET/BANK`, map the entity class/type to an enum in the service layer or use `CASE` with controlled business labels.

## 22. Combining `TYPE()` with Dynamic Conditions

Suppose a payment search API accepts optional `paymentKind` and `status` parameters.

Never construct HQL by concatenating class names arriving directly from an HTTP request:

```java
// Do not do this:
String hql = "from Payment p where type(p) = " +
    userSuppliedTypeName;
```

Instead:

1. Parse the input value into a business enum.
2. Map the enum to allowed mapped entity classes.
3. Use named parameters for scalars and entity types.
4. Or build type-safe Criteria predicates.

Example:

```java
String hql =
    "select p from Payment p " +
    "where p.status = :status " +
    "and type(p) = :paymentType";

List<Payment> result = session.createQuery(
    hql,
    Payment.class
)
.setParameter("status", PaymentStatus.CONFIRMED)
.setParameter("paymentType", CardPayment.class)
.getResultList();
```

For dynamic type lists, Hibernate provides `setParameterList` on appropriate queries; binding a list of `Class` objects requires confirming type inference for your version. Criteria API with `type().in(...)` is an unambiguous option:

```java
Predicate kindFilter = payment.type().in(
    CardPayment.class,
    WalletPayment.class
);
```

Do not trust client-supplied class names to select arbitrary entities in `SessionFactory`. Allow only the entity set designed into the API.

## 23. Bulk `UPDATE`/`DELETE` on Hierarchies Require Special Care

HQL supports bulk mutations, yet that is not the same as updating managed entities individually via dirty checking.

Example subtype bulk update:

```hql
update CardPayment c
set c.status = :newStatus
where c.status = :oldStatus
```

Things to understand:

- Querying from a subtype affects the matching entity set per mapping; SQL varies by inheritance strategy.
- With `JOINED`/`TABLE_PER_CLASS` or multi-table mappings, Hibernate may need multi-table mutation strategies/additional SQL.
- Bulk DML does not automatically update managed entities already loaded in the Persistence Context.
- Standard bulk updates do not increment `@Version` using the per-entity dirty-checking mechanism.
- Entity-level lifecycle callbacks should not be assumed to execute per row.
- The row count returned by Hibernate bulk mutations represents affected entity instances, not necessarily exact SQL row counts when mutations span multiple tables.

If optimistic locking is needed in a bulk update, design explicit version conditions or an update workflow tailored to the mapping/version. If lifecycle callbacks and per-entity invariants are needed, updating managed entities may be more appropriate.

**Do not treat `type()` as a tool guaranteeing concurrency safety for bulk `UPDATE`s.** Type filtering only selects objects/hierarchy branches; concurrency is a separate requirement.

## 24. Fetch Joins and Polymorphism: Avoiding Oversized Graphs

HQL:

```hql
select p
from Payment p
left join fetch p.someAssociation
```

only makes sense if the association is actually mapped on the root or the path is properly treated. If an association belongs exclusively to `CardPayment`, the query must express the subtype explicitly.

When combining polymorphism with collection fetch joins, you may encounter:

- SQL row multiplication for collections.
- N+1 queries on unfetched associations.
- Pagination issues over collection fetch joins.
- `MultipleBagFetchException` when joining multiple bags.
- Huge entity graphs hydrated even when the UI needs only a few fields.

For multi-payment-type dashboards, a DTO projection of common fields is usually more efficient than hydrating every subtype and association. For a card-payment detail screen, querying `CardPayment` directly with a targeted fetch plan is easier to optimize.

## 25. Pagination on Polymorphic Queries

Example:

```java
List<Payment> page = session.createQuery(
    "from Payment p " +
    "where p.status = :status " +
    "order by p.createdAt desc, p.id desc",
    Payment.class
)
.setParameter("status", PaymentStatus.CONFIRMED)
.setFirstResult(0)
.setMaxResults(20)
.getResultList();
```

Include `p.id` in `ORDER BY` for stable ordering when multiple payments share the same timestamp; sort keys must still be designed to form a total order fitting real data.

### Points to Verify per Inheritance Strategy

- `SINGLE_TABLE`: the database can apply limit/offset on a single table.
- `JOINED`: the query may need to join subtype tables before sorting/paging.
- `TABLE_PER_CLASS`: the query may need to union branches and sort/page the combined result.
- If also fetching collections, pagination can become problematic or execute in memory.
- If only a count is needed, `select count(p)` may have a different SQL plan from the entity query.

Do not measure only page 1 speed. For deep offsets and polymorphic `UNION`/`JOIN`, consider keyset pagination if filters, sorting, and libraries support it.

## 26. Common Misconceptions with `TYPE`/`TREAT`

### "`from Payment` only returns `Payment` instances"

No. With a mapped entity hierarchy, root `Payment` queries are polymorphic and return concrete subtypes.

### "Because `Payment` is abstract, it cannot be queried"

False. `@Entity abstract Payment` can still be an HQL query root. It simply cannot be instantiated as a concrete entity.

### "`TYPE(p)` returns the discriminator string"

Not as general semantics. `TYPE` is an entity type expression; a discriminator is merely one mapping/database implementation mechanism.

### "`TYPE(p) = CardPayment` is identical to Java `instanceof CardPayment`"

Not entirely. Entity type equality typically targets a specific type, whereas Java `instanceof` includes subclasses. A subtype root can query polymorphically across its inheritance branch.

### "`TREAT` is scalar conversion like `CAST`"

No. `TREAT` narrows an entity/path type to access subtype members; `CAST` converts value expressions.

### "Having `WHERE type` makes every subtype field directly accessible from the parent alias"

Do not assume the HQL alias type automatically narrows like a Java compiler. Use `treat(p as CardPayment).issuer` or a `CardPayment` root.

### "`LEFT JOIN TREAT` definitely preserves all roots even with a `WHERE` on the alias"

No. `WHERE c.issuer = ...` can eliminate rows where `c` is `NULL`. Distinguish join predicates from post-join filters.

### "Inheritance strategy only affects DDL, not queries"

False. `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` yield vastly different SQL plans for the exact same HQL.

### "You can query from `@MappedSuperclass` as an entity root"

Not in standard JPQL. `@MappedSuperclass` is not an entity query root.

### "Using `instanceof` after loading is just as efficient as `TYPE()`"

No. If the database can filter by type, loading all entities and checking in the JVM wastes SQL work, network bandwidth, and memory.

### "HQL type predicates automatically protect multi-tenant data"

No. Type predicates distinguish entity types, not authorization or tenant isolation. Tenant and security predicates must be enforced via dedicated mappings, queries, and access checks.

### "`TREAT` is always faster than querying the subtype directly"

No. Actual SQL depends on the mapping and optimizer. If a use case only needs `CardPayment`, querying the `CardPayment` root is usually clearer and easier to optimize.

## 27. Diagnosing `TYPE`/`TREAT` Queries That Misbehave

When a query returns the wrong record set, throws a parser error, or runs slowly:

1. **Verify root entity type.** Does `Payment` have `@Entity` or only `@MappedSuperclass`?
2. **Verify the hierarchy.** Which subclasses have `@Entity`, `@DiscriminatorValue`, and which inheritance strategy?
3. **Check the HQL entity name.** If a class uses `@Entity(name = "...")`, the HQL entity name differs from the Java simple class name.
4. **Distinguish exact type vs. branch.** Do you need the exact concrete type or every subclass of `CardPayment`?
5. **Check subtype fields.** Does the attribute live on `CardPayment` or another entity? Is `TREAT` needed?
6. **Read the actual SQL.** Is Hibernate using a discriminator, `JOIN`, `UNION`, or extra queries?
7. **Check `NULL` and join semantics.** Is a `WHERE` predicate accidentally dropping `LEFT JOIN` roots?
8. **Check data/migrations.** Do discriminator values in the database match mappings, or are there unmapped values?
9. **Inspect query plans and indexes.** Does the `TYPE` filter use an index? Does `JOINED` join too many tables? Does `TABLE_PER_CLASS` perform a large union?
10. **Check context and cache.** Do managed entities hold stale data? How does a query projection differ from an entity query?
11. **Check Hibernate version/dialect.** Are treated joins, Criteria `treat`, and type parameters supported in the way you are using them?
12. **Check test coverage.** Do tests cover each subtype, optional associations, and deeper subclasses?

### SQL Logging

Spring Boot example with Hibernate ORM 6:

```properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Enable detailed bind logging only in controlled environments because query parameters may contain sensitive data.

### Query Plans

Inspect `EXPLAIN`/`EXPLAIN ANALYZE` on a real database:

- Does filtering on the discriminator use an appropriate index?
- How many tables does `JOINED` join, and how many intermediate rows are produced?
- Does `TABLE_PER_CLASS` perform a large `UNION` and sort?
- Are subtype predicates pushed down into the right branches?
- Does an HQL projection avoid reading unnecessary columns/associations?

**Concise HQL does not guarantee lightweight SQL.** Entity-type queries must be evaluated alongside the mapping strategy and workload.

## 28. Practice Exercise 1: Filtering and Aggregating Multiple Subtypes

Seed data:

```text
Payment#101: CardPayment, amount=250000, CONFIRMED, issuer=VISA
Payment#102: WalletPayment, amount=90000, PENDING, provider=MOMO
Payment#103: BankTransferPayment, amount=700000, CONFIRMED
Payment#104: CardPayment, amount=180000, FAILED, issuer=MASTERCARD
```

Perform:

1. Query `from Payment p`, check the list and concrete entity classes materialized.
2. Query `from CardPayment c`.
3. Query `where type(p) = CardPayment`.
4. Query `where type(p) in (CardPayment, WalletPayment)`.
5. Use `CASE` with `type(p)` to produce type labels.
6. Use `GROUP BY type(p)` to count payment types.
7. Compare row counts and generated SQL.

### Questions

- Does having an abstract `Payment` root prevent querying?
- Why might querying from `CardPayment` not need `TREAT`?
- Do `'CARD'` as a discriminator and `CardPayment` in HQL play the same role?
- If `CardPayment` has a subclass `CreditCardPayment`, how do an exact type filter and querying from `CardPayment` differ?

## 29. Practice Exercise 2: Handling Subtype Attributes

Write a query fetching the last four digits and issuer of `CONFIRMED` card payments.

**Approach A — query subtype root:**

```hql
select c.lastFour, c.issuer
from CardPayment c
where c.status = :status
```

**Approach B — query superclass root with `TREAT`:**

```hql
select treat(p as CardPayment).lastFour,
       treat(p as CardPayment).issuer
from Payment p
where type(p) = CardPayment
  and p.status = :status
```

Compare SQL and execution plans. Under `SINGLE_TABLE`, the two may be very similar; under `JOINED` or `TABLE_PER_CLASS`, SQL shapes can differ noticeably.

**Approach C — DTO projection:** create `CardPaymentRow` to avoid returning entities to a REST controller. Compare data read with querying the entire `CardPayment`.

## 30. Practice Exercise 3: `JOIN TREAT` on Orders

Create `PurchaseOrder` with association `payment: Payment`. Seed:

```text
O-1 -> CardPayment#101
O-2 -> WalletPayment#102
O-3 -> BankTransferPayment#103
O-4 -> NULL
```

Write queries to:

1. Join all `Payment`s and filter by `p.status`.
2. Join treated `CardPayment` and select `c.lastFour`.
3. `LEFT JOIN` treated `CardPayment` and observe which orders are kept.
4. Add `WHERE c.issuer = 'VISA'` and observe how the order count changes.
5. If supported by your version, move the appropriate predicate into `ON` and observe the difference.

The objective is to understand **association target types**, **downcasting via `TREAT`**, and **the difference between `LEFT JOIN` and filtering in `WHERE`**.

## 31. Practice Exercise 4: Comparing SQL Across the Three Inheritance Strategies

Create three separate test mappings with the same business data, using:

- `InheritanceType.SINGLE_TABLE`.
- `InheritanceType.JOINED`.
- `InheritanceType.TABLE_PER_CLASS`.

Run the same set of queries:

```hql
from Payment p
where p.amount >= :minimum
```

```hql
from Payment p
where type(p) = CardPayment
```

```hql
select type(p), count(p)
from Payment p
group by type(p)
```

Observe:

- Number of tables read.
- Discriminators, `JOIN`s, or `UNION`s in SQL.
- Number of intermediate rows.
- Query plans and processing times.
- Query count/latency when fetching only one subtype.
- Pagination/sorting results by a common attribute.

Do not take H2 results as absolute conclusions for PostgreSQL/MySQL/Oracle; dialects and optimizers differ.

## 32. Self-Check Questions

1. Does `from Payment p` return `CardPayment` if `Payment` is a mapped entity root?
2. Is `@MappedSuperclass` a standard JPQL query root?
3. Does `type(p)` represent a discriminator string or an entity type?
4. Is `type(p) = CardPayment` always equivalent to Java `instanceof CardPayment` in multi-level hierarchies?
5. When querying root `Payment` while needing `CardPayment`'s `lastFour`, which construct should you use?
6. Is `treat(p as CardPayment)` the same as `cast(p.amount as String)`?
7. When should you query `from CardPayment c` directly?
8. How can `LEFT JOIN TREAT` and a `WHERE` clause on the treated alias affect `NULL` rows?
9. Does polymorphic HQL generate identical SQL on `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS`?
10. Why can `TABLE_PER_CLASS` be expensive for hierarchy-wide sorting/pagination?
11. Should you use `getClass()` on a proxy instead of `TYPE()` filtering in the DB?
12. Why is a typed DTO projection usually better for APIs than returning a full entity graph?

**Hints:** (1) yes; (2) no; (3) entity type; (4) not entirely; (5) `TREAT`; (6) no; (7) when the use case needs only that subtype; (8) `WHERE` can eliminate roots when the alias is NULL; (9) no; (10) it may require `UNION` and sorting across multiple branches; (11) no; (12) explicit payload, avoids unintended hydration/serialization.

## 33. Key Principles to Remember

1. **HQL queries mapped entity hierarchies polymorphically.** Querying from a root can return multiple concrete subtypes; the root can be an abstract entity.
2. **`TYPE()` evaluates entity types**, not discriminator string columns or Java `getClass()` on proxies.
3. **Subtype roots and exact-type equality are not identical** when hierarchies have multiple inheritance levels.
4. **`TREAT()` narrows an entity/path type** to access subtype members in `SELECT`, `WHERE`, `JOIN`, and compatible query clauses.
5. **`TREAT()` differs from `CAST()`**; one operates on entity hierarchies, while the other converts scalar values.
6. **When only one subtype is needed, querying the subtype directly is usually clearer**; when the root/association must stay typed as the parent, `TYPE` and `TREAT` express those constraints.
7. **`LEFT JOIN` and `WHERE` predicates have distinct semantics.** Conditions on a treated alias can filter out rows without a matching subtype.
8. **Inheritance mapping dictates SQL shape.** `SINGLE_TABLE` typically relies on discriminators; `JOINED` may join child tables; `TABLE_PER_CLASS` may union concrete tables.
9. **Type filtering does not replace transaction, version, or authorization controls.** Selecting the right subtype is part of query semantics, not the entire invariant.
10. **Verify with SQL logs, query plans, and integration tests.** The same HQL query can differ dramatically in performance and SQL shape across mappings, dialects, and versions.

When faced with querying multiple payment types, separate three questions: **"Do I want the whole hierarchy or just one branch?"**, **"Do I need to filter by type or access subtype attributes?"**, and **"Which tables does my inheritance mapping force the database to read?"** Choosing the right root entity, `TYPE()`, and `TREAT()` allows HQL to express business requirements accurately without loading every entity and classifying in Java.

### Official References

- [Hibernate ORM Query Language — HQL](https://docs.jboss.org/hibernate/orm/current/querylanguage/html_single/Hibernate_Query_Language.html)
- [Hibernate ORM User Guide — Inheritance](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#entity-inheritance)
- [Hibernate ORM User Guide — HQL](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#hql)
- [Hibernate ORM User Guide — Criteria](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#criteria)
- [Hibernate ORM User Guide — Bulk mutation queries](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#batch-bulk)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — CriteriaBuilder](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/criteria/criteriabuilder)
