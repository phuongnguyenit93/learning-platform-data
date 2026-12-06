# Mapping a Single Entity to Multiple Tables with Secondary Tables in Hibernate

A business entity does not necessarily have to be stored in a single relational table. For example, a customer account management application may store identifier, email, and status in `customer_account`, while storing display name, phone number, and address in `customer_profile`. In Java, all of them remain attributes of **a single `CustomerAccount` object**, sharing one identifier, one managed/detached lifecycle, and tracked together by Hibernate for changes.

In Jakarta Persistence (JPA) and Hibernate, this mapping is expressed with **`@SecondaryTable`** (one secondary table) or **`@SecondaryTables`** (multiple secondary tables). Hibernate uses this metadata to determine which attributes reside in the primary table, which reside in secondary tables, how rows join by primary key, and how to generate SQL for reads, inserts, updates, and deletes.

This technique is **vertical partitioning at the entity mapping level**: splitting column groups across multiple tables that share the same identity. This lesson explains the syntax, primary-key/foreign-key model, how Hibernate executes SQL, and design choices that affect correctness, performance, and maintainability.

> **Scope:** Examples use `jakarta.persistence` and Hibernate ORM 6.x. Standard JPA mapping rules are broadly similar across other Hibernate versions, though how Hibernate loads secondary tables, generates SQL statements, handles missing secondary rows, and Hibernate extension annotations can vary by version. Illustrative SQL uses PostgreSQL; DDL syntax must be adjusted if using Oracle, MySQL, or another DBMS.

## 1. Why Can One Entity Span Multiple Tables?

Suppose the account screen frequently displays email and status, whereas detailed profile information is only used in certain workflows. Data can be organized as follows:

~~~text
customer_account                         customer_profile
+-------------------------+              +---------------------------+
| id            PK        |<-------------| account_id      PK, FK   |
| email         UNIQUE    |   1 : 0..1   | display_name              |
| status                  |              | phone_number              |
| version                 |              | address_line              |
+-------------------------+              +---------------------------+

Java:
CustomerAccount {
    id, email, status, version,
    displayName, phoneNumber, addressLine
}
~~~

The key principle of this relationship is **shared identity**:

- `customer_account.id` is the primary key of the primary table.
- `customer_profile.account_id` is both the primary key of the secondary table and a foreign key referencing `customer_account.id`.
- One row in the primary table corresponds to **at most one** row in the secondary table; the model can enforce **exactly one** secondary row or allow the secondary row to be absent, depending on invariants and configuration.
- In the application, Hibernate represents both rows as belonging to the same `CustomerAccount` object without creating an independent `CustomerProfile` entity.

In this model, `@SecondaryTable` fits when column groups share the **same lifecycle and business identity**. A secondary table is not the default way to model every one-to-one relationship; if the two concepts have separate business semantics or lifecycles, a `@OneToOne` mapping is usually more appropriate.

### Practical Motivations

Common reasons:

1. **Legacy schema compatibility:** one logical object's data was split across multiple tables; the application wants to work through a unified entity.
2. **Separating infrequently accessed columns:** extended profiles, large columns, or supplementary details do not need to sit alongside core columns in the schema.
3. **Schema governance:** attribute groups have different access policies, evolutionary histories, or constraints while still belonging to one business entity.
4. **Database-level vertical partitioning:** reducing row width on the primary table or aligning with an existing physical layout.

Do not assume splitting tables always makes queries faster. Loading an entity often still requires a JOIN or an additional query to fetch secondary-table data. Actual efficiency depends on queries, row counts, indexes, column types, and how Hibernate loads the entity.

## 2. How Does `@SecondaryTable` Differ from `@OneToOne` and Inheritance?

Three techniques can span multiple tables while expressing different meanings:

| Technique | Java model | Database model | When to use |
|---|---|---|---|
| `@SecondaryTable` | **One entity** with fields spread across multiple tables | Tables share the entity's primary key/identity | Columns belong to the same entity and share the same lifecycle. |
| `@OneToOne` | **Two entities** linked together | Can use shared PK or unique FK | Two objects have separate identities/lifecycles; need separate navigation, cascade, or repositories. |
| `@Inheritance(strategy = JOINED)` | Multiple entity classes in an inheritance hierarchy | Parent and child tables per entity type hierarchy | Distinguishing subtypes with specialized attributes. |

For instance, if `CustomerProfile` must be created, locked/unlocked, deleted, or authorized independently of `CustomerAccount`, `@OneToOne` may express the domain better. If `CustomerAccount` always encompasses `displayName` and `addressLine` and storage was merely split in the database, `@SecondaryTable` keeps the object model simpler.

`@MappedSuperclass` and `@Embeddable` also do not mean secondary tables:

- `@MappedSuperclass` lets subclasses inherit mappings; the superclass itself is not an entity and does not create its own table under joined inheritance.
- `@Embeddable` groups attributes into a value object; by default its columns live in the owning entity's table unless overrides redirect columns to a secondary table.
- `@ElementCollection` models a collection of value objects in a separate collection table; it is not "a secondary table holding scalar columns of the same entity."

## 3. Standard Schema: Secondary Table Primary Key Is Also Foreign Key

Using PostgreSQL, you can create the tables and sequence serving one entity:

~~~sql
CREATE SEQUENCE customer_account_seq
    START WITH 1 INCREMENT BY 1;

CREATE TABLE customer_account (
    id       BIGINT       PRIMARY KEY,
    email    VARCHAR(200) NOT NULL UNIQUE,
    status   VARCHAR(20)  NOT NULL,
    version  BIGINT       NOT NULL
);

