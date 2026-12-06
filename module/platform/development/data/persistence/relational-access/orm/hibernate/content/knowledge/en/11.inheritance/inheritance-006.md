# Polymorphic Queries and the Tables or Joins Used in Hibernate

An inheritance model in Java allows declaring a variable of a parent type that holds an instance of a child class. Hibernate extends that idea to ORM queries: when running `select p from Payment p`, the result can contain `CardPayment`, `BankTransferPayment`, and `CashPayment`, even though the HQL/JPQL query mentions only `Payment`. This is a **polymorphic query**.

Notably, **the exact same Java query can be translated by Hibernate into very different SQL structures**, depending on the inheritance mapping strategy:

- **`SINGLE_TABLE`:** all classes in the hierarchy reside in **a single table**; a discriminator or equivalent type-identification mechanism indicates which subclass a row belongs to.
- **`JOINED`:** shared data resides in the **root table**, while subclass-specific data resides in **child tables whose primary key also references the root table**; queries needing state from multiple subtypes may have to **JOIN** these tables.
- **`TABLE_PER_CLASS`:** concrete classes have **separate tables containing inherited columns as well**; querying from the parent type usually requires **`UNION ALL`** or an equivalent SQL construct across child tables.
- **`@MappedSuperclass`:** only reuses mapping for child classes; the superclass itself **is not an entity**, so there is no JPA polymorphic query starting from that superclass.

This lesson focuses on how Hibernate determines **which subtypes must be queried, which tables must be accessed, which JOINs/UNIONs are generated, and the data-reading cost**. Inspecting actual SQL and execution plans is the ultimate verification.

> Examples use `jakarta.persistence` and Hibernate ORM 6.x behavior; Hibernate 5 uses `javax.persistence`. SQL illustrations follow PostgreSQL and are simplified for learning. Alias names, discriminator columns, `CASE` expressions, predicate pushdown into `UNION` branches, and exact SQL statement counts may vary by Hibernate version, dialect, mapping, fetch plan, and database optimizer. Do not test business logic by asserting SQL matches an illustrative example verbatim.

## 1. What Is a Polymorphic Query Querying?

Suppose a payment system has the class structure:

~~~mermaid
classDiagram
    class Payment {
        <<abstract>>
        Long id
        BigDecimal amount
    }
    class CardPayment {
        String cardLastFour
    }
    class BankTransferPayment {
        String bankReference
    }
    class CashPayment {
        String receiptCode
    }
    Payment <|-- CardPayment
    Payment <|-- BankTransferPayment
    Payment <|-- CashPayment
~~~

A card payment is a `CardPayment`, and **simultaneously** a `Payment`. Therefore:

~~~java
List<Payment> payments = entityManager.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
~~~

This list may contain:

~~~text
payments[0] -> CardPayment          (id=101, amount=120.00)
payments[1] -> BankTransferPayment  (id=102, amount=300.00)
payments[2] -> CashPayment          (id=103, amount=45.00)
~~~

Hibernate does not return a `Payment` copy “stripped of subtype information” when a data row represents a `CardPayment`. When a query returns entities, the ORM must determine the appropriate **concrete type** to instantiate or look up a managed object in the persistence context.

### Three Query Forms to Distinguish

| HQL/JPQL | Meaning | Result Set |
|---|---|---|
| `from Payment p` | Queries the root entity and subtypes in the hierarchy. | Payments of every concrete class under `Payment`. |
| `from CardPayment p` | Queries a specific subtype; if that subtype itself has entity subclasses, the query is also polymorphic within that branch. | Payments of type CardPayment or its subtypes. |
| `from Payment p where type(p) = CardPayment` | Queries the root while filtering by a specific entity type. | Entities whose runtime entity type is exact `CardPayment`; differs from Java `instanceof` if multiple inheritance levels exist. |

A query **returning subtypes via a parent type** is polymorphic, yet `SELECT` itself is only an ORM expression. The generated SQL depends on the mapped table layout.

## 2. Shared Entity Model for Reading Examples

The first part uses `SINGLE_TABLE` to provide a concrete class template. In subsequent sections, we **swap only the mapping strategy and DDL** while keeping the same Java hierarchy. These options are **mutually exclusive alternatives**, not three `@Inheritance` annotations placed simultaneously on one entity.

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "payment")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 20
)
@SequenceGenerator(
    name = "payment_id_gen",
    sequenceName = "payment_seq",
    allocationSize = 1
)
public abstract class Payment {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_gen"
    )
    private Long id;

    @Column(name = "amount", nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;

    protected Payment() {}

    protected Payment(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }
        this.amount = amount;
    }

    public Long getId() { return id; }
    public BigDecimal getAmount() { return amount; }
}
~~~

Three subtypes:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    @Column(name = "card_last_four", length = 4)
    private String cardLastFour;

    protected CardPayment() {}

    public CardPayment(BigDecimal amount, String cardLastFour) {
        super(amount);
        this.cardLastFour = cardLastFour;
    }

    public String getCardLastFour() { return cardLastFour; }
}

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", length = 80)
    private String bankReference;

    protected BankTransferPayment() {}

    public BankTransferPayment(BigDecimal amount, String bankReference) {
        super(amount);
        this.bankReference = bankReference;
    }

    public String getBankReference() { return bankReference; }
}

@Entity
@DiscriminatorValue("CASH")
public class CashPayment extends Payment {
    @Column(name = "receipt_code", length = 80)
    private String receiptCode;

    protected CashPayment() {}

    public CashPayment(BigDecimal amount, String receiptCode) {
        super(amount);
        this.receiptCode = receiptCode;
    }

    public String getReceiptCode() { return receiptCode; }
}
~~~

Each `@Entity` defaults its entity name to the Java class name. `Payment`, though `abstract`, remains a **valid entity root for writing queries**, unlike `@MappedSuperclass`.

### Creating Data and Querying in a Transaction

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

entityManager.persist(
    new CardPayment(new BigDecimal("120.00"), "4242")
);
entityManager.persist(
    new BankTransferPayment(new BigDecimal("300.00"), "BANK-778")
);
entityManager.persist(
    new CashPayment(new BigDecimal("45.00"), "CASH-013")
);

tx.commit();

List<Payment> all = entityManager.createQuery(
    "select p from Payment p order by p.id",
    Payment.class
).getResultList();
~~~

With `SEQUENCE`, Hibernate can obtain IDs before running `INSERT`. The focus here is comparing **SQL when reading polymorphic entities**, so the example uses a simple generator; on real systems, identifier strategies and batching also affect write SQL.

## 3. From Entity Query to Hierarchy SQL

Logical steps:

~~~mermaid
flowchart TD
    A["JPQL: select p from Payment p"] --> B["Hibernate recognizes Payment as entity root"]
    B --> C["Metadata: subtypes and inheritance strategy"]
    C --> D{"Strategy"}
    D -- "SINGLE_TABLE" --> E["SELECT from one table + type discriminator"]
    D -- "JOINED" --> F["SELECT root table + JOIN needed subtype tables"]
    D -- "TABLE_PER_CLASS" --> G["SELECT/UNION concrete tables"]
    E --> H["JDBC ResultSet"]
    F --> H
    G --> H
    H --> I["Determine entity type and ID"]
    I --> J["Assemble subtype state into managed entity"]
