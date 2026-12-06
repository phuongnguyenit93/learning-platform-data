# Generating, Validating, or Updating Schemas from Metadata in Hibernate

Hibernate does not only translate entities into `SELECT`, `INSERT`, `UPDATE`, or `DELETE` statements. It also provides a set of **schema management** tools that use entity mapping metadata to **generate DDL statements**, **validate an existing schema**, or **attempt to adjust the database structure**.

For example, when an entity declares `@Table(name = "purchase_orders")`, `@Id`, `@Column(nullable = false)`, and `@ManyToOne`, Hibernate can infer that the database needs a table, a primary key column, a non-null column, and a foreign key. If the database does not yet have those components, schema tooling can create them. If the database already exists, validation mode can detect certain mismatches between the metadata and the actual schema.

The easiest mistake to make is treating the following three tasks as the same:

1. **Generate/create:** generate DDL or execute DDL to produce the schema according to the mapping.
2. **Validate:** read database metadata and compare it against the mapping, **without modifying the schema**.
3. **Update:** attempt to adjust the existing schema to match the mapping, though **it is not a full database migration system**.

This lesson belongs to the **Schema and Migration** chapter of the *Data Persistence Relational Access ORM Hibernate* module. The content is presented in the context of Hibernate ORM 6.x, Jakarta Persistence, and Spring Boot. The generated SQL statements shown are illustrative only: exact column types, keys, sequences, quoting, and `ALTER TABLE` behavior depend on the Hibernate version, database `Dialect`, and JDBC driver.

## 1. Where Is the Schema Inferred From?

Hibernate builds a metadata model from the mapping sources provided by the application, such as:

- Jakarta Persistence annotations: `@Entity`, `@Table`, `@Id`, `@Column`, `@ManyToOne`, `@JoinColumn`, `@Embeddable`, etc.
- Hibernate-specific annotations when used by the project.
- XML mapping files if the persistence unit configures them.
- Naming strategy, type mapping, custom converters, identifier generators, and related ORM settings.
- `Dialect` information and the DDL capabilities of the DBMS.

Conceptual diagram:

~~~mermaid
flowchart TD
    A["Java entities and annotations"] --> M["Hibernate mapping metadata"]
    B["XML mappings / custom types"] --> M
    C["Naming strategy and Dialect"] --> M
    M --> D{"Schema-management action"}
    D -->|create / create-only| E["Generate and execute CREATE DDL"]
    D -->|validate| F["Read database metadata for comparison"]
    D -->|update| G["Attempt to create or adjust missing objects"]
    D -->|drop / create-drop| H["DROP DDL according to action"]
    M --> S["Export DDL to script if configured"]
    E --> DB[("Database schema")]
    F --> DB
    G --> DB
    H --> DB
~~~

**ORM metadata is not database migration history.** It describes the schema expected by the current version of the entity mapping; it does not know why an older schema differs, what data must be transformed when changing types, or which changes have already been applied in each environment.

## 2. Example Model: Customer and PurchaseOrder

Suppose the application has two entities: `Customer` and `PurchaseOrder`.

### 2.1. Customer

~~~java
package com.example.sales;

import jakarta.persistence.*;

@Entity
@Table(
    name = "customers",
    uniqueConstraints = @UniqueConstraint(
        name = "uk_customers_email",
        columnNames = "email"
    ),
    indexes = @Index(
        name = "idx_customers_name",
        columnList = "display_name"
    )
)
public class Customer {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Column(name = "display_name", nullable = false, length = 150)
    private String displayName;

    @Column(name = "email", nullable = false, length = 254)
    private String email;

    protected Customer() {}
}
~~~

### 2.2. PurchaseOrder

~~~java
package com.example.sales;

import jakarta.persistence.*;
import java.math.BigDecimal;
import java.time.Instant;

@Entity
@Table(
    name = "purchase_orders",
    indexes = {
        @Index(
            name = "idx_orders_customer",
            columnList = "customer_id"
        ),
        @Index(
            name = "idx_orders_created",
            columnList = "created_at"
        )
    }
)
public class PurchaseOrder {

    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY, optional = false)
    @JoinColumn(
        name = "customer_id",
        nullable = false,
        foreignKey = @ForeignKey(name = "fk_orders_customer")
    )
    private Customer customer;

    @Column(name = "total_amount", nullable = false,
            precision = 14, scale = 2)
    private BigDecimal totalAmount;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false, length = 30)
    private OrderStatus status;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    protected PurchaseOrder() {}
}
~~~

### 2.3. Enum

~~~java
package com.example.sales;

public enum OrderStatus {
    DRAFT,
    CONFIRMED,
    CANCELLED
}
~~~

Each `public` class/enum belongs in its own Java file. The examples omit full constructors and domain methods because the lesson focuses on schema metadata.

### 2.4. What Can Hibernate Infer?

| Mapping | Inferred Schema Information |
| --- | --- |
| `@Table(name="customers")` | `customers` table |
| `@Id` and `IDENTITY` | PK column with DBMS-appropriate ID generation mechanism |
| `@Column(nullable=false)` | Intended `NOT NULL` constraint |
| `length=150` | String length according to JDBC/SQL type mapping |
| `precision=14, scale=2` | Precision/scale of numeric column |
| `@UniqueConstraint` | `UNIQUE` constraint on selected columns |
| `@Index` | Metadata suggesting index creation |
| `@ManyToOne`/`@JoinColumn` | FK column `customer_id` and constraint if mapping allows |
| `@Version` | Version column for optimistic locking |
| `@Enumerated(EnumType.STRING)` | Enum values stored using string mapping |

Illustrative PostgreSQL SQL (not necessarily verbatim Hibernate output):

~~~sql
create table customers (
    id bigint generated by default as identity primary key,
    display_name varchar(150) not null,
    email varchar(254) not null,
    constraint uk_customers_email unique (email)
);

create table purchase_orders (
    id bigint generated by default as identity primary key,
    customer_id bigint not null,
    total_amount numeric(14,2) not null,
    created_at timestamp with time zone not null,
    status varchar(30) not null,
    row_version bigint not null
);

alter table purchase_orders
    add constraint fk_orders_customer
    foreign key (customer_id) references customers(id);

create index idx_orders_customer
    on purchase_orders(customer_id);
~~~

