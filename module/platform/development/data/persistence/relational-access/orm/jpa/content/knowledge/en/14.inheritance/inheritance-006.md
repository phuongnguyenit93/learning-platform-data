# Role of the Discriminator Column and Discriminator Value in JPA Inheritance

## 1. Why does JPA need a discriminator column when storing inherited classes?

In Java, **inheritance** allows multiple object types to share attributes and behavior. For example, a payment system has a base class `Payment`, along with subclasses `CardPayment` and `BankTransferPayment`:

```text
                    Payment
               (id, amount)
                   /    \
                  /      \
       CardPayment        BankTransferPayment
       (cardLastFour)     (bankReference)
```

At runtime, a `Payment`-typed variable can hold a `CardPayment` or `BankTransferPayment` object. When data is persisted in a database, **the JPA provider needs to know which concrete entity type each row belongs to in order to instantiate the right Java object when reading**.

With the **`SINGLE_TABLE`** inheritance strategy, classes within the same entity hierarchy are stored **together in one table**. One row may carry card data, while another row carries bank transfer data. Because they share a table, looking only at `id` and `amount` is not enough to tell which subclass a row represents.

This is where the **discriminator column** comes into play:

```text
payments
+----+----------+--------------+----------------+----------------+
| id | amount   | payment_kind | card_last_four | bank_reference |
+----+----------+--------------+----------------+----------------+
| 11 | 120000   | CARD         | 1234           | NULL           |
| 12 | 350000   | BANK         | NULL           | TXN-2026-001   |
| 13 |  50000   | CARD         | 9876           | NULL           |
+----+----------+--------------+----------------+----------------+

payment_kind = "CARD" -> CardPayment
payment_kind = "BANK" -> BankTransferPayment
```

The **discriminator column** holds a code representing the entity type of the row. The **discriminator value** is the specific code mapped to each class in the hierarchy.

JPA provides two key annotations:

- **`@DiscriminatorColumn`**: configures the name and data type of the discriminator column.
- **`@DiscriminatorValue`**: configures the value used to identify a specific entity class.

Both annotations are used in the context of **entity inheritance** and ORM metadata. They are **not** annotations for auto-generating primary keys, nor are they equivalent to a business status column.

## 2. The three inheritance strategies and the discriminator's place

Before choosing a discriminator column, you must understand the three standard JPA inheritance mapping strategies.

| Strategy | How data is stored | Role of discriminator |
|---|---|---|
| `InheritanceType.SINGLE_TABLE` | Entire hierarchy uses **one table**. | **Especially critical** for determining the entity type of each row in the same table. |
| `InheritanceType.JOINED` | Base class has its own table; subclasses have their own tables, usually joined to the parent table via primary/foreign key. | A discriminator **can be used**; not every model needs this column since the subtype can be inferred from the joined tables. |
| `InheritanceType.TABLE_PER_CLASS` | Each concrete entity class has its own table containing inherited attributes as well. | **Does not use a discriminator under this standard model**; the source table determines the entity type. |

Conceptual diagram:

```text
SINGLE_TABLE
payments
  id | kind | amount | card_last_four | bank_reference
   1 | CARD | ...
   2 | BANK | ...

JOINED
payments           card_payments           bank_payments
  id | amount       payment_id | last4      payment_id | reference
   1 | ...     <---     1 | 1234
   2 | ...     <--------------------------    2 | TXN-...

TABLE_PER_CLASS
card_payments                  bank_payments
  id | amount | last4            id | amount | reference
   1 | ...    | 1234             2 | ...    | TXN-...
```

`SINGLE_TABLE` is the default strategy for an entity hierarchy when `@Inheritance` is omitted per JPA rules. Even so, in lessons and real projects you should declare `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)` explicitly so readers do not have to guess.

**The focus of this lesson is the discriminator in `SINGLE_TABLE`**, then extending to `JOINED` and the differences in `TABLE_PER_CLASS`.

## 3. `@DiscriminatorColumn`: defining the entity-type identifying column

### 3.1. Declaring on the root class of the entity hierarchy

In the payment model, `Payment` is the *root entity*:

```java
import jakarta.persistence.DiscriminatorColumn;
import jakarta.persistence.DiscriminatorType;
import jakarta.persistence.Entity;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
public abstract class Payment {
    // Shared attributes.
}
```

`@DiscriminatorColumn` is placed on the **root of the entity hierarchy**, where JPA specifies how the entire group of inherited classes is stored.

Main attributes of the annotation:

| Attribute | Meaning |
|---|---|
| `name` | Name of the discriminator column in the table, e.g. `payment_kind`. |
| `discriminatorType` | Type of discriminator value: `STRING`, `CHAR`, or `INTEGER`. |
| `length` | Column length when using `DiscriminatorType.STRING`. |
| `columnDefinition` | SQL fragment describing column type when database-specific DDL is needed; can reduce portability. |

Suppose configuration:

```java
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
```

The provider normally generates a SQL column similar to:

```sql
payment_kind VARCHAR(16)
```

The exact SQL type and generated constraints depend on the provider, SQL dialect, and schema generation mode.

### 3.2. Defaults of the discriminator column

When using `SINGLE_TABLE` without declaring `@DiscriminatorColumn`, the provider can use default metadata per Jakarta Persistence rules; common defaults are:

- Column name: **`DTYPE`**.
- Discriminator type: **`DiscriminatorType.STRING`**.
- Default string length of `@DiscriminatorColumn`: **31** characters.

