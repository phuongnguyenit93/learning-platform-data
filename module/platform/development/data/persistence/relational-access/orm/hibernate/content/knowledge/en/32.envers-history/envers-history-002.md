# Registering Entities to Track with `@Audited` in Hibernate Envers

## 1. Why Do We Need to Record Data Change History?

In a Hibernate application, the database typically stores **the current state** of an entity. When changing a selling price, order status, business configuration, or shipping address, the `UPDATE` statement overwrites old values. If later we need to answer "what price did this record have last week?", the current business table usually lacks sufficient data.

Suppose entity `Product` has a history:

| Illustrative Business Time | Action | Current Value After Action |
|---|---|---|
| Day A | Create Product#101 | Price 100, name "Keyboard A" |
| Day B | Change price | Price 120 |
| Day C | Change name | Price 120, name "Keyboard A Pro" |
| Day D | Delete Product | No longer in main table |

If only the `products` table is kept, we cannot view states prior to deletion. A system requiring an audit trail may need to store **data versions per change**.

**Hibernate Envers** is a module bundled with the Hibernate ORM ecosystem that supports automatically recording the history of registered entities/properties. The most important annotation is:

```java
import org.hibernate.envers.Audited;

@Audited
@Entity
public class Product {
    // ...
}
```

`@Audited` is the starting point: declaring **which entity or property Hibernate Envers must track** when changes occur through persistence mechanisms observed by Envers.

### 1.1. Lesson Objectives

After this lesson, you should know how to:

1. Add the Envers module to a Hibernate/Spring Boot project with the matching version.
2. Place `@Audited` on an entity or property and understand the scope recorded in history.
3. Distinguish between the business table, audit table, and revision metadata table.
4. Know how `persist`, managed entity updates, and `remove` are handled by Envers.
5. Use `@NotAudited`, `@AuditTable`, `@AuditOverride`, and `@Audited(withModifiedFlag = true)` appropriately for your needs.
6. Understand conditions when an association is audited and when a target entity is not audited.
7. Read history using `AuditReader`/`AuditQuery`, distinguishing revisions from business timestamps.
8. Identify changes **not automatically recorded by Envers** such as bulk HQL/JPQL DML, raw SQL, triggers, or other applications.
9. Prepare schema, migrations, security, integration tests, and audit trail operations.

**Limitation to remember:** Envers is a change-tracking mechanism for Hibernate ORM; it does not automatically become a system capturing every database SQL statement or a complete business event logging system.

## 2. Where Does Envers Sit in the Architecture?

Basic model:

```mermaid
flowchart LR
    A["Application / Spring Service"] --> B["EntityManager / Hibernate Session"]
    B --> C["Hibernate entity changes"]
    C --> D[("Business tables")]
    C --> E["Envers listeners / audit work units"]
    E --> F[("Entity_AUD tables")]
    E --> G[("REVINFO / revision metadata")]
```

Envers integrates into Hibernate's entity lifecycle. For audited entities, meaningful changes through Hibernate create audit work units and are written to history tables within the same transaction mechanism.

There are three groups of data to distinguish:

- **Business table:** holds current records such as `products`.
- **Audit table:** holds states by revision such as `products_AUD` or `Product_AUD`, depending on naming strategy and mapping.
- **Revision entity/table:** holds shared revision metadata such as revision number and revision creation time; the common default table name is `REVINFO`.

Do not misunderstand `@Audited` as an annotation that merely "logs to the console". It creates **an audit data model in the database** and brings requirements for schema, storage, and access control management.

### 2.1. Revision Differs from Optimistic Locking Version

The two numbers look similar but have different meanings:

- `@Version`: a property helping Hibernate detect concurrent updates, usually checked in the WHERE clause of UPDATE/DELETE.
- **Envers revision number (`REV`):** identifies an audit revision created per transaction; it can involve multiple entities changed in the same transaction.

For example, the same transaction updating Product#101 and Category#9 can create one shared revision metadata entry for both audit entries. A revision number is not "Product#101's own version number" and should not be used as a contiguous per-entity counter.

### 2.2. Is Envers Event Sourcing?

No. Envers typically stores **entity state snapshots at revisions** (per audit strategy) and the add/modify/delete change type. Event sourcing stores **domain events** with business meaning and rebuilds state from the event stream.

An audit record like "price changed from 100 to 120" does not explain the reason: admin adjustment, promotion, or sync job. If cause, approval chain, actor, request ID, and business event are needed, additional metadata or a corresponding event system must be designed.

## 3. Prerequisites Before Using `@Audited`

### 3.1. Hibernate Envers Dependency Is Required

With Spring Boot 3 / Hibernate 6 using Jakarta Persistence, you can add the Gradle dependency when dependency management already provides aligned versions:

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-jpa")
    implementation("org.hibernate.orm:hibernate-envers")
}
```

Or Maven, when the project uses a BOM/dependency management managing the corresponding version:

```xml
<dependency>
    <groupId>org.hibernate.orm</groupId>
    <artifactId>hibernate-envers</artifactId>
</dependency>
```

Without dependency management, you must declare an Envers version **compatible with the Hibernate ORM Core in use**. Do not upgrade Envers to a newer version independently while Hibernate Core remains on an older version without verifying compatibility. In codebases using older Hibernate 5/JPA, Maven coordinates, package namespaces, and configuration may differ; examples in this lesson assume **Hibernate 6 + `jakarta.persistence`**.

This lesson presents configuration and sample source; running a build is not required here.

### 3.2. The Entity Must Actually Be Managed by Hibernate

`@Audited` applies to an entity or persistent property already mapped by Hibernate. Annotations placed on DTOs, non-entity Java records, service classes, or classes outside entity scanning **do not create an audit trail**.

Correct example:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import org.hibernate.envers.Audited;

@Entity
@Audited
public class Customer {
    @Id
    private Long id;
    private String name;
}
```

Example that is not how to register an entity:

```java
@Audited
public record CustomerResponse(Long id, String name) {}
```

`CustomerResponse` is a DTO without an ORM lifecycle; there are no Hibernate-managed database INSERT/UPDATE/DELETE operations for this record.

### 3.3. Enabling Envers Differs from Enabling SQL Logging

Envers uses its module, mappings, and listeners. Properties like `hibernate.show_sql` or the `org.hibernate.SQL` logger only help observe SQL; they do not persist history. Conversely, Envers can write audit rows without SQL logging enabled.

## 4. First Example: Marking the Whole Product Entity

Suppose a sales system wants to track changes to product SKU, name, and price.

```java
package com.example.catalog.domain;

import jakarta.persistence.*;
import org.hibernate.envers.Audited;
import java.math.BigDecimal;

@Entity
@Table(name = "products")
@Audited
public class Product {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_id_gen"
    )
    @SequenceGenerator(
        name = "product_id_gen",
        sequenceName = "product_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String sku;

    @Column(nullable = false, length = 160)
    private String name;

    @Column(nullable = false, precision = 16, scale = 2)
    private BigDecimal price;

    protected Product() {}

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() {
        return id;
    }

    public String getSku() {
        return sku;
    }

    public String getName() {
        return name;
    }

    public BigDecimal getPrice() {
        return price;
    }

    public void rename(String nextName) {
        this.name = nextName;
    }

    public void changePrice(BigDecimal nextPrice) {
        if (nextPrice == null || nextPrice.signum() < 0) {
            throw new IllegalArgumentException("price must be >= 0");
        }
        this.price = nextPrice;
    }
}
```

The two Envers-related lines:

```java
import org.hibernate.envers.Audited;

@Audited
```

placed on **the entity class** mean: track eligible persistent properties of the entity, except excluded properties or those with special rules.

There is no need to manually add a log table in the service and no need for `@PreUpdate` calling `auditRepository.save(...)` just to record basic history. Envers generates audit work units when Hibernate processes entity changes.