The example only illustrates the DDL shape. With Hibernate 6 and PostgreSQL, enum mapping may generate a different column type/constraint depending on the version and Dialect; `Instant` may also be rendered as a different SQL temporal type. To know the exact DDL, generate the script using the application's exact Hibernate version and DBMS.

**Note:** `@ManyToOne(fetch = LAZY)` only specifies when the association is loaded when reading an entity; it does not mean the database is allowed to omit the FK. Lazy fetching and database schema are two separate concerns.

## 3. How Does Hibernate Control the Schema?

A common setting is:

~~~properties
hibernate.hbm2ddl.auto=validate
~~~

In Spring Boot:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

Conceptually, the Spring Boot property `spring.jpa.hibernate.ddl-auto` is how the Hibernate schema action is configured via Spring Boot integration. You should not configure multiple sources with conflicting values and rely on implicit override order.

### 3.1. Table of Hibernate Actions

| `hibernate.hbm2ddl.auto` Value | Primary Meaning | Risk |
| --- | --- | --- |
| `none` | Perform no automatic schema tasks via this setting | Schema must be prepared by another tool |
| `validate` | Compare mapping with existing schema without creating/modifying | Startup may fail when schema diverges |
| `update` | Attempt to adjust existing schema closer to mapping | Does not handle full migrations; may generate unintended DDL |
| `create-only` | Execute creation of schema objects without proactively dropping first per this action | May fail if objects already exist |
| `create` | Drop and recreate schema objects managed by Hibernate | **Data loss** on dropped objects |
| `create-drop` | Drop/create on startup, attempt to drop when SessionFactory closes | **Data loss** and cleanup not guaranteed on crash |
| `drop` | Execute dropping of schema objects managed by Hibernate | **Data loss** |

The table describes actions in Hibernate ORM 6.x. Check the documentation for the exact version in use for supported values. In particular, **Hibernate `create` does not mean "create only what is missing"**: this action can drop the schema before recreating it.

### 3.2. Do Not Confuse with Jakarta Persistence Schema-Generation Actions

Jakarta Persistence defines its own properties such as:

~~~properties
jakarta.persistence.schema-generation.database.action=none
~~~

Standard values for `database.action` include `none`, `create`, `drop`, and `drop-and-create`. They are **standard JPA action names**, not a 1:1 identical value set with `hibernate.hbm2ddl.auto`.

For example, in JPA the `create` action means creating the schema; in the legacy Hibernate setting `hibernate.hbm2ddl.auto=create`, the behavior is typically drop-then-create. **Do not mix up the two property names just because both have a value spelled `"create"`.**

If both JPA-standard and Hibernate-specific schema settings are used, the provider may apply precedence according to the specification or implementation. It is best to use **one clear primary configuration mechanism**, checking startup logs and actual DDL.

## 4. `none` Mode: Let Another Tool Own the Schema

Example:

~~~properties
spring.jpa.hibernate.ddl-auto=none
~~~

Hibernate does not automatically perform schema create/update/validate through this action. The application expects tables, indexes, constraints, and sequences to already exist or be prepared by another mechanism.

This approach is suitable when:

- The schema is managed by Flyway/Liquibase or a database team.
- The application does not have DDL privileges in the production environment.
- The project wants to control migrations separately rather than using ORM startup tooling.
- Schema differences are checked by other pipeline/health checks.

**Consequence:** `none` does not verify that the schema is correct. If a table or column is missing, errors may appear when running queries instead of at startup. Therefore, a commonly beneficial option for applications using migrations is `validate` instead of `none`, provided validation supports the mapping/DBMS well and does not produce unwanted false failures.

## 5. `create-only` Mode: Generate Tables Without Dropping First

~~~properties
hibernate.hbm2ddl.auto=create-only
~~~

Hibernate attempts to execute CREATE DDL for the schema objects described by metadata, without proactively running a DROP sequence as the `create` action does.

This is not equivalent to a complete "create if missing, keep if already present" mechanism:

- If the `customers` table already exists, `CREATE TABLE customers` may fail.
- If constraints/indexes exist with different names, conflicts may arise.
- Whether `IF NOT EXISTS` is used or how errors are handled may depend on Dialect/settings.
- The existing schema structure is not thoroughly reconciled just because CREATE is requested.

Use it for empty environments, initial bootstrapping, or controlled DDL generation trials. Do not use it as an idempotent migration tool for a running system.

## 6. `create` Mode: Recreate the Schema from Scratch

~~~properties
spring.jpa.hibernate.ddl-auto=create
~~~

With this Hibernate action, managed database schema objects may be **dropped and recreated** when the SessionFactory starts.

A general sequence of operations:

~~~text
Application starts
    ↓
Read mapping metadata
    ↓
DROP mapped tables/sequences/constraints (per tool capability)
    ↓
CREATE tables, indexes, FKs...
    ↓
Application starts using the new schema
~~~

### 6.1. Appropriate Purposes

- Learning ORM examples.
- Simple tests against a dedicated database.
- Development environments with data that **can be completely discarded**.
- Creating a baseline schema in a temporary database.

### 6.2. The Greatest Danger

If a datasource is accidentally pointed to a shared or production database, `create` can wipe data in the tables Hibernate drops. A single wrong environment variable or profile is enough to cause a severe incident.

Checking config files alone is not enough. Design DB privileges properly:

- Production applications do not need `DROP TABLE`/`CREATE TABLE`, so they should not be granted DDL privileges.
- A migration account has separate DDL privileges and operates through a controlled pipeline.
- Test/development uses isolated databases/schemas.
- Profile configurations are reviewed and have safeguards at startup/deployment.

**Never apply `create` to a database whose data must be preserved.**

## 7. `create-drop` Mode: Commonly Used for Short-Lived Tests

~~~properties
spring.jpa.hibernate.ddl-auto=create-drop
~~~

Hibernate creates the schema at startup and attempts to drop the schema objects when the SessionFactory/EntityManagerFactory closes cleanly according to its lifecycle.

This is useful for integration tests running against a dedicated database:

~~~text
Test application context starts
    → create fresh schema

Tests read/write rows
    → run business logic

Test context closes normally
    → attempt to drop schema
~~~

However, you must understand its limitations:

- **Cleanup is not guaranteed if the process crashes or is killed**.
- When multiple application instances point to the same schema, instances can destroy each other's schemas.
- Test data is wiped with the schema lifecycle.
- Restarting the application can lose all rows created in the previous session.
- If tests use a shared database, this action can still be very dangerous.

In some test frameworks, the application context is cached across multiple tests, so `create-drop` actually drops when the factory/context closes, **not necessarily after every test method**.

## 8. `validate` Mode: Compare Mapping Against Existing Schema

~~~properties
spring.jpa.hibernate.ddl-auto=validate
~~~

Hibernate initializes ORM metadata, queries database metadata via JDBC, and checks the mapping parts supported by the schema validator.

If the `PurchaseOrder` entity requires the `purchase_orders` table but the table does not exist, startup may fail with an error such as:

~~~text
Schema-validation: missing table [purchase_orders]
~~~

If the table exists but the `total_amount` column is missing:

~~~text
Schema-validation: missing column [total_amount]
~~~

If the column's SQL type is incompatible with the mapping:

~~~text
Schema-validation: wrong column type encountered ...
~~~

These illustrate error categories, not guaranteed exact message text across all versions.

### 8.1. Validate Does NOT Update the Schema

`validate` only compares. It does not add columns, change datatypes, create indexes, or fix constraints.

For example, if the mapping adds:

~~~java
@Column(name = "customer_note", length = 500)
private String customerNote;
~~~

but the database does not yet have the column, `validate` may report a missing column in the schema. The application must use a migration or another DDL operation to add the column before re-validating.

### 8.2. What the Validator Typically Checks

Depending on the Hibernate version, Dialect, and JDBC metadata, schema validation typically focuses on items such as:

- Whether the table or view corresponding to the mapping exists.
- Whether the required columns exist.
- Whether JDBC/SQL column types are compatible according to the validator's criteria.
- Some additional schema objects, such as sequences and properties related to identifier generators, if supported by the validator/version.

Do not assume every property of every schema object is checked identically.

### 8.3. What Validate Does Not Guarantee

Schema validation **is not a comprehensive schema diff/migration auditor**. It does not guarantee detection of:

- Every difference in nullability, default expressions, or column comments.
- All FK/UNIQUE/CHECK/index definitions and index ordering.
- Changes in collation, character set, partitioning, or tablespace.
- All differences in precision/scale, enum constraints, or type aliases across Dialects.
- Triggers, stored procedures, policies, grants/roles, or row-level security.
- Data violating business logic or corrupted data relationships.
- Which migrations have run or which checksums were applied.
- Whether an index is actually being used by the optimizer.
- Whether the schema meets performance/locking requirements as traffic grows.

Therefore, "Hibernate validate succeeded" only means that **the parts it knows how to check** match well enough to start up under the current validator. It does not replace integration tests, constraints, and schema management processes.

### 8.4. When the Validator Reports a Mismatch Even Though the Schema Works

DBMSs and JDBC drivers may represent datatypes under different names or type codes—for example `VARCHAR`/`TEXT`, temporal types, native enum types, JSON types, or numeric aliases. If validation reports a mismatch, compare:

1. Java attribute and mapping annotations.
2. Hibernate `JdbcType`/`Dialect`.
3. Actual DB column type.
4. Which type JDBC `DatabaseMetaData` returns.
5. Hibernate/driver versions.

Do not disable validation permanently just to hide a real mismatch. Equally, do not force an incorrect DB migration just to appease a validator that fails to recognize equivalent types; resolve the mapping/version issue or choose an appropriate verification mechanism.

## 9. `update` Mode: Convenient for Prototyping, Not a Migration Framework

~~~properties
spring.jpa.hibernate.ddl-auto=update
~~~

Hibernate compares metadata with the existing database and attempts to apply DDL so the required objects appear. For instance, a new entity may lead to table creation; a new field may lead to `ALTER TABLE ... ADD COLUMN` depending on dialect capabilities.

Simple illustration:

~~~text
Old mapping:
  Product(id, name)

Old schema:
  products(id, name)

New mapping:
  Product(id, name, sku)

Update may attempt to execute:
  ALTER TABLE products ADD COLUMN sku ...
~~~

However, `update` does not understand the business evolution of the schema. If a developer **renames a field** from `name` to `displayName`, Hibernate may see this as an extra old column and a missing new column, without automatically inferring a `RENAME COLUMN` operation. The result may be adding a new column while leaving data behind in the old column.

### 9.1. Example of a Rename Causing a Logic Bug

Initially:

~~~java
@Column(name = "phone_number")
private String phoneNumber;
~~~

Schema:

~~~sql
customers(phone_number varchar(30))
~~~

After refactoring:

~~~java
@Column(name = "contact_number")
private String contactNumber;
~~~

If `update` is used, the tool may create `contact_number` but **will not migrate data** from `phone_number`. The application reading the new field will see null or a business-incorrect default.

A proper migration when renaming is needed might be:

~~~sql
alter table customers
    rename column phone_number to contact_number;
~~~

The exact syntax depends on the DBMS. This migration must be versioned and tested to ensure data preservation.

### 9.2. Changes `update` Cannot Handle Reliably

| Change | Why It Should Not Be Entrusted Entirely to `update` |
| --- | --- |
| Rename column/table | New metadata does not state which column had the old name |
| Drop unused column | Tool should not automatically delete data just because mapping dropped a field |
| Change type from string to integer | Requires data validation and conversion |
| Add `NOT NULL` to a column that already has nulls | Requires data backfill and lock control |
| Split/merge tables | Requires copying data, new mappings, and a transition plan |
| Change primary key/foreign key | Can impact all data relationships |
| Change enum stored as `STRING` to `ORDINAL` | DB values need meaningful conversion |
| Modify `UNIQUE` constraint | Must clean up duplicate data first |
| Adjust large index in production | Must consider locks, online/concurrent index, and deployment window |
| Change partitioning | Involves moving rows and DB operations |
| Change timezone/temporal semantics | Business intent cannot be inferred from Java types |

`update` can perform certain `ALTER` statements in specific scenarios, but its scope and safety depend on the DBMS and Hibernate version. Do not treat adding a column successfully in local dev as proof that it safely manages all production schema changes.

### 9.3. DDL May Not Be Transactional

Many DBMSs have different transaction rules for DDL. Some DBMSs support transactional DDL for many statements; others perform implicit commits or restrict rollback for certain operations.