CREATE TABLE customer_profile (
    account_id    BIGINT       PRIMARY KEY,
    display_name  VARCHAR(120),
    phone_number  VARCHAR(30),
    address_line  VARCHAR(300),
    CONSTRAINT fk_customer_profile_account
        FOREIGN KEY (account_id)
        REFERENCES customer_account(id)
);
~~~

Here `customer_profile.account_id` is not an independently generated ID. It **receives the exact same value** as `customer_account.id`. Because `account_id` is the primary key of the secondary table, there cannot be two different profiles for the same account.

Sample data:

~~~sql
INSERT INTO customer_account(id, email, status, version)
VALUES (1001, 'lan@example.com', 'ACTIVE', 0);

INSERT INTO customer_profile(
    account_id, display_name, phone_number, address_line
) VALUES (
    1001, 'Lan', '0900000000', 'District 1'
);
~~~

Both rows belong to account ID `1001`; in Java they are loaded into the same `CustomerAccount`.

### Why Should the Secondary Table Key Be Both PK and FK?

If the secondary table only has an `account_id` column without a unique or primary key constraint, the database could hold multiple rows for one account. Hibernate in a secondary-table mapping expects secondary-table attributes to resolve to **one row for that entity**; multi-row data violates that assumption and can cause joins/loading to return wrong results or fail abnormally.

The foreign key ensures secondary rows cannot reference a nonexistent account. The primary key or unique constraint ensures each account has at most one secondary row. Although the ORM can generate schemas in test environments, production should manage keys, indexes, and constraints through explicit migrations rather than relying solely on annotations.

## 4. Mapping Entities with `@SecondaryTable` and `@Column(table = ...)`

Here is a complete Jakarta Persistence example of column mapping:

~~~java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;
import jakarta.persistence.PrimaryKeyJoinColumn;
import jakarta.persistence.SecondaryTable;
import jakarta.persistence.SequenceGenerator;
import jakarta.persistence.Table;
import jakarta.persistence.Version;

@Entity
@Table(name = "customer_account")
@SecondaryTable(
    name = "customer_profile",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id",          // PK in secondary table
        referencedColumnName = "id"   // PK in primary table
    )
)
public class CustomerAccount {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "customer_account_gen"
    )
    @SequenceGenerator(
        name = "customer_account_gen",
        sequenceName = "customer_account_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(name = "email", nullable = false, length = 200)
    private String email;                 // customer_account.email

    @Column(name = "status", nullable = false, length = 20)
    private String status;                // customer_account.status

    @Version
    @Column(name = "version", nullable = false)
    private long version;                 // customer_account.version

    @Column(
        name = "display_name",
        table = "customer_profile",
        length = 120
    )
    private String displayName;           // customer_profile.display_name

    @Column(
        name = "phone_number",
        table = "customer_profile",
        length = 30
    )
    private String phoneNumber;           // customer_profile.phone_number

    @Column(
        name = "address_line",
        table = "customer_profile",
        length = 300
    )
    private String addressLine;           // customer_profile.address_line

    protected CustomerAccount() {}        // JPA constructor

    public CustomerAccount(String email) {
        this.email = email;
        this.status = "ACTIVE";
    }

    public Long getId() { return id; }
    public String getEmail() { return email; }
    public String getDisplayName() { return displayName; }

    public void updateProfile(
            String displayName, String phoneNumber, String addressLine) {
        this.displayName = displayName;
        this.phoneNumber = phoneNumber;
        this.addressLine = addressLine;
    }

    public void changeStatus(String status) {
        this.status = status;
    }
}
~~~

Each annotation serves a distinct role:

| Annotation | Meaning |
|---|---|
| `@Table(name = "customer_account")` | Specifies the **primary** table of the entity. |
| `@SecondaryTable(name = "customer_profile")` | Declares a **secondary** table holding additional columns of the same entity. |
| `@PrimaryKeyJoinColumn` inside `pkJoinColumns` | Specifies which PK column in the secondary table joins to the primary table. |
| `@Column(table = "customer_profile")` | Specifies that a field's column resides in the declared secondary table. |
| `@Column` without `table` | Maps to the primary table by default. |
| `@Id` / `@GeneratedValue` | Identifies **one entity**; the secondary table reuses the same ID and has no separate generator. |
| `@Version` | Provides entity-scoped optimistic locking to prevent lost updates across concurrent transactions. |

**Core rule:** `@SecondaryTable` only declares the **table**, whereas `@Column(table = "...")` assigns **attributes** to that table. Forgetting `table` on `displayName` causes Hibernate to treat it as column `display_name` on the primary table per default mapping rules, generating SQL or schema inconsistent with the design.

The value in `@Column(table = "...")` must match the **secondary table name in the annotation**, not the Java field name or foreign-key column name. If tables reside in different schemas, `schema`/`catalog` on `@SecondaryTable` should be declared explicitly according to the database and active naming strategy.

### Default Behavior When `pkJoinColumns` Is Omitted

For single-column PKs with matching names, JPA can infer the joining primary key column. However, when column names differ or legacy schemas have custom conventions, declaring `pkJoinColumns` explicitly makes the link clear to readers and avoids confusion. For composite keys, every key component must be declared.

## 5. How Does Hibernate Generate and Read SQL?

With `CustomerAccount`, application code does not need to know about `customer_profile`:

~~~java
CustomerAccount account = entityManager.find(CustomerAccount.class, 1001L);

System.out.println(account.getEmail());
System.out.println(account.getDisplayName());
~~~

Conceptually, Hibernate combines both tables by key:

~~~sql
SELECT
    a.id,
    a.email,
    a.status,
    a.version,
    p.display_name,
    p.phone_number,
    p.address_line
FROM customer_account a
LEFT JOIN customer_profile p ON p.account_id = a.id
WHERE a.id = ?;
~~~

This is **illustrative SQL** for readability, not a guarantee that Hibernate emits this exact statement verbatim. Depending on mapping, configuration, optionality, bytecode enhancement, fetch plans, and version, Hibernate may choose another join type or issue additional queries to load secondary-table columns. Mappings designed with the invariant "secondary row always exists" may use a different join form than optional secondary tables.

After loading data, the Java object still has **one ID**:

~~~text
customer_account.id = 1001
customer_profile.account_id = 1001
          |
          v
CustomerAccount{id=1001, email=..., displayName=...}
~~~

Hibernate does not return a separate `CustomerProfile` due to `@SecondaryTable`; all secondary-table fields are assembled into `CustomerAccount`'s state.

### HQL/JPQL Still Uses Entity Fields

~~~java
List<CustomerAccount> accounts = entityManager.createQuery(
    """
    select a
    from CustomerAccount a
    where a.displayName like :prefix
    order by a.email
    """,
    CustomerAccount.class
).setParameter("prefix", "L%")
 .getResultList();
~~~

There is no `join a.profile` in JPQL because the entity has no `profile` association. Hibernate inspects the mapping of `displayName` to know the predicate involves the secondary table, then emits appropriate SQL.

A projection query can also select fields spanning multiple tables:

~~~java
List<Object[]> results = entityManager.createQuery(
    "select a.email, a.displayName from CustomerAccount a",
    Object[].class
).getResultList();
~~~

Selecting fewer columns is useful when the UI only needs email and display name, avoiding loading a wide entity unnecessarily.

## 6. Inserting an Entity: One `persist()`, Multiple `INSERT`s

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();

CustomerAccount account = new CustomerAccount("new@example.com");
account.updateProfile("Mai", "0912345678", "Hanoi");
entityManager.persist(account);

tx.commit();
~~~

An execution with `GenerationType.SEQUENCE` may consist of:

~~~sql
-- Hibernate fetches ID first if sequence/optimizer requires it:
SELECT nextval('customer_account_seq');

-- When synchronizing changes:
INSERT INTO customer_account (email, status, version, id)
VALUES (?, ?, ?, ?);

INSERT INTO customer_profile (
    display_name, phone_number, address_line, account_id
) VALUES (?, ?, ?, ?);

-- Transaction manager then confirms commit.
~~~

Example bind values:

~~~text
customer_account: ('new@example.com', 'ACTIVE', 0, 1002)
customer_profile: ('Mai', '0912345678', 'Hanoi', 1002)
~~~

Both `INSERT`s use the same identifier. In a schema with an FK from the secondary table to the primary table, Hibernate must coordinate writes so constraints are not violated; exact SQL ordering remains governed by the provider's flush/mutation mechanics. If inserting into the secondary table fails, the transaction must roll back completely so no partial data remains in the primary table.

**Do not equate `persist()` with a single `INSERT` statement.** In Java you invoke one operation for one entity, yet the mapping requires Hibernate to manage two tables. An entity spanning three tables can emit three inserts; adding associations and callbacks can trigger additional SQL.

### Flush and Commit Are Two Distinct Boundaries

~~~java
entityManager.persist(account); // registers new state
entityManager.flush();          // can send both INSERTs to DB
// transaction can still roll back here
tx.commit();                    // commits transaction
~~~

If an error occurs after `flush()` and the transaction rolls back cleanly, both inserts are undone. A secondary table does not open an independent transaction; it is part of the same ORM unit of work.

## 7. Updating Fields in the Primary or Secondary Table

Hibernate relies on managed entity state and dirty checking to determine which changes need synchronization:

~~~java
tx.begin();
CustomerAccount account =
    entityManager.find(CustomerAccount.class, accountId);

account.updateProfile("Mai Nguyen", "0987654321", "Da Nang");
tx.commit();
~~~

With the mapping above, SQL updating the secondary table may look like:

~~~sql
UPDATE customer_profile
SET display_name = ?,
    phone_number = ?,
    address_line = ?
WHERE account_id = ?;
~~~

If `status` is modified, SQL updating the primary table may be emitted:

~~~sql
UPDATE customer_account
SET status = ?, version = ?
WHERE id = ? AND version = ?;
~~~

**These are semantic SQL examples**, not a guarantee that Hibernate always emits the exact number of statements or only dirty columns. Actual SQL also depends on `@DynamicUpdate`, optimistic locking, generated values, per-table mappings, and how Hibernate handles updates across secondary tables.

### How Does `@Version` Help When an Entity Spans Multiple Tables?

An account whose data lives across two tables still needs **a single entity-level concurrency control mechanism**. When `@Version` is placed on a primary-table attribute as shown, Hibernate can use the entity's version to detect concurrent modifications by other transactions. A change in the secondary table can trigger incrementing/checking the version and executing SQL on the primary table depending on mapping, so never assume modifying a single secondary-table field will *always* emit only `UPDATE customer_profile`.

Under concurrent updates, optimistic locking via version prevents silent lost updates per provider semantics. All writes across the involved tables should occur within an explicit **transaction**; never split one business operation into two commits merely because it touches two tables.

### `@DynamicUpdate` and Column Selection

~~~java
@org.hibernate.annotations.DynamicUpdate
@Entity
@Table(name = "customer_account")
@SecondaryTable(name = "customer_profile", pkJoinColumns =
    @PrimaryKeyJoinColumn(name = "account_id", referencedColumnName = "id"))