### 4.1. Why Does the Entity Still Need `@Entity` and `@Id`?

`@Audited` does not replace JPA mapping:

- `@Entity`: registers the class as an entity.
- `@Id`: identifies the current row.
- `@GeneratedValue`: how the primary key is assigned to the entity.
- `@Table`/`@Column`: maps to the business schema.
- `@Audited`: registers auditing for persistent state.

Do not write `@Audited` instead of `@Entity`. The audit table needs identity to link revisions of the same record.

### 4.2. The Primary Key Needs to Be Stable

Envers uses the entity identifier and revision number to identify historical states. Changing the ID during an entity's lifecycle is generally not a valid update operation under JPA; if a business key such as SKU needs to change, keep the business key as a modifiable field and keep the PK stable.

If using a composite ID with `@EmbeddedId` or `@IdClass`, the audit model also needs appropriate identity mapping. Do not simply treat an arbitrary mutable code string as a primary key if the system requires reliable history.

## 5. Tables Commonly Created When Auditing Product

With the business table name `products`, depending on Hibernate naming strategy and Envers configuration, the audit table may be named `products_AUD`; the default revision table is typically `REVINFO`. The structure below is for reading comprehension only, not DDL applicable to every dialect:

```sql
-- Business table: latest state only.
CREATE TABLE products (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(160) NOT NULL,
    price DECIMAL(16, 2) NOT NULL
);

-- Revision metadata table.
CREATE TABLE REVINFO (
    REV INTEGER PRIMARY KEY,
    REVTSTMP BIGINT
);

-- Audit table: history of each Product.
CREATE TABLE products_AUD (
    id BIGINT NOT NULL,
    REV INTEGER NOT NULL,
    REVTYPE SMALLINT,
    sku VARCHAR(60),
    name VARCHAR(160),
    price DECIMAL(16, 2),
    PRIMARY KEY (id, REV),
    FOREIGN KEY (REV) REFERENCES REVINFO(REV)
);
```

**This is illustrative DDL:** numeric types, column names, FKs/indexes, schemas, naming strategy, and revision sequence/identity allocation depend on the database, Hibernate version, and configuration. If using a migration tool, create schema compatible with actual metadata rather than copying demo DDL and assuming it suffices.

### 5.1. Distinguishing the Three Parts of the Key

In `products_AUD`:

- `id` is the business Product ID.
- `REV` points to revision metadata.
- The `(id, REV)` pair typically identifies an audit record of Product at that revision.
- `REVTYPE` describes the operation type.

RevisionType values in the Envers model usually correspond to:

| RevisionType | Value Typically Stored in REVTYPE | Meaning |
|---|---:|---|
| `ADD` | 0 | Entity was created |
| `MOD` | 1 | Entity was modified |
| `DEL` | 2 | Entity was deleted |

When reading history, use the `org.hibernate.envers.RevisionType` enum rather than hardcoding 0/1/2 throughout business code.

### 5.2. One Revision Can Contain Multiple Entity Changes

Suppose a transaction creates Product#101, Product#102, and updates Category#9. Envers can use **the same REV=42** for the audit entries of entities changed in that transaction. The `REVINFO` table only needs one corresponding revision metadata record.

Do not interpret `REV=42` as "the 42nd edit of Product#101". To see the revisions that affected a specific entity, use Envers `AuditReader.getRevisions(...)` or an audit query.

### 5.3. Audit Tables Typically Only Write When There Are Auditable Changes

Envers is not a scheduled snapshot table that automatically captures the entire database. A Product revision typically appears when Hibernate performs an ADD/MOD/DEL operation within the audit scope, not on every SELECT call or every HTTP request.

## 6. How Do INSERT, UPDATE, and DELETE Operations Create History?

### 6.1. Inserting a Product

In a Spring transaction:

```java
@Service
public class ProductCommandService {

    private final ProductRepository products;

    public ProductCommandService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public Long create(String sku, String name, BigDecimal price) {
        Product product = new Product(sku, name, price);
        products.save(product);
        return product.getId();
    }
}
```

`ProductRepository` can be declared as:

```java
public interface ProductRepository extends JpaRepository<Product, Long> {}
```

After the transaction commits successfully, there will typically be:

- The current row in `products`.
- An audit row with `REVTYPE=ADD` in `products_AUD`.
- Corresponding revision metadata in `REVINFO`.

Illustrative SQL; order/syntax may differ:

```sql
INSERT INTO products (id, sku, name, price)
VALUES (?, ?, ?, ?);

INSERT INTO REVINFO (REV, REVTSTMP)
VALUES (?, ?);

INSERT INTO products_AUD (id, REV, REVTYPE, sku, name, price)
VALUES (?, ?, 0, ?, ?, ?);
```

How Envers obtains/writes revision IDs and writes rows happens inside flush/transaction mechanics; do not rely on the exact order of these three statements as an API contract.

### 6.2. Modifying a Managed Entity

```java
@Transactional
public void changePrice(Long productId, BigDecimal nextPrice) {
    Product product = products.findById(productId)
        .orElseThrow(() -> new EntityNotFoundException(
            "Product not found: " + productId
        ));

    product.changePrice(nextPrice);
}
```

When Hibernate detects the entity is dirty and executes UPDATE, Envers typically creates a `REVTYPE=MOD` record with the audited state at that revision.

**You do not need to call `products.save(product)` on a managed entity just for Envers to work.** Hibernate dirty checking and transaction flush are the core mechanism. Spring Data's `save` has persist/merge semantics depending on entity state; it is not a dedicated "create revision" command.

### 6.3. Deleting an Entity

```java
@Transactional
public void delete(Long productId) {
    Product product = products.findById(productId)
        .orElseThrow();
    products.delete(product);
}
```

Hibernate processes DELETE and Envers can record `REVTYPE=DEL` for the deleted identity.

Under typical Envers configuration, the audit row at DELETE **may store only ID, REV, and REVTYPE**, leaving other property values null. If you need full state stored at the delete revision, there is the property `org.hibernate.envers.store_data_at_delete` with a storage trade-off. Do not assume every DEL row contains a full snapshot without checking configuration.

### 6.4. Flush and Rollback

```java
@Transactional
public void example(Long id) {
    Product p = products.findById(id).orElseThrow();
    p.rename("New Name");
    entityManager.flush();

    // If the transaction rolls back afterward, the business update
    // and the audit row in the transaction must also roll back with the DB.
}
```

`flush()` is not equivalent to commit. An audit row prepared/written in the transaction may not be committed yet, so consumers in other transactions will not necessarily see it. If the entire transaction rolls back cleanly, there should be no **committed** audit revision describing an uncommitted business change.

Do not rely on revision numbers being a gapless contiguous sequence: generators/sequences and transaction rollbacks can create gaps.

### 6.5. Does Calling a Setter with the Same Value Create a Revision?

A setter call by itself is not an audit event. Hibernate needs to detect a change in persistent state or a corresponding association work unit. If the new value equals the old snapshot, there may be no new UPDATE/audit row. Mapping, dirty tracking/enhancement, and collection semantics can affect change detection.

If the business needs to record "the user clicked save even though data did not change", that is a **business action log**, and should not depend on Envers dirty-state detection.

## 7. Class-Level and Property-Level `@Audited`

### 7.1. Auditing All Eligible Persistent Properties

Placed on the entity:

```java
@Entity
@Audited
public class Product {
    @Id
    private Long id;

    private String sku;
    private String name;
    private BigDecimal price;
}
```

Typically, persistent properties are selected for auditing according to mapping. Envers does not necessarily record Java `transient` fields, static fields, or properties not persisted by the ORM.

### 7.2. Auditing Only Certain Properties

`@Audited` can be placed directly on a property instead of the whole class:

```java
@Entity
@Table(name = "device_settings")
public class DeviceSettings {

    @Id
    private Long id;

    @Audited
    @Column(name = "security_mode")
    private String securityMode;

    @Column(name = "last_checked_at")
    private Instant lastCheckedAt;
}
```

In this example, the intent is to track changes only to `securityMode` (along with the ID required for history), without storing every update of the `lastCheckedAt` timestamp.

Note that annotation placement must match the JPA access type (field access/property access). If an entity uses property access via getters, ensure audit/mapping annotations are placed consistently with how the provider reads metadata.

### 7.3. Excluding a Field from Auditing with `@NotAudited`

When `@Audited` is on the class but you do not want to store one property:

```java
import org.hibernate.envers.NotAudited;

@Entity
@Audited
public class Product {

    @Id
    private Long id;

    private String sku;
    private BigDecimal price;

    @NotAudited
    @Column(name = "last_viewed_at")
    private Instant lastViewedAt;
}
```

`lastViewedAt` is still persisted by Hibernate in the main table, but does not become a tracked historical field of Product in Envers.

**Must distinguish:**

- `@NotAudited`: do not audit the property.
- `@Transient` (JPA): do not persist the property via ORM.
- Java `transient`: has Java serialization semantics and may affect mapping depending on access/context.
- `@Column(updatable = false)`: controls Hibernate's ability to UPDATE the column; does not mean "do not audit".

### 7.4. Exclude Noisy Fields, But Do Not Hide Important Data

Fields such as last-viewed timestamps, volatile counters, or cache hints often change very frequently and can bloat audit tables if not needed by the business. Conversely, important fields such as price, order status, owner, approval state, and access permissions may be mandatory to audit.

Do not use `@NotAudited` solely to save storage when business/legal rules require traceability of that field.

### 7.5. A Revision May Be Created Due to Association Changes

Even if only one field is marked as audited, changes to related associations or collections can create audit work units depending on mapping and configuration. Do not conclude from the number of setter calls that revision count always equals the number of scalar property edits.

## 8. `@Version` and Special Properties

Example:

```java
@Entity
@Audited
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal price;
}
```

By default, Envers typically **does not audit the optimistic-locking version field**, per the setting `org.hibernate.envers.do_not_audit_optimistic_locking_field` (commonly `true` by default).

This does not mean Hibernate disables optimistic locking: `@Version` still handles concurrent updates in the main table. Envers's revision number and the entity's version are two distinct kinds of metadata with different roles.

If the version column must be stored in history, verify mapping, Envers configuration, and audit requirements; do not automatically equate it with `REV`.

### 8.1. Database-Updated Values

A field such as `updated_at` generated by a database trigger/default may not have its new state immediately known to Hibernate in the Java object, or may not generate a per-entity update event if the database changes outside the ORM. If the business requires recording full history of trigger-generated values, coordinate Envers, generated property refresh, and database events/invalidation.

Do not promise that `@Audited` will record every side effect of database triggers on other tables.

### 8.2. @Formula Is Not a Regular Business Column

Hibernate `@Formula` is a value computed via an SQL expression, usually read-only. Basic Envers auditing focuses on mapped persistent state; do not assume formulas automatically store historical values at every revision.

If a computed value must be looked up accurately at a past point in time, determine which tables it depends on, whether those tables are audited, and whether the value should be materialized in the audit record or a separate read model.

## 9. Association History: Not Just Scalar Fields

Entities link to each other:

```mermaid
erDiagram
    CATEGORY ||--o{ PRODUCT : classifies
    CUSTOMER ||--o{ PURCHASE_ORDER : places
    PURCHASE_ORDER ||--|{ ORDER_LINE : contains
```

When placing `@Audited` on Product, you must decide **should the association to Category also be tracked?** And if so, is Category also audited?

### 9.1. ManyToOne to an Audited Target

Example:

```java
@Entity
@Audited
public class Category {
    @Id
    private Long id;
    private String name;
}

@Entity
@Audited
public class Product {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private Category category;
}
```

When both Product and Category are audited, Envers can reconstruct the association by revision. However, do not infer that loading a historical Product and calling `getCategory()` always retrieves the entire association graph without issuing extra SQL. History of multiple relationships can be expensive in queries and memory.

### 9.2. ManyToOne to a Non-Audited Entity

Stable lookup tables such as Country, Currency, or TaxCode may **not need their own history**. For an audited entity referencing a non-audited target:

```java
import org.hibernate.envers.RelationTargetAuditMode;

@Entity
@Audited
public class Product {
    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @Audited(targetAuditMode = RelationTargetAuditMode.NOT_AUDITED)
    private Country country;
}

@Entity
public class Country {
    @Id
    private String code;

    private String displayName;
}
```

`targetAuditMode = NOT_AUDITED` means: Envers can audit Product's link/foreign key without **requiring Country's state to be audited**.

When reading a historical Product, the association to Country is not restored to "Country of the past"; it typically points to **the current state** of Country. If Country can be renamed or deleted, historical retrieval results may not fully reproduce the screen as it appeared at that time.

If a snapshot of the country name at purchase time is needed, store a snapshot field like `countryDisplayNameAtPurchase` on the audited entity, or audit Country separately depending on the domain.

### 9.3. When You Do Not Want to Audit an Association

If tracking the link is not needed, you can use:

```java
@Entity
@Audited
public class Product {
    @Id
    private Long id;

    @NotAudited
    @ManyToOne(fetch = FetchType.LAZY)
    private Warehouse warehouse;
}
```

Hibernate still maps the association in the business table, but Envers omits that property from history per the annotation policy.

### 9.4. `@OneToMany` and `@ManyToMany` Collections

For an audited entity with a collection:

```java
@Entity
@Audited
public class PurchaseOrder {

    @Id
    private Long id;

    @OneToMany(mappedBy = "order")
    private List<OrderLine> lines = new ArrayList<>();
}

@Entity
@Audited
public class OrderLine {

    @Id
    private Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    private PurchaseOrder order;
}
```

Envers can track association membership changes per mapping. For relationships using a join table, there may be an audit join table; inverse `mappedBy` relationships and the owning side must be properly designed.

**Important:** collection history is not an automatic Java deep-copy snapshot of every child object in all versions. When relationships are complex, bidirectional object mapping, join tables, owning side, and collection ordering all affect what Envers can reconstruct.

### 9.5. Cases Requiring `@AuditJoinTable`

Some associations are managed through a join table or require a dedicated link audit table. Envers has the `@AuditJoinTable` annotation to control audit table information for appropriate associations:

```java
@AuditJoinTable(name = "order_line_link_AUD")
```

Do not add this annotation to every collection out of habit. Base it on actual association mapping and the schema required by Envers.

### 9.6. Inverse Collections and `revision_on_collection_change` Configuration

Envers has the property `org.hibernate.envers.revision_on_collection_change` to control revision creation when a non-owning relationship collection changes in supported cases. The common default allows auditing collection-related changes.

Do not assume every call to `order.getLines().add(line)` creates exactly one revision if the owning side `line.order` has not been synchronized or Hibernate does not see a mutation. First ensure **correct relationship mapping**, then verify history.

## 10. Embedded, Mapped Superclass, and Inheritance

### 10.1. Embedded Value Objects

An entity with `@Embedded`:

```java
@Embeddable
public class Address {
    private String street;
    private String city;
    private String postalCode;
}

@Entity
@Audited
public class Customer {
    @Id
    private Long id;

    @Embedded
    private Address billingAddress;
}
```

Envers can audit mapped persistent fields of an embedded value object. Paths, column overrides, and nested embeddables must be compatible with the Hibernate version in use.

### 10.2. Excluding an Inherited/Embedded Field from Auditing

`@AuditOverride` allows changing the audit policy of an inherited or embedded property in scenarios supported by Envers. Illustrative example:

```java
@Entity
@Audited
@AuditOverride(
    forClass = BaseRecord.class,
    name = "integrationTraceId",
    isAudited = false
)
public class Customer extends BaseRecord {
    @Id
    private Long id;
    private String name;
}
```

