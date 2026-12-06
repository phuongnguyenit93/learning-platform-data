# Entity Inheritance with JOINED in Hibernate

In Jakarta Persistence (JPA) and Hibernate ORM, `InheritanceType.JOINED` maps **a Java entity inheritance tree** to **multiple relational tables**. The root entity's table holds shared attributes; each subclass entity has a table storing its specific attributes. Child records link to parent records using the **same primary key value** (*shared primary key*). When reading, Hibernate joins the tables to reconstruct the proper Java object, even when querying through the parent class type.

This is an important persistence design choice: it expresses the **“is-a”** relationship in the domain and keeps subtype-specific columns separated, while increasing the number of tables and joins. This lesson uses the `jakarta.persistence.*` API and explains behavior based on Hibernate ORM 6.x; table names, generated SQL, and certain optimizations may vary by Hibernate version, JDBC driver, and `Dialect`.

## 1. From Java Class Tree to Table Structure

Suppose a payment system supports these forms:

- `CardPayment` stores the last four digits of the card and the payment gateway transaction reference.
- `BankTransferPayment` stores the bank's reference code.
- Both are a `Payment`: having an ID, amount, currency code, and update version.

~~~text
                     Payment (abstract)
                     /                \
              CardPayment       BankTransferPayment
~~~

If everything sits in one table, most subtype-specific columns may be null. If each subclass has an independent table containing all shared columns, the schema duplicates columns and polymorphic queries become more complex. `JOINED` splits the data into:

~~~mermaid
flowchart TD
    P["payments: id, amount_minor, currency_code, version"]
    C["card_payments: payment_id, card_last4, gateway_reference"]
    B["bank_transfer_payments: payment_id, bank_reference"]
    P -->|"id = payment_id (PK + FK)"| C
    P -->|"id = payment_id (PK + FK)"| B
~~~

**One `CardPayment` is one entity, even though it has two physical rows in the database.** The key `card_payments.payment_id` is the primary key of the child table and simultaneously a foreign key to `payments.id`. Hibernate does not generate a second ID for the subclass.

### 1.1. What JOINED Solves

| Need | How JOINED Addresses It |
| --- | --- |
| Sharing attributes across subtypes | Places shared attributes in the root entity table. |
| Type-specific attributes | Stores them in the subclass's corresponding table; can enforce per-column constraints. |
| Polymorphic references from other entities | Association points to the root table; actual runtime type can be any matching subclass. |
| Querying all subtypes | HQL/JPQL queries on the root entity retrieve entities of all subclasses. |
| Unified identity | ID is declared at the root and reused as PK/FK in child tables. |
| Distinguishing Java type on load | Hibernate combines metadata and child table data; a discriminator can be used but is not mandatory in all JOINED mappings. |

## 2. Complete Declaration with JPA Annotations

### 2.1. Root Entity: `Payment`

**Payment.java**

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.Inheritance;
import jakarta.persistence.InheritanceType;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
public abstract class Payment {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "amount_minor", nullable = false)
    private long amountMinor;

    @Column(name = "currency_code", length = 3, nullable = false)
    private String currencyCode;

    @Version
    private long version;

    protected Payment() {
        // No-arg constructor for JPA.
    }

    protected Payment(long amountMinor, String currencyCode) {
        this.amountMinor = amountMinor;
        this.currencyCode = currencyCode;
    }

    public Long getId() {
        return id;
    }

    public long getAmountMinor() {
        return amountMinor;
    }

    public String getCurrencyCode() {
        return currencyCode;
    }

    public long getVersion() {
        return version;
    }
}
~~~

In this example, monetary amounts are stored in minor units using `long`, which is purely an illustrative domain choice. `BigDecimal` with appropriate precision/scale configuration can also be used.

Points to remember:

- `@Entity` on `Payment` creates a **table-mapped entity root**. Even though the Java class is `abstract`, the `payments` table still exists.
- `@Inheritance(strategy = InheritanceType.JOINED)` sets the strategy for the entire entity tree.
- `@Id` and the identifier generator sit at the **root**; subclasses inherit this ID.
- `@Version` can be placed at the root to manage optimistic locking for entities of all subclasses.
- `GenerationType.IDENTITY` is a simple choice to illustrate SQL; `SEQUENCE`/`AUTO` may be better suited to specific DBMSs and JDBC batching requirements.