Example:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment {
    // @DiscriminatorColumn not declared.
}
```

Then a JPA-generated schema may contain the column:

```sql
DTYPE VARCHAR(31)
```

Although defaults are supported, **explicit naming is beneficial when the database must be managed via migrations or shared with other applications**. A column named `payment_kind` is clearer than `DTYPE` to DBAs and systems reading SQL directly.

### 3.3. Why is the annotation usually declared only once?

The entire hierarchy shares one type-discrimination mechanism. If each subclass chose a different discriminator column, rows in one table would no longer be identified by a uniform convention.

Therefore:

- Place `@Inheritance` and `@DiscriminatorColumn` on the **root entity**.
- Use `@DiscriminatorValue` on the root and/or subclasses if specific codes need to be chosen.
- Do not place `@DiscriminatorColumn` independently on each subclass to try changing the identifying column per branch within the same hierarchy.

This keeps subclasses aligned on one mapping:

```text
Payment
  @DiscriminatorColumn(name="payment_kind")
                 |
           payment_kind
            /       \
           /         \
         CARD        BANK
          |            |
     CardPayment   BankTransferPayment
```

## 4. `@DiscriminatorValue`: associating a value with an entity class

`@DiscriminatorValue` states which value in the discriminator column represents an entity class.

Example:

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    // ...
}
```

and:

```java
@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {
    // ...
}
```

When the provider writes a `CardPayment` into the `payments` table, it uses the value `CARD` for the `payment_kind` column. When reading a row with `payment_kind = 'BANK'`, the provider knows that row belongs to `BankTransferPayment`.

### 4.1. `@DiscriminatorValue` uses a string even for numeric types

The `value` attribute of `@DiscriminatorValue` has Java type `String` in the annotation. If the discriminator column is `INTEGER`, the declared value is still written in quotes:

```java
@DiscriminatorColumn(
    name = "kind_code",
    discriminatorType = DiscriminatorType.INTEGER
)
```

```java
@DiscriminatorValue("1")
public class CardPayment extends Payment {
    // ...
}
```

```java
@DiscriminatorValue("2")
public class BankTransferPayment extends Payment {
    // ...
}
```

The provider interprets the strings `"1"`, `"2"` as corresponding numeric values when mapping to an `INTEGER` column.

With `DiscriminatorType.CHAR`, values must correspond to a single character:

```java
@DiscriminatorColumn(
    name = "kind_code",
    discriminatorType = DiscriminatorType.CHAR
)
```

```java
@DiscriminatorValue("C") // Card.
```

```java
@DiscriminatorValue("B") // Bank transfer.
```

Do not use multi-character strings like `"CARD"` for a `CHAR` discriminator column if it is designed to store only one character.

### 4.2. What happens if `@DiscriminatorValue` is not declared?

For a `STRING` discriminator, JPA has a default rule based on the **entity name**. The default entity name is normally the simple Java class name; if `@Entity(name = "...")` is declared, the entity name used in JPQL changes.

Example:

```java
@Entity(name = "CardMethod")
public class CardPayment extends Payment {
    // @DiscriminatorValue not declared.
}
```

Under the default mechanism using entity name, the expected discriminator value is `CardMethod`, **not necessarily `CardPayment`**.

For `INTEGER` and `CHAR`, do not guess default values across providers. When you want a stable, operable schema, **declare values explicitly for each subclass** instead of letting long-term identifying values depend on entity naming or provider decisions.

### 4.3. Each class's value must be distinct

Within the same hierarchy, each concrete entity type needs a non-conflicting discriminator value:

```text
CARD -> CardPayment
BANK -> BankTransferPayment
CASH -> CashPayment
```

Semantically invalid configuration:

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {}

@Entity
@DiscriminatorValue("CARD") // Collides with CardPayment.
public class BankTransferPayment extends Payment {}
```

The provider may report a metadata conflict, or be unable to determine which class a `CARD` row should map to. Treat discriminator values as **type identifiers in the schema**, with stable scope and conventions.

### 4.4. Value for the root class

If the root entity is a **concrete** class and can store records directly, it also needs to be identified separately. You can configure:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_kind")
@DiscriminatorValue("BASE")
public class Payment {
    // ...
}
```

When persisting a `Payment` directly, the row can contain `payment_kind = 'BASE'`.

If the root is `abstract` as in the main example, the application cannot instantiate it directly with `new Payment(...)`. In that case, rows normally belong to concrete subclasses. Declaring a separate discriminator value for an abstract root is not always necessary, yet subclasses still need clear mappings.

## 5. Complete entity example with `SINGLE_TABLE`

The following code set uses Java and Jakarta Persistence. All entities are mapped into **one `payments` table**.

### 5.1. Root entity `Payment`

```java
package com.example.payment;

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
    length = 16
)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "amount", nullable = false,
            precision = 15, scale = 2)
    private BigDecimal amount;

    protected Payment() {
        // No-arg constructor for JPA.
    }

    protected Payment(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Payment amount must be positive"
            );
        }
        this.amount = amount;
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }
}
```

Analysis:

- `Payment` is the root entity yet `abstract`: cannot instantiate a Payment object directly.
- `@Inheritance(strategy = SINGLE_TABLE)`: subtypes share the table.
- `@DiscriminatorColumn(...)`: specifies the column identifying payment type.
- `@Id` and `@GeneratedValue` on root: all subtypes share one identity mechanism on the `payments` table.
- `amount` is a shared attribute present in every row, so `nullable = false` is appropriate.

### 5.2. Subclass `CardPayment`

```java
package com.example.payment;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "card_last_four", length = 4)
    private String cardLastFour;

    protected CardPayment() {
        // Constructor for JPA.
    }

    public CardPayment(BigDecimal amount, String cardLastFour) {
        super(amount);
        if (cardLastFour == null
                || !cardLastFour.matches("[0-9]{4}")) {
            throw new IllegalArgumentException(
                "Exactly 4 last card digits required"
            );
        }
        this.cardLastFour = cardLastFour;
    }

    public String getCardLastFour() {
        return cardLastFour;
    }
}
```

In a real source file, `java.math.BigDecimal` must be imported.

Storing only the last four digits is just to illustrate payment method metadata; this is **not** a complete design for handling card data. Sensitive payment information requires secure processing systems and separate compliance requirements.

### 5.3. Subclass `BankTransferPayment`

