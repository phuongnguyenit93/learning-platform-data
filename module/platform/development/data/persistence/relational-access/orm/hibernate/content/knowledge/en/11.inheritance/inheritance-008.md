# Query Costs as Subtype Count or Inheritance Depth Increases in Hibernate ORM

## 1. Goal: Understand the Cost of the Entire Inheritance Tree, Not Just One Entity

Inheritance in Java allows representing a shared concept with a parent class and multiple child classes. In Hibernate ORM, when the parent class is also an **entity**, a query on the parent type may return **entities of many different child types**. Hibernate must both retrieve data columns and identify the exact object type to instantiate. As subtype count or tree depth grows, the SQL the database must process can expand significantly.

For example, an order application's payment system has a **Payment** class and these types:

- **CardPayment**: card payment, with last four digits and gateway details.
- **WalletPayment**: digital wallet, with wallet name and transaction ID.
- **BankTransferPayment**: bank transfer, with bank reference code.
- **CashPayment**: cash payment, with collector name.

CardPayment and WalletPayment also both extend **DigitalPayment**, an electronic payment type sharing gateway details.

~~~mermaid
classDiagram
    Payment <|-- DigitalPayment
    Payment <|-- BankTransferPayment
    Payment <|-- CashPayment
    DigitalPayment <|-- CardPayment
    DigitalPayment <|-- WalletPayment
    class Payment {
      +Long id
      +Long orderId
      +BigDecimal amount
      +Instant occurredAt
    }
    class DigitalPayment {
      +String gatewayCode
    }
    class CardPayment {
      +String cardLast4
    }
    class WalletPayment {
      +String walletProvider
    }
    class BankTransferPayment {
      +String bankReference
    }
    class CashPayment {
      +String collectedBy
    }
~~~

Suppose an “All Payments” screen executes the JPQL:

~~~java
select p from Payment p
where p.orderId = :orderId
order by p.occurredAt desc, p.id desc
~~~

This is a **polymorphic query**. Hibernate must return CardPayment, WalletPayment, BankTransferPayment, or CashPayment depending on the data row. If the same system queries only CardPayment, the scope of data read differs completely. With a tree of 4 subtypes, the cost may go unnoticed; when the tree grows to 20–50 subtypes and 4–6 levels deep, the mapping strategy dictates SQL structure and scalability.

After this lesson, you will:

1. Understand why querying from a **parent entity** can be more expensive than querying from a **concrete child entity**.
2. Compare the three JPA/Hibernate strategies: **SINGLE_TABLE**, **JOINED**, and **TABLE_PER_CLASS**.
3. Analyze the effects of **subtype count**, **depth**, **row count**, **row width**, and **query shape**.
4. Know how to use **TYPE**, **TREAT**, DTO projections, pagination, and fetch plans to narrow queried data.
5. Read Hibernate-generated SQL, using **EXPLAIN (ANALYZE, BUFFERS)** and Hibernate metrics to evaluate with real data.
6. Recognize when to flatten inheritance, split data via composition, or use **@MappedSuperclass**.

**Example Scope:** Java 17+, Jakarta Persistence (**jakarta.persistence** package), Hibernate ORM 6.x, PostgreSQL. SQL below depicts **query shapes that may be generated**, without claiming Hibernate emits identical aliases, JOINs, or execution plans across all versions/dialects.

## 2. Why Can “Adding One Subclass” Slow Down Old Queries?

A repository queries:

~~~java
List<Payment> payments = entityManager.createQuery(
    "select p from Payment p where p.orderId = :orderId",
    Payment.class
).setParameter("orderId", orderId)
 .getResultList();
~~~

When the system adds a new child class such as CryptoPayment, the JPQL code above **does not change**. Yet depending on the inheritance strategy, Hibernate may have to:

- Read new columns on a wider table.
- JOIN an extra new subclass table to fetch specific fields or identify concrete types.
- Add another **UNION ALL** branch representing a concrete subclass table.
- Alter sorting, counting, pagination plans, memory usage, and bytes transferred between DB and Java.

Cost can also increase on the application side: Hibernate hydrates more object types, tracks entities in the persistence context, creates proxies/associations, and allocates memory for larger result sets. Thus **SQL statement count is not the sole cost metric**: a single SQL statement can contain dozens of JOINs, a multi-branch UNION, or return millions of bytes.

Distinguish the quantities:

| Quantity | Reference Symbol | Primary Impact |
|---|---|---|
| Concrete subclass count | **C** | Number of entity types with actual records; affects UNION branch count in TABLE_PER_CLASS |
| Subclass table count in JOINED | **T** | Can increase JOIN count in polymorphic queries |
| Inheritance path depth | **D** | Number of parent–child levels traversed when querying a deep subtype |
| Matching row count | **R** | Affects scans, sorts, memory, network, hydration |
| Columns across whole hierarchy | **W** | Affects row width in SINGLE_TABLE or UNION schemas |
| Extra collection fetches | **F** | Can multiply SQL rows via JOIN FETCH, independent of inheritance |

These symbols are only for **reasoning about trends**, not a runtime formula. Query plans, indexes, data distribution, filter selectivity, caching, I/O, and hardware typically dictate real latency far more than a raw C or D number.

## 3. Configuring a Sample Hierarchy with Jakarta Persistence

### 3.1. Shared Parent Entity

Start with **SINGLE_TABLE** to see the components clearly. The JOINED/TABLE_PER_CLASS examples later are **alternatives** for the same business model, not three annotations stacked onto one entity.

~~~java
package com.example.shop.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type",
    discriminatorType = DiscriminatorType.STRING, length = 32)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE, generator = "payment_seq")
    @SequenceGenerator(name = "payment_seq",
        sequenceName = "payment_seq", allocationSize = 50)
    private Long id;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    protected Payment() {}

    protected Payment(Long orderId, BigDecimal amount, Instant occurredAt) {
        if (orderId == null || amount == null || amount.signum() < 0) {
            throw new IllegalArgumentException("Invalid payment");
        }
        this.orderId = orderId;
        this.amount = amount;
        this.occurredAt = Objects.requireNonNull(occurredAt);
    }

    public Long getId() { return id; }
    public Long getOrderId() { return orderId; }
    public BigDecimal getAmount() { return amount; }
    public Instant getOccurredAt() { return occurredAt; }
}
~~~

When managing schemas via migrations, the real **payment_seq** sequence must match Hibernate's allocation strategy. This snippet uses a shared sequence to make comparing the three strategies clear, rather than relying on independent identity increments per concrete subclass table.

### 3.2. Intermediate Class and Child Classes

~~~java
package com.example.shop.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@DiscriminatorValue("DIGITAL")
public abstract class DigitalPayment extends Payment {
    @Column(name = "gateway_code", length = 80)
    private String gatewayCode;

    protected DigitalPayment() {}

    protected DigitalPayment(Long orderId, BigDecimal amount,
                             Instant occurredAt, String gatewayCode) {
        super(orderId, amount, occurredAt);
        this.gatewayCode = Objects.requireNonNull(gatewayCode);
    }

    public String getGatewayCode() { return gatewayCode; }
}
~~~

~~~java
package com.example.shop.payment;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.Objects;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends DigitalPayment {
    @Column(name = "card_last4", length = 4)
    private String cardLast4;

    protected CardPayment() {}

    public CardPayment(Long orderId, BigDecimal amount, Instant time,
                       String gatewayCode, String cardLast4) {
        super(orderId, amount, time, gatewayCode);
        if (cardLast4 == null || !cardLast4.matches("[0-9]{4}")) {
            throw new IllegalArgumentException("Invalid card last four digits");
        }
        this.cardLast4 = cardLast4;
    }

    public String getCardLast4() { return cardLast4; }
}