Do not place another independent `@Id` on `CardPayment` just because the subclass has its own table: doing so breaks the meaning of **one identifier for one entity**.

### 2.2. Child Entity: `CardPayment`

**CardPayment.java**

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "card_payments")
@PrimaryKeyJoinColumn(
    name = "payment_id",
    referencedColumnName = "id"
)
public class CardPayment extends Payment {

    @Column(name = "card_last4", nullable = false, length = 4)
    private String cardLast4;

    @Column(name = "gateway_reference", nullable = false, length = 100)
    private String gatewayReference;

    protected CardPayment() {
    }

    public CardPayment(
            long amountMinor,
            String currencyCode,
            String cardLast4,
            String gatewayReference
    ) {
        super(amountMinor, currencyCode);
        this.cardLast4 = cardLast4;
        this.gatewayReference = gatewayReference;
    }

    public String getCardLast4() {
        return cardLast4;
    }

    public String getGatewayReference() {
        return gatewayReference;
    }

    public void changeGatewayReference(String newReference) {
        this.gatewayReference = newReference;
    }
}
~~~

`@PrimaryKeyJoinColumn` specifies the column in the subclass table joining to the root table's primary key:

~~~text
card_payments.payment_id  →  payments.id
~~~

This annotation **does not declare a `@OneToOne` relationship between two entities**. Two tables hold parts of the same entity managed via `JOINED`. When the subclass key name matches the default convention, `@PrimaryKeyJoinColumn` can be omitted; in this example, we declare it to use `payment_id` instead of the root table's `id`.

### 2.3. Child Entity: `BankTransferPayment`

**BankTransferPayment.java**

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.Table;

@Entity
@Table(name = "bank_transfer_payments")
@PrimaryKeyJoinColumn(
    name = "payment_id",
    referencedColumnName = "id"
)
public class BankTransferPayment extends Payment {

    @Column(name = "bank_reference", nullable = false, length = 100)
    private String bankReference;

    protected BankTransferPayment() {
    }

    public BankTransferPayment(
            long amountMinor,
            String currencyCode,
            String bankReference
    ) {
        super(amountMinor, currencyCode);
        this.bankReference = bankReference;
    }

    public String getBankReference() {
        return bankReference;
    }
}
~~~

Child classes declare only their specific columns. Root fields such as `id`, `amountMinor`, `currencyCode`, and `version` are inherited in Java and stored in `payments`.

## 3. Physical Schema and Shared Primary Key

Illustrative DDL in modern PostgreSQL-style syntax (identity syntax, column types, and constraint names may differ in other DBMSs):

~~~sql
create table payments (
    id bigint generated by default as identity primary key,
    amount_minor bigint not null,
    currency_code varchar(3) not null,
    version bigint not null
);

create table card_payments (
    payment_id bigint primary key,
    card_last4 varchar(4) not null,
    gateway_reference varchar(100) not null,
    constraint fk_card_payment_parent
        foreign key (payment_id) references payments(id)
);

create table bank_transfer_payments (
    payment_id bigint primary key,
    bank_reference varchar(100) not null,
    constraint fk_transfer_payment_parent
        foreign key (payment_id) references payments(id)
);
~~~

A `CardPayment` with ID 1001 would have the following rows:

**payments**

| id | amount_minor | currency_code | version |
| ---: | ---: | --- | ---: |
| 1001 | 5999 | USD | 0 |
| 1002 | 125000 | VND | 0 |

**card_payments**

| payment_id | card_last4 | gateway_reference |
| ---: | --- | --- |
| 1001 | 4242 | gw-card-901 |

**bank_transfer_payments**

| payment_id | bank_reference |
| ---: | --- |
| 1002 | bank-trf-882 |