Here `BaseRecord` is a valid mapped superclass or mapped superclass having property `integrationTraceId`. Do not copy the example if this class is not yet defined and JPA access type is unclear.

### 10.3. Class-Level Auditing in an Inheritance Hierarchy

If an entity inherits many fields from a mapped superclass or a hierarchy has multiple entity classes, actively verify annotations at each level and required `@AuditOverride`s. Do not assume marking one subclass automatically covers every table, subtype, and field of the entire hierarchy across all mapping strategies.

With `JOINED`, `SINGLE_TABLE`, and `TABLE_PER_CLASS`, audit schemas may differ. Use Envers metadata/schema generation from the actual version and put exact DDL into migrations.

## 11. Naming and Placement of Audit Tables

### 11.1. Default by Suffix

Under common configuration, Envers uses the `_AUD` suffix for audit tables. Properties such as:

```properties
org.hibernate.envers.audit_table_prefix=
org.hibernate.envers.audit_table_suffix=_AUD
```

control the naming convention.

If the business table is named `products`, the audit table may be `products_AUD`. However, physical naming strategies, explicit table names, schemas, and catalogs can affect the final name. Inspect actual DDL rather than inferring with certainty from the Java class name.

### 11.2. Specifying an Explicit Audit Table Name

```java
import org.hibernate.envers.AuditTable;

@Entity
@Table(name = "products")
@Audited
@AuditTable(value = "product_history")
public class Product {
    // ...
}
```

`@AuditTable` specifies the audit table for the entity. The business table name `products` stays unchanged. To separate into an audit schema:

```java
@AuditTable(value = "product_history", schema = "audit")
```

Ensure the `audit` database/schema exists, the Hibernate user has INSERT/SELECT permissions on it, and the migration tool manages the structure properly.

### 11.3. Watch Out for Revision Column Name Collisions

Metadata names such as `REV`, `REVTYPE`, and corresponding property configurations can conflict with business columns if naming is not carefully designed. When configuring non-default revision field names, all audit tables and queries must follow the same convention.

Do not rename production database audit columns without migrating Envers metadata alongside them.

## 12. Tracking Specifically Which Property Changed

An audit row may store a snapshot, but sometimes the business needs to ask: "Did this revision change the price or only the name?".

Hibernate Envers supports modified flags:

```java
@Entity
@Audited(withModifiedFlag = true)
public class Product {
    @Id
    private Long id;

    private String name;
    private BigDecimal price;
}
```

With this configuration, the audit table can gain corresponding boolean columns, such as `name_MOD` and `price_MOD`; actual suffix/column names depend on configuration and mapping.

Conceptual example:

| REV | REVTYPE | name | price | name_MOD | price_MOD |
|---:|---:|---|---:|---|---|
| 10 | ADD | Keyboard A | 100 | true | true |
| 11 | MOD | Keyboard A | 120 | false | true |
| 12 | MOD | Keyboard A Pro | 120 | true | false |

This table illustrates the logic. Do not assume every modified flag value for ADD/DEL is always identical across all Hibernate versions; test actual behavior if building business rules on flags.

### 12.1. Tracking Flags for Only a Few Fields

You can place `@Audited(withModifiedFlag = true)` on a specific property instead of the class if you do not want flags added for every field:

```java
@Entity
public class Product {
    @Id
    private Long id;

    @Audited(withModifiedFlag = true)
    private BigDecimal price;
}
```

If the application needs to audit both name and price but only cares about a price flag, you can audit the required fields per mapping and enable modified flags selectively.

### 12.2. Reading Revisions Where a Specific Field Changed

Envers AuditQuery supports predicates like `hasChanged()` when corresponding modified flags are recorded:

```java
List<?> changedPriceRevisions =
    AuditReaderFactory.get(entityManager)
        .createQuery()
        .forRevisionsOfEntity(Product.class, false, true)
        .add(AuditEntity.id().eq(productId))
        .add(AuditEntity.property("price").hasChanged())
        .getResultList();
```

This is a Hibernate-specific query. If the field is not configured with a modified flag or the version does not support that query as intended, the predicate may not behave as expected.

### 12.3. Trade-Offs of Modified Flags

Modified flags help look up "changes to field X", but add columns to the audit table and increase storage/maintenance costs. For an entity with hundreds of properties, enabling all flags is not free.

Do not enable modified flags on every entity by default if you only need snapshot lookups.

## 13. Reading History with AuditReader

Registering `@Audited` is only half the problem. When querying the audit trail, Hibernate Envers provides `AuditReader`:

```java
import org.hibernate.envers.AuditReader;
import org.hibernate.envers.AuditReaderFactory;

AuditReader reader = AuditReaderFactory.get(entityManager);
```

It should be called from an application read service within an appropriate EntityManager/transaction boundary and return result DTOs to the controller, rather than returning historic objects and letting an HTTP serializer traverse lazy associations.

### 13.1. Listing Revisions of an Entity

```java
@Transactional(readOnly = true)
public List<Number> revisionsOf(Long productId) {
    AuditReader reader = AuditReaderFactory.get(entityManager);
    return reader.getRevisions(Product.class, productId);
}
```

`getRevisions` returns a list of revision numbers corresponding to the audited entity ID, usually in ascending order. An entity modified multiple times might have a list like `[7, 19, 25, 31]` — revisions do not have to be contiguous because other revisions may relate to other entities.

### 13.2. Retrieving Entity State at a Revision

```java
@Transactional(readOnly = true)
public ProductHistoryDto findAtRevision(
        Long productId,
        Number revisionNumber
) {
    AuditReader reader = AuditReaderFactory.get(entityManager);
    Product historical = reader.find(
        Product.class, productId, revisionNumber
    );

    if (historical == null) {
        return null;
    }

    return new ProductHistoryDto(
        historical.getId(),
        historical.getSku(),
        historical.getName(),
        historical.getPrice(),
        revisionNumber.longValue()
    );
}
```

DTO:

```java
public record ProductHistoryDto(
        Long id,
        String sku,
        String name,
        BigDecimal price,
        long revision
) {}
```

`AuditReader.find` returns the historical state corresponding to the requested revision per Envers rules; if the entity did not yet exist or was already deleted at that revision, the result may be null. Do not infer it only looks for rows with `REV` **strictly equal** to the passed number: Envers may need to find the latest valid revision not exceeding the requested point, depending on audit strategy.

**Important:** historical objects are for reading history, not managed entities representing current state on which to call setters and expect updates to the business table. Creating explicit read DTOs separates history from the write model.

### 13.3. Retrieving a Revision's Timestamp

```java
Date revisionDate = reader.getRevisionDate(revisionNumber);
```

`Date` is the return type of the Envers API in many versions; it can be converted to `Instant`:

```java
Instant changedAt = revisionDate.toInstant();
```

Revision timestamps usually reflect **when the revision entity was created/written per Envers mechanics**, not a standard "exact nanosecond commit time". If audit ordering by database commit timestamp, CDC, or business timestamp is needed, design it separately.

### 13.4. Querying All Revisions Along with Change Type

```java
import org.hibernate.envers.query.AuditEntity;
import org.hibernate.envers.RevisionType;

List<?> rows = reader.createQuery()
    .forRevisionsOfEntity(Product.class, false, true)
    .add(AuditEntity.id().eq(productId))
    .addOrder(AuditEntity.revisionNumber().asc())
    .getResultList();
```

With `forRevisionsOfEntity(Product.class, false, true)`, each result element is typically an `Object[]` containing:

1. Historical entity snapshot.
2. Revision metadata entity.
3. `RevisionType`: ADD, MOD, or DEL.

Example of controlled reading:

```java
for (Object record : rows) {
    Object[] tuple = (Object[]) record;

    Product historical = (Product) tuple[0];
    Object revisionEntity = tuple[1];
    RevisionType type = (RevisionType) tuple[2];

    System.out.println(type + " at " + revisionEntity);
}
```

When production code needs to return metadata to an API, map the revision entity into a strongly typed DTO or extract revision number/time via API rather than calling `toString` arbitrarily.

### 13.5. Avoiding N+1 When Reading Relation History

A list of 100 historic Product revisions where each DTO calls `historical.getCategory().getName()` can generate many historical SQL queries or current queries depending on association target audit mode. Decide what the historical read model actually needs, limit revision count/pagination, and inspect SQL.

Deep history across associations is typically more expensive than a single `SELECT`; `@Audited` does not automatically turn every historical query into one optimal SQL statement.

## 14. Revision Entity and Actor Information

By default, revision metadata may only store revision number and timestamp. But businesses often need:

- Who performed the change?
- Was the operation from an API or a batch job?
- Which request/correlation ID is involved?
- What is the source system, tenant, or business action?

Envers can use a **custom revision entity** via `@RevisionEntity`, `@RevisionNumber`, `@RevisionTimestamp`, and a revision listener.

Conceptual example:

```java
@Entity
@Table(name = "audit_revision")
@RevisionEntity(RequestRevisionListener.class)
public class RequestRevision {

    @Id
    @GeneratedValue
    @RevisionNumber
    private int id;

    @RevisionTimestamp
    private long timestamp;

    @Column(name = "actor_id")
    private String actorId;

    @Column(name = "request_id")
    private String requestId;

    public void setActorId(String actorId) {
        this.actorId = actorId;
    }

    public void setRequestId(String requestId) {
        this.requestId = requestId;
    }
}
```

`RequestRevisionListener` implements `org.hibernate.envers.RevisionListener`:

```java
public class RequestRevisionListener implements RevisionListener {

    @Override
    public void newRevision(Object revisionEntity) {
        RequestRevision rev = (RequestRevision) revisionEntity;

        rev.setActorId(AuditContext.currentActorId());
        rev.setRequestId(AuditContext.currentRequestId());
    }
}
```

`AuditContext` is a hypothetical project-defined abstraction; it is not a built-in Hibernate class.

**Be careful:** a revision listener can run in contexts without an HTTP request (scheduled job, queue consumer, CLI). If reading the actor from Spring Security or ThreadLocal, provide clear fallbacks, clean up context in thread pools, and avoid leaking tenant/actor across requests. Do not put tokens, passwords, or unnecessary PII in revision metadata.

### 14.1. Is a Custom Revision Entity Required to Use @Audited?

No. `@Audited` works with the default revision entity. Only create a custom revision entity when extra metadata is genuinely needed and access control, required data, and migrations have been designed.

## 15. Default Audit Strategy and Validity Strategy

Envers has strategies for storing and finding historical state.

### 15.1. DefaultAuditStrategy

With the common default strategy, querying at revision N usually finds the audit record with the latest revision `<= N` for the same entity, typically using a subquery or equivalent condition.

Idea:

```sql
SELECT a.*
FROM products_AUD a
WHERE a.id = :productId
  AND a.REV = (
      SELECT MAX(a2.REV)
      FROM products_AUD a2
      WHERE a2.id = a.id
        AND a2.REV <= :revision
  );
```

The SQL above only illustrates finding the closest candidate; it does not fully handle `REVTYPE=DEL`, joins, and Envers logic; do not treat it as SQL replacing every AuditReader API.

### 15.2. ValidityAuditStrategy

With the validity strategy, audit rows can include an end-revision column such as `REVEND` (and optionally an end timestamp). Queries can use the revision range `start <= N < end` instead of some forms of subqueries.

```properties
org.hibernate.envers.audit_strategy=org.hibernate.envers.strategy.ValidityAuditStrategy
```

A potential benefit is more favorable revision-range queries on certain databases/indexes. In return, when writing a new revision, the previous audit row may need to be UPDATED to close the validity range, adding write work.

**Choose the strategy during initial schema design** or with a proper migration. Do not switch the property on a system that already has audit history under another strategy without migrating structure and data.

### 15.3. Revision History Is Not Business Effective Time

"Revision 27 was created at 10:02" does not prove the price was effective at 09:00 if the system allows entering past effective dates. Envers tracks persistence changes; it does not automatically solve **bitemporal modeling** (transaction time and valid time).

If the domain needs both times, add business `effective-from`/`effective-to` fields or a dedicated temporal modeling system.

## 16. Changes That Envers Does Not Automatically Audit

`@Audited` relies on Hibernate entity events. Operations bypassing the ORM lifecycle may not create audit rows.

### 16.1. HQL/JPQL Bulk UPDATE

Example:

```java
int count = entityManager.createQuery(
        """
        update Product p
        set p.price = p.price * :factor
        where p.price < :threshold
        """
    )
    .setParameter("factor", new BigDecimal("1.05"))
    .setParameter("threshold", new BigDecimal("500.00"))
    .executeUpdate();
```

This is bulk DML; it does not load each Product and dirty-check it. Hibernate Envers **does not automatically write per-entity revision rows for every Product modified via bulk HQL/JPQL** as it does when modifying managed entities.

The statement can update 5,000 records in the database without creating 5,000 audit rows under `@Audited`.

If complete history is required, options include:

- Converting the operation to entity updates via the ORM in suitable transactions/batches.
- Using database auditing mechanisms (triggers, CDC) specifically designed for bulk SQL.
- Designing an independent audit event/business history table for this type of bulk operation.
- Prohibiting bulk mutations on tables needing Envers history unless a reliable compensating audit workflow exists.

Do not treat calling `entityManager.clear()` after bulk DML as "adding audit". `clear` only detaches managed entities.

### 16.2. Spring Data JPA @Modifying

```java
@Modifying
@Query("""
    update Product p set p.price = :price
    where p.id = :id
    """)
int updatePrice(
    @Param("id") Long id,
    @Param("price") BigDecimal price
);
```

This is still a bulk JPQL mutation and is not equivalent to updating a managed entity. It shares the same Envers event-based audit limitation.

Similarly, bulk delete operations based on JPQL/SQL such as some variants of Spring Data's `deleteAllInBatch`/`deleteAllByIdInBatch` may skip callbacks/Envers compared to removing entities one by one. Check the API used and actual SQL.

### 16.3. Native SQL Through Hibernate

```java
entityManager.createNativeQuery(
        "update products set price = ? where id = ?"
    )
    .setParameter(1, new BigDecimal("120.00"))
    .setParameter(2, productId)
    .executeUpdate();
```

Hibernate executes the native SQL but does not necessarily run per-Product entity-update listeners. **Do not expect `@Audited` to automatically capture history of rows modified by native SQL**.

### 16.4. Direct JDBC and External Writers

```java
jdbcTemplate.update(
    "update products set price = ? where id = ?",
    new BigDecimal("120.00"), productId
);
```

Spring `JdbcTemplate` does not use Hibernate Envers listeners. DBA scripts, stored procedures, triggers, ETL jobs, or other services do not automatically generate Envers history unless intentionally integrated with a corresponding mechanism.

If multiple write paths target the same table, database-level auditing or unifying all writes through an audited service may be needed.

### 16.5. Soft Delete and @SQLDelete

If the application turns "delete" into an UPDATE of a `deleted=true` column via custom SQL or a soft-delete mechanism, Envers semantics may differ from a normal physical DELETE. A managed-state soft delete may produce a MOD revision; custom `@SQLDelete` or provider-specific soft-delete handling must be verified individually.

Do not assume every domain "delete" operation produces `REVTYPE=DEL` if the database row is not actually deleted.

### 16.6. In-Memory Unflushed Changes

Calling setters on a detached object that is not reattached/persisted does not create an audit revision.