class CustomerAccountDynamic {
    // Fields and getters similar to the example above.
}
~~~

`@DynamicUpdate` is a Hibernate-specific annotation that generates update SQL containing only detected modified columns. It can be helpful when an entity has many columns and updates typically touch only a few. Conversely, varying dirty column sets change SQL statement shapes, which can reduce statement caching and JDBC batching efficiency. Do not enable this annotation blindly on every secondary-table entity: inspect SQL and measure against real workloads.

## 8. Deleting an Entity and Two-Table Delete Order

~~~java
tx.begin();
CustomerAccount account =
    entityManager.find(CustomerAccount.class, accountId);
entityManager.remove(account);
tx.commit();
~~~

With a foreign key from the secondary table to the primary table and no `ON DELETE CASCADE`, the database normally requires deleting the secondary row first:

~~~sql
DELETE FROM customer_profile WHERE account_id = ?;
DELETE FROM customer_account WHERE id = ? AND version = ?;
~~~

Some systems configure database-level cascade deletes or specialized mutation mechanics. Regardless of the exact SQL emitted, **rows across the mapped tables belong to the same entity**, and deleting the entity must preserve referential constraints within the transaction.

If a `DELETE` fails because another table holds a foreign key referencing the account, do not attempt to commit remaining changes as if nothing happened. Roll back the transaction, close the failed persistence context/session, and address the schema or business cause.

### From Java Code, There Is No `remove(profile)`

Because `@SecondaryTable` has no separate `CustomerProfile` entity, you cannot call `entityManager.remove(profile)` independently. If the secondary table needs independent operations, its own lifecycle, or references from other entities, modeling it with `@OneToOne` or a separate entity is often the right choice.

## 9. Mandatory vs. Optional Secondary Table Rows

This is one of the most important design decisions when using `@SecondaryTable`. There are two data models:

**Model A — Every account always has a profile row.**

~~~text
customer_account (id=1001)   <-->   customer_profile (account_id=1001)
customer_account (id=1002)   <-->   customer_profile (account_id=1002)
~~~

The application maintains the invariant that every account has a row in the secondary table. Columns inside profile may be nullable, yet the row itself exists. This makes updates and deletes cleaner. Note that **the FK from secondary to primary only guarantees "every profile has an account,"** not "every account must have a profile." If that invariant is mandatory, protect it in creation flows, migrations, tests, and (where supported) supplementary DB controls.

**Model B — Profile is genuinely optional.**

~~~text
customer_account (id=1001)   <-->   customer_profile (account_id=1001)
customer_account (id=1002)   <-->   [no profile row yet]
~~~

This model appears when users can create an account first and fill in their profile later. On reads, queries must tolerate missing secondary rows (typically via outer joins or equivalent loading); on updates, the ORM needs to know when it must **insert a secondary row** rather than updating a nonexistent one.

### Do Not Confuse `nullable` with "Optional Secondary Table"

~~~java
@Column(name = "phone_number", table = "customer_profile", nullable = true)
private String phoneNumber;
~~~

`nullable = true` describes whether column `phone_number` can hold SQL `NULL`. It **does not define** whether the `customer_profile` row can be absent or whether Hibernate must insert that row when another field is populated later.

Hibernate has version-specific extensions for optional secondary tables. In Hibernate 6.x releases supporting `org.hibernate.annotations.SecondaryRow`, optional secondary-row intent can be specified like this:

~~~java
@Entity
@Table(name = "customer_account")
@SecondaryTable(
    name = "customer_profile",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id", referencedColumnName = "id"
    )
)
@org.hibernate.annotations.SecondaryRow(
    table = "customer_profile",
    optional = true
)
class OptionalCustomerAccount {
    @Id
    Long id;

    @Column(name = "display_name", table = "customer_profile")
    String displayName;
}
~~~

This is a **Hibernate extension, not standard JPA**. Consult the API of the exact Hibernate version in use; different versions and mapping styles have specific insert/update and fetch rules for optional secondary rows. How the application handles absent rows, inserts new ones upon field edits, and treats `NULL` values must be verified against the real schema.

**A helpful design rule:** if the profile row has a clearly independent lifecycle (can be created later, deleted separately, has its own business states) and the application handles rich optionality rules, `@OneToOne(optional = true)` with a `CustomerProfile` entity often expresses the domain more transparently. Secondary tables fit best when secondary rows are managed as **storage slices of the same entity**.

## 10. More Than One Secondary Table with `@SecondaryTables`

Suppose an account also has a `customer_preferences` table storing timezone, language, and UI format. The database may include:

~~~sql
CREATE TABLE customer_preferences (
    account_id   BIGINT PRIMARY KEY,
    language_tag VARCHAR(20),
    timezone     VARCHAR(80),
    CONSTRAINT fk_preferences_account
        FOREIGN KEY (account_id)
        REFERENCES customer_account(id)
);
~~~

An entity can map all three tables simultaneously:

~~~java
import jakarta.persistence.*;

@Entity
@Table(name = "customer_account")
@SecondaryTables({
    @SecondaryTable(
        name = "customer_profile",
        pkJoinColumns = @PrimaryKeyJoinColumn(
            name = "account_id",
            referencedColumnName = "id"
        )
    ),
    @SecondaryTable(
        name = "customer_preferences",
        pkJoinColumns = @PrimaryKeyJoinColumn(
            name = "account_id",
            referencedColumnName = "id"
        )
    )
})
public class CustomerAccountWithPreferences {
    @Id
    private Long id;