If `update` runs a series of DDL statements and fails midway, the schema can end up in a **partially modified** state. Do not assume a Java transaction rollback will restore the entire schema.

### 9.4. `update` Can Make Startup Depend on DDL Privileges

If Hibernate uses `update` at startup, the application's database user must be granted the necessary DDL privileges. This expands the runtime application's privileges beyond normal operational needs. In production, you generally want the **application account to have only the required DML privileges**, while DDL is handled by a separate migration pipeline/role.

## 10. When to Use Which Action?

| Environment/Scenario | Typically Suitable Action | Reason |
| --- | --- | --- |
| Learning Hibernate demo on a temporary DB | `create` or `create-drop` | Fast schema creation; data is disposable |
| Automated tests with an isolated DB | `create-drop` or migration + `validate` | Repeatable runs in a controlled environment |
| Dev prototype with constantly changing mappings | `update` can be convenient for a short phase | No need to write migrations for disposable data |
| Team dev with a DB containing data to keep | Migration + `validate` | Everyone shares the same schema history |
| Staging before release | Migration + `validate` | Rehearses the exact deployment path |
| Production | Versioned migration + `validate` or `none` | Prevents Hibernate from altering schema at startup |
| DBA manages schema separately | `validate` if compatible | ORM only checks minimum requirements |
| Export DDL for review without applying to DB | JPA scripts action or Hibernate schema tooling | Does not modify the DB directly |

This is a selection guideline, not an absolute rule. Organizations have their own workflows, but **destructive actions or auto-update should not be enabled in production merely to reduce migration management effort**.

## 11. Jakarta Persistence Schema Generation

Jakarta Persistence provides a group of properties for configuring schema generation. This group separates **acting on the database** from **writing to scripts**.

### 11.1. Database Action

Example in `persistence.xml`:

~~~xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="salesPU">
        <properties>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="none"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The `database.action` property can specify database actions according to the JPA standard:

- `none`: do not modify the schema.
- `create`: create database objects from the configured source.
- `drop`: drop objects according to the action.
- `drop-and-create`: drop first, then create anew.

The difference between the JPA `create` action and the Hibernate setting `hibernate.hbm2ddl.auto=create` is why you must read the **full property name** when inspecting configurations.

### 11.2. Separating Script Generation from Database Action

You may want to preview DDL **without running it against the database**:

~~~xml
<persistence xmlns="https://jakarta.ee/xml/ns/persistence"
             version="3.1">
    <persistence-unit name="salesPU">
        <properties>
            <property
                name="jakarta.persistence.schema-generation.database.action"
                value="none"/>

            <property
                name="jakarta.persistence.schema-generation.scripts.action"
                value="drop-and-create"/>

            <property
                name="jakarta.persistence.schema-generation.scripts.create-target"
                value="build/schema-create.sql"/>

            <property
                name="jakarta.persistence.schema-generation.scripts.drop-target"
                value="build/schema-drop.sql"/>

            <property
                name="jakarta.persistence.schema-generation.create-source"
                value="metadata"/>

            <property
                name="jakarta.persistence.schema-generation.drop-source"
                value="metadata"/>
        </properties>
    </persistence-unit>
</persistence>
~~~

The idea:

- `database.action=none`: do not apply DDL directly to the database via this standard property group.
- `scripts.action=drop-and-create`: generate scripts for drop and create operations.
- `create-target`/`drop-target`: destinations for writing scripts.
- `create-source=metadata`/`drop-source=metadata`: derive DDL from mapping metadata.

The target paths must have write permissions, parent directories must exist per build/runtime configuration, and the provider must actually execute schema generation. Example output paths are illustrative; do not assume all environments use the same working directory.

### 11.3. Schema Creation Sources

Jakarta Persistence schema-generation properties support selecting sources, for example:

- `metadata`: from ORM mapping metadata.
- `script`: from the specified DDL script.
- `metadata-then-script`: execute metadata first, then script.
- `script-then-metadata`: execute script first, then metadata.

When using a script source, configure the corresponding properties such as:

~~~properties
jakarta.persistence.schema-generation.create-source=script
jakarta.persistence.schema-generation.create-script-source=META-INF/create-schema.sql
~~~

When dropping from a script, use `drop-source` and `drop-script-source` accordingly. Paths/URLs must be resolvable by the provider; verify resource readability based on JAR/classpath packaging and the corresponding JPA version.

Generating DDL into a file is a **technical output**; it does not automatically make that file an idempotent migration with rollback capability or production data testing.

### 11.4. SQL Load Scripts and Seed Data

Schema generation can be paired with SQL seed loading. Jakarta Persistence has the `jakarta.persistence.sql-load-script-source` property; Hibernate also has mechanisms like `import.sql` or import-files depending on configuration/provider.

Distinguish clearly:

- **DDL:** create/alter tables, indexes, constraints.
- **Seed DML:** `INSERT` reference/test data.
- **Migration:** transform both schema and data from an old version to a new version.

Do not let a test seed script run automatically in production just because it is on the classpath. Avoid duplicate `INSERT`s across repeated startups and explicitly define which action triggers script execution.

## 12. Spring Boot and Profile Configuration

In Spring Boot, a development configuration might be:

~~~properties
# application-dev.properties
spring.jpa.hibernate.ddl-auto=update
~~~

An integration test configuration using a temporary DB might be:

~~~properties
# application-test.properties
spring.jpa.hibernate.ddl-auto=create-drop
~~~

A production configuration with versioned migrations might be:

~~~properties
# application-prod.properties
spring.jpa.hibernate.ddl-auto=validate
~~~

These are example profiles. Do not copy them verbatim without knowing the Spring Boot version, datasource, and Flyway/Liquibase integration in use. Some Spring Boot defaults differ between embedded databases and external databases; **set explicit values** to avoid relying on hard-to-spot defaults.

### 12.1. Choose One Configuration Source

You may encounter both:

~~~properties
spring.jpa.hibernate.ddl-auto=validate
spring.jpa.properties.hibernate.hbm2ddl.auto=update
~~~

This is a configuration with conflicting intent. Rather than guessing which property wins, remove one source, keep one clear setting, and confirm the actual action via startup logs. In projects using JPA standard database actions, also avoid setting another Hibernate action unintentionally.