```java
Product detached = ...; // Entity is no longer managed.
detached.changePrice(new BigDecimal("120.00"));
// No transaction/merge/update through Hibernate -> not audited.
```

There must be a Hibernate-managed persistence operation and an appropriate completed transaction.

## 17. @Audited and Spring Transactions

Spring typically manages transactions at the service layer:

```java
@Service
public class ProductCommandService {

    private final ProductRepository products;

    public ProductCommandService(ProductRepository products) {
        this.products = products;
    }

    @Transactional
    public void rename(Long id, String nextName) {
        Product product = products.findById(id).orElseThrow();
        product.rename(nextName);
    }
}
```

Key points to watch:

- `@Transactional` is applied via Spring proxy in typical setups; self-invocation `this.rename(...)` from the same bean may bypass the proxy.
- Having a transaction ensures Hibernate flushes/commits state changes and audit work units in the same unit of work.
- `@Transactional(readOnly = true)` is for reading history; do not use it as the boundary for intentional write operations.
- `saveAll` can generate multiple entity changes, but batching/performance and Envers audit tables are costs to account for.
- One transaction updating multiple entities can share **the same revision number**, rather than one revision per service call.

### 17.1. When an Update Fails Due to Optimistic Locking

When an entity uses `@Version`, concurrent updates can raise `OptimisticLockException` or `ObjectOptimisticLockingFailureException`. When the transaction rolls back, the history of the failed change should not be committed either.

The audit trail records successful state changes through transactions; by default it does not log every rejected update **attempt**. If logging failed attempts is also needed (security/audit compliance), use a separate application security event log.

### 17.2. Spring Data JPA Auditing Is a Different Feature

Spring Data has `@CreatedDate`, `@LastModifiedDate`, `@CreatedBy`, and `@LastModifiedBy`. They store **metadata on the current row**, without creating history tables for every revision.

Comparison:

| Feature | Purpose |
|---|---|
| `@CreatedDate` | Store current creation timestamp |
| `@LastModifiedDate` | Store most recent modification timestamp |
| `@Version` | Optimistic locking |
| Envers `@Audited` | Record state history by revision |
| Custom revision entity | Add revision, actor, request metadata |
| Database trigger/CDC | Observe DB changes from other write paths, per design |
| Domain event log | Record business actions and intent |

Multiple mechanisms can be combined, but each solves a different question.

## 18. Schema Migration Integration in Spring Boot

### 18.1. Development vs. Production

In demo environments, Hibernate schema generation can create `products_AUD` and `REVINFO`. But in production, you usually should not rely on `hibernate.hbm2ddl.auto=update` to auto-modify the audit schema.

With Flyway or Liquibase:

1. Identify which entities are newly `@Audited`.
2. Based on the current Envers version's mapping, create migrations for audit/revision tables.
3. Create PKs/FKs/indexes and appropriate quotas/permissions.
4. Apply migrations before deploying code that relies on the new tables.
5. Start the application with appropriate schema validation.
6. Run real create/update/delete tests and read revisions after commit.

Example schema validation config:

```properties
spring.jpa.hibernate.ddl-auto=validate
```

`validate` catches certain mapping/schema mismatches, but does not verify that old audit rows are complete, retention policies are right, or external SQL is also logged.

### 18.2. No Natural History Before Envers Enablement

Suppose the Product table already has 10 million rows and `@Audited` is added today. Envers cannot automatically know that Product#101 had a price of 100 three months ago. Creating new audit tables only records changes **from the time the mechanism starts operating**.

A migration may be needed to create a **baseline snapshot** for existing rows, but revision metadata, transaction consistency, identity mapping, revision type, and date semantics must be planned. Do not dump bulk rows directly into `products_AUD` without knowing how Envers will read them.

### 18.3. Rolling Deployment Between Audited and Non-Audited Versions

If during deployment there are still older-version nodes without `@Audited`:

- New nodes write audit rows when modifying entities via Hibernate Envers.
- Old nodes still modify the business table **without writing audit rows**.
- The audit trail during the mixed-version window may miss changes from old nodes.

**Deploying the schema first alone does not close this gap.** If auditing cannot miss a single operation, stop old writers, coordinate database-level auditing during the transition, or design a release cutover approved by the business.

### 18.4. Indexes for Audit Queries

Common queries:

- By `(entity_id, revision)`.
- By revision/time range.
- By modified flag or business key (depending on schema).
- Across multiple entities within the same revision.

A PK index `(id, REV)` helps history lookups by ID, but reports like "find all changes on day X" may need other indexes such as `REV` or joining on revision timestamp. Choose indexes by workload; too many indexes slow down audit writes.

## 19. Storage, Retention, and Security of Historical Data

### 19.1. Every Update Can Grow Audit Data

For an entity with 20 fields and 100,000 updates/day, the audit table can grow rapidly even though the main table has only one row per entity. Envers tracks audit-worthy changes per transaction, rather than automatically compressing every snapshot into per-field deltas.

Measure:

- Number of audited entities and change rate.
- Size of one audit row.
- Revision frequency and index growth.
- Query latency as history grows long.
- Backup/restore, replication, and retention.
- Migration/archiving execution time.

### 19.2. Avoid Auditing Unnecessary Secrets

Do not by default audit plaintext passwords, access tokens, refresh tokens, API keys, encryption keys, or other sensitive content. If fields should not be kept in history, use `@NotAudited` or a safer design.

Even for encrypted fields, ciphertexts in audit tables can linger indefinitely; key rotation and right-to-erasure still carry their own requirements. Do not treat "it is encrypted" as a license for unlimited storage.

### 19.3. Row-Level Security for Audit Tables

Someone authorized to view the current Product is not necessarily authorized to view every Product version, especially when entities contain PII, internal info, or other tenants' data.

History endpoints should:

1. Check entity/tenant access permissions.
2. Return only permitted DTO fields.
3. Limit revision counts and paginate.
4. Avoid leaking actor IDs, audit metadata, secrets.
5. Ensure queries do not leak another tenant's records even if IDs collide.

Audit tables may require separate database privileges, strict access policies, and auditing of read access to the audit trail itself depending on the compliance environment.

### 19.4. Retention and Data Deletion Rights

History often has long retention requirements alongside data protection/retention laws. Deleting a business entity via `em.remove` **does not automatically delete the audit trail**; that is intentional for historical traceability.

If data must be erased by regulation, a process for purging/anonymizing audit data is needed that evaluates revision table dependencies, FKs, indexes, archived backups, and legal constraints. Do not casually run `delete from REVINFO` because revision metadata may be shared across multiple entity audit tables.

### 19.5. Envers Is Not an Absolute Tamper-Proof Store

Anyone with UPDATE/DELETE privileges on audit tables can still alter history. Envers does not natively provide digital signatures, immutable append-only storage, external attestation, or WORM compliance.

If tamper-resistant auditing is required, supplement with DB permissions, immutable logs, cryptographic verification, SIEM/CDC, or a specialized audit system.

## 20. Performance: Each Audited Entity Change Adds Database Writes

If a transaction updates 500 Product entities, Envers may need to save 500 additional audit rows (plus revision metadata) beyond the 500 business updates. Impacts:

- More INSERTs, redo/WAL, and IO.
- Increased storage, index maintenance, and replication traffic.
- May alter JDBC batching because audit INSERTs and entity UPDATEs have different SQL shapes.
- Extra work at flush/commit.
- When auditing many associations, audit/join-table row counts may exceed expectations.

**Do not treat `@Audited` as "free" just because there is no manual logging code.**

### 20.1. Can JDBC Batching Be Used for Audit INSERTs?

Batchability depends on Hibernate action ordering, revision generator, dialect/JDBC driver, batch size, and work unit types. Do not assume audit INSERTs are always batched just because the business entity uses pooled SEQUENCEs. Measure generated SQL and JDBC batch executions.

### 20.2. History Queries Need Bounded Results