@Entity
@DiscriminatorValue("WALLET")
class WalletPayment extends DigitalPayment {
    @Column(name = "wallet_provider", length = 80)
    private String walletProvider;

    protected WalletPayment() {}

    WalletPayment(Long orderId, BigDecimal amount, Instant time,
                  String gatewayCode, String walletProvider) {
        super(orderId, amount, time, gatewayCode);
        this.walletProvider = Objects.requireNonNull(walletProvider);
    }

    public String getWalletProvider() { return walletProvider; }
}

@Entity
@DiscriminatorValue("BANK")
class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", length = 100)
    private String bankReference;

    protected BankTransferPayment() {}

    BankTransferPayment(Long orderId, BigDecimal amount, Instant time,
                        String bankReference) {
        super(orderId, amount, time);
        this.bankReference = Objects.requireNonNull(bankReference);
    }

    public String getBankReference() { return bankReference; }
}

@Entity
@DiscriminatorValue("CASH")
class CashPayment extends Payment {
    @Column(name = "collected_by", length = 100)
    private String collectedBy;

    protected CashPayment() {}

    CashPayment(Long orderId, BigDecimal amount, Instant time,
                String collectedBy) {
        super(orderId, amount, time);
        this.collectedBy = Objects.requireNonNull(collectedBy);
    }

    public String getCollectedBy() { return collectedBy; }
}
~~~

The snippet above uses multiple package-private classes in the same package to keep the example concise. In a real application, place each concrete entity in its own file and expose object creation APIs as needed. Each entity has a JPA-compatible no-arg constructor and is not declared **final** to remain compatible with standard proxy mechanisms.

Note that **DigitalPayment is an abstract entity**: it adds an inheritance layer without having records of that abstract type. You can still query DigitalPayment to receive CardPayment/WalletPayment; an abstract intermediate layer still influences table layout in certain strategies.

## 4. SINGLE_TABLE Strategy: More Subclasses Make the Table Wider

With:

~~~java
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
~~~

the entire hierarchy uses **one `payments` table**. Subtype-specific columns sit on the same table; **payment_type** identifies which Java object to instantiate.

### 4.1. Schema Shape

~~~sql
CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL,
    payment_type VARCHAR(32) NOT NULL,
    gateway_code VARCHAR(80),
    card_last4 VARCHAR(4),
    wallet_provider VARCHAR(80),
    bank_reference VARCHAR(100),
    collected_by VARCHAR(100)
);

CREATE INDEX idx_payments_order_time
    ON payments(order_id, occurred_at DESC, id DESC);
CREATE INDEX idx_payments_type_order
    ON payments(payment_type, order_id);
~~~

Sample data:

| payment_type | gateway_code | card_last4 | wallet_provider | bank_reference | collected_by |
|---|---|---|---|---|---|
| CARD | gateway-a | 1234 | NULL | NULL | NULL |
| WALLET | gateway-b | NULL | wallet-x | NULL | NULL |
| BANK | NULL | NULL | NULL | bank-7381 | NULL |
| CASH | NULL | NULL | NULL | NULL | cashier-01 |

In SINGLE_TABLE, columns belonging to only one subtype normally must be **nullable at the schema level**, even when required by business rules on that subtype. To protect data, you can use **discriminator-conditional CHECKs**:

~~~sql
ALTER TABLE payments
ADD CONSTRAINT ck_card_last4
CHECK (payment_type <> 'CARD' OR card_last4 IS NOT NULL);
~~~

This is an illustrative PostgreSQL constraint and does not check every other column/rule. Each new subtype may entail migrations adding columns, defaults, constraints, and indexes.

### 4.2. Polymorphic Query at the Parent Class

JPQL:

~~~java
select p from Payment p
where p.orderId = :orderId
order by p.occurredAt desc, p.id desc
~~~

SQL may take the form:

~~~sql
SELECT p.id, p.order_id, p.amount, p.occurred_at, p.payment_type,
       p.gateway_code, p.card_last4, p.wallet_provider,
       p.bank_reference, p.collected_by
FROM payments p
WHERE p.order_id = ?
ORDER BY p.occurred_at DESC, p.id DESC;
~~~

**There are no JOINs between subtype tables and no UNIONs**. Hibernate reads the discriminator and hydrates the corresponding entity. When concrete subclass count rises from 4 to 20:

- The number of tables read remains **1**.
- The number of subtype-specific columns can grow rapidly.
- SQL fetching whole entities may select many more columns; result set width and hydration cost can rise.
- One table holds many data types, resulting in many NULL columns and per-type indexes/constraints.
- Total rows and access patterns of all subtypes share the same heap/indexes/storage.

**Depth D** hardly adds extra JOINs because inherited fields still reside in the single table. This is a major advantage of SINGLE_TABLE when the system frequently queries via the parent class.

### 4.3. Querying by Subtype

~~~java
select p from CardPayment p
where p.orderId = :orderId
~~~

SQL can filter by discriminator:

~~~sql
SELECT p.id, p.order_id, p.amount, p.occurred_at,
       p.gateway_code, p.card_last4
FROM payments p
WHERE p.payment_type = 'CARD' AND p.order_id = ?;
~~~

When querying a concrete subclass, Hibernate can select fewer columns than a parent-class query. An index on **(payment_type, order_id)** can help when this query is common and selective. Do not automatically index every subtype if total write/storage overhead outweighs benefits.

### 4.4. Costs When Adding Many Subclasses

SINGLE_TABLE generally offers a **short read path** for polymorphism, yet when W grows very large:

1. Wide tables can cause full-entity SELECTs to carry many columns and increase network traffic.
2. In PostgreSQL, NULL representation and physical storage do not mean every NULL column consumes full data-type size; however, row layout, metadata, and selecting many fields still carry overhead.
3. Large fields such as JSON, long text, or byte[] should be designed around access patterns; do not put everything into the base entity simply because one table is shared.
4. Adding a new type may require migrating a massive shared payments table.
5. Subtype-specific mandatory constraints are difficult to express with simple NOT NULL; conditional checks/validation are required.

If a query needs only **id, amount, occurredAt**, a DTO projection reduces row width even in SINGLE_TABLE.

## 5. JOINED Strategy: Table Count and Depth Determine JOIN Count

Change Payment's mapping to:

~~~java
@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {
    // Shared fields and constructors as in the previous section.
}
~~~

Subclasses remain entities extending Payment. You can declare **@Table** explicitly on each subclass to control table names; with JOINED, **@PrimaryKeyJoinColumn** can customize PK/FK column names.

### 5.1. Each Level Has Its Own Table

An illustrative SQL design:

~~~sql
CREATE TABLE payments (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE digital_payments (
    id BIGINT PRIMARY KEY REFERENCES payments(id),
    gateway_code VARCHAR(80) NOT NULL
);

CREATE TABLE card_payments (
    id BIGINT PRIMARY KEY REFERENCES digital_payments(id),
    card_last4 VARCHAR(4) NOT NULL
);

CREATE TABLE wallet_payments (
    id BIGINT PRIMARY KEY REFERENCES digital_payments(id),
    wallet_provider VARCHAR(80) NOT NULL
);

CREATE TABLE bank_transfer_payments (
    id BIGINT PRIMARY KEY REFERENCES payments(id),
    bank_reference VARCHAR(100) NOT NULL
);

CREATE TABLE cash_payments (
    id BIGINT PRIMARY KEY REFERENCES payments(id),
    collected_by VARCHAR(100) NOT NULL
);
~~~

For a CardPayment, a record with the same ID appears in **payments → digital_payments → card_payments**. Fields for each level sit in their respective tables. In a real DB, migrations, table names, and discriminator configs may differ per mapping; illustrative SQL focuses on the shared-key relationship.

### 5.2. Querying a Deep Child Type

JPQL:

~~~java
select p from CardPayment p
where p.orderId = :orderId
~~~

SQL may need to join three levels:

~~~sql
SELECT p.id, p.order_id, p.amount, p.occurred_at,
       d.gateway_code, c.card_last4
FROM card_payments c
JOIN digital_payments d ON d.id = c.id
JOIN payments p ON p.id = d.id
WHERE p.order_id = ?;
~~~

For a child class at depth **D**, querying the full object generally joins the tables along the path from subclass to root. Adding an **AuthenticatedCardPayment** level and then **TokenizedCardPayment** can require even more JOINs when querying the deep subtype.

Although each JOIN typically uses primary/foreign keys backed by indexes, adding levels still gives the optimizer extra operations and can increase I/O, CPU, and plan complexity. You cannot claim cost equals exactly D times a single query: the planner can optimize, data may be cached, and filters may eliminate most rows.

### 5.3. Polymorphic Query from the Root

JPQL:

~~~java
select p from Payment p
where p.orderId = :orderId
~~~

To fully materialize concrete subtypes, Hibernate typically must pull details from subclass tables. A plausible SQL structure:

~~~sql
SELECT p.id, p.order_id, p.amount, p.occurred_at,
       d.gateway_code, c.card_last4, w.wallet_provider,
       b.bank_reference, h.collected_by
FROM payments p
LEFT JOIN digital_payments d ON d.id = p.id
LEFT JOIN card_payments c ON c.id = d.id
LEFT JOIN wallet_payments w ON w.id = d.id
LEFT JOIN bank_transfer_payments b ON b.id = p.id
LEFT JOIN cash_payments h ON h.id = p.id
WHERE p.order_id = ?;
~~~

Here, multiple LEFT JOINs do **not** mean each payment actually has data in every table. Tables in other branches simply return NULL columns. Hibernate uses metadata/discriminator or child-row presence to determine the concrete type.

When a new subtype is added on another branch, **existing queries from Payment** may need to include the new table to build full entities. Adding a level to one branch likewise adds a JOIN step to queries of that branch's subtype.

Not every root query joins all tables:

- Queries selecting only a few shared fields via a **DTO projection** can avoid hydrating subclasses and skip unneeded JOINs.
- Aggregate, count, or root-field-filtered queries may be simplified by the optimizer or Hibernate.
- How concrete types are resolved—especially with discriminators and query-specific fetch plans—depends on mapping and Hibernate version.

Hence the accurate conclusion is that **queries materializing the entire hierarchy risk increasing JOIN counts with subtype table counts**, not that every Payment query always joins exactly T tables.

### 5.4. When JOINED Is Useful

JOINED fits when:

- There are many specific attributes, yet subtypes are mostly queried individually.
- Clear NOT NULL, unique constraints, and indexes are needed for each subclass's fields.
- You want to avoid one massive table holding every field of every subtype.
- The inheritance tree is relatively stable, not too deep, and polymorphic root queries are not the hottest access path.

Disadvantages:

- **Root polymorphic queries** can incur many LEFT JOINs.
- **Deep subtypes** must join up the tree.
- Inserting or deleting concrete entities touches multiple tables; flush can emit multiple SQL statements.
- Optimizer plans can grow complex, especially when filtering by attributes across multiple branches.

JOINED is often a balanced choice for data normalization, yet should not be assumed fastest when a hierarchy grows wide and deep.

## 6. TABLE_PER_CLASS Strategy: Concrete Subclass Count Determines UNIONs

Change the mapping:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment {
    // Shared fields, constructors, ID generator as in the previous section.
}
~~~

Do not use SINGLE_TABLE's discriminator column for this strategy; concrete tables inherently identify types. Each concrete subclass has **its own table, containing inherited fields as well**. With an abstract root, there are no standalone Payment rows, and polymorphic queries aggregate across concrete tables. Abstract DigitalPayment likewise does not represent a separately persisted payment type.

### 6.1. Schema Shape

~~~text
card_payments:
    id, order_id, amount, occurred_at, gateway_code, card_last4

wallet_payments:
    id, order_id, amount, occurred_at, gateway_code, wallet_provider

bank_transfer_payments:
    id, order_id, amount, occurred_at, bank_reference

cash_payments:
    id, order_id, amount, occurred_at, collected_by
~~~

Shared columns such as **order_id**, **amount**, and **occurred_at** are duplicated across concrete tables. With TABLE_PER_CLASS, keeping IDs unique across the hierarchy is important; a **shared sequence** for all subclasses is a common choice. Independent IDENTITY per table can generate colliding IDs across types and conflicts with polymorphic identity requirements in many models/providers.

### 6.2. Querying a Specific Subtype

~~~java
select p from CardPayment p
where p.orderId = :orderId
~~~

SQL can be very simple:

~~~sql
SELECT p.id, p.order_id, p.amount, p.occurred_at,
       p.gateway_code, p.card_last4
FROM card_payments p
WHERE p.order_id = ?;
~~~

No joins to a root table or digital table are needed because all relevant fields are copied down into the concrete table. Inheritance depth does not directly turn a specific-subtype query into D JOINs.

### 6.3. Polymorphic Root Query

Conversely:

~~~java
select p from Payment p
where p.orderId = :orderId
order by p.occurredAt desc
~~~

Hibernate usually must combine rows from concrete tables via **UNION ALL** with aligned columns; columns absent from a branch receive suitably typed NULLs:

~~~sql
SELECT u.id, u.order_id, u.amount, u.occurred_at,
       u.gateway_code, u.card_last4, u.wallet_provider,
       u.bank_reference, u.collected_by, u.type_marker
FROM (
    SELECT id, order_id, amount, occurred_at,
           gateway_code, card_last4,
           CAST(NULL AS VARCHAR(80)) AS wallet_provider,
           CAST(NULL AS VARCHAR(100)) AS bank_reference,
           CAST(NULL AS VARCHAR(100)) AS collected_by,
           1 AS type_marker
    FROM card_payments

    UNION ALL

    SELECT id, order_id, amount, occurred_at,
           gateway_code,
           CAST(NULL AS VARCHAR(4)),
           wallet_provider,
           CAST(NULL AS VARCHAR(100)),
           CAST(NULL AS VARCHAR(100)),
           2
    FROM wallet_payments

    UNION ALL

    SELECT id, order_id, amount, occurred_at,
           CAST(NULL AS VARCHAR(80)),
           CAST(NULL AS VARCHAR(4)),
           CAST(NULL AS VARCHAR(80)),
           bank_reference,
           CAST(NULL AS VARCHAR(100)),
           3
    FROM bank_transfer_payments

    UNION ALL

    SELECT id, order_id, amount, occurred_at,
           CAST(NULL AS VARCHAR(80)),
           CAST(NULL AS VARCHAR(4)),
           CAST(NULL AS VARCHAR(80)),
           CAST(NULL AS VARCHAR(100)),
           collected_by, 4
    FROM cash_payments
) u
WHERE u.order_id = ?
ORDER BY u.occurred_at DESC;
~~~

This is **simplified explanatory SQL**, not a verbatim copy of Hibernate's output. With PostgreSQL/Hibernate, actual SQL may push predicates into branches or choose another rendering. Still, the major cost remains **multiple data sources requiring consolidation**.

When concrete subtype count rises from **C = 4** to **C = 30**, root queries can involve **30 UNION ALL branches**, each with its own scan/index plan. With hierarchy-wide ORDER BY and LIMIT, the database must coordinate ordering across tables, using sorts, appends, or merges depending on planner and indexes. Deep pagination with OFFSET may scan and discard many rows.

### 6.4. Impact of Depth

For single-subtype query structure, a new intermediate level does not necessarily add JOINs. However, fields from the parent and intermediate classes are duplicated down into concrete tables. When modifying a shared field in the hierarchy:

- Schemas of **multiple concrete tables** may require migrations.
- Indexes/constraints for shared fields may need to be applied across every table.
- Polymorphic queries still must unify all concrete branches.

Thus TABLE_PER_CLASS trades **JOIN cost** for **UNION cost, schema duplication, and multi-table administration**.

### 6.5. When TABLE_PER_CLASS Is Appropriate

It can make sense when:

- Most use cases query **one specific subtype**.
- Subtypes are fairly independent, with data rarely needing cross-hierarchy joins.
- Each table requires separate indexes, retention, and operations.

It is typically less attractive when the system frequently needs “all Payments,” hierarchy-wide pagination, hierarchy-wide aggregations, or has many concrete subtypes. Adding a new shared feature to the parent class also incurs repeated migration costs.

## 7. Direct Comparison by Subtype Count and Depth

| Aspect | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Data storage | One table for the whole hierarchy | Root table plus tables for subclass levels | One table per concrete subclass including inherited fields |
| Root polymorphic full-entity query | Usually one SELECT from one table | Potentially many LEFT JOINs to subclass tables | Usually UNION ALL across concrete tables |
| When **C** increases | Column count, discriminator values, nullability/indexes may grow | Tables needing JOIN for materialization may grow | UNION branch count grows near concrete type count |
| When **D** increases | Does not itself add table JOINs | Querying deep subtypes needs more JOINs along path | Does not itself add JOINs; inherited fields are duplicated |
| Querying one concrete subtype | Discriminator filter, still in shared table | JOIN path from leaf to root | Usually reads one concrete table |
| Inserting one concrete entity | Usually one table | Multiple tables along inheritance path | One concrete table |
| Specific-field constraints | Hard to apply unconditional NOT NULL | Easy on subclass tables | Easy on concrete tables |
| Shared fields | One copy | One copy in root/shared level | Duplicated across concrete tables |
| Subtype-serving indexes | Can use discriminator/partial indexes | Respective table index + PK/FK joins | Separate index per concrete table |
| Notable risk | Overly wide table, many nullable columns | Large JOINs, depth, multi-table flushes | Large UNIONs, hierarchy-wide pagination, duplicated schema |

**There is no fastest strategy for every query.** If 95% of traffic queries only CardPayment, TABLE_PER_CLASS can excel; if most APIs read Payment generally, SINGLE_TABLE is usually easier to optimize. JOINED can work very well when querying moderately shallow subtypes needing normalized schemas, yet full-entity root queries on wide hierarchies must be benchmarked.

## 8. Growth Analysis Under Specific Scenarios

### 8.1. Adding Many Sibling Subtypes While Keeping Depth Constant

Initially Payment has 4 types on one level; later it grows to 24 types on one level.

~~~text
Payment
  |- CardPayment
  |- WalletPayment
  |- CashPayment
  |- BankTransferPayment
  |- ...
  \- Type24Payment
~~~

- **SINGLE_TABLE:** still one table; specific columns and discriminator values grow. Root queries are affected more by row width and row count than JOIN count.
- **JOINED:** if a query needs full entities, LEFT JOINs to subtype tables can grow from roughly 4 to roughly 24.
- **TABLE_PER_CLASS:** root queries can grow from 4 to 24 UNION ALL branches.

If a query returns a page of just 20 records while SQL must scan multiple tables and sort hierarchy-wide, **reading/combining costs before LIMIT** can be substantial. A small LIMIT does not automatically guarantee a cheap query.

### 8.2. Keeping Leaf Count Constant, Increasing Depth

Initially:

~~~text
Payment -> CardPayment
~~~

Later:

~~~text
Payment -> DigitalPayment -> AuthorizedPayment
        -> CardPayment -> TokenizedCardPayment
~~~

- **SINGLE_TABLE:** intermediate-level attributes become columns on the same table; no JOIN chain is created.
- **JOINED:** hydrating TokenizedCardPayment must read data from every table-backed level along the inheritance path.
- **TABLE_PER_CLASS:** `TokenizedCardPayment`'s table typically holds fields from all parent levels; querying that subtype alone needs no vertical hierarchy joins, though leaf schemas widen and shared fields repeat.

A tree of depth 5 with only 2 concrete types may produce very few UNIONs in TABLE_PER_CLASS, while a shallow tree with 30 concrete types produces many UNION branches. **Subtype count and depth are two independent axes** and must be evaluated separately.

### 8.3. Increasing Both Breadth and Depth

In a large hierarchy, a root query can be impacted by:

- A JOINED tree with many branches and levels.
- Multiple associations to other entities (Customer, Order, Account) needing eager/fetch joins.
- Filters on subtype fields forcing SQL to reference child tables.
- Sorting by subtype-specific fields or computed expressions.
- Paginating polymorphic results.

When factors combine, cost can behave worse than simple linear growth. For example, multiple **collection JOIN FETCHes** can even multiply result rows. Therefore, never use heuristics like “each subclass adds exactly 1 ms” or “each level doubles query time”; inspect the execution plan.

## 9. Choosing the Right Query Type: Root, Subclass, TYPE, and TREAT

### 9.1. Root Queries Are Polymorphic by Default

~~~java
List<Payment> payments = em.createQuery(
    "select p from Payment p where p.orderId = :orderId",
    Payment.class
).setParameter("orderId", orderId)
 .getResultList();
~~~

Hibernate may return a mix of CardPayment, WalletPayment, CashPayment, etc. depending on DB data. When a use case only needs card payments, querying the root and filtering with **instanceof** in Java is wasteful:

~~~java
// Do not load all Payments just to filter CardPayment in memory.
List<Payment> all = /* root query */;
List<CardPayment> cards = all.stream()
    .filter(CardPayment.class::isInstance)
    .map(CardPayment.class::cast)
    .toList();
~~~

Replace with a subtype query:

~~~java
List<CardPayment> cards = em.createQuery(
    "select c from CardPayment c where c.orderId = :orderId",
    CardPayment.class
).setParameter("orderId", orderId)
 .getResultList();
~~~

In **SINGLE_TABLE**, it can add a discriminator filter; in **JOINED**, join the subtype path; in **TABLE_PER_CLASS**, usually read the concrete table directly. This query form lets the database narrow data earlier.

### 9.2. Using TYPE to Filter by Kind

JPQL supports **TYPE** to check entity type:

~~~java
select p from Payment p
where type(p) = CardPayment
  and p.orderId = :orderId
~~~

In this example, if only CardPayment is needed, querying **from CardPayment** directly is usually clearer to express. **TYPE** helps when query structure must start at the root or evaluate types within a complex expression. Across providers/strategies, TYPE filtering may become a discriminator condition or subtype branch selection; inspect actual SQL.

### 9.3. Using TREAT When Subclass-Only Attributes Are Needed

Suppose you need card payments with specific last 4 digits:

~~~java
select p from Payment p
where treat(p as CardPayment).cardLast4 = :last4
~~~

**TREAT** enables accessing subclass attributes in JPQL. In JOINED, it can pull in JOINs/conditions on the CardPayment table; in TABLE_PER_CLASS, Hibernate may prune or handle matching branches. Exact TREAT syntax and generated SQL vary by provider/version, so when a problem concerns only one subtype, querying the subtype directly remains simpler.

### 9.4. DTO Projections Selecting Only Root Fields

A payment history screen often needs only ID, amount, and timestamp. There is no need to instantiate full entities from every subtype:

~~~java
package com.example.shop.payment;

import java.math.BigDecimal;
import java.time.Instant;

public record PaymentListRow(
    Long id, Long orderId, BigDecimal amount, Instant occurredAt
) {}
~~~

JPQL:

~~~java
select new com.example.shop.payment.PaymentListRow(
    p.id, p.orderId, p.amount, p.occurredAt
)
from Payment p
where p.orderId = :orderId
order by p.occurredAt desc, p.id desc
~~~

DTO projections avoid hydrating and tracking the full entity graph. With JOINED, Hibernate or the database can omit unnecessary JOINs when selecting only root fields; with TABLE_PER_CLASS, root queries may still need a UNION to read concrete tables because **no single root table holds all rows**. Check the resulting SQL to be sure.

**DTOs are not a silver bullet:** projections needing fields from individual subtypes or TABLE_PER_CLASS root queries with many branches can still be expensive, yet this is usually the right optimization direction for read-only APIs.

## 10. Pagination on a Hierarchy: A Small LIMIT Can Still Be Expensive

Suppose the UI shows 20 payments per page across all child types.

~~~java
@Query("""
    select p from Payment p
    where p.orderId = :orderId
    order by p.occurredAt desc, p.id desc
    """)
Page<Payment> findByOrderId(Long orderId, Pageable pageable);
~~~

This is a Spring Data JPA repository method example (requires importing **Page**, **Pageable**, **@Query**). Ordering by **occurredAt + id** produces more deterministic results than sorting solely by a potentially duplicate timestamp.

### 10.1. How Do Strategies Affect Paging?

| Strategy | What the DB May Have to Do Before or During Pagination |
|---|---|
| SINGLE_TABLE | Uses shared index on order/time, filters/sorts on one table; full-entity hydration cost still depends on width |
| JOINED | Resolves/reads matching subclasses, potentially joining multiple tables for rows on the page depending on SQL/fetch plan |
| TABLE_PER_CLASS | Reads data from multiple tables then merges/sorts at the UNION level to pick a hierarchy-wide page |

The **COUNT query** accompanying `Page` can be a separate cost. In TABLE_PER_CLASS, counting all payments may aggregate across concrete tables. In JOINED, if conditions use only root fields and the schema guarantees one root row per entity, count may touch only the root; do not equate count SQL with full-entity SQL.

If the UI only needs to know “is there a next page,” **Slice** avoids Page's count query. If deep pagination over large datasets is needed, consider **keyset pagination** on `(occurredAt, id)`, though TABLE_PER_CLASS still must coordinate multiple tables; verify correctness and SQL plans on the actual dialect.

### 10.2. Collection FETCH JOIN Makes Things Worse

Suppose Payment also has a list of PaymentEvents:

~~~java
@OneToMany(mappedBy = "payment", fetch = FetchType.LAZY)
private List<PaymentEvent> events = new ArrayList<>();
~~~

If using:

~~~java
select distinct p from Payment p
left join fetch p.events
order by p.occurredAt desc
~~~

each Payment with multiple Events can **multiply** SQL rows by event count. Combining collection JOIN FETCH with Pageable can force Hibernate to paginate in memory or warn/fail depending on configuration. When a hierarchy already involves many JOINs or UNIONs, collection fetching makes SQL even heavier.

A safer list strategy:

1. Query the page of IDs or payment DTOs to display without fetching collections.
2. If events for those page IDs are needed, query them separately by ID set.
3. Attach results by ID in the service and return DTOs preserving page order.

For a **single Payment** detail screen, fetch-joining associations can make sense because you are not paginating across many parent entities.

## 11. LAZY Relationships Pointing to a Parent Entity: Hidden Costs

It is not only `from Payment` queries that pay the hierarchy price. Another entity might hold a reference:

~~~java
@ManyToOne(fetch = FetchType.LAZY, optional = false)
@JoinColumn(name = "payment_id", nullable = false)
private Payment payment;
~~~

When accessing **invoice.getPayment()**, Hibernate may return an uninitialized Payment proxy. If a subclass field is subsequently needed, the proxy initializes and Hibernate must locate the right concrete type. With JOINED this can require multiple JOINs; with TABLE_PER_CLASS it can require polymorphic lookup/UNION or an appropriate subtype resolution strategy. Exact behavior depends on provider, bytecode enhancement, and mapping.

Inside a loop:

~~~java
for (Invoice invoice : invoices) {
    System.out.println(invoice.getPayment().getAmount());
}
~~~

there is also **N+1** risk: one query fetching invoices followed by multiple separate queries fetching Payment. When Payment is the root of a wide hierarchy, **each extra query** can be an expensive SELECT. Do not count only subtypes while overlooking how often the hierarchy is accessed.

Mitigations:

- DTO projections or judicious JOINs if root data is needed in the list.
- Batch fetching per mapping/use case to reduce round-trips when lazy references are accessed repeatedly.
- Single-ID queries/operations when the use case does not need the whole graph.
- Avoid marking every relationship EAGER: that causes other queries to over-fetch data.

**Hibernate first-level cache** reuses managed entities within the same persistence context. Second-level cache, if configured, can reduce some DB hits, yet does not eliminate the cost of uncached polymorphic queries. Do not treat caching as a fix for an unsuitable schema/mapping.

## 12. Understanding the Cost of COUNT, Aggregate, and Filter Queries

### 12.1. Counting All Payments

~~~java
select count(p) from Payment p
where p.orderId = :orderId
~~~

SINGLE_TABLE can usually use one table and an appropriate index. JOINED has one root table holding all Payment rows, so count queries relying only on root fields can be very lightweight. TABLE_PER_CLASS may need to count across concrete tables, even when SQL optimizes via per-branch aggregates.

### 12.2. Summing Amounts

~~~java
select sum(p.amount) from Payment p
where p.occurredAt >= :fromTime
  and p.occurredAt < :toTime
~~~

Similarly, aggregating on root fields does not require materializing full Java entities. Let the database compute the sum rather than loading thousands of Payments into memory to sum them. With TABLE_PER_CLASS, the sum may still read data from every concrete table; each branch needs indexes matching the filter if the workload benefits.

### 12.3. Subtype Filters Alter the Plan

For example, a report of digital payments only:

~~~java
select sum(p.amount) from DigitalPayment p
where p.occurredAt >= :fromTime
  and p.occurredAt < :toTime
~~~

With SINGLE_TABLE, it can filter discriminators belonging to the digital branch. JOINED may need the DigitalPayment table to verify branch membership. TABLE_PER_CLASS typically merges only concrete tables descending from DigitalPayment (CardPayment and WalletPayment)—fewer than all Payment types when Hibernate scopes polymorphism accurately.

Key takeaway: **the entity type in the FROM clause affects polymorphic query scope**. Do not always start from the topmost parent class when a use case targets only one subgroup.

### 12.4. Type Labels in DTOs

A query selecting only TYPE or a discriminator to display type names can be handy, yet do not couple the UI directly to Java class names. If a stable API is needed, define a meaningful business **paymentKind** value in the domain/DTO; avoid binding clients to inheritance mapping internals.

## 13. Indexes: From Joins/Unions to Early Filtering

Subtype count does not dictate everything. A good index can make a multi-table query faster than a single-table query scanning all data.

### 13.1. SINGLE_TABLE

If a screen typically fetches payments by order, sorted newest first:

~~~sql
CREATE INDEX idx_payments_order_time
ON payments(order_id, occurred_at DESC, id DESC);
~~~

If querying CardPayment frequently:

~~~sql
CREATE INDEX idx_card_payments_order_time
ON payments(order_id, occurred_at DESC, id DESC)
WHERE payment_type = 'CARD';
~~~

This is a **PostgreSQL partial index**. Conditional indexes fit when a subtype has clear, sufficiently selective access patterns. With dozens of subtypes, do not create dozens of indexes without empirical metrics.

### 13.2. JOINED

Subclass tables typically share the parent's PK ID and FK reference. Primary-key joins can use the PK index. However, if WHERE filters on a CardPayment-specific field, an index on the card table (e.g., cardLast4) can help; the planner still must join the parent table to obtain orderId/time or shared fields.

### 13.3. TABLE_PER_CLASS

Each concrete table may need its own index on **(order_id, occurred_at, id)**. When a root query UNIONs 20 tables, no single shared index exists in one place. Adding a new type requires planning indexes and maintenance for the new table.

### 13.4. Execution Plans Matter More Than JOIN Count

A query with 5 PK JOINs over a few hundred rows can be blazing fast; a single-table query scanning millions of rows and spilling sorts to disk can be very slow. Never optimize by treating JOIN counting as a hard rule. Measure **actual rows**, **loops**, **buffers**, **sort method**, **temp reads/writes**, and execution time in the plan.

## 14. Choosing a Strategy on Skewed Data

Suppose 98% of payments are CardPayment, 1% WalletPayment, and the rest Cash/BankTransfer.

- SINGLE_TABLE holds mostly CARD rows; indexes by subtype or order can serve the main flow well. Still, rare fields from other subtypes remain on the shared table schema.
- JOINED has many rows in the card table and few in others. CardPayment queries join only root/digital/card; root queries may still include joins for sparsely populated branches.
- TABLE_PER_CLASS has a huge card table and tiny remaining tables. Direct card queries can be simple; “all payments” queries must merge tables, though cost concentrates in the card table.

A test with an **even 25% split per subtype** can lead to different conclusions than production where one subtype dominates at 98%. When benchmarking, simulate realistic distributions and future growth.

Notably, size in **bytes**, not just row count, impacts I/O and network. A single-table layout with a large JSON column for one subtype behaves very differently from a table of small strings, even with the same column count.

## 15. Write Costs and Schema Changes

This lesson focuses on queries, yet strategy choice also impacts writes and deployments:

| Operation | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| Insert CardPayment | Writes one row to payments | Writes payments, digital_payments, card_payments | Writes card_payments |
| Update shared field amount | UPDATE one row in payments | UPDATE in root table | UPDATE in matching concrete table |
| Update cardLast4 field | UPDATE one row in payments | UPDATE card_payments table | UPDATE card_payments table |
| Delete concrete entity | One table | Multiple tables along tree | One concrete table |
| Add field to Payment | ALTER one table | ALTER root table | Potentially ALTER all concrete tables |
| Add subtype | Add columns/discriminator/constraints in shared table | Add subclass table, link PK/FK | Add concrete table with shared columns |
| Move field from parent to child | May require migrating data by discriminator | Move column/table and migrate FKs | Adjust multiple concrete tables |

With JOINED, one insert emitting multiple statements can still be handled cleanly by Hibernate/JDBC inside a transaction; statement count alone does not determine latency if batching and DB caching are strong. With TABLE_PER_CLASS, writing one concrete subtype can be simple, whereas migrating shared fields grows harder as subclass count climbs.

**Changing strategies on a live system is a major migration**, typically requiring moving data, recreating PKs/FKs/indexes, verifying hierarchy-wide IDs, updating code/queries, and ensuring safe rollouts. Never flip a single annotation line expecting Hibernate to preserve production data automatically.

## 16. Measuring Performance with Hibernate SQL and PostgreSQL

Effective optimization starts from **actual queries**, not class diagram shapes.

### 16.1. Enabling Logs in Development

~~~yaml
spring:
  jpa:
    open-in-view: false
    show-sql: false
    properties:
      hibernate:
        format_sql: true
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

- **org.hibernate.SQL** reveals SQL structure: one table, multiple LEFT JOINs, or UNION ALL.
- **org.hibernate.orm.jdbc.bind** at TRACE in Hibernate 6 reveals bind parameters. It can expose user data, so enable only briefly in safe environments.
- **generate_statistics** enables Hibernate stats; disable when unneeded since collecting metrics adds overhead.

When studying inheritance, capture logs for **the exact same use case** across three equivalent mappings. Keep data and filter conditions equivalent for a fair comparison.

### 16.2. Statistics from SessionFactory

~~~java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);
Statistics stats = sessionFactory.getStatistics();