```java
package com.example.payment;

import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference", length = 64)
    private String bankReference;

    protected BankTransferPayment() {
        // Constructor for JPA.
    }

    public BankTransferPayment(
            BigDecimal amount,
            String bankReference
    ) {
        super(amount);
        if (bankReference == null || bankReference.isBlank()) {
            throw new IllegalArgumentException(
                "Invalid bank reference"
            );
        }
        this.bankReference = bankReference;
    }

    public String getBankReference() {
        return bankReference;
    }
}
```

An important note: **do not place `nullable = false` on columns dedicated to only one subtype** when using a shared table, if other subtypes must have `NULL` in that column.

In the `payments` table:

- `CARD` rows can have `card_last_four` and `bank_reference = NULL`.
- `BANK` rows can have `bank_reference` and `card_last_four = NULL`.

Therefore `card_last_four` and `bank_reference` are allowed to be NULL at the **shared schema level**, even though each subclass's constructor checks that they are required at that **subtype's business level**.

## 6. DDL and data of the single table

Illustrative DDL for an RDBMS supporting the corresponding identity syntax:

```sql
CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_kind VARCHAR(16) NOT NULL,
    amount DECIMAL(15, 2) NOT NULL,
    card_last_four VARCHAR(4),
    bank_reference VARCHAR(64)
);
```

Roles of the columns:

| Column | Role | Expected data |
|---|---|---|
| `id` | Shared primary key for all entities in the hierarchy. | `1`, `2`, `3`, ... |
| `payment_kind` | **Discriminator column**. | `CARD`, `BANK`. |
| `amount` | Shared attribute declared on `Payment`. | `120000.00`, `350000.00`. |
| `card_last_four` | Specific attribute of `CardPayment`. | `1234` for CARD rows, NULL for BANK rows. |
| `bank_reference` | Specific attribute of `BankTransferPayment`. | NULL for CARD rows, `TXN-2026-001` for BANK rows. |

Rows may look like:

```sql
-- Only illustrates data shape after JPA persist,
-- not the recommended way to replace EntityManager operations.
INSERT INTO payments
    (payment_kind, amount, card_last_four, bank_reference)
VALUES
    ('CARD', 120000.00, '1234', NULL);

INSERT INTO payments
    (payment_kind, amount, card_last_four, bank_reference)
VALUES
    ('BANK', 350000.00, NULL, 'TXN-2026-001');
```

Depending on the provider and database, actual SQL `INSERT` statements may vary in column names, ID placement, or parameter binding. What matters is that **the discriminator column is assigned to match the Java class being persisted**.

### 6.1. Protecting subtype consistency with constraints

If the database needs to protect columns dedicated to each type, consider `CHECK` constraints (if the RDBMS supports them):

```sql
ALTER TABLE payments
ADD CONSTRAINT ck_payment_kind
CHECK (payment_kind IN ('CARD', 'BANK'));

ALTER TABLE payments
ADD CONSTRAINT ck_card_has_last_four
CHECK (
    payment_kind <> 'CARD'
    OR card_last_four IS NOT NULL
);

ALTER TABLE payments
ADD CONSTRAINT ck_bank_has_reference
CHECK (
    payment_kind <> 'BANK'
    OR bank_reference IS NOT NULL
);
```

These constraints only illustrate **minimal conditions**. They do not automatically ensure unrelated columns stay NULL, do not fully validate reference formats, and must be extended when adding new subtypes.

Do not rely on JPA metadata to auto-generate all subtype-specific business constraints. Special constraints must be explicitly designed and included in schema migrations.

## 7. Saving and reading entities with a discriminator

### 7.1. Persisting subclasses

Suppose `EntityManagerFactory emf` is configured for a `RESOURCE_LOCAL` persistence unit:

```java
EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();

    try {
        tx.begin();

        Payment card = new CardPayment(
            new BigDecimal("120000.00"),
            "1234"
        );

        Payment bank = new BankTransferPayment(
            new BigDecimal("350000.00"),
            "TXN-2026-001"
        );

        em.persist(card);
        em.persist(bank);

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
```

This code requires imports `jakarta.persistence.EntityManager`, `jakarta.persistence.EntityTransaction`, and `java.math.BigDecimal`.

The application instantiates concrete types:

- `new CardPayment(...)` → provider uses discriminator value `CARD`.
- `new BankTransferPayment(...)` → provider uses discriminator value `BANK`.

**The application does not call `setPaymentKind("CARD")` itself.** The discriminator is metadata managed by the JPA provider based on the **object's entity type**, not a field the domain modifies at will.

### 7.2. Reading by root type

```java
List<Payment> payments = em.createQuery(
    "SELECT p FROM Payment p ORDER BY p.id",
    Payment.class
).getResultList();

for (Payment payment : payments) {
    if (payment instanceof CardPayment card) {
        System.out.println(
            "CARD: " + card.getCardLastFour()
        );
    } else if (payment instanceof BankTransferPayment bank) {
        System.out.println(
            "BANK: " + bank.getBankReference()
        );
    }
}
```

Querying `FROM Payment` is **polymorphic**: it can return both `CardPayment` and `BankTransferPayment`. The provider relies on the discriminator to restore the right subtype in memory.

Even though `Payment` is `abstract`, you can still query the root entity. Results contain instances belonging to the concrete entity subclasses.

Do not interpret `SELECT p FROM Payment p` as fetching only rows with a discriminator belonging to the `Payment` class itself. Under entity inheritance query semantics, root queries include matching subtypes.

### 7.3. Reading by subclass

```java
List<CardPayment> cards = em.createQuery(
    "SELECT c FROM CardPayment c",
    CardPayment.class
).getResultList();
```

With `SINGLE_TABLE`, the provider can add a predicate based on the discriminator, such as the SQL concept:

```sql
SELECT p.*
FROM payments p
WHERE p.payment_kind = 'CARD';
```

This is illustrative SQL. The provider may use another predicate, especially when the hierarchy has multiple levels or the query uses polymorphism.

### 7.4. `EntityManager.find` by key and entity type

A row `payments.id = 11` with `payment_kind = CARD` represents a `CardPayment`. You can query:

```java
Payment payment = em.find(Payment.class, 11L);
```

The JPA provider uses the discriminator to instantiate the right subtype. The primary key remains `id = 11`; there is no need for a composite `(id, payment_kind)` as the entity ID.

In the shared table, the primary key is **unique across the entire hierarchy**, so a CARD row with `id = 11` and a BANK row with `id = 11` cannot coexist simultaneously.

## 8. Discriminators in JPQL: `TYPE`, `TREAT`, and polymorphism

### 8.1. `TYPE(entity)` checks entity type

JPQL provides the `TYPE` expression to filter by entity type:

```java
List<Payment> cardPayments = em.createQuery(
    """
    SELECT p
    FROM Payment p
    WHERE TYPE(p) = CardPayment
    """,
    Payment.class
).getResultList();
```

`CardPayment` here is the entity name in the JPA model, not the discriminator value string `"CARD"`.

The provider can implement this filter via a condition on `payment_kind` when using `SINGLE_TABLE`, yet the JPQL syntax remains **based on entity type**, not SQL column names.

Another query:

```java
List<Payment> result = em.createQuery(
    """
    SELECT p
    FROM Payment p
    WHERE TYPE(p) IN (CardPayment, BankTransferPayment)
    """,
    Payment.class
).getResultList();
```

The benefit is that query code is not directly coupled to SQL codes `'CARD'` or `'BANK'` unless the business needs them.

### 8.2. `TREAT` to access subtype-specific attributes

When querying from the root, `Payment` does not declare `cardLastFour`, so you cannot write `p.cardLastFour` directly under JPQL static typing.

You can use `TREAT` to view a root instance as a subtype:

```java
List<Payment> found = em.createQuery(
    """
    SELECT p
    FROM Payment p
    WHERE TREAT(p AS CardPayment).cardLastFour = :lastFour
    """,
    Payment.class
)
.setParameter("lastFour", "1234")
.getResultList();
```

`TREAT(p AS CardPayment)` allows accessing the `cardLastFour` attribute appearing only on `CardPayment`. Compatibility and SQL optimization depend on the provider/JPA version/dialect, yet this is the JPQL syntax meant for subtype-specific polymorphic queries.

If the application only wants card data, writing `FROM CardPayment` is usually simpler.

### 8.3. Do not confuse `TYPE` with the SQL discriminator column

| Goal | Approach |
|---|---|
| Select all payments in the hierarchy | `SELECT p FROM Payment p` |
| Select entities of the right subtype | `SELECT c FROM CardPayment c` |
| Filter by type at the JPQL level | `WHERE TYPE(p) = CardPayment` |
| Access subtype-specific fields from root | `TREAT(p AS CardPayment).cardLastFour` |
| Read reports via direct SQL | Query actual `payment_kind` column and `'CARD'`, `'BANK'` values |

**`TYPE(p) = CardPayment` is a JPA type condition; `payment_kind = 'CARD'` is a SQL data condition.** They may correspond in the current schema, but they are not interchangeable syntax within the same query language.

## 9. `@Entity(name)`, table name, and discriminator value are three different things

A common source of confusion is a single entity having multiple kinds of names:

```java
@Entity(name = "CardTxn")
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    // ...
}
```

If the root uses:

```java
@Table(name = "payments")
```

then:

| Name | Value | Purpose |
|---|---|---|
| Java class | `CardPayment` | Object type and inheritance in Java. |
| Entity name | `CardTxn` | Name used in JPQL when referencing the entity directly. |
| Table name | `payments` | Shared SQL table of the `SINGLE_TABLE` hierarchy. |
| Discriminator column | `payment_kind` | SQL column identifying the subtype. |
| Discriminator value | `CARD` | SQL code dedicated to `CardPayment`. |

JPQL query:

```java
SELECT c FROM CardTxn c
```

differs from SQL:

```sql
SELECT * FROM payments WHERE payment_kind = 'CARD';
```

Changing `@Entity(name)` does not automatically change `@DiscriminatorValue("CARD")` when the value is declared explicitly. This is a key benefit of **stable discriminator values**: Java/entity names can be refactored **without forcing discriminator data changes**.

Conversely, if relying on the default entity name value for a STRING discriminator, changing `@Entity(name)` can break reading existing rows. Therefore, set explicit values when the schema is a long-term data contract.

## 10. The discriminator column is not a normal business field

Even though the `payment_kind` column exists in the database, you do not need to declare a `String paymentKind` field in the entity to control it.

Common approach:

```java
@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    // No String paymentKind;
}
```

The provider knows the subtype via **runtime Java class and mapping metadata**. If you also declare:

```java
@Column(name = "payment_kind")
private String paymentKind;
```

in the same hierarchy without special design, the provider may detect duplicate column mapping or create two writable sources targeting the same data. This is unnecessary for standard inheritance mapping.

If an API needs to return the payment type, you can expose it via a domain method or DTO:

```java
public String typeLabel(Payment payment) {
    if (payment instanceof CardPayment) {
        return "CARD";
    }
    if (payment instanceof BankTransferPayment) {
        return "BANK";
    }
    throw new IllegalArgumentException("Unsupported payment type");
}
```

This is a simple example of **application-layer representation**; it does not alter the discriminator column. In a real system, a DTO design or appropriate type-mapping mechanism can reduce `instanceof` branches.

### 10.1. Can you edit the discriminator directly to change entity type?

Do not execute:

```sql
UPDATE payments
SET payment_kind = 'BANK'
WHERE id = 11;
```

if row `11` is actually a CardPayment with `card_last_four` data. Changing the discriminator only changes the classification code; **it does not migrate business data and object graphs to the new subtype's structure**.

When read back, the provider might construct a `BankTransferPayment` with `bank_reference` NULL or invalid. If the persistence context already holds the `CardPayment` for that same ID, updating SQL outside JPA also leaves in-memory state out of sync with the database.

**An entity's type after persist should be treated as stable.** If a payment must switch processing methods, it is usually better to model **processing status/details** or create an appropriate entity per business rules, rather than forcing a discriminator column change.