Thus, the two rows associated with ID 1001 describe **one `CardPayment`**. There is no `bank_transfer_payments(1001)` row for that transaction when data is consistent.

### 3.1. PK and FK on the Same Column

The `card_payments.payment_id` column carries two constraints:

1. **Primary key**: no two `card_payments` rows can share the same ID.
2. **Foreign key**: when constraints are enforced, no `card_payments` row can point to a nonexistent `payments.id`.

This is the integrity foundation of `JOINED`. Note, however: two independent FKs from two child tables **do not prevent** ID 1001 from appearing in both `card_payments` and `bank_transfer_payments`. Nor do they enforce that every `payments` row must have a row in exactly one child table. Hibernate manages hierarchy consistency through the ORM; if there are external SQL write paths, appropriate procedures and/or constraints are needed to ensure an entity belongs to only one subtype.

### 3.2. Does an `abstract` Parent Class Create a Table?

**Yes.** `@Entity` + `JOINED` causes `Payment` to have a root table even though `new Payment()` cannot be called. `abstract` is a Java-level rule; it does not prevent an SQL script from inserting a `payments` row without a subtype.

This differs from `@MappedSuperclass`: a mapped superclass shares column declarations with child classes but does not become an independently managed entity, has no separate table, and cannot be used as a polymorphic query root like `from Payment` if only `@MappedSuperclass` is present.

## 4. Persisting a JOINED Entity: Writing Multiple Tables in One Transaction

~~~java
EntityManager entityManager = entityManagerFactory.createEntityManager();

try {
    entityManager.getTransaction().begin();

    CardPayment card = new CardPayment(
            5999L,
            "USD",
            "4242",
            "gw-card-901"
    );
    entityManager.persist(card);

    entityManager.getTransaction().commit();

    System.out.println(card.getId());
} catch (RuntimeException ex) {
    if (entityManager.getTransaction().isActive()) {
        entityManager.getTransaction().rollback();
    }
    throw ex;
} finally {
    entityManager.close();
}
~~~

This snippet assumes a configured `EntityManagerFactory` using **resource-local transactions**. In Spring or JTA, transactions are typically managed by the container/framework; this example does not represent all transaction mechanisms.

When saving `CardPayment`, Hibernate must write:

~~~sql
-- Step 1: create the shared part; DB generates id.
insert into payments (amount_minor, currency_code, version)
values (?, ?, ?);

-- Step 2: use that id to write the subclass-specific part.
insert into card_payments (
    payment_id, card_last4, gateway_reference
)
values (?, ?, ?);
~~~

The two `INSERT` statements may occur at different times depending on `flush` and identifier generation, but they reside within the same ORM-managed transaction. If writing to the child table fails, the application must roll back; never commit the parent table alone, as that could leave incomplete data.

### 4.1. Primary Key Generated Once at the Root

With `GenerationType.IDENTITY`, the database generates the ID in `payments`. Hibernate retrieves that value to insert `card_payments.payment_id`. Subclasses **do not need another generator**.

If using `SEQUENCE`, the sequence can be configured at the root. Some DBMS/Hibernate setups allow pre-allocating IDs and improving batching; conversely, `IDENTITY` often requires executing the `INSERT` to obtain the ID, impacting batching capability. Choose based on DBMS, write load, and migrations rather than applying a blanket rule that “every JOINED hierarchy needs IDENTITY.”

### 4.2. Three-Level Trees

If extended to:

~~~text
Payment
  └── OnlinePayment
        └── CardPayment
~~~

and each class is an `@Entity` with a table under `JOINED`, a single `CardPayment` may need to insert into **three tables** along the inheritance path. This consequence becomes increasingly important with multi-level trees or high-throughput bulk ingestion requirements.

## 5. Reading Data: Joining to Instantiate the Proper Object Type

### 5.1. Loading a Specific Subclass

~~~java
CardPayment card =
        entityManager.find(CardPayment.class, 1001L);

System.out.println(card.getAmountMinor()); // From payments
System.out.println(card.getCardLast4());    // From card_payments
~~~

Illustrative SQL:

~~~sql
select
    p.id,
    p.amount_minor,
    p.currency_code,
    p.version,
    c.card_last4,
    c.gateway_reference
from card_payments c
join payments p on p.id = c.payment_id
where c.payment_id = ?;
~~~

Hibernate fetches the shared part from `payments`, the specific part from `card_payments`, and creates a managed `CardPayment`. Querying a subclass directly may require only the tables along that inheritance path.

### 5.2. Polymorphic Querying Through the Entity Root

~~~java
List<Payment> payments = entityManager
        .createQuery(
            "select p from Payment p order by p.id",
            Payment.class
        )
        .getResultList();

for (Payment payment : payments) {
    if (payment instanceof CardPayment card) {
        System.out.println("Card " + card.getCardLast4());
    } else if (payment instanceof BankTransferPayment transfer) {
        System.out.println("Bank " + transfer.getBankReference());
    }
}
~~~

HQL/JPQL on `Payment` can return all subclasses in the hierarchy. If all types must be fully loaded, an SQL form could be:

~~~sql
select
    p.id,
    p.amount_minor,
    p.currency_code,
    p.version,
    c.card_last4,
    c.gateway_reference,
    b.bank_reference
from payments p
left join card_payments c on c.payment_id = p.id
left join bank_transfer_payments b on b.payment_id = p.id
order by p.id;
~~~

This SQL illustrates **why polymorphic queries can incur many joins**. Hibernate may vary how it generates SQL and distinguishes subclasses—such as adding a `CASE` expression—depending on mapping and version. Do not treat the number and order of `JOIN`s in this example as a fixed guarantee.

### 5.3. Filtering by Type with `TYPE` and Accessing Specific Fields with `TREAT`

When only CardPayment is needed, you can query directly:

~~~java
List<CardPayment> cards = entityManager
        .createQuery(
            "select c from CardPayment c " +
            "where c.gatewayReference = :reference",
            CardPayment.class
        )
        .setParameter("reference", "gw-card-901")
        .getResultList();
~~~

If a `Payment` return type is needed while retrieving only the card subtype:

~~~java
List<Payment> cardsAsPayments = entityManager
        .createQuery(
            "select p from Payment p where type(p) = CardPayment",
            Payment.class
        )
        .getResultList();
~~~

JPQL provides `TYPE` to inspect entity types. `TREAT` can be used to downcast within a query:

~~~java
List<Payment> matching = entityManager
        .createQuery(
            "select p from Payment p " +
            "where treat(p as CardPayment).cardLast4 = :last4",
            Payment.class
        )
        .setParameter("last4", "4242")
        .getResultList();
~~~

This is a **query-level** downcast, not Java casting after pulling every row into RAM. Hibernate determines which subtype tables must participate in the corresponding SQL.

### 5.4. JOINED Is Not an Association Fetch Join

Joining `payments` with `card_payments` connects two parts of **a single entity**. It does not mean associations inside `CardPayment`, such as `@ManyToOne Merchant` or `@OneToMany Refund`, are eagerly fetched. Those associations have their own fetch plans and can trigger N+1 queries when accessed sequentially.

## 6. Relationships to the Root Class: One FK for All Subtypes

An `Invoice` can reference any payment:

~~~java
@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(name = "payment_id", nullable = false)
    private Payment payment;

    protected Invoice() {}

    public Payment getPayment() {
        return payment;
    }
}
~~~

This is a standalone snippet; `jakarta.persistence.*` imports are required. The FK of `invoices` references the **root** table:

~~~sql
create table invoices (
    id bigint primary key,
    payment_id bigint not null,
    constraint fk_invoice_payment
        foreign key (payment_id) references payments(id)
);
~~~

When loading `Invoice.payment`, the actual entity may be `CardPayment` or `BankTransferPayment`. The caller only needs the parent class's contract to handle shared behavior. If an application designs one FK for card and one FK for transfer, it must manually enforce “only one FK is populated”; using a hierarchy with a root entity better represents the is-a relationship.