long beforeStatements = stats.getPrepareStatementCount();
long beforeLoads = stats.getEntityLoadCount();

// Execute use case in an isolated transaction/test, flushing if needed.

long statementDelta =
    stats.getPrepareStatementCount() - beforeStatements;
long loadedEntityDelta =
    stats.getEntityLoadCount() - beforeLoads;
~~~

This snippet assumes an initialized/injected **EntityManagerFactory emf**. Statistics counters are **SessionFactory-wide cumulative**; subtracting before/after reflects a single use case only in isolated tests without concurrent requests. **`prepareStatementCount` does not directly measure JOIN count, UNION branch count, row count, or database time**. Two queries may both prepare one statement while their internal SQL differs vastly.

For thorough measurement, combine:

- Request/service timing and p50/p95 latency.
- Prepared statement counts, entity loads, and collection fetches.
- Returned row counts and payload sizes.
- Actual execution plans, buffers, and DB query duration.
- CPU/memory and effects of caching, pooling, and batching.

### 16.3. Reading Execution Plans in PostgreSQL

After capturing actual SQL and bind parameters, run in a controlled environment:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT p.id, p.order_id, p.amount, p.occurred_at
FROM payments p
WHERE p.order_id = 1001
ORDER BY p.occurred_at DESC, p.id DESC
LIMIT 20;
~~~