~~~

Hibernate holds metadata about `@Inheritance`, concrete classes, each attribute's column/table, discriminators (if any), and associations. When processing HQL/JPQL, the ORM constructs a query representation and translates it to a dialect-compatible SQL AST/execution plan. JDBC results are used to determine identity and populate an entity of the right subtype.

**`select p from Payment p` does not always have to fetch every column of every subtype table.** If the query selects only `p.id`, `count(p)`, or a DTO projection, Hibernate can generate simpler SQL because it does not need to construct full subtype entities. Queries returning **entities** (`select p`) and queries returning **scalars** (`select p.id`) have different data requirements.

The following sections examine those differences per inheritance strategy.

## 4. SINGLE_TABLE: One Table Represents the Entire Hierarchy

### 4.1. Schema

With `InheritanceType.SINGLE_TABLE`, all data for every `Payment` resides in **one** table:

~~~sql
CREATE SEQUENCE payment_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE payment (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(15, 2) NOT NULL,
    payment_kind VARCHAR(20) NOT NULL,
    card_last_four VARCHAR(4),
    bank_reference VARCHAR(80),
    receipt_code VARCHAR(80)
);
~~~

Data:

~~~text
payment
+-----+--------+--------------+----------------+----------------+--------------+
| id  | amount | payment_kind | card_last_four | bank_reference | receipt_code |
+-----+--------+--------------+----------------+----------------+--------------+
| 101 | 120.00 | CARD         | 4242           | NULL           | NULL         |
| 102 | 300.00 | BANK         | NULL           | BANK-778       | NULL         |
| 103 | 45.00  | CASH         | NULL           | NULL           | CASH-013     |
+-----+--------+--------------+----------------+----------------+--------------+
~~~

The discriminator `payment_kind` tells Hibernate whether a row is `CardPayment`, `BankTransferPayment`, or `CashPayment`. The root carries `@DiscriminatorColumn`; each child class has a matching `@DiscriminatorValue`. If explicit configuration is omitted, Hibernate has discriminator defaults, but do not rely on default column names/values when a schema already exists.

### 4.2. Polymorphic Query from the Root

JPQL:

~~~java
List<Payment> payments = entityManager.createQuery(
    "select p from Payment p order by p.id",
    Payment.class
).getResultList();
~~~

Illustrative SQL:

~~~sql
SELECT
    p.id,
    p.amount,
    p.payment_kind,
    p.card_last_four,
    p.bank_reference,
    p.receipt_code
FROM payment p
ORDER BY p.id;
~~~

**No inheritance table JOINs or UNIONs are needed.** SQL reads one table, and Hibernate inspects `payment_kind` to determine the Java entity subtype when materializing each row.

If the query filters by amount:

~~~java
List<Payment> large = entityManager.createQuery(
    "select p from Payment p where p.amount >= :min",
    Payment.class
).setParameter("min", new BigDecimal("100.00"))
 .getResultList();
~~~

The database reads only `payment` and evaluates `amount`; without a subtype condition, results still include all payment types.

### 4.3. Querying One Child Class

~~~java
List<CardPayment> cards = entityManager.createQuery(
    "select c from CardPayment c",
    CardPayment.class
).getResultList();
~~~

Equivalent SQL:

~~~sql
SELECT p.id, p.amount, p.payment_kind, p.card_last_four
FROM payment p
WHERE p.payment_kind = 'CARD';
~~~

Hibernate uses the discriminator to restrict rows to the subtype. If there are multiple levels below `CardPayment`, the subtype query predicate must cover all concrete descendants in the hierarchy, not necessarily just a single discriminator value.

### 4.4. Filtering Type While Still Querying Root

~~~java
List<Payment> cards = entityManager.createQuery(
    "select p from Payment p where type(p) = CardPayment",
    Payment.class
).getResultList();
~~~

With `SINGLE_TABLE`, the `TYPE` condition can translate into:

~~~sql
SELECT ...
FROM payment p
WHERE p.payment_kind = 'CARD';
~~~

This is a structural SQL advantage: type filtering can rely on the discriminator column in the same table; the database can use an index or statistics on that column where appropriate.

### 4.5. Costs and Constraints

SINGLE_TABLE keeps polymorphic queries simple because **one table holds all subtypes**. In return:

- The table can grow very wide when the hierarchy has many subtypes with specific fields.
- Columns used by only one subtype typically must be nullable at the table level so rows of other subtypes can be stored.
- `@Column(nullable = false)` on a `CardPayment`-only field cannot turn that column into table-wide `NOT NULL` while still allowing `BANK`/`CASH` rows to be saved. If per-subtype enforcement is needed, consider discriminator-based `CHECK` constraints or appropriate validation.
- Indexes on subtype columns help only a subset of rows; measure size, selectivity, and execution plans.

Example of a discriminator-based check constraint in PostgreSQL:

~~~sql
ALTER TABLE payment ADD CONSTRAINT ck_payment_card
CHECK (
    payment_kind <> 'CARD'
    OR card_last_four IS NOT NULL
);
~~~

This constraint adds the invariant “if CARD, then card_last_four must be present” without making the column `NOT NULL` for every row. JPA mappings and DDL must stay consistent.

## 5. JOINED: One Root Table and a Separate Table per Subtype

### 5.1. Mapping

With the same `Payment` hierarchy, swap annotations on the root:

~~~java
@Entity
@Table(name = "payment")
@Inheritance(strategy = InheritanceType.JOINED)
@SequenceGenerator(
    name = "payment_id_gen",
    sequenceName = "payment_seq",
    allocationSize = 1
)
public abstract class Payment {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_gen"
    )
    private Long id;

    @Column(name = "amount", nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;
    // constructors/getters as in the shared example
}
~~~

On subtypes, declare table names and join keys:

~~~java
@Entity
@Table(name = "card_payment")
@PrimaryKeyJoinColumn(name = "payment_id")
public class CardPayment extends Payment {
    @Column(name = "card_last_four", nullable = false, length = 4)
    private String cardLastFour;
    // constructor/getter ...
}

@Entity
@Table(name = "bank_payment")
@PrimaryKeyJoinColumn(name = "payment_id")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", nullable = false, length = 80)
    private String bankReference;
    // constructor/getter ...
}

@Entity
@Table(name = "cash_payment")
@PrimaryKeyJoinColumn(name = "payment_id")
public class CashPayment extends Payment {
    @Column(name = "receipt_code", nullable = false, length = 80)
    private String receiptCode;
    // constructor/getter ...
}
~~~

The code above is **mapping specifically illustrating the JOINED option**. In implementation, subtypes still need constructors, fields, and logic as in the `SINGLE_TABLE` example; do not keep mandatory `@DiscriminatorValue` annotations from the previous option just from copying code. Hibernate can use an explicit discriminator in JOINED if configured, yet JOINED does not require a physical discriminator to resolve subtypes.

### 5.2. Schema