### 12.2. Do Not Confuse Schema Action with SQL Logging

~~~properties
spring.jpa.show-sql=true
spring.jpa.hibernate.ddl-auto=validate
~~~

`show-sql` controls SQL display as a form of logging, not table creation commands. Conversely, `ddl-auto=update` does not mean the application automatically enables logging. If visibility is needed, configure loggers/Hibernate statistics separately.

### 12.3. Flyway/Liquibase Runs Before Validate

In a Spring Boot application managing migrations, the startup sequence is typically designed along these lines:

~~~text
Initialize datasource
    ↓
Flyway/Liquibase applies missing migrations
    ↓
EntityManagerFactory / Hibernate metadata bootstrap
    ↓
Hibernate validates the updated schema
    ↓
Application starts serving traffic
~~~

The actual order depends on autoconfiguration and the project's dependency graph. If Hibernate validation runs **before** migrations complete, startup may report a missing column even though the migration is about to create it. Establish clear dependencies/ordering rather than disabling validation to mask startup issues.

## 13. Example of Proper Schema Evolution

Suppose version V1 has a Customer entity with an email column:

~~~java
@Column(name = "email", nullable = false)
private String email;
~~~

Version V2 adds a normalized phone number:

~~~java
@Column(name = "normalized_phone", length = 30)
private String normalizedPhone;
~~~

A versioned migration:

~~~sql
-- V2__add_normalized_phone.sql
alter table customers
    add column normalized_phone varchar(30);
~~~

Afterward, Hibernate `validate` helps detect whether an environment already has the required column.

### 13.1. Changes Requiring Backfill

Suppose after some time you want the `normalized_phone` column to be `NOT NULL`. If legacy data has rows without a value, you cannot simply change:

~~~java
@Column(name = "normalized_phone", nullable = false)
private String normalizedPhone;
~~~

and hope Hibernate `update` automatically picks an appropriate phone number for every customer.

An **expand → backfill → enforce** workflow:

1. **Expand:** add a nullable column.
2. **Deploy compatible code:** new code writes the normalized phone column when data is available.
3. **Backfill:** convert/update old data according to business rules.
4. **Validate data:** check the count of rows still having null/invalid values.
5. **Enforce:** migration adds `NOT NULL` once the data is clean.
6. **Update mapping:** set `nullable=false` and run validation/integration tests.

Illustrative SQL example:

~~~sql
-- Verification step:
select count(*)
from customers
where normalized_phone is null;

-- Execute only when data is clean:
alter table customers
    alter column normalized_phone set not null;
~~~

`ALTER` syntax differs across DBMSs. Do not treat a single example SQL statement as a universal migration.

### 13.2. Rename Is Not Add New Column

If renaming `normalized_phone` to `phone_e164`, a `RENAME COLUMN` migration or a multi-version compatibility plan is needed rather than waiting for `update` to guess:

~~~sql
-- Illustrative SQL:
alter table customers
    rename column normalized_phone to phone_e164;
~~~

In systems using rolling deployment, old and new versions may run concurrently for some time. A direct rename can sometimes break the old application; in that case, controlled expand/migrate/contract or dual-read/dual-write is required.

**Schema migration is a data and version-deployment problem**, whereas Hibernate metadata only describes the target mapping state.

## 14. How Do Flyway and Liquibase Differ from Schema Generation?

### 14.1. Hibernate Schema Tooling

Hibernate knows the current entity mappings and can generate/validate/update the schema at the ORM level. It is suitable for initial DB creation, learning, prototyping, and basic matching checks.

It **does not provide a complete business migration history** with change rationale, checksums, version ordering, backfills, and controlled review/rollback workflows like migration tools do.

### 14.2. Flyway

Flyway manages versioned migration scripts, for example:

~~~text
db/migration/
  V1__create_customers.sql
  V2__create_purchase_orders.sql
  V3__add_normalized_phone.sql
  V4__create_orders_index.sql
~~~

Flyway tracks applied migrations and metadata/checksums according to the tool's mechanism. It helps environments evolve from an earlier schema version to a later one with a clear history.

### 14.3. Liquibase

Liquibase uses changelogs/changesets (XML, YAML, JSON, or SQL per tool capabilities), with tracking mechanisms and schema change management features. It also serves **versioned database change management** rather than merely inferring a schema from entities.

### 14.4. Comparison Table

| Criterion | Hibernate Schema Tooling | Flyway/Liquibase |
| --- | --- | --- |
| Primary input | Current ORM metadata | Migration scripts/changesets |
| Quick test schema creation | Suitable | Also possible; requires baseline migration |
| Checking mapping against DB | `validate` checks a subset | Does not replace ORM mapping validation |
| Keeping history of each change | Not the primary goal | Yes |
| Intentional renames | Cannot infer reliably | Write explicit migration |
| Data backfill | Cannot be inferred from metadata | Can write DML/transformations |
| Review/approval/rollback plan | Outside schema action scope | Supported via migration workflow |
| Production startup auto-create/alter tables | Should not be used directly when control is needed | Apply migrations via appropriate pipeline |
| DB-specific index/partitioning | Limited by metadata/Dialect | Can express DBMS-appropriate SQL/changelogs |

An often effective combination:

**The migration tool is responsible for changing the schema; Hibernate `validate` is responsible for checking whether mappings can work against the deployed schema.**

## 15. How Naming Strategy Affects DDL

An entity:

~~~java
@Entity
public class PurchaseOrder {
    @Column
    private String customerReference;
}
~~~

may be mapped according to a naming strategy into a table/column with physical names different from `PurchaseOrder`/`customerReference`, such as `purchase_order` and `customer_reference`. The transformation depends on `ImplicitNamingStrategy`, `PhysicalNamingStrategy`, and framework integration.

### 15.1. Use Explicit Naming When Stability Is Needed

~~~java
@Entity
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Column(name = "customer_reference")
    private String customerReference;
}
~~~

Explicit names generally make it easier to match migration SQL, though the physical naming strategy may still be applied to identifiers according to provider rules. Inspect the actual generated SQL on the running stack.

### 15.2. Changing Naming Strategy Can Also Be a Major Schema Change

If changing convention from camelCase to snake_case, Hibernate may think a whole set of old tables/columns no longer match. `update` does not reliably determine every rename. Therefore, changing the naming strategy in a system with data requires a dedicated migration plan.

