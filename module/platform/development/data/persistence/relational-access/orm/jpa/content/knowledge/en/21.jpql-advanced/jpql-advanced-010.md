# Polymorphic Queries with `TYPE` and `TREAT`

In applications using JPA, a system sometimes has **multiple distinct entity types that share a common business model**. For example, all payment transactions have a transaction ID, an amount, and a creation timestamp, but card payments have an authorization code, bank transfers have a bank reference, and digital wallets have a provider identifier. When these types are mapped using **entity inheritance**, JPQL allows querying them polymorphically.

Two particularly important tools are:

- **`TYPE(expression)`**: inspects the **actual entity type** that an entity expression represents, commonly used to filter or classify results by subtype.
- **`TREAT(path AS Subtype)`**: **narrows the type** (*downcasts*) of an entity path in JPQL so you can access attributes/associations declared only on that subtype.

Examples:

```sql
-- Retrieve all payments whose actual entity type is CardPayment.
select p
from Payment p
where type(p) = CardPayment
```

```sql
-- Filter on an attribute that only CardPayment has.
select p
from Payment p
where treat(p as CardPayment).authorizationCode = :code
```

Both queries can return card payments, yet they **answer different questions**. `TYPE` answers "what type is this entity?", while `TREAT` answers "I want to use this expression as a subtype to access subtype fields". To use them accurately, you need to understand the inheritance structure, query result scope, SQL mapping, and semantics when an entity **does not belong to the subtype being TREATed**.

This lesson belongs to the **Advanced JPQL** section of the **Data Persistence Relational Access ORM JPA** topic. The content uses the `jakarta.persistence` namespace, and the examples apply to compatible JPA environments. Parts concerning generated SQL, syntax limits, or provider optimization behavior are presented as issues to be aware of rather than treated as an identical SQL contract across all versions of Hibernate, EclipseLink, and every RDBMS.

## 1. Why Do Polymorphic Queries Arise?

Suppose a system has three payment methods:

```text
                    Payment
              id, amount, status
                      |
        +-------------+--------------+
        |             |              |
    CardPayment  BankTransferPayment  WalletPayment
    cardBrand    bankReference        providerCode
    authCode     senderAccount        walletAccount
```

An admin page needs to view **all payments**. A bank reconciliation screen only needs **BankTransferPayment**. A card investigation report needs to filter by **authorizationCode**, an attribute that does not exist on `Payment`.

Without polymorphism support, code might be forced to run three separate queries and merge results in memory:

```java
List<CardPayment> cards = /* query card payments */;
List<BankTransferPayment> transfers = /* query transfers */;
List<WalletPayment> wallets = /* query wallets */;
// Merge and manually sort, paginate, aggregate...
```

This is error-prone: overall pagination becomes inaccurate, query limits do not apply to the entire dataset, new subtypes get missed, or common predicates have to be repeated in multiple places.

With JPA inheritance:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p order by p.id",
        Payment.class)
    .getResultList();
```

A query starting from the root entity `Payment` can return instances belonging to the matching concrete entity subclasses. This is the **default polymorphic query**. `TYPE` and `TREAT` add the ability to filter by type or access specialized fields.

## 2. Foundational Requirement: True Entity Inheritance

To learn `TYPE` and `TREAT`, we first need a hierarchy whose **superclass is an entity**:

```java
package example.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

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
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(name = "amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 30)
    private PaymentStatus status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "order_id", nullable = false)
    private PurchaseOrder order;

    protected Payment() {}

    protected Payment(BigDecimal amount, PurchaseOrder order) {
        if (amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid payment amount");
        }
        this.amount = amount;
        this.order = order;
        this.status = PaymentStatus.PENDING;
        this.createdAt = Instant.now();
    }

    public Long getId() { return id; }
    public BigDecimal getAmount() { return amount; }
    public PaymentStatus getStatus() { return status; }
    public Instant getCreatedAt() { return createdAt; }
    public PurchaseOrder getOrder() { return order; }
}
```

Related enum and relationship:

```java
package example.payment;

public enum PaymentStatus {
    PENDING, SUCCEEDED, FAILED
}
```

```java
package example.payment;

import jakarta.persistence.*;
import java.util.ArrayList;
import java.util.List;

@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<Payment> payments = new ArrayList<>();

    protected PurchaseOrder() {}

    public Long getId() { return id; }
}
```

The subtypes:

```java
package example.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "card_brand", length = 30)
    private String cardBrand;

    @Column(name = "authorization_code", length = 80)
    private String authorizationCode;

    protected CardPayment() {}

    public CardPayment(
            BigDecimal amount,
            PurchaseOrder order,
            String cardBrand,
            String authorizationCode) {
        super(amount, order);
        this.cardBrand = cardBrand;
        this.authorizationCode = authorizationCode;
    }

    public String getCardBrand() { return cardBrand; }
    public String getAuthorizationCode() { return authorizationCode; }
}
```

```java
package example.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference", length = 100)
    private String bankReference;

    @Column(name = "sender_account", length = 80)
    private String senderAccount;

    protected BankTransferPayment() {}

    public BankTransferPayment(
            BigDecimal amount,
            PurchaseOrder order,
            String reference) {
        super(amount, order);
        this.bankReference = reference;
    }

    public String getBankReference() { return bankReference; }
}
```

```java
package example.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("WALLET")
public class WalletPayment extends Payment {

    @Column(name = "provider_code", length = 50)
    private String providerCode;

    @Column(name = "wallet_account", length = 100)
    private String walletAccount;

    protected WalletPayment() {}

    public WalletPayment(
            BigDecimal amount,
            PurchaseOrder order,
            String providerCode) {
        super(amount, order);
        this.providerCode = providerCode;
    }

    public String getProviderCode() { return providerCode; }
}
```

These snippets illustrate the mapping. In a real project, you also need persistence unit configuration, JPA provider dependencies, a database, and schema generation setup. The `@Inheritance` annotation is only meaningful when the root of the hierarchy is a proper `@Entity`.

### 2.1. SQL for the `SINGLE_TABLE` Model

With the `SINGLE_TABLE` strategy, subtype data can reside in the same table:

```sql
CREATE TABLE payments (
    id                 BIGINT PRIMARY KEY,
    payment_kind       VARCHAR(30) NOT NULL,
    amount             DECIMAL(15, 2) NOT NULL,
    status             VARCHAR(30) NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    order_id           BIGINT NOT NULL,
    card_brand         VARCHAR(30),
    authorization_code VARCHAR(80),
    bank_reference     VARCHAR(100),
    sender_account     VARCHAR(80),
    provider_code      VARCHAR(50),
    wallet_account     VARCHAR(100),
    FOREIGN KEY (order_id) REFERENCES purchase_orders(id)
);
```

Sample data:

| id | payment_kind | amount | card_brand | authorization_code | bank_reference |
|---|---|---:|---|---|---|
| 10 | `CARD` | 120.00 | VISA | A-123 | NULL |
| 11 | `BANK` | 500.00 | NULL | NULL | B-456 |
| 12 | `WALLET` | 75.00 | NULL | NULL | NULL |
| 13 | `CARD` | 220.00 | MASTERCARD | A-789 | NULL |

`payment_kind` is the mapping's discriminator. The values `CARD`, `BANK`, and `WALLET` are **stored database values**, not directly JPQL entity type literals. Nullability details for specialized columns must be designed carefully in a single-table model shared by multiple subtypes.

## 3. Querying the Superclass Is Polymorphic by Default

JPQL:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p " +
        "where p.status = :status " +
        "order by p.id",
        Payment.class)
    .setParameter("status", PaymentStatus.SUCCEEDED)
    .getResultList();
```

`Payment` is the **entity root** of the hierarchy, so this query can return instances of:

```text
Payment p
  -> CardPayment
  -> BankTransferPayment
  -> WalletPayment
```

Although `Payment` is an abstract class and cannot be instantiated directly, it is still a valid entity to serve as the root of a JPQL query. The resulting `List<Payment>` can contain concrete Java subclass objects.

```java
for (Payment payment : payments) {
    System.out.println(payment.getId());
    System.out.println(payment.getAmount());
}
```

We can access common fields because `Payment` declares them. However, we cannot write:

```java
payment.getAuthorizationCode(); // Not present on Payment.
```

because `authorizationCode` belongs only to `CardPayment`. That is where `TYPE` and `TREAT` come into play.

### 3.1. Querying a Subtype

If you only need card payments and do not need the `Payment` root:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.cardBrand = :brand",
        CardPayment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

This is also valid. Querying directly from a subtype is often easier to read when **the entire query** only works with one specific type.

So when do we use `TYPE` and `TREAT`?

- **`TYPE`**: when the query starts from a common root but needs to **distinguish subtypes**, combine types, or parameterize the type.
- **`TREAT`**: when a path is typed at the root level (or an association declared against the root) but the predicate/select/join needs to access **attributes existing only on a subtype**.

## 4. What Is `TYPE`?

Common JPQL syntax:

```sql
TYPE(entity_expression)
```

Example:

```sql
select p
from Payment p
where type(p) = CardPayment
```

`TYPE(p)` returns the actual entity type information of `p` according to the JPA hierarchy. `CardPayment` on the right-hand side is an **entity type literal** (the entity name), not a string literal.

Compare:

```sql
-- Correct in the JPQL model when the entity name is CardPayment.
where type(p) = CardPayment

-- Do not use the discriminator string as an entity type literal.
where type(p) = 'CARD'
```