If an association is intentionally restricted to `CardPayment` only, the target type and integrity should be designed against the corresponding subtype. Do not infer that any FK to the root automatically enforces the business rule “only card payments are allowed.”

## 7. Discriminator: Optional with JOINED

With `SINGLE_TABLE`, subtypes share one table so a type-distinguishing mechanism is required. With `JOINED`, **the presence of a row in a child table allows Hibernate to infer the subtype**, so a normal JOINED mapping **does not strictly require declaring `@DiscriminatorColumn`**.

An alternative is storing the payment kind directly at the root:

~~~java
@Entity
@Table(name = "payments")
@Inheritance(strategy = InheritanceType.JOINED)
@DiscriminatorColumn(
    name = "payment_kind",
    discriminatorType = DiscriminatorType.STRING,
    length = 24
)
public abstract class Payment {
    // Root attributes
}

@Entity
@Table(name = "card_payments")
@DiscriminatorValue("CARD")
public class CardPayment extends Payment {
    // Card attributes
}

@Entity
@Table(name = "bank_transfer_payments")
@DiscriminatorValue("BANK")
public class BankTransferPayment extends Payment {
    // Transfer attributes
}
~~~

This is an **alternative option** to the declarations in section 2. The abbreviated snippet is not three complete standalone source files. When using this option, the schema needs a `payment_kind` column and data must maintain values matching the subtype. Hibernate supports discriminators for JOINED, though default behavior, handling, and SQL may vary by version/provider.

A discriminator column **does not replace** primary-key joins or foreign-key constraints. A `payments` row stating `payment_kind = 'CARD'` while having a row in `bank_transfer_payments` is contradictory data. Simple DB FKs do not automatically compare discriminator enums against subtype tables; the application must prevent invalid data on all write paths, and additional constraints/triggers may be needed if SQL writes occur directly.

Do not add a discriminator simply out of habit from `SINGLE_TABLE`: identify concrete benefits for schema, system compatibility, or queries.

## 8. UPDATE, DELETE Operations, and Optimistic Locking

### 8.1. Modifying a Subclass Attribute

~~~java
CardPayment card = entityManager.find(CardPayment.class, paymentId);
card.changeGatewayReference("gw-card-902");
~~~

Hibernate dirty-checks managed entities and emits DML per mapping. Even though `gatewayReference` lives in `card_payments`, `@Version` sits in the `payments` table: Hibernate must protect optimistic locking across the whole entity, not just half of it.

SQL may include updating the specific attribute and checking/incrementing the version in the root table:

~~~sql
-- Logical sketch; actual order and number of statements are not fixed:
update card_payments
set gateway_reference = ?
where payment_id = ?;

update payments
set version = ?
where id = ? and version = ?;
~~~

Do not use this illustrative SQL to replace Hibernate's version management. If two transactions edit the same entity concurrently, the later transaction may encounter `OptimisticLockException` or the corresponding Hibernate exception. When using native SQL to modify child tables, handle version according to the same application policy to avoid bypassing optimistic locking.

### 8.2. Deleting a Child Entity

~~~java
CardPayment card = entityManager.find(CardPayment.class, paymentId);
entityManager.remove(card);
~~~

Physically, deleting a JOINED entity typically requires deleting its rows in the child table and root table, in an order honoring FKs:

~~~sql
delete from card_payments where payment_id = ?;
delete from payments where id = ?;
~~~

Hibernate may include version conditions and additional association/cascade operations depending on mapping. If `invoices` still holds an FK to `payments.id`, the DB may block parent deletion, so payment history retention and deletion behavior must be designed before using remove.

**`CascadeType.REMOVE` is not the mechanism linking the `payments` and `card_payments` rows.** Hibernate already knows they are one entity via JOINED metadata; cascade applies only to other entities referenced through associations.

### 8.3. Bulk HQL and Native SQL

Bulk updates/deletes may be translated by Hibernate into multiple statements when a hierarchy spans multiple tables. They do not share the same persistence context, callback, and optimistic locking semantics as per-entity managed operations. After bulk DML, currently managed entities may become stale.

Native SQL such as:

~~~sql
delete from payments where id = 1001;
~~~