### 15.3. Schema and Catalog

Annotations like `@Table(schema = "sales")` or settings like `hibernate.default_schema` affect where Hibernate looks for/creates objects. If the app validates in the `public` schema while Flyway runs in `sales`, a missing-table error may simply be an inconsistent search path/schema configuration.

Clarify explicitly:

- Which database/catalog is used.
- Which schema holds the tables.
- Which schemas the current user can see.
- Identifier quoting/case folding.
- Whether the migration tool and Hibernate share the same default schema.

## 16. Dialect Determines Many DDL Details

The same mapping:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

can produce different SQL depending on the database:

- PostgreSQL has identity syntax forms.
- MySQL has `AUTO_INCREMENT`.
- SQL Server has `IDENTITY`.
- Oracle and some DBMSs have their own ways of supporting identity/sequence.

With `GenerationType.SEQUENCE`:

~~~java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "orderIdGenerator"
)
@SequenceGenerator(
    name = "orderIdGenerator",
    sequenceName = "purchase_order_seq",
    allocationSize = 50
)
private Long id;
~~~

Hibernate may require a sequence or corresponding ID-generating object. However, not every DBMS has the same sequence capabilities, and `allocationSize` affects ID allocation in the ORM.

### 16.1. Do Not Generate a Script with One Dialect and Assume It Runs on Another DB

A DDL script generated for H2 may differ from PostgreSQL in:

- Data types.
- Sequence/identity syntax.
- Identifier quoting.
- Enum/JSON support.
- Index/constraint syntax.
- Temporal types and timezone support.
- DDL transaction behavior.

If production uses PostgreSQL, generate and test the script on a compatible PostgreSQL version. In-memory H2 is suitable for testing some logic but does not guarantee full reflection of production DDL.

### 16.2. Database Version and JDBC Driver Also Matter

Even within the same DBMS, different versions may support different index types, generated columns, or DDL features. Hibernate selects SQL based on Dialect/database capabilities; verify the actual driver, metadata, and database version.

## 17. Annotations Do Not Intuitively Equal Database Constraints

### 17.1. Bean Validation Differs from Database Validation

~~~java
@NotNull
private String customerCode;
~~~

`@NotNull` from Bean Validation (e.g., Jakarta Validation) expresses a constraint in the validation layer. Hibernate/Bean Validation integration can participate in affecting schema generation depending on configuration/provider, but **it should not be relied upon as a substitute for DB `NOT NULL`** in migrations.

To express column mapping intent:

~~~java
@Column(name = "customer_code", nullable = false)
private String customerCode;
~~~

And production migrations must still create the constraint in the actual DB. Distinguish:

- `@NotNull`: validates object values via Bean Validation.
- `nullable=false`: mapping metadata usable for DDL generation.
- `NOT NULL` in the database: actual constraint enforced by the DB.

None of these automatically replaces all functions of the other two.

### 17.2. Unique and Index

~~~java
@Table(
    uniqueConstraints = @UniqueConstraint(
        name = "uk_external_ref",
        columnNames = "external_ref"
    ),
    indexes = @Index(
        name = "idx_created_at",
        columnList = "created_at"
    )
)
~~~

This metadata helps schema generation create appropriate `UNIQUE`/index objects. In production, however:

- The actual unique constraint must be created via migration/DB.
- Existing duplicate data must be handled before adding `UNIQUE`.
- Index creation can hold locks or consume significant resources.
- The validator does not necessarily verify details of every index definition.

**Do not treat an annotation as an already-existing DB constraint** if the schema is created by migrations outside Hibernate.

### 17.3. Foreign Keys and Cascade

~~~java
@ManyToOne(fetch = FetchType.LAZY)
@JoinColumn(
    name = "customer_id",
    foreignKey = @ForeignKey(name = "fk_orders_customer")
)
private Customer customer;
~~~

Hibernate can generate the FK from metadata. However, cascading entity operations (`CascadeType.PERSIST`, `REMOVE`) and database `ON DELETE CASCADE` are different mechanisms. Do not infer from a JPA cascade annotation that the DDL automatically has the same FK cascade behavior.

## 18. Schemas Can Differ Even When Entity Code Is Unchanged

Examples of factors that make schemas differ between two environments:

- Different Hibernate version or Dialect.
- Different Spring Boot naming strategies.
- Different database version.
- Different JDBC driver metadata.
- Different database default schema/search path.
- Quoted identifiers and case-sensitive names.
- Different custom `AttributeConverter`/`JdbcType`/enum settings.
- DDL executed under a role with different privileges.
- One environment having an extra Flyway migration.
- One environment having run `update` multiple times and retaining leftover old columns.

This explains why **generating a schema locally successfully** does not prove the production schema is correct. Shared migration history, aligned dependency versions, and compatible validation/integration tests are required.

## 19. Safe Production Startup

A commonly used deployment architecture:

~~~mermaid
flowchart TD
    A["Build application and migration artifact"] --> B["Review SQL/changelog"]
    B --> C["Backup / rollback plan / DBA approval if needed"]
    C --> D["Apply versioned migrations"]
    D --> E["Verify migration history + data invariants"]
    E --> F["Start application: Hibernate validate"]
    F --> G{"Validation pass?"}
    G -->|Yes| H["Start serving traffic"]
    G -->|No| I["Halt rollout, investigate schema/mapping"]
~~~

Key takeaways:

- Schema changes must be established **before** the application uses them.
- The runtime application does not need table-drop privileges.
- Hibernate validation detects early some coordination errors between Java mapping and schema.
- The pipeline has failure mechanisms if migrations fail, data conditions are not met, or validation fails.

### 19.1. Failing Fast Is Better Than Silently Altering the Schema

If the schema is missing the `row_version` column required by an entity, `validate` can prevent the application from starting. This is generally a good signal in staging/production: catching a deployment missing a migration rather than letting the first request fail reads/writes or letting Hibernate unexpectedly add a column.

### 19.2. Migrations May Need to Run Outside the Application

In multi-replica systems, every instance should not run concurrent `ALTER` commands in an uncontrolled manner. Migration tools have tracking/locking mechanisms, yet the orchestrator workflow must still ensure ordering and execution privileges. A single migration job may be run prior to rollout, depending on the architecture.

### 19.3. Database Privileges