In `@DiscriminatorValue("CARD")`, `"CARD"` is the database value stored for the subtype; standard JPQL queries still operate on **entity types**, independent of what the discriminator column is named or which string value it holds.

### 4.1. Using `TYPE` to Check a Specific Type

```java
List<Payment> cards = em.createQuery(
        "select p from Payment p " +
        "where type(p) = CardPayment",
        Payment.class)
    .getResultList();
```

The result has the static Java type `List<Payment>` per `TypedQuery<Payment>`, while the matching entities have runtime entity types corresponding to `CardPayment`.

If you want a method whose public return type is `CardPayment`, querying directly from the subtype is usually clearer:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c",
        CardPayment.class)
    .getResultList();
```

The choice is not just about performance; it also relates to the **repository's type contract**.

### 4.2. `TYPE` Can Be Used with `IN`

```java
List<Payment> nonWallet = em.createQuery(
        "select p from Payment p " +
        "where type(p) in (CardPayment, BankTransferPayment) " +
        "order by p.createdAt desc, p.id desc",
        Payment.class)
    .getResultList();
```

This query filters for the listed set of entity types. It is useful when a report allows only certain payment channels.

Do not infer that `IN` here is a string comparison against the discriminator:

```sql
-- Not the JPQL way to write entity type literals:
where type(p) in ('CARD', 'BANK')
```

### 4.3. `TYPE` with Negated Conditions

```java
List<Payment> others = em.createQuery(
        "select p from Payment p " +
        "where type(p) <> WalletPayment",
        Payment.class)
    .getResultList();
```

This query fetches payments whose actual type is not `WalletPayment`. However, be careful when the hierarchy grows: if `CryptoPayment` is added later, the query excluding `WalletPayment` may automatically include the new type as well, even though the original report only intended cards and bank transfers.

When the business rule allows only **a finite set of subtypes**, `IN (CardPayment, BankTransferPayment)` expresses intent more clearly than `<> WalletPayment`.

## 5. `TYPE` with an Entity Type Parameter

A service does not always hardcode the subtype in the JPQL string. It might accept a payment kind from a controlled filter:

```java
public List<Payment> findByEntityType(
        EntityManager em,
        Class<? extends Payment> paymentType) {

    return em.createQuery(
            "select p from Payment p " +
            "where type(p) = :paymentType " +
            "order by p.id",
            Payment.class)
        .setParameter("paymentType", paymentType)
        .getResultList();
}
```

Example:

```java
List<Payment> cards = findByEntityType(em, CardPayment.class);
List<Payment> banks = findByEntityType(
    em, BankTransferPayment.class);
```

This is how to parameterize the **entity type value** of `TYPE` using the appropriate JPA API. You must pass a mapped Java entity class; do not pass a non-entity Java class or an arbitrary string and expect the provider to recognize it as a valid entity type.

### 5.1. Do Not Concatenate Request Class Names Directly into JPQL

Avoid:

```java
String query = "select p from Payment p where type(p) = " + userInput;
```

Doing so mixes external data into JPQL syntax, creating injection risks or broken queries. If the application needs to filter by user selection, use a whitelist:

```java
public Class<? extends Payment> resolvePaymentType(String input) {
    return switch (input) {
        case "card" -> CardPayment.class;
        case "bank" -> BankTransferPayment.class;
        case "wallet" -> WalletPayment.class;
        default -> throw new IllegalArgumentException(
            "Unsupported payment type");
    };
}
```

Then pass the resolved `Class` into a named parameter. Do not allow clients to pick any class on the classpath or any arbitrary entity name.

### 5.2. `TYPE` Is Not `Class.forName()`

`TYPE(p)` is a JPQL expression over **entity types**, not a JVM reflection API. The provider translates it into SQL conditions suitable for the inheritance strategy. Using `Class.forName(userInput)` to look up a Java class does not automatically determine which entities are authorized to be queried and does not replace validation/authorization policies.

## 6. Actual Type and Multi-Level Inheritance Rules

Suppose we also have:

```java
@Entity
@DiscriminatorValue("PREMIUM_CARD")
public class PremiumCardPayment extends CardPayment {
    private String loyaltyTier;

    protected PremiumCardPayment() {}
}
```

Hierarchy:

```text
Payment
  ├── CardPayment
  │     └── PremiumCardPayment
  ├── BankTransferPayment
  └── WalletPayment
```

Important implications:

- `from Payment p` is a **polymorphic root**: it includes concrete subtypes across the hierarchy.
- `from CardPayment c` is also polymorphic with respect to entity subtypes of `CardPayment`, if any exist.
- `TYPE(p) = CardPayment` checks the **actual entity type**; an instance whose actual type is `PremiumCardPayment` does not have `TYPE` equal to `CardPayment`.
- `TREAT(p AS CardPayment)` downcasts to `CardPayment`, so in the type model it applies to `CardPayment` instances and its subtypes such as `PremiumCardPayment`.

Do not use `TYPE(p) = CardPayment` when the business requirement is really "all payments that can be treated as CardPayment, including premium". In deep hierarchies, **exact type comparison** and **checking membership in an inheritance branch** are two distinct concepts.

A clear business-aligned solution can be querying from the subtype root:

```java
List<CardPayment> cardsIncludingPremium = em.createQuery(
        "select c from CardPayment c",
        CardPayment.class)
    .getResultList();
```

If you need to combine the `Payment` root with subtype-specific fields or multiple subtypes, use `TREAT` in a way compatible with how the provider represents type narrowing in JPQL.

## 7. What Is `TREAT`?

`TREAT` allows downcasting an entity/path expression in JPQL to a subtype:

```sql
TREAT(path_expression AS Subtype)
```

Example:

```sql
select p
from Payment p
where treat(p as CardPayment).cardBrand = :brand
```

`Payment` does not have a `cardBrand` attribute. You cannot write:

```sql
-- Invalid because p is declared with type Payment.
select p from Payment p where p.cardBrand = :brand
```

`TREAT(p AS CardPayment)` treats `p` as a `CardPayment` so JPQL can navigate further to `.cardBrand`. The WHERE predicate then keeps only rows matching the brand value.

### 7.1. `TREAT` Does Not Convert an Entity into Another Type

`TREAT` is an operation that **narrows the type of a query expression**, not:

- A command creating a new `CardPayment` from a `BankTransferPayment`.
- A migration changing the discriminator of an existing record.
- A setter mutating the Java class of an object.
- A database update instruction.

The entity retains its actual runtime type and persistence identity. You cannot turn a `"BANK"` payment into `"CARD"` with a `TREAT` expression.

### 7.2. `TREAT` Is Not a Scalar Type Cast

For example, converting a `String` to an `Integer` or casting a `BigDecimal` to a SQL string is not the purpose of `TREAT`.

```sql
-- Do not use TREAT to cast numbers to strings.
-- TREAT is for entity subtypes in inheritance mappings.
```

Some JPA providers offer dedicated scalar cast functions or `CAST` capabilities depending on API/version; do not equate them with entity inheritance downcasting.

## 8. `TREAT` Accessing Subtype-Only Attributes

Problem statement: find all payments whose authorization code equals a value provided by the reconciliation system.

JPQL:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p " +
        "where treat(p as CardPayment).authorizationCode = :code",
        Payment.class)
    .setParameter("code", "A-123")
    .getResultList();
```

Meaning:

1. Root query `Payment p` represents the hierarchy.
2. `TREAT(p AS CardPayment)` narrows the type of `p` to `CardPayment`.
3. `authorizationCode` is a persistent field belonging solely to the subtype.
4. The predicate filters payments having the matching value.

With `SINGLE_TABLE` SQL, the provider can typically use the discriminator or an equivalent expression/condition combined with the `authorization_code` column. However, do not require the application to depend on an exact SQL string unless you intentionally target a specific provider.

### 8.1. When a Subtype Field Can Be Null

Suppose a `CardPayment` has not yet received an `authorizationCode`, so the field is null.

```sql
where treat(p as CardPayment).authorizationCode = :code
```

An equality predicate does not match null under standard SQL logic. You cannot infer from **zero results** alone that the database contains no `CardPayment` rows; there may be card payments whose authorization code has not yet been issued.

If you want to find card payments that lack an authorization code:

```java
List<Payment> pendingCards = em.createQuery(
        "select p from Payment p " +
        "where type(p) = CardPayment " +
        "and treat(p as CardPayment).authorizationCode is null",
        Payment.class)
    .getResultList();
```

Here, `TYPE` explicitly states the requirement is only `CardPayment`; `TREAT` allows inspecting the subtype-specific attribute `authorizationCode` and checking for null. Combining both expressions helps avoid confusing "null because of wrong subtype" with "null because the attribute genuinely has no value yet", especially in complex `IS NULL` conditions.

### 8.2. Combining Common and Subtype-Specific Conditions

```java
List<Payment> results = em.createQuery(
        "select p from Payment p " +
        "where p.status = :status " +
        "and p.amount >= :minimum " +
        "and treat(p as CardPayment).cardBrand = :brand " +
        "order by p.createdAt desc, p.id desc",
        Payment.class)
    .setParameter("status", PaymentStatus.SUCCEEDED)
    .setParameter("minimum", new BigDecimal("100.00"))
    .setParameter("brand", "VISA")
    .getResultList();
```

The common fields `status`/`amount`/`createdAt` go through `Payment p`; the specialized field `cardBrand` goes through `TREAT`. This is a key advantage when a query combines shared data with data specific to a subtype.

## 9. Comparing `TYPE` and `TREAT` in a Table