## 11. Distinguishing discriminator from business status enums

A payment entity can have both a **payment type** and a **processing status**:

```text
payment_kind = CARD | BANK
status       = PENDING | COMPLETED | FAILED
```

The two pieces of information differ:

- `payment_kind` is the discriminator used by JPA inheritance to identify the **Java entity subtype**.
- `status` is mutable business state during the lifecycle of the same entity.

Example:

```java
public enum PaymentStatus {
    PENDING, COMPLETED, FAILED
}
```

```java
@Enumerated(EnumType.STRING)
@Column(name = "status", nullable = false, length = 16)
private PaymentStatus status;
```

A `CardPayment` remains a `CardPayment` as its status transitions from `PENDING` to `COMPLETED`. `@DiscriminatorValue("CARD")` does not change.

Do not use discriminators to store every mutable state of the system. If you create subclasses `PendingPayment`, `CompletedPayment` just to reflect status, the application would have to change an entity's Java type whenever state transitions—which is incompatible with normal identity/persistence models.

### 11.1. When is inheritance a sensible choice?

Inheritance fits when subtypes have **distinct structures and behaviors by object type**:

- `CardPayment` has card method information.
- `BankTransferPayment` has bank transfer reference codes.
- Payment types have specialized processing logic.

If all payments differ only by a `paymentMethod` enum without significant distinct structure/behavior, a single `Payment` entity with an enum field can be simpler than inheritance. Discriminators are not mandatory merely because you want to store a classification code.

## 12. Discriminators in `JOINED`

### 12.1. Which tables hold the data?

With `JOINED`, each subclass has its own table holding subtype attributes. The root table holds shared attributes:

```text
payments
+----+----------+--------------+
| id | amount   | payment_kind |
+----+----------+--------------+
| 11 | 120000   | CARD         |
| 12 | 350000   | BANK         |
+----+----------+--------------+
       |                  |
       |                  |
       v                  v
card_payments       bank_payments
+------------+      +------------+----------------+
| payment_id |      | payment_id | bank_reference |
| last_four  |      +------------+----------------+
+------------+      | 12         | TXN-2026-001   |
| 11         |      +------------+----------------+
| 1234       |
+------------+
```

In this case, the subtype can be determined from the corresponding child table after joining. Thus **`JOINED` does not necessarily need a discriminator column in every JPA configuration**, though it can be used to represent entity type in the root table or help the provider resolve subtypes per the chosen mapping.

### 12.2. Alternative declaration for `JOINED`

This is a **different design variant**, not placed simultaneously with the previous `SINGLE_TABLE` entity set:

```java
@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private BigDecimal amount;

    protected Payment() {}
}
```

Subclass:

```java
@Entity
@Table(name = "card_payments")
@PrimaryKeyJoinColumn(name = "payment_id")
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "last_four", length = 4)
    private String cardLastFour;

    protected CardPayment() {}
}
```

In real source code, imports from `jakarta.persistence` and `java.math.BigDecimal` are needed.

With `@PrimaryKeyJoinColumn(name = "payment_id")`, the primary key in `card_payments` is also a FK to `payments.id` per the JOINED structure. The provider can save a CardPayment by writing to **both the root table and the subclass table**.

When using a discriminator in JOINED, value configuration must stay consistent with rows in the root table and subclass records. Do not manually edit the discriminator while ignoring child table rows.

### 12.3. Performance considerations

`SINGLE_TABLE` is usually easy to read root data from because it does not have to join subtype tables to classify rows, yet it can produce **many nullable columns**. `JOINED` normalizes subtype attributes into child tables and can reduce NULL cells, yet polymorphic queries may need **multi-table joins** or more complex SQL.

Do not assume adding `@DiscriminatorColumn` to JOINED will eliminate all joins. The provider still needs to read subtype-specific columns when constructing a full object.

## 13. Why doesn't `TABLE_PER_CLASS` use the same discriminator model?

With `TABLE_PER_CLASS`, concrete classes are stored in separate tables including inherited fields:

```text
card_payments
+----+----------+----------------+
| id | amount   | card_last_four |
+----+----------+----------------+

bank_payments
+----+----------+----------------+
| id | amount   | bank_reference |
+----+----------+----------------+
```

Any single row exists in only one subtype table, so the table already indicates which type it is. There is no single shared discriminator column in one table like `SINGLE_TABLE`.

Minimal example:

```java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment {
    @Id
    private Long id;

    // Shared attributes...
}
```

Child entities have their own tables. When querying `FROM Payment`, the provider may need to execute a query combining data from multiple tables (e.g., via SQL `UNION`, depending on provider).

With `TABLE_PER_CLASS`, you must especially consider a **hierarchy-wide unique ID generation strategy**. Using two independent identity columns across two tables can generate the same ID value for two entities in cases where the JPA model/provider requires non-colliding identities during polymorphic queries.

A discriminator column does not solve multi-table key generation. If using `TABLE_PER_CLASS`, design ID generators and queries to match provider/database capabilities.

## 14. Root entity and `@MappedSuperclass`: do not confuse the two inheritance styles

JPA distinguishes:

1. **Entity inheritance hierarchy**: root and subclasses are `@Entity`, able to use `@Inheritance` and an appropriate discriminator.
2. **`@MappedSuperclass`**: base class providing inherited mappings, yet **not an independent entity to query**.

Example:

```java
@MappedSuperclass
public abstract class BaseRecord {
    @Id
    private Long id;
}
```

```java
@Entity
public class Customer extends BaseRecord {
    private String name;
}
```

`BaseRecord` does not automatically create an entity hierarchy with query root `FROM BaseRecord` and needs no separate discriminator. `Customer` inherits the ID mapping, yet that does not produce a `BaseRecord` table holding a discriminator.

