# Role of @GeneratedValue and the AUTO Strategy in JPA

When a Java application saves a new entity to a relational database, it needs to establish a **primary key** to distinguish each record. If every time a customer, order, or product is created the code had to come up with an `id` value manually, the application would easily run into duplicate key errors, complex concurrency handling, and reliance on manual numbering rules.

In **Jakarta Persistence (JPA)**, the **`@GeneratedValue`** annotation declares that an entity's primary key value will be supplied by an identifier generation mechanism. Among the strategies JPA provides, **`GenerationType.AUTO`** allows the **JPA provider to choose an appropriate key generation strategy** based on database capabilities, key type, and provider configuration.

Brief example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Product {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    private String name;

    protected Product() {
    }

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
```

Here, the developer creates a product via `new Product("Keyboard")` without manually assigning `id`. The JPA provider coordinates with the database or a value-generation mechanism to supply the identifier before or during persistence. However, **`AUTO` does not mean every database uses the same algorithm**, nor is it a promise that the ID is always present immediately upon calling the constructor.

## 1. What Is a Primary Key and Why Generate It Automatically?

In a relational database, a **primary key** is one or more columns that uniquely identify a row. For example, a `products` table:

| id | name |
| ---: | --- |
| 101 | Keyboard |
| 102 | Mouse |
| 103 | Monitor |

The `id` values must distinguish rows. At the JPA level, an entity also needs an identifier property, typically marked with `@Id`:

```java
@Id
private Long id;
```

Without automatic generation, application code may have to supply the key:

```java
Product product = new Product();
product.setId(101L); // Example of an application-assigned key.
entityManager.persist(product);
```

Manual assignment can make sense for keys originating from external systems or deliberate business rules, but it is unsuitable if multiple requests calculate `MAX(id) + 1`. Two transactions reading the same maximum value can pick the same key, causing one transaction to fail with a duplicate key error.

With `@GeneratedValue`, **the identifier generation mechanism is declared in the mapping**, while the application focuses on business data:

```java
Product product = new Product("Keyboard");
entityManager.persist(product);

// The ID will be allocated by the chosen key generation mechanism.
// Exactly when the ID can be read depends on the strategy/provider.
```

Responsibilities must be distinguished:

- **`@Id`**: tells JPA which property is the **entity's identifier**.
- **`@GeneratedValue`**: tells JPA that this identifier **is generated using a configured mechanism**.
- **Database `PRIMARY KEY` constraint**: guarantees valid and non-duplicate identifiers at the data layer, even if other applications write directly to the table.

`@GeneratedValue` does not replace `@Id` or the primary key constraint in the schema. It also **does not automatically generate a meaningful business key**, such as an invoice number displayed to customers.

## 2. What Does @GeneratedValue Declare?

The annotation lives in the package:

```java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
```

Common syntax:

```java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

`@GeneratedValue` has two main attributes to know:

| Attribute | Purpose | Example |
| --- | --- | --- |
| `strategy` | Selects the key generation strategy. | `GenerationType.AUTO`, `IDENTITY`, `SEQUENCE`, `TABLE`; modern Jakarta Persistence also has `UUID`. |
| `generator` | References a declared generator name when using a corresponding generator mechanism. | `@GeneratedValue(strategy = SEQUENCE, generator = "product_seq_gen")`. |

If **`strategy` is omitted**, the default value is `GenerationType.AUTO`. The two declarations below are equivalent at the strategy level:

```java
@Id
@GeneratedValue
private Long id;
```

```java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

Writing `AUTO` explicitly can help readers recognize the intent to let the provider choose; writing the shorter `@GeneratedValue` is also valid usage.

### 2.1. Which Identifiers Does @GeneratedValue Apply To?

Portable applications should use `@GeneratedValue` with a **single primary key** marked by `@Id` and a data type supported by the generation strategy, usually numeric types like `Long`/`Integer`. In modern Jakarta Persistence, the `UUID` strategy supports UUID identifiers per the specification version's rules.

Do not assume `@GeneratedValue` should be applied to:

- Non-primary-key fields, such as `orderNumber` or `createdAt`.
- Every component of an `@EmbeddedId` or `@IdClass` composite primary key while expecting every JPA provider to behave identically.
- Arbitrary data types unsupported by the provider or chosen strategy.

For composite keys, if the application needs part of the identifier generated, check provider support and mapping portability. In simpler models, using a single auto-generated primary key is usually easier to manage.

### 2.2. Why Use `Long` Instead of `long`?

In Java:

```java
private Long id;  // defaults to null when a new entity is created
private long id;  // defaults to 0 when a new entity is created
```

`Long` clearly represents the state "new entity, no key yet" using `null`. It is the standard type for auto-generated keys in JPA domain models and helps prevent the default value `0` from being mistaken for a valid identifier.

Even so, **`id == null` is not a complete entity-state check in all contexts**. A detached entity still has an ID; a newly assigned entity may not have been saved yet, and when it receives an ID depends on the generator mechanism. The `new`, `managed`, `detached`, and `removed` lifecycles must be understood separately from whether an `id` field currently holds a value.

## 3. What Does GenerationType.AUTO Actually Do?

`GenerationType.AUTO` is an **abstract directive**: asking the JPA provider to pick an appropriate identifier generation strategy. The provider may base this on:

1. **DBMS/dialect capabilities**, such as support for sequences, identity columns, or emulation mechanisms.
2. **The key's data type**, e.g., numeric types versus `UUID`.
3. **Provider version and internal rules**.
4. **Generator configurations**, naming strategies, persistence unit settings, and declared custom options.

Conceptual flow:

```text
@Entity Product
    |
    +-- @Id
    +-- @GeneratedValue(strategy = AUTO)
                      |
                      v
                JPA provider
              (e.g., Hibernate)
                      |
             Inspects database/dialect,
             ID type, and configuration
                      |
             +--------+---------+
             |        |         |
          SEQUENCE  IDENTITY   TABLE
             |        |         |
             +--------+---------+
                      |
                  Database
                      |
              ID for new entity

Some cases/versions also support generating UUIDs.
```

**`AUTO` is not an algorithm that "takes the last number plus one"**. Nor does it promise that the provider will favor a specific strategy on every DBMS.

For example, in deployment:

- On a DBMS with sequences, the provider might use a **sequence** to issue IDs.
- On a DBMS supporting identity/auto-increment columns, the provider might choose **identity** or another mechanism.
- If keys must be generated via an auxiliary table, the provider might use a **table-based generator**.
- For a UUID ID type with a supporting Jakarta Persistence/provider version, the auto strategy can choose an appropriate UUID generator.

These statements describe **possibilities**, not a fixed rule table for PostgreSQL, MySQL, Oracle, or any specific provider. The actual choice must be confirmed from configuration and generated SQL in the target deployment environment.

### 3.1. What Does AUTO Help With?

`AUTO` is useful when the application wants to express **key generation intent** without tying the mapping to a concrete mechanism yet:

```java
@Entity
@Table(name = "books")
public class Book {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    @Column(nullable = false)
    private String title;

    protected Book() {}

    public Book(String title) {
        this.title = title;
    }

    public Long getId() {
        return id;
    }

    public String getTitle() {
        return title;
    }
}
```

When running against a compatibly configured database and provider, the same mapping can be used without writing manual key-generation code.

The main benefit is **reducing direct coupling of entity code to one allocation algorithm**. However, switching DBMSs or upgrading the provider can still change the selected generator, sequence/auxiliary table names, reserved ID counts, or SQL execution timing. Thus, **AUTO does not guarantee database portability without schema/migration adjustments**.

### 3.2. AUTO Does Not Define the Exact Schema Automatically

Below are two different storage possibilities:

**Option A – using a sequence to supply `id` values:**

```sql
-- PostgreSQL, example illustrating a sequence:
CREATE SEQUENCE books_id_seq START WITH 1 INCREMENT BY 1;

CREATE TABLE books (
    id BIGINT PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);
```

The provider can fetch a sequence value and insert the record with `id` already populated:

```sql
SELECT nextval('books_id_seq');

INSERT INTO books (id, title) VALUES (?, ?);
```

**Option B – using an identity column:**

```sql
-- PostgreSQL, example of an alternative schema:
CREATE TABLE books (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    title VARCHAR(200) NOT NULL
);
```

Here the database supplies the ID when executing `INSERT`; the provider might send a statement similar to:

```sql
INSERT INTO books (title) VALUES (?);
```

Depending on the driver/provider, the ID can be retrieved via generated keys, `RETURNING`, or another appropriate mechanism.

These two schemas are **two illustrative options**, not schemas that `AUTO` promises to pick automatically in all situations. If the application manages tables via Flyway or Liquibase, the schema must match the strategy the provider actually uses. Do not create an identity column and assume the provider will not look for a sequence, or vice versa.

## 4. Comparing AUTO with Explicit Strategies

`GenerationType` offers the following key choices:

| Strategy | Core Mechanism | Typical Key Allocation Timing/Method | Considerations |
| --- | --- | --- | --- |
| **`AUTO`** | Provider chooses an appropriate mechanism. | Depends on the strategy actually selected. | Need to know what the provider/dialect/schema is using. |
| **`IDENTITY`** | Identity/auto-increment column generated by the database. | Usually requires executing `INSERT` to know the value. | Can restrict JDBC insert batching and delayed INSERTs depending on provider. |
| **`SEQUENCE`** | Uses a database sequence. | Can obtain ID before `INSERT`. | Requires matching sequence, allocation configuration, and schema alignment. |
| **`TABLE`** | Uses an auxiliary table to store key allocation state. | Can allocate ID before inserting the entity via operations on the generator table. | Adds extra queries/lock contention on the auxiliary table; requires proper config. |
| **`UUID`** | Generates a UUID identifier. | Can generate without waiting for a database identity column. | Introduced in Jakarta Persistence 3.1+; needs compatible key type, provider, and DB. |

This table explains the core principles. Optimizations such as pre-allocating blocks of IDs, caching, SQL syntax, and flush policies are provider-specific details.

### 4.1. IDENTITY

With:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

the database usually generates the ID at the moment a new row is inserted. Across many DBMSs, identity/auto-increment is a built-in feature.

Practical impact: if the provider must insert the row to learn the ID, deferring `INSERT` and grouping multiple inserts into a JDBC batch can be restricted. Still, do not claim "`persist()` always immediately runs `INSERT`" in every environment: handling can be affected by transactions and the provider. What is certain is that **the identity mechanism relies on the insert operation to obtain the value from the database**.

### 4.2. SEQUENCE

With `SEQUENCE`, the database maintains an independent sequence object to issue values. A value can be obtained prior to inserting the entity, enabling the provider to batch INSERTs when configuration supports it.

```java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.SequenceGenerator;

@Id
@SequenceGenerator(
    name = "book_seq_generator",
    sequenceName = "books_id_seq",
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "book_seq_generator"
)
private Long id;
```

This example uses a generator named `book_seq_generator` and an actual sequence named `books_id_seq`. If the sequence is created manually in PostgreSQL, you can use:

```sql
CREATE SEQUENCE books_id_seq START WITH 1 INCREMENT BY 1;
```

In the example, `allocationSize = 1` makes single-value allocation easy to observe. With larger block-allocation configurations, you must understand the provider's optimization mechanism and ensure generator parameters match the actual sequence/schema. Some providers validate compatibility between `allocationSize` and the sequence increment.

### 4.3. TABLE

The `TABLE` mechanism uses an auxiliary table to store key allocation state:

```java
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.TableGenerator;

@Id
@TableGenerator(
    name = "book_table_generator",
    table = "id_generators",
    pkColumnName = "entity_name",
    valueColumnName = "next_value",
    pkColumnValue = "books",
    allocationSize = 1
)
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "book_table_generator"
)
private Long id;
```

The provider uses the `id_generators` table and configured columns to hold allocation state. This mechanism works across many databases since it relies on an ordinary table, but it can incur extra I/O and lock contention when many transactions need IDs.

With `AUTO`, a provider *may* use a similar mechanism without the application explicitly declaring `@TableGenerator`. Table name, structure, and optimizations then depend on the provider.

### 4.4. UUID in Modern Jakarta Persistence

Jakarta Persistence 3.1 added the `GenerationType.UUID` strategy:

```java
import java.util.UUID;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class ApiResource {
    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    protected ApiResource() {}
}
```

`UUID` is not a sequential incrementing number; it is useful when identifiers should depend less on a centralized counter. Direct support for `UUID` via the `GenerationType` enum **depends on the Jakarta Persistence version**; older JPA projects using `javax.persistence` will not have this option or must use provider-specific features.

Do not assume all `String`/`UUID` fields with `AUTO` are generated the same way across all versions. If UUID is an important design decision, declare the strategy explicitly and verify the provider in use.

## 5. Key Generation Lifecycle: From `new` to `managed`

When creating a Java entity via its constructor, the entity is in the **new/transient** state:

```java
Book book = new Book("JPA Fundamentals");