| Criterion | `TYPE` | `TREAT` |
|---|---|---|
| Purpose | Identify/filter runtime entity type | Narrow a path down to a subtype |
| Form | `TYPE(p) = CardPayment` | `TREAT(p AS CardPayment).cardBrand` |
| Conceptual result | An entity type expression | An expression/path typed as the subtype |
| Read subtype-only attributes? | **Not directly** | **Yes** |
| Filter by entity kind? | **Yes, very explicit** | Can be used in paths/joins with type-restriction semantics |
| Accepts class parameter? | Possible with `TYPE(p) = :entityType` | `AS Subtype` must be an entity subtype name, not a regular parameter |
| Mutates class/row in DB? | No | No |
| Depends on inheritance mapping? | Yes | Yes |
| Multi-level hierarchy note? | Checks exact entity type | Downcasts to a subtype, which can also match deeper subtypes |

Quick mental model:

```text
TYPE = "Which actual type is this entity?"
TREAT = "Allow navigating the path as which subtype?"
```

Java example for conceptual comparison:

```java
if (payment instanceof CardPayment card) {
    System.out.println(card.getCardBrand());
}
```

In Java, `instanceof` followed by pattern binding/casting enables subtype access. In JPQL, `TYPE` and `TREAT` express a similar idea **at the database query layer**, before loading objects into the application. Even so, the two systems do not share identical syntax or semantics: `TYPE` compares exact entity types; `TREAT` participates in JPQL query-path and join rules.

## 10. `TYPE` on an Entity Association

The query root does not have to be `Payment`. If `PurchaseOrder` contains:

```java
@OneToMany(mappedBy = "order")
private List<Payment> payments = new ArrayList<>();
```

we can filter by the subtype of associated payments.

### 10.1. Querying Orders with at Least One CardPayment

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "join o.payments p " +
        "where type(p) = CardPayment",
        PurchaseOrder.class)
    .getResultList();
```

`JOIN o.payments p` traverses the association and binds alias `p` of type `Payment`. `TYPE(p)` checks the actual entity type of each payment.

**Why `DISTINCT`?** An order can have multiple card payments, so a SQL JOIN can produce multiple rows for the same order. `select distinct o` expresses "each order appears once", rather than one result row per payment.

### 10.2. Querying Orders with a Transfer by Bank Reference

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "join o.payments p " +
        "where type(p) = BankTransferPayment " +
        "and treat(p as BankTransferPayment).bankReference = :ref",
        PurchaseOrder.class)
    .setParameter("ref", "B-456")
    .getResultList();
```

This query combines `TYPE` and `TREAT`:

- `TYPE(p)` filters for the required subtype.
- `TREAT(p AS BankTransferPayment).bankReference` accesses the subtype-only field.
- `DISTINCT` prevents duplicate root orders when multiple payments satisfy the condition.

If you only need to return the payments and not the root order, you can simplify by querying `BankTransferPayment` directly.

## 11. `JOIN TREAT`: Narrowing an Association Directly in the JOIN

A very useful advanced JPQL syntax is the **treat join**:

```sql
join treat(o.payments as CardPayment) card
```

Idea: the association `o.payments` is declared as `List<Payment>`. In this query, we only care about elements that can be treated as `CardPayment`, and the alias `card` carries the subtype type.

Example:

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "join treat(o.payments as CardPayment) card " +
        "where card.cardBrand = :brand",
        PurchaseOrder.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

Key points to understand:

1. `o.payments` is an association to the base entity `Payment`.
2. `TREAT(... AS CardPayment)` narrows the association path.
3. `card` is a join alias typed as the subtype so `cardBrand` can be accessed.
4. An inner join keeps only orders that have a matching joined element.
5. `DISTINCT` is used because an order can have multiple card payments.

Compare with writing `TYPE` and `TREAT` separately:

```sql
select distinct o
from PurchaseOrder o
join o.payments p
where type(p) = CardPayment
  and treat(p as CardPayment).cardBrand = :brand
```

Both forms can express the same requirement for simple hierarchies, though you should not assume providers always generate identical SQL or that all subtype/`LEFT JOIN` combinations behave identically across provider versions. For complex queries, verify semantics and SQL against your target environment during integration testing.

### 11.1. Not Every Collection Can Be Downcast

`TREAT(o.payments AS CardPayment)` is only valid when the element type of `o.payments` is a base entity of which `CardPayment` is genuinely a subtype. If the association is `List<String>` or `List<PaymentMethodCode>` (an enum), you cannot use `TREAT` to turn strings or enums into entity subtypes.

### 11.2. Use a Join Alias to Avoid Repeating Expressions

Avoid making a query verbose by repeatedly writing:

```sql
treat(p as CardPayment).cardBrand
treat(p as CardPayment).authorizationCode
treat(p as CardPayment).someOtherField
```

when a clear treat join can provide an alias:

```sql
join treat(o.payments as CardPayment) card
where card.cardBrand = :brand
  and card.authorizationCode = :code
```

An alias makes the query easier to read and lets readers see the specialized type right in the `FROM`/`JOIN` clause.

## 12. INNER JOIN and LEFT JOIN with `TREAT`

When querying over an association, the JOIN type affects cardinality:

- **INNER JOIN**: keeps only roots that have matching association rows.
- **LEFT JOIN**: allows keeping roots even when no association row matches the JOIN condition, though WHERE predicates on the alias can still filter those roots out.

Example:

```sql
select o
from PurchaseOrder o
left join treat(o.payments as CardPayment) card
```

The idea is to allow keeping orders that have no card payments. However, if you add:

```sql
where card.cardBrand = :brand
```

then orders where `card` is null do not satisfy the predicate, and the result typically resembles an inner join in terms of kept roots.

### 12.1. To Keep Orders Without Card Payments, Be Explicit

An expression like:

```sql
where card.id is null
```

can be used in left-join cases to find roots with no matching joined element. However, **the join condition and how TREAT is interpreted** must be verified against the actual query, especially when an inheritance strategy spans multiple tables and the query has additional predicates.

For the problem "orders without a CardPayment", an approach that is often easier to reason about and less dependent on JOIN optimization is `NOT EXISTS`:

```java
List<PurchaseOrder> withoutCards = em.createQuery(
        "select o from PurchaseOrder o " +
        "where not exists (" +
        "  select p.id from Payment p " +
        "  where p.order = o and type(p) = CardPayment" +
        ")",
        PurchaseOrder.class)
    .getResultList();
```

This combines a subquery with `TYPE` to express **the non-existence of a payment of a specific subtype** without relying on how `LEFT JOIN TREAT` filters its alias.

### 12.2. `ON` in a JOIN vs. `WHERE` Are Not the Same

When outer rows must be preserved, the difference between filtering in `JOIN ON` and filtering in `WHERE` is critical.

Conceptual example:

```sql
left join o.payments p on type(p) = CardPayment
```

versus:

```sql
left join o.payments p
where type(p) = CardPayment
```

The `WHERE` clause can eliminate roots that have no matching payment; `ON` controls join matching and preserves outer roots according to left join semantics. Specific combinations of `TREAT`, `ON`, and aliases should be chosen so that "presence/absence of elements" is clearly stated and portable under your Jakarta Persistence version.

## 13. Filtering by Exact Type vs. Downcastability

In a simple hierarchy with only three concrete subtypes, `TYPE(p) = CardPayment` and querying `CardPayment` directly may return the same set of card entities. However, once a deeper subtype like `PremiumCardPayment` is added, you must distinguish:

```text
                 Payment
                    |
              CardPayment
                    |
           PremiumCardPayment
```

Scenarios:

1. **Exact type CardPayment only**, excluding `PremiumCardPayment`: requires an exact type check.
2. **All payments in the CardPayment branch**, including `PremiumCardPayment`: polymorphic query from `CardPayment` or appropriate downcast.
3. **Any Payment with a matching cardBrand field**, where the field exists only on `CardPayment` and its subtypes: `TREAT` can be used.

### 13.1. Filtering for an Exact Subtype in a Branch

```java
List<Payment> onlyBaseCard = em.createQuery(
        "select p from Payment p " +
        "where type(p) = CardPayment",
        Payment.class)
    .getResultList();
```

### 13.2. Needing the Entire Branch

```java
List<CardPayment> allCardFamily = em.createQuery(
        "select c from CardPayment c",
        CardPayment.class)
    .getResultList();
```

Or, when the query root must be `Payment` because there are many common conditions:

```java
List<Payment> allCardFamily = em.createQuery(
        "select p from Payment p " +
        "where treat(p as CardPayment).cardBrand = :brand",
        Payment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

The second approach expresses **a predicate on a subtype attribute** rather than a general kind check. If you want "all CardPayments even when cardBrand is null", a polymorphic query directly from `CardPayment` is usually clearer.

## 14. `TYPE` in SELECT and Grouping

Beyond `WHERE`, the `TYPE` expression can be used to retrieve entity type information.

Example:

```java
List<Class> types = em.createQuery(
        "select type(p) from Payment p",
        Class.class)
    .getResultList();
