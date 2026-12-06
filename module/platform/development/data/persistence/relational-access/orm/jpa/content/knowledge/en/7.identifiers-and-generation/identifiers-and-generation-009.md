# Verifying Key Generation Strategy Support Across DBMSs and JPA Providers

## 1. The Problem to Solve

In applications using **Jakarta Persistence (JPA)**, many entities have auto-generated primary keys. Developers can write **@GeneratedValue** on the **@Id** field, yet successful ID generation depends on many factors: JPA version, ORM provider (*provider*), SQL dialect, database management system (*DBMS*) capabilities, table and sequence structures, connection account privileges, and deployment configuration.

For example, the exact same entity configured with **GenerationType.SEQUENCE** may work directly with sequences on PostgreSQL, yet fail or require an emulation mechanism on a DBMS without standalone sequences. Conversely, **GenerationType.IDENTITY** may suit MySQL well while affecting how Hibernate batches INSERT statements. Using **GenerationType.AUTO** may run on both yet select different generation mechanisms.

Therefore, "verifying generation strategy support" is not merely checking whether the DB has a corresponding SQL keyword. You must confirm the entire execution chain:

~~~text
Java entity + @GeneratedValue
           |
           v
Jakarta Persistence version
           |
           v
JPA provider and version (Hibernate, EclipseLink, ...)
           |
           v
Dialect / generator mechanism selected by the provider
           |
           v
JDBC driver + application account privileges
           |
           v
DBMS + version + actual DDL/schema
           |
           v
INSERT succeeds, ID is unique, readable back, and stable under concurrency
~~~

**Lesson goal:** understand JPA's standard strategies, know how DBMSs and providers differ, establish a verification workflow in a real environment, and select the right configuration for your application.

## 2. @Id and @GeneratedValue: Two Separate Responsibilities

**@Id** designates the property acting as the entity identifier. **@GeneratedValue** requests an identifier generation mechanism for that entity:

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.GeneratedValue;
import jakarta.persistence.GenerationType;
import jakarta.persistence.Id;

@Entity
public class Product {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    private String name;

    protected Product() {}

    public Product(String name) {
        this.name = name;
    }

    public Long getId() {
        return id;
    }
}
~~~

Key foundational points:

- **@Id is not synonymous with auto-generating keys.** An entity with only @Id typically requires the application to assign the ID via a designed mechanism.
- **@GeneratedValue does not create a PRIMARY KEY constraint in an existing database.** Actual constraints and columns must still be declared in the schema; automatic DDL generation, if enabled, is a separate provider/schema-generation step.
- **Auto-generated keys do not guarantee gapless consecutive values.** Rollbacks, INSERT failures, block ID allocation, and multiple application nodes can all create gaps between IDs.
- **IDs are technical identifiers, not inherently business sequence numbers.** If invoices require contiguous numbers by regulation, design business numbering separately from assumptions that IDs increment without gaps.
- **Never use a newly initialized key value to infer the entity has committed.** A provider may allocate the ID before INSERT; the transaction can still roll back.

JPA defines **GenerationType**, while the provider handles translating the strategy into SQL and schema objects. Thus, "supported by the API spec" and "runs on a provider + DB combination" must be verified separately.

## 3. Key Generation Strategies to Recognize

| Strategy | Concept | Main Dependencies |
|---|---|---|
| **AUTO** | Provider automatically chooses a suitable generation mechanism per configuration | Provider, dialect, version, ID type |
| **IDENTITY** | DB issues ID upon INSERT into an auto-generating column | Identity/auto-increment support, INSERT rights, generated-key retrieval |
| **SEQUENCE** | Provider obtains values from a sequence before or during writes | Native sequences or provider emulation; generator configuration |
| **TABLE** | Uses a dedicated table storing ID allocation state | Transactions/locking and performance of the allocation table |
| **UUID** | Generates UUID identifiers under modern JPA strategies | JPA/provider version, Java type, JDBC, and UUID column storage type |

In JPA versions prior to **Jakarta Persistence 3.1**, the standard enum did not yet have **GenerationType.UUID**. For JPA 2.x projects using the **javax.persistence** namespace or older Jakarta Persistence projects, check your provider's specific UUID features instead of copying annotations from newer projects.

### 3.1. AUTO

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

This instructs the provider to pick a strategy. Writing **@GeneratedValue** without `strategy` also selects AUTO by default. AUTO decouples the application somewhat from a specific DBMS, yet **does not promise identical SQL or key-allocation mechanics** across providers/DBMSs or after version upgrades. When migrating databases, verify whether the provider picked sequence, table, or another mechanism and whether the required schema objects exist.

### 3.2. IDENTITY

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

IDENTITY relies on a column whose value is issued by the DB upon INSERT. Feature names vary across DBMSs: **GENERATED ... AS IDENTITY**, **AUTO_INCREMENT**, **IDENTITY**, or equivalent mechanisms. The provider usually must execute INSERT to obtain the DB-created key, so SQL timing and JDBC batching behavior can differ from SEQUENCE.

### 3.3. SEQUENCE

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_id_generator"
)
@SequenceGenerator(
    name = "product_id_generator",
    sequenceName = "product_id_seq",
    allocationSize = 1
)
private Long id;
~~~

SEQUENCE references a number-issuing object in the DB or a provider-supported mechanism. **name** in @SequenceGenerator is the generator name in JPA metadata; **sequenceName** is the sequence object name in the DB. The two values do not have to match. If the DB lacks native sequences, the provider may reject the strategy or fall back to an emulation mechanism; never assume SQL will always emit **NEXTVAL**.