~~~sql
CREATE SEQUENCE payment_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE payment (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(15,2) NOT NULL
);

CREATE TABLE card_payment (
    payment_id BIGINT PRIMARY KEY,
    card_last_four VARCHAR(4) NOT NULL,
    CONSTRAINT fk_card_payment
        FOREIGN KEY (payment_id) REFERENCES payment(id)
);

CREATE TABLE bank_payment (
    payment_id BIGINT PRIMARY KEY,
    bank_reference VARCHAR(80) NOT NULL,
    CONSTRAINT fk_bank_payment
        FOREIGN KEY (payment_id) REFERENCES payment(id)
);

CREATE TABLE cash_payment (
    payment_id BIGINT PRIMARY KEY,
    receipt_code VARCHAR(80) NOT NULL,
    CONSTRAINT fk_cash_payment
        FOREIGN KEY (payment_id) REFERENCES payment(id)
);
~~~

~~~text
payment                  card_payment        bank_payment        cash_payment
+-----+--------+         +------------+     +------------+      +------------+
| id  | amount |         | payment_id |     | payment_id |      | payment_id |
+-----+--------+         +------------+     +------------+      +------------+
| 101 | 120.00 |<--------| 101        |     |            |      |            |
| 102 | 300.00 |<------------------------------- 102       |      |            |
| 103 | 45.00  |<--------------------------------------------------- 103      |
+-----+--------+
~~~

Each concrete entity consists of **one row in the root table** and **one row in the corresponding subtype table**, using the same ID. `card_payment.payment_id` is both the **primary key and foreign key** to `payment.id`; shared fields like `amount` are not repeated in subtype tables.

### 5.3. Polymorphic Queries from the Root May Require Multiple LEFT JOINs

The JPQL stays the same:

~~~java
List<Payment> payments = entityManager.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();
~~~

Illustrative SQL:

~~~sql
SELECT
    p.id,
    p.amount,
    c.card_last_four,
    b.bank_reference,
    x.receipt_code,
    CASE
        WHEN c.payment_id IS NOT NULL THEN 'CARD'
        WHEN b.payment_id IS NOT NULL THEN 'BANK'
        WHEN x.payment_id IS NOT NULL THEN 'CASH'
    END AS concrete_type
FROM payment p
LEFT JOIN card_payment c ON c.payment_id = p.id
LEFT JOIN bank_payment b ON b.payment_id = p.id
LEFT JOIN cash_payment x ON x.payment_id = p.id;
~~~

Hibernate must know the subtype of each `Payment` to materialize the right object. Without a discriminator stored in the parent table, one way to determine the subtype is checking which child table has a row, expressible via `CASE` and `LEFT JOIN`s. In Hibernate mappings with a physical discriminator, type resolution can differ. Some queries/projections are also optimized to join only the tables genuinely needed.

**Why LEFT JOIN?** When reading all payments, a `CardPayment` row has no row in `bank_payment` or `cash_payment`. Using `INNER JOIN` across all child tables would filter out rows belonging to other subtypes.

With a hierarchy having many subtypes, reading full entities from the root can produce SQL with many JOINs. Do not conclude, however, that Hibernate always joins every subclass table in every query: projections, filters, discriminators, and SQL AST construction can eliminate or alter unnecessary joins.

### 5.4. Querying One Subtype Joins the Root Table with the Child Table

~~~java
List<CardPayment> cards = entityManager.createQuery(
    "select c from CardPayment c",
    CardPayment.class
).getResultList();
~~~

General SQL:

~~~sql
SELECT p.id, p.amount, c.card_last_four
FROM card_payment c
JOIN payment p ON p.id = c.payment_id;
~~~

A `CardPayment` needs both `amount` (root table) and `card_last_four` (child table), so joining those two tables is natural. There is no need to join `bank_payment` or `cash_payment` when the concrete subtype is fixed and the query requires nothing from those tables.

### 5.5. Selecting Only Shared Fields Can Avoid Child Joins

~~~java
List<BigDecimal> amounts = entityManager.createQuery(
    "select p.amount from Payment p",
    BigDecimal.class
).getResultList();
~~~

Minimal SQL can be:

~~~sql
SELECT p.amount FROM payment p;
~~~

Because the projection fetches only a scalar `amount` from the root table, the database does not necessarily need to touch subtype tables. This differs from `select p`: returning **managed concrete entities** requires Hibernate to know the concrete type and appropriate state.

### 5.6. Costs and Data Rules

JOINED keeps schemas better normalized, allowing `NOT NULL` on subtype-specific columns in each child table. In return:

- Root queries returning full entities can involve multiple `LEFT JOIN`s.
- Inserting a subtype usually requires inserting a row in the root table and then in the child table; deleting must preserve FK integrity.
- Filtering or sorting by subtype fields may require joining the corresponding table.
- Child table primary keys act as PK/FK, so appropriate constraints/indexes should exist.
- An FK from subtype to root **does not automatically ensure** every root row has exactly one subtype row; if manual DB edits happen, the schema must be controlled to prevent orphan parent rows or IDs appearing in multiple subtype tables.

Even if the root is abstract, the database can still contain a `payment` row without a subtype row if a script inserts erroneously without extra controls. The ORM does not completely replace a data integrity strategy.

## 6. TABLE_PER_CLASS: Each Concrete Class Contains All Columns Self-Contained

### 6.1. Mapping

In this standalone alternative, change the root to:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
@SequenceGenerator(
    name = "payment_id_gen",
    sequenceName = "payment_seq",
    allocationSize = 1
)
public abstract class Payment {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "payment_id_gen"
    )
    private Long id;

    @Column(name = "amount", nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;
    // constructors/getters ...
}
~~~

Subtypes:

~~~java
@Entity
@Table(name = "card_payment")
public class CardPayment extends Payment {
    @Column(name = "card_last_four", nullable = false, length = 4)
    private String cardLastFour;
}

@Entity
@Table(name = "bank_payment")
public class BankTransferPayment extends Payment {
    @Column(name = "bank_reference", nullable = false, length = 80)
    private String bankReference;
}

@Entity
@Table(name = "cash_payment")
public class CashPayment extends Payment {
    @Column(name = "receipt_code", nullable = false, length = 80)
    private String receiptCode;
}
~~~

These short snippets focus on annotations; complete entities still need no-arg constructors, fields, getters, and domain methods as in the template. With `TABLE_PER_CLASS`, do not rely on a shared discriminator column on a root table because **there is no physical root table** when the root is abstract.

### 6.2. Schema

~~~sql
CREATE SEQUENCE payment_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE card_payment (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(15,2) NOT NULL,
    card_last_four VARCHAR(4) NOT NULL
);

CREATE TABLE bank_payment (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(15,2) NOT NULL,
    bank_reference VARCHAR(80) NOT NULL
);

CREATE TABLE cash_payment (
    id BIGINT PRIMARY KEY,
    amount NUMERIC(15,2) NOT NULL,
    receipt_code VARCHAR(80) NOT NULL
);
~~~

Inherited columns such as `id` and `amount` are **duplicated in schema terms** in each concrete table. There is no `payment` table to join with child tables when reading a single subtype.