System.out.println(book.getId()); // null if using an unassigned Long
```

A typical workflow:

```text
new Book("JPA Fundamentals")
          |
          | initial ID is usually null
          v
entityManager.persist(book)
          |
          | entity transitions to managed
          | provider prepares/issues ID per strategy
          |
          +--> SEQUENCE/TABLE: can fetch value before INSERT
          |
          +--> IDENTITY: usually requires INSERT to get key
          |
          +--> UUID: can generate value in app/provider
          |
          v
flush / commit per transaction
          |
          v
database has new row with primary key
```

It is important to distinguish:

- **Constructor:** does not automatically request an ID from JPA just by writing `new Book(...)`.
- **`persist()`:** requests entering a new entity into the persistence context, generating the identifier per the mapping.
- **`flush()`:** synchronizes pending changes to the database; SQL may have already executed earlier depending on the strategy.
- **`commit()`:** confirms the transaction succeeded; not merely "creating the ID number".
- **`close()`:** closes an application-managed `EntityManager`; not a key generation step.

### 5.1. Java SE Example with EntityManager

Suppose persistence unit `shopPU` is configured for `RESOURCE_LOCAL` transactions and the `Book` entity:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import jakarta.persistence.Persistence;

public class SaveBookExample {
    public static void main(String[] args) {
        EntityManagerFactory factory =
                Persistence.createEntityManagerFactory("shopPU");

        try {
            saveBook(factory);
        } finally {
            factory.close();
        }
    }

    static void saveBook(EntityManagerFactory factory) {
        EntityManager em = factory.createEntityManager();

        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();

                Book book = new Book("JPA Fundamentals");
                em.persist(book);

                tx.commit();

                // After a successful commit, the provider must have used
                // the issued ID to identify the newly saved row.
                System.out.println("Saved book id: " + book.getId());
            } catch (RuntimeException ex) {
                if (tx.isActive()) {
                    tx.rollback();
                }
                throw ex;
            }
        } finally {
            em.close();
        }
    }
}
```