A sample privilege split:

| Account | Primary Privileges |
| --- | --- |
| Application runtime | `SELECT`/`INSERT`/`UPDATE`/`DELETE` and strictly required privileges |
| Migration role | `CREATE`/`ALTER`/`DROP`/`INDEX` on approved schemas |
| Read-only analytics | Restricted `SELECT` |
| DBA/operator | Specialized operational privileges per process |

Specific privileges depend on the DBMS. This illustrates the **least privilege** principle, not a complete SQL `GRANT` template.

## 20. Testing Migrations and Schema Validation

A reliable integration testing workflow typically includes:

1. Provision an empty database compatible with the production DBMS.
2. Run all migrations from scratch.
3. Start Hibernate with `ddl-auto=validate`.
4. Exercise key entity reads/writes.
5. Verify FK, `UNIQUE`, `NOT NULL`, versioning, and type conversions.
6. Test the upgrade path from an older schema version to the new one.
7. If legacy data exists, run backfill and confirm no data loss or semantic drift.
8. Verify cleanup and test database isolation.

### 20.1. Why Not Test Only with `create-drop`?

If tests use `create-drop`, Hibernate generates the schema directly from current entities. Tests can pass even when **the production migration is missing a column**, because tests do not exercise the migration scripts.

To prove migrations are correct, tests should use the migration pipeline itself to create the schema and then run Hibernate `validate`. Both kinds of tests can coexist:

- Fast unit/simple integration tests using an auto-generated schema.
- Migration compatibility tests using a real DBMS or compatible DB container running migrations.

The two test types serve different purposes and should not be conflated.

### 20.2. Testcontainers or Temporary Databases

With PostgreSQL in production, a PostgreSQL database run via Testcontainers can verify syntax and DDL behavior much closer to reality than H2. Not all production performance/locking issues can be reproduced with small datasets, but DDL compatibility will have a much more reliable basis.

### 20.3. Scenarios to Test

- Migration from V1 → V2 does not lose rows.
- Column change properly backfills data.
- Adding `NOT NULL` after data is clean.
- `UNIQUE` constraint actually rejects duplicates.
- FK actually rejects orphan references if required by the domain.
- Version column and optimistic locking work.
- Enum/JSON/temporal mappings are compatible.
- Schema name/naming strategy matches migrations.
- Startup validation fails when an essential table/column is missing.
- An older application version still runs during a rolling deploy, if compatibility is required.

## 21. Monitoring Schema-Tooling SQL

At startup, Hibernate can log DDL statements or DDL errors depending on logging configuration.

In Hibernate 6, the `org.hibernate.SQL` logger typically shows generated SQL at `DEBUG` level when the logging framework is configured. Some schema tooling information also goes through Hibernate tool subsystem log categories depending on version.

Example Spring Boot logger:

~~~properties
logging.level.org.hibernate.SQL=DEBUG
~~~

Do not rely on logging as the sole way to detect schema modifications. In production, inspect migration logs/history, database DDL auditing if appropriate, and deployment configuration; restricting the application's DDL privileges is a stronger safeguard.

### 21.1. When Validation Fails, What to Inspect?

If you encounter `"missing table"` or `"wrong column type"`, inspect in order:

1. Current entity mapping and related annotations.
2. Actual table/column names after naming strategy.
3. Default schema/catalog and database user search path.
4. Flyway/Liquibase migration history.
5. Whether the database user has privileges to view object metadata.
6. Actual DDL in the target schema.
7. Dialect, driver, and Hibernate version.
8. `@Enumerated`, `@JdbcTypeCode`, converter, or custom type mappings.
9. How the DBMS reports JDBC type metadata.
10. Whether migrations ran before Hibernate startup.

Do not fix the error by immediately changing `validate` to `update` in production; doing so can introduce new schema drift instead of resolving the root cause.

## 22. Common Errors

| Symptom | Possible Cause | Resolution |
| --- | --- | --- |
| Data lost on every startup | Using `create` or `create-drop` | Switch to migration + `validate`/`none` for DBs with data |
| Validation reports missing table even though DB has it | Wrong schema/catalog/search path or physical name | Check naming and connection target |
| Validation reports missing column after deploy | Migration not applied or mapping out of sync | Run the right migration version, then validate |
| `update` creates a new column after renaming Java field | Tool does not know it is a rename | Write rename/backfill migration |
| `update` does not drop old column | Not a full destructive migration tool | Write controlled drop migration |
| Enum column mismatch after version upgrade | Hibernate/Dialect enum type mapping changed | Compare mapping, DB type, and migration |
| Tests pass but production fails on schema | Tests use `create-drop` instead of migrations | Test migration + `validate` on target DBMS |
| DDL permission denied | Runtime user lacks `CREATE`/`ALTER` | Use separate migration role; do not open permissions carelessly |
| `UNIQUE` annotation present but DB still has duplicates | Constraint not created/checked | Check actual DB DDL and migrations |
| Adding `NOT NULL` fails | Legacy data contains null | Expand/backfill/enforce |
| Hibernate creates tables in wrong schema | Default schema/naming differs from migration | Align schema config and metadata |
| Multiple replicas collide on startup | Each instance runs auto-create/update | Separate migration into a single rollout step |
| Generated DDL runs on H2 but fails on PostgreSQL | Different Dialect/data types | Generate and test on target DBMS |
| Startup fails due to inaccessible JDBC metadata | DB role, network, or driver | Check datasource/privileges |
| Migration ran but validation still fails | Mapping diverges from migration or validator/type metadata issue | Check each difference; do not ignore blindly |
| Hibernate `none` but first request fails with SQL error | No startup schema validation | Use migration tests or `validate` where appropriate |

## 23. Example of a Complete Workflow

Suppose a project wants to deploy a new version adding the `shipping_reference` column to `purchase_orders`.

### 23.1. Update Mapping

~~~java
@Column(
    name = "shipping_reference",
    length = 100
)
private String shippingReference;
~~~

### 23.2. Create Versioned Migration

~~~sql
-- V5__add_shipping_reference.sql
alter table purchase_orders
    add column shipping_reference varchar(100);
~~~

### 23.3. CI Verification on a Temporary Database

