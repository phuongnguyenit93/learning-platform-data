# Entity Inheritance with SINGLE_TABLE

In object-oriented programming, multiple classes can share attributes and behavior through **inheritance**. With Hibernate/JPA, when those classes are entities, you must also decide how to store the entire hierarchy in a relational database. The `SINGLE_TABLE` strategy maps **an entity hierarchy into a single table**, distinguishing object types with a discriminator column.

For example, a payment system has three transaction types: card payment (`CardPayment`), bank transfer (`BankTransferPayment`), and cash (`CashPayment`). All three have an ID, amount, status, and creation time; each type also has additional details. With `SINGLE_TABLE`, all of them are stored in the `payments` table.

This lesson explains how to declare `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)`, the roles of `@DiscriminatorColumn` and `@DiscriminatorValue`, how Hibernate persists/loads/queries polymorphic entities, schema and constraint characteristics, performance trade-offs, and when to choose a different strategy.

## 1. The Problem: Java Inheritance Meets Relational Tables

In Java, the hierarchy can be represented as:

~~~text
                     Payment
                   /    |     \
                  /     |      \
       CardPayment  BankTransferPayment  CashPayment
~~~

`Payment` holds shared attributes:

- `id`: transaction identifier.
- `amount`: monetary amount.
- `status`: processing status.
- `createdAt`: creation timestamp.

`CardPayment` adds a processor reference token and card brand label. `BankTransferPayment` adds a bank code and transfer reference. `CashPayment` does not necessarily have specific attributes.

In Java, a variable of type `Payment` can reference an object of any subclass:

~~~java
Payment payment = new CardPayment(...);
~~~

Relational databases, however, store **rows and columns**, not a Java class tree directly. Hibernate needs a mapping strategy to know:

1. Which columns hold shared and subtype-specific attributes?
2. Which row represents which subclass?
3. When reading a row, should it instantiate `CardPayment` or `BankTransferPayment`?
4. When querying `Payment`, how does it retrieve all subtypes?
5. When updating/deleting an entity, which tables must be modified?

`SINGLE_TABLE` answers this by placing all columns in one shared table and using a discriminator to identify the subtype.

## 2. How Does SINGLE_TABLE Work?

Suppose the `payments` table contains the following data:

| id | payment_type | amount | status | processor_token | card_brand | bank_code | transfer_reference |
| ---: | --- | ---: | --- | --- | --- | --- | --- |
| 101 | CARD | 250000.00 | COMPLETED | tok_101 | VISA | NULL | NULL |
| 102 | BANK | 500000.00 | PENDING | NULL | NULL | VCB | trf_102 |
| 103 | CASH | 80000.00 | COMPLETED | NULL | NULL | NULL | NULL |

Here:

- **Each row is an entity** of a specific subtype.
- `id` is the shared primary key across the entire table; there are no separate `card_payments` or `bank_transfer_payments` tables.
- `payment_type` is the **discriminator** helping Hibernate determine the corresponding Java class.
- Columns belonging exclusively to other subtypes typically hold SQL `NULL`.
- Shared columns such as `amount` and `status` exist for every payment type.

~~~mermaid
flowchart TD
    A["Payment @Entity<br/>@Inheritance(SINGLE_TABLE)"] --> B["CardPayment<br/>@DiscriminatorValue('CARD')"]
    A --> C["BankTransferPayment<br/>@DiscriminatorValue('BANK')"]
    A --> D["CashPayment<br/>@DiscriminatorValue('CASH')"]
    B --> T[("payments: single table<br/>id + payment_type + shared columns + specific columns")]
    C --> T
    D --> T
~~~

**SINGLE_TABLE is a mapping strategy at the entity hierarchy level**, not a requirement that every entity in the application reside in one table. Each inheritance tree with its own root can have its own table.

### 2.1. Why Is a Discriminator Needed?

When Hibernate reads a row with `payment_type = 'CARD'`, it needs to instantiate `CardPayment`, restoring shared attributes from `Payment` and specific attributes of `CardPayment`. If `payment_type = 'BANK'`, it instantiates `BankTransferPayment`.

The discriminator is typically a dedicated column in the table. Its value is **subtype metadata**, different from a business enum like `status = PENDING`. A transaction can change status PENDING → COMPLETED without changing subtype CARD → BANK.

Ordinarily, once a row belongs to a subtype, it remains that subtype for the entity's lifecycle. Changing the discriminator via manual SQL can leave data incompatible with the subtype's columns and rules.

## 3. Main Annotations and Where to Declare Them

Three core annotations:

~~~java
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "payment_type")
@DiscriminatorValue("CARD")
~~~

| Annotation | Where to Place? | Effect |
| --- | --- | --- |
| `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)` | Root entity of the inheritance tree | Chooses to store all subclasses in a single table |
| `@DiscriminatorColumn` | Root entity | Specifies the subtype-identifying column and discriminator type |
| `@DiscriminatorValue` | An entity in the tree, usually each subclass | Specifies the discriminator value for that class |
| `@Table` | Root entity | Specifies the shared table name for the entire hierarchy |
| `@Entity` | Root and entity subclasses | Registers each class in the JPA model |

JPA defaults to the `SINGLE_TABLE` strategy for entity inheritance if no strategy is specified, but **you should declare it explicitly** so readers know the intent and avoid confusion with `JOINED` or `TABLE_PER_CLASS`.