The example uses `EntityTransaction` because the persistence unit is assumed to be `RESOURCE_LOCAL`. In Jakarta EE applications using JTA or Spring using `@Transactional`, transactions are managed by the container/framework so begin/commit/rollback are structured differently.

The method prints the ID **after a successful commit** to show clear results. Do not build application logic on vague assumptions that every strategy creates the ID right after `new` or at the exact same moment before SQL runs.

### 5.2. What If You Need the ID Before Executing a Dependent Operation?

Suppose a business workflow creates an order and then line items referencing that order. When using **mapped JPA associations**, you should generally establish links via entity references rather than guessing key numbers:

```java
PurchaseOrder order = new PurchaseOrder();

OrderLine line = new OrderLine();
line.setOrder(order); // Link objects; do not guess order.id.

entityManager.persist(order);
entityManager.persist(line);
```

The example assumes related mappings are configured and an appropriate transaction is active. The JPA provider can order SQL according to foreign key dependencies, though exact behavior depends on mapping, cascade, generator, and provider.

If you genuinely need the primary key value to pass to an external system **before commit**, keep in mind: the transaction could later roll back, so the record is not guaranteed to exist durably. An already-issued ID **does not mean the data has committed**. To synchronize with external systems, consider an outbox or post-commit events or an appropriate consistency mechanism.