### 6.3. Querying a Specific Subtype Needs Only the Subtype's Table

~~~java
List<CardPayment> cards = entityManager.createQuery(
    "select c from CardPayment c",
    CardPayment.class
).getResultList();
~~~

Illustrative SQL:

~~~sql
SELECT c.id, c.amount, c.card_last_four
FROM card_payment c;
~~~

There is no `JOIN payment` because shared data already lives in `card_payment`. If the application primarily queries individual subtypes separately, this query form can be straightforward.

### 6.4. Querying the Root Must Combine Concrete Tables

~~~java
List<Payment> payments = entityManager.createQuery(
    "select p from Payment p order by p.id",
    Payment.class
).getResultList();
~~~

Conceptual SQL may use `UNION ALL`:

~~~sql
SELECT u.id,
       u.amount,
       u.card_last_four,
       u.bank_reference,
       u.receipt_code,
       u.entity_type
FROM (
    SELECT c.id,
           c.amount,
           c.card_last_four,
           CAST(NULL AS VARCHAR(80)) AS bank_reference,
           CAST(NULL AS VARCHAR(80)) AS receipt_code,
           'CARD' AS entity_type
    FROM card_payment c

    UNION ALL

    SELECT b.id,
           b.amount,
           CAST(NULL AS VARCHAR(4)) AS card_last_four,
           b.bank_reference,
           CAST(NULL AS VARCHAR(80)) AS receipt_code,
           'BANK' AS entity_type
    FROM bank_payment b

    UNION ALL

    SELECT x.id,
           x.amount,
           CAST(NULL AS VARCHAR(4)) AS card_last_four,
           CAST(NULL AS VARCHAR(80)) AS bank_reference,
           x.receipt_code,
           'CASH' AS entity_type
    FROM cash_payment x
) u
ORDER BY u.id;
~~~

Each SELECT branch must produce **compatible column counts and data types**. `NULL` values for other subtypes' fields can be cast, while an `entity_type` column (exact name depends on how Hibernate renders SQL) tells the ORM which table branch the row came from. Queries selecting only shared fields may use a `UNION ALL` with fewer columns; not every root query combines every field.

**`UNION ALL` vs. `UNION`:** `UNION ALL` preserves rows from every branch without deduplicating across the entire output like `UNION`. With this inheritance, Hibernate must distinguish concrete entities by identity/type, so preserving every row from each table is appropriate. The database may choose scan, append, and sort plans depending on the query.

### 6.5. Filtering Subtypes in a Root Query

~~~java
List<Payment> cards = entityManager.createQuery(
    "select p from Payment p where type(p) = CardPayment",
    Payment.class
).getResultList();
~~~

Hibernate can simplify the plan to query only `card_payment` or apply predicates eliminating other `UNION` branches. Do not assume a root query with `TYPE` must always scan every table: the HQL/SQL translator and DB optimizer can prune irrelevant branches.

### 6.6. One ID Namespace for the Entire Hierarchy

Because there is no unified parent table enforcing uniqueness via one shared PK, subtypes require a consistent ID allocation rule if the application identifies objects by `Payment` + ID. Hibernate generally requires a generator capable of issuing keys **unique across the entire hierarchy**; for example, using a shared `payment_seq` sequence.

Do not let each concrete table use its own `IDENTITY` starting from 1 and assume `Payment(1)` always corresponds to one entity: `card_payment.id = 1` and `bank_payment.id = 1` could coexist, violating polymorphic entity identity semantics. In Hibernate, identity generation is unsuitable/unsupported for standard union-subclass models in that manner; prefer a shared sequence or table generator.

### 6.7. Difficulties with FK Relationships to the Parent Type

Suppose a `refund` table has a `payment_id` column and wants `@ManyToOne Payment payment`. With `SINGLE_TABLE` or `JOINED`, the DB has a `payment(id)` table for the foreign key to reference. With `TABLE_PER_CLASS` and an abstract root, **there is no `payment` table**:

~~~text
refund.payment_id --> ?
                      card_payment.id
                      bank_payment.id
                      cash_payment.id
~~~

A standard relational FK cannot automatically reference “one of three tables” with a single constraint. Hibernate may provide mapping/query mechanisms for polymorphic associations in certain cases, yet **database-level FK integrity** is complex and often requires redesigning (e.g., a separate root table, splitting associations, or a different schema layout).

This is a major architectural factor when choosing `TABLE_PER_CLASS`, beyond `UNION ALL` query costs.

## 7. MAPPED_SUPERCLASS: Sharing Fields Without Querying the Root

A class annotated with `@MappedSuperclass` only supplies fields/mappings to child entities:

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@MappedSuperclass
public abstract class BasePaymentFields {
    @Id
    private Long id;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal amount;
}

@Entity
@Table(name = "card_payment")
public class CardPayment extends BasePaymentFields {
    private String cardLastFour;
}

@Entity
@Table(name = "bank_payment")
public class BankTransferPayment extends BasePaymentFields {
    private String bankReference;
}
~~~

With this approach:

~~~java
entityManager.createQuery(
    "select p from BasePaymentFields p",
    BasePaymentFields.class
);
~~~

is not a valid JPA root entity query, because `BasePaymentFields` **is not an entity**. Some Hibernate HQL extensions support implicit polymorphism over interfaces/non-entity types under specific rules, but do not confuse those extensions with standard JPA `@Inheritance` on an entity root, nor rely on them for portable repository designs.

If you want to query:

~~~java
List<CardPayment> cards = entityManager.createQuery(
    "select c from CardPayment c",
    CardPayment.class
).getResultList();
~~~

then `CardPayment` can be mapped to its own table with the inherited columns. However, `select p from BasePaymentFields p` does not automatically become a JPA `UNION ALL` just because multiple entities extend a shared superclass.

**Rule to Remember:** `@Entity + @Inheritance` creates an entity hierarchy capable of polymorphic queries; `@MappedSuperclass` reuses field mappings without creating an entity type or query root.

## 8. Summary Table: Which Tables Does a Root Query Access?

For the query:

~~~jpql
select p from Payment p
~~~

and a three-subtype hierarchy, the typical SQL structure is:

| Strategy | Data Tables | How All Subtypes Are Returned | How Subtypes Are Identified |
|---|---|---|---|
| `SINGLE_TABLE` | One `payment` table | One `SELECT FROM payment`; no inheritance joins needed | Discriminator column `payment_kind` or equivalent type metadata. |
| `JOINED` | `payment` and `card_payment`, `bank_payment`, `cash_payment` tables | `SELECT` root table with `LEFT JOIN`s needed to load/identify subtypes, or equivalent plan | Discriminator if present, or row presence in subtype tables. |
| `TABLE_PER_CLASS` | Concrete tables; no root table when root is abstract | `UNION ALL` of concrete branches or equivalent construct | Selected table branch / synthetic discriminator. |
| `@MappedSuperclass` | Independent child entity tables | No corresponding JPA root query | No entity root for the superclass. |

Comparison when querying **only a single subtype**:

| Strategy | `select c from CardPayment c` Can Use |
|---|---|
| `SINGLE_TABLE` | `payment` table + condition `payment_kind = 'CARD'`. |
| `JOINED` | `card_payment JOIN payment` by PK/FK; no sibling tables needed. |
| `TABLE_PER_CLASS` | Only `card_payment` table; no union needed if there are no child subtypes. |
| `@MappedSuperclass` | `CardPayment`'s table, since querying the subtype is a valid entity query. |

These table counts represent the **typical model for loading full entities**, not a guarantee that every Hibernate query emits as many JOINs as subtypes. Query projections, `TYPE` filters, fetch plans, caching, and SQL optimizers can produce different actual plans.

## 9. `TYPE()`: Querying by Entity Subtype

JPQL provides the `TYPE(entityAlias)` expression to filter/group by entity type.

### Selecting Exactly One Subtype

~~~java
List<Payment> cards = entityManager.createQuery(
    "select p from Payment p where type(p) = CardPayment",
    Payment.class
).getResultList();
~~~

`CardPayment` in HQL/JPQL is the **entity type name**, not a string `'CARD'`. The physical discriminator holding `'CARD'` is a mapping detail; Hibernate translates the type expression into SQL conditions appropriate for each inheritance strategy.

### Selecting a Set of Subtypes

~~~java
List<Payment> nonCash = entityManager.createQuery(
    """
    select p
    from Payment p
    where type(p) in (CardPayment, BankTransferPayment)
    """,
    Payment.class
).getResultList();
~~~

With `SINGLE_TABLE`, SQL can be:

~~~sql
SELECT ...
FROM payment p
WHERE p.payment_kind IN ('CARD', 'BANK');
~~~

With `JOINED`, the type condition may rely on a discriminator or child tables. With `TABLE_PER_CLASS`, Hibernate can omit the `cash_payment` branch from the `UNION`. The Java result expresses the same condition, while the SQL paths differ.

### Aggregating by Subtype

~~~java
List<Object[]> counts = entityManager.createQuery(
    """
    select type(p), count(p)
    from Payment p
    group by type(p)
    """,
    Object[].class
).getResultList();
~~~

The logical result can be three pairs of (entity class, count). Database `GROUP BY` may group by discriminator, case expression, or union synthetic type column. This query form supports per-type count reports, though remember the optimizer may scan most of the hierarchy data.

### What If a Subtype Has Deeper Child Classes?

Suppose `PremiumCardPayment extends CardPayment` is an `@Entity`. Querying `from CardPayment` includes matching descendants, whereas `type(p) = CardPayment` requires the **exact entity type** under `TYPE` semantics. If you want both `CardPayment` and its children, query from the subtype or adjust the type condition to cover the desired concrete types. Do not use exact `TYPE` when business logic needs every inherited class in that branch.

## 10. `TREAT()`: Accessing Subtype-Specific Attributes

When HQL variable `p` has declared type `Payment`, fields such as `cardLastFour` **are not on the parent class**. To access subtype fields explicitly and standardly, use `TREAT`:

~~~java
List<Payment> matched = entityManager.createQuery(
    """
    select p
    from Payment p
    where type(p) = CardPayment
      and treat(p as CardPayment).cardLastFour = :lastFour
    """,
    Payment.class
).setParameter("lastFour", "4242")
 .getResultList();
~~~

`TREAT(p AS CardPayment)` is a **conditional downcast by entity type** within the query. It does not convert rows of other subtypes into `CardPayment` in the database; Hibernate uses it to know where SQL should reference `cardLastFour`.

Depending on strategy, the expression involves:

- `SINGLE_TABLE`: `payment.card_last_four` column, typically paired with discriminator conditions.
- `JOINED`: `card_payment.card_last_four` column, requiring access/join to the subtype table in a root query.
- `TABLE_PER_CLASS`: column on the `card_payment` branch in the union, or a query simplified to that branch.

### Why Include an Explicit `TYPE` Condition?

`TREAT` semantics and null handling—especially across different join types—follow specific JPA/provider rules. For “fetch only card payments with last 4 digits ...,” adding `TYPE(p) = CardPayment` makes the filtering intent explicit. When child subtypes must be included, adjust the type condition accordingly.

### HQL May Have Proprietary Syntax

Hibernate HQL supports extended polymorphism and downcast expressions. However, when portability across providers is desired, prefer standard JPQL `TYPE`/`TREAT` expressions supported by your Jakarta Persistence version. For complex queries, inspect actual SQL rather than assuming Hibernate always uses the same JOIN.

## 11. Root Queries, Subtype Queries, and Projections: Three Different Costs

Consider three HQL queries:

~~~jpql
-- A: returns full entities at the hierarchy root
select p from Payment p

-- B: returns full entities of one subtype
select c from CardPayment c

-- C: selects only scalars defined on the root
select p.id, p.amount from Payment p
~~~

With `JOINED`:

- A may need to JOIN multiple subtype tables to determine concrete types and load full entity state.
- B usually needs to JOIN only `payment` with `card_payment`.
- C can potentially read only `payment` without touching subtype tables.

With `TABLE_PER_CLASS`:

- A typically needs `UNION ALL` of concrete tables, potentially with a subtype column.
- B usually reads a single `card_payment` table.
- C may still need `UNION ALL` because `id` and `amount` columns are spread across **multiple concrete tables**.

With `SINGLE_TABLE`:

- All three usually access only `payment`; the main differences lie in selected columns, discriminator filters, and indexes/plans.

**Query optimization takeaway:** If an endpoint only needs a list of IDs, total amounts, or a small DTO, **projections** can substantially reduce the data Hibernate must hydrate, especially in `JOINED` and entities with many associations. Do not default to `select p` and map objects to DTOs in Java when you can select the needed values directly.

### Illustrative DTO Projection

~~~java
public record PaymentSummary(Long id, BigDecimal amount) {}
~~~

~~~java
List<PaymentSummary> summaries = entityManager.createQuery(
    """
    select new com.example.dto.PaymentSummary(p.id, p.amount)
    from Payment p
    order by p.id
    """,
    PaymentSummary.class
).getResultList();
~~~

Assuming `PaymentSummary` resides in package `com.example.dto` and the record constructor matches the projection, the query returns DTOs without creating managed `Payment` entities for each row. Across strategies, Hibernate still generates appropriate SQL to retrieve scalars from one or more tables.

## 12. Querying Associations to a Polymorphic Hierarchy

Polymorphic queries also appear **indirectly** when another entity has an association to `Payment`. Suppose:

~~~java
@Entity
public class Refund {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "payment_id")
    private Payment payment;
}
~~~

When querying:

~~~java
List<Refund> refunds = entityManager.createQuery(
    """
    select r
    from Refund r
    join r.payment p
    where p.amount >= :min
    """,
    Refund.class
).setParameter("min", new BigDecimal("100.00"))
 .getResultList();
~~~

The ORM must account for `r.payment` potentially pointing to multiple subtypes:

- **SINGLE_TABLE:** can join `refund.payment_id` with `payment.id`; if hydrating the concrete payment is required, uses the discriminator in `payment`.
- **JOINED:** `refund` can FK to root `payment(id)`. If the query only filters `p.amount`, it may join the root table; if fetching the concrete payment, additional subtype joins may be needed.
- **TABLE_PER_CLASS:** an abstract root has no shared PK table for an FK to target. The ORM may have to join against a polymorphic union or use a specialized mechanism, while enforcing FKs directly in the database is complex. This is why TABLE_PER_CLASS has architectural constraints when other entities require associations to the root.

Note: a `JOIN` in JPQL used to **traverse an association** differs from the `JOIN` between root and subtype tables generated by the `JOINED` strategy. The same final SQL can contain both join types, arising from two separate reasons.

### `JOIN FETCH` Does Not Equal an Inheritance JOIN

~~~jpql
select r from Refund r join fetch r.payment
~~~

`join fetch r.payment` instructs Hibernate to load the `payment` association alongside the result. With `JOINED`, Hibernate still must resolve the payment's subtype to hydrate the proper concrete instance. Adding a fetch join can lengthen the SQL: joining the `refund -> payment` association and then joining subtype tables if needed. These are two distinct data-access layers.

## 13. Impact of Inheritance on Pagination and Sorting

Example:

~~~java
List<Payment> page = entityManager.createQuery(
    "select p from Payment p order by p.id",
    Payment.class
).setFirstResult(100)
 .setMaxResults(20)
 .getResultList();
~~~

Complexity depends on strategy:

| Strategy | SQL Pagination May Have to Process |
|---|---|
| `SINGLE_TABLE` | One table, `ORDER BY`/`OFFSET`/`FETCH` or dialect-equivalent limit. |
| `JOINED` | Root table plus subtype joins needed for materialization; 1:1 PK joins normally do not multiply root rows, though adding collection fetch joins can complicate pagination. |
| `TABLE_PER_CLASS` | `UNION ALL` of concrete tables, then global ordering/limiting to extract a single polymorphic page. |

With `TABLE_PER_CLASS`, if all three tables hold data, the database usually cannot simply take “the first 20 rows from each table and merge them” while guaranteeing the true 20 rows under `ORDER BY p.id`. It may have to combine/sort or use another optimization plan.

### Use a Stable Ordering

Include `ORDER BY` when paginating; if sorting by a non-unique attribute like `amount`, add `id` for a deterministic order:

~~~jpql
select p from Payment p order by p.amount desc, p.id asc
~~~

When data mutates while users paginate, offset pagination can still skip or duplicate rows; if high stability is needed, consider keyset pagination on a suitable ordering. With polymorphic unions and sorting on subtype fields, measure the concrete plan.

### COUNT Must Also Span the Relevant Tables

~~~java
Long total = entityManager.createQuery(
    "select count(p) from Payment p",
    Long.class
).getSingleResult();
~~~

- `SINGLE_TABLE`: can be `count(*)` on `payment`.
- `JOINED`: the root table usually suffices to count if every row represents a valid entity.
- `TABLE_PER_CLASS`: must count across concrete tables, via `UNION` or an equivalent plan such as summing counts; Hibernate selects the corresponding SQL.

`count(p)` is not automatically cheap on every hierarchy simply because the projection is a single number.

## 14. How Does Multi-Level Inheritance Change SQL?

Suppose `CardPayment` has a subtype `CorporateCardPayment`:

~~~mermaid
classDiagram
    Payment <|-- CardPayment
    Payment <|-- BankTransferPayment
    Payment <|-- CashPayment
    CardPayment <|-- CorporateCardPayment
~~~

- **SINGLE_TABLE:** still one `payment` table; adds a discriminator value for `CorporateCardPayment` and extra specific columns if needed. Querying `from CardPayment` includes concrete CardPayment and CorporateCardPayment.
- **JOINED:** can add a `corporate_card_payment` table with PK/FK pointing to `card_payment` (and indirectly to root); hydrating deeper entities requires joining across the relevant inheritance levels.
- **TABLE_PER_CLASS:** each concrete subtype has a table holding inherited columns of the entire chain; root queries add the corresponding branch in the polymorphic union, while `from CardPayment` may combine tables of concrete descendants in the card branch.

Thus cost depends not merely on **class count**, but on the number of **concrete tables/columns** and **hierarchy depth**. A lightweight hierarchy with 2 subtypes differs substantially from one with 30 subtypes, multiple intermediate layers, and independent fields.

### An Abstract Root Still Supports Polymorphic Queries

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment { ... }
~~~

Although `new Payment()` is invalid, `select p from Payment p` remains valid because `Payment` is a **mapped entity root**. Hibernate queries concrete instances residing beneath the root.

This differs from `@MappedSuperclass`, which is not an entity root.

## 15. Inheritance JOINs vs. One-to-Many Relationship JOINs

In `JOINED`, each `CardPayment` instance typically has exact rows:

~~~text
payment.id = 101
card_payment.payment_id = 101
~~~

That is a **1:1 join on PK/FK** between tables of the same entity. When data obeys constraints, a root row is not multiplied into multiple result rows by joining subtype tables.

In `@OneToMany`, one root entity can join with **multiple** child rows:

~~~text
order.id = 5
order_line(order_id=5) -> 3 rows
~~~

Such a collection JOIN duplicates order columns in the SQL result set and can cause pagination issues when fetch-joined. Distinguish:

1. **Inheritance join:** combines multiple tables to assemble **one** concrete entity.
2. **Association join:** connects **different entities** via FK, which may be 1:1, N:1, or 1:N.

A query `select p from Payment p join fetch p.customer` under `JOINED` may contain a join to `customer` for the association and joins to `card_payment`, `bank_payment` for inheritance. Both join types coexist, handling two orthogonal dimensions of data.

### Can Hibernate Load Subtypes via Different Queries?

Special mappings/fetch plans may alter how rows are pulled from subtype tables, or use lazy basic attributes with bytecode enhancement where supported. Do not assume every Hibernate query always emits the exact same join count; **reading generated SQL** is the reliable confirmation.

## 16. Identity and First-Level Cache in Polymorphic Queries

A persistence context identifies managed entities by entity identity. When querying `Payment` returns a row that is actually a `CardPayment`, Hibernate must return an object of the right concrete subtype.

Example:

~~~java
Payment payment = entityManager.find(Payment.class, 101L);
CardPayment card = entityManager.find(CardPayment.class, 101L);
~~~

When ID `101` is genuinely a CardPayment and both operations are supported within the same persistence context, Hibernate maintains consistent identity, avoiding creating two separate managed instances representing the same row. Nevertheless, due to proxies/lazy loading and how providers construct references, do not write business logic comparing Java `getClass()` against a concrete class or assume two references are always identical Java objects across all proxy contexts.

### Be Careful with `instanceof` on Lazy Proxies

Suppose an association is declared with type `Payment`; Hibernate may return an uninitialized proxy whose visible type reflects the superclass/metadata. Java `instanceof CardPayment` checks may not yield expected results under certain proxy/loading patterns. To filter **in the database**, use:

~~~jpql
where type(p) = CardPayment
~~~

To invoke subtype behavior on loaded objects, design polymorphic methods on `Payment` so clients do not rely on downcasting; when checking the concrete class is genuinely required, use appropriate provider APIs and understand proxy/initialization effects.