A call to `getRevisions(Product.class, id)` can return thousands of revision numbers. Querying historic snapshots with associations can be very time-consuming. For large audit viewers, use AuditQuery with proper filtering/pagination instead of loading full history and stream-mapping in memory.

### 20.3. Exclude Volatile Fields Reasonably

If `lastViewedAt` changes whenever someone views a Product, auditing that field can generate huge amounts of unhelpful history. Use `@NotAudited` or move access statistics to an appropriate mechanism. Always align with compliance/business before excluding a field.

## 21. Testing `@Audited` with Committed Transactions

A proper integration test must separate:

- Setup transaction creating the entity.
- Update transaction.
- Transaction reading history.

If an entire test method is annotated `@Transactional` and Spring Test rolls back at the end of the test, audit rows may not persist after the test finishes. To verify **committed** database history, use `TransactionTemplate` or explicit transaction boundaries.

### 21.1. Spring Boot Integration Test Example

```java
@SpringBootTest
class ProductAuditIT {

    @Autowired
    private TransactionTemplate tx;

    @Autowired
    private EntityManager em;

    @Test
    void createsAndUpdatesAuditedProduct() {
        Long productId = tx.execute(status -> {
            Product p = new Product(
                "SKU-A",
                "Keyboard A",
                new BigDecimal("100.00")
            );
            em.persist(p);
            return p.getId();
        });

        tx.executeWithoutResult(status -> {
            Product p = em.find(Product.class, productId);
            p.changePrice(new BigDecimal("120.00"));
        });

        List<Number> revisions = tx.execute(status -> {
            AuditReader reader = AuditReaderFactory.get(em);
            return reader.getRevisions(Product.class, productId);
        });

        assertThat(revisions).hasSize(2);

        Product atFirstRevision = tx.execute(status -> {
            AuditReader reader = AuditReaderFactory.get(em);
            return reader.find(
                Product.class, productId, revisions.get(0)
            );
        });

        Product atSecondRevision = tx.execute(status -> {
            AuditReader reader = AuditReaderFactory.get(em);
            return reader.find(
                Product.class, productId, revisions.get(1)
            );
        });

        assertThat(atFirstRevision.getPrice())
            .isEqualByComparingTo("100.00");
        assertThat(atSecondRevision.getPrice())
            .isEqualByComparingTo("120.00");
    }
}
```

This example test assumes Spring Data/JPA, the Envers dependency, and schema are configured; `@Autowired EntityManager` may require `@PersistenceContext` depending on configuration. The test also needs JUnit, AssertJ, Spring TransactionTemplate, EntityManager, AuditReader, BigDecimal imports, etc.

Each `tx.execute(...)` creates a transaction via the configured transaction manager, assuming no outer test transaction wraps it. To assert exact revision counts, use isolated test fixtures/database, unique SKUs, and avoid concurrent tests modifying the same Product.

**Note:** If the entity uses `IDENTITY` or another generator, ID generation timing may differ. With `SEQUENCE` in the example entity, the ID is usually available before INSERT. Verify tests against the actual generator.

### 21.2. Testing That Rollback Does Not Save Failed Audit Changes

```java
try {
    tx.executeWithoutResult(status -> {
        Product p = em.find(Product.class, productId);
        p.changePrice(new BigDecimal("999.00"));
        status.setRollbackOnly();
    });
} catch (RuntimeException ex) {
    // Handle as test needs; rollback may not throw its own error.
}
```

After rollback, open a new transaction and read revisions: there must be no **committed audit revision** for price 999. Revision number gaps may be observed if the revision generator already allocated a number in the failed transaction; that does not invalidate the rollback.

### 21.3. Testing @NotAudited

Create an entity with `lastViewedAt` marked `@NotAudited`. Modify this field in a transaction, then read history and verify the field is excluded from the audit snapshot per mapping expectations.

Do not assert absolute revision counts for every annotation/mapping when associations or generated fields also produce audit work units. The goal is to confirm **excluded field contents are not stored**.

### 21.4. Testing That Bulk DML Does Not Auto-Audit

1. Create an audited Product and commit.
2. Run a JPQL bulk UPDATE on price.
3. Commit.
4. Read the main table and audit history.
5. Observe the divergence between current state and audit revisions.
6. Decide whether to forbid bulk DML or use a compensating audit mechanism as required.

This is a very important test before enabling Envers in a project that already has many `@Modifying` repository methods.

### 21.5. Testing Non-Audited Association Targets

With `RelationTargetAuditMode.NOT_AUDITED`:

1. Create a non-audited Country.
2. Create an audited Product referencing Country.
3. Rename Country afterward.
4. Read the historical Product and observe the reference using Country's current state per mapping, not the historical value.
5. If the use case needs the historical name, add a snapshot field or audit the target.

## 22. Step-by-Step Rollout Process for an Existing Entity

For a running production system, `@Audited` should be treated as a **change requiring migration and rollout**, not just adding an annotation and deploying.

### Step 1: Identify Audit Subjects and Purpose

For example, store changes to `Product.sku`, `Product.name`, and `Product.price`; exclude `Product.lastViewedAt`. Determine who can read, how long to retain, and whether actor metadata is needed.

### Step 2: Inventory Write Paths

Find every place modifying Product:

- `save`, `saveAll`, `persist`, managed entity setters.
- `@Modifying` JPQL.
- `deleteAllInBatch` and bulk delete APIs.
- Raw `JdbcTemplate`, native SQL.
- Scheduled jobs, ETL, external services, triggers.

If there are write paths bypassing Hibernate entity events, Envers **will not provide complete history** without architectural changes.

### Step 3: Add Dependency and Mapping

Add `hibernate-envers` matching Core, place `@Audited` on Product and `@NotAudited` on fields not needing tracking. Check which target auditing/`targetAuditMode` relations require.

### Step 4: Create Audit Schema via Migration

Create the revision table and audit table with PK/FK/indexes matching mapping. If using a custom revision entity, use the corresponding schema. Do not enable `hbm2ddl` auto-update in production in place of reviewed migrations.

### Step 5: Consider Baseline Data

The business table already has prior data; decide:

- Store history only from cutover forward.
- Or create a baseline snapshot via a dedicated migration.

Do not advertise audit history as complete "since entity creation" if Envers only started today.

### Step 6: Check Rolling Deployment

If old application nodes without Envers continue writing Product, history during the mixed-version phase may be incomplete. Plan when old writers stop or a temporary database-level audit solution.

### Step 7: Integration Test and Observe

Create/update/delete Product, commit, read AuditReader, verify REVTYPE, and also test bulk DML and association changes. Monitor audit table growth, SQL, locks, migrations, and cache effects.

### Step 8: Operate Retention and Security

Grant audit SELECT/INSERT permissions by role, avoid sensitive data, define retention/archiving, backup/restore, and alert if audit writes fail.

## 23. Common Pitfalls