## 6. Does AUTO Produce Contiguous, Time-Ordered, Strictly Unique IDs?

**Never rely on that assumption.** Generating primary keys and generating business sequence numbers are two different goals.

### 6.1. Gaps Between IDs Are Normal

Suppose the generator issues values:

```text
ID allocations: 100, 101, 102, 103, 104, 105
Commit:         yes  yes  err  yes  err  yes
Stored in table: 100, 101,      103,      105
```

"Missing" numbers can result from rollbacks, insert errors, pre-allocated ID batches, sequence caches, or multiple application instances. Database sequences typically do not revert an issued value just because a transaction rolls back.

Therefore:

- **IDs are not necessarily consecutive**.
- **A larger ID does not guarantee a record committed later**.
- **An ID does not represent order creation or approval time**.
- **Do not use IDs to count rows** or issue document numbers that legally disallow gaps.

If chronological ordering is needed, use an appropriate creation timestamp field, paying attention to concurrency and timestamp precision. If invoice numbers must be sequential due to legal/business rules, design a **dedicated business numbering mechanism** with corresponding transaction rules and error handling.

### 6.2. Who Guarantees Uniqueness?

A properly configured generator must produce suitable IDs for the mapping. However, the ultimate guarantee in the relational model remains the **`PRIMARY KEY`/`UNIQUE` constraint** in the database.