## 17. Mutation SQL Differs from Query SQL Yet Still Depends on Strategy

This lesson focuses on **read queries**, though how data is written dictates which tables exist to query:

| Strategy | Persisting a `CardPayment` | Deleting a `CardPayment` |
|---|---|---|
| `SINGLE_TABLE` | Usually one `INSERT payment` with CARD discriminator and card columns. | Usually one `DELETE payment`. |
| `JOINED` | One `INSERT payment` followed by one `INSERT card_payment` in a transaction. | Deletes subtype/root rows in proper FK order or equivalent mechanism. |
| `TABLE_PER_CLASS` | Usually one `INSERT card_payment` with `id`, `amount`, and `card_last_four`. | Usually one `DELETE card_payment`. |

If `Payment` has `@Version`, Hibernate must also maintain optimistic locking per the hierarchy mapping; in JOINED, the version may sit in the root table and subtype updates can trigger root version checks/updates. Do not conclude that modifying one subtype field guarantees Hibernate touches only one table.

### How Flush Affects What Queries See

Under the default `AUTO` flush mode, Hibernate may flush pending inserts/updates before an HQL/JPQL query if needed to ensure consistency. If you called `persist(new CardPayment(...))` without calling `flush()`, a polymorphic `from Payment` query can trigger a flush before reading.

~~~java
tx.begin();
entityManager.persist(new CardPayment(new BigDecimal("99.00"), "1111"));

List<Payment> payments = entityManager.createQuery(
    "select p from Payment p",
    Payment.class
).getResultList();

tx.commit();
~~~

A query causing SQL inserts to execute **does not mean the transaction has committed**. If rolled back, inserted data is still discarded. Additionally, `AUTO` queries may skip flushing in cases unrelated to pending tables; distinguish query execution from transaction synchronization.

## 18. Performance: Which Strategy Fits Which Workload?

You cannot conclude from JOIN/UNION counts alone that one strategy is always faster. The SQL planner, indexes, row counts per subtype, root-vs-subtype query ratio, row size, and DB environment dictate cost.

| Dominant Workload | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
|---|---|---|---|
| `from Payment` fetching all types | Often compact: one table | Potentially many subtype joins | Potentially unions many tables |
| `from CardPayment` | One table + discriminator | Joins root with card table | One card table |
| Projection selecting only shared fields | One table | Potentially root table only | Usually must combine multiple tables |
| Filtering by type | Very direct via discriminator | Discriminator/exists/subtype join per mapping | Can prune union branches |
| Reading specific fields of one subtype | One wide table | Root + subtype | One subtype table |
| Schema with many subtype-only fields | Many nullable columns | Columns split per child table, clear constraints | Shared columns duplicated per table |
| Adding a new subtype | Add discriminator + relevant columns | Add child table, may increase root joins | Add concrete table and union branch |
| FK relationships from other tables to `Payment` | Convenient: root table | Convenient: root table | Hard to enforce via FK to a nonexistent root table |

Guidelines:

**SINGLE_TABLE** generally fits small-to-medium hierarchies with frequent root queries, modest subtype differences, and acceptable table width. Having many rows with NULLs in subtype columns does not automatically make a database slow; measure actual row/page storage and indexes.

**JOINED** fits when you want normalized schemas, subtypes have substantial data or distinct constraints, and queries typically target specific subtypes or projections. When full-entity root queries are very frequent over hierarchies with many subtypes, monitor join impact.

**TABLE_PER_CLASS** can be convenient when most queries work independently with individual concrete types, whereas polymorphic root queries, pagination, and FK associations become complex. Do not pick TABLE_PER_CLASS solely because you want “a table per class” without evaluating root queries.

### Align Indexes with SQL

- SINGLE_TABLE: an index on `payment_kind` can aid subtype filtering; composite indexes like `(payment_kind, amount)` help if querying by type and amount ranges is frequent, depending on statistics.
- JOINED: root PK indexes and subtype table PK/FK indexes form the join foundation; frequently filtered subtype fields like `bank_reference` may need dedicated indexes.
- TABLE_PER_CLASS: each table needs indexes tailored to direct queries; a `UNION ALL` with a global `ORDER BY` is not automatically optimized by a single table's index alone.