    @Column(name = "email", table = "customer_account")
    private String email;

    @Column(name = "display_name", table = "customer_profile")
    private String displayName;

    @Column(name = "language_tag", table = "customer_preferences")
    private String languageTag;

    @Column(name = "timezone", table = "customer_preferences")
    private String timezone;
}
~~~

In this code, `@SecondaryTables` is simply a container holding multiple `@SecondaryTable` annotations; each field specifies its target table. Constructors, getters, and generators can be added as needed by the application. If using the full schema from earlier, note the required `status` and `version` columns on the primary table: this snippet **only illustrates multi-table mapping**, not a full drop-in replacement for `CustomerAccount` with all constraints.

When an entity spans three tables, inserts, updates, and deletes can touch all three. SQL complexity, JDBC round trips, and missing-row edge cases grow with each secondary table, so weigh design benefits carefully before adding too many `@SecondaryTable` declarations.

## 11. Composite Primary Keys: Every Key Column Must Join Properly

If an entity is identified by the pair `(tenant_id, account_no)`, the secondary table must reuse the **entire** key pair:

~~~sql
CREATE TABLE tenant_account (
    tenant_id  BIGINT NOT NULL,
    account_no BIGINT NOT NULL,
    email      VARCHAR(200) NOT NULL,
    PRIMARY KEY (tenant_id, account_no)
);

CREATE TABLE tenant_account_profile (
    tenant_id    BIGINT NOT NULL,
    account_no   BIGINT NOT NULL,
    display_name VARCHAR(120),
    PRIMARY KEY (tenant_id, account_no),
    FOREIGN KEY (tenant_id, account_no)
        REFERENCES tenant_account(tenant_id, account_no)
);
~~~

In Java, `@EmbeddedId` models the composite identifier; the secondary table must reference both columns:

~~~java
import jakarta.persistence.*;
import java.io.Serializable;
import java.util.Objects;

@Embeddable
public class TenantAccountId implements Serializable {
    @Column(name = "tenant_id")
    private Long tenantId;

    @Column(name = "account_no")
    private Long accountNo;

    protected TenantAccountId() {}

    public TenantAccountId(Long tenantId, Long accountNo) {
        this.tenantId = tenantId;
        this.accountNo = accountNo;
    }

    @Override
    public boolean equals(Object other) {
        if (this == other) return true;
        if (!(other instanceof TenantAccountId that)) return false;
        return Objects.equals(tenantId, that.tenantId)
            && Objects.equals(accountNo, that.accountNo);
    }

    @Override
    public int hashCode() {
        return Objects.hash(tenantId, accountNo);
    }
}

@Entity
@Table(name = "tenant_account")
@SecondaryTable(
    name = "tenant_account_profile",
    pkJoinColumns = {
        @PrimaryKeyJoinColumn(
            name = "tenant_id",
            referencedColumnName = "tenant_id"
        ),
        @PrimaryKeyJoinColumn(
            name = "account_no",
            referencedColumnName = "account_no"
        )
    }
)
public class TenantAccount {
    @EmbeddedId
    private TenantAccountId id;

    @Column(name = "email")
    private String email;

    @Column(name = "display_name", table = "tenant_account_profile")
    private String displayName;

    protected TenantAccount() {}

    // constructors, getters, domain methods ...
}
~~~

With composite keys, an easy mistake is declaring only one join column or mixing up referenced column names. That can cause SQL joins to match multiple rows or fail to find the right row. `equals()` and `hashCode()` on the ID class are also essential for JPA/Hibernate and Java collections to track identity correctly; never treat them as optional boilerplate.

## 12. Embeddables Holding Attributes Located in a Secondary Table

In a domain model, profile attributes can be grouped into a value object instead of three loose fields:

~~~java
@Embeddable
public class ContactInfo {
    private String phoneNumber;
    private String addressLine;

    protected ContactInfo() {}

    public ContactInfo(String phoneNumber, String addressLine) {
        this.phoneNumber = phoneNumber;
        this.addressLine = addressLine;
    }
}
~~~

To direct fields inside `@Embedded` to the secondary table, use `@AttributeOverrides` with `@Column(table = ...)`:

~~~java
@Entity
@Table(name = "customer_account")
@SecondaryTable(
    name = "customer_profile",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id", referencedColumnName = "id"
    )
)
public class CustomerAccountWithContact {
    @Id
    private Long id;

    @Column(name = "email")
    private String email;

    @Embedded
    @AttributeOverrides({
        @AttributeOverride(
            name = "phoneNumber",
            column = @Column(
                name = "phone_number",
                table = "customer_profile",
                length = 30
            )
        ),
        @AttributeOverride(
            name = "addressLine",
            column = @Column(
                name = "address_line",
                table = "customer_profile",
                length = 300
            )
        )
    })
    private ContactInfo contactInfo;

    protected CustomerAccountWithContact() {}
}
~~~

`ContactInfo` here **is not an independent entity**; it has no `@Id` or repository of its own. Hibernate maps each field of the value object to `customer_profile` columns, while the row identity remains `CustomerAccountWithContact.id`.

Note: if the database requires a secondary row even when all `ContactInfo` fields are null, optional-row insertion behavior must be designed and tested. Creating or leaving a Java `ContactInfo` null does not by itself dictate whether a row exists in the schema.

## 13. Schema, Catalog, and Constraints on Secondary Tables

`@SecondaryTable` can explicitly specify a schema:

~~~java
@Entity
@Table(name = "customer_account", schema = "core")
@SecondaryTable(
    name = "customer_profile",
    schema = "detail",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id", referencedColumnName = "id"
    ),
    foreignKey = @ForeignKey(name = "fk_customer_profile_account")
)
public class CustomerAccountAcrossSchemas {
    @Id
    private Long id;

    @Column(name = "email")
    private String email;

    @Column(name = "display_name", table = "customer_profile")
    private String displayName;
}
~~~

This illustrates cross-schema mapping; whether foreign keys can span schemas, access privileges, and identifier quoting depend on the DBMS. In production, migration tools like Flyway/Liquibase typically create database objects; annotations serve as mapping descriptions and optional schema-generation metadata, never replacing real DDL control.

### Unique Constraints and Indexes

`@SecondaryTable` provides schema metadata attributes such as `uniqueConstraints` and `indexes` in supported JPA versions:

~~~java
@SecondaryTable(
    name = "customer_profile",
    pkJoinColumns = @PrimaryKeyJoinColumn(
        name = "account_id", referencedColumnName = "id"
    ),
    indexes = {
        @Index(name = "ix_customer_profile_display_name",
               columnList = "display_name")
    }
)
~~~

An index on `display_name` can speed up queries that actually filter or sort by that column, though benefit depends on selectivity and DB query plans. Because `account_id` is already the primary key, databases normally index it automatically; avoid adding redundant indexes.

Foreign keys linking secondary tables to the primary table should be managed properly at the **database level**. Do not confuse `@ForeignKey` with JPA runtime cascading: `@ForeignKey` primarily describes the DDL constraint; it does not turn a secondary table into an entity with independent cascade behavior.

## 14. Impact on Read and Write Performance

### 14.1. On Reads: May Require Multi-Table Joins

When a query returns entities and secondary-table attributes are loaded together, SQL may JOIN the profile table. Splitting tables sometimes keeps the primary table narrower, yet can also increase:

- PK/FK join overhead;
- data read volume if the fetch plan selects columns across multiple tables;
- SQL statements/round trips if secondary tables are fetched via supplementary selects;
- execution plan complexity when combined with other associations.

Hibernate does not guarantee that "secondary-table fields are always lazy." For basic fields, `@Basic(fetch = FetchType.LAZY)` is a hint, and true laziness may require **bytecode enhancement** or provider/version-specific support. Even if code never reads the field, the entity-loading SQL may already select that column.

~~~java
@Basic(fetch = FetchType.LAZY)
@Column(name = "address_line", table = "customer_profile")
private String addressLine;
~~~

The annotation above expresses a **lazy-loading intent**, which is not sufficient to claim every Hibernate setup omits that column from the initial `SELECT`. To reliably reduce data fetched for an endpoint needing only emails, use a projection:

~~~java
List<String> emails = entityManager.createQuery(
    "select a.email from CustomerAccount a",
    String.class
).getResultList();
~~~

When measuring performance, inspect SQL logs, execution plans, payload sizes, cache statistics, and round trips together.

### 14.2. On Writes: One Entity Can Touch Multiple Tables

Persisting an entity spanning two tables requires at least one write per row created; `remove()` must handle every row belonging to the entity. On updates, dirty checking and mappings determine which tables are written, though optimistic locking may emit additional SQL against the primary table.

Do not expect JDBC batching to combine all inserts into a single statement automatically, because different tables have different SQL shapes. `hibernate.jdbc.batch_size` and `hibernate.order_inserts` can help under heavy write loads, yet splitting data across tables also creates more distinct SQL shapes to execute.

### 14.3. On Caching: The Entity Remains a Single Unit

The first-level cache manages **entity identity**, not two separate entities for two tables. When second-level caching is enabled for the entity, how Hibernate stores and invalidates state depends on cache/provider configuration; do not treat a secondary table as an independent cacheable aggregate that can be refreshed separately like a `@OneToOne` entity. Bulk SQL or external tools directly modifying the secondary table can leave entity state/cache stale unless the application uses an appropriate synchronization strategy.

## 15. Constraints, Nulls, and Data Integrity Checks

### Which Column Does `@Column(nullable = false)` Apply To?

~~~java
@Column(
    name = "display_name",
    table = "customer_profile",
    nullable = false
)
private String displayName;
~~~

This declaration states that `customer_profile.display_name` must not be null when the secondary row exists and the schema is properly enforced. It **does not by itself guarantee** that every row in `customer_account` has a corresponding row in `customer_profile`. Those are two distinct invariants:

1. A profile row cannot have a null display name.
2. Every account must have a profile row.

Enforce both if business rules require them. Avoid storing missing rows and relying on Java default values to mask schema inconsistencies.

### When Data Is Modified via Native SQL

Suppose an external batch job runs:

~~~sql
DELETE FROM customer_profile WHERE account_id = 1001;
~~~

If Hibernate holds `CustomerAccount(1001)` managed with an old snapshot, Java fields will not automatically reflect the deleted row. In a new transaction/session, entity loading behavior depends on optional secondary-row mapping. Hibernate does not automatically know what external SQL did; coordinate cache invalidation, transaction isolation, and refresh/reloads where needed.

### When Inserting via Migration Scripts

~~~sql
INSERT INTO customer_account(id, email, status, version)
VALUES (2001, 'migration@example.com', 'ACTIVE', 0);
-- Forgot to INSERT customer_profile for account 2001.
~~~

If the mapping assumes profile rows are mandatory, loading the entity may behave unexpectedly or updates may find no matching row. Therefore, migration scripts must backfill or clearly define optional rows while preserving PK/FK integrity. A correct Java mapping cannot fix source data that already violates structural rules.