If multiple applications, scripts, or services write to the table, they must use compatible key sources. An in-memory counter variable local to each service is insufficient to guarantee system-wide uniqueness. With `AUTO`, it is especially important to know whether the provider fetches IDs from a sequence, identity, or auxiliary table so other writers can be configured properly.

## 7. Issues When Switching Databases or Upgrading the JPA Provider

One advantage of `AUTO` is simple mapping. In exchange, the concrete choice can vary by environment.

| Change | Potential Issue | What to Review |
| --- | --- | --- |
| Switching from database A to database B | Identity/sequence mechanisms differ. | Schema, migrations, key types, and provider-generated SQL. |
| Upgrading the ORM provider | Default sequence names or allocation behavior may change. | Generator config and compatible migrations. |
| Disabling automatic schema generation | Provider expects a sequence or generator table that the DB lacks. | Create required objects in migrations. |
| Running multiple application instances | Multiple workers allocate IDs concurrently. | Synchronized allocation source and database constraints. |
| Existing data already has IDs | Sequence/generator table starts lower than existing IDs. | Align generator state after import/migration. |
| Changing ID type from numeric to UUID | Queries, foreign keys, indexes, and APIs may change. | Schema, DTOs, data contracts, and provider. |

### 7.1. Why Might a "sequence does not exist" Error Appear?

If the provider selects a sequence mechanism while the schema lacks the sequence it expects, key generation can fail before inserting the entity. The sequence name may be chosen by the provider's defaults or from a configured generator.

For instance, on PostgreSQL, inspect the schema and create the matching sequence in migrations. Do not guess the name solely from `@GeneratedValue(strategy = AUTO)`; inspect the provider's actual mapping.

Similarly, if the provider chooses a table generator while the auxiliary table does not yet exist or lacks required rows, ID allocation can fail.

### 7.2. What If a Sequence Issues an ID Colliding with Old Records?

For example, the table already contains `id = 1000`, but a newly recreated sequence starts from 1. When generating an ID colliding with an existing key, the insert is rejected by the primary key constraint.

You must **synchronize the generator's state with existing data** during migration or data recovery. How sequences or identities are updated depends on the DBMS; avoid manually adjusting numbers while concurrent transactions are writing without a safe lock or write-pause plan.

### 7.3. When Should You Switch from AUTO to an Explicit Strategy?

If the application needs to:

- Precisely control sequence or generator table names.
- Ensure mappings match migration-managed schemas.
- Optimize ID allocation and insert batching for the target database.
- Prevent unexpected key-allocation changes during provider upgrades.
- Choose UUIDs per the system's identifier contract.

then explicitly declare `SEQUENCE`, `IDENTITY`, or `UUID` (if supported), along with the corresponding generator.

This does not mean `AUTO` is always bad. **`AUTO` fits when flexibility outweighs fine-grained control**, whereas explicit strategies fit when concrete technical requirements apply.

## 8. AUTO and @SequenceGenerator: Can They Be Combined?

`@GeneratedValue` has a `generator` attribute to reference a named generator. A clear, dependable, and portable example when wanting to use a database sequence is:

```java
@SequenceGenerator(
    name = "order_sequence_generator",
    sequenceName = "order_id_seq",
    allocationSize = 1
)
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "order_sequence_generator"
)
private Long id;
```

This configuration **explicitly specifies `SEQUENCE`**, fitting when the database is known and you want explicit sequence management.

Some providers may support declaring a generator name alongside `AUTO` or interpret generator metadata according to custom rules. However, if your goal is **forcing a specific sequence**, use `GenerationType.SEQUENCE` and `@SequenceGenerator` to avoid relying on how the provider selects mechanisms under `AUTO`.

In multi-module or multi-entity systems, give generators clear names, avoid unintentional name collisions, and ensure DDL migrations match Java configuration.

## 9. GeneratedValue Does Not Replace Relationship and Foreign Key Design

Suppose an application has `Customer` and `PurchaseOrder` entities:

```java
@Entity
public class Customer {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    protected Customer() {}
}
```

```java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.AUTO)
    private Long id;

    @ManyToOne(optional = false)
    @JoinColumn(name = "customer_id", nullable = false)
    private Customer customer;

    protected PurchaseOrder() {}
}
```

Both entities have their own primary keys. `PurchaseOrder.customer` is a **foreign key association**; its value must point to a valid customer. The fact that an order has an auto-generated ID does not automatically create the customer or ensure the customer is already persisted.

When saving related entities, understand:

- Which objects are new, managed, or detached.
- Whether the association specifies `cascade = PERSIST`.
- The order and timing of provider-generated SQL.
- Database foreign key constraints.
- The transaction enclosing operations that must be atomic.

If two entities participate in one transaction, the provider can generate IDs via their respective generators and handle insert statements, but relationship/cascade mappings must still be declared appropriately.

## 10. Common Mistakes with @GeneratedValue and AUTO

### 10.1. Omitting @Id and Keeping Only @GeneratedValue

```java
// Not a valid primary key mapping:
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
```

`@GeneratedValue` must accompany an identifier property recognized by JPA via `@Id`. Without an identifier, the entity mapping may be invalid and the provider will report an error at startup.

### 10.2. Manually Assigning `id` While Still Using a Generator

```java
Book book = new Book("Clean Code");
// book.setId(999L); // Do not arbitrarily self-assign an ID when using GeneratedValue.
entityManager.persist(book);
```

A mapping with `@GeneratedValue` declares that the ID is issued by a generator. Manually assigning an ID can lead to unexpected behavior: being treated as an existing entity, having the value overwritten, being rejected, or raising errors depending on the API/provider. If business rules require application-assigned keys, design an explicit **assigned ID** strategy instead of mixing the two models.

### 10.3. Treating AUTO as Auto-Increment

```java
@GeneratedValue(strategy = GenerationType.AUTO)
```

does not mean the database column definitely uses `AUTO_INCREMENT` or `IDENTITY`. The provider might pick a sequence or another mechanism. If identity is strictly required, declare `GenerationType.IDENTITY` and verify DB support.

### 10.4. Assuming the ID Exists Immediately After `new`

```java
Book book = new Book("JPA Fundamentals");
Long id = book.getId(); // Usually null, because it is not yet persisted.
```

A plain Java constructor does not interact with the persistence context, so it has no reason to invoke a generator. The ID is issued according to the JPA lifecycle and strategy when the entity is persisted.

### 10.5. Relying on an ID Before Commit to Confirm Save Success

An entity can receive an ID from a sequence before `INSERT`, or during `INSERT`, yet the transaction can still roll back afterward. You cannot conclude "has an ID" means "row exists durably".

### 10.6. Mismatched Sequence and `allocationSize` Configuration

If the provider pre-allocates a batch of IDs while configuration and the actual sequence do not align, the application can fail at startup, issue unexpected IDs, or suffer performance impacts. Manage mappings and migrations together and verify key generator parameters.

### 10.7. Using Auto-Generated Keys as Business Sequence Numbers

IDs can have gaps and allocation order can differ from commit order. Displayed invoice numbers or contract numbers with legal policies need a separate mechanism rather than deriving from `@GeneratedValue(AUTO)`.

### 10.8. Failing to Protect the Primary Key in the Database