~~~text
1. Create isolated test database.
2. Run V1...V5 via Flyway/Liquibase.
3. Start Hibernate with ddl-auto=validate.
4. Run integration tests reading/writing PurchaseOrder.
5. Verify related constraints/data invariants.
~~~

### 23.4. Staging

Apply migrations to a staging copy or production-like data, check `ALTER` impact, locks, and backfill/rollout compatibility if needed. Start the application with `validate`, not `update`.

### 23.5. Production

1. Backup/rollback/feature toggle plan if the change carries risk.
2. Migration job applies the new schema.
3. Confirm history/data conditions.
4. Start the new app version with `validate`.
5. Monitor startup, error rate, and DB metrics.
6. Only after old-version compatibility has been handled, contract/drop old columns.

The workflow has more steps than `ddl-auto=update`, but it lets you know **exactly what changed, where, and at which version**.

## 24. Distinguishing Structure Creation from Data Validation

Schema metadata does not prove that business data is valid.

For example, the database already has:

~~~sql
purchase_orders(
    id,
    customer_id,
    total_amount,
    created_at,
    status,
    row_version
)
~~~

Hibernate `validate` may report success if the checks it runs pass. Yet the following may still exist:

- Negative `total_amount` when the domain forbids it.
- `status` holding a value no longer valid for the enum.
- `customer_id` containing a broken reference if FK is not enforced.
- Duplicate email data if `UNIQUE` constraint is not enforced.
- Timestamps with wrong timezone due to legacy import.
- Version values updated outside ORM without following rules.

You also need:

- DB constraints managed by migrations.
- Data validation and backfill scripts.
- Integration tests for entity conversion.
- Business invariants in domain/service layers.
- Monitoring/auditing for data quality where appropriate.

**Schema validate is a structural compatibility check tool, not a data quality auditing system.**

## 25. Questions to Answer Before Using Schema Auto-Actions

1. Does the database contain data that must be kept?
2. Is anyone else or any other instance using the same schema?
3. Does the runtime DB user have `DROP`/`ALTER` privileges? Should it?
4. Do the Hibernate version and Dialect match the deployment environment?
5. Does the new mapping involve renames, data conversions, or backfills?
6. Do migrations need to support rolling/zero-downtime deployment?
7. What does current validation check and what gaps remain?
8. Does the entity have `@SequenceGenerator`, inheritance, secondary tables, JSON/enum, or custom types?
9. Is there DDL-specific logic outside metadata such as triggers, partial indexes, grants, or partitioning?
10. Are there integration tests running real migrations?
11. Is there schema history/checksum/version tracking?
12. Can you recover if a DDL statement fails midway?

If the answers to several questions are unclear, **do not use `update` or `create` on a valuable database**. Establish schema ownership and migration processes first.

## 26. Practice Exercises

### Exercise 1 — Choose the Action

For the following scenarios, choose the appropriate action and explain why:

- A Hibernate learning example on in-memory H2, no need to keep data.
- A production application with Flyway and real customer data.
- A staging environment needing mapping checks before rollout.
- A personal prototype with a disposable database whose entities change frequently.

### Exercise 2 — Read Mapping into DDL

Given the entity:

~~~java
@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    private Long id;

    @Column(name = "invoice_code", nullable = false, length = 50)
    private String code;

    @Version
    private long version;
}
~~~

Sketch the table, PK, and columns that metadata allows inferring. Explain why the exact SQL type of `version` may need confirmation against the Dialect.

### Exercise 3 — Rename and Backfill

A table has a `phone` column with 50,000 rows. The entity changes its mapping to `phone_e164`. Why is `update` insufficient to ensure data correctness? Design a safe migration.

### Exercise 4 — Validate Is Not a Full Schema Audit

List three things the schema validator may not check thoroughly and explain what other tools are needed to verify them.

### Exercise 5 — Test Real Migrations

Why can an integration test using `create-drop` pass even when the migration SQL is missing a column? Design a test using Flyway/Liquibase followed by Hibernate `validate`.

### Exercise 6 — Separate Script Generation from Database Impact

Use Jakarta Persistence properties to generate create/drop scripts without executing DDL on the DB. Explain the roles of `database.action` and `scripts.action`.

### Exercise 7 — Multi-Instance Production

A system has 10 replicas connecting to a shared database and each replica enables `ddl-auto=update`. Identify the risks and propose an alternative pipeline.

### Exercise 8 — `@Column` and Bean Validation

Explain the difference between `@NotNull`, `@Column(nullable=false)`, and an actual `NOT NULL` constraint created in the database.

**Hints:** (1) `create-drop` for disposable DBs, `validate` for production/staging after migration, `update` only considered for prototypes; (2) `id` PK, `invoice_code varchar(50) not null`, `version` mapped; (3) rename/backfill/data checks instead of adding an empty column; (4) indexes/constraints/grants/data checks; (5) test using real migrations; (6) `database.action=none`, `scripts.action=drop-and-create`; (7) one migration job with version tracking; (8) object validation, ORM mapping metadata, and DB enforcement are three separate layers.

## 27. References

- [Hibernate ORM 6.6 User Guide — Schema Generation](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#schema-generation): schema-management actions and mapping metadata.
- [Hibernate ORM 6.6 User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): `@Table`, `@Column`, identifier generators, associations, type mapping, and Dialect.
- [Hibernate ORM Documentation](https://hibernate.org/orm/documentation/): migration guides and configurations matching the running Hibernate version.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): schema-generation properties, metadata, and DDL generation semantics.
- [Spring Boot Reference — Working with SQL Databases](https://docs.spring.io/spring-boot/reference/data/sql.html): JPA/Hibernate schema initialization and database migration coordination.
- [Flyway Documentation](https://documentation.red-gate.com/fd): versioned migrations and schema history.
- [Liquibase Documentation](https://docs.liquibase.com/): changelogs, changesets, and database change deployment.

**Conclusion:** Hibernate can use metadata to **generate**, **validate**, or **attempt to update** a schema, but the three tasks have very different scopes and risks. `create`/`create-drop` suit disposable databases and can cause data loss; `validate` is useful for detecting certain mismatches without modifying the DB; `update` is convenient for prototyping but cannot infer renames, data backfills, or safe migration plans. For schemas whose data must be preserved, manage changes through versioned migrations and use Hibernate validation as an additional check layer. Never let the convenience of ORM schema tooling replace the responsibility of protecting real data.