| Symptom | Common Cause | Resolution |
|---|---|---|
| Added `@Audited` but no history table | Missing Envers module or unmigrated audit schema | Add matching dependency, create migration, verify startup |
| Hibernate reports relation to non-audited entity | Association target not audited per mapping | Audit target or intentionally use `targetAuditMode=NOT_AUDITED` |
| Do not want to store a field | Class-level `@Audited` tracks it | Mark `@NotAudited` or audit selectively |
| History has revisions but lacks actor | Default revision metadata does not store actor | Custom revision entity/listener and safe request context |
| No history seen after JPQL bulk update | Bulk DML bypasses per-entity events | Change write path or design separate auditing |
| No history seen after JdbcTemplate update | Bypasses Hibernate listeners | Database audit/CDC or unified write path |
| Seeing `REV=20` then `REV=24` | Revisions are global, with gaps from events/rollbacks | Do not expect sequential numbers per entity |
| Entity has 50 changes but only 30 revisions | No-op fields, unaudited changes, bulk DML, transaction grouping | Verify audit scope and actual write paths |
| Delete audit row lacks data | Default `store_data_at_delete` does not store full payload | Choose policy intentionally; read snapshot prior to DEL if needed |
| Audit row count grows too fast | Auditing volatile fields/collections | Review field selection, storage/indexes/retention |
| Reading historic association gives current name | Target is `NOT_AUDITED` | Audit target or snapshot name on write |
| Missing audit from old app nodes | Old version lacks Envers | Coordinate rollout or database auditing |
| `@Version` missing from audit table | Default `do_not_audit_optimistic_locking_field` | Distinguish revision and optimistic version |
| Reading history is slow | Large audit table, querying many associations | Indexes, pagination, DTO projection, measure SQL |
| Audit history test empty after test | Spring Test rolls back outer transaction | Use committed transactions in integration tests |
| Deleted Product but audit still exists | Envers preserves history for traceability | Define retention/right-to-erasure separately |
| Marked `@NotAudited` yet business UPDATE still happens | `@NotAudited` only affects audit, not ORM persistence | If persistence is unwanted, look at `@Transient`/other mapping |
| Changing audit strategy breaks queries | Old schema incompatible with new strategy | Design metadata/audit table migration |
| Multi-tenant audit reads wrong data | History queries lack tenant/authorization controls | Enforce permissions and filters strictly, test ID collisions |

## 24. Practice Exercises

**Exercise 1 — Registering Product.** Add the Envers module, mark `@Audited` on Product, create a Product, and confirm an ADD audit row exists after commit.

**Exercise 2 — Changing Price.** Update Product price 100 → 120 in a transaction. Use `getRevisions` and `reader.find` to compare snapshots.

**Exercise 3 — Deleting Product.** Call `em.remove`, inspect the DEL revision, and compare data in the business table vs. the audit table.

**Exercise 4 — @NotAudited.** Add `lastViewedAt` and mark it not audited. Modify the field and observe audit table contents.

**Exercise 5 — Property-level @Audited.** Remove class-level auditing and audit only `Product.price`. Compare history scope against auditing the entire class.

**Exercise 6 — @AuditTable.** Specify a custom audit table name and migrate schema with Flyway/Liquibase.

**Exercise 7 — Modified Flags.** Enable `withModifiedFlag = true` for price and run a `hasChanged()` query by ID.

**Exercise 8 — Audited Association.** Audit Product and Category, change the category link, and read historical Product.

**Exercise 9 — Non-Audited Target.** Use `targetAuditMode = NOT_AUDITED` for Country, rename Country, and view historical Product.

**Exercise 10 — Bulk HQL.** Run `update Product ...` via `executeUpdate`, compare main table state and revisions. Propose alternatives if full history is required.

**Exercise 11 — Native SQL/JdbcTemplate.** Change price directly via SQL and explain why no per-entity audit revision exists.

**Exercise 12 — Rollback.** Flush changes then roll back, and verify no committed audit row exists for the failed update.

**Exercise 13 — Revision Actor.** Create a custom revision entity with `actorId`; design a fallback for a scheduled job without HTTP context.

**Exercise 14 — Baseline.** Plan enabling Envers on a table that already has one million Products and needs a baseline; describe revision date and historical completeness issues.

**Exercise 15 — Security.** Write a history GET endpoint allowing only authorized principals and returning a DTO without sensitive fields.

**Exercise 16 — Retention.** Estimate audit storage at 200,000 entity changes/day and design a retention/archiving policy aligned with business needs.

## 25. Self-Check Questions

**1. What is `@Audited` used for?**

Registering an entity or property so Hibernate Envers stores persistent state change history through entity events it observes.

**2. Does placing `@Audited` on a DTO class create audit records?**

No. A DTO is not a Hibernate-managed entity.

**3. Is a revision number exclusive to one Product?**

No. A revision number is metadata belonging to an audit revision, which can be shared across multiple entity changes in one transaction.

**4. How does `REVTYPE=ADD/MOD/DEL` differ from `@Version`?**

REVTYPE describes a historical operation; `@Version` serves optimistic locking on the current entity.

**5. Can you audit just one field?**

Yes, with property-level `@Audited`; or class-level `@Audited` combined with `@NotAudited` to exclude fields.

**6. Are audit tables needed in the database?**

Yes. Envers stores history in mapped audit/revision tables; production requires proper schema migrations.

**7. Do changes via `@Modifying` bulk JPQL automatically create per-entity revisions?**

Not via standard per-entity Envers listeners; a supplementary audit path is needed if mandatory.

**8. What about raw JDBC updating the main table?**

It does not go through the Envers entity lifecycle, so it does not create audit revisions by default.

**9. What does `RelationTargetAuditMode.NOT_AUDITED` mean?**

The target entity has no separate audit history; historical associations typically use the current target state rather than a past target snapshot.

**10. Why might a DELETE revision lack fields?**

Because default Envers settings usually only need to record ID and delete type; `store_data_at_delete` can change what is stored.

**11. Does `@Audited` automatically store the actor?**

Not by default; it typically requires a custom revision entity/listener and a safe context source.

**12. If a transaction rolls back, does committed audit history contain that change?**

It should not. Audit rows belonging to the same transaction must roll back with the business change.

**13. Can Envers be used to record all SQL from every service?**

No. Envers tracks ORM entity changes, not database-wide change capture.

**14. Should access tokens be kept in audit tables?**

No. Exclude secrets or design secure storage and policy-driven retention.

**15. When should modified flags be enabled?**

When querying which field changed in each revision is needed and the extra columns/cost are acceptable.

## 26. Key Takeaways

- `@Audited` from `org.hibernate.envers.Audited` is the key annotation to **register entities/properties for history tracking**.
- Envers is a separate Hibernate ORM module; compatible dependencies and audit/revision schemas are required.
- Business tables hold current state; `*_AUD` tables hold snapshots by revision; `REVINFO` holds revision metadata.
- `REV` is a shared per-transaction revision, not `@Version` or a per-entity update count.
- For audited entities, `persist`, modifying a managed entity, and `remove` within a transaction can generate ADD/MOD/DEL history records.
- `@NotAudited` excludes properties from history; property-level `@Audited` allows tracking only specific fields.
- Associations need a clear policy: audit both ends, `targetAuditMode=NOT_AUDITED`, or `@NotAudited` depending on history needs.
- `@AuditTable` customizes the audit table; `@AuditOverride` adjusts inherited/embedded fields; modified flags help query changed fields.
- `AuditReader` reads revision numbers, timestamps, and entity snapshots, but historic entities should not be treated as the current write model.
- **HQL/JPQL bulk DML, native SQL, JdbcTemplate, triggers, and external writers do not automatically create Envers per-entity revisions.**
- An audit trail carries DB/storage costs and requires access control, retention, and monitoring. It does not automatically provide event sourcing or tamper-proof compliance.
- Test using **committed** transactions, read history in another transaction, and test both rollback and bulk mutation cases.
- When enabling Envers on a running system, audit history does not automatically contain prior changes; a baseline and rollout plan between old/new writers are needed.

### References

- [Hibernate ORM 6.6 User Guide — Envers](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html#envers)
- [Hibernate ORM 6.6 JavaDoc — @Audited](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/envers/Audited.html)
- [Hibernate ORM 6.6 JavaDoc — AuditReader](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/envers/AuditReader.html)
- [Hibernate ORM 6.6 JavaDoc — AuditReaderFactory](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/envers/AuditReaderFactory.html)
- [Hibernate ORM 6.6 JavaDoc — @NotAudited](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/envers/NotAudited.html)
- [Hibernate ORM 6.6 JavaDoc — RelationTargetAuditMode](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/envers/RelationTargetAuditMode.html)
- [Jakarta Persistence 3.1 Specification](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Spring Framework Reference — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