does not necessarily delete subclass rows: depending on FKs, the command may be rejected or the DB may apply a configured `ON DELETE` action. Do not use SQL targeting only the root to replace `entityManager.remove(subclass)` without designing all dependencies.

## 9. Performance Trade-offs of JOINED

| Scenario | Typical Cost | Evaluation Approach |
| --- | --- | --- |
| Saving a subclass | Inserts into root and subclass tables (more levels mean more tables) | Statements/transaction, ID generator, batch support |
| Loading a subclass by ID | Joins root with tables along the inheritance path | Indexes on shared PK/FK, execution plan |
| Querying all root `Payment` | May outer join multiple subclass tables to identify/load types | Number of subtypes, width, pagination, filters |
| Querying only one subtype | Can avoid other subtypes' tables | Specific queries, actual execution plan |
| Filtering by shared columns | Data sits in the root table | Projections, indexes on root columns, Hibernate-generated SQL |
| Filtering by subclass columns | Must access subclass table | Indexes for filter conditions, `TYPE`/`TREAT` |
| Updating a subclass field | May also update version in the root | Locking, contention, DML count |
| Deleting a subclass | Multiple tables and dependent FKs | Deletion rules, transactions, retention |

### 9.1. Wide Inheritance Trees Increase Joins

A `select p from Payment p` query on a hierarchy with 20 subtypes may require many joins, even if the caller only displays `id` and `amountMinor`. Hibernate and the optimizer may reduce part of the cost depending on projections; the outcome cannot be confirmed from mapping alone.

Consider:

- Querying subtypes directly when the business case knows the exact type.
- Using DTOs/projections if only a few columns are needed; inspect the SQL rather than assuming Hibernate always reads only the root table.
- Paginating and loading details only when necessary.
- Building indexes for filter conditions on root and subtypes; the shared PK on the child already serves the primary join, but columns like `gateway_reference` may need dedicated indexes.
- Measuring `EXPLAIN`/query plans, DB CPU/I/O, and latency under realistic datasets.
- Keeping inheritance depth and branching appropriate, avoiding adding subtypes solely to reuse a few Java methods.

### 9.2. JOINED Does Not Solve Association N+1

Root/subclass joins are an **inheritance loading** cost. If each payment has a lazy `merchant` and iterating over 100 payments calls `getMerchant()`, N+1 queries can occur due to the association. Use appropriate fetch plans/DTOs/entity graphs or batch fetching for associations; merely changing inheritance strategy is unlikely to solve N+1.

### 9.3. Write Costs and `IDENTITY`

In the example, `IDENTITY` has the DB generate the ID at the root; Hibernate must obtain that ID before inserting into the child. Bulk inserting JOINED entities can be impacted by table count, grouping statements of the same type, insert order, and JDBC batching. If throughput matters, benchmark with `SEQUENCE` or a DBMS-appropriate generator rather than optimizing only `SELECT` statements.

## 10. Comparison with Other Strategies

| Model | Tables | Polymorphic Query via Root Entity? | Advantages | Trade-offs |
| --- | --- | --- | --- | --- |
| `SINGLE_TABLE` | One table for the whole hierarchy | Yes | An entity's data in one row; avoids inheritance joins | Specific columns often nullable; per-subtype constraints harder |
| **`JOINED`** | Root + table per subclass, linked by PK | Yes | Normalized schema; column constraints per subtype | Multi-table writes and polymorphic queries involve joins |
| `TABLE_PER_CLASS` | Each concrete entity has its own table containing inherited columns as well | Yes, though typically uses `UNION` or equivalent | No root/subclass join needed to read a subtype | Duplicated shared columns, more complex polymorphic queries and ID generation |
| `@MappedSuperclass` | No table created for the mapped superclass | **No** by mapped superclass name | Reuses Java fields and mappings | No polymorphic root entity |
| `@SecondaryTable` | One entity splits data across multiple tables | Does not create additional subtypes | Separates columns of **one entity type** | Does not model is-a inheritance |
| Composition + association | Linked entities/value objects | Depends on design | Flexible relationships and lifecycles | No built-in subclass polymorphism |