Conversely:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "record_kind")
public abstract class BaseRecord {
    @Id
    private Long id;
}
```

```java
@Entity
@DiscriminatorValue("CUSTOMER")
public class Customer extends BaseRecord {
    private String name;
}
```

here `BaseRecord` is an entity root that can be queried polymorphically; the discriminator identifies rows within the hierarchy.

**Choose `@MappedSuperclass` when only mapping reuse is needed**, without polymorphic entity queries/lifecycles on the superclass. Choose an `@Entity` root with `@Inheritance` when the hierarchy is genuinely an entity inheritance model.

## 15. Persistence unit configuration and Java SE example

An illustrative `src/main/resources/META-INF/persistence.xml` file to run the `Payment`, `CardPayment`, and `BankTransferPayment` entities with H2:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="paymentsPU"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.payment.Payment</class>
        <class>com.example.payment.CardPayment</class>
        <class>com.example.payment.BankTransferPayment</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.h2.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:h2:mem:payments;DB_CLOSE_DELAY=-1"/>
            <property name="jakarta.persistence.jdbc.user" value="sa"/>
            <property name="jakarta.persistence.jdbc.password" value=""/>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="drop-and-create"/>
        </properties>
    </persistence-unit>
</persistence>
```

Jakarta Persistence API, a compatible provider, and the H2 JDBC driver are needed. With a Jakarta EE container or Spring Boot, entity registration may rely on class/package scanning or framework configuration; discriminator semantics are still governed by JPA mappings.

**`drop-and-create` is for practice only** because it can erase all existing data. In production, use migrations managing the `payment_kind` column, tables, and constraints across application versions.

Initializing the factory in Java SE:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory emf =
        Persistence.createEntityManagerFactory("paymentsPU");

try {
    // Create EntityManager, persist/find/query.
} finally {
    emf.close();
}
```

The provider must discover **all entity subclasses** in the hierarchy. If a subclass is missing from registration, a row with the corresponding discriminator value might not be recognized properly when read.

## 16. Legacy data and adding a discriminator column

Suppose an application previously had a `payments` table containing only `id`, `amount`, and `payment_method` as a business string:

```text
payments
+----+----------+----------------+
| id | amount   | payment_method |
+----+----------+----------------+
| 11 | 120000   | card           |
| 12 | 350000   | bank_transfer  |
+----+----------+----------------+
```

The new application switches to the `CardPayment` / `BankTransferPayment` hierarchy and needs a `payment_kind` column with values `CARD` / `BANK`.

**Merely adding annotations to Java code is not enough.** When reading existing data, the provider must find valid discriminator values matching the mapping; if the column does not exist yet or rows are not updated, queries can fail.

### 16.1. Creating the column and backfilling discriminator values

A conceptual migration:

```sql
ALTER TABLE payments
ADD COLUMN payment_kind VARCHAR(16);

UPDATE payments
SET payment_kind = CASE
    WHEN payment_method = 'card' THEN 'CARD'
    WHEN payment_method = 'bank_transfer' THEN 'BANK'
    ELSE NULL
END;
```

Next, decide how to handle remaining NULL rows or unknown codes, move subtype data into needed columns, and only then apply `NOT NULL`/`CHECK` if those are business constraints. Specific SQL migration syntax differs across RDBMSs; this operation must have proper testing and rollback plans.

If the old `payment_method` column is still used by multiple applications, a version transition plan is needed to prevent drift between the two mechanisms.

### 16.2. Changing a discriminator value is changing a data contract

Suppose previously you used:

```java
@DiscriminatorValue("CARD")
```

Later you change it to:

```java
@DiscriminatorValue("CARD_PAYMENT")
```

If the database still has rows with `payment_kind = 'CARD'`, a provider running the new mapping might not recognize the entity type of old rows. A controlled migration may need:

```sql
UPDATE payments
SET payment_kind = 'CARD_PAYMENT'
WHERE payment_kind = 'CARD';
```

However, updating must account for other applications still reading old values, the length of `payment_kind`, and existing constraints. Changing from `CARD` to `CARD_PAYMENT` still fits `length = 16`; if using a longer value, adjust column length accordingly.

**Do not change discriminator values merely to make names prettier** without a migration plan. This value can be a storage contract spanning years of data.

### 16.3. Adding a new subtype

Suppose you add `WalletPayment` with:

```java
@Entity
@DiscriminatorValue("WALLET")
public class WalletPayment extends Payment {
    // Digital wallet-specific attributes.
}
```

In `SINGLE_TABLE`, you must:

1. Ensure the new class is discovered by the provider.
2. Add subtype columns if any.
3. Expand `CHECK(payment_kind IN (...))` when the database has a constraint.
4. Ensure read/write systems support code `WALLET`, including old application versions running during rolling deployments.
5. Consider indexes, reports, API serialization, and related business rules.

Adding a subclass changes both the **Java model and the data contract**, not just adding a source file.

## 17. Invalid or missing discriminator data

Some common errors:

| Column value | Expectation | Problem |
|---|---|---|
| `CARD` | `CardPayment` | Valid if mapping has `@DiscriminatorValue("CARD")`. |
| `BANK` | `BankTransferPayment` | Valid if mapping has `@DiscriminatorValue("BANK")`. |
| `CARDD` | No matching entity. | Can cause entity read failure or unintended behavior. |
| `NULL` | No type code. | May fail to determine subtype per mapping; control schema/data. |
| `CARD_PAYMENT` | New code not yet supported by all app versions. | Incompatibility risk during multi-version deployments. |

Do not assume the provider will pick a valid subtype automatically if the discriminator value is unrecognized. Depending on the provider, the result may be an exception or implementation-specific behavior. For portability, keep data aligned with mappings and constraints.

An operational SQL audit check:

```sql
SELECT payment_kind, COUNT(*) AS total
FROM payments
GROUP BY payment_kind
ORDER BY payment_kind;
```

If only `CARD` and `BANK` are allowed:

```sql
SELECT id, payment_kind
FROM payments
WHERE payment_kind IS NULL
   OR payment_kind NOT IN ('CARD', 'BANK');