```

The value of a `type` expression is the entity type; the application receives the mapped Java class information of the entity. When formatting API responses, you usually should not return a raw `Class` object to clients; convert it into a stable business enum/string.

### 14.1. Returning Client-Friendly Labels

Example:

```java
public String toApiPaymentKind(Class<?> entityType) {
    if (entityType == CardPayment.class) return "card";
    if (entityType == BankTransferPayment.class) return "bank";
    if (entityType == WalletPayment.class) return "wallet";
    return "other";
}
```

When the hierarchy has deep subtypes, decide between `==` (exact class) and `isAssignableFrom` (same inheritance branch) based on business rules; do not accidentally mix the two concepts.

### 14.2. Aggregating by Entity Type

A common requirement is counting payments by type. You might consider:

```sql
select type(p), count(p)
from Payment p
group by type(p)
```

With providers/JPQL versions that support grouping by an entity type expression, this query returns each group corresponding to a type and its count. When high portability is required or provider `GROUP BY` limitations are encountered, another clear option is running separate count queries per entity type:

```java
Long cardCount = em.createQuery(
        "select count(p) from Payment p " +
        "where type(p) = CardPayment",
        Long.class)
    .getSingleResult();

Long bankCount = em.createQuery(
        "select count(p) from Payment p " +
        "where type(p) = BankTransferPayment",
        Long.class)
    .getSingleResult();
```

**Note:** `COUNT` without `GROUP BY` returns a single count result even when no entities match. For a `GROUP BY` query, the number of groups can be `0..N`, so use `getResultList()`, not `getSingleResult()`, unless constrained to exactly one group.

## 15. `TREAT` on Singular Association Paths

Not every relationship is a collection. Suppose `Refund` references any payment:

```java
@Entity
public class Refund {
    @Id
    @GeneratedValue
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    private Payment payment;