**EXPLAIN ANALYZE actually executes the SELECT**, incurring real execution cost; for DML, it can also mutate data unless wrapped and rolled back carefully. The query above is read-only. Metrics to inspect:

| Plan Information | Meaning When Comparing Strategies |
|---|---|
| Seq Scan / Index Scan | Are indexes matching WHERE and ORDER BY used? |
| Nested Loop / Hash Join / Merge Join | How the DB combines tables in JOINED, iteration counts, and data sizes |
| Append / Merge Append / Set operation | How the DB processes UNION branches in TABLE_PER_CLASS |
| Sort / Incremental Sort | Cost of ORDER BY after JOIN/UNION |
| actual rows / loops | Actual cardinality and filter selectivity impact |
| shared hit/read, temp read/write | Whether data comes from cache or triggers disk I/O / temp spills |
| Execution Time | DB query execution duration in that test run |

Do not read the planner's **estimated cost** as milliseconds. It is PostgreSQL's internal relative cost unit; evaluate real timing via actual timings repeated under representative conditions.

## 17. Designing Comparable Experiments

You cannot prove “JOINED is faster than SINGLE_TABLE” from a quick run over a handful of H2 entities. Create **three separate mapping setups or three isolated persistence units/schemas** holding equivalent payment datasets. Never map three differently-strategized classes onto the same active table during one test.