## 16. Transactions, Flush, and Cross-Table Errors

An entity spanning multiple tables must be managed inside an appropriate transaction. Example:

~~~java
EntityTransaction tx = entityManager.getTransaction();
tx.begin();
try {
    CustomerAccount account =
        new CustomerAccount("atomic@example.com");
    account.updateProfile("Atomic", "0123456789", "Hue");
    entityManager.persist(account);

    entityManager.flush();
    // If no errors occur, INSERTs may already have run inside the transaction.
    tx.commit();
} catch (RuntimeException failure) {
    if (tx.isActive()) {
        try {
            tx.rollback();
        } catch (RuntimeException rollbackFailure) {
            failure.addSuppressed(rollbackFailure);
        }
    }
    throw failure;
}
~~~

The example above uses an application-managed `EntityManager` with `RESOURCE_LOCAL`. In Spring/JTA, the transaction manager owns commit/rollback; never call `getTransaction()` on a container-managed transaction-scoped `EntityManager`.

Key points to understand:

- If the primary-table insert succeeds while the secondary-table insert violates a constraint, **rolling back** the transaction (on a normally transactional DB) reverts the primary-table change as well.
- If `flush()` succeeds yet subsequent code throws an exception and rolls back, no data is committed.
- If a failure occurs right at `commit()`, do not assume with certainty whether the database committed or not when the client receives no response; use verification/idempotency strategies for sensitive operations.
- After a JDBC/Hibernate exception during flush, do not continue writing with the broken persistence context; roll back and close the session/context according to application ownership.

### Optimistic Locking Does Not Replace Transactions

`@Version` detects concurrent updates at the entity level, yet it does not turn statements across two tables into an atomic transaction if the application intentionally splits them into two commits. Atomicity comes from transactions and the database, whereas versions detect update conflicts.

## 17. Avoiding Common Mapping Pitfalls

### 17.1. Declaring `@SecondaryTable` While Forgetting `@Column(table = ...)`

~~~java
@SecondaryTable(name = "customer_profile")
@Entity
class WrongAccount {
    @Id Long id;

    @Column(name = "display_name") // missing table="customer_profile"
    String displayName;
}
~~~

Hibernate defaults `display_name` to the primary table. If the real schema lacks that column there, queries can fail with "column not found"; if uncontrolled schema generation is enabled, it may create the column in the wrong table.

### 17.2. Using a Secondary Key Different from the Primary Key

~~~text
customer_account.id = 25
customer_profile.profile_id = 999 (independent ID)
customer_profile.account_id = 25
~~~

If the profile table has its own independent identity, consider a separate entity with `@OneToOne`. With `@SecondaryTable`, the secondary row must use a join key representing the same entity identity. A profile schema with an independent `profile_id` and `account_id` merely as an FK usually does not fit shared-PK secondary-table semantics directly.

### 17.3. Assuming a Secondary Table Equals a Lazy Association

`@SecondaryTable` does not make Hibernate create a `CustomerProfile` property that loads lazily on its own. Secondary columns remain part of a single entity's mapping. If you want an independent fetch strategy for profile data, `@OneToOne` expresses that requirement much more clearly.

### 17.4. Using `@OneToMany` When Wanting Scalar Fields

A secondary table on an entity represents a 1:1 relationship by identity. `@OneToMany` models multiple child rows; using it merely to store phone/display name in another table complicates the object model and lifecycle unnecessarily.

### 17.5. Relying on JPA Schema Generation for Production Migrations

Annotations only tell Hibernate how to map; production schemas must be managed explicitly. When rolling out changes, plan DDL, backfills, indexes, permissions, and migration rollbacks. Never let `hbm2ddl.auto=update` silently "patch" a live production schema without review.

### 17.6. Using the Same Column Name in Two Tables Without Specifying `table`

~~~text
customer_account.status
customer_profile.status
~~~

If an entity has two fields both mapping to columns named `status` across different tables, `@Column(table = ...)` distinguishes them. Any mismatch between table attributes and metadata can cause mis-mapping or boot-time validation errors.

### 17.7. Thinking Secondary-Table Updates Are Independent and Need No Version

For a `CustomerAccount` object, fields in both primary and secondary tables form the state of **one managed entity**. Reading/modifying them under concurrent transactions must be protected by appropriate isolation and optimistic/pessimistic locking. Do not check versions on only one part while ignoring concurrent conflicts on the rest.

## 18. Migrating from One Table to Multiple Tables Without Data Loss

A realistic scenario starts with `customer_account` holding every column:

~~~sql
-- Legacy schema (illustrative):
customer_account(
  id, email, status, version,
  display_name, phone_number, address_line
)
~~~

To extract the profile group, migrations should proceed through controlled steps:

1. **Create the secondary table** with `account_id` as PK + FK to the primary table. Choose matching data types and nullability.
2. **Backfill** data from old columns to the secondary table via SQL migration and verify row counts and values.
3. **Verify integrity:** no missing mandatory profiles, no duplicate IDs, valid FKs, and no lost nulls or truncated long strings.
4. **Update application mappings** to move fields to `@Column(table = "customer_profile")`. For zero-downtime systems, use dual-write, versioned deployments, or an appropriate synchronization window.
5. **Monitor SQL and errors** post-deployment; test creating, updating, and deleting entities across both tables.
6. **Drop old columns** only after confirming applications and batch jobs no longer depend on them, with a rollback plan ready.

Illustrative PostgreSQL backfill:

~~~sql
INSERT INTO customer_profile (
    account_id, display_name, phone_number, address_line
)
SELECT id, display_name, phone_number, address_line
FROM customer_account;
~~~