Do not add indexes by “gut feeling”: indexes consume space and increase write costs. Use `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate test environment to measure directly.

## 19. How to Observe Hibernate-Generated SQL

When learning or investigating performance, enable SQL logging in a test environment. For example, with Spring Boot + Hibernate 6:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

With Hibernate 5, the bind parameter logger has a different name. Bound values may contain sensitive data; enable trace only when environment policy allows.

In each experiment, record:

1. **HQL/JPQL query:** root query, subtype query, TYPE, TREAT, or projection?
2. **Inheritance mapping:** SINGLE_TABLE, JOINED, or TABLE_PER_CLASS?
3. **SQL tables:** which tables are read; are there subclass `JOIN`s, `UNION ALL`, or extra association joins?
4. **Filters:** how are discriminator or type, amount, and subtype-specific predicates translated?
5. **Result shape:** returning scalars, DTOs, or managed concrete entities?
6. **Result row count and SQL count:** are there lazy association loads / N+1 queries?
7. **Execution plan:** is the DB using index/sequential scans, hash/nested-loop joins, append/union, or global sorts?

Example comparing three queries on the same mapping:

~~~jpql
select p from Payment p
select p.id from Payment p
select p from Payment p where type(p) = CardPayment
~~~

Looking only at the mapping without inspecting SQL makes it easy to mistakenly assume all three must join/combine every table in the hierarchy.

### Inspecting `EXPLAIN`

With PostgreSQL in a test environment, take the **actual** SQL from logs and run:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ...;
~~~

`EXPLAIN ANALYZE` executes the query to collect runtime statistics; this is fine for routine test `SELECT`s, but do not run it casually on production DML or heavy queries. Examine actual rows, loops, scan nodes, join nodes, sort spills, and buffer hits. For Hibernate prepared statements, use representative parameter values matching the workload when analyzing plans.

## 20. Common Misconceptions

### 20.1. “`select p from Payment` returns only Payment objects”

False for a mapped entity hierarchy: querying from the root is polymorphic and includes concrete subtypes. `Payment` can be abstract and the query remains valid.

### 20.2. “Java inheritance means Hibernate always generates JOINs”

Only the JOINED strategy relies on inheritance tables sharing PK/FK; SINGLE_TABLE uses one table, and TABLE_PER_CLASS typically uses unions on root queries. Association JOINs are a separate concern.

### 20.3. “TABLE_PER_CLASS root queries just SELECT the parent table”

With an abstract root, there is no physical parent table; data lives in concrete tables. Hibernate must combine those tables for polymorphic queries.

### 20.4. “`@MappedSuperclass` alone lets you query the superclass”

`@MappedSuperclass` is not an entity; standard JPQL does not allow root queries by its class name. To run polymorphic JPQL from the root, the root must be an `@Entity` with an appropriate inheritance mapping.

### 20.5. “`TYPE(p) = CardPayment` is identical to `p.paymentKind = 'CARD'`”

`TYPE` is a JPA **entity type** concept. A discriminator column is an implementation detail in SINGLE_TABLE, whereas JOINED/TABLE_PER_CLASS may use different structures. Do not force your domain model to expose the discriminator as a business field solely to filter subtypes.

### 20.6. “JOINED means every query LEFT JOINs all subclasses”

A root query returning full entities may need multiple joins; a projection selecting only root fields may read only the root table. Type filters, association fetches, and provider optimizations further alter the plan.

### 20.7. “`TREAT` always causes a JOIN”

In SINGLE_TABLE, subtype fields sit in the same table so no inheritance join is needed; in JOINED, the field's table must be accessed; in TABLE_PER_CLASS, a specific branch may be selected. Cost comes from the mapping and required query output, not from the `TREAT` syntax alone.

### 20.8. “Root query is slow, so switch everything to EAGER”

`FetchType.EAGER` governs association fetching, not inheritance strategy. Blanket EAGER fetching can introduce N+1 queries or other multi-JOIN SQL. To optimize root queries, consider projections/subtype filters first, then fetch plans for genuinely needed associations.

### 20.9. “Sorting by ascending ID sorts by payment time”

`SEQUENCE` and allocation/caching can issue IDs out of commit order, and concurrent transactions can finish out of order. If business logic requires payment time, use a timestamp field and an appropriate tie-breaker strategy.

### 20.10. “JOINED has no discriminator, so the DB automatically knows the subtype”

The database sees only tables and keys. The ORM interprets rows in subtype tables or discriminator metadata to pick the Java class. If data is inserted directly without upholding the invariant of one concrete subtype per root, Hibernate can encounter invalid state. Manage schemas and migrations properly.

## 21. Practice: Same HQL, Observing Three Strategies

Set up three **separate** configurations for the same `Payment` hierarchy; enable only one `@Inheritance` mapping and matching schema at a time. Do not put three root entities all named `Payment` in the same persistence unit expecting Hibernate to treat them as one hierarchy.

### Experiment A — Root Query

~~~java
List<Payment> rows = entityManager.createQuery(
    "select p from Payment p order by p.id",
    Payment.class
).getResultList();
~~~

Predicted SQL shape:

| Strategy | Main SQL Prediction |
|---|---|
| SINGLE_TABLE | `SELECT FROM payment`. |
| JOINED | `SELECT FROM payment` and required subtype `LEFT JOIN`s. |
| TABLE_PER_CLASS | `UNION ALL` of concrete subtype tables. |

Observe row counts and concrete entity classes; business results must represent the same set of created payments.

### Experiment B — Querying CardPayment

~~~java
List<CardPayment> rows = entityManager.createQuery(
    "select c from CardPayment c",
    CardPayment.class
).getResultList();
~~~

Typical expectations:

- SINGLE_TABLE: one `payment` table + CARD discriminator filter.
- JOINED: `card_payment JOIN payment`.
- TABLE_PER_CLASS: standalone `card_payment`.

### Experiment C — Projection Selecting Only amount

~~~java
List<BigDecimal> amounts = entityManager.createQuery(
    "select p.amount from Payment p",
    BigDecimal.class
).getResultList();
~~~

Compare which tables the ORM actually reads. Notably, JOINED may avoid joining child tables; TABLE_PER_CLASS still needs to combine multiple concrete tables.

### Experiment D — `TYPE` and `TREAT`

~~~java
List<Payment> cards = entityManager.createQuery(
    """
    select p
    from Payment p
    where type(p) = CardPayment
      and treat(p as CardPayment).cardLastFour = :lastFour
    """,
    Payment.class
).setParameter("lastFour", "4242")
 .getResultList();
~~~

Observe whether Hibernate filters by discriminator, adds subtype joins, or prunes union branches. Verify no bank/cash payments appear in the result.

### Experiment E — COUNT and Pagination

~~~java
Long total = entityManager.createQuery(
    "select count(p) from Payment p",
    Long.class
).getSingleResult();

List<Payment> page = entityManager.createQuery(
    "select p from Payment p order by p.amount desc, p.id",
    Payment.class
).setFirstResult(0)
 .setMaxResults(10)
 .getResultList();
~~~

Inspect table count, COUNT structure, JOIN/UNIONs, and sort/limit. Increase data volume so execution plans are meaningful, rather than evaluating performance from one run on a tiny dataset.

### Experiment F — Inspecting SQL from an Association

Add an entity with `@ManyToOne Payment payment` in a suitable mapping setup and run a query joining to payment. With SINGLE_TABLE/JOINED, see whether joining the association triggers extra inheritance joins. With TABLE_PER_CLASS, analyze what FK constraints can be defined in the DB before designing associations to an abstract root.

## 22. Selection Rules by Query Type

Before choosing an inheritance strategy, answer:

1. **Are queries from the root `Payment` frequent?** If so, single-table SINGLE_TABLE is often simpler; JOINED and TABLE_PER_CLASS should be measured at the root query level.
2. **Are queries usually targeting only one specific subtype?** TABLE_PER_CLASS can use a single table; JOINED joins root + subtype; SINGLE_TABLE uses a discriminator filter.
3. **How much do shared fields and subtype fields differ?** SINGLE_TABLE tables can grow wide; JOINED keeps specific columns separate; TABLE_PER_CLASS duplicates shared columns.
4. **Do many other entities reference `Payment`?** SINGLE_TABLE/JOINED offer a root table convenient as an FK target; TABLE_PER_CLASS requires careful data integrity design.
5. **Are subtype-specific `NOT NULL` constraints needed?** JOINED/TABLE_PER_CLASS favor child-table constraints; SINGLE_TABLE may require discriminator-based `CHECK`s.
6. **Is pagination, COUNT, or reporting across all types frequent?** Evaluate JOIN/UNION, sorting, and aggregation costs carefully.
7. **Are new subtypes added frequently?** SINGLE_TABLE adds discriminators/columns; JOINED adds tables and potentially joins; TABLE_PER_CLASS adds tables/union branches.

### Mental Model Summary

~~~text
SELECT p FROM Payment p
          |
          +-- SINGLE_TABLE ----> payment
          |                       (one table + discriminator)
          |
          +-- JOINED ----------> payment
          |                          |
          |                          +-- LEFT JOIN card_payment
          |                          +-- LEFT JOIN bank_payment
          |                          +-- LEFT JOIN cash_payment
          |                       (only joins needed to build result)
          |
          +-- TABLE_PER_CLASS -> card_payment
                                      UNION ALL
                                  bank_payment
                                      UNION ALL
                                  cash_payment
                                  (each concrete table holds shared columns)
~~~

**A polymorphic query** is an ORM-level promise that querying a root can return concrete subtypes. **The inheritance strategy** decides where data lives, so it also decides whether SQL needs one table, PK/FK JOINs, or a UNION across multiple tables. **The result shape** (entity, projection, subtype, type-filtered query) decides whether Hibernate must access all tables to construct concrete objects. When reading SQL logs, understanding both layers of decisions helps diagnose performance and select a fitting inheritance model instead of guessing from annotations.