### 10.1. Distinguishing from `@MappedSuperclass`

~~~java
@MappedSuperclass
public abstract class AuditedEntity {
    @Column(name = "created_at")
    protected java.time.Instant createdAt;
}

@Entity
public class Product extends AuditedEntity {
    @Id
    private Long id;
}
~~~

`AuditedEntity` only provides shared mappings, has no table, and is not an entity query root. If the goal is merely sharing `createdAt`, do not create a JOINED hierarchy with separate tables just to reuse code.

### 10.2. Distinguishing from `@SecondaryTable`

~~~java
@Entity
@Table(name = "orders")
@SecondaryTable(
    name = "order_audit",
    pkJoinColumns = @PrimaryKeyJoinColumn(name = "order_id")
)
public class Order {
    @Id
    private Long id;

    @Column(table = "order_audit")
    private String auditSource;
}
~~~

Here there is only **one entity type Order**, yet its columns reside in two tables. There is no `CardPayment extends Payment` or any subclass. If the application needs genuine subtypes, `JOINED` reflects the model better; if you only want to split column groups, `@SecondaryTable` may fit.

### 10.3. When Should Composition Be Chosen?

If “card,” “transfer,” and “bank” parts have independent lifecycles, change independently, or originate from external systems, a composition model may be more natural than inheritance. Do not use `JOINED` simply because two objects share a few overlapping attributes. It fits when there is a genuine **shared identity, lifecycle, and type contract**.

## 11. Migrating from SINGLE_TABLE or Legacy Schemas to JOINED

Suppose `payments` currently contains all columns:

~~~text
payments
    id, kind, amount_minor, currency_code, version,
    card_last4, gateway_reference, bank_reference
~~~

Changing the annotation to `JOINED` **does not automatically move** `card_last4` and `bank_reference` to new tables. Data migration is required:

1. Inventory payment types and specific data; confirm `kind` is valid and required fields are not missing.
2. Create subclass tables with appropriate shared PK/FK, constraints, and indexes.
3. Backfill specific data per type.
4. Verify each root payment has the expected subtype; check PK/FK and invalid rows.
5. Synchronize write paths during deployment so new data does not appear only in the old or new schema.
6. Deploy the JOINED mapping and verify read/write SQL.
7. Drop old columns only after the cutover is stable, with a rollback/recovery plan.

Illustrative backfill SQL, assuming empty new tables and cleaned source data:

~~~sql
insert into card_payments (
    payment_id, card_last4, gateway_reference
)
select id, card_last4, gateway_reference
from payments
where kind = 'CARD';

insert into bank_transfer_payments (
    payment_id, bank_reference
)
select id, bank_reference
from payments
where kind = 'BANK';
~~~

For large databases, handle locking, batching/chunking, incoming data during backfill, and idempotency when rerunning scripts.

### 11.1. Checking Root Rows with Wrong Subtype Counts

With **only two subclasses** in the example and business rules requiring a root to always have **exactly one** subtype:

~~~sql
select p.id
from payments p
left join card_payments c
       on c.payment_id = p.id
left join bank_transfer_payments b
       on b.payment_id = p.id
where
    (case when c.payment_id is null then 0 else 1 end
   + case when b.payment_id is null then 0 else 1 end) <> 1;
~~~

This query finds roots with **0 or 2** subclass rows. If more subtypes are added, or the root is a concrete entity that can exist independently, adjust the condition to match the domain.

Checking the reverse direction before physical FKs exist:

~~~sql
select c.payment_id
from card_payments c
left join payments p on p.id = c.payment_id
where p.id is null;
~~~

When FKs are actively enforced, a child without a parent is blocked by the DB. For legacy data prior to applying constraints, this audit query remains useful.

### 11.2. Hibernate Is Not a Data Migration Tool

`hibernate.hbm2ddl.auto=update` is not guaranteed to split columns, backfill data, validate subtypes, or preserve all indexes/constraints when changing inheritance strategies. Use a versioned migration tool such as Flyway/Liquibase, and optionally use Hibernate schema validation as an additional verification layer. Schema validation **does not prove** all cross-table invariants or historical data are valid.