### 3.4. TABLE

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.TABLE,
    generator = "invoice_id_generator"
)
@TableGenerator(
    name = "invoice_id_generator",
    table = "id_allocation",
    pkColumnName = "generator_name",
    valueColumnName = "generator_value",
    pkColumnValue = "invoice",
    allocationSize = 1
)
private Long id;
~~~

TABLE stores key allocation metadata in **an ordinary table** and uses proper synchronization to keep two transactions from receiving duplicate IDs. This works across many relational DBs, yet adds queries against the allocation table, introduces contention under concurrent transactions, and still requires checking whether the provider supports corresponding locking or atomic update syntax.

### 3.5. UUID

~~~java
import java.util.UUID;

@Id
@GeneratedValue(strategy = GenerationType.UUID)
private UUID id;
~~~

UUID is a helpful option when identifiers must be generated without relying on a centralized numeric sequence. In Jakarta Persistence 3.1 and later, the UUID strategy is part of the standard API; **UUID** or **String** key types may be supported per specification rules. However, **how UUIDs are stored in SQL** can be a native UUID type, character type, or binary type depending on database and provider. Thus, "generating a UUID" and "reading/writing the UUID column with the right type" must be verified separately.

## 4. "DB Support" Must Be Understood at Multiple Levels

Many deployment failures stem from equating a single SQL capability with full JPA support.

**Level 1 — Primitive DBMS capabilities.** Does the DB have native sequences? Does it have identity or auto-increment columns? Does it have a UUID type? What is the DDL to create those objects?

**Level 2 — Provider/dialect capabilities.** Do Hibernate or EclipseLink accurately detect the DB/version? Does the dialect know how to create or read sequences or retrieve generated keys? Is there a table-based allocator or sequence emulator?

**Level 3 — Runtime configuration and privileges.** Does the DataSource point to the right schema? Does the application account have rights to query sequences, access the allocation table, INSERT, or fetch generated keys? Is the right JDBC driver used?

**Level 4 — Schema compatibility.** Does the ID column have the right type, identity, default, PK, sequence, numeric limits, and alignment with the declared generator? Is another system concurrently issuing IDs via a different mechanism?

**Level 5 — Runtime behavior.** Under repeated persists, concurrency, rollbacks, application restarts, multi-node deployments, and batch inserts, are keys generated uniquely, within bounds, without state errors or severe bottlenecks?

For instance, a database supporting **CREATE SEQUENCE** is not enough to conclude GenerationType.SEQUENCE works. The provider must also use valid NEXT VALUE syntax, the mapping must reference the right sequence name, and the account must have read privileges on that sequence.

## 5. Reference Matrix by DBMS

The matrix below describes **native DBMS features** across reference version lines, **not a JPA compatibility guarantee**. Which mechanism a provider actually uses must be confirmed at runtime.

| DBMS / Reference Version | Native Identity or Auto-Increment | Native Sequence | TABLE Generator | JPA UUID |
|---|---|---|---|---|
| **PostgreSQL 12+** | Yes, identity columns; also legacy serial DDL style | Yes | Can use ID allocation table | Has native UUID type; verify provider |
| **MySQL 8.x** | Yes, AUTO_INCREMENT | No standalone sequence via standard SQL syntax like PostgreSQL | Can use ID allocation table | Can generate in Java; UUID storage type depends on mapping |
| **MariaDB 10.3+** | Yes, AUTO_INCREMENT | Has sequences in supporting versions | Can use ID allocation table | Can generate in Java; storage depends on version/mapping |
| **Oracle Database 12c+** | Has identity columns | Yes | Can use ID allocation table | Can generate in Java; storage depends on DB/provider version |
| **SQL Server 2012+** | Has IDENTITY | Has CREATE SEQUENCE | Can use ID allocation table | Has uniqueidentifier; verify UUID mapping |
| **H2 2.x** | Has identity columns | Yes | Can use ID allocation table | Check provider config and DB mode |
| **SQLite** | Has ROWID/INTEGER PRIMARY KEY mechanics, not identical to above DB DDL | No equivalent native sequence | Table can be designed, needs compatible dialect/provider | Often stored as text/blob via appropriate mapping |

For every **"Yes"** cell, distinguish further: the DB has the feature, yet can your configured provider version leverage it? Examples:

- **PostgreSQL** has native sequences; IDENTITY is also commonly supported by providers with matching schemas. If an application used legacy generator tables, changing strategies requires checking existing data.
- **MySQL** naturally uses AUTO_INCREMENT for IDENTITY. If configured with SEQUENCE, some providers fall back to table-based emulation, while others reject it or require a different generator. Never assume MySQL creates a native sequence automatically.
- **MariaDB** supports sequences in corresponding versions, yet the provider must detect the right MariaDB dialect and version; misconfiguring MySQL dialect can alter generator selection.
- **Oracle** has long-standing sequences and identity columns starting in 12c. Older Oracle systems may use sequences with triggers or custom mappings; do not infer IDENTITY blindly from modern configs.
- **SQL Server** supports IDENTITY and CREATE SEQUENCE in modern versions, though sequence-reading syntax and generated-key retrieval differ from PostgreSQL/Oracle.
- **H2** is great for quick examples, yet a passing test on H2 does not prove the mapping runs on production MySQL, PostgreSQL, or Oracle.
- **SQLite** heavily depends on provider, dialect, and rowid mapping; verify separately if running JPA. Never treat it as having native sequences merely because an internal sqlite_sequence table exists for AUTOINCREMENT.

**TABLE** can in principle be implemented using SQL tables across almost any DBMS, yet "can" says nothing about locking, isolation, provider generator support, or performance. **UUID** can be generated inside the JVM, yet column types, JDBC binding, collation, and indexing still depend on the DBMS.

## 6. Matrix by JPA Provider and Version