```

These are operational queries to find anomalous data, not mandatory JPA steps. RDBMSs with case-insensitive collations may compare strings by their own rules; use consistent canonical codes when writing.

## 18. Common configuration errors

| Error / symptom | Possible cause | Resolution |
|---|---|---|
| Same table has multiple payment types, yet reading fails to produce right subclasses | Missing inheritance/discriminator metadata, entity not discovered, or wrong DB values. | Check root `@Inheritance`, `@DiscriminatorColumn`, `@DiscriminatorValue`, and subclass registration. |
| Provider reports missing column `DTYPE` | Root uses default while real schema has a different column name. | Set `@DiscriminatorColumn(name = "payment_kind")` matching schema. |
| Value `CARD` rejected because column is too short | `length` or DDL insufficient for discriminator value. | Pick sufficient length, migrate column and constraints. |
| Two subclasses both use `@DiscriminatorValue("CARD")` | Discriminator values are not unique. | Use distinct codes per entity type in the hierarchy. |
| Renaming entity breaks reading old data | STRING discriminator relied on default entity name. | Use explicit `@DiscriminatorValue` and migrate if codes change. |
| Placing `@DiscriminatorColumn` on every subclass | Confusing annotation scope with `@DiscriminatorValue`. | Place discriminator column on the root entity. |
| DB has `payment_kind` column, yet JPA reports duplicate column mapping | Using discriminator metadata while also mapping a writable field to the same column. | Let the provider manage the discriminator; avoid unnecessary duplicate writable mappings. |
| Using `@Enumerated` to replace `@DiscriminatorValue` | Confusing enum state with subclass identity. | Use inheritance mapping for Java subtypes; enums for normal business status/type fields. |
| `@Column(nullable = false)` on CardPayment-only field breaks BankPayment INSERT | `SINGLE_TABLE` needs subtype columns to allow NULL on rows of other types. | Set proper nullability and use discriminator-dependent `CHECK` if needed. |
| Adding subtype triggers `CHECK` violation | DB constraint only allows old codes. | Migrate constraints and schema before/alongside rollout. |
| `FROM Payment` returns multiple object types | This is a polymorphic query, not a bug. | Use `FROM CardPayment` or `TYPE(p)` when only one subtype is desired. |
| JPQL query `p.payment_kind = 'CARD'` is invalid | `payment_kind` is a SQL column name, not an entity attribute. | Use `TYPE(p) = CardPayment` or native SQL. |
| Changing discriminator value via SQL while managed object keeps old subtype | Out-of-context change and changing classification is not normal entity lifecycle. | Do not edit discriminator manually; design migration/new entity rules. |
| Using `TABLE_PER_CLASS` and expecting a `DTYPE` column in a root table | Table-per-class does not use a shared discriminator like SINGLE_TABLE. | Choose inheritance strategy first, configure discriminator in the right scope. |
| Using `@MappedSuperclass` then running polymorphic root query | Mapped superclass is not an entity. | If a polymorphic entity root is needed, use `@Entity` with suitable inheritance mapping. |
| A row has an unknown discriminator code | Legacy data or another app wrote an unregistered code. | Check value map, constraints, and version compatibility plan. |

## 19. Some notes on query optimization

### 19.1. Filtering subtypes and indexes

With `SINGLE_TABLE`, a frequent query is:

```sql
SELECT *
FROM payments
WHERE payment_kind = 'CARD';
```

If the table is large and frequently filtered by payment type, consider an index:

```sql
CREATE INDEX ix_payments_kind
ON payments(payment_kind);
```

However, having a discriminator column does not always mean this index helps. If there are very few types and very many rows per type, the optimizer may choose a scan over an index. The choice depends on data distribution, table size, combined predicates, and the database.

If frequently filtering by type and time range:

```sql
SELECT *
FROM payments
WHERE payment_kind = 'CARD'
  AND created_at >= ?;