### 17.1. Data Matrix

Vary one axis at a time:

| Variable | Small Scenario | Medium Scenario | Large Scenario |
|---|---:|---:|---:|
| Concrete type count C | 2 | 8 | 24 |
| Maximum depth D | 1 | 3 | 5 |
| Total records R | 10,000 | 100,000 | 1,000,000 |
| Subtype distribution | Uniform | One type 80% | One type 98% |
| Specific columns/type | 2–3 | 8–12 | 20+ |
| List page size | 20 | 50 | 100 |

You do not need to run the entire Cartesian product. Pick clear slices: **hold D and R fixed, vary C**; **hold C and R fixed, vary D**; **hold C/D, vary R**; finally test skewed distributions.

### 17.2. Measurements

1. **findById** on a Payment of known subtype.
2. **SELECT root full entity** by order/time.
3. **SELECT root DTO** with shared fields only.
4. **SELECT CardPayment** alone.
5. **COUNT root** and **SUM amount** over a time range.
6. **Page<Payment>** across the whole hierarchy, first page and deep page.
7. **Slice DTO** instead of Page when total count is unneeded.
8. **Load a list of another entity referencing Payment LAZY**, measuring N+1.

Each test run needs equivalent fixtures, indexes, and connection limits. Warm JVM/DB caches beforehand, run multiple iterations, and record latency percentiles instead of single noisy numbers. If using JMH, be careful because ORM benchmarks include I/O, transactions, pools, and DB state outside typical microbenchmark scope; an integration performance test with realistic workloads is often more informative.