This is a one-time migration template on a legacy schema assuming the new secondary table has no rows yet. If re-runnability is required, write an idempotent migration per DBMS (such as `ON CONFLICT` in PostgreSQL with explicit update rules); never execute blind inserts in production with existing data.

### What Is the Hardest Part of Splitting Schemas in a Live System?

The risk usually lies in **the overlap window where two application versions run concurrently**: old code continues writing to `display_name` in the primary table while new code reads from `customer_profile`. Without a transition strategy, data can diverge even though each version's mapping is individually valid. Coordinate write paths, backfills, and when read cutover occurs.

## 19. Verifying Mappings Through Experiments

To observe how Hibernate handles an entity spanning multiple tables, enable SQL logging in a learning environment:

~~~properties
# Spring Boot + Hibernate 6 example:
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
~~~

Logger names and configuration syntax can vary by version and framework. Bind value logs may contain personal data, so enable them only under appropriate security policies.

### Experiment A — Persist Creates Two Rows

~~~java
tx.begin();
CustomerAccount a = new CustomerAccount("test-a@example.com");
a.updateProfile("Test A", "0123", "HCM");
entityManager.persist(a);
tx.commit();
~~~

Verify with SQL:

~~~sql
SELECT a.id, a.email, p.display_name, p.phone_number
FROM customer_account a
JOIN customer_profile p ON p.account_id = a.id
WHERE a.email = 'test-a@example.com';
~~~

Expected result: one ID appears in both primary and secondary tables, and Hibernate returns a single `CustomerAccount`.

### Experiment B — Modifying Only Secondary-Table Fields

~~~java
tx.begin();
CustomerAccount a =
    entityManager.find(CustomerAccount.class, accountId);
a.updateProfile("Test A Updated", "0456", "HCM");
tx.commit();
~~~

Inspect SQL logs to see which tables Hibernate updates. When `@Version` is present, note that an update on the primary table may participate to increment/check version even when only secondary-table fields were modified.

### Experiment C — Modifying Only Primary-Table Fields

~~~java
tx.begin();
CustomerAccount a =
    entityManager.find(CustomerAccount.class, accountId);
a.changeStatus("SUSPENDED");
tx.commit();
~~~

Check the status in `customer_account` and confirm the profile stays linked under the same ID.

### Experiment D — Deleting an Entity

~~~java
tx.begin();
CustomerAccount a =
    entityManager.find(CustomerAccount.class, accountId);
entityManager.remove(a);
tx.commit();
~~~

Verify neither table retains the corresponding row and no FK violation occurs. Observe the actual `DELETE` order.

### Experiment E — Rollback

~~~java
tx.begin();
CustomerAccount a = new CustomerAccount("rollback@example.com");
a.updateProfile("Rollback", "000", "HCM");
entityManager.persist(a);
entityManager.flush();
tx.rollback();
~~~

After rollback, open a new transaction and query the DB; no committed row exists in either table, provided both tables participate in the same normal DB transaction. An ID allocated from a sequence prior to rollback may leave a gap in the sequence; that is distinct from the atomicity of the two `INSERT`s.

### Experiment F — Missing Secondary Row

In a test environment, insert a primary row without a profile row, then:

1. Load the entity and inspect SQL and secondary field values.
2. Modify `displayName` and flush.
3. Observe whether the ORM emits `INSERT` or `UPDATE` on the secondary table, and whether affected-row-count errors occur.
4. Repeat with the optional-row configuration supported by your Hibernate version.

This exercise clarifies the difference between nullable columns and **a genuinely nonexistent secondary row**; that is not a detail to guess from annotation names.

## 20. Deciding Whether to Use `@SecondaryTable`

Before choosing this mapping, ask yourself:

| Question | If the answer is "yes" |
|---|---|
| Do the secondary-table columns always belong to the exact same business identity? | `@SecondaryTable` is a good candidate. |
| Do secondary rows share the exact create, update, and delete lifecycle of the primary entity? | A single-entity model is usually simpler. |
| Does the secondary table need its own ID, repository, independent states, or dedicated service? | Consider `@OneToOne` instead of `@SecondaryTable`. |
| Can there be multiple secondary rows for one primary row? | That is no longer a shared-PK secondary table; see `@OneToMany`/`@ElementCollection`. |
| Do you mainly want fewer columns fetched from the primary table? | Consider projections/fetch plans too; secondary tables do not automatically promise fewer read queries. |
| Is the secondary table optional with many missing-row cases? | Verify optional-row support for your Hibernate version or model as a separate entity. |
| Does a legacy schema force one entity across multiple tables? | `@SecondaryTable` can keep the Java domain model unified. |

### Mental Checklist for Reading a Mapping

When encountering an entity with `@SecondaryTable`, trace in order:

1. `@Table` names **which primary table** holds the ID.
2. `@SecondaryTable` names **which secondary tables** participate in the entity.
3. `pkJoinColumns` specifies **how the secondary table's key** references the primary key.
4. `@Column(table = ...)` specifies **which table** stores each field.
5. `@Version`, nullability, optional rows, database cascades, and transactions define **safe update rules**.
6. SQL logs and execution plans reveal the **actual cost** of loading and mutating the entity.

An entity mapped across multiple tables remains **a single entity in the persistence context**. Hibernate translates object changes into multiple SQL statements across the involved tables, while PK/FK design and transactions ensure those rows consistently represent the same business record. Understanding these boundaries makes `@SecondaryTable` a practical tool for integrating complex relational schemas without fragmenting the object model.