```

a composite index `(payment_kind, created_at)` can be evaluated based on the workload. Do not add a `created_at` column just for an index; that is an extended example when the entity actually has a creation timestamp.

### 19.2. Polymorphic queries and object hydration cost

Querying `FROM Payment` with `SINGLE_TABLE` can return many subclass-specific columns. If the hierarchy has dozens of subtypes, the table easily becomes wide and contains many NULLs. The provider must read the discriminator to pick the target class and instantiate the right object.

When a query only needs shared fields like `id` and `amount`, use a DTO projection or scalar query:

```java
List<Object[]> rows = em.createQuery(
    "SELECT p.id, p.amount FROM Payment p",
    Object[].class
).getResultList();
```

This avoids forcing the API to return the full object graph of subtypes unnecessarily. However, it also does not produce managed `Payment` entities like `SELECT p`; choose according to the use case.

### 19.3. A discriminator is not an authorization mechanism

Filtering `WHERE TYPE(p) = CardPayment` only selects entity types; it **does not replace user access permissions**. In a multi-tenant system, independent tenant constraints and access controls are required.

Do not use discriminators as a security boundary to prevent viewing data belonging to another account. Its sole job is Java type identification.

## 20. Guide to choosing and naming discriminator codes

A practical design process:

**Step 1 — Determine if inheritance is truly needed.** Do subtypes have distinct structures/behaviors and need polymorphic queries? If it is only a status enum, consider one entity and an enum first.

**Step 2 — Choose the inheritance strategy.** If multiple subtypes have few specific fields, `SINGLE_TABLE` is usually simple; if many specific fields exist and schema separation is needed, consider `JOINED`; `TABLE_PER_CLASS` has its own trade-offs on queries/IDs.

**Step 3 — Name the column.** Use meaningful names like `payment_kind`, `document_type`, or `notification_type`, avoiding reliance on the default column when the schema must be maintained long-term.

**Step 4 — Choose discriminator type.** `STRING` is usually easy to read in SQL and migrations; `INTEGER` is compact yet less intuitive; `CHAR` fits when consistent single-character codes exist.

**Step 5 — Assign explicit codes.** Use stable values like `CARD`, `BANK`, `CASH`. Do not tie codes directly to Java class names that might be refactored.

**Step 6 — Check length and constraints.** Column length must fit the longest code; when using `SINGLE_TABLE`, subtype-specific columns must usually allow NULL on rows of other types.

**Step 7 — Design migrations and rollout.** Before changing codes or adding subtypes, account for legacy data, old running code, and SQL write sources outside JPA.

**Step 8 — Evaluate queries.** Root queries, subtype queries, `TYPE`, and `TREAT` have different semantics; choose by need, controlling record counts and read payload size.

### Example stable code set

| Java entity | Discriminator value | Reason chosen |
|---|---|---|
| `CardPayment` | `CARD` | Short code representing card method. |
| `BankTransferPayment` | `BANK` | Short code, independent of Java class name. |
| `CashPayment` | `CASH` | Can be added to hierarchy and constraints when needed. |
| `WalletPayment` | `WALLET` | Can be implemented as a new subtype. |

Discriminator values should be managed as **part of the schema contract**, just like applications manage enum codes stored in a database: do not change them arbitrarily while ignoring historical data.

## 21. Self-check questions

**1. What is the role of the discriminator column in `SINGLE_TABLE`?**

It stores a code so the JPA provider knows which entity class in the hierarchy each row of the shared table corresponds to.

**2. How do `@DiscriminatorColumn` and `@DiscriminatorValue` differ?**

`@DiscriminatorColumn` sets the name/type of the column holding the discrimination info; `@DiscriminatorValue` binds a specific value to an entity class.

**3. Why do you not need to add the discriminator to the primary key?**

The primary key already identifies a unique row in the shared table; the discriminator identifies the **subtype**, not an additional identifier for the row.

**4. If `@DiscriminatorColumn` is omitted in `SINGLE_TABLE`, what is the column name typically?**

The standard default is usually `DTYPE` with type `STRING`. Setting a clear name like `payment_kind` makes schema compatibility easier.

**5. Does `@DiscriminatorValue("CARD")` mean CardPayment has a String field named CARD?**

No. It is metadata mapping the entity type to the discriminator column value managed by the provider.

**6. Is `@DiscriminatorValue("1")` valid with an `INTEGER` discriminator?**

Yes. The annotation attribute is a `String`, and the provider interprets `"1"` as a numeric code when the column has `DiscriminatorType.INTEGER`.

**7. Why must `card_last_four` usually be nullable in `SINGLE_TABLE`?**

Because `BankTransferPayment` rows lack that attribute. Setting unconditional NOT NULL can make inserting BANK rows fail.

**8. Does `SELECT p FROM Payment p` fetch only rows of the base Payment class?**

No. Root queries are polymorphic and can fetch concrete subclasses like CardPayment and BankTransferPayment.

**9. When wanting only CardPayment in JPQL, what are the options?**

Use `FROM CardPayment` or filter `WHERE TYPE(p) = CardPayment` from the root.

**10. Is a discriminator mandatory in `JOINED`?**

Not every JOINED configuration needs a discriminator. Subtypes can be inferred from child tables; some mappings/providers can still use a discriminator if configured.

**11. Why isn't a discriminator used in `TABLE_PER_CLASS` the same way as in `SINGLE_TABLE`?**

Because each subtype has its own table and the table can identify the entity type; there is no single shared table requiring a classification code column for all rows.

**12. If changing `@DiscriminatorValue("CARD")` to `"CARD_PAYMENT"`, what must be considered?**

Old data may still contain `CARD`, requiring a migration plan, updating column length/constraints, and ensuring running app versions can read the new format.

**13. Should a discriminator be used to represent PENDING/COMPLETED status?**

Usually no. Status that changes during an entity's lifecycle should be a business attribute, such as an enum; the discriminator represents the **entity type**.

**14. Why doesn't `@MappedSuperclass` automatically create a discriminator column?**

Because a mapped superclass is not an independently queryable entity in an entity inheritance hierarchy; it only provides inherited mappings.

**15. Can you turn a CardPayment into a BankTransferPayment by updating `payment_kind`?**

Do not do that. Changing the code does not automatically transform columns/Java objects to match the right subtype; it risks leaving data and persistence context inconsistent.

## 22. Summary

In **JPA inheritance**, the discriminator is the bridge between **Java object types** and **row representations in the database**.

- **`@DiscriminatorColumn`** defines the column holding the subtype-identifying code; placed on the root entity of the hierarchy.
- **`@DiscriminatorValue`** assigns a specific code to each entity class in the hierarchy.
- With **`SINGLE_TABLE`**, classes share one table, so the discriminator lets the provider pick the right subtype on reads and writes.
- With **`JOINED`**, a discriminator can be used depending on mapping; subclass tables can also help identify the subtype.
- With **`TABLE_PER_CLASS`**, each concrete class uses its own table, so a shared discriminator is not used the way SINGLE_TABLE does.
- Discriminator values are **entity type metadata**, not business status fields or primary keys, and should not be altered via arbitrary SQL.
- When a schema already contains data, renaming columns or changing discriminator codes requires **migrations** and compatibility planning across application versions.

Easy-to-remember pattern:

```java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
public abstract class Payment {
    @Id
    private Long id;
}

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    // ...
}

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {
    // ...
}
```

When reading a row with `payment_kind = 'CARD'`, the provider knows to restore **`CardPayment`**; with `'BANK'`, the provider restores **`BankTransferPayment`**. That is the core role of the **discriminator column and discriminator value** in JPA inheritance mapping.

### References

- [Jakarta Persistence — official specification](https://jakarta.ee/specifications/persistence/)
- [Jakarta Persistence API — `@DiscriminatorColumn`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/discriminatorcolumn)
- [Jakarta Persistence API — `@DiscriminatorValue`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/discriminatorvalue)
- [Jakarta Persistence API — `@Inheritance`](https://jakarta.ee/specifications/persistence/3.1/apidocs/jakarta.persistence/jakarta/persistence/inheritance)