    protected Refund() {}
}
```

`Refund.payment` has static type `Payment`. If you want to find refunds for card payments with brand VISA:

```java
List<Refund> refunds = em.createQuery(
        "select r from Refund r " +
        "where treat(r.payment as CardPayment).cardBrand = :brand",
        Refund.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

Idea:

- The path `r.payment` is an association to the base entity `Payment`.
- `TREAT(r.payment AS CardPayment)` narrows the type in the query.
- We access `cardBrand` without loading every `Refund` and checking `instanceof` afterward.

If a provider/version has limitations with downcasting singular paths, you can express the query with an explicit join and `TYPE`:

```java
List<Refund> refunds = em.createQuery(
        "select r from Refund r " +
        "join r.payment p " +
        "where type(p) = CardPayment " +
        "and treat(p as CardPayment).cardBrand = :brand",
        Refund.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

Do not use `TREAT` to cast a `@ManyToOne` to a class **that does not inherit from the association's target entity**. A JPA downcast must be valid within the entity inheritance hierarchy.

## 16. `TREAT` in SELECT: Do Not Treat Non-Matching Subtypes as New Objects

Syntactically, `TREAT` can appear in places permitted by the JPA version's grammar. However, if a query directly selects a downcast expression and some root entities **are not of that subtype**, the semantics of non-matching types, `null` values, and how the provider transforms the query can be trickier than using `TREAT` in a `WHERE` clause.

Instead of trying to exploit confusing null results, write a query that states the desired set explicitly:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.cardBrand = :brand",
        CardPayment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

Or if you must use the `Payment` root, use `TYPE`/`TREAT` to filter and then project the required fields:

```java
List<String> authorizationCodes = em.createQuery(
        "select treat(p as CardPayment).authorizationCode " +
        "from Payment p " +
        "where type(p) = CardPayment " +
        "and treat(p as CardPayment).authorizationCode is not null",
        String.class)
    .getResultList();
```

This example clarifies both the **entity kind** and the **attribute condition**. If you only need the list of codes from cards, querying `CardPayment` directly is even shorter.

## 17. Choosing Entities or DTO Projections?

A polymorphic query can return managed `Payment` entities:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p " +
        "order by p.createdAt desc",
        Payment.class)
    .setMaxResults(50)
    .getResultList();
```

When preparing a REST response, you do not have to return the entire object graph. You can select a DTO with common fields:

```java
package example.api;

import java.math.BigDecimal;
import java.time.Instant;

public record PaymentRow(
    Long id,
    BigDecimal amount,
    Instant createdAt
) {}
```

```java
List<PaymentRow> rows = em.createQuery(
        "select new example.api.PaymentRow(" +
        "  p.id, p.amount, p.createdAt" +
        ") " +
        "from Payment p " +
        "where p.status = :status " +
        "order by p.createdAt desc, p.id desc",
        PaymentRow.class)
    .setParameter("status", PaymentStatus.SUCCEEDED)
    .setMaxResults(50)
    .getResultList();
```

DTOs are not managed entities. If you want a response containing **payment kind** and specialized fields, there are several designs:

- Query `TYPE` and map the entity type to an API enum/string.
- Query multiple subtypes per use case and map each subtype to a dedicated DTO.
- Use a shared DTO with optional fields, while checking null cases and avoiding exposing internal discriminators directly in the API schema.
- For dashboards showing many subtype fields, consider querying projections tailored to actual needs instead of loading the entire graph.

Do not expose Java class names or Hibernate discriminators as a public API contract if clients need a stable business code.

## 18. `TREAT` Does Not Replace `instanceof` in Java

After a polymorphic query:

```java
List<Payment> payments = em.createQuery(
        "select p from Payment p",
        Payment.class)
    .getResultList();
```

you can use Java pattern matching when processing each entity:

```java
for (Payment payment : payments) {
    if (payment instanceof CardPayment card) {
        System.out.println(card.getCardBrand());
    } else if (payment instanceof BankTransferPayment bank) {
        System.out.println(bank.getBankReference());
    }
}
```

This is **not wrong** if the application genuinely needs to load and process all payments. However, if you only want card payments or only need bank references, letting the database filter first is usually more economical:

```java
List<BankTransferPayment> transfers = em.createQuery(
        "select p from BankTransferPayment p " +
        "where p.bankReference = :ref",
        BankTransferPayment.class)
    .setParameter("ref", "B-456")
    .getResultList();
```

`TYPE`/`TREAT` handle data selection **at the JPQL/database layer**; `instanceof` handles logic on objects **already brought into the JVM**. Choose where processing happens based on data volume and actual work.

### 18.1. Proxies and Java Classes

A lazy managed association may be represented by a proxy or another provider lazy-loading mechanism. When debugging, `payment.getClass()` is not always the most portable way to deduce the entity subtype, because the provider may use proxy/bytecode-enhanced classes.

In JPQL, `TYPE(p)` is based on **the entity type in the persistence model**, not on inspecting the bytecode class name of a proxy held in a Java variable. Do not build queries by comparing `getClass().getSimpleName()` strings with discriminator names.

## 19. `@MappedSuperclass` Is Not a Polymorphic Query Root

A common mistake is equating Java inheritance with JPA entity inheritance.

Example:

```java
@MappedSuperclass
public abstract class AuditedRecord {
    private Instant createdAt;
}
```

```java
@Entity
public class Product extends AuditedRecord {
    @Id
    private Long id;
}

@Entity
public class Invoice extends AuditedRecord {
    @Id
    private Long id;
}
```

`AuditedRecord` is a mapped superclass: attribute mappings can be inherited by entity subclasses, but it **is not itself an entity** and has no polymorphic query root such as:

```sql
-- Invalid as an entity query root when AuditedRecord is only @MappedSuperclass:
select a from AuditedRecord a
```

Because there is no entity hierarchy rooted at `AuditedRecord`, you cannot automatically use `TYPE(a)` or `TREAT(a AS Product)` to query every entity extending that Java class.

If the business requirement genuinely demands polymorphic queries via a base type, design the base type as an `@Entity` and choose an appropriate inheritance strategy, or write separate queries for entities that do not belong to the same hierarchy.

### 19.1. Java Interfaces Are Not Automatically Entity Hierarchies

Suppose `CardPayment` and `BankTransferPayment` both implement:

```java
public interface Chargeable {
    BigDecimal getAmount();
}
```

This does not automatically allow:

```sql
select c from Chargeable c
```

because `Chargeable` is a Java interface, not the entity name of a hierarchy. Some providers offer proprietary utilities for querying interfaces, but those are not standard JPQL rules replacing entity inheritance.

## 20. Three Inheritance Strategies Affect Provider SQL Generation

JPA defines three common entity inheritance strategies:

1. `SINGLE_TABLE`
2. `JOINED`
3. `TABLE_PER_CLASS`

`TYPE` and `TREAT` are **JPQL-level expressions**, while how the provider lowers them to SQL varies with the schema.

### 20.1. `SINGLE_TABLE`

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_kind")
public abstract class Payment { ... }
```

Characteristics:

- One table holds common state and subtype columns.
- Usually includes a discriminator identifying each row's entity kind.
- `TYPE` can be translated into a predicate on the discriminator.
- `TREAT` reads specialized columns in the same table (combined with appropriate type conditions).
- Columns specific to one subtype generally need to allow nulls for rows of other subtypes.

**Conceptual SQL**:

```sql
SELECT id, amount, status
FROM payments
WHERE payment_kind = 'CARD';
```

Do not assume this illustrative SQL is the exact SQL every JPA provider generates; providers may also include version columns, discriminators, or other expressions.

### 20.2. `JOINED`

Change the mapping:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment { ... }
```

The schema might look like:

```text
payments(id PK, amount, status, ...)
card_payments(id PK/FK -> payments.id, card_brand, authorization_code)
bank_transfer_payments(id PK/FK -> payments.id, bank_reference)
wallet_payments(id PK/FK -> payments.id, provider_code)
```

When querying `from Payment p`, the provider needs to determine the runtime subtype and may have to JOIN subtype tables or use a discriminator if configured. `TREAT(p AS CardPayment).cardBrand` may require accessing `card_payments`.

Conceptual SQL:

```sql
SELECT p.id, p.amount, c.card_brand
FROM payments p
JOIN card_payments c ON c.id = p.id
WHERE c.card_brand = ?;
```

**Not every query needs to JOIN all subtype tables**. The provider may optimize based on accessed attributes, fetch strategies, and hierarchy metadata. Still, be aware that `TREAT` with `JOINED` can make inheritance queries more complex than reading only base fields.

### 20.3. `TABLE_PER_CLASS`

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment { ... }
```

Each concrete subclass has its own table containing the required inherited columns. A polymorphic query on the base type may need to combine data from multiple tables, typically via SQL `UNION` or an equivalent plan.

Illustrative SQL:

```sql
SELECT id, amount, 'CARD' AS payment_kind
FROM card_payments
UNION ALL
SELECT id, amount, 'BANK' AS payment_kind
FROM bank_transfer_payments;
```

This example only illustrates combining two subtypes; a real system also includes wallets and requires compatible columns/result types, with the provider deciding the exact query.

### 20.4. Design Matrix

| Criterion | `SINGLE_TABLE` | `JOINED` | `TABLE_PER_CLASS` |
|---|---|---|---|
| Hierarchy state storage | One table | Base table + subtype tables | Separate table per concrete class |
| Polymorphic root query | Usually convenient | May require JOINs | May require UNION |
| `TYPE` | Usually uses discriminator | Depends on discriminator/join strategy | Depends on table branch/type mapping |
| `TREAT` for subtype fields | Column in shared table | JOIN to subtype table | Predicate on subtype branch/table |
| Subtype field constraints | Must manage many nullable columns | Can be placed on subtype tables | Placed individually per concrete table |
| Trade-offs | Wide table and many nulls | Many joins | Complex polymorphic queries and ID/constraints |

Do not choose an inheritance strategy merely to make one `TYPE` expression simpler. The decision must account for schema, data volume, write patterns, query patterns, data constraints, and hierarchy evolution.

## 21. `TYPE` and Discriminators: Two Different Abstraction Levels

An easy point of confusion:

```java
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {}
```

Yet JPQL uses:

```sql
where type(p) = CardPayment
```

rather than:

```sql
where p.payment_kind = 'CARD'
```

Reasons:

- `payment_kind` is a physical database column, not necessarily a persistent Java attribute on `Payment`.
- `TYPE` is a query-language expression, leaving it to the provider to resolve how the entity type is identified.
- `@DiscriminatorValue` can change during a migration while the business meaning of `CardPayment` stays the same.
- `JOINED` or `TABLE_PER_CLASS` might not rely on the same discriminator column mechanism as `SINGLE_TABLE`.

Attempting to map the discriminator column directly as a mutable entity field can create conflicts between the provider-managed inheritance discriminator and application-modified values. Never design a business flow around "updating the discriminator field so the entity changes class".

### 21.1. Should Entity Names Differ from Class Names?

You can declare:

```java
@Entity(name = "CardCharge")
@DiscriminatorValue("CARD")
public class CardPayment extends Payment { ... }
```

In that case, the entity name used in JPQL is `CardCharge`, not necessarily `CardPayment`:

```sql
select p from Payment p where type(p) = CardCharge
```

At the same time, the Java class parameter remains `CardPayment.class` because that is the actual entity class. This is why it is important to distinguish **entity name**, **Java class name**, and **discriminator value**.

## 22. Combining `TYPE`, `TREAT`, and Dynamic Conditions

A payment search endpoint might receive:

```text
status = SUCCEEDED
paymentKind = card | bank | wallet | all
cardBrand = VISA (optional)
bankReference = B-456 (optional)
```

Do not write one giant JPQL string containing every subtype field and try passing null parameters for all of them. Instead, choose the query shape according to the active filters.

### 22.1. Filtering by Kind Only

```java
public List<Payment> filterByKind(
        EntityManager em, Class<? extends Payment> type) {

    return em.createQuery(
            "select p from Payment p " +
            "where type(p) = :type " +
            "order by p.createdAt desc, p.id desc",
            Payment.class)
        .setParameter("type", type)
        .setMaxResults(100)
        .getResultList();
}
```

If the filter is `"all"`, use a separate query **without the `TYPE` condition**, rather than assuming a null class parameter means "every type".

### 22.2. Filtering by a Card-Specific Attribute

```java
public List<Payment> filterCardsByBrand(
        EntityManager em, String brand) {

    return em.createQuery(
            "select p from Payment p " +
            "where treat(p as CardPayment).cardBrand = :brand " +
            "order by p.id",
            Payment.class)
        .setParameter("brand", brand)
        .getResultList();
}
```

Or query `CardPayment` directly if the service returns that exact type.

### 22.3. Filtering Multiple Subtypes with OR

```java
List<Payment> matches = em.createQuery(
        "select p from Payment p " +
        "where (type(p) = CardPayment " +
        "       and treat(p as CardPayment).authorizationCode = :cardCode) " +
        "   or (type(p) = BankTransferPayment " +
        "       and treat(p as BankTransferPayment).bankReference = :bankRef) " +
        "order by p.id",
        Payment.class)
    .setParameter("cardCode", "A-123")
    .setParameter("bankRef", "B-456")
    .getResultList();
```

This syntax expresses **two separate conditional branches**, each restricting the type and reading a subtype field. If the hierarchy includes `PremiumCardPayment`, the condition `TYPE(p) = CardPayment` can exclude it; choose carefully between "exact type" and "belongs to branch" per business rules.

### 22.4. Should Complex Queries Use the Criteria API?

When there are many optional filters and you want to avoid concatenating JPQL strings, the Criteria API can help construct structured predicates. However, the Criteria API does not remove the need to accurately understand entity inheritance, type narrowing, and cardinality; it only changes how the query is expressed.

## 23. `TYPE` and `TREAT` in the Criteria API

JPQL has corresponding operations in the Criteria API.

### 23.1. Checking Entity Type

```java
import jakarta.persistence.criteria.*;

CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Payment> cq = cb.createQuery(Payment.class);
Root<Payment> payment = cq.from(Payment.class);

cq.select(payment)
  .where(cb.equal(payment.type(), CardPayment.class));

List<Payment> cards = em.createQuery(cq).getResultList();
```

`payment.type()` represents the entity type expression in the Criteria API. Comparing it with `CardPayment.class` corresponds conceptually to:

```sql
where TYPE(p) = CardPayment
```

### 23.2. Narrowing a Root with `CriteriaBuilder.treat`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<Payment> cq = cb.createQuery(Payment.class);
Root<Payment> root = cq.from(Payment.class);

Root<CardPayment> card = cb.treat(root, CardPayment.class);

cq.select(root)
  .where(cb.equal(card.get("cardBrand"), "VISA"));

List<Payment> cards = em.createQuery(cq).getResultList();
```

`cb.treat(root, CardPayment.class)` represents downcasting the root to access `cardBrand`, corresponding conceptually to JPQL:

```sql
where treat(p as CardPayment).cardBrand = :brand
```

### 23.3. Narrowing a JOIN with `CriteriaBuilder.treat`

```java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<PurchaseOrder> cq =
    cb.createQuery(PurchaseOrder.class);

Root<PurchaseOrder> order = cq.from(PurchaseOrder.class);
Join<PurchaseOrder, Payment> payment =
    order.join("payments", JoinType.INNER);

Join<PurchaseOrder, CardPayment> card =
    cb.treat(payment, CardPayment.class);

cq.select(order)
  .distinct(true)
  .where(cb.equal(card.get("cardBrand"), "VISA"));

List<PurchaseOrder> orders = em.createQuery(cq).getResultList();
```

This illustrates a Criteria join-based treat; the concrete syntax can also be expressed with a typed metamodel if the project generates the JPA static metamodel instead of using `"payments"` and `"cardBrand"` strings. Some providers have limitations with `treat` on joins or multiple aliases; in production systems, test critical inheritance queries on the target provider and database.

### 23.4. Choosing Between JPQL and Criteria

| Criterion | JPQL | Criteria API |
|---|---|---|
| Readability for static queries | Usually clear, SQL-like | More verbose |
| Dynamic filtering with many conditions | Requires deliberate query building | Builds predicates flexibly |
| Entity type check | `TYPE(p)` | `Path.type()` / `Root.type()` |
| Subtype downcast | `TREAT(... AS Subtype)` | `CriteriaBuilder.treat(...)` |
| Ease of inspecting query logic | Query string | Object query structure |
| Portability | Depends on JPQL version/provider support | Also depends on implementation/version for special operations |

Do not choose Criteria just to "make queries faster": both are ways to describe a query, and the provider still decides the SQL and execution plan.

## 24. Repository Patterns for Polymorphic Queries

A repository can be structured into three clear API groups.

### 24.1. General Payment List

```java
public List<Payment> findAllSuccessful(
        EntityManager em, int max) {

    if (max < 1 || max > 500) {
        throw new IllegalArgumentException("Invalid max");
    }

    return em.createQuery(
            "select p from Payment p " +
            "where p.status = :status " +
            "order by p.createdAt desc, p.id desc",
            Payment.class)
        .setParameter("status", PaymentStatus.SUCCEEDED)
        .setMaxResults(max)
        .getResultList();
}
```

`Payment` is a polymorphic query root, so results can include multiple subtypes.

### 24.2. Specific Subtype List

```java
public List<BankTransferPayment> findBankTransfers(
        EntityManager em, String reference) {

    return em.createQuery(
            "select p from BankTransferPayment p " +
            "where p.bankReference = :reference",
            BankTransferPayment.class)
        .setParameter("reference", reference)
        .getResultList();
}
```

If the entire use case belongs to one subtype, querying that subtype directly avoids needing `TYPE`/`TREAT`.

### 24.3. Common Root Query with Flexible Subtype Filter

```java
public List<Payment> findByType(
        EntityManager em,
        Class<? extends Payment> type) {

    return em.createQuery(
            "select p from Payment p " +
            "where type(p) = :entityType",
            Payment.class)
        .setParameter("entityType", type)
        .getResultList();
}
```

This is where `TYPE` shines: one shared query handles multiple entity type choices.

### 24.4. Common Root Query Filtering a Subtype Field

```java
public List<Payment> findByAuthorization(
        EntityManager em, String authorizationCode) {

    return em.createQuery(
            "select p from Payment p " +
            "where treat(p as CardPayment).authorizationCode = :code",
            Payment.class)
        .setParameter("code", authorizationCode)
        .getResultList();
}
```

This is where `TREAT` enables querying at the common root level while inspecting a subtype attribute.

### 24.5. Understanding Cardinality

If `authorizationCode` is unique per business rules, the repository may return `Optional<CardPayment>` or expect a single result. However, `TYPE`/`TREAT` **do not create a unique constraint on their own**; uniqueness must be enforced in the database within the proper tenant/provider scope.

If an authorization code is only unique per bank/processor, the query must include the corresponding processor condition and the schema must define the unique constraint with the proper scope. Do not call `getSingleResult()` for a predicate that can realistically match multiple card payments.

## 25. Pagination in Polymorphic Queries

An admin table holds millions of payments across multiple subtypes. Avoid:

```java
List<Payment> all = em.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
// Then filtering with instanceof and calling subList in Java.
```

Instead, filter and paginate directly in JPQL:

```java
public List<Payment> pageByType(
        EntityManager em,
        Class<? extends Payment> type,
        int offset,
        int size) {

    if (offset < 0 || size < 1 || size > 200) {
        throw new IllegalArgumentException("Invalid page");
    }

    return em.createQuery(
            "select p from Payment p " +
            "where type(p) = :type " +
            "order by p.createdAt desc, p.id desc",
            Payment.class)
        .setParameter("type", type)
        .setFirstResult(offset)
        .setMaxResults(size)
        .getResultList();
}
```

`ORDER BY` includes the `id` tie-breaker to reduce instability when multiple payments share the same `createdAt`. For very large datasets and deep pages, keyset pagination can be more efficient than offsets:

```java
List<Payment> nextPage = em.createQuery(
        "select p from Payment p " +
        "where type(p) = :type " +
        "and p.id > :lastId " +
        "order by p.id",
        Payment.class)
    .setParameter("type", CardPayment.class)
    .setParameter("lastId", lastSeenId)
    .setMaxResults(100)
    .getResultList();
```

This keyset example uses ascending ID for simplicity. If you need `createdAt DESC, id DESC` sorting, the keyset condition must account for **both values**; you cannot use only `id > :lastId` and preserve the composite order.

### 25.1. `JOIN TREAT` and Duplicate Roots

If an order has three matching `CardPayment` rows, the query:

```sql
select o
from PurchaseOrder o
join treat(o.payments as CardPayment) card
where card.cardBrand = :brand
```

can produce multiple join rows for the same order. If you need each order once, `select distinct o` is essential.

**Do not paginate a large collection fetch join like a normal parent query** without understanding SQL row multiplication and provider limitations; there is a risk of in-memory pagination or incorrect actual root counts. Typically, you paginate parent IDs first and then fetch related data separately in batches.

## 26. Performance of `TYPE` and `TREAT`

You cannot conclude that `TYPE` is always faster than `TREAT` or vice versa without inspecting the inheritance strategy and SQL.

### 26.1. With `SINGLE_TABLE`

A type filter can become a condition on the discriminator:

```sql
SELECT p.id, p.amount
FROM payments p
WHERE p.payment_kind = 'CARD'
  AND p.status = 'SUCCEEDED';
```

If reports mainly filter by type, status, and createdAt, an appropriate index can help:

```sql
CREATE INDEX idx_payments_kind_status_created
ON payments(payment_kind, status, created_at);
```

This is only an example index; actual index effectiveness depends on selectivity, table size, sort direction, RDBMS, and the execution plan. Do not create indexes purely because `TYPE` appears in JPQL without measuring the workload.

### 26.2. With `JOINED`

Using `TREAT` to read subtype fields can force SQL to JOIN subtype tables. If a query requests multiple specialized fields from multiple subtypes, the number of joins can grow and complicate the query.

One option is querying the subtype directly instead of the root:

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c where c.cardBrand = :brand",
        CardPayment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

This can yield simpler SQL when the service only cares about `CardPayment`, though you should not claim it is **always** faster: the provider, joins, indexes, and fetch plan decide.

### 26.3. With `TABLE_PER_CLASS`

A polymorphic root query can generate a `UNION` across multiple subclass tables. As the number of subtypes grows, querying all of them can be expensive. A `TYPE` filter may give the provider an opportunity to prune branches, though the actual optimization level is not guaranteed by Java syntax.

### 26.4. Measure Instead of Guessing

When optimizing:

1. Enable SQL logging in dev/test environments.
2. Inspect the actual SQL generated for `TYPE` and `TREAT`.
3. Use the database's `EXPLAIN`/execution plan.
4. Check row counts, joins, sorts, indexes, and statement counts.
5. Compare base-entity queries against direct subtype queries.
6. Measure persistence context memory when returning managed entities.
7. Use DTO projections when dirty checking is unnecessary.

When a query is slow, do not immediately switch to Java `instanceof` and load every record. Usually the issue lies in the SQL plan, indexes, fetch strategy, or result limits.

## 27. Jakarta Persistence Version and Provider Compatibility

`TYPE` and `TREAT` are JPQL/JPA concepts, not proprietary Hibernate HQL function names. However, **supported syntax scope, handling of treat joins, aliases, outer joins, and SQL plans** can differ across provider versions.

Practical guidelines:

- Use `jakarta.persistence` for modern Jakarta Persistence projects; older JPA 2.x projects use `javax.persistence`.
- Check the actual API/JPA version your project depends on rather than reading only documentation for the latest release.
- Use standard `TYPE(p)` and `TREAT(path AS Subtype)` syntax instead of HQL extensions when portability matters.
- For important queries using `JOIN TREAT`, `LEFT JOIN TREAT`, or multiple inheritance levels, run integration tests against the target provider and database.
- Do not rely on exact SQL strings generated by Hibernate/EclipseLink when the business logic only needs standard JPQL results.
- If provider-specific annotations or hints are used, document them clearly as extensions rather than treating them as portable Jakarta Persistence features.

### 27.1. Hibernate HQL Extensions Differ from JPQL

Hibernate HQL may support additional proprietary syntax and built-in functions. Do not take a working HQL syntax and assume it is portable across every Jakarta Persistence provider.

For instance, `TYPE` is the proper expression for checking entity types in JPQL. If you encounter legacy code using special property names or Hibernate-specific syntax to read a discriminator, consider expressing it with `TYPE` when portability is needed.

### 27.2. Entity Inheritance Does Not Mean Database Inheritance

JPA's `@Inheritance` is a mapping from a **Java entity hierarchy** to relational tables. It does not require the database to have an independent table inheritance mechanism like some DBMSs support. `TYPE` and `TREAT` rely on JPA entity metadata, not on an RDBMS-specific inheritance operator.

## 28. Common Mistakes with `TYPE` and `TREAT`

| Symptom | Common Cause | Resolution |
|---|---|---|
| JPQL reports unknown entity in `TYPE(p) = CardPayment` | Entity name does not match Java class name due to `@Entity(name=...)` or unregistered entity | Use the actual entity name; check the persistence unit |
| `TYPE(p) = 'CARD'` fails or returns wrong results | Comparing entity type with a discriminator string | Use `TYPE(p) = CardPayment` |
| `p.cardBrand` is invalid when `p` is `Payment` | Base entity does not declare the field | Use `TREAT(p AS CardPayment).cardBrand` or query the subtype |
| `TREAT` query returns no results | No matching subtype or field filter does not match | Check hierarchy, data, and `WHERE` |
| Missing `PremiumCardPayment` | Used `TYPE(p) = CardPayment` when the whole inheritance branch was needed | Query from `CardPayment` or express branch semantics |
| Newly added subtype appears in `TYPE <> WalletPayment` | Negated condition implicitly includes new types | Use a whitelist `TYPE IN (...)` |
| `LEFT JOIN TREAT` does not preserve orders as expected | `WHERE` filters out null aliases, or complex treat join semantics | Review `ON/WHERE` and use `EXISTS/NOT EXISTS` when appropriate |
| Duplicate orders after JOIN | One order has multiple matching payments | `select distinct o` or `EXISTS` |
| Polymorphic query very slow on `JOINED` | Provider must JOIN subtype tables | Inspect SQL/explain; consider querying the subtype directly |
| Root query very slow on `TABLE_PER_CLASS` | Polymorphic UNION across multiple tables | Analyze plan, filters/limits, and hierarchy design |
| `TREAT` with `@MappedSuperclass` fails | Superclass is not an entity query root | Use true entity inheritance or separate queries |
| Query with type from user input fails | Input not mapped to a valid entity class | Whitelist classes/entity types |
| `ClassCastException` on results | `TypedQuery<Payment>` arbitrarily cast to a subtype | Query the subtype directly or validate runtime type |
| Wrong cardinality after `JOIN TREAT` | One root has multiple matching children | Understand join multiplicity, `DISTINCT`, and result shape |
| SQL logs lack expected discriminator column | Mapping strategy/provider does not use a single discriminator column that way | Inspect actual schema and provider SQL |

### 28.1. Mistake: Using a Discriminator Value in JPQL

```sql
-- Wrong at the entity type level:
select p from Payment p where type(p) = 'CARD'
```

Fix:

```sql
select p from Payment p where type(p) = CardPayment
```

### 28.2. Mistake: Assuming Class Name Is Always Entity Name

```java
@Entity(name = "CardCharge")
public class CardPayment extends Payment { ... }
```

The query's entity literal must use the **entity name**, i.e. `CardCharge`. `CardPayment.class` is a Java class, while `"CARD"` is the discriminator. These three names are not the same thing.

### 28.3. Mistake: Downcasting Outside the Hierarchy

```sql
-- Product does not extend Payment; this is not a valid downcast.
treat(p as Product)
```

`TREAT` only applies when the subtype is a proper entity type within the same inheritance hierarchy.

### 28.4. Mistake: Filtering Subtypes in Java After Loading the Entire Table

```java
List<Payment> all = em.createQuery(
    "select p from Payment p", Payment.class
).getResultList();

List<CardPayment> cards = all.stream()
    .filter(CardPayment.class::isInstance)
    .map(CardPayment.class::cast)
    .toList();
```

For a small dataset undergoing aggregate business processing, this may be acceptable. However, if you only need card payments from a very large table, querying the subtype directly or filtering with `TYPE`/`TREAT` avoids loading many unnecessary entities.

### 28.5. Mistake: Using `TYPE` to Access Subtype Fields

```sql
-- TYPE does not turn p into CardPayment to access cardBrand:
select p from Payment p
where type(p) = CardPayment and p.cardBrand = :brand
```

Fix using `TREAT`:

```sql
select p from Payment p
where type(p) = CardPayment
  and treat(p as CardPayment).cardBrand = :brand
```

Or query directly from the subtype:

```sql
select c from CardPayment c
where c.cardBrand = :brand
```

## 29. Real-World Case: Multi-Channel Payment Reconciliation

Suppose the accounting team needs three reports:

1. **Total amount** of all succeeded payments.
2. **List of card payments** from VISA missing an authorization code.
3. **List of orders** that have at least one bank transfer with a suspicious reference.

### 29.1. Common Report Across All Subtypes

```java
BigDecimal total = em.createQuery(
        "select sum(p.amount) from Payment p " +
        "where p.status = :status",
        BigDecimal.class)
    .setParameter("status", PaymentStatus.SUCCEEDED)
    .getSingleResult();

if (total == null) {
    total = BigDecimal.ZERO;
}
```

No `TYPE` is needed when the business rule covers **all subtypes**. That is the benefit of a polymorphic root.

### 29.2. Card Report with Specialized Attributes

```java
List<CardPayment> cards = em.createQuery(
        "select c from CardPayment c " +
        "where c.cardBrand = :brand " +
        "and c.authorizationCode is null " +
        "order by c.createdAt, c.id",
        CardPayment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

Here, querying the subtype directly is simplest. Only when part of the query uses a base alias and requires card fields do you need `TREAT`.

Goal-equivalent query from the root:

```java
List<Payment> cardsFromRoot = em.createQuery(
        "select p from Payment p " +
        "where type(p) = CardPayment " +
        "and treat(p as CardPayment).cardBrand = :brand " +
        "and treat(p as CardPayment).authorizationCode is null",
        Payment.class)
    .setParameter("brand", "VISA")
    .getResultList();
```

### 29.3. Report of Orders with Suspicious Bank References

```java
List<PurchaseOrder> orders = em.createQuery(
        "select distinct o from PurchaseOrder o " +
        "join treat(o.payments as BankTransferPayment) bank " +
        "where bank.bankReference = :reference",
        PurchaseOrder.class)
    .setParameter("reference", "B-456")
    .getResultList();
```

This is a case where `JOIN TREAT` is useful: the returned root is `PurchaseOrder`, the association is typed as `Payment`, and the predicate sits on a subtype field.

If the report also needs orders **without** transfers, design a separate query using `NOT EXISTS` and `TYPE` instead of casually changing the join to `LEFT JOIN` while keeping the same `WHERE` condition.

### 29.4. Why Not Combine Everything into One JPQL Query?

The three reports have different result shapes:

- A scalar aggregate `BigDecimal`.
- A list of `CardPayment` entities.
- A list of `PurchaseOrder` roots.

Forcing them into one overly complex query can make code hard to test and increase the risk of join multiplication. Design each query around its **purpose and result cardinality**. `TYPE`/`TREAT` are tools to express predicates accurately, not goals that must appear in every JPQL statement.

## 30. Another Real-World Case: HR with Subtypes

To see that `TYPE`/`TREAT` apply beyond payments, consider:

```text
Employee
  id, name, department
  |
  +-- FullTimeEmployee
  |       annualSalary
  |
  +-- ContractEmployee
          hourlyRate
          contractEndDate
```

Mapping:

```java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Employee {
    @Id
    private Long id;
    private String name;
}

@Entity
public class FullTimeEmployee extends Employee {
    private BigDecimal annualSalary;
}

@Entity
public class ContractEmployee extends Employee {
    private BigDecimal hourlyRate;
    private LocalDate contractEndDate;
}
```

Query all employees:

```sql
select e from Employee e
```

Query contract employees:

```sql
select e from Employee e
where type(e) = ContractEmployee
```

Query expiring contracts:

```sql
select e from Employee e
where treat(e as ContractEmployee).contractEndDate < :cutoff
```

Or:

```sql
select c from ContractEmployee c
where c.contractEndDate < :cutoff
```

If a report needs both full-time and contract employees while applying subtype-specific conditions to each, you can combine `TYPE` and `TREAT` in clearly parenthesized `OR` branches.

### 30.1. Appropriateness of Inheritance

Not every business variation should be modeled with entity subclasses. If contract types only differ in a few configuration values and change frequently, an `Employee` entity with a `ContractPolicy` association or dedicated strategy/configuration model may be easier to maintain.

`TYPE` and `TREAT` are useful **when entity inheritance is already right for the domain and persistence model**. You should not create an inheritance hierarchy just to use these two query expressions.

## 31. Hands-On Exercises

### Exercise 1 — Polymorphic Root

Given an abstract entity `Payment` and three subtypes `CardPayment`, `BankTransferPayment`, `WalletPayment`.

**Requirements:**

1. Write JPQL returning all succeeded payments ordered by `createdAt DESC` and `id DESC`.
2. Explain why the result can contain multiple Java concrete classes.
3. Explain why `TYPE` is not needed if you want all subtypes.

**Hint:**

```sql
select p from Payment p
where p.status = :status
order by p.createdAt desc, p.id desc
```

### Exercise 2 — Filtering for Exactly One Entity Type

Write JPQL to retrieve only `BankTransferPayment` from the `Payment` root.

**Hint:**

```sql
select p from Payment p
where type(p) = BankTransferPayment
```

Then write the direct query:

```sql
select b from BankTransferPayment b
```

Compare static Java result types and repository reusability.

### Exercise 3 — Using `TREAT` with Subtype Fields

Suppose `CardPayment` has `cardBrand` and `authorizationCode`. Write a query from `Payment` to find card payments with brand `VISA`.

**Hint:**

```sql
select p from Payment p
where treat(p as CardPayment).cardBrand = :brand
```

Explain why `p.cardBrand` is invalid when alias `p` has static type `Payment`.

### Exercise 4 — Separating Subtype Nulls from Field Nulls

Some `CardPayment` instances do not yet have an `authorizationCode`. Write a query to find precisely those card payments.

**Hint:**

```sql
select p from Payment p
where type(p) = CardPayment
  and treat(p as CardPayment).authorizationCode is null
```

Explain why using only `IS NULL` on a downcast path without clarifying the entity kind can cause readers to misinterpret the meaning of null data.

### Exercise 5 — `JOIN TREAT`

`PurchaseOrder` has `List<Payment> payments`. Write a query to find orders that have card payments with `authorizationCode = :code`.

**Hint:**

```sql
select distinct o
from PurchaseOrder o
join treat(o.payments as CardPayment) card
where card.authorizationCode = :code
```

Explain why `DISTINCT` is needed when an order has multiple matching card payments.

### Exercise 6 — Non-Existence of a Subtype

Write JPQL to retrieve orders that have no `WalletPayment`.

**Hint:**

```sql
select o from PurchaseOrder o
where not exists (
    select p.id from Payment p
    where p.order = o and type(p) = WalletPayment
)
```

Explain the advantage of `NOT EXISTS` here compared to writing `LEFT JOIN` and complex nullable alias conditions manually.

### Exercise 7 — Entity Name and Discriminator

Change `CardPayment` to:

```java
@Entity(name = "CardCharge")
@DiscriminatorValue("CARD")
public class CardPayment extends Payment { ... }
```

**Requirements:** write the correct entity type literal for `TYPE` and explain the three concepts:

1. `CardPayment.class`: Java class.
2. `CardCharge`: JPQL entity name.
3. `CARD`: database discriminator value.

### Exercise 8 — Multi-Level Hierarchy

Add `PremiumCardPayment extends CardPayment`.

**Requirements:** distinguish between:

- Query `TYPE(p) = CardPayment`.
- Query `FROM CardPayment c`.
- Query `TREAT(p AS CardPayment).cardBrand = :brand`.

Explain which query requires **exact runtime entity type** and which works with **the subtype branch**.

### Exercise 9 — Comparing Inheritance SQL

Map the same `Payment` hierarchy using `SINGLE_TABLE` and `JOINED` on a test database.

**Requirements:** compare the schema and SQL shape for:

```sql
select p from Payment p where type(p) = CardPayment
```

```sql
select p from Payment p
where treat(p as CardPayment).cardBrand = :brand
```

Do not assume SQL is identical between the two strategies; the goal is to understand discriminator predicates versus accessing subtype tables.

### Exercise 10 — Criteria API

Create two Criteria queries:

1. Use `root.type()` to filter `CardPayment.class`.
2. Use `cb.treat(root, CardPayment.class)` to filter `cardBrand`.

**Goal:** connect `TYPE`/`TREAT` with the Criteria API without turning Criteria into a different domain problem.

### Exercise 11 — Pagination

Query `BankTransferPayment` records with `status=SUCCEEDED`, fetching 25 results per page, ordered by `createdAt DESC` and `id DESC`.

**Requirements:** use `setFirstResult/setMaxResults`; explain why deterministic ordering is required and why you should not load all payments and filter with Java `instanceof`.

### Exercise 12 — Model Selection

A system has two invoice kinds that differ only in tax rate by country. Must you create `DomesticInvoice extends Invoice` and `ForeignInvoice extends Invoice` just to use `TYPE/TREAT`?

**Hint:** no. Determine whether the difference represents **true entity identity/behavior/inheritance** or merely policy/configuration; if it is just configuration, an association or enum/policy model may be more suitable.

## 32. Self-Check Questions

**1. Does `FROM Payment p` include subtype entities?**

Yes, it is a polymorphic query over an entity root in a hierarchy. It can return matching concrete subclasses.

**2. What is `TYPE(p)` used for?**

Determining the actual entity type of an entity expression, usually to filter or classify by subtype.

**3. Does `TYPE(p) = CardPayment` compare against the string `"CARD"`?**

No. `CardPayment` is an entity type literal; `"CARD"` is the database discriminator value in the illustrative mapping.

**4. What does `TREAT(p AS CardPayment)` do?**

Narrows an entity expression/path to the `CardPayment` subtype, enabling access to attributes declared only on that subtype.

**5. Does `TREAT` change a `BankTransferPayment` into a `CardPayment` in the DB?**

No. It only affects how the query expression is interpreted.

**6. If `Payment` does not declare `cardBrand`, can you write `p.cardBrand` in JPQL from the `Payment` root?**

No. You must query from `CardPayment` or use `TREAT` to access the specialized field.

**7. Does `TYPE(p) = CardPayment` automatically include `PremiumCardPayment extends CardPayment`?**

No. `TYPE` checks the actual entity type; an instance with runtime entity type `PremiumCardPayment` is a different type from `CardPayment`.

**8. Is `FROM CardPayment c` polymorphic with respect to subclass `PremiumCardPayment`?**

Yes, because `CardPayment` is also the entity root of an inheritance branch.

**9. Can `@MappedSuperclass` act as a root in `FROM AuditedRecord a`?**

No, if `AuditedRecord` is only a mapped superclass and not an entity.

**10. What is `JOIN TREAT(o.payments AS CardPayment) card` used for?**

Narrowing a collection association from `Payment` to `CardPayment` directly in the join, allowing use of `card.cardBrand` and subtype attributes.

**11. Why is `DISTINCT` needed when selecting orders via `JOIN payments`?**

One order may have multiple payments matching the predicate, producing multiple join rows for the same order.

**12. Does `LEFT JOIN TREAT` automatically guarantee keeping the root when `WHERE` filters an alias attribute?**

No. A predicate in `WHERE` can eliminate rows where the alias is null; you must consider join conditions and cardinality.

**13. When is querying `FROM CardPayment` directly better than `FROM Payment ... TREAT`?**

When the entire use case only deals with `CardPayment` and does not need a polymorphic alias/base relationship.

**14. Can `TREAT` cast a basic string to an entity subtype?**

No. It is an entity downcast within an inheritance hierarchy, not a scalar cast.

**15. Can `TYPE(p) = :type` bind `CardPayment.class`?**

Yes, via JPA's supported entity type parameter mechanism, provided the class is a valid mapped entity type.

**16. Should a class name from an HTTP query parameter be concatenated directly into JPQL?**

No. Use a whitelist to map business choices to permitted classes or queries.

**17. How does `SINGLE_TABLE` typically represent subtypes?**

A single table and a discriminator; `TYPE` can be translated into a discriminator predicate.

**18. Can `JOINED` cause `TREAT` to access subtype tables?**

Yes. Subtype-specific fields reside in separate tables, so the provider may need to generate corresponding JOINs.

**19. How can `TABLE_PER_CLASS` impact polymorphic query performance?**

The provider may need to combine multiple tables via `UNION` or an equivalent query plan.

**20. Does `TYPE` replace `@Version` or database unique constraints?**

No. It is a query expression, not a locking or uniqueness mechanism.

**21. Can `TYPE` be used with the Criteria API?**

Yes. `root.type()` represents the entity type expression and can be compared with an entity class.

**22. What is the Criteria API equivalent of `TREAT`?**

`CriteriaBuilder.treat(...)` with the appropriate root/join/path.

**23. Should Java `instanceof` be used to filter millions of loaded entities if the DB can do it?**

Generally no. Filter in the query, paginate, and use projections to reduce transferred data and managed objects.

**24. If a new subtype is added, what happens to `TYPE(p) <> WalletPayment`?**

It may include the new subtype, so an `IN(...)` whitelist is more appropriate when the business rule only permits the listed types.

**25. Why must performance not be inferred solely from `TYPE/TREAT` syntax?**

Because SQL depends on inheritance strategy, provider, indexes, joins, data distribution, fetch plan, and execution plan.

## 33. Polymorphic Query Design Principles

When reading business requirements, ask yourself in sequence:

1. **Is the model true entity inheritance?** If the superclass is only `@MappedSuperclass`, JPQL cannot query it as an entity root.
2. **Are all subtypes needed?** If yes, querying the base entity is usually enough.
3. **Is one fixed subtype needed?** If yes, querying that subtype directly is usually easiest to read.
4. **Do you need to filter by entity type under a common condition?** `TYPE` is the right expression.
5. **Do you need subtype-only fields/associations in the same query?** `TREAT` provides downcasting.
6. **Are you querying from a parent with an association to the base entity?** `JOIN TREAT` or a `JOIN` followed by `TYPE`/`TREAT` may fit.
7. **Is there a multi-level hierarchy?** Distinguish between comparing exact runtime types and querying an entire subtype branch.
8. **Are there outer joins or null checks?** Watch out for the difference between `JOIN ON`, `WHERE`, `EXISTS`, and `NOT EXISTS`.
9. **Are there duplicate roots from collection joins?** Consider `DISTINCT` and the right result shape.
10. **Are pagination or DTOs needed to reduce data?** Do not load an entire hierarchy just to filter in Java.
11. **Which SQL does the inheritance strategy produce?** `SINGLE_TABLE`, `JOINED`, and `TABLE_PER_CLASS` have very different trade-offs.
12. **Are you relying on provider extensions?** Verify support for complex treat joins, especially when running across multiple providers.

These questions help separate **business meaning**, **JPQL semantics**, and **SQL cost** into three distinct layers. A short query that picks the wrong type or wrong cardinality can be riskier than a longer, explicit one.

## 34. Summary

**JPQL is an entity query language with polymorphism support.** When the base class is mapped as an `@Entity` in an inheritance hierarchy, `FROM BaseEntity` queries can return concrete subclasses without writing separate queries and merging results in Java.

Two key expressions:

- **`TYPE(p)`** reveals the **actual entity type** of expression `p`; used to filter by class, match `IN` multiple types, or classify results. The entity type literal is the **entity name**, not the discriminator string. It can be parameterized with a mapped entity class.
- **`TREAT(path AS Subtype)`** narrows the type of an entity path to **access subtype-only fields/associations**. It does not change the Java object, convert data in the database, or replace scalar casting.

Key takeaways:

1. **`TYPE` is not required to retrieve all subtypes.** A polymorphic query on the base entity already does that.
2. **If querying only one subtype, querying that subtype directly is usually simpler.**
3. **`TYPE` and `TREAT` address different needs.** `TYPE` checks kind; `TREAT` unlocks navigation to subtype properties.
4. **`JOIN TREAT` is useful when an association is declared against the base entity while the condition targets a subtype.**
5. **Multi-level hierarchies require distinguishing exact type from the entire subtype branch.**
6. **`@MappedSuperclass` is not an entity root**, even if Java classes share one superclass.
7. **Inheritance strategies strongly influence SQL**: `SINGLE_TABLE` often uses a discriminator, `JOINED` may require joining subtype tables, and `TABLE_PER_CLASS` may require unions.
8. **Correct queries still require controlling cardinality, transactions, indexes, and fetch plans.** `TYPE`/`TREAT` do not enforce uniqueness, replace concurrency control, or automatically optimize every query.

Once you clearly grasp the difference between "**what type is the entity**" and "**which subtype's attributes do I want to read**", you can use `TYPE` and `TREAT` to write JPQL queries that both accurately reflect the object-oriented model and delegate appropriate filtering to the database instead of loading entire object graphs and checking types in Java.