JPA is an API specification; the provider implements ID allocation. In the Java ecosystem, two common providers are **Hibernate ORM** and **EclipseLink**.

| Question | Hibernate ORM | EclipseLink |
|---|---|---|
| Choosing generator for AUTO | Based on metadata, ID type, dialect, and Hibernate version | Based on metadata and EclipseLink sequencing mechanisms |
| Translating IDENTITY | Depends on Hibernate Dialect identity capabilities and JDBC | Depends on EclipseLink platform/database adapter |
| Translating SEQUENCE | Uses native sequences or fallback mechanisms per generator and dialect | Uses EclipseLink's own sequencing and platform integration |
| Translating TABLE | Provides table generators with specific allocation and synchronization rules | Provides dedicated table-based allocation mechanisms |
| UUID | Needs a version with corresponding API or provider-specific UUID feature | Needs a version supporting the API or provider-specific generator |
| Logs for verification | SQL logging, Hibernate categories, statistics when appropriate | EclipseLink logging and SQL/database session settings |
| Config classes/properties | Many Hibernate-specific extensions | Many EclipseLink-specific extensions |

Never conclude a provider "supports everything" from its brand name. **Different major versions or dialects of Hibernate** can select different generators. With the exact same JDBC URL, switching from Hibernate to EclipseLink can change SQL and allocation mechanics.

Specifically:

- **GenerationType.UUID** requires a sufficiently recent Jakarta Persistence API and a provider implementing it. Hibernate's **@UuidGenerator** annotation, if used, is a proprietary extension and not equivalent in portability to standard-API code.
- **GenerationType.SEQUENCE** does not always mean a native **NEXTVAL** statement. Some provider generators emulate sequences via a table when the DB lacks native sequences. That is an implementation detail; do not document your system as if every provider emulates identically.
- **GenerationType.AUTO** is a convenient option yet does not pin down the strategy across provider upgrades; any ID-related change should be treated as a data-compatibility change, not just a Java refactor.

## 7. Gathering Information Before Deciding on a Strategy

Before trying annotations, document the configuration you are verifying:

| Item | Example | Why You Need to Know |
|---|---|---|
| Jakarta Persistence API | 3.1 or 3.2 | Know which standard enums/annotations are available |
| Provider | Hibernate ORM 6.x, EclipseLink 4.x | Know SQL generation behavior and provider traits |
| DBMS | PostgreSQL, MySQL, Oracle... | Determine DDL capabilities and ID-issuing syntax |
| DBMS version | PostgreSQL 16; MySQL 8.0 | Identity/sequence features can depend on version |
| JDBC driver | PostgreSQL JDBC Driver, MySQL Connector/J... | Generated-keys support and JDBC type handling |
| Dialect/platform | PostgreSQLDialect, MySQLDialect... | Provider selects matching generators and SQL |
| Schema | public, app, dbo... | Sequence/table names and search paths may differ |
| DB privileges | CREATE/USAGE/SELECT/INSERT/UPDATE... | Generator must be authorized to access resources |
| Schema management | Migrations or schema generation | Know who creates sequences/identities/tables |
| Deployment topology | Single instance or multi-node | Prevent key collisions under concurrent allocation |

Sample deployment record:

~~~text
Persistence unit: catalogPu
JPA API: Jakarta Persistence 3.1
Provider: Hibernate ORM 6.x
Database: PostgreSQL 16
JDBC driver: Compatible PostgreSQL JDBC
Schema: catalog
ID Java type: Long
Proposed strategy: SEQUENCE
Physical sequence: catalog.product_id_seq
allocationSize: 1
Schema ownership: Flyway migration
Validation environment: test database using real PostgreSQL
~~~

Version numbers in the example merely illustrate record-keeping, not fixed requirements. Whenever upgrading any component, re-run verification rather than assuming old results remain valid.

## 8. Verifying IDENTITY Configuration

### 8.1. Sample Entity

~~~java
package com.example.idcheck;

import jakarta.persistence.*;

@Entity
@Table(name = "identity_records")
public class IdentityRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(nullable = false, length = 120)
    private String label;

    protected IdentityRecord() {}

    public IdentityRecord(String label) {
        this.label = label;
    }

    public Long getId() {
        return id;
    }

    public String getLabel() {
        return label;
    }
}
~~~

### 8.2. DDL Examples

Modern PostgreSQL can use:

~~~sql
CREATE TABLE identity_records (
    id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

MySQL uses different syntax:

~~~sql
CREATE TABLE identity_records (
    id BIGINT NOT NULL AUTO_INCREMENT PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

SQL Server uses its identity syntax:

~~~sql
CREATE TABLE identity_records (
    id BIGINT IDENTITY(1,1) PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

These SQL statements are **separate per-DB examples**; do not run all three on the same DB. Oracle, H2, and MariaDB also have corresponding declarations per version.

### 8.3. What to Confirm

1. The ID column is configured for DB-side auto-generation, rather than just being a plain BIGINT primary key column.
2. SQL INSERT emitted by the provider does not write an invalid ID into the auto-generated column.
3. The provider retrieves the key after INSERT and populates **entity.getId()** per lifecycle rules.
4. Two distinct new records receive distinct IDs.
5. Transaction errors and rollbacks are handled properly; do not expect IDs to be reused after rollback.
6. If high-volume inserts occur, measure actual JDBC batching capability rather than relying on blanket claims that IDENTITY is always fast or always slow.

For some provider/dialect combinations, IDENTITY forces INSERT to execute early to retrieve the key. Consequently, **the ID may already exist prior to transaction commit**, and SQL order may differ from SEQUENCE. Never use the moment an ID appears as a signal that the record is durably persisted.

## 9. Verifying SEQUENCE Configuration

### 9.1. Entity and @SequenceGenerator

~~~java
package com.example.idcheck;

import jakarta.persistence.*;

@Entity
@Table(name = "sequence_records")
public class SequenceRecord {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "sequence_record_generator"
    )
    @SequenceGenerator(
        name = "sequence_record_generator",
        sequenceName = "sequence_record_id_seq",
        allocationSize = 1
    )
    private Long id;

    @Column(nullable = false, length = 120)
    private String label;

    protected SequenceRecord() {}

    public SequenceRecord(String label) {
        this.label = label;
    }

    public Long getId() {
        return id;
    }
}
~~~

### 9.2. PostgreSQL Reference DDL

~~~sql
CREATE SEQUENCE sequence_record_id_seq
    START WITH 1
    INCREMENT BY 1;

CREATE TABLE sequence_records (
    id BIGINT PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

In this example, **the JPA provider fetches the ID from the sequence** and uses that value for INSERT. The **id** column does not need a SQL `DEFAULT nextval` if the provider always supplies an explicit ID on every INSERT. If another system also inserts data, design a unified ID source so two distinct sources never collide on keys.

Oracle, SQL Server, MariaDB, and H2 can support native sequences, yet `CREATE SEQUENCE` syntax, retrieval calls, and advanced attributes vary. Never copy PostgreSQL DDL verbatim across all DBMSs.

### 9.3. Checking Name and Schema

Two common mismatches:

- **sequenceName** in the annotation differs from the physical sequence name.
- The sequence resides in a schema outside the default search path, or the application account lacks access privileges.

Example:

~~~java
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "order_id_seq",
    schema = "sales",
    allocationSize = 1
)
~~~

If the database manages the sequence inside schema **sales**, the provider must reference the qualified object and the account must have matching grants. Grant syntax, quoting, and search paths depend on the DBMS.

### 9.4. `allocationSize` and Sequence Increment

**allocationSize** allows the provider to pre-allocate or batch IDs to reduce sequence calls. The default on @SequenceGenerator is **50**; many projects explicitly configure another value.

~~~java
@SequenceGenerator(
    name = "order_gen",
    sequenceName = "order_id_seq",
    allocationSize = 50
)
~~~

Never conclude that with `allocationSize = 50` the provider will always run exactly one sequence SQL statement per 50 INSERTs in every scenario. Behavior also depends on the provider's optimizer and generator config. Some optimizers require the DB sequence's **INCREMENT BY** to match `allocationSize`; mismatched settings can fail startup validation or cause allocators to behave erroneously.

Practical rules:

1. For easy-to-follow examples, use **allocationSize = 1** with DB sequence **INCREMENT BY 1**.
2. For high performance, choose `allocationSize` based on provider capabilities and actual load, then synchronize the DB sequence configuration.
3. When **multiple applications** share a sequence, ensure partitioning and allocation settings cannot produce duplicate IDs.
4. **Never recreate or reset a sequence** in production just to restart IDs from 1; existing data and allocation caches may still use old ranges.
5. Large ID jumps or gaps are normal with sequences and batch allocation mechanisms.

### 9.5. Confirming Whether the Provider Uses a Native Sequence

When provider SQL logging is enabled, you should see sequence value-fetching statements before INSERT or generator-related SQL. Function names and syntax differ across PostgreSQL, Oracle, and SQL Server.

When running on MySQL, pay special attention: **do not assume a native SEQUENCE merely because INSERT succeeds**. Some providers transparently use an emulation table. Inspect the actual SQL and generator tables.

## 10. Verifying TABLE Configuration

### 10.1. Sample Entity

~~~java
package com.example.idcheck;

import jakarta.persistence.*;

@Entity
@Table(name = "table_records")
public class TableRecord {

    @Id
    @GeneratedValue(
        strategy = GenerationType.TABLE,
        generator = "table_record_generator"
    )
    @TableGenerator(
        name = "table_record_generator",
        table = "id_allocation",
        pkColumnName = "generator_name",
        valueColumnName = "generator_value",
        pkColumnValue = "table_record",
        allocationSize = 1
    )
    private Long id;

    @Column(nullable = false, length = 120)
    private String label;

    protected TableRecord() {}

    public TableRecord(String label) {
        this.label = label;
    }

    public Long getId() {
        return id;
    }
}
~~~

### 10.2. Allocation Table Structure

DDL example:

~~~sql
CREATE TABLE id_allocation (
    generator_name VARCHAR(100) PRIMARY KEY,
    generator_value BIGINT NOT NULL
);

CREATE TABLE table_records (
    id BIGINT PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

In the example, **id_allocation** is the numbering table; **table_records** is the business data table. **pkColumnValue = "table_record"** tells the generator which row belongs to this ID type. Depending on the provider, the generator row may be initialized automatically or require initialization per provider/schema rules; never manually insert an arbitrary starting number without knowing how the counter and `initialValue` are interpreted.

### 10.3. Conditions to Verify

- Does the application have **SELECT, INSERT, UPDATE** privileges on the allocation table?
- Does the generator table have a **unique key** on the generator identifier column?
- Does the provider perform row locking or safe atomic updates so two transactions cannot receive the same ID?
- Under multi-threaded or multi-node access, does the allocation table become a bottleneck?
- With a large `allocationSize`, how does the provider handle cached allocations across application restarts?
- On an existing schema, do column names and types match generator metadata?

TABLE is often helpful when native sequences are absent or a uniform modeling mechanism is desired, yet **at the cost of extra SQL and locking**. Never pick TABLE merely because it appears in the enum while overlooking better-suited native IDENTITY or SEQUENCE options.

## 11. Verifying UUID Configuration

### 11.1. Sample Entity

~~~java
package com.example.idcheck;

import jakarta.persistence.*;
import java.util.UUID;

@Entity
@Table(name = "uuid_records")
public class UuidRecord {

    @Id
    @GeneratedValue(strategy = GenerationType.UUID)
    private UUID id;

    @Column(nullable = false, length = 120)
    private String label;

    protected UuidRecord() {}

    public UuidRecord(String label) {
        this.label = label;
    }

    public UUID getId() {
        return id;
    }
}
~~~

To compile this snippet, the project needs a **Jakarta Persistence API containing GenerationType.UUID**, i.e., version 3.1+. Older projects can use provider-specific generators or self-generate UUIDs in Java via another design.

### 11.2. Two Independent Checks

**Check A — Value generation.** After persisting under the configured mechanism, the ID property holds a valid non-null UUID, and two new entities receive distinct IDs.

**Check B — Storage and querying.** JDBC/provider can write the UUID into the DB column, read back the exact value, and use it in a WHERE clause to load the entity by primary key.

PostgreSQL has the **UUID** SQL type. SQL Server has **uniqueidentifier**. Other DBs may store UUIDs in BINARY, VARBINARY, CHAR, or VARCHAR depending on schema and converters. Thus, no single UUID DDL fits every DB:

~~~sql
-- PostgreSQL-specific example:
CREATE TABLE uuid_records (
    id UUID PRIMARY KEY,
    label VARCHAR(120) NOT NULL
);
~~~

When the provider maps UUID to another column type, the schema must match the provider's binding rules. If using string columns, standardize representation, length, case sensitivity, and indexing. If using binary formats, align byte ordering and conversion logic across all reading services.

### 11.3. UUID Does Not Replace Uniqueness Checks

UUIDs are designed for vanishingly low collision probability when generated properly, yet tables still need **PRIMARY KEY/UNIQUE** constraints to protect data. UUIDs also have different index and locality characteristics from incrementing integers; for large datasets or high INSERT rates, benchmark on the real DB. Specific UUID variant selection may be decided by the provider; never assume **GenerationType.UUID** always emits a fixed UUID version unless guaranteed by your provider/spec.

## 12. AUTO: You Must Inspect the SQL Chosen by the Provider

Example:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.AUTO)
private Long id;
~~~

A common misconception is thinking AUTO "inspects the DB and always picks the optimal strategy" identically across all providers. In reality, AUTO delegates the choice to the provider; selection logic can vary by **major version**, ID type, dialect, or generator metadata.

When choosing AUTO, document:

1. Which generator the provider currently selects.
2. Whether it creates or expects a separate sequence or generator table.
3. The actual generator object name and schema.
4. The `allocationSize` value and its effect on existing IDs.
5. Impact when upgrading provider/dialect versions or switching DBMSs.

In particular, when upgrading from an older provider version to a newer one, AUTO may switch from TABLE to SEQUENCE or change default allocator object names. **Without a matching schema migration, the application may fail to start or error on ID generation during INSERT.**

AUTO works when delegating the choice to the provider is acceptable and backed by strict integration verification. When an application needs stability in DDL, sequence names, ID allocation, or long-term data compatibility, declaring explicit strategies and generators is usually preferable.

## 13. Building an Integration Verification on a Real Database

A theoretical comparison table is not enough. Run a verification test against the **exact DBMS/version**, **exact provider**, and **exact schema** intended for deployment. Verify one entity strategy first, then expand to the remaining generators.

### 13.1. Persistence Unit for the Test

Example running a Java SE app with PostgreSQL and a `RESOURCE_LOCAL` persistence unit:

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<persistence
    xmlns="https://jakarta.ee/xml/ns/persistence"
    xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
    xsi:schemaLocation="
        https://jakarta.ee/xml/ns/persistence
        https://jakarta.ee/xml/ns/persistence/persistence_3_1.xsd"
    version="3.1">

    <persistence-unit name="idCheckPu"
                      transaction-type="RESOURCE_LOCAL">
        <class>com.example.idcheck.IdentityRecord</class>
        <class>com.example.idcheck.SequenceRecord</class>
        <class>com.example.idcheck.TableRecord</class>
        <class>com.example.idcheck.UuidRecord</class>

        <properties>
            <property name="jakarta.persistence.jdbc.driver"
                      value="org.postgresql.Driver"/>
            <property name="jakarta.persistence.jdbc.url"
                      value="jdbc:postgresql://localhost:5432/idcheck"/>
            <property name="jakarta.persistence.jdbc.user"
                      value="idcheck_user"/>
            <property name="jakarta.persistence.jdbc.password"
                      value="example_only"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The configuration assumes matching dependencies (Jakarta Persistence API, Hibernate or EclipseLink, JDBC driver) and pre-created tables/sequences. Connection credentials are **examples only**; never commit real passwords to source control. For other DBs or providers, substitute appropriate drivers, URLs, schemas, and properties.

The example only registers entities whose generators and schemas are properly prepared. In real projects, including one misconfigured entity can cause the entire persistence unit to fail initialization before the test starts.

### 13.2. JPA Smoke Test Example

The snippet below verifies **SequenceRecord** declared earlier:

~~~java
package com.example.idcheck;

import jakarta.persistence.*;
import java.util.Objects;

public final class SequenceSmokeTest {

    public static void main(String[] args) {
        EntityManagerFactory emf =
            Persistence.createEntityManagerFactory("idCheckPu");
        try {
            Long firstId = save(emf, "first");
            Long secondId = save(emf, "second");

            if (Objects.equals(firstId, secondId)) {
                throw new AssertionError("Duplicate generated IDs");
            }

            EntityManager readEm = emf.createEntityManager();
            try {
                SequenceRecord a = readEm.find(SequenceRecord.class, firstId);
                SequenceRecord b = readEm.find(SequenceRecord.class, secondId);
                if (a == null || b == null) {
                    throw new AssertionError("Saved entities not found");
                }
            } finally {
                readEm.close();
            }

            System.out.println("Generated IDs: " + firstId + ", " + secondId);
        } finally {
            emf.close();
        }
    }

    private static Long save(EntityManagerFactory emf, String label) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        try {
            tx.begin();
            SequenceRecord record = new SequenceRecord(label);
            em.persist(record);
            em.flush();

            Long generatedId = record.getId();
            if (generatedId == null) {
                throw new AssertionError("ID is null after flush");
            }

            tx.commit();
            return generatedId;
        } catch (RuntimeException | Error ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
~~~

In this example, **flush()** is called to catch SQL errors before commit and inspect the ID after synchronization. **flush is not commit**: the entity is only durably confirmed after commit succeeds. The check targets an entity with a **Long** key; adjust the ID variable type for UUIDs.

This is a technical smoke test; it does not test heavy load, race conditions, or full migrations. In verification environments, expand it into automated integration tests with proper database setup/teardown and never run against production data.

### 13.3. Checklist of Scenarios to Verify

| Scenario | Expected Observation | Why It Matters |
|---|---|---|
| Persist a new entity | No errors; ID created with expected type | Basic capability of the generator |
| Persist two entities consecutively | Two distinct IDs | No duplicate keys within a single run |
| Flush before commit | No mapping/DDL/SQL errors | Surfaces generator problems early |
| Commit then open a new EntityManager | Finding by ID succeeds | ID was stored by DB and read back by provider |
| Close and recreate EntityManagerFactory | IDs do not reset unexpectedly | Numbering state is durably persisted |
| Roll back an INSERT | Data not committed | Distinguishes ID allocation from transaction durability |
| Two parallel transactions | No duplicate IDs generated | Verifies concurrency, especially for TABLE |
| Two application instances | No key collisions from allocation caches | Verifies multi-node environments |
| Batch inserts | Acceptable speed and round trips | Verifies IDENTITY/SEQUENCE/TABLE performance |
| Provider or DB upgrade | Generator behavior stays compatible | Prevents silent key-allocation regressions |

For concurrency tests, use two separate EntityManagers in two threads or two separate processes; **never share one EntityManager across threads**. Do not run a single transaction and conclude TABLE is safe for multi-node deployments.

## 14. Inspecting Actual DDL and SQL

### 14.1. Inspecting Schema

For PostgreSQL:

~~~sql
-- Check names and increments of created sequences.
SELECT schemaname, sequencename, increment_by
FROM pg_sequences
WHERE schemaname = current_schema();

-- Check identity column metadata for a table.
SELECT table_name, column_name, is_identity, identity_generation
FROM information_schema.columns
WHERE table_schema = current_schema()
  AND table_name = 'identity_records';
~~~

For MySQL:

~~~sql
SHOW CREATE TABLE identity_records;
~~~

Verify that the ID column truly has **AUTO_INCREMENT** rather than being declared merely as BIGINT PRIMARY KEY.

For SQL Server, inspect sequence and identity metadata:

~~~sql
SELECT name
FROM sys.sequences
WHERE name = 'sequence_record_id_seq';

SELECT
    c.name AS column_name,
    c.is_identity
FROM sys.columns AS c
WHERE c.object_id = OBJECT_ID('dbo.identity_records');
~~~

For Oracle, query corresponding catalog views such as **USER_SEQUENCES** or **USER_TAB_COLUMNS**, depending on privileges and current schema. Object names in the catalog may be case-sensitive if created with quoted identifiers.

### 14.2. Inspecting Generated SQL

With Hibernate, enable SQL logging in dev/test environments via appropriate provider configuration, such as:

~~~properties
# Hibernate-specific properties (not part of standard JPA).
hibernate.show_sql=true
hibernate.format_sql=true
~~~

In Spring Boot, Hibernate logger settings are typically configured under the framework's logger namespace, and category names may differ between Hibernate 5 and 6. With EclipseLink, use EclipseLink's SQL loggers/properties. Never apply Hibernate-specific properties verbatim to EclipseLink.

When observing:

- **IDENTITY**: inspect the INSERT statement and generated-key retrieval mechanism.
- **SEQUENCE**: verify whether SQL reads a native sequence or runs SELECT/UPDATE on a generator table.
- **TABLE**: inspect allocation table accesses, locks, or updates emitted by the provider.
- **UUID**: observe the provider-supplied ID and which SQL type binds it.
- **AUTO**: identify the actual selected strategy via both logs and schema.

When enabling logging, be careful not to log passwords or sensitive data. In production, verbose SQL/bind-parameter logging incurs overhead and security risks; use it strictly in controlled verification environments.

### 14.3. Do Not Rely on a Single Metadata API as Full Proof

For instance, JDBC's **DatabaseMetaData.supportsGetGeneratedKeys()** provides helpful information about retrieving DB-generated keys, yet does not tell you whether the provider will pick SEQUENCE or TABLE. Likewise, a DB supporting **CREATE SEQUENCE** does not prove the JPA provider knows how to use sequences in your current dialect version.

Reliable conclusions require **proper DDL + proper provider config + successful transactional persist + readback + verified behavior under load**.

## 15. Provider-Specific Factors to Check

### 15.1. Dialect

An ORM provider uses a **dialect** or **database platform** to generate compatible SQL. If Hibernate misdetects the database or the application forces a mismatched dialect, the generator may emit invalid syntax.

For instance, **MySQLDialect** is not equivalent for all MariaDB versions when native sequences are needed. When encountering "sequence not found", "syntax error near NEXT VALUE", or invalid ID column DDL, inspect dialect/platform, JDBC metadata, and server version.

In modern Hibernate versions, dialects can be auto-detected over JDBC; avoid hardcoding an outdated dialect just because of an online snippet. With EclipseLink, verify the database platform class and sequencing configuration.

### 15.2. Provider-Specific Generators and Optimizers

Providers may offer specialized generators, such as block-allocating optimizers, specific UUID-version generators, or custom table allocators. Those features can boost performance yet couple code more tightly to the provider. If using extensions:

1. Record the provider name and version.
2. Check whether the extension remains supported after upgrades.
3. Document DDL and generator settings (allocation, increment, table name).
4. Verify allocation boundaries across application nodes.
5. Prepare a migration path if moving from a proprietary generator back to standard APIs.

In particular, internal generator class names or Dialect inspection methods can change across major versions; avoid coupling application code to internal classes when standard JPA APIs suffice.

### 15.3. Bytecode Enhancement Is Not a Generator Prerequisite

ORM features like lazy loading and dirty checking may depend on bytecode enhancement, yet **never confuse those with ID generation strategy support**. Verifying generators centers on DDL, dialect, JDBC, and lifecycle—not enhancement flags.

## 16. Changing Strategies on Systems with Existing Data

Switching ID strategies on a live table is riskier than creating a new table. Key scenarios:

### 16.1. From IDENTITY to SEQUENCE

If IDENTITY has already allocated up to 50,000 while the new sequence starts at 1, the next INSERT will violate the primary key. Create the sequence in the schema starting **above the highest active ID range**, accounting for active transactions, allocation caches, and multiple nodes. Never blindly run **CREATE SEQUENCE ... START 1** and flip the annotation.

### 16.2. From TABLE to SEQUENCE

The generator table may hold the next allocation value or the upper bound of an ID block, depending on the provider. Never simply copy the number sitting in the generator table into a sequence's `START WITH` without understanding what that stored value and optimizer mean.

### 16.3. Changing `allocationSize`

If an earlier provider allocated IDs in blocks of 50 while the new version uses blocks of 100, **sequence increment**, current sequence value, and running nodes must be coordinated together. Rolling upgrades while multiple versions concurrently write data require a compatibility plan.

### 16.4. Switching from `Long` to `UUID`

This is a **key type change**, not just a generation algorithm change. It can impact:

- Primary key column type and indexes.
- Every foreign key referencing the entity.
- DTOs, API paths, cache keys, and inter-service contracts.
- Historical data, batch jobs, logs, and integrated systems.

Such changes require full migrations and data conversion plans; never simply change **Long id** to **UUID id** and flip the strategy to UUID.

## 17. Special Risks When Multiple Systems Write to One Table

Suppose application A uses JPA **GenerationType.SEQUENCE**, application B executes raw SQL INSERTs, and an ETL job computes **MAX(id) + 1**. Even though application A has a valid generator, B or the ETL job can generate colliding values or overrun A's allocated range.

**MAX(id) + 1 is unsafe under concurrency** because two transactions can read the same MAX and pick the same ID.

When multiple systems write to the same table:

- Standardize on one ID source, such as a shared DB sequence or identity column.
- If separate ID ranges are used, design strict range partitioning and enforce range bounds.
- Ensure the schema has a PRIMARY KEY to catch any leftover key collisions.
- Consider UUIDs when systems need independent identifier generation, while standardizing storage format and conversions.
- Account for transaction rollbacks and retries; expecting gapless sequential IDs generally conflicts with technical generators.

## 18. Common Error Symptoms

| Symptom | Possible Cause | Approach |
|---|---|---|
| Table does not exist under AUTO | Provider picked table generator yet schema lacks it | Inspect SQL, generator, and migrations |
| Sequence does not exist | Wrong `sequenceName`/schema or DDL not applied | Verify catalog name and privileges |
| Sequence SQL syntax error | DB lacks native sequences or wrong dialect | Check DB version and dialect; consider another generator |
| IDENTITY INSERT fails because column is not auto-generated | DB column is only a plain BIGINT PRIMARY KEY | Inspect actual column DDL |
| ORM fails to retrieve ID after INSERT | Mismatch in generated-key support/driver/provider/schema | Inspect SQL, driver, IDENTITY DDL, and logs |
| Duplicate primary key after migration | Sequence/counter lower than existing data or dual ID sources | Audit data, generator state, and migration plan |
| Startup reports increment/sequence mismatch | `allocationSize` and DB increment disagree per optimizer | Align provider config and sequence DDL |
| TABLE generator is slow | Contention on ID allocation row, many round trips | Measure load; consider SEQUENCE/IDENTITY where suitable |
| Hibernate passes on H2 yet fails on MySQL | SQL/dialect features differ | Test against a production-equivalent DB |
| UUID persists yet `find` by ID returns nothing | Mismatched UUID column, converter, or JDBC binding | Inspect storage representation and type binding |
| AUTO breaks after provider upgrade | Provider changed default generator or sequence/table naming | Check release notes and apply compatible migrations |
| Two nodes generate duplicate IDs | Flawed manual generator/caching/optimizer or overlapping ranges | Inspect concurrency and unify ID allocation source |

Never diagnose solely from a generic "could not execute statement" message. Inspect the **root cause**, DB object names, emitted SQL, SQLState if present, and provider/driver metadata.

## 19. Choosing Strategies by Context

| Context | Common Direction | What to Verify |
|---|---|---|
| PostgreSQL with incrementing numeric keys, heavy batching | SEQUENCE is a strong candidate | Native sequence, `allocationSize`, batching, and schema |
| MySQL with `AUTO_INCREMENT` columns | IDENTITY is usually natural | Generated keys and actual batching |
| Oracle with existing schema sequences | SEQUENCE usually fits well | Sequence name, privileges, and increment |
| SQL Server with existing identity columns | IDENTITY usually aligns with schema | IDENTITY property, driver, and DDL |
| DB without native sequences needing shared counter | TABLE or suitable DB/provider mechanism | Locking, performance, and migrations |
| Multiple services needing independent ID generation | UUID is a candidate | JPA version, UUID storage, indexing, compatibility |
| App needing portability and accepting provider selection | AUTO | Actual SQL/DDL after every provider/DB change |

These are **guidelines**, not absolute rules. If a project already runs a stable mechanism with complete migrations and meets performance goals, do not change it merely because another strategy is popular.

## 20. Practical Scenarios

### Scenario 1: SEQUENCE on MySQL

An entity declares:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "product_seq_gen"
)
@SequenceGenerator(
    name = "product_seq_gen",
    sequenceName = "product_id_seq"
)
private Long id;
~~~

The DBMS is MySQL 8.x. Predict the issue.

**Analysis:** MySQL 8.x has no standalone native sequences like PostgreSQL/Oracle. Some providers include a table-emulation mechanism for the SEQUENCE strategy, though that is not native sequence support. Verify whether your provider/dialect actually supports that path. If the database uses `AUTO_INCREMENT` without special requirements, IDENTITY is clearer; if using TABLE, measure concurrency under load.

### Scenario 2: Sequence on PostgreSQL, Mismatched Allocation

JPA declares **allocationSize = 50**, while the migration created the sequence with **INCREMENT BY 1**. A Hibernate version may report a mismatch at startup.

**Resolution:** determine your Hibernate version's optimizer and contract. Adjust either the annotation or DDL so allocation aligns; with existing data, review both current sequence value and multiple running instances before modifying. Never disable validation as a first reflex.

### Scenario 3: IDENTITY Has an ID Despite Transaction Rollback

Code:

~~~java
tx.begin();
IdentityRecord record = new IdentityRecord("temporary");
em.persist(record);
em.flush();
Long id = record.getId();
tx.rollback();
~~~

**Question:** If `id` has a value, is the record guaranteed to exist in the DB?

**Answer:** No. The provider may have executed INSERT to get the ID, yet rollback still discarded the transaction's write. The ID value may be consumed and not reused, depending on the DB.

### Scenario 4: AUTO After Upgrading the Provider

Before upgrading, the DB had a generator table; after upgrading, logs show the provider looking for a nonexistent sequence.

**Analysis:** AUTO does not promise picking the same mechanism across versions. Inspect new generator metadata, release notes, and existing schemas; for stability, consider declaring an explicit strategy/generator and migrations.

### Scenario 5: UUID Generated Successfully, Wrong Column Type

The Java entity has **UUID id**, while the DB stores IDs in **VARCHAR(16)**.

**Analysis:** Standard string-formatted UUIDs exceed 16 characters; a default UUID mapping may use binary or native types incompatible with `VARCHAR(16)`. Decide on a supported storage type, fix the schema or converter accordingly, and test persist/find over JDBC.

### Scenario 6: Application Using TABLE Generator Across Three Nodes

All nodes write to the allocation table, yet severe slowdowns appear under high load.

**Analysis:** A shared counter row can become a contention hotspot. Measure SQL, lock wait times, and allocation calls. Consider larger block `allocationSize`, native sequences, IDENTITY, or UUIDs depending on database and requirements, while verifying conflict-free key allocation during migration.

## 21. Template for an ID Strategy Verification Record

After testing, a decision can be documented for future operators or upgrades:

~~~text
Entity: SequenceRecord
Java ID type: Long
JPA strategy: SEQUENCE
Generator name: sequence_record_generator
Sequence name: sequence_record_id_seq
allocationSize: 1
Provider/version: [fill in test result]
DBMS/version: [fill in test result]
JDBC driver/version: [fill in test result]
Dialect/platform: [fill in test result]
Schema & permissions: [fill in test result]
Schema creation: applied migration
SQL observed: [describe ID-fetch and INSERT statements]
Persist/readback: PASS / FAIL
Restart: PASS / FAIL
Concurrency: PASS / FAIL
Rollback behavior: PASS / FAIL
Load/batching: [metrics if available]
Decision: keep SEQUENCE or choose alternative
~~~

This template separates **a strategy that runs on a dev laptop** from **a strategy verified ready for deployment**. Whenever upgrading DBMS, provider, or driver, reuse this checklist to verify assumptions that might shift.

## 22. Takeaways

**`GenerationType` is an abstract JPA directive; the DBMS and provider determine concrete execution.** A choice only succeeds when three conditions hold: **the database has a mechanism or emulation supported by the provider; schemas and privileges are properly configured; and the application verifies uniqueness and transactional behavior via real tests**.

When choosing:

1. **IDENTITY** usually fits existing auto-increment/identity columns.
2. **SEQUENCE** usually fits databases with native sequences, especially when wanting pre-allocation and batch optimization.
3. **TABLE** can serve as a table-based fallback when needed, though locking and load must be checked.
4. **UUID** fits independent ID generation, provided API/provider and SQL representation align.
5. **AUTO** delegates the choice to the provider, requiring re-verification after upgrades or DB switches.

**Do not choose from a comparison table alone:** test against your exact stack of **JPA API + provider + dialect + JDBC driver + DBMS + schema**. Observe emitted SQL, persisted data, readback, rollbacks, concurrency, and performance. Those verification results form the true basis for confirming the right key generation strategy for your project.