Even if a mapping has a generator, the table still needs a `PRIMARY KEY`. A generator is only a value source; the constraint lets the database enforce uniqueness across multiple writers and write paths.

## 11. When to Choose AUTO in Practice?

Consider based on requirements:

| Situation | Direction of Choice |
| --- | --- |
| Learning JPA basics, simple CRUD models, using a compatibly configured provider and schema. | `@GeneratedValue` or `@GeneratedValue(strategy = AUTO)` is an appropriate starting point. |
| Using a DBMS with sequences, needing a specific sequence name and wanting ID allocation control. | Explicit `SEQUENCE` with `@SequenceGenerator`. |
| Using a DB-generated identity column and wanting to keep that exact strategy. | `IDENTITY`, considering batch insert impact. |
| Database lacks suitable sequences, needing table-based numbering. | `TABLE` when technically justified and contention is manageable. |
| Wanting UUID IDs for distributed systems or APIs. | `UUID` if supported by Jakarta Persistence/provider; confirm format and schema. |
| Multiple providers or frequent DB switching. | `AUTO` reduces coupling in mappings, though schema/migration compatibility must still be tested. |
| Systems with fixed schemas, high optimization requirements, and strict migration workflows. | Usually choose an explicit strategy and control DDL and generator parameters. |

Decisions should rest on **database capabilities, key types, transactions, insert volume, migration tools, and system evolution requirements**. For learning projects, `AUTO` clarifies JPA's role; for long-running production systems, you need to know what the provider actually does.

## 12. Self-Check Questions

**1. How does `@Id` differ from `@GeneratedValue`?**

`@Id` identifies the entity's primary key property; `@GeneratedValue` declares how the primary key receives its value. In the database, a `PRIMARY KEY` constraint is still required to guarantee uniqueness.

**2. If you write `@GeneratedValue` without declaring `strategy`, which strategy is used?**

The default is `GenerationType.AUTO`.

**3. Does AUTO always select IDENTITY on MySQL and SEQUENCE on PostgreSQL?**

This cannot be stated as a universal rule of the specification. Actual selection depends on the provider, version, key type, dialect, and configuration. Check the SQL and configuration in your specific project.

**4. After calling `new Book(...)`, why is `id` usually `null`?**

Because the object is not yet managed by JPA and has not gone through the key generation mechanism. `Long` defaults to `null` when unassigned.

**5. Does having an ID mean the transaction has committed?**

No. A sequence or other mechanism can issue an ID prior to commit. A transaction can roll back, so an issued ID does not guarantee the record exists durably.

**6. When is `@SequenceGenerator` used?**

When you need to explicitly configure a generator backed by a database sequence, including sequence name and allocation attributes. If you want to enforce sequence usage, pair it with `GenerationType.SEQUENCE`.

**7. Does AUTO guarantee gapless IDs?**

No. Rollbacks, sequence caching, pre-allocating multiple IDs, and concurrent operations can create gaps. IDs should not be used as business sequence numbers requiring continuity.

**8. Should `@GeneratedValue` be used for composite primary keys?**

You should not assume portability for that mechanism. `@GeneratedValue` is common and clearly standardized for single primary keys; composite keys require dedicated identifier strategies compatible with the provider/specification.

**9. If using Flyway or Liquibase, does AUTO fix the schema automatically?**

No. `AUTO` only asks the provider to select a key generation approach. The schema, sequence, identity column, or generator table must be created/updated to match that provider and strategy.

## 13. Core Takeaways

`@GeneratedValue` enables JPA to supply **auto-generated primary keys** for entities, reducing manual ID assignment and helping manage identifiers consistently with the database. `@Id` designates the primary key field; `@GeneratedValue` specifies the strategy to populate that field.

`GenerationType.AUTO` is **an option letting the provider decide the key generation strategy**, rather than a concrete numbering algorithm. It offers mapping convenience, yet actual execution still depends on **the provider, dialect, key type, schema, and transactions**.

When designing systems, remember four points: **auto-generated IDs do not replace a primary key constraint; an issued ID does not prove the transaction committed; IDs are not guaranteed to be contiguous; and AUTO must align with the actual schema**. Understanding these boundaries helps you choose keys and generation strategies well-suited to your JPA application.