### 17.3. Report Template

| Strategy | C | D | Query | SQL Shape | Statements | DB Time p95 | Rows | Buffers |
|---|---:|---:|---|---|---:|---:|---:|---|
| SINGLE_TABLE | Fill | Fill | Root page | One table | Measure | Measure | Measure | Measure |
| JOINED | Fill | Fill | Root page | LEFT JOIN | Measure | Measure | Measure | Measure |
| TABLE_PER_CLASS | Fill | Fill | Root page | UNION ALL | Measure | Measure | Measure | Measure |
| SINGLE_TABLE | Fill | Fill | Subtype query | Discriminator | Measure | Measure | Measure | Measure |
| JOINED | Fill | Fill | Subtype query | Tree JOINs | Measure | Measure | Measure | Measure |
| TABLE_PER_CLASS | Fill | Fill | Subtype query | Concrete table | Measure | Measure | Measure | Measure |

The **Measure** cells must be filled with observed metrics after execution; this lesson assumes no fixed benchmark outcome. Above all, use the numbers to pinpoint **hot queries** and cost components modifiable through design.

## 18. Example: Interpreting Results and Choosing Optimizations

Suppose a project has 18 concrete subtypes and queries the root on every request, yet the UI shows only:

~~~text
Payment ID | Order ID | Amount | Occurred At | Status
~~~

If currently on JOINED, SQL may contain many LEFT JOINs even though the UI displays zero specific fields; on TABLE_PER_CLASS, it may emit many UNIONs. Optimization steps ordered by intrusiveness:

**Step 1: Choose a DTO projection.** Stop hydrating the entire hierarchy when only shared fields are needed. Remeasure SQL, row width, and latency; Hibernate may drop unneeded JOINs in JOINED.

**Step 2: Paginate properly.** Fetch only small pages with stable ORDER BY; avoid collection FETCH JOINs on lists; use Slice if count is unnecessary.

**Step 3: Index for actual conditions.** With JOINED/SINGLE_TABLE, ensure indexes exist on root/order/time and analyze execution plans; TABLE_PER_CLASS requires indexing each concrete table.

**Step 4: Reassess the model.** If the 18 subtypes differ mainly by a few fields/enums and polymorphic root lists are the core use case, SINGLE_TABLE or composition may fit better. If subtypes are completely independent and root queries are rare, keeping TABLE_PER_CLASS may make sense.

**Step 5: Plan migrations carefully.** Switching inheritance strategies requires validating schemas, IDs, constraints, data backfills, new write paths, deployment, and rollbacks. Never switch based solely on a tiny benchmark.

Crucially, **optimize queries before overhauling the system-wide model**, because changing inheritance strategies is labor-intensive and carries significant data risk.

## 19. When Should Entity Inheritance Be Avoided?

Not every Java “is-a” relationship belongs as entity inheritance. Hibernate/JPA offers two noteworthy alternatives.

### 19.1. @MappedSuperclass: Sharing Fields Without Creating a Polymorphic Entity Root

~~~java
import jakarta.persistence.*;
import java.time.Instant;

@MappedSuperclass
public abstract class AuditedRecord {
    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected AuditedRecord() {}

    protected AuditedRecord(Instant createdAt) {
        this.createdAt = createdAt;
    }

    public Instant getCreatedAt() { return createdAt; }
}

@Entity
public class CustomerRecord extends AuditedRecord {
    @Id
    private Long id;

    protected CustomerRecord() {}
}

@Entity
public class ProductRecord extends AuditedRecord {
    @Id
    private Long id;

    protected ProductRecord() {}
}
~~~

Subclasses inherit field mappings from AuditedRecord, yet **AuditedRecord is not an independent entity queryable via JPQL**. You cannot execute **select a from AuditedRecord a** as with an `@Entity` root. Thus `@MappedSuperclass` fits when the goal is purely **field structure reuse**, without needing polymorphic queries across a hierarchy.

**Note:** the snippet maps each subclass to its own table; schemas and ID strategies must be completed for a real project. If the system needs to look up all audited record types in a single query, `@MappedSuperclass` does not provide that out of the box.

### 19.2. Composition and Type-Specific Detail Tables

Another option is a Payment entity **with no JPA subclasses**, holding shared fields and a business discriminator:

~~~java
@Entity
@Table(name = "payments")
public class Payment {
    @Id
    private Long id;

    @Enumerated(EnumType.STRING)
    private PaymentKind kind;

    private BigDecimal amount;
    private Instant occurredAt;

    // Shared fields and business methods.
}
~~~

Detail data can reside in **CardPaymentDetails**, **WalletPaymentDetails**, etc. as one-to-one related entities or separate tables as needed. Root queries for Payment lists read only a **small, stable** table, while subtype details are loaded only when genuinely needed. In return, the application must ensure:

- `kind` matches the detail record created.
- One payment never holds two conflicting detail types.
- Status updates keep shared and detail parts consistent within transactions.
- APIs/domain services express per-type rules cleanly.

Composition is not automatically “faster than inheritance” in every case: if use cases always read all details and bulk-join them, cost remains. It helps **control access paths** when most use cases need shared fields, avoiding forcing the ORM to materialize a polymorphic object graph on every query.

### 19.3. Deep Entity Inheritance Can Signal Domain Conflation