## 12. Common Pitfalls

| Symptom | Cause to Check | Remediation |
| --- | --- | --- |
| Hibernate reports missing column `payment_id` | `@PrimaryKeyJoinColumn` name differs from schema | Align DDL, mapping, naming strategy, and migrations |
| Wrong subtype loaded or load fails | Root missing child, has multiple children, or mismatched discriminator | Audit data and all SQL write paths |
| `ConstraintViolationException` on persist | Duplicate child PK, FK missing parent, or invalid specific values | Inspect constraint name, transaction, and data |
| `from Payment` query is slow | Many subclass joins, missing indexes/limits | Inspect SQL and execution plans, use projections where appropriate |
| Changing child field emits SQL updating root | `@Version` placed at root for optimistic locking | Check versioning; do not immediately assume redundant queries |
| Deleting parent via SQL fails | FKs from child or invoice hold the root | Design deletion/retention across all relationships |
| `@MappedSuperclass` cannot be queried | Superclass is not an entity | Use an `@Entity` root if polymorphic queries/associations are needed |
| Child class has its own `@Id` causing bad mapping | Confused shared PK with independent entity | Declare ID at root; child inherits it |
| Adding subclass causes query/DDL errors | Entity not registered or new table not migrated | Synchronize bootstrap, schema, and query code |

### 12.1. Observing Hibernate-Generated SQL

In development, setting the `org.hibernate.SQL` logger to `DEBUG` helps inspect statements; Hibernate 6 has `org.hibernate.orm.jdbc.bind` at `TRACE` to inspect JDBC parameters when truly needed. Exact logger config names depend on the logging framework. Do not enable bind tracing broadly when sensitive payment data is present.

When measuring JOINED cost, examine **actual SQL**, number of tables in the plan, rows read, latency, and statements per transaction. Do not judge performance solely from the number of annotations or Java subclasses.

## 13. Reasoning Exercises

**Exercise 1.** A `CardPayment` has ID 27. Which physical rows must exist in a two-level JOINED table schema? Why not generate a separate `cardId` using a separate generator?

**Exercise 2.** An ID appears in `payments` but does not appear in any child table, even though `Payment` is abstract. Does an FK from child to root automatically catch missing subtypes? How should data be reconciled?

**Exercise 3.** A screen lists millions of payments and displays only `id` and `amountMinor`. Should you query full entities or use a projection and check SQL? What makes join inheritance notable here?

**Exercise 4.** The same root ID is present in both the card table and the transfer table. Do PK/FK constraints on each child table prevent this situation? If not, where should integrity be enforced?

**Exercise 5.** When switching from `SINGLE_TABLE` to `JOINED`, can you simply edit annotations and run `ddl-auto=update` to move data? What migration steps are necessary?

Hints: (1) two rows with a unified ID; (2) no, a child→parent FK does not enforce child existence; (3) projections and plan measurement avoid unnecessary loading; (4) two independent child tables can share an ID without extra protection; (5) create tables, backfill, verify, manage traffic cutover, then clean up schema.

## 14. Documentation and Design Principles

- [Hibernate ORM 6.6 User Guide – entity inheritance](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#entity-inheritance): SINGLE_TABLE, JOINED, and TABLE_PER_CLASS strategies.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): contracts for `@Entity`, `@Inheritance`, `@PrimaryKeyJoinColumn`, `@DiscriminatorColumn`, `@MappedSuperclass`, and polymorphic queries.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): select the user guide, Javadoc, and migration guide matching your Hibernate version.

**Core Rule:** `JOINED` stores **one entity** across **multiple tables sharing the same primary key**. It fits when a domain has durable subtypes, requires polymorphism, and wants normalized specific attributes. In return, each write and polymorphic query may require more statements/joins. Designing shared PK/FK accurately, keeping transaction boundaries clear, and inspecting actual SQL and schemas will help you use `JOINED` deliberately.