If `@DiscriminatorColumn` is omitted, JPA typically uses a default STRING discriminator named `DTYPE`. When `@DiscriminatorValue` is omitted for an entity, the provider uses a default rule based on the entity name for string discriminators. For real schemas or existing data, explicitly specify names and values so they remain stable across class renames.

### 3.1. What Does @DiscriminatorColumn Define?

Example:

~~~java
@DiscriminatorColumn(
    name = "payment_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
~~~

- `name`: column name in the shared table.
- `discriminatorType`: JPA discriminator type; usually `STRING`, also `CHAR` or `INTEGER`.
- `length`: column length for string discriminators during DDL generation, not the maximum number of subtypes.

Declaring `STRING` with stable codes like `CARD`, `BANK`, `CASH` is generally readable, aids direct data investigation, and avoids tying business meaning to hard-to-recognize integers.

## 4. Complete Example: Payment and Three Subtypes

The example uses Jakarta Persistence (`jakarta.persistence.*`), suitable for Hibernate/JPA applications using the Jakarta namespace. If a project belongs to an older JPA generation, imports will use `javax.persistence.*` accordingly.

### 4.1. Root Entity Payment

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(
    name = "payment_type",
    discriminatorType = DiscriminatorType.STRING,
    length = 16
)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal amount;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false, length = 20)
    private PaymentStatus status = PaymentStatus.PENDING;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Version
    private long version;

    protected Payment() {
        // JPA requires a no-arg constructor.
    }

    protected Payment(BigDecimal amount) {
        if (amount == null || amount.signum() <= 0) {
            throw new IllegalArgumentException(
                "Amount must be greater than 0");
        }
        this.amount = amount;
        this.createdAt = Instant.now();
    }

    public Long getId() {
        return id;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public PaymentStatus getStatus() {
        return status;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public void markCompleted() {
        if (status != PaymentStatus.PENDING) {
            throw new IllegalStateException(
                "Only pending transactions can be completed");
        }
        status = PaymentStatus.COMPLETED;
    }
}
~~~

Enum:

~~~java
public enum PaymentStatus {
    PENDING,
    COMPLETED,
    FAILED
}
~~~

Key takeaways:

- `Payment` is an **abstract entity**: it can be used for polymorphic queries but cannot be instantiated directly.
- `@Entity` is placed on the root even though the root is abstract, because Hibernate needs the parent class's entity metadata.
- `@Table(name = "payments")` is placed on the root, specifying the **single table**.
- `@Id` and `@GeneratedValue` define the ID for the entire hierarchy; child classes do not declare a new `@Id`.
- `@Version` is a shared attribute supporting optimistic locking.
- `@Inheritance` is placed on the root, not repeated on each subclass.
- `@DiscriminatorColumn` declares the type-distinguishing column, not a business status column.

Project imports/configurations and actual migrations must be compatible with the Hibernate version and dialect in use. Constructors, validation, and business states here are simplified to clarify the mapping.

### 4.2. CardPayment

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {

    @Column(name = "processor_token", length = 120)
    private String processorToken;

    @Column(name = "card_brand", length = 30)
    private String cardBrand;

    protected CardPayment() {}

    public CardPayment(BigDecimal amount,
                       String processorToken,
                       String cardBrand) {
        super(amount);

        if (processorToken == null || processorToken.isBlank()) {
            throw new IllegalArgumentException(
                "Missing card processor token");
        }
        if (cardBrand == null || cardBrand.isBlank()) {
            throw new IllegalArgumentException(
                "Missing card brand");
        }
        this.processorToken = processorToken;
        this.cardBrand = cardBrand;
    }

    public String getProcessorToken() {
        return processorToken;
    }

    public String getCardBrand() {
        return cardBrand;
    }
}
~~~

`CardPayment` is mapped to the **same `payments` table**. Its two fields become the `processor_token` and `card_brand` columns in the shared table. They are meaningful only for CARD rows.

The example stores only a token issued by the payment processor, not raw card numbers or sensitive card details in the illustrative model.

### 4.3. BankTransferPayment

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {

    @Column(name = "bank_code", length = 20)
    private String bankCode;

    @Column(name = "transfer_reference", length = 100)
    private String transferReference;

    protected BankTransferPayment() {}

    public BankTransferPayment(BigDecimal amount,
                               String bankCode,
                               String transferReference) {
        super(amount);

        if (bankCode == null || bankCode.isBlank()) {
            throw new IllegalArgumentException("Missing bank code");
        }
        if (transferReference == null ||
                transferReference.isBlank()) {
            throw new IllegalArgumentException(
                "Missing transfer reference");
        }
        this.bankCode = bankCode;
        this.transferReference = transferReference;
    }

    public String getBankCode() {
        return bankCode;
    }

    public String getTransferReference() {
        return transferReference;
    }
}
~~~

### 4.4. CashPayment

~~~java
import jakarta.persistence.DiscriminatorValue;
import jakarta.persistence.Entity;
import java.math.BigDecimal;

@Entity
@DiscriminatorValue("CASH")
public class CashPayment extends Payment {

    protected CashPayment() {}

    public CashPayment(BigDecimal amount) {
        super(amount);
    }
}
~~~

`CashPayment` has no specific fields but is still a valid subtype. Hibernate distinguishes it via the `CASH` discriminator and enables business processing under the proper Java type.

### 4.5. Things Not to Do in a Subclass

Do not write:

~~~java
@Entity
@Table(name = "card_payments")
public class CardPayment extends Payment { ... }
~~~

because the SINGLE_TABLE strategy **does not have a separate table for CardPayment**. Placing a separate `@Table` on a subclass may cause errors or be ignored by the provider depending on the situation; do not rely on this to create child tables.

Nor should you declare `@Id` on each subclass. The ID belongs to the root `Payment`, and every row in the shared table uses the same primary key space.

## 5. SQL Schema for SINGLE_TABLE

With PostgreSQL, an illustrative schema could be:

~~~sql
CREATE TABLE payments (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    payment_type VARCHAR(16) NOT NULL,
    amount NUMERIC(19, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE NOT NULL,
    version BIGINT NOT NULL,

    processor_token VARCHAR(120),
    card_brand VARCHAR(30),
    bank_code VARCHAR(20),
    transfer_reference VARCHAR(100)
);
~~~

Exact SQL names and types depend on dialect and migration decisions. The example uses PostgreSQL to illustrate the structure; it is not a DDL statement guaranteed to match every database.

The key point is that **a single table** contains both shared columns and the specific columns of all subtypes.

### 5.1. Why Must Specific Columns Usually Be Nullable?

A `BANK` row has no card token or card brand, while a `CARD` row has no bank code. Therefore:

~~~sql
processor_token VARCHAR(120) NULL,
card_brand VARCHAR(30) NULL,
bank_code VARCHAR(20) NULL,
transfer_reference VARCHAR(100) NULL
~~~

is the natural choice at the shared table level.

If you set:

~~~sql
card_brand VARCHAR(30) NOT NULL
~~~

then `BANK` and `CASH` rows will hit an invalid constraint, because they do not have a `card_brand`.

Similarly, placing `@Column(nullable = false)` on a subclass-only field can generate DDL requirements incompatible with the shared table. JPA/Hibernate may handle or restrict certain metadata depending on the version, but **do not rely on table-wide NOT NULL** for an attribute that applies to only one subtype.

### 5.2. Enforcing Specific Conditions with CHECK Constraints

Fields of `CardPayment` can still be **business-required** even though at the database level they must be nullable for other subtypes. PostgreSQL can enforce conditions by discriminator:

~~~sql
ALTER TABLE payments
ADD CONSTRAINT ck_payment_type
CHECK (payment_type IN ('CARD', 'BANK', 'CASH'));

ALTER TABLE payments
ADD CONSTRAINT ck_card_fields
CHECK (
    payment_type <> 'CARD'
    OR (
        processor_token IS NOT NULL
        AND card_brand IS NOT NULL
    )
);

ALTER TABLE payments
ADD CONSTRAINT ck_bank_fields
CHECK (
    payment_type <> 'BANK'
    OR (
        bank_code IS NOT NULL
        AND transfer_reference IS NOT NULL
    )
);
~~~

These are **per-subtype constraints**: for CARD rows, the two card fields must have values; for BANK rows, the two transfer fields must have values. CASH rows do not need to satisfy those specific conditions.

To prevent data of one subtype from appearing on another subtype, an additional constraint can be added, for example:

~~~sql
ALTER TABLE payments
ADD CONSTRAINT ck_card_columns_only_for_cards
CHECK (
    payment_type = 'CARD'
    OR (
        processor_token IS NULL
        AND card_brand IS NULL
    )
);
~~~

This CHECK is a **stricter** option. Whether to apply it depends on domain rules and data migration practices. Similarly, design constraints for other column groups if truly required.

Note: check constraints must be supported and enforced on the DBMS in use; dialects and database versions may vary. Constraints should be created/controlled via migrations.

### 5.3. Unique Constraints and Indexes

If `transferReference` must be unique among BANK transactions, PostgreSQL can use a partial unique index:

~~~sql
CREATE UNIQUE INDEX uk_bank_transfer_reference
ON payments (transfer_reference)
WHERE payment_type = 'BANK';
~~~

This is **PostgreSQL-specific** syntax. Other databases may require a different unique constraint or equivalent technique.

If the application frequently searches transactions by type and status:

~~~sql
CREATE INDEX idx_payments_type_status
ON payments (payment_type, status);
~~~

Whether an index helps depends on data distribution, selectivity, workload, and query plans. Do not create indexes on every column simply because the table holds multiple subtypes.

## 6. Persisting Entities: What Does Hibernate Do?

Suppose `EntityManager em` is participating in a valid transaction:

~~~java
CardPayment card = new CardPayment(
    new BigDecimal("250000.00"),
    "tok_provider_101",
    "VISA"
);

BankTransferPayment bank = new BankTransferPayment(
    new BigDecimal("500000.00"),
    "VCB",
    "trf_2026_001"
);

CashPayment cash = new CashPayment(
    new BigDecimal("80000.00")
);

em.persist(card);
em.persist(bank);
em.persist(cash);
~~~

Hibernate determines the subtype from the **actual class** of each entity and uses the corresponding `@DiscriminatorValue` when inserting.

Illustrative SQL, abbreviated in PostgreSQL style:

~~~sql
INSERT INTO payments (
    payment_type, amount, status, created_at, version,
    processor_token, card_brand
)
VALUES (
    'CARD', 250000.00, 'PENDING', ?, 0,
    'tok_provider_101', 'VISA'
);

INSERT INTO payments (
    payment_type, amount, status, created_at, version,
    bank_code, transfer_reference
)
VALUES (
    'BANK', 500000.00, 'PENDING', ?, 0,
    'VCB', 'trf_2026_001'
);
~~~

The SQL above is conceptual; the exact column list, parameter binding, parameter names, ID generation, and NULL columns generated by Hibernate may differ. **Do not expect Hibernate to always emit these exact INSERT statements verbatim.**

With `GenerationType.IDENTITY`, Hibernate typically must execute the insert to obtain the key from the database; this can also impact JDBC batching during bulk imports.

### 6.1. Do Not Assign the Discriminator Manually

For typical mappings, business code should not do the following:

~~~java
card.setPaymentType("CARD"); // Unnecessary and should not be done.
~~~

The discriminator is managed by Hibernate based on the subtype mapping. It is not a domain attribute needing a setter.

If the client needs to know the payment type in an API response, use a DTO with a dedicated `type` field, or have the API map from the Java class to a stable code. Avoid relying directly on default entity names as a public contract.

## 7. Loading Entities: Which Data Instantiates Which Class?

Example:

~~~java
Payment payment = em.find(Payment.class, 101L);
~~~

If the row has `payment_type = 'CARD'`, Hibernate creates or returns an entity whose actual type is `CardPayment`. When using:

~~~java
if (payment instanceof CardPayment cardPayment) {
    System.out.println(cardPayment.getCardBrand());
}
~~~

you are performing polymorphic behavior in Java based on the subtype.

With `em.find(CardPayment.class, id)`, Hibernate looks up by the entity subtype; if the ID exists but belongs to a different subtype, it cannot validly return a `CardPayment` for a BANK discriminator value. Exact behavior and SQL are provider-determined.

### 7.1. Watch Out for Invalid Discriminators

If the table contains a row with:

~~~text
payment_type = "CRYPTO"
~~~

but no entity subclass is mapped to that value, Hibernate may not know which entity type to instantiate, leading to an error when loading. Data mismatched with mapping is usually a **schema/migration/out-of-ORM write issue**, not a bug in `find()`.

Changing `@DiscriminatorValue("BANK")` to `"TRANSFER"` without updating legacy data can prevent old records from being recognized properly. Discriminator codes must be managed as part of the storage contract.

## 8. Polymorphic Queries with JPQL

A major benefit of SINGLE_TABLE is that **querying the parent entity can return multiple child entity types**.

### 8.1. Querying the Root to Fetch All Subtypes

~~~java
List<Payment> payments = em.createQuery("""
    SELECT p
    FROM Payment p
    ORDER BY p.createdAt DESC
    """, Payment.class)
    .setMaxResults(50)
    .getResultList();
~~~

The list may contain `CardPayment`, `BankTransferPayment`, and `CashPayment` objects. In SQL, Hibernate primarily reads from the **single `payments` table** and uses the discriminator to instantiate each subtype.

Example loop:

~~~java
for (Payment payment : payments) {
    System.out.println(
        payment.getClass().getSimpleName()
        + ": " + payment.getAmount()
    );
}
~~~

When working with Hibernate proxies/enhancement, `getClass()` may not be the best way to infer the subtype in all lazy association contexts; if type-based business APIs are needed, use polymorphic methods, `TYPE` in JPQL, or type-checking mechanisms compatible with the Hibernate version in use.

### 8.2. Querying a Single Subclass

~~~java
List<CardPayment> cards = em.createQuery("""
    SELECT c
    FROM CardPayment c
    WHERE c.cardBrand = :brand
    ORDER BY c.id DESC
    """, CardPayment.class)
    .setParameter("brand", "VISA")
    .getResultList();
~~~

Hibernate can add the discriminator condition corresponding to `CARD` to fetch only rows of that subtype. No separate table join for `CardPayment` is needed, because subtype columns reside directly in `payments`.

### 8.3. Filtering by TYPE in JPQL

JPA supports the `TYPE` expression to check entity type:

~~~java
List<Payment> cardPayments = em.createQuery("""
    SELECT p
    FROM Payment p
    WHERE TYPE(p) = CardPayment
    """, Payment.class)
    .getResultList();
~~~

`CardPayment` here is the entity name in JPQL, not the SQL discriminator string `'CARD'`. If the entity is declared with `@Entity(name = "...")` using a different name, the query must use the matching entity name.

Depending on needs, querying `FROM CardPayment` directly is often simpler when subclass-specific fields are needed.

### 8.4. TREAT and Accessing Subtype Attributes

JPA provides `TREAT` to narrow the type of an entity expression in polymorphic queries. When needing to access subtype-specific fields through a root reference, `TREAT` can be useful, though syntax, JOINs, and optimization capabilities depend on the JPA provider/version and query structure.

Example finding all large payments without needing `TREAT`:

~~~java
List<Payment> expensive = em.createQuery("""
    SELECT p
    FROM Payment p
    WHERE p.amount > :minAmount
    """, Payment.class)
    .setParameter("minAmount", new BigDecimal("1000000.00"))
    .getResultList();
~~~

Example where only CardPayment-specific fields are needed—querying the subclass directly is more readable:

~~~java
List<String> brands = em.createQuery("""
    SELECT DISTINCT c.cardBrand
    FROM CardPayment c
    """, String.class)
    .getResultList();
~~~

### 8.5. Projection Queries for Lists

If an API only needs ID, amount, status, and creation timestamp, a DTO projection can be used instead of loading the entire entity:

~~~java
List<PaymentSummary> summaries = em.createQuery("""
    SELECT new com.example.PaymentSummary(
        p.id, p.amount, p.status
    )
    FROM Payment p
    ORDER BY p.id DESC
    """, PaymentSummary.class)
    .setMaxResults(20)
    .getResultList();
~~~

This assumes `PaymentSummary` has a matching constructor. Using SINGLE_TABLE does not force every query to load all columns of every subtype. **Projection** is well suited for list screens and reports needing only a few fields.

## 9. Modifying and Deleting Entities in SINGLE_TABLE

### 9.1. UPDATE Still Targets the Shared Table by ID

When updating status:

~~~java
Payment payment = em.find(Payment.class, paymentId);
payment.markCompleted();
~~~

If the entity is managed within a transaction, Hibernate tracks persistent changes and writes them to the `payments` table on flush. With `@Version`, the update SQL typically participates in version checking to detect whether another transaction modified the same row.

An illustrative UPDATE statement:

~~~sql
UPDATE payments
SET status = 'COMPLETED', version = version + 1
WHERE id = 101 AND version = 0;
~~~

Actual SQL may update additional columns or include other conditions depending on mapping and configuration. The core point is that **there is no UPDATE to a separate subclass table**.

### 9.2. DELETE Involves Only the Hierarchy's Shared Table

When calling:

~~~java
Payment payment = em.find(Payment.class, id);
em.remove(payment);
~~~

Hibernate can delete the corresponding row in the `payments` table. However, if the entity has relationships to other tables, foreign keys, cascades, and lifecycle callbacks may cause the operation to emit additional SQL. SINGLE_TABLE only eliminates the need to join across subclass tables; it does not remove other relationships.

### 9.3. Do Not Change Subtype by Changing the Discriminator

Suppose a card payment is refunded and reprocessed via bank transfer. Do not solve this with SQL:

~~~sql
UPDATE payments
SET payment_type = 'BANK'
WHERE id = 101;
~~~

The old row still retains `processor_token` and `card_brand` values and lacks the required BANK columns. Furthermore, any managed entity in the persistence context still has the class `CardPayment`.

If the business domain truly changes the payment method, it is usually better to model it as **a new transaction, a state change request, or another entity representing the method selection**, rather than forcing a runtime type change on an already persisted entity.

## 10. Advantages of SINGLE_TABLE

### 10.1. No JOINs Needed to Reconstruct the Hierarchy

With `JOINED`, Hibernate often needs to combine parent and child tables to retrieve subtype details. With SINGLE_TABLE, shared and specific columns already reside in the same row. Polymorphic queries on the root can therefore be simpler and faster.

### 10.2. One Primary Key and One Shared Table

Each entity has a unique ID in the `payments` table. A repository for the root can access all transactions without merging data from multiple tables.

### 10.3. Well Suited When Many Queries Target Shared Attributes

Reports such as “total payments by status,” “transactions today,” or “50 most recent transactions” primarily read shared columns. A unified table makes these queries easy to express.

### 10.4. Adding a Java Subtype Can Be Relatively Simple

When adding a `WalletPayment` class, you can add the necessary columns to the table, declare `@Entity`, and add `@DiscriminatorValue("WALLET")`. However, this is **still a schema and data contract change**, not always just a Java edit.

## 11. Disadvantages and Limitations

### 11.1. Wide Tables and Many NULLs

If a hierarchy has 20 subtypes, each with many specific attributes, the shared table can contain hundreds of columns. Most columns will be NULL for most rows.

Actual impact depends on the database: storage engines can represent NULL fairly compactly, but wide schemas still complicate migrations, indexing, ORM mapping, and data reading. Do not evaluate cost solely by counting NULL cells; examine table size, I/O, and workload.

### 11.2. Subtype-Specific NOT NULL Constraints Are Hard to Enforce

A `bank_code` column may be mandatory for BANK but must be NULL for CARD/CASH. Table-wide `NOT NULL` does not fit; conditional CHECK constraints or appropriate domain/application and database protections are required.

### 11.3. Schema Changes Affect the Entire Inheritance Tree

Adding a subtype or specific field usually requires altering the shared table. When the table is very large, some migration/index operations can cause locks or performance degradation. Safe migration strategies must be considered.

### 11.4. The Discriminator Is a Data Contract

Discriminator values must stay consistent across Java mappings, legacy data, imports/exports, migrations, and concurrently running code during rollouts. An unrecognized value can cause entity loading to fail.

### 11.5. Overly Broad Queries May Read Unnecessary Columns

If a query loads full root entities, the provider may read many subtype-related columns to reconstruct instances. With wide tables, inspect the actual SQL and use projections when only shared data is needed.

### 11.6. SINGLE_TABLE Does Not Solve N+1 for External Relationships

If `Payment` has `@ManyToOne Customer customer` or each subtype has other lazy relationships, iterating over a list of payments and invoking relationships can trigger N+1 queries. SINGLE_TABLE only governs **entity inheritance**; fetch planning for associations still needs independent optimization.

## 12. When Is SINGLE_TABLE Suitable?

SINGLE_TABLE is worth considering when:

- Subtypes share **many common attributes** and the number of specific attributes is not excessive.
- **Polymorphic queries** on the root entity are frequently needed.
- You want to minimize JOINs across subtype tables.
- The number of subtypes is relatively stable, or adding subtypes does not make the table unwieldy.
- Specific constraints can be expressed via business validation and conditional constraints.
- All subtypes genuinely belong to **one domain concept with similar identity and lifecycle**.

Examples: `Notification` with `EmailNotification` and `SmsNotification` sharing many columns; `Payment` with a few payment methods; `Document` having a few variants with relatively similar structures.

Do not choose SINGLE_TABLE merely because Java code uses the `extends` keyword. Code inheritance does not require all classes to be entities or share a single table. First identify the domain model and how data is used.

## 13. Comparing SINGLE_TABLE, JOINED, and TABLE_PER_CLASS

JPA has three commonly referenced entity inheritance strategies:

| Criterion | SINGLE_TABLE | JOINED | TABLE_PER_CLASS |
| --- | --- | --- | --- |
| Table organization | One table for the whole tree | Parent table + child table per subtype | Each concrete class has its own table |
| Shared columns | Stored once in the shared table | Stored in the parent table | Often duplicated across concrete tables |
| Subtype distinction | Usually via discriminator | Combines table structure/metadata, optionally with discriminator | By concrete table |
| Polymorphic queries | Usually just one table | May require multiple JOINs | May require UNION across concrete tables |
| Subtype attributes | Many nullable columns in shared table | Placed in child tables | Placed in subtype tables |
| NOT NULL constraints for specific fields | Hard to apply directly; can use discriminator-based CHECK | Easily placed on subtype tables | Easily placed on concrete tables |
| Suitable for | Many shared fields, frequent polymorphic queries | Normalized schema and clearly distinct subtypes | Relatively independent subtypes, few root queries |

Example `JOINED`:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment { ... }
~~~

Typically there is a `payments` table for shared parts and `card_payments`, `bank_transfer_payments` tables for specific parts. Querying a CardPayment needs to link information across two tables.

Example `TABLE_PER_CLASS`:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.TABLE_PER_CLASS)
public abstract class Payment { ... }
~~~

Each concrete subtype has a table storing the required fields; querying `Payment` may need to combine results from multiple tables.

**No strategy is best for every system.** Choose based on domain structure, query workload, constraint requirements, and schema change frequency.

## 14. How Do SINGLE_TABLE and @MappedSuperclass Differ?

Attributes can be reused **without creating a polymorphic entity inheritance tree** using `@MappedSuperclass`:

~~~java
@MappedSuperclass
public abstract class AuditedEntity {

    @Column(name = "created_at")
    protected Instant createdAt;
}
~~~

Child entities receive the mapping of `createdAt`, but `AuditedEntity` does not itself become an entity with a table and cannot be queried directly with:

~~~java
SELECT a FROM AuditedEntity a
~~~

in the way an `@Inheritance` root entity can.

Meanwhile, with:

~~~java
@Entity
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
public abstract class Payment { ... }
~~~

`Payment` is the **root entity** of the hierarchy, usable in JPQL and as a polymorphic reference type for associations.

Use `@MappedSuperclass` when you want to share mappings or common state across entities without **needing a unified entity hierarchy**. Use `SINGLE_TABLE` when subtypes genuinely belong to a persistent hierarchy that must be distinguished by a discriminator and is frequently queried through the root.

## 15. SINGLE_TABLE with Associations

For example, an order with multiple payments can reference the **root entity**:

~~~java
@Entity
public class Order {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<Payment> payments = new ArrayList<>();
}
~~~

In the root `Payment`, you can declare:

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(name = "order_id")
private Order order;
~~~

A single FK `payments.order_id` can point to `orders.id` for all subtypes. In code, the `List<Payment>` collection can contain CardPayment, BankTransferPayment, and CashPayment.

SINGLE_TABLE allows relationships to the root to be stored uniformly in one table. However, cascade, orphan removal, and permission to create/delete payments must depend on the **business lifecycle**, not be inferred automatically from the inheritance strategy.

If only one subtype has a specific association, that field can live on the subclass. The corresponding FK resides in the shared table and will be nullable for other subtypes; conditional constraints may need to be added.

## 16. Designing Stable Discriminators

Discriminator values should be **stable storage codes**, for example:

~~~java
@DiscriminatorValue("CARD")
public class CardPayment extends Payment { ... }
~~~

Instead of relying on default class names, explicit codes help:

1. Rename Java classes without being forced to change all legacy data.
2. Easily identify subtypes when inspecting SQL data.
3. Control migrations when adding or removing a subtype.
4. Avoid unintended mismatches when code changes entity names.

Even so, **do not arbitrarily change codes** in production. Changing `BANK` to `TRANSFER` is a data migration, requiring careful attention to old and new code during rollout.

### 16.1. Should the Discriminator Be Mapped as a Regular Field?

Normally Hibernate manages the discriminator, so you do not need to write:

~~~java
private String paymentType;
~~~

as an independent persistent attribute. Declaring an extra field mapped to the same discriminator column without careful mapping adjustments can cause column conflicts or false expectations about updatability.

If business logic needs to read the payment type, polymorphic classes/interfaces or DTOs can be used. Hibernate also has advanced discriminator mapping mechanisms, but do not introduce them into a simple model without a clear requirement.

### 16.2. Legacy Systems Without a Discriminator

If an existing table distinguishes subtypes using an expression or another group of columns, moving to SINGLE_TABLE with a standard discriminator requires migration. Hibernate provides extensions such as `@DiscriminatorFormula` for special cases, though that is a Hibernate-specific feature and depends on SQL/dialect.

In new designs, an explicit discriminator column is generally easier to manage and migrate.

## 17. Migrating an Existing Table to SINGLE_TABLE

Suppose an application previously had only a `payments` table for a single transaction type and now wants to expand into multiple subtypes.

Illustrative process:

1. **Define the domain model**: which subtypes need to exist, what the stable discriminator codes are, and what the shared/specific fields are.
2. **Add the discriminator column** to the existing table. Before adding a NOT NULL constraint, determine how to populate values for existing rows.
3. **Add subtype columns** as nullable in the shared table.
4. **Backfill legacy data** using reliable rules; do not rely on vague guesswork.
5. **Add CHECK/UNIQUE/FK constraints** once data has been cleaned.
6. **Deploy Hibernate code** with `@Inheritance` and corresponding `@DiscriminatorValue` annotations.
7. **Verify read/write paths during rollout**, especially when multiple application versions run concurrently.
8. **Measure SQL, indexes, locks, and latency** on the actual table.

Example initial statements for PostgreSQL:

~~~sql
ALTER TABLE payments
ADD COLUMN payment_type VARCHAR(16);

ALTER TABLE payments
ADD COLUMN processor_token VARCHAR(120);

ALTER TABLE payments
ADD COLUMN card_brand VARCHAR(30);

ALTER TABLE payments
ADD COLUMN bank_code VARCHAR(20);

ALTER TABLE payments
ADD COLUMN transfer_reference VARCHAR(100);
~~~

Next, assign `payment_type` for legacy rows **based on reliable source data**. If all legacy records were cash payments, you can run:

~~~sql
UPDATE payments
SET payment_type = 'CASH'
WHERE payment_type IS NULL;
~~~

Apply this only if that premise is true. If legacy data contains multiple payment methods, classify each row accurately according to business rules.

Once backfilled, NOT NULL and per-type CHECK constraints can be added. In large systems, consider locks, migration duration, concurrent index creation if supported by the database, and a rollback plan.

### 17.1. Why Is Changing @Inheritance Not Enough?

Switching from `JOINED` to `SINGLE_TABLE` or vice versa changes **where data is stored**. Merely changing annotations will not automatically move rows from subclass tables into the shared table. Schema migrations, data movement, and ID/FK consistency checks are required.

You can run `hibernate.hbm2ddl.auto=validate` to partially verify schema compatibility after migration; `validate` does not fix schemas or guarantee every record has a valid discriminator.

## 18. Practical Performance and Query Considerations

### 18.1. Polymorphic Queries Can Be Fast, but Are Not Free

With `Payment` data containing multiple subtypes, the query:

~~~sql
SELECT id, payment_type, amount, status
FROM payments
WHERE status = 'PENDING'
ORDER BY id DESC
LIMIT 50;
~~~

needs to read only one table. However, when the table is very large, index choices and pagination style still determine performance. Inspect the query plan using `EXPLAIN` or appropriate DB tools.

### 18.2. Multiple Subtypes Do Not Automatically Make Queries Optimal

If 95% of rows are CARD and a request reads only BANK, an index on `payment_type` has very different selectivity than a 50–50 split. Indexes should be based on data distribution and query patterns.

### 18.3. Unnecessary Subtype Columns May Be Loaded

When loading full entities at the root, Hibernate may select a wide set of columns to instantiate subclass objects. If a screen only needs amount and status, use a DTO projection. Do not blame all costs on the discriminator while ignoring the number of columns and rows actually read.

### 18.4. Batch Inserts and ID Generation

SINGLE_TABLE does not by itself determine batch insert capability. With `GenerationType.IDENTITY`, needing to retrieve IDs immediately can limit batching in Hibernate depending on version and driver. When handling bulk ingestion, check JDBC batch size configuration, key generation strategy, and actual SQL.

### 18.5. Caching and Subtype Changes

The second-level cache or persistence context retains data by entity identity/type mapping. Modifying the discriminator directly outside the ORM can leave stale objects or incompatible cache entries. In normal business flows, do not “change the type” of an entity via SQL; if a migration must do so, plan cache invalidation and appropriate downtime/rollout.

## 19. Common Errors and Root-Cause Identification

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Hibernate fails to recognize subtype on load | Discriminator holds an unmapped value | Check data and `@DiscriminatorValue` |
| Inserting BANK reports NOT NULL on `card_brand` | CARD-specific column set to table-wide NOT NULL | Use discriminator-conditional constraints |
| Hibernate looks for `card_payments` table unexpectedly | Subclass mapping incorrect for SINGLE_TABLE or conflicting config | Place `@Inheritance` and `@Table` appropriately on root |
| Subclass saves without specific fields | Fields not mapped with proper access strategy or schema mismatch | Check annotations, `@Id` placement, and physical columns |
| JPQL `FROM Payment` fails | Root is `@MappedSuperclass` instead of `@Entity`, or entity not registered | Use a true root entity and configure entity scanning |
| Subclass query returns fewer rows | Discriminator filter or data contains mismatched codes | Check generated SQL and actual data |
| Class rename migration breaks reading old data | Relied on default entity-name discriminator | Use explicit stable codes and migrate if renaming is required |
| Deleting root causes FK error | Other associations/tables still reference the row | Design cascades and FK constraints per business rules |
| Table becomes too wide, hard to add subtypes | Each subtype has too many specific attributes | Consider JOINED, composition, or splitting aggregates |
| Subtype-dependent updates get overwritten | Direct/bulk updates outside ORM or concurrent updates | Review transactions, `@Version`, and domain invariants |

## 20. Design Decisions That Should Precede Annotations

Before choosing SINGLE_TABLE, answer:

1. **Is the subtype genuinely an “is-a” of the root?** `CardPayment` is a `Payment`; `Customer` and `Invoice` are not an inheritance relationship.
2. **Do all subtypes share the same identity/lifecycle?** If differences are too large, consider splitting entities or aggregates.
3. **How many shared vs. specific columns are there?** SINGLE_TABLE fits well when shared columns are numerous and specific columns do not explode.
4. **Are root queries frequent?** If polymorphism is the primary use case, a single table can be advantageous.
5. **Are subtype-specific NOT NULL/UNIQUE/FK constraints required?** Evaluate how well constraints can be expressed on the shared table.
6. **Will subtypes be added frequently?** Assess migration impact on a large single table.
7. **Is the schema read directly by other services?** The discriminator is a data contract that must be governed.
8. **Are subtype-specific queries frequent?** Consider appropriate indexes and projections.

If subtypes have completely different structures and many specific required columns, `JOINED` or separate independent entities may be easier to maintain. If only a few basic fields need to be shared without polymorphic queries, `@MappedSuperclass` or composition may be simpler.

## 21. Practice Exercises

### Exercise 1: Identify Table and Discriminator

Given the mapping:

~~~java
@Entity
@Table(name = "notifications")
@Inheritance(strategy = InheritanceType.SINGLE_TABLE)
@DiscriminatorColumn(name = "kind")
abstract class Notification {
    @Id
    Long id;
    String message;
}

@Entity
@DiscriminatorValue("EMAIL")
class EmailNotification extends Notification {
    String emailAddress;
}

@Entity
@DiscriminatorValue("SMS")
class SmsNotification extends Notification {
    String phoneNumber;
}
~~~

Sketch the single-table schema, point out the discriminator column, and explain why `emailAddress`/`phoneNumber` are typically nullable at the shared table level.

### Exercise 2: Why Not Simple NOT NULL?

A system requires `CardPayment.cardBrand`, while `BankTransferPayment` has no cardBrand. What error does `ALTER TABLE payments ALTER COLUMN card_brand SET NOT NULL` cause? Describe a suitable CHECK constraint for the CARD discriminator.

### Exercise 3: Polymorphic Queries

With the `Payment` hierarchy above, write JPQL to:

1. Retrieve the 20 most recent payments, regardless of subtype.
2. Retrieve all `CardPayment` instances for the VISA brand.
3. Filter payments having only the BANK subtype using `TYPE`.

Explain why these queries do not require joining subclass tables with SINGLE_TABLE.

### Exercise 4: Distinguishing Inheritance from MappedSuperclass

Suppose `AuditedEntity` only contains `createdAt` and `updatedAt` for reuse across several other entities, and those entities do not need to be queried together as a hierarchy. Should `@MappedSuperclass` or `@Inheritance(SINGLE_TABLE)` be chosen? Why?

### Exercise 5: Discriminator Migration

The database already contains rows with `payment_type = 'WIRE'`, while new code renames the annotation to `@DiscriminatorValue("BANK")`. What consequences could occur? If the code must be changed, what migration and rollout steps would you take?

### Suggested Answers

- **Exercise 1:** A single `notifications` table containing `id`, `kind`, `message`, `emailAddress`, and `phoneNumber`; the two subtype-specific columns are typically NULL on rows of the other subtype.
- **Exercise 2:** Table-wide NOT NULL would block BANK/CASH; use a conditional CHECK `payment_type <> 'CARD' OR card_brand IS NOT NULL`.
- **Exercise 3:** Query `FROM Payment` for the whole hierarchy; `FROM CardPayment` for the subtype; `WHERE TYPE(p) = BankTransferPayment` for the BANK type.
- **Exercise 4:** `@MappedSuperclass` is appropriate because only mapping reuse is needed, with no requirement for polymorphic queries/identity through a root.
- **Exercise 5:** Old values not matching the new discriminator can cause loading errors; backfill codes, coordinate old/new code, update constraints, and verify data.

---

**Key Takeaway:** With `@Inheritance(strategy = InheritanceType.SINGLE_TABLE)`, **all entities in the same hierarchy are stored in a single table**, a discriminator column identifies the subtype, and subtype-specific columns must normally accept NULL for rows of other subtypes. This strategy is convenient for polymorphic queries and avoids parent–child table JOINs, but requires careful design of conditional constraints, migrations, indexes, and table width to fit business needs.