If a hierarchy keeps adding levels solely to reuse two fields or one method, consider extracting:

- **Value objects** such as Money, PaymentReference.
- **Service/strategy interfaces** to handle per-type behavior.
- **@Embeddable** for value field groups.
- **@MappedSuperclass** for shared audit fields.
- **Associative entities** when the relationship itself holds attributes.

Deep inheritance is a tool, not a goal. Keeping class diagrams tidy does not mean abandoning polymorphism when the domain genuinely calls for it.

## 20. Design Decisions by Query Pattern

| Dominant Pattern | Option Worth Evaluating First | What to Measure/Verify |
|---|---|---|
| Frequent full-entity queries through root | SINGLE_TABLE or lean root + detail composition | Row width, indexes, hydration, specific-field count |
| Many specific fields, predominantly subtype queries | JOINED or TABLE_PER_CLASS | JOINs by depth, subtype indexes, UNION on root queries |
| Per-subtype NOT NULL/indexes required | JOINED or TABLE_PER_CLASS | JOIN/UNION cost vs. clear constraints |
| Root lists need only a few shared fields | DTO projection on current strategy | Whether actual SQL drops JOINs / selects fewer columns |
| Many concrete types and frequent root `Page` | SINGLE_TABLE, composition, or dedicated read model | Count/sort/pagination across JOINs or UNIONs |
| Only field sharing needed, no polymorphic queries | @MappedSuperclass | No polymorphic root JPQL available |
| Tree growing deeper solely for code reuse | Flatten inheritance, use composition | Migrations and business contracts |

**Practical selection process:** list hot queries → identify root/subtypes and needed fields → estimate growth of C/D/R/W → build prototype schemas/mappings → inspect SQL and execution plans → decide based on measured data.

## 21. Common Reasoning Pitfalls

| Claim or Symptom | Why It Is Inaccurate | Remediation |
|---|---|---|
| “It's only one SQL query, so it must be fast.” | One SQL query can JOIN 20 tables or UNION 30 branches. | Inspect SQL shape, plan, rows, and buffers. |
| “JOINED is always slow because it has JOINs.” | PK JOINs over few rows with good indexes can be very fast. | Measure actual timing and I/O. |
| “SINGLE_TABLE is always fastest.” | Tables can get very wide; full-entity queries pull unneeded columns. | Use projections; evaluate width/indexes/constraints. |
| “TABLE_PER_CLASS is super fast because each table is small.” | Root queries can UNION every table and sort globally. | Measure root lists, counts, and paging. |
| “Adding one subclass won't affect old queries.” | Polymorphic root queries can widen / add JOINs / add UNIONs. | Re-check SQL after increasing C. |
| “Depth is only a Java design choice, with no SQL impact.” | JOINED may traverse every level of a deep subtype. | Measure leaf queries as D grows. |
| “LAZY `@ManyToOne` has nothing to do with inheritance.” | Initializing a lazy base reference requires Hibernate to resolve and load the subclass. | Inspect lazy SQL and N+1 queries. |
| “DTOs always eliminate all JOINs/UNIONs.” | TABLE_PER_CLASS roots may still need UNIONs; querying subclass fields still hits their tables. | Read generated SQL for projections. |
| “LIMIT 20 means the DB reads only 20 rows.” | Sorts/UNIONs/joins may process many rows prior to LIMIT. | Inspect actual rows, sorts, and buffers. |
| “H2 benchmarks match PostgreSQL.” | Planners, indexes, dialects, and execution engines differ. | Test against the target DB or Testcontainers. |
| “Indexing every subtype column is always good.” | Indexes increase write overhead, storage, and maintenance. | Select indexes per workload/plan. |
| “Changing `@Inheritance` completes the migration.” | Tables, IDs, FKs, data, and queries must be restructured. | Plan phased migrations and verify. |

## 22. Practice Exercises with Many Subtypes and Levels

### Exercise 1 — Observing SQL Shapes

Create Payment with CardPayment, WalletPayment, BankTransferPayment, and CashPayment using SINGLE_TABLE. Insert equivalent test data for all four types; run:

~~~java
select p from Payment p
select p from CardPayment p
select p.id, p.amount from Payment p
select count(p) from Payment p
~~~

Record the selected columns, discriminator filtering, and statement count.

### Exercise 2 — Switching to JOINED in a Separate Experimental Schema

Create the same record counts under JOINED, keeping shared fields at the root and specific fields in subtype tables. Rerun all four queries. Add a new concrete subtype level beneath CardPayment and observe JOIN counts on leaf and root queries. Run EXPLAIN ANALYZE on Hibernate-generated SQL.

### Exercise 3 — Switching to TABLE_PER_CLASS

Create a fresh schema with one table per concrete subtype, using a shared sequence and equivalent fields. Run root queries, subtype queries, counts, and a 20-record Page. Scale concrete types up to 12 or 24 in a controlled experiment; record UNION branch counts and plan differences.

### Exercise 4 — Selecting Only Required Fields

Across all three strategies, compare:

~~~java
select p from Payment p
~~~

with:

~~~java
select new com.example.shop.payment.PaymentListRow(
    p.id, p.orderId, p.amount, p.occurredAt
)
from Payment p
~~~

Explain which strategy eliminates JOINs, which still requires UNIONs, and how reducing fields affects bytes transferred and hydration.

### Exercise 5 — Attaching Lazy References and Checking N+1

Add Invoice pointing to Payment, create 100 invoices across multiple payment types, load the invoice list, and read `Payment.amount` in a loop. Count statements and inspect SQL. Then try projections or appropriate batch fetching and compare with measured metrics.

### Exercise 6 — Writing an Evidence-Based Conclusion

Evaluate a hypothetical workload:

- **80% of requests:** 20-item Payment page needing only amount/occurredAt.
- **15% of requests:** viewing details of a single CardPayment.
- **5% of requests:** monthly SUM(amount) report across all payments.
- The tree will grow from 4 to 16 subtypes; depth from 2 to 4.

Present your chosen strategy, SQL shapes for the three use cases, expected indexes, risks as C/D grow, and what benchmark results would make you reverse your decision. There is no single universal answer without knowing record volumes and data skew.

## 23. Principles to Remember

As subclass count or depth grows, ORM query costs must be analyzed in terms of **physical data shape**:

1. **SINGLE_TABLE:** polymorphism on one table, paying no extra JOIN/UNION cost with depth, though the table can widen as subtype count and specific fields grow.
2. **JOINED:** data normalized across tables; leaf queries may join along depth, and full-entity root polymorphic queries may join across many subclass branches.
3. **TABLE_PER_CLASS:** leaf queries are usually simple on one concrete table, whereas root polymorphic queries must unify multiple tables, typically via UNION ALL; concrete subtype count complicates consolidated queries.
4. **Query shape drives cost:** loading full root entities, filtering subtypes, fetching DTOs only, COUNT, aggregates, paging, or initializing lazy references are distinct problems.
5. **Do not optimize by annotation count:** inspect Hibernate-generated SQL, real data, indexes, execution plans, latency, and memory. Fewer SQL statements are not automatically cheaper.
6. **Redesign when needs shift:** `@MappedSuperclass` or composition can fit better than entity inheritance if the goal is merely field reuse or most screens need only shared data.

Good inheritance design in Hibernate is one where **concrete types and depth can grow while critical queries keep understood, controlled costs**. That starts from use cases, monitoring polymorphic SQL, and measuring on the target database—not guessing performance from Java class diagrams.
